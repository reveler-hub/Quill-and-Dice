"""Signing in with ChatGPT, so the player's ChatGPT plan pays for the GM (no API key).

OpenAI's "Sign in with ChatGPT" for open-source apps that run on the player's own computer
(https://developers.openai.com/siwc/token-sharing-open-source). The player approves the game once, in their own
browser; the game catches the answer on this computer only (127.0.0.1), and keeps the login in its own file next to
settings.toml (`chatgpt-login`), readable only by the player's account, like the API keys. It's never shown, logged,
saved in a game or sent to the GM.

- The first sign-in registers the game for that account (client_id "dynamic_agent_client"); OpenAI hands back the
  game's own id (oaiapp_...), kept for later sign-ins.
- Each computer has its own opaque id (ext_agent_host_id, a random urn:uuid: made once), kept even after signing out.
- The login lasts an hour and is renewed with the refresh token (good for 30 days, renewed each time).
- The plan can only be used if the player allowed it: the scope chatgpt.tokens.use.direct among those granted.
  Free accounts can sign in, but OpenAI turns their turns down (see gm_chatgpt).
- Signing out revokes the login at OpenAI, then forgets it here.

The ID token isn't checked against OpenAI's signing keys: it comes straight from OpenAI's token address over HTTPS,
which OpenID Connect accepts in place of the signature (Core 1.0, 3.1.3.7). Its issuer, audience, expiry and nonce
are checked.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from . import settings

ISSUER = "https://auth.openai.com"
AUTHORIZE = f"{ISSUER}/api/accounts/authorize"
TOKEN = f"{ISSUER}/api/accounts/oauth/token"
DISCOVERY = f"{ISSUER}/.well-known/openid-configuration"
RESOURCE = "https://api.openai.com/v1"
PLAN_SCOPE = "chatgpt.tokens.use.direct"
SCOPES = f"openid profile email offline_access resource.invoke {PLAN_SCOPE}"
NEW_CLIENT = "dynamic_agent_client"  # the first sign-in: OpenAI registers the game for this account
APP_NAME = "Quill & Dice"
PORT = 1455  # the usual port for the answer; any other works too (only the port may change)
CALLBACK = "/auth/callback"
WAIT = 300  # seconds to wait for the player to sign in, in the browser
RENEW_BEFORE = 120  # renew the login when it has less than this many seconds left
TIMEOUT = 30
USAGE_PAGE = "https://chatgpt.com/settings/usage"
# Refresh errors that mean the login is gone for good: sign in again.
GONE = {"invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired",
        "refresh_token_invalidated", "refresh_token_reused"}

_lock = threading.Lock()  # one renewal at a time (the refresh token changes each time)


class SignInError(Exception):
    """Signing in didn't work: the reason in plain words for the player."""


class SignedOut(Exception):
    """There's no usable ChatGPT login (never signed in, signed out, or it ran out): sign in again."""


class TokenError(Exception):
    """OpenAI's sign-in server said no: the HTTP status and its error code."""

    def __init__(self, status: int, code: str, message: str = ""):
        super().__init__(f"HTTP {status}: {code} {message}".strip())
        self.status, self.code, self.message = status, code, message


# ── The saved login ─────────────────────────────────────────────────────────
def login_file() -> Path:
    return settings.FILE.parent / "chatgpt-login"


def load() -> dict:
    """The saved login (empty if there's none, or the file isn't readable)."""
    try:
        record = json.loads(login_file().read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return {}
    return record if isinstance(record, dict) else {}


def _save(record: dict) -> None:
    """Write the login so only the player's account can read it: a new file, then swapped in whole."""
    path = login_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=1)
        os.replace(temp, path)
    finally:
        with contextlib.suppress(OSError):
            temp.unlink()
    with contextlib.suppress(OSError):
        os.chmod(path, 0o600)


def signed_in() -> bool:
    return bool(load().get("refresh_token"))


def plan_allowed(record: dict | None = None) -> bool:
    """Whether the player let the game use their ChatGPT plan when they signed in."""
    record = load() if record is None else record
    return bool(record.get("refresh_token")) and PLAN_SCOPE in (record.get("scopes") or [])


def account() -> str:
    """The signed-in account's email (or "" if there's none)."""
    return str(load().get("email") or "")


def host_id(record: dict) -> str:
    """This computer's opaque id for OpenAI: made once, then kept (also after signing out)."""
    return str(record.get("host_id") or f"urn:uuid:{uuid.uuid4()}")


def mark_welcomed() -> None:
    """The "You're using your ChatGPT plan" message has been shown (it's shown once)."""
    record = load()
    if record:
        record["welcomed"] = True
        _save(record)


# ── Requests to OpenAI's sign-in server ─────────────────────────────────────
def _form(url: str, fields: dict, timeout: float = TIMEOUT) -> dict:
    """A form POST to the sign-in server. Raises TokenError (it said no) or ConnectionError (no answer)."""
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            said = json.loads(body)
        except ValueError:
            said = {}
        said = said if isinstance(said, dict) else {}
        code = said.get("error")
        if isinstance(code, dict):  # ({"error": {"code": ..., "message": ...}})
            code, message = code.get("code") or code.get("type") or "", code.get("message") or ""
        else:
            message = said.get("error_description") or said.get("detail") or body[:200]
        raise TokenError(e.code, str(code or ""), str(message)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ConnectionError(str(getattr(e, "reason", e))) from None
    if not raw.strip():
        return {}  # (revoking answers with an empty 200)
    try:
        out = json.loads(raw)
    except ValueError:
        raise ConnectionError("the sign-in server's answer wasn't JSON") from None
    return out if isinstance(out, dict) else {}


def _discovery() -> dict:
    """OpenAI's published sign-in addresses (for revoking), or {} if they can't be read."""
    try:
        with urllib.request.urlopen(DISCOVERY, timeout=TIMEOUT) as reply:
            out = json.loads(reply.read())
    except (OSError, ValueError, urllib.error.URLError):
        return {}
    return out if isinstance(out, dict) else {}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _claims(jwt: str) -> dict:
    """The middle part of a JWT, read (not verified)."""
    try:
        part = jwt.split(".")[1]
        out = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError, TypeError):
        return {}
    return out if isinstance(out, dict) else {}


def check_id_token(id_token: str, client_id: str, nonce: str | None, now: float | None = None) -> dict:
    """The ID token's claims, after checking it's from OpenAI, for this game, not expired, and (on a sign-in) for
    this attempt. Raises SignInError if not."""
    claims = _claims(id_token)
    now = time.time() if now is None else now
    aud = claims.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    if claims.get("iss") != ISSUER:
        raise SignInError("The sign-in answer didn't come from OpenAI. Try again.")
    if client_id not in auds:
        raise SignInError("The sign-in answer was meant for another app. Try again.")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - 60:
        raise SignInError("The sign-in answer had already run out. Check your computer's clock, and try again.")
    if nonce is not None and claims.get("nonce") != nonce:
        raise SignInError("The sign-in answer didn't match this sign-in. Try again.")
    if not claims.get("sub"):
        raise SignInError("The sign-in answer didn't say which account it was for. Try again.")
    return claims


def _keep_tokens(record: dict, tokens: dict, now: float) -> None:
    """Put a token answer into the login record (access, refresh and expiry together)."""
    record["access_token"] = str(tokens.get("access_token") or "")
    if tokens.get("refresh_token"):
        record["refresh_token"] = str(tokens["refresh_token"])
    if tokens.get("id_token"):
        record["id_token"] = str(tokens["id_token"])
    if isinstance(tokens.get("scope"), str):
        record["scopes"] = tokens["scope"].split()
    lasts = tokens.get("expires_in")
    record["expires_at"] = now + (float(lasts) if isinstance(lasts, (int, float)) else 3600)
    record["saved_at"] = now


# ── Signing in ──────────────────────────────────────────────────────────────
def authorize_url(record: dict, redirect: str, state: str, nonce: str, challenge: str) -> str:
    """The address the player's browser opens to sign in and approve the game."""
    client = record.get("client_id")
    query = {"client_id": client or NEW_CLIENT}
    if not client:
        query["agent_name_hint"] = APP_NAME  # (the first sign-in only)
    query["ext_agent_host_id"] = host_id(record)
    if client and record.get("id_token"):  # (signing in again: skip the account picker)
        query["id_token_hint"] = record["id_token"]
        if record.get("email"):
            query["login_hint"] = record["email"]
    query.update({"response_type": "code", "redirect_uri": redirect, "scope": SCOPES, "resource": RESOURCE,
                  "state": state, "nonce": nonce, "code_challenge_method": "S256", "code_challenge": challenge})
    return f"{AUTHORIZE}?{urllib.parse.urlencode(query, quote_via=urllib.parse.quote)}"


PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Quill &amp; Dice</title></head>
<body style="font-family:sans-serif;background:#1a1b26;color:#c0caf5;text-align:center;padding-top:15vh">
<h1>{title}</h1><p>{words}</p></body></html>"""


class _Answer(BaseHTTPRequestHandler):
    """Catches the browser coming back from OpenAI with the sign-in answer (on this computer only)."""

    def do_GET(self) -> None:  # (the name http.server calls)
        path, _, query = self.path.partition("?")
        if path != CALLBACK:
            self.send_error(404)
            return
        got = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
        if got.get("state") != self.server.expected_state:  # type: ignore[attr-defined]
            self._page("That sign-in link is out of date", "Go back to Quill &amp; Dice and try signing in again.")
            return
        self.server.answer = got  # type: ignore[attr-defined]
        if got.get("error"):
            self._page("Not signed in", "You can close this tab and go back to Quill &amp; Dice.")
        else:
            self._page("Signed in", "You can close this tab and go back to Quill &amp; Dice.")

    def _page(self, title: str, words: str) -> None:
        body = PAGE.format(title=title, words=words).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # (nothing printed: the address holds the one-time code)
        pass


def _listener() -> HTTPServer:
    """The answer's catcher, on 127.0.0.1: the usual port if it's free, otherwise any free one."""
    for port in (PORT, 0):
        try:
            server = HTTPServer(("127.0.0.1", port), _Answer)
        except OSError:
            continue
        server.timeout = 0.25
        return server
    raise SignInError("The game couldn't listen for the sign-in answer on this computer. Try again.")


def sign_in(open_page: Callable[[str], object] | None = None, wait: float = WAIT,
            cancelled: threading.Event | None = None, form: Callable[..., dict] | None = None) -> dict:
    """Sign in through the player's browser, and keep the login. Returns the saved login record. Raises SignInError
    with plain words if it doesn't work (declined, timed out, OpenAI said no)."""
    form = form or _form
    record = load()
    record["host_id"] = host_id(record)
    _save(record)  # (the computer's id is kept from before the first sign-in)
    try:
        return _sign_in_once(record, open_page, wait, cancelled, form)
    except _CodeRefused:
        # OpenAI's advice when a brand-new registration's code is refused: sign in once more with the game's new
        # id (no approval page this time, just the account picker).
        return _sign_in_once(load(), open_page, wait, cancelled, form)


class _CodeRefused(Exception):
    """OpenAI turned down the sign-in code (invalid_grant), which a fresh sign-in may fix."""


def _sign_in_once(record: dict, open_page: Callable[[str], object] | None, wait: float,
                  cancelled: threading.Event | None, form: Callable[..., dict]) -> dict:
    verifier = _b64url(secrets.token_bytes(48))
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    server = _listener()
    server.expected_state, server.answer = state, None  # type: ignore[attr-defined]
    redirect = f"http://127.0.0.1:{server.server_address[1]}{CALLBACK}"
    try:
        url = authorize_url(record, redirect, state, nonce, challenge)
        if not (open_page or webbrowser.open)(url):
            raise SignInError("The game couldn't open your browser. Check you have a default browser set, and try "
                              "again.")
        ends = time.monotonic() + wait
        while server.answer is None:  # type: ignore[attr-defined]
            if time.monotonic() > ends:
                raise SignInError("Signing in took too long, so the game stopped waiting. Try again.")
            if cancelled and cancelled.is_set():
                raise SignInError("Signing in was cancelled.")
            server.handle_request()
        answer: dict = server.answer  # type: ignore[attr-defined]
    finally:
        server.server_close()
    if answer.get("error"):
        if answer["error"] == "access_denied":
            raise SignInError("You're not signed in: Quill & Dice wasn't approved. If ChatGPT said a permission is "
                              "unavailable for your plan, it needs Go, Plus, Pro or Business (Free can't be used).")
        raise SignInError(f"ChatGPT didn't sign you in ({answer['error']}). Try again.")
    client = record.get("client_id")
    if client and answer.get("client_id") and answer["client_id"] != client:
        raise SignInError("The sign-in answer was for another registration of the game. Try again.")
    new = not client
    client = client or answer.get("client_id")
    if not client or not answer.get("code"):
        raise SignInError("The sign-in didn't finish (OpenAI sent no app id or code). Try again.")
    if new:  # (kept now, so the next sign-in uses it even if this one fails: OpenAI has registered the game)
        record["client_id"] = client
        _save(record)
    try:
        tokens = form(TOKEN, {"grant_type": "authorization_code", "client_id": client, "code": answer["code"],
                              "code_verifier": verifier, "redirect_uri": redirect, "resource": RESOURCE})
    except TokenError as e:
        said = f"{e.code or e.status}" + (f": {e.message[:150]}" if e.message else "")
        if e.code == "invalid_grant" and new:
            raise _CodeRefused(said) from None
        raise SignInError(f"OpenAI didn't finish the sign-in ({said}). Try again.") from None
    except ConnectionError:
        raise SignInError("The game couldn't reach OpenAI to finish signing in. Check your internet connection, "
                          "and try again.") from None
    if not tokens.get("access_token") or not tokens.get("refresh_token"):
        raise SignInError("OpenAI's answer was missing the login. Try again.")
    claims = check_id_token(str(tokens.get("id_token") or ""), client, nonce)
    now = time.time()
    record.update({"issuer": ISSUER, "client_id": client, "subject": claims["sub"],
                   "email": str(claims.get("email") or "")})
    if isinstance(answer.get("scope"), str) and not isinstance(tokens.get("scope"), str):
        tokens["scope"] = answer["scope"]
    _keep_tokens(record, tokens, now)
    _save(record)
    return record


# ── Using and renewing the login ────────────────────────────────────────────
def access_token(force: bool = False, form: Callable[..., dict] | None = None) -> str:
    """A working access token, renewed first if it's (nearly) run out. Raises SignedOut if there's no login, or
    it's gone for good; ConnectionError if OpenAI can't be reached to renew it."""
    with _lock:
        record = load()  # (read again: another of the game's windows may have renewed it already)
        if not record.get("refresh_token"):
            raise SignedOut
        left = float(record.get("expires_at") or 0) - time.time()
        if record.get("access_token") and left > RENEW_BEFORE and not force:
            return str(record["access_token"])
        try:
            tokens = (form or _form)(TOKEN, {"grant_type": "refresh_token", "client_id": record.get("client_id", ""),
                                             "refresh_token": record["refresh_token"], "resource": RESOURCE})
        except TokenError as e:
            if e.code in GONE or e.status == 401:
                _forget_tokens(record)
                raise SignedOut from None
            raise ConnectionError(f"OpenAI didn't renew the login ({e.code or e.status})") from None
        if not tokens.get("access_token"):
            raise ConnectionError("OpenAI's answer was missing the renewed login")
        _keep_tokens(record, tokens, time.time())
        _save(record)
        return str(record["access_token"])


def _forget_tokens(record: dict) -> None:
    """Drop the login itself, keeping who it was and the game's ids for signing in again."""
    for key in ("access_token", "refresh_token", "id_token", "expires_at", "scopes", "saved_at"):
        record.pop(key, None)
    _save(record)


def sign_out(form: Callable[..., dict] | None = None) -> bool:
    """Revoke the login at OpenAI, then forget it here. True if OpenAI confirmed it (otherwise it's still forgotten
    here, and the player can disconnect the game in ChatGPT's settings)."""
    with _lock:
        record = load()
        if not record.get("refresh_token"):
            return True
        where = _discovery().get("revocation_endpoint")
        confirmed = False
        if isinstance(where, str) and where.startswith(ISSUER + "/"):
            for attempt in range(3):
                try:
                    (form or _form)(where, {"token": record["refresh_token"], "token_type_hint": "refresh_token",
                                            "client_id": record.get("client_id", "")})
                    confirmed = True
                    break
                except TokenError as e:
                    if e.status < 500:
                        break
                except ConnectionError:
                    pass
                time.sleep(attempt + 1)
        _forget_tokens(record)
        return confirmed
