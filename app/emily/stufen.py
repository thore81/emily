"""Language levels (Sprachstufen) S1 to S8 and the level a grade expects (prompt section 5).

The level says how the figure speaks and what it asks of the child. It is set by the conversation (checks one
level up, the placement at station 0 of every stage), not by the grade. The grade only gives the expected level:
the start for a child without a Lernstand and the starting point of the placement.

Expected levels follow the KMK standards on the CEFR (GER): about A2 after grade 6, B1 at the Mittlerer
Schulabschluss, B2 and partly C1 at the Abitur. Values are the level at the START of a school year.
"""
from __future__ import annotations

STUFEN = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
GER = {"S1": "Pre-A1", "S2": "A1", "S3": "A2", "S4": "A2+", "S5": "B1", "S6": "B1+", "S7": "B2", "S8": "C1"}

# Gymnasium: level at the start of each grade
_GYMNASIUM = {5: "S2", 6: "S3", 7: "S3", 8: "S4", 9: "S5", 10: "S5", 11: "S6", 12: "S7", 13: "S7"}
# Other school types start one level lower from this grade on (slower pace, other final level)
_TIEFER_AB = {"gymnasium": 99, "igs": 8, "realschule": 7, "hauptschule": 6}


# Room for one answer from S5 on: at least this many tokens and visible lines. Below S5 the settings apply
# (EMILY_MAX_TOKENS, 6 lines): short answers are the point there. A discussion on B2/C1 needs a position with
# reasons, a counterpoint and a question; 200 tokens and 6 lines cut that off (test of 10.12.2026).
KAPAZITAET = {"S5": (300, 7), "S6": (400, 8), "S7": (550, 10), "S8": (650, 10)}


def kapazitaet(stufe: str, tokens: int, zeilen: int) -> tuple[int, int]:
    """(max_tokens, visible lines) for one answer on this level; never less than the settings."""
    t, z = KAPAZITAET.get(stufe, (0, 0))
    return max(tokens, t), max(zeilen, z)


# How long one answer of the child may be: (seconds of speech, characters). Thinking in sentences needs time: with
# 30 seconds and 300 characters for everybody a pupil of grade 13 lost whole answers and was judged by the short ones.
ANTWORT = {"S5": (90, 1200), "S6": (90, 1200), "S7": (120, 1800), "S8": (120, 1800)}
ANTWORT_KURZ = (45, 600)
ANTWORT_MAX_SEKUNDEN = 120


def antwort_grenze(stufe: str, pos: dict | None) -> tuple[int, int]:
    """By the level or the grade, whichever is higher: a level set too low must not keep the answers short."""
    if pos and pos.get("aktiv"):
        stufe = hoeher(stufe, erwartete_stufe(pos.get("klasse", 5), pos.get("schulform", "gymnasium")))
    return ANTWORT.get(stufe, ANTWORT_KURZ)


def hoeher(a: str, b: str) -> str:
    """The higher of two levels."""
    return max(a, b, key=lambda s: STUFEN.index(s) if s in STUFEN else 1)


def erwartete_stufe(klasse: int, schulform: str = "gymnasium") -> str:
    """The level a child of this grade and school type usually has at the start of the school year."""
    k = min(max(klasse, 5), 13)
    i = STUFEN.index(_GYMNASIUM[k])
    if k >= _TIEFER_AB.get(schulform, 99):
        i -= 1
    return STUFEN[max(i, 1)]  # never below S2: S1 is for children who need it, found in conversation


def stufe_aus(pos: dict | None) -> str:
    """Start level for a child without a Lernstand: from the course if it is on, else S2."""
    if not pos or not pos.get("aktiv"):
        return "S2"
    return erwartete_stufe(pos.get("klasse", 5), pos.get("schulform", "gymnasium"))


def naechste(stufe: str, schritte: int) -> str:
    i = STUFEN.index(stufe) if stufe in STUFEN else 1
    return STUFEN[min(max(i + schritte, 0), len(STUFEN) - 1)]


def mit_ger(stufe: str) -> str:
    return f"{stufe} ({GER.get(stufe, '?')})"
