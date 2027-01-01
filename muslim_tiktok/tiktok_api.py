"""Official TikTok Content Posting API v2 & OAuth 2.0 (PKCE) Client.

Implements TikTok's official endpoints:
  - OAuth Authorize: https://www.tiktok.com/v2/auth/authorize/
  - OAuth Token / Refresh: https://open.tiktokapis.com/v2/oauth/token/
  - Query Creator Info: https://open.tiktokapis.com/v2/post/publish/creator_info/query/
  - Draft / Inbox Upload: https://open.tiktokapis.com/v2/post/publish/inbox/video/init/
  - Direct Post (with is_aigc): https://open.tiktokapis.com/v2/post/publish/video/init/
  - Publish Status Fetch: https://open.tiktokapis.com/v2/post/publish/status/fetch/

Notes on TikTok Rules:
  - Unaudited apps can only Direct Post with privacy_level="SELF_ONLY" (private).
    Once your app passes TikTok's audit in the Developer Portal, switch
    TIKTOK_PRIVACY_LEVEL=PUBLIC_TO_EVERYONE.
  - Draft / Inbox mode (video.upload) sends videos directly to your TikTok inbox
    so you can quickly preview, add trending halal/ambient audio, and publish.
  - Direct Post automatically sends post_info.is_aigc=True for AI disclosure.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import Settings

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
API_BASE = "https://open.tiktokapis.com"
TOKEN_URL = f"{API_BASE}/v2/oauth/token/"
CREATOR_INFO_URL = f"{API_BASE}/v2/post/publish/creator_info/query/"
INBOX_INIT_URL = f"{API_BASE}/v2/post/publish/inbox/video/init/"
DIRECT_INIT_URL = f"{API_BASE}/v2/post/publish/video/init/"
STATUS_FETCH_URL = f"{API_BASE}/v2/post/publish/status/fetch/"

MAX_SINGLE_CHUNK_BYTES = 10 * 1024 * 1024  # 10 MB (larger files split into fast 5 MB chunks)
MULTI_CHUNK_BYTES = 5 * 1024 * 1024        # 5 MB (TikTok official min chunk size: 5 MB)


class TikTokAPIError(RuntimeError):
    """Raised when TikTok API returns an HTTP or structured error."""

    def __init__(self, message: str, code: str = "", status_code: int = 0, payload: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.payload = payload or {}


@dataclass
class ChunkPlan:
    video_size: int
    chunk_size: int
    total_chunk_count: int
    ranges: list[tuple[int, int]]  # inclusive (start, end) byte indices


def compute_upload_chunks(video_size: int) -> ChunkPlan:
    """Compute TikTok-compliant FILE_UPLOAD chunk geometry.

    TikTok rules:
      - Single chunk if file <= 64 MB (chunk_size == video_size, total_chunk_count == 1).
      - Multi-chunk: each chunk 5MB..64MB; total_chunk_count = floor(video_size / chunk_size),
        with trailing remainder appended to the final chunk (must be <= 128 MB).
    """
    if video_size <= 0:
        raise ValueError("Video file is empty (0 bytes).")

    if video_size <= MAX_SINGLE_CHUNK_BYTES:
        return ChunkPlan(
            video_size=video_size,
            chunk_size=video_size,
            total_chunk_count=1,
            ranges=[(0, video_size - 1)],
        )

    chunk_size = MULTI_CHUNK_BYTES
    total_chunks = video_size // chunk_size
    ranges: list[tuple[int, int]] = []
    for idx in range(total_chunks):
        start = idx * chunk_size
        end = (video_size - 1) if idx == total_chunks - 1 else (start + chunk_size - 1)
        ranges.append((start, end))

    return ChunkPlan(
        video_size=video_size,
        chunk_size=chunk_size,
        total_chunk_count=total_chunks,
        ranges=ranges,
    )


def generate_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) using hex-encoded SHA256 per TikTok Desktop Login Kit."""
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = hashlib.sha256(verifier.encode("ascii")).hexdigest()
    return verifier, challenge


@dataclass
class OAuthTokens:
    access_token: str
    refresh_token: str
    expires_at: float
    refresh_expires_at: float
    open_id: str = ""
    scope: str = ""

    def is_access_expired(self, skew_sec: int = 300) -> bool:
        return time.time() >= (self.expires_at - skew_sec)

    def to_dict(self) -> dict[str, Any]:
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_at": self.expires_at,
            "refresh_expires_at": self.refresh_expires_at,
            "open_id": self.open_id,
            "scope": self.scope,
        }

    @classmethod
    def from_token_response(cls, data: dict[str, Any]) -> "OAuthTokens":
        now = time.time()
        return cls(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_at=now + float(data.get("expires_in", 86400)),
            refresh_expires_at=now + float(data.get("refresh_expires_in", 31536000)),
            open_id=data.get("open_id", ""),
            scope=data.get("scope", ""),
        )


class TikTokClient:
    """Official TikTok Content Posting API v2 Client."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.token_file = settings.tiktok_token_file

    # ------------------------------------------------------------------
    # OAuth 2.0 + Token Lifecycle
    # ------------------------------------------------------------------
    @staticmethod
    def _is_loopback_uri(uri: str) -> bool:
        host = (urllib.parse.urlparse(uri).hostname or "").lower()
        return host in ("localhost", "127.0.0.1")

    def build_authorization_url(
        self,
        scopes: tuple[str, ...] = ("user.info.basic", "video.upload", "video.publish"),
    ) -> dict[str, str]:
        """Generate OAuth 2.0 authorization URL (Web flow for HTTPS, PKCE Desktop flow for loopback)."""
        if not self.settings.tiktok_client_key:
            raise TikTokAPIError("TIKTOK_CLIENT_KEY is not set in environment or .env")

        state = secrets.token_urlsafe(24)
        params: dict[str, str] = {
            "client_key": self.settings.tiktok_client_key,
            "scope": ",".join(scopes),
            "response_type": "code",
            "redirect_uri": self.settings.tiktok_redirect_uri,
            "state": state,
        }
        verifier = ""
        if self._is_loopback_uri(self.settings.tiktok_redirect_uri):
            verifier, challenge = generate_pkce_pair()
            params["code_challenge"] = challenge
            params["code_challenge_method"] = "S256"

        url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
        return {"url": url, "state": state, "code_verifier": verifier}

    def exchange_code_for_token(self, code: str, code_verifier: str | None = None) -> OAuthTokens:
        """Exchange OAuth authorization code for access + refresh tokens."""
        form: dict[str, str] = {
            "client_key": self.settings.tiktok_client_key,
            "client_secret": self.settings.tiktok_client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": self.settings.tiktok_redirect_uri,
        }
        if code_verifier:
            form["code_verifier"] = code_verifier

        data = self._post_form(TOKEN_URL, form)
        if "access_token" not in data:
            raise TikTokAPIError(f"Token exchange failed: {data.get('error_description', data)}", payload=data)
        tokens = OAuthTokens.from_token_response(data)
        self.save_tokens(tokens)
        return tokens

    def refresh_access_token(self, refresh_token: str) -> OAuthTokens:
        """Refresh a 24h access token using the 365-day refresh token."""
        form = {
            "client_key": self.settings.tiktok_client_key,
            "client_secret": self.settings.tiktok_client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
        data = self._post_form(TOKEN_URL, form)
        if "access_token" not in data:
            raise TikTokAPIError(f"Token refresh failed: {data.get('error_description', data)}", payload=data)
        tokens = OAuthTokens.from_token_response(data)
        self.save_tokens(tokens)
        return tokens

    def load_tokens(self) -> OAuthTokens | None:
        if not self.token_file.is_file():
            return None
        raw = json.loads(self.token_file.read_text(encoding="utf-8"))
        return OAuthTokens(**raw)

    def save_tokens(self, tokens: OAuthTokens) -> None:
        self.token_file.parent.mkdir(parents=True, exist_ok=True)
        self.token_file.write_text(json.dumps(tokens.to_dict(), indent=2), encoding="utf-8")
        try:
            os.chmod(self.token_file, 0o600)
        except OSError:
            pass

    def get_valid_access_token(self) -> str:
        """Return a valid access token, refreshing automatically when needed."""
        # Allow CI / GitHub Actions to pass a fresh refresh token via env var
        env_access = os.getenv("TIKTOK_ACCESS_TOKEN", "")
        env_refresh = os.getenv("TIKTOK_REFRESH_TOKEN", "")

        tokens = self.load_tokens()
        if tokens is None and env_refresh and self.settings.tiktok_client_key and self.settings.tiktok_client_secret:
            tokens = self.refresh_access_token(env_refresh)
        elif tokens is None and env_access:
            return env_access
        elif tokens is None:
            raise TikTokAPIError(
                f"No TikTok OAuth tokens found at {self.token_file}. "
                "Run `python -m muslim_tiktok.pipeline auth-server` to authorize your TikTok account."
            )

        if tokens.is_access_expired():
            tokens = self.refresh_access_token(tokens.refresh_token)
        return tokens.access_token

    # ------------------------------------------------------------------
    # Content Posting API v2 Operations
    # ------------------------------------------------------------------
    def query_creator_info(self, access_token: str | None = None) -> dict[str, Any]:
        """Fetch creator posting options (mandatory before Direct Post)."""
        token = access_token or self.get_valid_access_token()
        resp = self._post_json(CREATOR_INFO_URL, {}, token)
        return resp.get("data", {})

    def upload_video_draft(
        self,
        video_path: Path,
        poll_timeout_sec: int = 180,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Upload a local MP4 to the creator's TikTok Inbox as a Draft (video.upload scope)."""
        video_size = video_path.stat().st_size
        plan = compute_upload_chunks(video_size)

        init_body = {
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": plan.video_size,
                "chunk_size": plan.chunk_size,
                "total_chunk_count": plan.total_chunk_count,
            }
        }
        if dry_run:
            return {
                "dry_run": True,
                "mode": "draft",
                "endpoint": INBOX_INIT_URL,
                "payload": init_body,
                "chunks": len(plan.ranges),
            }

        token = self.get_valid_access_token()
        init_resp = self._post_json(INBOX_INIT_URL, init_body, token)
        data = init_resp.get("data", {})
        publish_id = data["publish_id"]
        upload_url = data["upload_url"]

        self._upload_chunks(video_path, upload_url, plan)
        status = self.wait_for_publish_status(publish_id, token, timeout_sec=poll_timeout_sec)
        return {"mode": "draft", "publish_id": publish_id, "status": status}

    def post_video_direct(
        self,
        video_path: Path,
        title: str,
        privacy_level: str | None = None,
        is_aigc: bool | None = None,
        disable_comment: bool = False,
        disable_duet: bool = False,
        disable_stitch: bool = False,
        poll_timeout_sec: int = 180,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Directly publish a local MP4 to TikTok (video.publish scope) with AIGC disclosure."""
        video_size = video_path.stat().st_size
        plan = compute_upload_chunks(video_size)
        chosen_privacy = privacy_level or self.settings.tiktok_privacy_level
        aigc_flag = self.settings.tiktok_is_aigc if is_aigc is None else is_aigc

        init_body = {
            "post_info": {
                "title": title[:2200],
                "privacy_level": chosen_privacy,
                "disable_duet": disable_duet,
                "disable_comment": disable_comment,
                "disable_stitch": disable_stitch,
                "is_aigc": aigc_flag,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": plan.video_size,
                "chunk_size": plan.chunk_size,
                "total_chunk_count": plan.total_chunk_count,
            },
        }
        if dry_run:
            return {
                "dry_run": True,
                "mode": "direct",
                "endpoint": DIRECT_INIT_URL,
                "payload": init_body,
                "chunks": len(plan.ranges),
            }

        token = self.get_valid_access_token()

        # Mandatory step: query creator info & verify requested privacy_level is allowed
        creator_info = self.query_creator_info(access_token=token)
        allowed_privacy = creator_info.get("privacy_level_options", [])
        if allowed_privacy and chosen_privacy not in allowed_privacy:
            raise TikTokAPIError(
                f"Privacy level '{chosen_privacy}' is not permitted for this account. "
                f"Allowed options: {allowed_privacy}. (Unaudited apps must use SELF_ONLY.)",
                code="privacy_level_option_mismatch",
            )

        init_resp = self._post_json(DIRECT_INIT_URL, init_body, token)
        data = init_resp.get("data", {})
        publish_id = data["publish_id"]
        upload_url = data["upload_url"]

        self._upload_chunks(video_path, upload_url, plan)
        status = self.wait_for_publish_status(publish_id, token, timeout_sec=poll_timeout_sec)
        return {"mode": "direct", "publish_id": publish_id, "status": status}

    def fetch_publish_status(self, publish_id: str, access_token: str | None = None) -> dict[str, Any]:
        token = access_token or self.get_valid_access_token()
        resp = self._post_json(STATUS_FETCH_URL, {"publish_id": publish_id}, token)
        return resp.get("data", {})

    def wait_for_publish_status(
        self,
        publish_id: str,
        access_token: str,
        timeout_sec: int = 180,
        poll_interval_sec: float = 4.0,
    ) -> dict[str, Any]:
        deadline = time.time() + timeout_sec
        last_status: dict[str, Any] = {}
        while time.time() < deadline:
            last_status = self.fetch_publish_status(publish_id, access_token=access_token)
            state = last_status.get("status", "")
            if state in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
                return last_status
            if state == "FAILED":
                reason = last_status.get("fail_reason", "unknown_error")
                raise TikTokAPIError(f"TikTok processing failed: {reason}", code=reason, payload=last_status)
            time.sleep(poll_interval_sec)
        return last_status

    # ------------------------------------------------------------------
    # Low-level HTTP helpers (stdlib urllib — zero extra dependencies)
    # ------------------------------------------------------------------
    def _upload_chunks(self, video_path: Path, upload_url: str, plan: ChunkPlan) -> None:
        total_chunks = len(plan.ranges)
        with video_path.open("rb") as fh:
            for idx, (start, end) in enumerate(plan.ranges, start=1):
                fh.seek(start)
                chunk = fh.read(end - start + 1)
                mb = len(chunk) / (1024 * 1024)
                headers = {
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {start}-{end}/{plan.video_size}",
                }
                last_exc: Exception | None = None
                for attempt in range(1, 4):
                    print(
                        f"[TikTok] Uploading chunk {idx}/{total_chunks} ({mb:.1f} MB, attempt {attempt}/3)...",
                        flush=True,
                    )
                    req = urllib.request.Request(upload_url, data=chunk, headers=headers, method="PUT")
                    try:
                        with urllib.request.urlopen(req, timeout=300) as resp:
                            if resp.status not in (200, 201, 206):
                                raise TikTokAPIError(
                                    f"Chunk upload returned unexpected HTTP {resp.status}",
                                    status_code=resp.status,
                                )
                        last_exc = None
                        break
                    except urllib.error.HTTPError as exc:
                        body = exc.read().decode("utf-8", errors="replace")
                        raise TikTokAPIError(
                            f"Chunk upload HTTP {exc.code}: {body}",
                            status_code=exc.code,
                        ) from exc
                    except (TimeoutError, urllib.error.URLError, OSError) as exc:
                        last_exc = exc
                        if attempt < 3:
                            print(f"[TikTok] Chunk {idx} timed out ({exc}), retrying in {attempt * 3}s...", flush=True)
                            time.sleep(attempt * 3)
                if last_exc is not None:
                    raise TikTokAPIError(f"Chunk {idx}/{total_chunks} upload failed after 3 attempts: {last_exc}") from last_exc

    def _post_form(self, url: str, form: dict[str, str]) -> dict[str, Any]:
        encoded = urllib.parse.urlencode(form).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"},
            method="POST",
        )
        return self._execute_json_request(req)

    def _post_json(self, url: str, body: dict[str, Any], access_token: str) -> dict[str, Any]:
        encoded = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            method="POST",
        )
        data = self._execute_json_request(req)
        err = data.get("error", {})
        if isinstance(err, dict) and err.get("code") not in (None, "", "ok"):
            raise TikTokAPIError(
                f"TikTok API error [{err.get('code')}]: {err.get('message', '')}",
                code=str(err.get("code")),
                payload=data,
            )
        return data

    def _execute_json_request(self, req: urllib.request.Request) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(body)
            except ValueError:
                parsed = {"raw": body}
            raise TikTokAPIError(
                f"TikTok HTTP {exc.code}: {parsed}",
                status_code=exc.code,
                payload=parsed,
            ) from exc
        except urllib.error.URLError as exc:
            raise TikTokAPIError(f"Network error calling TikTok API: {exc.reason}") from exc
