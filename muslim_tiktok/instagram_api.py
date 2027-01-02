"""Official Instagram Reels Publishing API client (Meta Instagram Platform).

Supports both official Meta API configurations:
  1. Instagram API with Instagram Login (`graph.instagram.com/v25.0`, default):
     - Simplest setup: ONLY needs an Instagram Creator/Business account + Meta App
       (NO Facebook Page required, NO App Review needed for your own account!)
     - Auto-discovers your Instagram User ID via `/me`
     - Automatically stages the local MP4 to an expiring public HTTPS URL
       (`tmpfiles.org` -> `litterbox.catbox.moe` 1h fallback, or custom `--video-url`)
     - Creates a `REELS` container, polls `status_code` until `FINISHED`, and calls `media_publish`
     - Supports 60-day long-lived token refresh (`refresh_access_token`)
  2. Instagram API with Facebook Login (`graph.facebook.com/v25.0` + `rupload.facebook.com`):
     - Optional direct local resumable upload (`INSTAGRAM_AUTH_MODE=facebook`)
"""

from __future__ import annotations

import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from .config import Settings

DEFAULT_GRAPH_VERSION = "v25.0"
INSTAGRAM_GRAPH_BASE = f"https://graph.instagram.com/{DEFAULT_GRAPH_VERSION}"
FACEBOOK_GRAPH_BASE = f"https://graph.facebook.com/{DEFAULT_GRAPH_VERSION}"
FACEBOOK_RUPLOAD_BASE = f"https://rupload.facebook.com/ig-api-upload/{DEFAULT_GRAPH_VERSION}"


class InstagramAPIError(RuntimeError):
    """Structured error raised when Meta Instagram Graph API returns an error."""

    def __init__(self, message: str, code: str = "", status: int = 0, payload: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.status = status
        self.payload = payload or {}


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    form_body: dict[str, str] | None = None,
    raw_body: bytes | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    req_headers = {"User-Agent": "SakinaDeenBot/5.0"}
    if headers:
        req_headers.update(headers)

    data: bytes | None = raw_body
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    elif form_body is not None:
        data = urllib.parse.urlencode(form_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except ValueError:
            parsed = {"raw": body}
        err = parsed.get("error", {}) if isinstance(parsed, dict) else {}
        err_msg = err.get("message") or parsed.get("message") or body or str(exc)
        err_code = str(err.get("code") or exc.code)
        raise InstagramAPIError(
            f"Instagram API HTTP {exc.code} (code={err_code}): {err_msg}",
            code=err_code,
            status=exc.code,
            payload=parsed if isinstance(parsed, dict) else {"raw": body},
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise InstagramAPIError(f"Instagram API network error: {exc}") from exc


def _multipart_upload(
    url: str,
    field_name: str,
    file_path: Path,
    extra_fields: dict[str, str] | None = None,
    timeout: int = 180,
) -> str:
    """Upload a local file via standard-library multipart/form-data (no external dependencies)."""
    boundary = f"----SakinaDeenBoundary{uuid.uuid4().hex}"
    mime_type = mimetypes.guess_type(str(file_path))[0] or "video/mp4"
    file_bytes = file_path.read_bytes()

    parts: list[bytes] = []
    for k, v in (extra_fields or {}).items():
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{k}"\r\n\r\n'
            f"{v}\r\n".encode("utf-8")
        )
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{file_path.name}"\r\n'
        f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8")
    )
    parts.append(file_bytes)
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
            "User-Agent": "SakinaDeenBot/5.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace").strip()


def stage_video_to_temp_https_url(video_path: Path) -> str:
    """Stage a local MP4 to an expiring public HTTPS URL so Meta's servers can fetch it.

    Tries:
      1. tmpfiles.org (direct `/dl/` URL, auto-expires after 60 minutes)
      2. litterbox.catbox.moe (1-hour auto-expiring temporary host)
    """
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    errors: list[str] = []

    # Provider 1: tmpfiles.org (60-minute auto-expiry)
    try:
        print(f"[Instagram] Staging {video_path.name} to temporary HTTPS host (tmpfiles.org)...", flush=True)
        raw = _multipart_upload("https://tmpfiles.org/api/v1/upload", "file", video_path)
        parsed = json.loads(raw)
        page_url = str(parsed.get("data", {}).get("url", "")).strip()
        if page_url:
            # Convert https://tmpfiles.org/12345/video.mp4 -> https://tmpfiles.org/dl/12345/video.mp4
            direct_url = page_url.replace("http://", "https://").replace("tmpfiles.org/", "tmpfiles.org/dl/", 1)
            print(f"[Instagram] Staged public URL ready: {direct_url}", flush=True)
            return direct_url
        errors.append(f"tmpfiles.org unexpected response: {raw[:120]}")
    except Exception as exc:
        errors.append(f"tmpfiles.org failed: {exc}")

    # Provider 2: litterbox.catbox.moe (1-hour auto-expiry)
    try:
        print(f"[Instagram] Trying fallback temporary HTTPS host (litterbox.catbox.moe)...", flush=True)
        url_resp = _multipart_upload(
            "https://litterbox.catbox.moe/resources/internals/api.php",
            "fileToUpload",
            video_path,
            extra_fields={"reqtype": "fileupload", "time": "1h"},
        )
        if url_resp.startswith("https://"):
            print(f"[Instagram] Staged public URL ready: {url_resp}", flush=True)
            return url_resp
        errors.append(f"litterbox unexpected response: {url_resp[:120]}")
    except Exception as exc:
        errors.append(f"litterbox failed: {exc}")

    raise InstagramAPIError(
        "Could not upload MP4 to a temporary public HTTPS host for Instagram. "
        "Pass --video-url with a public HTTPS link or check internet connection. Details: "
        + " | ".join(errors)
    )


class InstagramClient:
    """Official Instagram Reels publisher using Meta's Instagram Platform API."""

    def __init__(self, settings: Settings):
        self.settings = settings
        token = settings.instagram_access_token.strip()
        mode = (settings.instagram_auth_mode or "auto").lower()
        if mode in ("auto", "instagram") and token.startswith("EAA"):
            # Facebook Login tokens always start with EAA -> auto-route to graph.facebook.com + rupload!
            self.auth_mode = "facebook"
        elif mode == "auto":
            self.auth_mode = "instagram"
        else:
            self.auth_mode = mode
        self.graph_base = FACEBOOK_GRAPH_BASE if self.auth_mode == "facebook" else INSTAGRAM_GRAPH_BASE

    def _require_token(self) -> str:
        token = self.settings.instagram_access_token.strip()
        if not token:
            raise InstagramAPIError(
                "Missing INSTAGRAM_ACCESS_TOKEN in .env! "
                "Generate a token in Meta for Developers (Graph API Explorer or Instagram API setup)."
            )
        return token

    def get_account_info(self) -> dict[str, Any]:
        """Verify token and return Instagram professional account ID & username."""
        token = self._require_token()
        if self.auth_mode == "facebook":
            ig_id = self.settings.instagram_user_id.strip()
            if not ig_id:
                # Auto-discover linked Instagram Professional Account from user's Facebook Pages
                pages_url = (
                    f"{self.graph_base}/me/accounts"
                    f"?fields=id,name,instagram_business_account{{id,username}},connected_instagram_account{{id,username}}"
                    f"&access_token={urllib.parse.quote(token)}"
                )
                pages_data = _http_json(pages_url)
                pages = pages_data.get("data", [])
                for page in pages:
                    ig_acc = page.get("instagram_business_account") or page.get("connected_instagram_account")
                    if isinstance(ig_acc, dict) and ig_acc.get("id"):
                        return {
                            "id": str(ig_acc["id"]),
                            "username": ig_acc.get("username", ""),
                            "facebook_page_id": str(page.get("id", "")),
                            "facebook_page_name": page.get("name", ""),
                            "auth_mode": "facebook",
                        }
                found_names = [str(p.get("name", p.get("id", ""))) for p in pages]
                detail = (
                    f"Facebook Pages seen by token: {found_names}"
                    if found_names
                    else "Facebook Pages seen by token: NONE (0 pages returned by /me/accounts)"
                )
                raise InstagramAPIError(
                    f"No linked Instagram Professional account found on your Facebook Pages! ({detail}). "
                    "Link @sakina_deen_content to your Facebook Page under Page Settings -> Linked Accounts -> Instagram, "
                    "and ensure permissions include pages_show_list, instagram_basic, instagram_content_publish, business_management."
                )
            url = f"{self.graph_base}/{ig_id}?fields=id,username&access_token={urllib.parse.quote(token)}"
            data = _http_json(url)
            data["auth_mode"] = "facebook"
            return data

        url = f"{self.graph_base}/me?fields=user_id,id,username,account_type&access_token={urllib.parse.quote(token)}"
        data = _http_json(url)
        # Instagram Login `/me` returns `user_id` (IG professional ID) or `id`
        resolved_id = str(data.get("user_id") or data.get("id") or "")
        return {
            "id": resolved_id,
            "username": data.get("username", ""),
            "account_type": data.get("account_type", ""),
            "auth_mode": "instagram",
            "raw": data,
        }

    def resolve_ig_user_id(self) -> str:
        """Return configured INSTAGRAM_USER_ID or auto-discover it from `/me`."""
        if self.settings.instagram_user_id.strip():
            return self.settings.instagram_user_id.strip()
        info = self.get_account_info()
        ig_id = str(info.get("id") or "").strip()
        if not ig_id:
            raise InstagramAPIError("Could not auto-detect Instagram user ID. Set INSTAGRAM_USER_ID in .env.")
        return ig_id

    def refresh_long_lived_token(self) -> dict[str, Any]:
        """Refresh a 60-day Instagram Login long-lived token before it expires."""
        token = self._require_token()
        params = urllib.parse.urlencode(
            {
                "grant_type": "ig_refresh_token",
                "access_token": token,
            }
        )
        return _http_json(f"https://graph.instagram.com/refresh_access_token?{params}")

    def check_container_status(self, container_id: str) -> dict[str, Any]:
        token = self._require_token()
        url = (
            f"{self.graph_base}/{container_id}"
            f"?fields=status_code,status&access_token={urllib.parse.quote(token)}"
        )
        return _http_json(url)

    def wait_until_container_ready(
        self,
        container_id: str,
        *,
        poll_interval_sec: float = 5.0,
        max_wait_sec: float = 240.0,
    ) -> dict[str, Any]:
        """Poll Meta's media container until video transcoding reaches FINISHED."""
        deadline = time.monotonic() + max_wait_sec
        last_status: dict[str, Any] = {}
        while time.monotonic() < deadline:
            last_status = self.check_container_status(container_id)
            code = str(last_status.get("status_code", "")).upper()
            print(f"[Instagram] Processing Reel container {container_id}: {code or 'PENDING'}...", flush=True)
            if code in ("FINISHED", "PUBLISHED"):
                return last_status
            if code in ("ERROR", "EXPIRED"):
                raise InstagramAPIError(
                    f"Instagram failed to process video container {container_id}: {last_status}",
                    code=code,
                    payload=last_status,
                )
            time.sleep(poll_interval_sec)

        raise InstagramAPIError(
            f"Timed out waiting for Instagram to process container {container_id} (last status: {last_status})",
            code="TIMEOUT",
            payload=last_status,
        )

    def publish_reel(
        self,
        *,
        video_path: Path,
        caption: str,
        video_url: str | None = None,
        share_to_feed: bool = True,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Create, process, and publish an Instagram Reel directly to your professional account."""
        if not video_path.is_file():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        ig_user_id = self.settings.instagram_user_id.strip() or ("<IG_USER_ID>" if dry_run else self.resolve_ig_user_id())
        trimmed_caption = caption.strip()[:2200]
        container_endpoint = f"{self.graph_base}/{ig_user_id}/media"
        publish_endpoint = f"{self.graph_base}/{ig_user_id}/media_publish"

        use_resumable = self.auth_mode == "facebook" and not video_url
        if dry_run:
            payload: dict[str, Any] = {
                "media_type": "REELS",
                "caption": trimmed_caption,
                "share_to_feed": share_to_feed,
                "thumb_offset": 100,
            }
            if use_resumable:
                payload["upload_type"] = "resumable"
            else:
                payload["video_url"] = video_url or "<AUTO_STAGED_TEMP_HTTPS_MP4_URL>"
            return {
                "dry_run": True,
                "platform": "instagram",
                "auth_mode": self.auth_mode,
                "container_endpoint": container_endpoint,
                "publish_endpoint": publish_endpoint,
                "payload": payload,
                "video_size": video_path.stat().st_size,
            }

        token = self._require_token()
        headers = {"Authorization": f"Bearer {token}"}

        # Step 1: Create Reels media container (try direct rupload on Facebook Login, auto-fallback to temp HTTPS video_url)
        container_id = ""
        if use_resumable:
            try:
                create_payload: dict[str, Any] = {
                    "media_type": "REELS",
                    "upload_type": "resumable",
                    "caption": trimmed_caption,
                    "share_to_feed": share_to_feed,
                    "thumb_offset": 100,
                }
                container_resp = _http_json(container_endpoint, method="POST", headers=headers, json_body=create_payload)
                candidate_id = str(container_resp.get("id", "")).strip()
                if not candidate_id:
                    raise InstagramAPIError(f"Instagram did not return a container ID: {container_resp}")

                # Upload local MP4 bytes directly to Meta's rupload server
                file_bytes = video_path.read_bytes()
                upload_url = f"{FACEBOOK_RUPLOAD_BASE}/{candidate_id}"
                print(f"[Instagram] Uploading {len(file_bytes) / (1024 * 1024):.1f} MB directly to rupload.facebook.com...", flush=True)
                _http_json(
                    upload_url,
                    method="POST",
                    headers={
                        "Authorization": f"OAuth {token}",
                        "offset": "0",
                        "file_size": str(len(file_bytes)),
                        "Content-Type": "application/octet-stream",
                    },
                    raw_body=file_bytes,
                    timeout=300,
                )
                container_id = candidate_id
            except InstagramAPIError as exc:
                print(f"[Instagram] Direct rupload failed ({exc}); falling back to temporary HTTPS URL...", flush=True)

        if not container_id:
            public_url = (video_url or "").strip() or stage_video_to_temp_https_url(video_path)
            create_payload = {
                "media_type": "REELS",
                "video_url": public_url,
                "caption": trimmed_caption,
                "share_to_feed": share_to_feed,
                "thumb_offset": 100,
            }
            print("[Instagram] Creating Reels media container...", flush=True)
            container_resp = _http_json(
                container_endpoint,
                method="POST",
                headers=headers,
                json_body=create_payload,
            )
            container_id = str(container_resp.get("id", "")).strip()
            if not container_id:
                raise InstagramAPIError(f"Instagram did not return a container ID: {container_resp}")

        # Step 2: Poll until Meta finishes processing the Reel video
        status_info = self.wait_until_container_ready(container_id)

        # Step 3: Publish the processed Reel container
        print(f"[Instagram] Publishing Reel container {container_id}...", flush=True)
        publish_resp = _http_json(
            publish_endpoint,
            method="POST",
            headers=headers,
            json_body={"creation_id": container_id},
        )
        media_id = str(publish_resp.get("id", "")).strip()
        print(f"[Instagram] SUCCESS! Reel is now LIVE on Instagram (Media ID: {media_id})", flush=True)

        return {
            "platform": "instagram",
            "status": "PUBLISHED",
            "ig_user_id": ig_user_id,
            "container_id": container_id,
            "media_id": media_id,
            "processing_status": status_info,
        }
