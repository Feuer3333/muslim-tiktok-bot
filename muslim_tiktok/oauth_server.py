"""One-time OAuth 2.0 helper supporting both HTTPS Web callback (GitHub Pages) and local loopback server."""

from __future__ import annotations

import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from .config import Settings
from .tiktok_api import TikTokAPIError, TikTokClient


def extract_code_from_input(user_input: str) -> str:
    """Accept either a raw authorization code or a full callback URL containing ?code=..."""
    cleaned = user_input.strip()
    if not cleaned:
        return ""
    if "code=" in cleaned:
        parsed = urllib.parse.urlparse(cleaned)
        qs = urllib.parse.parse_qs(parsed.query)
        if qs.get("code"):
            return qs["code"][0].strip()
    return cleaned


def run_oauth_login_flow(settings: Settings, scopes: tuple[str, ...]) -> None:
    """Run TikTok OAuth login (automatically chooses Web HTTPS paste flow or local Desktop server)."""
    client = TikTokClient(settings)
    auth = client.build_authorization_url(scopes=scopes)
    parsed_redirect = urllib.parse.urlparse(settings.tiktok_redirect_uri)
    host = (parsed_redirect.hostname or "").lower()

    print("\n=== TikTok OAuth 2.0 Verbindung ===")
    print("1. Dieser Link wird im Browser geöffnet (oder kopiere ihn manuell):\n")
    print(f"   {auth['url']}\n")

    try:
        webbrowser.open(auth["url"])
    except Exception:
        pass

    # HTTPS Web Redirect URI (e.g. GitHub Pages callback.html) -> zero firewall/localhost issues!
    if host not in ("localhost", "127.0.0.1"):
        print("2. Klicke bei TikTok auf 'Autorisieren / Erlauben'.")
        print("3. Auf der nächsten Seite siehst du deinen Code + einen 'Copy Code'-Button.")
        raw = input("\n4. Füge den Code (oder die komplette Browser-URL) hier ein und drücke Enter: ")
        code = extract_code_from_input(raw)
        if not code:
            raise TikTokAPIError("Kein Autorisierungscode eingegeben.")
        tokens = client.exchange_code_for_token(code, code_verifier=auth["code_verifier"] or None)
        print(f"\nErfolgreich verbunden! Token gespeichert in: {client.token_file}")
        print(f"Open ID: {tokens.open_id or '(none)'} | Scopes: {tokens.scope}")
        return

    # Loopback Desktop Redirect URI -> start temporary local HTTP server
    port = parsed_redirect.port or 8765
    expected_path = parsed_redirect.path or "/callback/"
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
                "<p>Authorization received. You can close this browser tab and return to CMD.</p>",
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

    print(f"2. Warte auf Rückleitung auf http://{host}:{port}{expected_path} ...\n")
    server = HTTPServer((host, port), CallbackHandler)
    try:
        while "code" not in result_holder and "error" not in result_holder:
            server.handle_request()
    finally:
        server.server_close()

    if "error" in result_holder:
        raise TikTokAPIError(f"OAuth callback error: {result_holder['error']}")

    tokens = client.exchange_code_for_token(result_holder["code"], code_verifier=auth["code_verifier"] or None)
    print(f"\nErfolgreich verbunden! Token gespeichert in: {client.token_file}")
    print(f"Open ID: {tokens.open_id or '(none)'} | Scopes: {tokens.scope}")
