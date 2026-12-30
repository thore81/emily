""""Meine Sätze von heute": after a conversation the child improves its own sentences, then sees the suggestion.

One look at the whole conversation by the model (sprachstand.SAETZE_SYSTEM), everything else is code. The sentences
live in the session and disappear with it. Protective parts of a conversation never get here (mitschrift.eintraege).
The attempts of the child are compared here and never sent to the model.
"""
from __future__ import annotations

import asyncio
import logging

from .. import sprachstand
from ..kontext import Fehler, Kontext
from ..llm import LLMError
from ..parser import sieht_deutsch, wortfrage
from ..privacy import braucht_schutzpruefung, ist_notfall
from ..profile import Profil
from ..sicher import HILFE, NOTFALL
from . import zeit
from .mitschrift import WARTEN_SEKUNDEN, eintraege
from .sitzungen import Session

log = logging.getLogger("emily")

VERSUCHE_MAX = 3  # calls per conversation, if the model does not answer
NICHT_DA = "Das Gespräch ist nicht mehr da. Nach einer Pause wird es gelöscht."


def beitraege(sess: Session) -> list[dict]:
    """The child's English sentences with the question before and the corrections already shown."""
    out, frage = [], ""
    for e in eintraege(sess):
        if e["wer"] == "emily":
            frage = " ".join(z["text"] for z in e.get("zeilen", []) if z["lang"] == "en")
        elif (len(e["text"].split()) >= sprachstand.MIN_WOERTER and not sieht_deutsch(e["text"])
              and not wortfrage(e["text"])):
            out.append({"frage": frage, "text": e["text"], "korrektur": e.get("korrektur") or []})
    return out


def vorhanden(k: Kontext, sess: Session | None) -> bool:
    return sess is not None and hasattr(k.llm, "strukturiert") and bool(beitraege(sess))


def pruefe_sitzung(k: Kontext, p: Profil, sess: Session | None) -> Session:
    """Only after the conversation: on the closing page, or when the time is up."""
    if sess is None:
        raise Fehler(404, NICHT_DA)
    if not sess.beendet and not zeit.zeit_um(k, p, sess):
        raise Fehler(409, "Das geht erst nach dem Gespräch.")
    return sess


async def starte(k: Kontext, sess: Session) -> list[dict]:
    """The sentences to improve, without the suggestions. The model is asked once per conversation."""
    async with sess.lock:
        if sess.saetze is None:
            if not vorhanden(k, sess):
                sess.saetze = []
            elif sess.saetze_versuche >= VERSUCHE_MAX:
                raise Fehler(503, "Das klappt gerade nicht. Du kannst dein Gespräch trotzdem speichern.")
            else:
                sess.saetze_versuche += 1
                if sess.korrektur_tasks:
                    await asyncio.wait(sess.korrektur_tasks.values(), timeout=WARTEN_SEKUNDEN)
                liste = beitraege(sess)
                try:
                    daten = await k.llm.strukturiert(  # type: ignore[union-attr]
                        sprachstand.SAETZE_SYSTEM, sprachstand.saetze_auftrag(liste), sprachstand.SAETZE_SCHEMA,
                        sprachstand.SAETZE_MAX_TOKENS, "saetze")
                except LLMError:
                    raise Fehler(503, "Das hat nicht geklappt. Versuch es gleich nochmal.") from None
                sess.saetze = sprachstand.pruefe_saetze(daten, liste, k.sperrliste())
                log.info("saetze anzahl=%d", len(sess.saetze))
    return [{"gesagt": s["gesagt"]} for s in sess.saetze]


def _satz(sess: Session, nr: int) -> dict:
    if not sess.saetze or not 0 <= nr < len(sess.saetze):
        raise Fehler(404, "Diesen Satz gibt es nicht.")
    return sess.saetze[nr]


def zeige(sess: Session, nr: int) -> dict:
    """The suggestion, with the changed words marked in both sentences."""
    s = _satz(sess, nr)
    s["gezeigt"] = True
    return {"besser": sprachstand.unterschied(s["gesagt"], s["besser"]),
            "gesagt": sprachstand.unterschied(s["besser"], s["gesagt"])}


def versuch(p: Profil, sess: Session, nr: int, text: str) -> dict:
    """ergebnis: richtig; gleich (nothing changed: a hint, then try again); vergleich (another way: may be right too).
    A worry instead of a sentence gets a fixed answer; it is neither counted nor sent anywhere."""
    s = _satz(sess, nr)
    if braucht_schutzpruefung(text):
        return {"ergebnis": "schutz", "zeilen": NOTFALL if ist_notfall(text) else HILFE}
    ergebnis = sprachstand.vergleiche_satz(text, s["gesagt"], s["besser"])
    if ergebnis == "gleich":
        return {"ergebnis": ergebnis, "gesagt": sprachstand.unterschied(s["besser"], s["gesagt"])}
    if not s.get("gezaehlt") and not s.get("gezeigt") and not sess.demo:  # copying the suggestion is no practice
        s["gezaehlt"] = True
        p.nachbereitung.add("saetze")
    return {"ergebnis": ergebnis, **zeige(sess, nr)}


def satz_zum_hoeren(sess: Session, nr: int) -> str:
    s = _satz(sess, nr)
    if not s.get("gezeigt"):  # not before the child has tried
        raise Fehler(404, "Nicht gefunden.")
    return s["besser"]
