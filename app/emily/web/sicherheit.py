"""Request guard and security headers for every response."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from .abfrage import ABFRAGE_AUDIO_PATH
from .karte import KARTE_AUDIO_PATH
from .kind import AUDIO_PATH
from .mein import KLEIDER_AUDIO_PATH
from .saetze import SAETZE_AUDIO_PATH
from .vokabelbuch import VOKABEL_AUDIO_PATH

# Only the voice endpoints accept audio, only the parents' worksheet endpoint accepts images; everything else
# is JSON.
AUDIO_PATHS = frozenset({AUDIO_PATH, KARTE_AUDIO_PATH, VOKABEL_AUDIO_PATH, ABFRAGE_AUDIO_PATH,
                         KLEIDER_AUDIO_PATH, SAETZE_AUDIO_PATH})
IMAGE_PATH = "/api/eltern/arbeitsblatt"
AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav"}
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_BODY_BYTES = 8192  # the longest typed answer has 1800 characters, up to 4 bytes each
MAX_ELTERN_BYTES = 65536
# Files and long lists of the parents' area. A backup with thousands of words per child needs several megabytes.
MAX_IMPORT_BYTES = 20 * 1024 * 1024
ELTERN_GROSS = {"/api/eltern/sicherung": MAX_IMPORT_BYTES, "/api/eltern/sicherung/kind": MAX_IMPORT_BYTES,
                "/api/eltern/lernstand/import": MAX_IMPORT_BYTES, "/api/eltern/wortlisten/datei": 2 * 1024 * 1024,
                "/api/eltern/lernstoff/datei": 2 * 1024 * 1024, "/api/eltern/lernstoff": 1024 * 1024}

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; media-src 'self' blob:; font-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


def _is_https(request: Request) -> bool:
    """True if the browser talks HTTPS: directly, or through Caddy (which sets X-Forwarded-Proto).

    Port 8080 is bound to 127.0.0.1, so only this computer could fake the header, and the only effect would be a
    Secure cookie that its own HTTP page then cannot use.
    """
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").lower() == "https"


def _mark_cookies_secure(response: Response) -> None:
    """Over HTTPS every cookie gets the Secure flag; on http://localhost it must stay off."""
    raw = response.raw_headers
    for i, (key, value) in enumerate(raw):
        if key.lower() == b"set-cookie" and b"; secure" not in value.lower():
            raw[i] = (key, value + b"; Secure")


def schuetze(app: FastAPI, max_audio_bytes: int, max_image_bytes: int) -> None:
    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
            path = request.url.path
            is_audio, is_image = path in AUDIO_PATHS, path == IMAGE_PATH
            allowed = AUDIO_TYPES if is_audio else IMAGE_TYPES if is_image else {"application/json"}
            if ctype not in allowed:
                return JSONResponse({"fehler": "Nicht erlaubt."}, status_code=415)
            limit = (max_audio_bytes if is_audio else max_image_bytes if is_image
                     else ELTERN_GROSS.get(path, MAX_ELTERN_BYTES) if path.startswith("/api/eltern/")
                     else MAX_BODY_BYTES)
            raw_len = request.headers.get("content-length")
            if raw_len is None:
                return JSONResponse({"fehler": "Länge fehlt."}, status_code=411)
            try:
                length = int(raw_len)
            except ValueError:
                length = limit + 1
            if length > limit:
                msg = ("Das war zu lang." if is_audio
                       else "Das Bild ist zu groß (höchstens 4 MB)." if is_image else "Zu groß.")
                return JSONResponse({"fehler": msg}, status_code=413)
        response: Response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        if _is_https(request):
            _mark_cookies_secure(response)
        return response
