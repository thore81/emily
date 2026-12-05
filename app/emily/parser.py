"""Split Emily's raw answer into EN / DE lines and strip META lines (Prompt 5a)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_MARK = re.compile(r"^\s*(EN|DE|META)\s*:\s?(.*)$", re.IGNORECASE)
# Light clean-up so that nothing looks like markup; the frontend escapes anyway.
_MD_PREFIX = re.compile(r"^\s*(?:[#>]+\s*|[-*•]\s+)")
_MD_CHARS = re.compile(r"[*_`]{1,3}")
_END_PUNCT = ("." , "!", "?", "…", '"', "'", ")", "“", "”")

META_KINDS = ("hausaufgabe", "manipulation")


@dataclass
class Line:
    lang: str  # "en" | "de"
    text: str

    def as_dict(self) -> dict:
        return {"lang": self.lang, "text": self.text}


@dataclass
class ParsedReply:
    lines: list[Line] = field(default_factory=list)
    meta: set[str] = field(default_factory=set)  # subset of META_KINDS
    uebungen: list[tuple[str, str]] = field(default_factory=list)  # (vokabel|grammatik, richtig|teilweise|falsch)
    truncated: bool = False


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
        if tag == "META":
            words = body.strip().lower().split()
            if len(words) == 1 and words[0] in META_KINDS:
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
        if body:
            result.lines.append(Line("de" if tag == "DE" else "en", body))

    if cut_off and len(result.lines) > 1 and not result.lines[-1].text.endswith(_END_PUNCT):
        result.lines.pop()
    if len(result.lines) > max_lines:
        result.lines = result.lines[:max_lines]
        result.truncated = True
    return result
