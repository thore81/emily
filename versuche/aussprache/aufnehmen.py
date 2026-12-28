"""Recording page for the pronunciation test: http://localhost:8766 (this computer only).

Needs only Python, no packages. Recordings and labels stay in data/aussprache/runde2 (never in the repository).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HIER = Path(__file__).resolve().parent
ABLAGE = HIER.parents[1] / "data" / "aussprache" / "runde2" / "aufnahmen"
PORT = int(os.environ.get("PORT", "8766"))
MAX_BYTES = 2 * 1024 * 1024  # as in stt/server.py
# Read once at the start: a page newer than the running program would send labels the program rejects.
SEITE = (HIER / "aufnehmen.html").read_bytes()
WORTLISTE = (HIER.parents[1] / "app" / "emily" / "aussprache_woerter.json").read_bytes()  # the list EMILY uses
WOERTER = {w["wort"] for w in json.loads(WORTLISTE)}
ARTEN = ("richtig", "akzent", "lesart", "frei")  # what the page asked for; frei = the child simply reads
URTEILE = ("richtig", "akzent", "lesart", "anders")  # what was heard; anders = wrong in another way


def lies(ordner: Path) -> list[dict]:
    """All labels, oldest first."""
    return [json.loads(f.read_text("utf-8")) for f in sorted(ordner.glob("*/*.json"))]


def speichere(ordner: Path, audio: bytes, angaben: dict) -> dict:
    """Checks everything that comes from the page, then writes the recording and its label."""
    person, wort, art, urteil = (str(angaben.get(k, "")) for k in ("person", "wort", "art", "urteil"))
    if not re.fullmatch(r"[A-Z][0-9]{1,2}", person):
        raise ValueError("Kürzel wie E1 oder K1, keine Namen")
    if wort not in WOERTER or art not in ARTEN or urteil not in URTEILE:
        raise ValueError("Unbekanntes Wort oder Urteil")
    if angaben.get("filter") not in ("an", "aus"):
        raise ValueError("Rauschfilter fehlt")
    if not 0 < len(audio) <= MAX_BYTES:
        raise ValueError("Aufnahme leer oder zu groß")
    ziel = ordner / person
    ziel.mkdir(parents=True, exist_ok=True)
    name = f"{time.time_ns()}-{wort}"
    eintrag = {"id": f"{person}/{name}", "person": person, "filter": angaben["filter"], "wort": wort,
               "art": art, "urteil": urteil}
    (ziel / f"{name}.audio").write_bytes(audio)
    (ziel / f"{name}.json").write_text(json.dumps(eintrag, ensure_ascii=False), "utf-8")
    return eintrag


class Seite(BaseHTTPRequestHandler):
    def _antwort(self, status: int, inhalt: bytes, typ: str = "application/json; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(inhalt)

    def _json(self, status: int, wert) -> None:
        self._antwort(status, json.dumps(wert, ensure_ascii=False).encode())

    def _erlaubt(self) -> bool:
        """Only pages of this server: no foreign host names, no requests from other websites."""
        if self.headers.get("Host") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
            return True
        self._json(403, {"fehler": "Nur über localhost"})
        return False

    def do_GET(self) -> None:
        if not self._erlaubt():
            return
        url = urlsplit(self.path)
        if url.path == "/":
            self._antwort(200, SEITE, "text/html; charset=utf-8")
        elif url.path == "/woerter.json":
            self._antwort(200, WORTLISTE)
        elif url.path == "/stand":
            q = parse_qs(url.query)
            person, filt = q.get("person", [""])[0], q.get("filter", [""])[0]
            self._json(200, Counter(f"{e['art']}:{e['wort']}" for e in lies(ABLAGE)
                                    if e["person"] == person and e["filter"] == filt))
        else:
            self._json(404, {"fehler": "Nicht gefunden"})

    def do_POST(self) -> None:
        if not self._erlaubt():
            return
        # Other websites cannot send this header without permission, which this server never gives.
        if self.headers.get("X-Emily-Versuch") != "1" or urlsplit(self.path).path != "/aufnahme":
            self._json(403, {"fehler": "Nicht erlaubt"})
            return
        laenge = self.headers.get("Content-Length", "")
        if not laenge.isdigit() or int(laenge) > MAX_BYTES:
            self.close_connection = True
            self._json(413, {"fehler": "Aufnahme zu groß"})
            return
        audio = self.rfile.read(int(laenge))
        try:
            speichere(ABLAGE, audio, {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()})
        except ValueError as e:
            self._json(400, {"fehler": str(e)})
            return
        self._json(200, {"ok": True})

    def log_message(self, *_args) -> None:
        pass


class Dienst(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows, reuse would let two servers share the port


if __name__ == "__main__":
    try:
        dienst = Dienst(("127.0.0.1", PORT), Seite)
    except OSError:
        sys.exit(f"Port {PORT} ist belegt. Läuft die Aufnahmeseite noch in einem anderen Fenster? "
                 "Dort mit Strg+C beenden.")
    print(f"Aufnahmeseite: http://localhost:{PORT}  (beenden mit Strg+C)\nAblage: {ABLAGE}", flush=True)
    try:
        dienst.serve_forever()
    except KeyboardInterrupt:
        pass
