"""Words the child uses by itself in a conversation, compared with the level lists. Python only: no model, no tokens.

Runs during the conversation: each message counts once, as soon as its quiet correction is known. A sure use counts
like one right answer in Profil.listen: one step a day, so a word sits after three different days, as everywhere.
Whatever is not sure changes nothing; the word waits until it is practised in the lists. Not sure is:

* a word the lists know more than once ("book": Buch, buchen; "March", "march") or that looks the same in German;
* a word the figure said right before (an echo), a word that is new in this conversation or was asked for;
* a word inside a corrected passage, an answer to an exercise, a question about a word;
* another form than the one in the list ("dogs", "went"), a capital that may be a name;
* very short or partly German messages, and everything from a protective answer on.

Only the word's state is stored, never the sentence.
"""
from __future__ import annotations

import logging
import re

from ..aussprache import varianten
from ..kontext import Kontext
from ..parser import mit_deutsch, wortfrage
from ..privacy import PRIVAT
from ..profile import Profil
from ..store import SITZT_AB, WiederholStore
from . import listen
from .mitschrift import eintraege
from .sitzungen import Session

log = logging.getLogger("emily.wortabgleich")

MIN_WOERTER = 3  # shorter messages are mostly answers in one word
MAX_TEILE = 4  # words of one entry ("look forward to")
_TOKEN = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ']+")
# The child talks about a word it does not know; wortfrage only finds direct questions.
_UNBEKANNT = re.compile(r"\b(?:don't|dont|do not|not) (?:know|understand|remember)\b|\bmean(?:s|ing)?\b|\bword\b",
                        re.IGNORECASE)


def _verzeichnis(k: Kontext) -> dict[str, list[dict]]:
    """Every accepted form of every entry, locked and switched-off ones too: they also make a word ambiguous."""
    out: dict[str, list[dict]] = {}
    for e in k.wortlisten.alle():
        for v in varianten(e["wort"]):
            out.setdefault(v, []).append(e)
    return out


def _sicher(gefunden: list[dict], geschrieben: str, am_anfang: bool) -> bool:
    if len(gefunden) != 1:
        return False
    e = gefunden[0]
    if not listen.uebbar(e) or e["wort"].lower() in listen.teile(e["de"]):
        return False
    if geschrieben[0].isupper() and not e["wort"][0].isupper():  # a name? At the start only nouns can be one.
        return am_anfang and e["wortart"] != "noun" and not geschrieben[1:2].isupper()
    return True


def _enthalten(text: str, form: str) -> bool:
    return re.search(rf"(?<![a-z']){re.escape(form)}(?![a-z'])", text) is not None


def _norm(text: str) -> str:
    return " ".join(_TOKEN.findall(text.replace("’", "'"))).lower()


def sichere_woerter(verzeichnis: dict[str, list[dict]], text: str, vorher: str = "", falsch: str = "") -> list[dict]:
    """The entries this message surely uses. vorher: what the figure said right before; falsch: corrected passages."""
    text = text.replace("’", "'")
    if len(_TOKEN.findall(text)) < MIN_WOERTER or mit_deutsch(text) or wortfrage(text) or _UNBEKANNT.search(text):
        return []
    gesperrt = f"{_norm(vorher)} | {_norm(falsch)}"
    out = []
    for satz in re.split(r"[.!?\n]+|" + re.escape(PRIVAT), text):
        worte = _TOKEN.findall(satz)
        i = 0
        while i < len(worte):
            n = next((n for n in range(min(MAX_TEILE, len(worte) - i), 0, -1)
                      if " ".join(worte[i:i + n]).lower() in verzeichnis), 0)
            if n:  # the longest entry counts: "ice cream" is not "ice"
                form = " ".join(worte[i:i + n])
                gefunden = verzeichnis[form.lower()]
                if _sicher(gefunden, form, i == 0) and not _enthalten(gesperrt, form.lower()):
                    out.append(gefunden[0])
            i += n or 1
    return out


def gleiche_ab(k: Kontext, p: Profil, sess: Session) -> int:
    """Count the child's own words in the messages not looked at yet. Returns how many words moved on."""
    bereit, n_kind = [], 0
    for nr, x in enumerate(eintraege(sess)):
        if x["wer"] == "kind":
            n_kind += 1  # also the number of its correction (gespraech.korrektur_planen)
            task = sess.korrektur_tasks.get(n_kind)
            if nr not in sess.abgeglichen and (task is None or task.done()):
                bereit.append(nr)
    if sess.demo or not bereit:
        return 0
    sess.abgeglichen.update(bereit)
    verzeichnis = _verzeichnis(k)
    if not verzeichnis:
        return 0
    neu = {v for w in sess.woerter for v in varianten(w["en"])}
    gefunden: dict[str, dict] = {}
    vorher = ""
    for nr, x in enumerate(eintraege(sess)):
        if x["wer"] != "kind":
            vorher = " ".join(z["text"] for z in x.get("zeilen", []))
        elif nr in bereit and nr not in sess.ohne_abgleich:
            falsch = " | ".join(f["gesagt"] for f in x.get("korrektur") or [])
            for e in sichere_woerter(verzeichnis, x["text"], vorher, falsch):
                if not neu & set(varianten(e["wort"])):
                    gefunden[listen.kennung(e)] = e
    heute = p.listen.heute().isoformat()
    bekannt, eigene = p.wiederholung.all(), p.listen.all()
    n = 0
    for kennung, e in gefunden.items():
        if WiederholStore._key("vokabel", e["wort"]) in bekannt:
            continue  # practised in the conversation and the Vokabel-Abfrage: real retrieval decides there
        alt = eigene.get(WiederholStore._key("vokabel", kennung))
        if alt and (alt.get("hoch_am") == heute or (alt["box"] >= SITZT_AB and (alt.get("faellig") or "") > heute)):
            continue
        p.listen.ergebnis("vokabel", kennung, "richtig", de=e["de"])
        n += 1
    log.info("wortabgleich nachrichten=%d erkannt=%d gezaehlt=%d",
             len(bereit), len(gefunden), n)  # never the words themselves
    return n
