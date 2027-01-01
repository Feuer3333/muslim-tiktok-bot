"""One-time local OAuth 2.0 callback server to authorize your TikTok account safely."""

from __future__ import annotations

import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

from .config import Settings
from .tiktok_api import TikTokAPIError, TikTokClient


def run_oauth_login_flow(settings: Settings, scopes: tuple[str, ...]) -> None:
    """Start a local HTTP listener matching TIKTOK_REDIRECT_URI and save tokens."""
    client = TikTokClient(settings)
    auth = client.build_authorization_url(scopes=scopes)
    parsed_redirect = urllib.parse.urlparse(settings.tiktok_redirect_uri)
    host = parsed_redirect.hostname or "localhost"
    port = parsed_redirect.port or 8765
    expected_path = parsed_redirect.path or "/callback"

    result_holder: dict[str, str] = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            req_url = urllib.parse.urlparse(self.path)
            if req_url.path.rstrip("/") != expected_path.rstrip("/"):
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"Not Found")
                return

            qs = urllib.parse.parse_qs(req_url.query)
            error = qs.get("error", [""])[0]
            state = qs.get("state", [""])[0]
            code = qs.get("code", [""])[0]

            if error:
                result_holder["error"] = f"{error}: {qs.get('error_description', [''])[0]}"
                self._send_html(400, f"<h2>TikTok Authorization Failed</h2><p>{result_holder['error']}</p>")
                return

            if state != auth["state"]:
                result_holder["error"] = "CSRF state mismatch."
                self._send_html(400, "<h2>Security Error</h2><p>State parameter mismatch.</p>")
                return

            if not code:
                result_holder["error"] = "Missing authorization code."
                self._send_html(400, "<h2>Missing Code</h2><p>No OAuth code received from TikTok.</p>")
                return

            result_holder["code"] = code
            self._send_html(
                200,
                "<h2>TikTok Connected!</h2>"
                "<p>Authorization received. You can close this browser tab and return to your terminal.</p>",
            )

        def _send_html(self, status: int, body: str) -> None:
            html = f"<!doctype html><html><body style='font-family:sans-serif;padding:40px'>{body}</body></html>"
            encoded = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    print("\n=== TikTok OAuth 2.0 Authorization ===")
    print("1. Open this URL in your browser and approve your TikTok account:\n")
    print(f"   {auth['url']}\n")
    print(f"2. Waiting for callback on http://{host}:{port}{expected_path} ...\n")

    server = HTTPServer((host, port), CallbackHandler)
    try:
        while "code" not in result_holder and "error" not in result_holder:
            server.handle_request()
    finally:
        server.server_close()

    if "error" in result_holder:
        raise TikTokAPIError(f"OAuth callback error: {result_holder['error']}")

    tokens = client.exchange_code_for_token(result_holder["code"], code_verifier=auth["code_verifier"])
    print(f"Success! Saved TikTok OAuth tokens to: {client.token_file}")
    print(f"Open ID: {tokens.open_id or '(none)'} | Scopes: {tokens.scope}")
