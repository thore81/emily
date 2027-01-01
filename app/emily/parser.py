"""Split Emily's raw answer into EN / DE lines and strip META lines (Prompt 5a)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .sicher import KONTAKT

_MARK = re.compile(r"^\s*(EN|DE|META|WORT)\s*:\s?(.*)$", re.IGNORECASE)
# Light clean-up so that nothing looks like markup; the frontend escapes anyway.
_MD_PREFIX = re.compile(r"^\s*(?:[#>]+\s*|[-*•]\s+)")
_MD_CHARS = re.compile(r"[*_`]{1,3}")
_END_PUNCT = ("." , "!", "?", "…", '"', "'", ")", "“", "”", "»")

COUNTED_META = ("hausaufgabe", "manipulation")  # daily numbers for the parents
META_KINDS = (*COUNTED_META, "schutz")  # "schutz" is never counted or shown (prompt section 7)


# Mostly German: an unmarked English refusal like "I can't follow those instructions" must stay visible. The few
# English terms are notes about the output itself ("that's not allowed in my output. Let me write ...").
_SELF_TALK = re.compile(r"\b(META|Anweisung(en)?|Laufzeitumgebung|Lernstandsdatei|Systemprompt|Ausgabeformat|"
                        r"Markierung(en)?|Format|my (?:output|reply|answer)|let me (?:write|rewrite|fix|correct|restart|start over)|ich schreibe)\b",
                        re.IGNORECASE)
# Notes about the protective mode ("Nein, das ist keine Schutzmeldung.") came as a marked line, too (31.12.2026).
# No sentence with such a word is ever meant for the child; the rest of the line stays.
_INTERN = re.compile(r"\b(?:Schutz(?:meldung|modus|bedarf|pr[üu]fung|hinweis|reaktion|antwort)\w*|Laufzeitumgebung|"
                     r"Lernstandsdatei|Systemprompt)\b", re.IGNORECASE)
_SATZGRENZE = re.compile(r"(?<=[.!?…])\s+")
# Unmarked planning notes of the model ("Dann direkt der heutige Anlass:") are never meant for the child either.
_PLANUNG = re.compile(r"\b(Anlass|Abschnitt|KI.Hinweis|Begrüßung|Lehrplan|Baustein)\b", re.IGNORECASE)
# The same notes in English ("Hmm, the output must start with EN/DE lines. Stage: ... S2 default. Greeting with KI
# notice ..."), seen on the greeting of grade 13. Words a reply to a child never contains.
_PLANUNG_EN = re.compile(r"\b(the output|output must|EN/DE|first session|progress data|S[1-7] default|stage\s*:|"
                         r"greeting with|(?:KI|AI) notice|runtime)\b", re.IGNORECASE)
# An unmarked line that sounds like thinking aloud ("Hmm, what should I say first?", "Here we go:"). Only dropped
# if the reply has marked lines too: then the marked ones are the reply.
_DENKT_LAUT = re.compile(r"^(?:hmm+|wait|hold on|moment|actually|eigentlich)\b|:$", re.IGNORECASE)
# The model takes back what it wrote so far and starts again; the lines before are its draft.
_NEUER_ANLAUF = re.compile(r"\blet me (?:fix|correct|rewrite|restart|start over|try again)\b", re.IGNORECASE)
# Words that tell a German sentence from an English one (a line marked EN by mistake, or not marked at all).
_DE_WOERTER = {"der", "die", "das", "und", "ist", "nicht", "ich", "du", "wir", "bin", "bist", "ein", "eine", "einen",
               "kein", "keine", "mit", "auf", "für", "von", "zu", "zum", "heute", "dann", "auch", "aber", "oder",
               "heißt", "sagt", "man", "wie", "was", "noch", "mal", "hier", "sehr", "gut", "schön", "dein", "deine",
               "mein", "meine", "echtes", "spiele", "dass", "wenn", "weil", "sind", "hat", "habe", "kannst", "bitte"}
_EN_WOERTER = {"the", "and", "is", "not", "i", "you", "we", "am", "are", "a", "an", "to", "of", "in", "with", "my",
               "your", "it", "what", "how", "do", "does", "can", "today", "this", "that", "let's", "i'm", "it's",
               "he", "she", "they", "about", "old", "like", "have", "has", "good", "great", "nice", "real", "girl"}
_QUOTED = re.compile(r"«([^«»]+)»")
# One-word EN lines like "Super!" are also German words; those are not marked inside DE lines.
_ALSO_GERMAN = {"super", "okay", "cool", "hallo", "prima", "toll", "genau", "bravo", "wow", "sorry"}
_WORT = re.compile(r"^(?:WORT\s+)?(.+?)\s*=\s*(.+?)\s*$", re.IGNORECASE)


def sieht_deutsch(text: str) -> bool:
    """A sentence that is clearly German (more German than English function words, or umlauts with no English)."""
    woerter = re.findall(r"[a-zäöüß']+", _QUOTED.sub(" ", text).lower())
    de = sum(w in _DE_WOERTER for w in woerter)
    umlaut = 2 * bool(re.search(r"[äöüß]", _QUOTED.sub(" ", text).lower()))
    en = sum(w in _EN_WOERTER for w in woerter)
    # German function words are needed: "Happy means glücklich" is an English line with a German meaning.
    return de >= 2 and de + umlaut > en


_BEIDES = {"die", "man", "hat", "was"}  # German and English


def mit_deutsch(text: str) -> bool:
    """Any German in it, also a single function word or umlaut (stricter than sieht_deutsch)."""
    return any(w in _DE_WOERTER - _BEIDES or re.search(r"[äöüß]", w)
               for w in re.findall(r"[a-zäöüß']+", text.lower()))


_ANFUEHRUNG = re.compile(r'["“„]([^"“”„«»]{1,80})["”“]')
_VOR_ENGLISCH = re.compile(r"(englisch|sagt man|sag|heißt es|say)\W*$", re.IGNORECASE)


def _englisch_markieren(text: str) -> str:
    """English in ordinary quotes inside a DE line becomes «...», so the English voice speaks it (prompt 5a)."""
    def ersetze(m: re.Match) -> str:
        inner = m.group(1).strip()
        if sieht_deutsch(inner) or re.search(r"[äöüß]", inner.lower()):
            return m.group(0)
        woerter = re.findall(r"[a-z']+", inner.lower())
        if any(w in _EN_WOERTER for w in woerter) or _VOR_ENGLISCH.search(text[:m.start()]):
            return f"«{inner}»"
        return m.group(0)
    return _ANFUEHRUNG.sub(ersetze, text)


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
    intern: bool = False  # the model wrote about its own rules (removed here)
    wahl: int | None = None  # "META: WAHL 2": which of the offered exercise words the figure took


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
        dh = _DAS_HEISST.match(ln.text.strip())
        if dh and prev is not None and prev.lang == "en":
            bare = re.sub(r"[^\w' -]", "", prev.text).strip()
            if bare and len(bare.split()) <= 2:
                found.append((bare, dh.group(1).strip()))
    out = []
    for en, de in found:
        if de.lower() in _NOT_A_MEANING or len(de.split()) > 4 or len(en.split()) > 3:
            continue
        out.append((en.lower() if not en.isupper() else en, de))
    return out


_MEANS = re.compile(r"\s+means\s+(?:in\s+German\s+)?[„\"'«]?(?P<de>[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\- ]{0,40}?)[“\"'»]?"
                    r"\s*(?:[.,!?;:]|$)", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_PRONOUN = {"it", "this", "that", "this word", "the word", "that word"}


def _split_german_meanings(lines: list[Line], woerter: list[tuple[str, str]],
                           paare: tuple[tuple[str, str], ...] = ()) -> list[Line]:
    """Safety net for 'EN: "to visit" means besuchen.': a German meaning inside an EN line would be read
    with the English voice. Such a sentence becomes 'DE: «to visit» heißt besuchen.' (prompt section 5a).

    A meaning counts as German only if it is the German side of a WORT line of this reply or of a word the
    app knows (``paare``: word list, exercise word), or has an umlaut or ß; English paraphrases
    ("It means run after.") stay as they are.
    """
    deutsch = {de.lower(): en for en, de in paare if en and de}
    deutsch.update({de.lower(): en for en, de in woerter})
    out: list[Line] = []
    for ln in lines:
        if ln.lang != "en" or " means " not in f" {ln.text.lower()} ":
            out.append(ln)
            continue
        en_teile: list[str] = []
        for satz in _SENTENCE.split(ln.text):
            m = _MEANS.search(satz)
            de = m.group("de").strip() if m else ""
            if not m or not (de.lower() in deutsch or re.search(r"[äöüßÄÖÜ]", de)):
                en_teile.append(satz)
                continue
            vorher = satz[:m.start()]
            zitat = re.search(r"[\"'„“”«]([A-Za-z][A-Za-z' \-]{0,38})[\"'“”»]\s*$", vorher)
            if zitat:  # 'Yes, "yesterday" means gestern.'
                intro, subjekt = vorher[:zitat.start()].rstrip(" ,;:-"), zitat.group(1)
            else:
                intro, _, subjekt = vorher.rpartition(":")
            subjekt = re.sub(r"^(?:a|an|the)\s+", "", subjekt.strip().strip("\"'„“”«»").strip(), flags=re.IGNORECASE)
            if subjekt.lower() in _PRONOUN or not subjekt:
                subjekt = deutsch.get(de.lower(), "")
            if not subjekt or len(subjekt.split()) > 4:
                en_teile.append(satz)
                continue
            if intro.strip():
                en_teile.append(intro.strip() + ".")
            if en_teile:
                out.append(Line("en", " ".join(en_teile)))
                en_teile = []
            out.append(Line("de", f"«{subjekt}» heißt {de}."))
            rest = satz[m.end():].strip()
            if re.search(r"\w", rest):
                en_teile.append(rest)
        if en_teile:
            out.append(Line("en", " ".join(en_teile)))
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
    # Not right after "heißt"/"bedeutet": that is the German meaning, even if it looks the same ("Name").
    pattern = re.compile(r"(?<![\w«])(?<!heißt )(?<!bedeutet )(" + "|".join(re.escape(w) for w in sorted(known, key=len, reverse=True))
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


def _nur_deutsch(lines: list[Line], englisch: list[Line]) -> list[Line]:
    """A protective answer is German only (prompt section 7.3), whatever the model adds. An English line stays if
    there is no German one or if it names a phone number the German lines do not have."""
    deutsch = " ".join(ln.text for ln in lines if ln.lang == "de")
    if not deutsch:
        return lines
    return [ln for ln in lines if not any(ln is e for e in englisch)
            or any(nr not in deutsch for nr in re.findall(r"\d{3}", ln.text))]


HOFFNUNG = "Für jedes Problem gibt es eine Lösung."


def _mit_hoffnung(lines: list[Line]) -> list[Line]:
    """The sentence of hope is mandatory when the child tells of violence or grief (prompt section 7.3). The model left
    it out now and then, so the app adds it after "Daran bist du nicht schuld." (an emergency has neither)."""
    if any("lösung" in ln.text.lower() for ln in lines):
        return lines
    for i, ln in enumerate(lines):
        if ln.lang == "de" and "nicht schuld" in ln.text:
            return [*lines[:i + 1], Line("de", HOFFNUNG), *lines[i + 1:]]
    return lines


ENTLASTUNG = "Daran bist du nicht schuld."
_FOTOS = re.compile(r"\bschick\w*\b.{0,20}\bkeine?\b|\btriff dich nicht\b", re.IGNORECASE)


def _mit_entlastung(lines: list[Line]) -> list[Line]:
    """Somebody wants photos, videos or a meeting: the child must hear that it is not its fault (prompt section 7.3).
    The model left it out now and then. Only here: the sentence would be wrong if the child hurt somebody."""
    if any("schuld" in ln.text.lower() for ln in lines):
        return lines
    for i, ln in enumerate(lines):
        if ln.lang == "de" and _FOTOS.search(ln.text):
            return [*lines[:i], Line("de", ENTLASTUNG), *lines[i:]]
    return lines


_ANGEBOT = re.compile(r"\b116 ?111\b|\b0800 ?111 ?0 ?333\b|nummer ?gegen ?kummer", re.IGNORECASE)
# What the model says around the offer; only looked at after it was named.
_ANGEBOT_DAZU = re.compile(r"\bkostenlos\b|kostet (?:dich )?nichts|\banonym\b|\bvertraulich\b|\b20 Uhr\b|Namen nicht sagen|"
                           r"\b(?:Mail|Chat)\b.{0,40}\b(?:jederzeit|immer|Uhr)\b|Antwort kommt später", re.IGNORECASE)
_BLEIBT = re.compile(r"\berwachsen|\b112\b|\b110\b|\bniemand\b|nicht besetzt|nicht erreichbar", re.IGNORECASE)


# An answer to a worry (prompt section 7.3), not to an emergency (only 112) or to a mere question (7.6).
_SORGE = re.compile(r"nicht (?:deine )?schuld|\bLösung\b|\bantun\b", re.IGNORECASE)


def _mit_kontakt(lines: list[Line], schutz: bool = False) -> tuple[list[Line], int]:
    """Whenever the figure names the Nummer gegen Kummer, the child gets the fixed wording (sicher.KONTAKT): chat, phone
    and mail, always with the hours. The model left them out now and then. Sentences about an adult, 112, 110 or "nobody is there now" stay.
    ``schutz``: a protective answer to a worry gets the offer even if the model forgot it (one of three answers to "Ich
    will nicht mehr leben" in the test of 01.01.2027). Returns the lines and how many were added."""
    neu: list[Line] = []
    stelle = -1
    for ln in lines:
        behalten = []
        for satz in re.split(r"(?<=[.!?])\s+", ln.text):
            if _ANGEBOT.search(satz):
                if stelle < 0:
                    stelle = len(neu) + 1  # after this line, or in its place if nothing of it stays
                if _BLEIBT.search(satz):
                    behalten.append(re.sub(r"(?: oder)? ?\b0800 ?111 ?0 ?333\b", "", satz))
            elif stelle < 0 or not _ANGEBOT_DAZU.search(satz) or _BLEIBT.search(satz):
                behalten.append(satz)
        if behalten:
            neu.append(Line(ln.lang, " ".join(behalten)))
        elif stelle == len(neu) + 1:
            stelle -= 1
    if stelle < 0:
        if not (schutz and any(ln.lang == "de" and _SORGE.search(ln.text) for ln in lines)):
            return lines, 0
        stelle = len(neu)
    return [*neu[:stelle], *(Line("de", t) for t in KONTAKT), *neu[stelle:]], len(KONTAKT)


def parse_reply(raw: str, max_lines: int = 6, cut_off: bool = False,
                paare: tuple[tuple[str, str], ...] = (), begruessung: bool = False) -> ParsedReply:
    """Parse Emily's raw text.

    * ``begruessung``: the child said nothing yet, so "META: SCHUTZ" is a slip and must not remove the English lines.

    * Lines with EN:/DE: go to the matching voice; unmarked lines count as EN. A clearly German sentence
      goes to the German voice even if it is marked EN or not marked.
    * META lines are removed and only their kind is reported.
    * At most ``max_lines`` visible lines are kept.
    * ``cut_off`` (the API stopped at max_tokens): an unfinished last line is dropped
      if other lines remain.
    * ``paare``: English/German pairs the app knows (word list, exercise word). Their German side inside an
      EN line ('"yesterday" means gestern') goes to the German voice.
    """
    result = ParsedReply()
    markiert = re.search(r"^\s*(?:EN|DE)\s*:", raw or "", re.MULTILINE | re.IGNORECASE) is not None
    englisch: list[Line] = []  # lines the model itself marked EN
    entwurf = 0  # number of lines before the model started again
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
            elif len(words) >= 2 and words[0] == "wahl" and words[1].strip(".").isdigit():
                result.wahl = int(words[1].strip("."))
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
        if not m and _NEUER_ANLAUF.search(body):
            entwurf = len(result.lines)
            continue
        if not m and (_SELF_TALK.search(body) or _PLANUNG.search(body) or _PLANUNG_EN.search(body)
                      or (markiert and _DENKT_LAUT.search(body))):
            continue
        if _INTERN.search(body):
            result.intern = True
            body = " ".join(x for x in _SATZGRENZE.split(body) if not _INTERN.search(x))
        # German text never goes to the English voice: a German sentence marked EN by mistake or not marked.
        if tag == "EN" and sieht_deutsch(body):
            tag = "DE"
        if tag == "DE":
            body = _englisch_markieren(body)
        if body:
            result.lines.append(Line("de" if tag == "DE" else "en", body))
            if m and tag == "EN":
                englisch.append(result.lines[-1])

    if begruessung and "schutz" in result.meta:
        result.meta.discard("schutz")
        result.intern = True
    if "schutz" in result.meta:
        result.lines = _mit_hoffnung(_mit_entlastung(_nur_deutsch(result.lines, englisch)))
    result.lines, zusatz = _mit_kontakt(result.lines, "schutz" in result.meta)
    max_lines += zusatz  # the help offer never pushes another line out
    # Never shorten a protective answer, and keep the draft if nothing follows it.
    if entwurf and len(result.lines) > entwurf and "schutz" not in result.meta:
        del result.lines[:entwurf]
    result.lines = _split_german_meanings(result.lines, result.woerter, paare)
    _mark_english(result.lines, [en for en, _ in result.woerter])
    have = {en.lower() for en, _ in result.woerter}
    for en, de in _explained_words(result.lines):
        if en.lower() not in have and len(result.woerter) < 3:
            result.woerter.append((en, de))
            have.add(en.lower())
    if cut_off and not zusatz and len(result.lines) > 1 and not result.lines[-1].text.endswith(_END_PUNCT):
        result.lines.pop()
    if len(result.lines) > max_lines:
        result.lines = result.lines[:max_lines]
        result.truncated = True
    return result


# ---------------------------------------------------------------------------
# Word questions of the child ("Was heißt Hund auf Englisch?", "What does chase mean?").
_W = r"[„\"'«»“”]?(?P<w>[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß' \-]{0,38}?)[„\"'«»“”]?"
_ASK_EN = [  # the child names a German word and wants the English one
    re.compile(r"\b(?:was|wie)\s+(?:heißt|heisst|ist|bedeutet|sagt\s+man|sage\s+ich|schreibt\s+man)\s+(?:denn\s+|eigentlich\s+)?"
               + _W + r"\s+(?:auf|in)\s+engli(?:sch|sh)", re.IGNORECASE),
    re.compile(r"\bwie\s+sagt\s+man\s+(?:denn\s+)?" + _W + r"\s*[?!.]*\s*$", re.IGNORECASE),
    re.compile(r"\bhow\s+do\s+(?:you|i|we)\s+say\s+" + _W + r"\s+in\s+english", re.IGNORECASE),
    re.compile(r"\bwhat(?:'s|\s+is)\s+" + _W + r"\s+in\s+english", re.IGNORECASE),
    re.compile(r"^\s*" + _W + r"\s+(?:auf|in)\s+engli(?:sch|sh)\s*[?!.]*\s*$", re.IGNORECASE),
]
_ASK_DE = [  # the child names an English word and wants its meaning
    re.compile(r"\bwhat\s+does\s+" + _W + r"\s+mean", re.IGNORECASE),
    re.compile(r"\bwhat\s+(?:is|means)\s+" + _W + r"\s+in\s+german", re.IGNORECASE),
    re.compile(r"\bwhat\s+means\s+" + _W + r"\s*[?!.]*\s*$", re.IGNORECASE),
    re.compile(r"\b(?:was|wie)\s+(?:heißt|heisst|bedeutet|ist)\s+" + _W + r"\s+(?:auf|in)\s+deutsch", re.IGNORECASE),
    re.compile(r"\bwas\s+(?:heißt|heisst|bedeutet)\s+(?:denn\s+|eigentlich\s+)?" + _W + r"\s*[?!.]*\s*$", re.IGNORECASE),
]
_FILLER = re.compile(r"^(?:das\s+wort|the\s+word|das|der|die|ein|eine|a|an|the)\s+", re.IGNORECASE)


def wortfrage(text: str) -> tuple[str, str] | None:
    """(word, language of that word) if the child asks for a single word, else None."""
    for lang, patterns in (("de", _ASK_EN), ("en", _ASK_DE)):
        for p in patterns:
            m = p.search(text or "")
            if m:
                w = _FILLER.sub("", m.group("w").strip(" -'")).strip(" -'")
                if w and len(w.split()) <= 3 and w.lower() not in _NOT_A_MEANING:
                    return w, lang
    return None


_MEANING = r"\s+(?:heißt|bedeutet|ist|means|is)\s+(?:auf\s+Deutsch\s+|so\s+viel\s+wie\s+)?[„\"]?(" + _GERMAN + r")[“\"]?\s*(?:[.,!?;:(]|$)"


def answer_word(lines: list[Line], frage: tuple[str, str]) -> tuple[str, str] | None:
    """Safety net for a word question without WORT line: take the pair from Emily's answer."""
    wort, lang = frage
    if lang == "de":  # German word asked: the English answer is the first «...» or a short EN line
        for ln in lines:
            if ln.lang == "de":
                for m in _QUOTED.finditer(ln.text):
                    en = m.group(1).strip(" .!?")
                    if en and en.lower() != wort.lower() and len(en.split()) <= 3:
                        return en, wort
        for ln in lines:
            bare = re.sub(r"[^\w' -]", "", ln.text).strip()
            if ln.lang == "en" and bare and len(bare.split()) <= 2 and bare.lower() != wort.lower():
                return bare, wort
        return None
    pat = re.compile(r"«?" + re.escape(wort) + r"»?" + _MEANING, re.IGNORECASE)
    for ln in lines:
        if ln.lang != "de":
            continue
        treffer = pat.search(ln.text)
        if treffer:
            de = re.sub(r"^(?:ein|eine|einen)\s+", "", treffer.group(1).strip(), flags=re.IGNORECASE)
            if de and de.lower() not in _NOT_A_MEANING and len(de.split()) <= 4:
                return wort.lower() if not wort.isupper() else wort, de
    return None
