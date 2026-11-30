"""A pretend GitHub on your own computer, for trying the game's update check without the internet.

It answers the one question the game asks GitHub ("what's the latest release?") the way GitHub does, and serves
a small changelog page for the "View changelog" button. Nothing leaves your computer.

Try it:

    python tools/pretend_github.py 0.2.0            # in one terminal: pretend 0.2.0 is out

then, in another terminal, start the game pointed at it (the command is printed when this starts):

    QUILL_UPDATE_URL=http://127.0.0.1:8765/repos/reveler-hub/Quill-and-Dice/releases/latest python -m quill

Add QUILL_UPDATE_EVERY=10 to check every 10 seconds instead of every hour. To see what happens with no internet,
stop this with Ctrl+C. Restart it with a higher number (0.3.0) to see that "Not now" only covers one version, or
with --none to pretend nothing has been released yet. QUILL_SAVES=/some/folder keeps the "already told you"
note away from your real saves folder.
"""

from __future__ import annotations

import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = "reveler-hub/Quill-and-Dice"


def make_server(version: str | None, port: int = 8765, quiet: bool = False) -> ThreadingHTTPServer:
    """A server pretending `version` is the latest release (None: no release yet). port=0 picks a free one."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # (the name http.server uses)
            host = f"http://127.0.0.1:{self.server.server_address[1]}"
            if self.path == f"/repos/{REPO}/releases/latest" and version:
                body = json.dumps({
                    "tag_name": f"v{version}", "name": f"Quill & Dice {version}", "draft": False,
                    "prerelease": False, "html_url": f"{host}/{REPO}/releases/tag/v{version}",
                    "body": f"Pretend changes in {version}.",
                }).encode()
                self._send(200, "application/json", body, f"the game checked: told it {version} is out")
            elif self.path == f"/{REPO}/releases/tag/v{version}":
                page = (f"<!doctype html><title>Quill &amp; Dice {html.escape(version)}</title>"
                        f"<h1>Quill &amp; Dice {html.escape(version)} (pretend)</h1>"
                        "<p>This is the pretend changelog page. On the real GitHub, this is the release page "
                        "with its notes.</p>").encode()
                self._send(200, "text/html; charset=utf-8", page, "the changelog page was opened")
            else:  # what GitHub says when there's no release yet
                self._send(404, "application/json", b'{"message": "Not Found"}', "the game checked: no release")

        def _send(self, code, kind, body, note):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            if not quiet:
                print(f"  {note}", flush=True)

        def log_message(self, *args):  # (the notes above say it more plainly)
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pretend GitHub, for testing the update check offline.")
    parser.add_argument("version", nargs="?", default="0.2.0", help="the version to pretend is out (default 0.2.0)")
    parser.add_argument("--none", action="store_true", help="pretend there's no release yet")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = make_server(None if args.none else args.version.lstrip("v"), args.port)
    port = server.server_address[1]
    print(f"Pretend GitHub is up, saying {'nothing is released yet' if args.none else args.version + ' is out'}.")
    print("Start the game against it with:\n")
    print(f"    QUILL_UPDATE_URL=http://127.0.0.1:{port}/repos/{REPO}/releases/latest QUILL_UPDATE_EVERY=10 "
          "python -m quill\n")
    print("Ctrl+C stops it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
