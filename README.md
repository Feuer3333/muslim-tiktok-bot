# Muslim TikTok Automation Bot (English Viral Reminders + TikTok API v2)

Eine fertige Automatisierungs-Pipeline für **englischsprachige, hilfreiche islamische TikTok-Videos** mit offizieller **TikTok Content Posting API v2**-Anbindung.

## Was das Projekt macht

1. **Verifizierte Content-Engine (`muslim_tiktok/content_library.py` & `script_generator.py`)**
   - 8 virale, alltagsnahe englische Themen für Muslime (*Anxiety & Tawakkul, Fajr Discipline, Feeling Behind, Dua & Hope, Tawbah, Digital Detox / Dhikr, Gratitude / Shukr, Kind Speech / Akhlaq*).
   - **Quellenschutz:** Koranverse und Surah:Ayah-Angaben sind fest verankert (optional live über die `Quran.com v4 API` verifizierbar) – selbst wenn OpenAI/Gemini für frische Hooks genutzt wird, kann die KI keine Verse erfinden oder verfälschen.
   - Automatische Rotation über `state/used_topics.json`, damit sich Videos nicht wiederholen.

2. **9:16 TikTok-Video-Renderer (`muslim_tiktok/video_renderer.py` & `voiceover.py`)**
   - Rendert fertige `1080×1920` H.264/AAC MP4-Videos (30 fps) direkt über `PyAV` + `Pillow` – **ohne separates FFmpeg-Binary**.
   - **TikTok Safe-Zone Layout**, animierte islamische 8-Stern-Geometrie, schwebende Gold-Partikel, Fortschrittsbalken oben und **Wort-für-Wort-Highlight-Untertitel** für maximale Watch-Time.
   - **Audio / Voiceover:** Unterstützt automatisch **ElevenLabs** oder **OpenAI TTS** (sobald ein Key in `.env` steht), eigene Audio-Dateien (`--audio-file`) oder standardmäßig einen sanften, instrumentenfreien Nachtregen-/Wind-Ambient-Sound.

3. **Offizielle TikTok Content Posting API v2 (`muslim_tiktok/tiktok_api.py` & `oauth_server.py`)**
   - OAuth 2.0 + PKCE (`S256`) mit lokalem Callback-Server und automatischem Refresh des 24h-Access-Tokens über den 365-Tage-Refresh-Token.
   - **Draft / Inbox Mode (`TIKTOK_POST_MODE=draft`)**: Lädt Videos über `/v2/post/publish/inbox/video/init/` direkt in deine TikTok-Entwürfe (ideal für den Start & schnelle Endkontrolle).
   - **Direct Post Mode (`TIKTOK_POST_MODE=direct`)**: Fragt zuerst verpflichtend `creator_info/query` ab, setzt automatisch `"is_aigc": true` (TikTok KI-Kennzeichnungspflicht!) und postet über `/v2/post/publish/video/init/`.

---

## Schnellstart

```bash
cd muslim-tiktok-bot
cp .env.example .env
pip install -r requirements.txt
```

### 1. Alle verfügbaren Themen ansehen
```bash
python3 -m muslim_tiktok.pipeline list-topics
```

### 2. Erstes englisches TikTok-Video generieren & API-Payload testen (Dry-Run)
```bash
python3 -m muslim_tiktok.pipeline run-daily --topic anxiety_ease_94_5 --dry-run
```
Das fertige Video + `metadata.json` liegt anschließend im Ordner `output/`.

---

## TikTok API verbinden (Schritt-für-Schritt)

1. **TikTok Developer App anlegen:**
   - Gehe zu [developers.tiktok.com](https://developers.tiktok.com/) und erstelle eine neue App.
   - Aktiviere die Produkte **Login Kit** und **Content Posting API**.
   - Scopes hinzufügen:
     - `user.info.basic`
     - `video.upload` (für **Entwürfe / Inbox**)
     - `video.publish` (für **Direct Post**)
   - Trage als Redirect URI `http://localhost:8765/callback` ein.
2. **Keys in `.env` eintragen:**
   - Kopiere `Client Key` und `Client Secret` in deine `.env` (`TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`).
   - Optional: Hinterlege `OPENAI_API_KEY` oder `ELEVENLABS_API_KEY` für ein englisches KI-Voiceover + dynamische Hook-Variationen.
3. **Einmalig per OAuth autorisieren:**
   ```bash
   python3 -m muslim_tiktok.pipeline auth-server
   ```
   Öffne den angezeigten TikTok-Link im Browser, bestätige den Zugriff – die Tokens werden sicher in `state/tiktok_tokens.json` gespeichert.
4. **Live hochladen (als Entwurf oder Direct Post):**
   ```bash
   # Als Entwurf in deine TikTok Inbox (empfohlen vor App-Audit):
   python3 -m muslim_tiktok.pipeline run-daily --mode draft

   # Direct Post (vor TikTok-Audit nur SELF_ONLY; nach Audit PUBLIC_TO_EVERYONE):
   python3 -m muslim_tiktok.pipeline run-daily --mode direct --privacy SELF_ONLY
   ```

## Tägliche Vollautomatisierung (GitHub Actions)

In `.github/workflows/daily-tiktok.yml` ist bereits ein täglicher Cronjob (16:00 UTC) vorbereitet:
1. Repository auf GitHub pushen.
2. In den Repository-Secrets (`Settings → Secrets and variables → Actions`) eintragen:
   - `TIKTOK_CLIENT_KEY`
   - `TIKTOK_CLIENT_SECRET`
   - `TIKTOK_REFRESH_TOKEN` (aus `state/tiktok_tokens.json` nach einmaligem `auth-server` Login)
   - Optional: `OPENAI_API_KEY` / `ELEVENLABS_API_KEY`
3. Wichtig: Solange deine TikTok-App noch **nicht von TikTok auditiert** ist, erlaubt TikTok im Direct-Post-Modus nur `SELF_ONLY` (privat). Nutze daher anfangs `TIKTOK_POST_MODE=draft` (Entwürfe) und beantrage im TikTok Developer Portal den **Content Posting API Audit**, sobald du vollautomatisch `PUBLIC_TO_EVERYONE` posten willst.
