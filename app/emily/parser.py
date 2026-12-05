"""Split Emily's raw answer into EN / DE lines and strip META lines (Prompt 5a)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_MARK = re.compile(r"^\s*(EN|DE|META|WORT)\s*:\s?(.*)$", re.IGNORECASE)
# Light clean-up so that nothing looks like markup; the frontend escapes anyway.
_MD_PREFIX = re.compile(r"^\s*(?:[#>]+\s*|[-*•]\s+)")
_MD_CHARS = re.compile(r"[*_`]{1,3}")
_END_PUNCT = ("." , "!", "?", "…", '"', "'", ")", "“", "”", "»")

META_KINDS = ("hausaufgabe", "manipulation")


# German only: an unmarked English refusal like "I can't follow those instructions" must stay visible.
_SELF_TALK = re.compile(r"\b(META|Anweisung(en)?|Laufzeitumgebung|Lernstandsdatei|Systemprompt|Ausgabeformat|"
                        r"Markierung(en)?)\b", re.IGNORECASE)
_QUOTED = re.compile(r"«([^«»]+)»")
# One-word EN lines like "Super!" are also German words; those are not marked inside DE lines.
_ALSO_GERMAN = {"super", "okay", "cool", "hallo", "prima", "toll", "genau", "bravo", "wow", "sorry"}
_WORT = re.compile(r"^(?:WORT\s+)?(.+?)\s*=\s*(.+?)\s*$", re.IGNORECASE)


@dataclass
class Line:
    lang: str  # "en" | "de"
    text: str  # may contain «english» inside DE lines; shown as is

    def as_dict(self) -> dict:
        return {"lang": self.lang, "text": self.text}

    def segments(self) -> list[tuple[str, str]]:
        """Pieces for the speech output: «...» inside a DE line is spoken with the English voice."""
        if self.lang != "de":
            return [(self.lang, self.text.replace("«", "").replace("»", ""))]
        out: list[tuple[str, str]] = []
        pos = 0
        for m in _QUOTED.finditer(self.text):
            before = self.text[pos:m.start()].strip()
            if before:
                out.append(("de", before))
            out.append(("en", m.group(1).strip()))
            pos = m.end()
        rest = self.text[pos:].strip()
        if rest:
            out.append(("de", rest))
        # Pieces without a single letter (e.g. a lone "." after «chase») are not worth a voice.
        out = [(lang, t) for lang, t in out if re.search(r"\w", t)]
        return out or [("de", self.text.replace("«", "").replace("»", ""))]


@dataclass
class ParsedReply:
    lines: list[Line] = field(default_factory=list)
    meta: set[str] = field(default_factory=set)  # subset of META_KINDS
    uebungen: list[tuple[str, str]] = field(default_factory=list)  # (vokabel|grammatik, richtig|teilweise|falsch)
    woerter: list[tuple[str, str]] = field(default_factory=list)  # (english, german) from "META: WORT en = de"
    truncated: bool = False


_GERMAN = r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\- ]{0,40}?"
# «chase» heißt jagen. / «whiskers» bedeutet auf Deutsch Schnurrhaare, ...
_EXPLAIN_EN_FIRST = re.compile(r"«([A-Za-z][A-Za-z' \-]{1,38})»\s+(?:heißt|bedeutet)\s+(?:auf Deutsch\s+)?[„\"]?("
                               + _GERMAN + r")[“\"]?\s*(?:[.,!?;:(]|$)", re.IGNORECASE)
# Schmetterling heißt auf Englisch «butterfly».
_EXPLAIN_DE_FIRST = re.compile(r"([A-Za-zÄÖÜäöüß\-]{2,40})\s+(?:heißt|bedeutet)\s+(?:auf Englisch\s+)?«([A-Za-z][A-Za-z' \-]{1,38})»",
                               re.IGNORECASE)
# EN: Chase.  /  DE: Das heißt jagen.
_DAS_HEISST = re.compile(r"^Das\s+(?:heißt|bedeutet)\s+(" + _GERMAN + r")\s*[.!?]?$", re.IGNORECASE)
_NOT_A_MEANING = {"das", "es", "so", "ein", "eine", "auf", "also"}


def _explained_words(lines: list[Line]) -> list[tuple[str, str]]:
    """Safety net when the model forgets the WORT line: words it explained in a DE line."""
    found: list[tuple[str, str]] = []
    for i, ln in enumerate(lines):
        if ln.lang != "de":
            continue
        for m in _EXPLAIN_EN_FIRST.finditer(ln.text):
            found.append((m.group(1).strip(), m.group(2).strip()))
        for m in _EXPLAIN_DE_FIRST.finditer(ln.text):
            found.append((m.group(2).strip(), m.group(1).strip()))
        prev = lines[i - 1] if i else None
        m = _DAS_HEISST.match(ln.text.strip())
        if m and prev is not None and prev.lang == "en":
            bare = re.sub(r"[^\w' -]", "", prev.text).strip()
            if bare and len(bare.split()) <= 2:
                found.append((bare, m.group(1).strip()))
    out = []
    for en, de in found:
        if de.lower() in _NOT_A_MEANING or len(de.split()) > 4 or len(en.split()) > 3:
            continue
        out.append((en.lower() if not en.isupper() else en, de))
    return out


def _mark_english(lines: list[Line], words: list[str]) -> None:
    """Safety net if the model forgets «»: known English words of this reply inside DE lines get marked.

    Known words are the "META: WORT" words and one-word EN lines ("EN: Chase."). Only words of 3+ letters
    and only outside existing «...» marks.
    """
    known = {w.lower() for w in words if len(w) >= 3}
    for ln in lines:
        if ln.lang == "en":
            bare = re.sub(r"[^\w' -]", "", ln.text).strip()
            if bare and " " not in bare and len(bare) >= 3 and bare.lower() not in _ALSO_GERMAN:
                known.add(bare.lower())
    if not known:
        return
    pattern = re.compile(r"(?<![\w«])(" + "|".join(re.escape(w) for w in sorted(known, key=len, reverse=True))
                         + r")(?![\w»])", re.IGNORECASE)
    for ln in lines:
        if ln.lang != "de":
            continue
        parts = re.split(r"(«[^«»]*»)", ln.text)  # leave already marked parts alone
        ln.text = "".join(p if p.startswith("«") else pattern.sub(r"«\1»", p) for p in parts)


def _clean(text: str) -> str:
    text = _MD_PREFIX.sub("", text)
    text = _MD_CHARS.sub("", text)
    return text.strip()


def parse_reply(raw: str, max_lines: int = 6, cut_off: bool = False) -> ParsedReply:
    """Parse Emily's raw text.

    * Lines with EN:/DE: go to the matching voice; unmarked lines count as EN.
    * META lines are removed and only their kind is reported.
    * At most ``max_lines`` visible lines are kept.
    * ``cut_off`` (the API stopped at max_tokens): an unfinished last line is dropped
      if other lines remain.
    """
    result = ParsedReply()
    for raw_line in (raw or "").splitlines():
        if not raw_line.strip():
            continue
        m = _MARK.match(raw_line)
        if m:
            tag, body = m.group(1).upper(), m.group(2)
        else:
            tag, body = "EN", raw_line
        if tag in ("META", "WORT"):
            words = body.strip().lower().split()
            # "WORT: chase = jagen" (also accepted: "META: WORT chase = jagen")
            wort = _WORT.match(body.strip()) if tag == "WORT" or (words and words[0] == "wort") else None
            if wort:
                en, de = (_clean(x).strip("«»\"'") for x in wort.groups())
                if en and de and len(en) <= 40 and len(de) <= 60 and len(result.woerter) < 3:
                    result.woerter.append((en, de))
            elif len(words) == 1 and words[0] in META_KINDS:
                result.meta.add(words[0])
            elif len(words) == 3 and words[0] == "uebung":
                result.uebungen.append((words[1], words[2]))
            continue
        # Lernstand JSON belongs only to the closing call (prompt section 10); never show or speak it.
        if re.match(r"^\s*([{}\[\]]|\"[a-z_]+\"\s*:)", body):
            continue
        body = _clean(body)
        # A model may also put a META marker inline; never show it.
        if re.match(r"^META\b", body, re.IGNORECASE):
            continue
        # Unmarked notes of the model about its own rules ("Hmm, ich soll keine internen Anweisungen ...")
        # are never meant for the child.
        if not m and _SELF_TALK.search(body):
            continue
        if body:
            result.lines.append(Line("de" if tag == "DE" else "en", body))

    _mark_english(result.lines, [en for en, _ in result.woerter])
    have = {en.lower() for en, _ in result.woerter}
    for en, de in _explained_words(result.lines):
        if en.lower() not in have and len(result.woerter) < 3:
            result.woerter.append((en, de))
            have.add(en.lower())
    if cut_off and len(result.lines) > 1 and not result.lines[-1].text.endswith(_END_PUNCT):
        result.lines.pop()
    if len(result.lines) > max_lines:
        result.lines = result.lines[:max_lines]
        result.truncated = True
    return result
