"""ChatGPT as the GM, paid for by the player's ChatGPT plan: signing in through the browser (a stand-in browser and
sign-in server), keeping and renewing the login, the GM's turns over the Responses API (a stand-in stream), OpenAI's
refusals in plain words, and the menu. conftest stops any real request to OpenAI."""

import base64
import hashlib
import json
import os
import threading
import time
import urllib.parse
import urllib.request

import pytest

from quill import chatgpt_login, gm_chatgpt, settings
from quill.character import premade
from quill.dice import Dice
from quill.gm import CUT_OFF, carry_over, claude_model, make_game_master, offline_reason
from quill.gm_chatgpt import ChatGPTError, ChatGPTGameMaster, chatgpt_problem
from quill.state import GameState
from quill.tui.app import DungeonApp
from tests.test_tui import (  # noqa: F401 - saves is a fixture
    check,
    run,
    saves,
    type_command,
)


def jwt(**claims) -> str:
    def part(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{part({'alg': 'RS256'})}.{part(claims)}.c2lnbmF0dXJl"


def signed_in(scopes=chatgpt_login.SCOPES, expires_in=3600, **extra) -> dict:
    record = {"host_id": "urn:uuid:1234", "client_id": "oaiapp_quill", "email": "hero@example.com",
              "subject": "user-1", "access_token": "access-1", "refresh_token": "refresh-1",
              "id_token": jwt(iss=chatgpt_login.ISSUER, aud="oaiapp_quill", sub="user-1", exp=time.time() + 3600),
              "scopes": scopes.split(), "expires_at": time.time() + expires_in, **extra}
    chatgpt_login._save(record)
    return record


# ── Signing in ──────────────────────────────────────────────────────────────
def query(url: str) -> dict:
    return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}


def test_the_first_sign_in_registers_the_game_and_asks_to_use_the_plan():
    q = query(chatgpt_login.authorize_url({"host_id": "urn:uuid:abc"}, "http://127.0.0.1:1455/auth/callback",
                                          "st", "no", "ch"))
    assert q["client_id"] == "dynamic_agent_client" and q["agent_name_hint"] == "Quill & Dice"
    assert q["ext_agent_host_id"] == "urn:uuid:abc" and q["resource"] == "https://api.openai.com/v1"
    assert "chatgpt.tokens.use.direct" in q["scope"].split() and "offline_access" in q["scope"].split()
    assert q["code_challenge_method"] == "S256" and q["redirect_uri"].startswith("http://127.0.0.1:")
    assert "id_token_hint" not in q and "login_hint" not in q


def test_signing_in_again_uses_the_games_own_id_and_skips_the_account_picker():
    record = {"host_id": "urn:uuid:abc", "client_id": "oaiapp_quill", "id_token": "old.token.x",
              "email": "hero@example.com"}
    q = query(chatgpt_login.authorize_url(record, "http://127.0.0.1:1455/auth/callback", "st", "no", "ch"))
    assert q["client_id"] == "oaiapp_quill" and "agent_name_hint" not in q
    assert q["id_token_hint"] == "old.token.x" and q["login_hint"] == "hero@example.com"


class Browser:
    """Stands in for the player's browser: signs in at OpenAI, then comes back to the game's address."""

    def __init__(self, answer=None, scope=chatgpt_login.SCOPES, state=None):
        self.answer, self.scope, self.state, self.url = answer, scope, state, None

    def __call__(self, url):
        self.url = url
        q = query(url)
        back = self.answer or {"code": "code-1", "state": self.state or q["state"], "scope": self.scope,
                               **({} if q["client_id"] != "dynamic_agent_client" else {"client_id": "oaiapp_quill"})}
        if "state" not in back:
            back["state"] = q["state"]
        target = q["redirect_uri"] + "?" + urllib.parse.urlencode(back)
        threading.Thread(target=lambda: urllib.request.urlopen(target, timeout=5).read(), daemon=True).start()
        return True


class SignInServer:
    """Stands in for OpenAI's sign-in server (token and revoke addresses)."""

    def __init__(self, browser, scope=chatgpt_login.SCOPES, **changes):
        self.browser, self.scope, self.changes, self.sent = browser, scope, changes, []

    def __call__(self, url, fields, timeout=None):
        self.sent.append((url, dict(fields)))
        nonce = query(self.browser.url)["nonce"]
        return {"access_token": "access-1", "refresh_token": "refresh-1", "token_type": "Bearer", "expires_in": 3600,
                "scope": self.scope, "id_token": jwt(**{"iss": chatgpt_login.ISSUER, "aud": "oaiapp_quill",
                                                        "sub": "user-1", "email": "hero@example.com",
                                                        "exp": time.time() + 3600, "nonce": nonce,
                                                        **self.changes})}


def test_signing_in_through_the_browser_keeps_a_private_login():
    browser = Browser()
    server = SignInServer(browser)
    record = chatgpt_login.sign_in(open_page=browser, wait=10, form=server)
    assert record["client_id"] == "oaiapp_quill" and record["email"] == "hero@example.com"
    assert chatgpt_login.plan_allowed() and chatgpt_login.account() == "hero@example.com"
    url, fields = server.sent[0]
    assert url == chatgpt_login.TOKEN and fields["grant_type"] == "authorization_code"
    assert fields["client_id"] == "oaiapp_quill" and fields["redirect_uri"] == query(browser.url)["redirect_uri"]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(fields["code_verifier"].encode()).digest()).rstrip(b"=")
    assert challenge.decode() == query(browser.url)["code_challenge"]  # (PKCE: only this sign-in can use the code)
    if os.name != "nt":
        assert chatgpt_login.login_file().stat().st_mode & 0o777 == 0o600
    host = record["host_id"]
    assert host.startswith("urn:uuid:")
    again = Browser()
    chatgpt_login.sign_in(open_page=again, wait=10, form=SignInServer(again))  # (again: the same computer id)
    assert query(again.url)["client_id"] == "oaiapp_quill"
    assert chatgpt_login.load()["host_id"] == host


def test_not_approving_the_game_signs_nobody_in():
    with pytest.raises(chatgpt_login.SignInError, match="wasn't approved.*Free can't"):
        chatgpt_login.sign_in(open_page=Browser(answer={"error": "access_denied"}), wait=10,
                              form=lambda *a, **k: pytest.fail("no code to exchange"))
    assert not chatgpt_login.signed_in()


def test_an_answer_from_another_sign_in_attempt_is_ignored():
    with pytest.raises(chatgpt_login.SignInError, match="too long"):
        chatgpt_login.sign_in(open_page=Browser(state="someone-elses"), wait=1.5,
                              form=lambda *a, **k: pytest.fail("never exchanged"))


def test_signing_in_without_allowing_the_plan_keeps_the_login_but_the_gm_cant_use_it():
    browser = Browser(scope="openid profile email")
    chatgpt_login.sign_in(open_page=browser, wait=10, form=SignInServer(browser, scope="openid profile email"))
    assert chatgpt_login.signed_in() and not chatgpt_login.plan_allowed()
    settings.set_value("backend", "chatgpt")
    gm = make_game_master(GameState(premade(), location="Road"), Dice())
    assert not gm.online and "wasn't allowed to use your ChatGPT plan" in offline_reason()


@pytest.mark.parametrize("change, words", [({"iss": "https://evil.example"}, "didn't come from OpenAI"),
                                           ({"aud": "oaiapp_other"}, "another app"),
                                           ({"nonce": "stale"}, "didn't match"),
                                           ({"exp": 1000}, "run out")])
def test_a_sign_in_answer_that_doesnt_check_out_is_refused(change, words):
    browser = Browser()
    with pytest.raises(chatgpt_login.SignInError, match=words):
        chatgpt_login.sign_in(open_page=browser, wait=10, form=SignInServer(browser, **change))
    assert not chatgpt_login.signed_in()


# ── Keeping the login fresh, and signing out ────────────────────────────────
def test_the_login_is_renewed_shortly_before_it_runs_out():
    signed_in(expires_in=3000)
    assert chatgpt_login.access_token(form=lambda *a, **k: pytest.fail("still fresh")) == "access-1"
    signed_in(expires_in=30)
    sent = []

    def server(url, fields, timeout=None):
        sent.append(fields)
        return {"access_token": "access-2", "refresh_token": "refresh-2", "expires_in": 3600,
                "scope": chatgpt_login.SCOPES}
    assert chatgpt_login.access_token(form=server) == "access-2"
    assert sent[0] == {"grant_type": "refresh_token", "client_id": "oaiapp_quill", "refresh_token": "refresh-1",
                       "resource": "https://api.openai.com/v1"}
    assert chatgpt_login.load()["refresh_token"] == "refresh-2"  # (it changes each time: the new one is kept)


def test_a_login_thats_gone_for_good_is_forgotten_but_a_network_hiccup_isnt():
    signed_in(expires_in=0)

    def down(*a, **k):
        raise chatgpt_login.TokenError(503, "", "busy")
    with pytest.raises(ConnectionError):
        chatgpt_login.access_token(form=down)
    assert chatgpt_login.signed_in()  # (kept: it may work in a minute)

    def gone(*a, **k):
        raise chatgpt_login.TokenError(400, "refresh_token_expired")
    with pytest.raises(chatgpt_login.SignedOut):
        chatgpt_login.access_token(form=gone)
    record = chatgpt_login.load()
    assert not chatgpt_login.signed_in() and record["client_id"] == "oaiapp_quill" and record["host_id"]


def test_signing_out_revokes_the_login_at_openai(monkeypatch):
    signed_in()
    monkeypatch.setattr(chatgpt_login, "_discovery",
                        lambda: {"revocation_endpoint": "https://auth.openai.com/oauth/revoke"})
    sent = []
    assert chatgpt_login.sign_out(form=lambda url, fields, timeout=None: sent.append((url, fields)) or {})
    assert sent == [("https://auth.openai.com/oauth/revoke", {"token": "refresh-1", "token_type_hint": "refresh_token",
                                                              "client_id": "oaiapp_quill"})]
    assert not chatgpt_login.signed_in() and chatgpt_login.load()["host_id"] == "urn:uuid:1234"


def test_signing_out_still_forgets_the_login_when_openai_cant_be_reached(monkeypatch):
    signed_in()
    monkeypatch.setattr(chatgpt_login, "_discovery", dict)
    monkeypatch.setattr(chatgpt_login.time, "sleep", lambda s: None)
    assert chatgpt_login.sign_out() is False and not chatgpt_login.signed_in()


# ── The GM's turns ──────────────────────────────────────────────────────────
def text_answer(text: str) -> list[dict]:
    item = {"type": "message", "id": "msg_1", "role": "assistant",
            "content": [{"type": "output_text", "text": text}]}
    half = len(text) // 2
    return [{"type": "response.output_item.added", "item": {"type": "message", "id": "msg_1"}},
            {"type": "response.output_text.delta", "delta": text[:half]},
            {"type": "response.output_text.delta", "delta": text[half:]},
            {"type": "response.output_item.done", "item": item},
            {"type": "response.completed", "response": {"output": [item], "usage": {"input_tokens": 9000}}}]


def tool_answer(name: str, args: dict, call="call_1", reasoning=False) -> list[dict]:
    item = {"type": "function_call", "id": "fc_1", "call_id": call, "namespace": "game", "name": name,
            "arguments": json.dumps(args), "status": "completed"}
    think = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "sealed"}
    return ([{"type": "response.output_item.done", "item": think}] if reasoning else []) + [
        {"type": "response.output_item.added", "item": {"type": "function_call", "id": "fc_1"}},
        {"type": "response.output_item.done", "item": item},
        {"type": "response.completed", "response": {"output": []}}]


class FakeOpenAI:
    """Answers each streamed request with the next answer in line (an exception is raised instead)."""

    def __init__(self, *answers, models=None):
        self.answers, self.sent, self.models, self.tokens = list(answers), [], models, []

    def stream(self, path, body, token):
        self.sent.append(json.loads(json.dumps(body)))
        self.tokens.append(token)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        yield from answer

    def get(self, path, token):
        return self.models or {"models": [{"slug": "gpt-6.1-sol", "display_name": "GPT-6.1 Sol",
                                           "visibility": "list"}]}

    def token(self, force=False):
        return "access-2" if force else "access-1"


def gm_with(*answers, state=None, model="gpt-6.1-sol", **kw):
    signed_in()
    fake = FakeOpenAI(*answers, **kw)
    gm = ChatGPTGameMaster(state or GameState(premade(), location="Road"), Dice(), model=model,
                           stream=fake.stream, get=fake.get, token=fake.token)
    return gm, fake


def test_a_turn_streams_the_story_and_runs_the_games_actions():
    gm, fake = gm_with(tool_answer("set_scene", {"location": "Millbrook mill"}),
                       text_answer("You reach the mill. What do you do?"))
    shown = []
    result = gm.turn("I walk to the mill.", on_text=shown.append)
    assert result.error is None and result.text == "You reach the mill. What do you do?"
    assert "".join(shown) == "You reach the mill. What do you do?" and gm.state.location == "Millbrook mill"
    kinds = [m.get("type") or m.get("role") for m in gm.state.chatgpt_history]
    assert kinds == ["user", "function_call", "function_call_output", "message"]
    assert gm.state.chatgpt_history[2]["call_id"] == "call_1" and gm.state.gm_connection == "chatgpt"
    body = fake.sent[0]
    assert body["store"] is False and body["stream"] is True and body["model"] == "gpt-6.1-sol"
    assert body["instructions"] and not any(i.get("role") == "system" for i in body["input"])
    assert body["tools"][0]["type"] == "namespace" and {t["type"] for t in body["tools"][0]["tools"]} == {"function"}
    resent = fake.sent[1]["input"][1]
    assert resent["type"] == "function_call" and "id" not in resent  # (OpenAI keeps nothing: no ids to point at)
    assert resent["namespace"] == "game" and gm.cost() is None


def test_the_models_reasoning_goes_back_within_the_turn_and_is_dropped_after():
    gm, fake = gm_with(tool_answer("set_scene", {"location": "Mill"}, reasoning=True), text_answer("You arrive."))
    gm.turn("Go.")
    assert any(i.get("type") == "reasoning" and i["encrypted_content"] == "sealed" for i in fake.sent[1]["input"])
    assert fake.sent[0]["include"] == ["reasoning.encrypted_content"]
    assert not any(m.get("type") == "reasoning" for m in gm.state.chatgpt_history)


def test_without_a_chosen_model_the_first_one_openai_lists_is_used_and_remembered():
    gm, fake = gm_with(text_answer("Hello."), model=None, models={"models": [
        {"slug": "gpt-hidden", "display_name": "Hidden", "visibility": "hide"},
        {"slug": "gpt-6.2-sol", "display_name": "GPT-6.2 Sol", "visibility": "list"}]})
    gm.turn("Hi.")
    assert fake.sent[0]["model"] == "gpt-6.2-sol" and gm.label == "GPT-6.2 Sol · your ChatGPT plan"
    again = ChatGPTGameMaster(GameState(premade()), Dice())
    assert again.model == "gpt-6.2-sol" and again.display == "GPT-6.2 Sol"  # (named in the top bar at once)


def test_a_gpt_model_in_the_settings_is_for_chatgpt_only():
    settings.set_value("model", "gpt-6.1-sol")
    assert gm_chatgpt.chosen_model() == "gpt-6.1-sol" and claude_model() is None
    settings.set_value("model", "gemini-3.8-flash")
    assert gm_chatgpt.chosen_model() is None and claude_model() is None
    settings.set_value("model", "claude-sonnet-5-5")
    assert claude_model() == "claude-sonnet-5-5"


def test_an_extra_openai_refuses_on_this_route_is_dropped_and_the_request_sent_again():
    refused = ChatGPTError(400, "subscription_sharing_unsupported_capability", "not supported", "reasoning.effort")
    gm, fake = gm_with(refused, text_answer("You arrive."))
    result = gm.turn("Go.")
    assert result.error is None and "reasoning" in fake.sent[0] and "reasoning" not in fake.sent[1]
    assert "reasoning" in gm._dropped  # (and left out from now on)


def test_a_login_that_just_ran_out_is_renewed_once():
    gm, fake = gm_with(ChatGPTError(401, "", "expired"), text_answer("You arrive."))
    assert gm.turn("Go.").error is None and fake.tokens == ["access-1", "access-2"]


def test_a_free_plan_is_told_plainly_and_the_turn_isnt_lost():
    not_eligible = ChatGPTError(403, "subscription_sharing_user_not_eligible", "Plan usage unavailable")
    gm, _ = gm_with(not_eligible)
    result = gm.turn("I open the door.")
    assert result.unheard and result.error_title == "Your ChatGPT plan can't be used here"
    assert "Free accounts can't be used" in result.error and gm.state.chatgpt_history == []


def test_the_usage_limit_points_to_chatgpts_usage_page():
    title, words = chatgpt_problem(ChatGPTError(429, "subscription_sharing_usage_limit_exceeded"))
    assert title == "ChatGPT usage limit reached" and "https://chatgpt.com/settings/usage" in words


def test_an_answer_cut_off_after_an_action_keeps_the_action():
    failed = [{"type": "response.failed", "response": {"error": {"code": "server_error", "message": "oops"}}}]
    gm, _ = gm_with(tool_answer("set_scene", {"location": "Mill"}), failed)
    result = gm.turn("Go.")
    assert result.error and not result.unheard and gm.state.location == "Mill"
    assert gm.state.chatgpt_history[-1]["content"][0]["text"] == CUT_OFF


def test_a_stream_that_stops_early_is_a_failure_not_an_empty_answer():
    gm, _ = gm_with([{"type": "response.output_text.delta", "delta": "You"}])
    result = gm.turn("Go.")
    assert result.unheard and result.error_title == "The GM's answer was cut off"


def test_being_signed_out_says_how_to_sign_in_again():
    title, words = chatgpt_problem(chatgpt_login.SignedOut())
    assert title == "Signed out of ChatGPT" and "/switchgm" in words


def test_server_sent_events_are_read_across_lines():
    lines = [b'event: response.output_text.delta\n', b'data: {"type":"response.output_text.delta",\n',
             b'data: "delta":"Hi"}\n', b'\n', b'data: [DONE]\n', b'\n']
    assert list(gm_chatgpt.sse(lines)) == [{"type": "response.output_text.delta", "delta": "Hi"}]


# ── Choosing ChatGPT, and the story moving to it ────────────────────────────
def test_a_story_moves_to_chatgpt_with_a_recap_and_is_saved_there(tmp_path):
    state = GameState(premade(), location="Road")
    state.gm_connection, state.local_history = "local", [{"role": "user", "content": "hi"}]
    state.add_log("gm", "You stand on the road.")
    gm, _ = gm_with(state=state)
    assert carry_over(state, gm) == "local"
    assert state.local_history == [] and state.gm_connection == "chatgpt" and "road" in state.story_summary.lower()
    state.chatgpt_history = [{"role": "user", "content": "hello"}]
    assert GameState.from_dict(json.loads(json.dumps(state.to_dict()))).chatgpt_history == state.chatgpt_history


def test_the_chatgpt_setting_picks_chatgpt_when_signed_in_and_says_how_when_not():
    settings.set_value("backend", "chatgpt")
    gm = make_game_master(GameState(premade(), location="Road"), Dice())
    assert not gm.online and "you're not signed in" in offline_reason()
    signed_in()
    assert isinstance(make_game_master(GameState(premade(), location="Road"), Dice()), ChatGPTGameMaster)


@pytest.fixture
def playing(saves):  # noqa: F811
    """Has played before (a story to carry on), with Claude as the GM."""
    GameState(premade(), location="Road").save()


def _screen(app):
    return (str(getattr(app.screen, "title_text", "")), list(getattr(app.screen, "options", [])))


def test_switchgm_offers_to_sign_in_with_chatgpt(playing):
    seen = []
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("3"), check(lambda a: seen.append(_screen(a))),
                       lambda a, p: p.press("escape")])
    assert seen[0] == ("Sign in with ChatGPT", ["Continue with ChatGPT", "Cancel"])
    assert settings.get("backend") is None  # (cancelled: nothing changed)


def test_picking_chatgpt_when_signed_in_switches_at_once_and_says_so_once(playing):
    signed_in()
    seen = []
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("3"), check(lambda a: seen.append(_screen(a))),
                       lambda a, p: p.press("enter"), lambda a, p: p.pause(0.2)])
    assert seen[0][0] == "You're using your ChatGPT plan" and settings.get("backend") == "chatgpt"
    run(DungeonApp(), [type_command("/switchgm"), lambda a, p: p.press("3"), lambda a, p: p.pause(0.2),
                       check(lambda a: seen.append(_screen(a)))])
    assert seen[1][0] != "You're using your ChatGPT plan"  # (the welcome is shown once)


def test_signout_signs_the_game_out(playing, monkeypatch):
    signed_in()
    monkeypatch.setattr(chatgpt_login, "_discovery", lambda: {"revocation_endpoint": "https://auth.openai.com/rv"})
    monkeypatch.setattr(chatgpt_login, "_form", lambda *a, **k: {})
    run(DungeonApp(), [type_command("/signout"), lambda a, p: p.pause(0.5)])
    assert not chatgpt_login.signed_in()


def test_settings_shows_whether_the_game_is_signed_in_to_chatgpt():
    from quill import commands

    def out():
        return "\n".join(e.text for e in commands.handle(GameState(premade()), Dice(), "/settings").events)
    assert "not signed in" in out()
    signed_in()
    assert "signed in as hero@example.com" in out()


def test_a_refused_code_on_the_first_sign_in_keeps_the_games_id_and_signs_in_again():
    browser = Browser()
    server = SignInServer(browser)
    calls = []

    def refuse_once(url, fields, timeout=None):
        calls.append(fields["client_id"])
        if len(calls) == 1:
            raise chatgpt_login.TokenError(400, "invalid_grant", "Invalid authorization code")
        return server(url, fields)

    record = chatgpt_login.sign_in(open_page=browser, wait=10, form=refuse_once)
    assert calls == ["oaiapp_quill", "oaiapp_quill"] and record["client_id"] == "oaiapp_quill"
    assert query(browser.url)["client_id"] == "oaiapp_quill"  # (the second time: the game's new id, no approval)
    assert chatgpt_login.plan_allowed()


def test_a_code_refused_twice_says_what_openai_said_and_keeps_the_games_id():
    def refuse(url, fields, timeout=None):
        raise chatgpt_login.TokenError(400, "invalid_grant", "Invalid authorization code")

    with pytest.raises(chatgpt_login.SignInError, match="invalid_grant: Invalid authorization code"):
        chatgpt_login.sign_in(open_page=Browser(), wait=10, form=refuse)
    assert chatgpt_login.load()["client_id"] == "oaiapp_quill" and not chatgpt_login.signed_in()


def test_optional_fields_stay_optional_for_chatgpt():
    """With strict on (OpenAI's default), ChatGPT filled every field and picked "prone" for a Persuasion check."""
    from quill import gm_chatgpt
    tools = gm_chatgpt.TOOLS[0]["tools"]
    assert tools and all(t["strict"] is False for t in tools)
