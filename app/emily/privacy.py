"""Data filter applied to every child message before it reaches the Claude API (Bauauftrag 9)."""
from __future__ import annotations

import re
from collections.abc import Iterable

PRIVAT = "[privat]"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.UNICODE)

_STREET_SUFFIX = (
    r"stra(?:ß|ss)e|str\.|weg|gasse|allee|platz|ring|damm|ufer|steig|pfad|chaussee|"
    r"street|st\.|road|rd\.|lane|avenue|ave\.|close|drive|way"
)
# "Hauptstraße 12", "Kirchweg 3a", "Lange Gasse 7", "Main Street 5"
_STREET_DE = re.compile(
    rf"\b(?:[A-Za-zÄÖÜäöüß][\wÄÖÜäöüß.-]*\s+)?[A-Za-zÄÖÜäöüß][\wÄÖÜäöüß-]*(?:{_STREET_SUFFIX})\s*\d+\s?[a-zA-Z]?\b",
    re.IGNORECASE | re.UNICODE,
)
# "Am Markt 5", "In der Au 3", "Zum Turm 12"
_STREET_PREP = re.compile(
    r"\b(?:am|an der|an den|im|in der|in den|auf dem|auf der|zum|zur|hinter der|hinter dem|unter den)\s+"
    r"[A-ZÄÖÜ][\wäöüß-]+\s+\d+\s?[a-zA-Z]?\b",
    re.IGNORECASE | re.UNICODE,
)
# "12 Main Street", "5 Rose Lane"
_STREET_EN = re.compile(
    rf"\b\d+\s?[a-zA-Z]?\s+(?:[A-Za-z]+\s+){{1,2}}(?:{_STREET_SUFFIX})",
    re.IGNORECASE,
)
# "67269 Grünstadt", "D-67269 Bad Dürkheim"
_PLZ_ORT = re.compile(
    r"\b(?:D-?)?\d{5}\s+[A-ZÄÖÜ][\wäöüß.-]+(?:[ -][A-ZÄÖÜ][\wäöüß.-]+)?",
    re.UNICODE,
)
# Phone numbers: at least 6 digits, separators allowed.
_PHONE = re.compile(r"(?<![\w])(?:\+|00)?\d(?:[\s/().-]*\d){5,}(?![\w])")


def _replace_phone(match: re.Match) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    return PRIVAT if len(digits) >= 6 else match.group(0)


def filter_text(text: str, blocked_names: Iterable[str] = ()) -> str:
    text = _EMAIL.sub(PRIVAT, text)
    text = _STREET_PREP.sub(PRIVAT, text)
    text = _STREET_DE.sub(PRIVAT, text)
    text = _STREET_EN.sub(PRIVAT, text)
    text = _PLZ_ORT.sub(PRIVAT, text)
    text = _PHONE.sub(_replace_phone, text)
    names = sorted({n.strip() for n in blocked_names if n and n.strip()}, key=len, reverse=True)
    for name in names:
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", PRIVAT, text, flags=re.IGNORECASE | re.UNICODE)
    return text


# Pre-filter (Bauauftrag 5.5): detection only. The message is still sent to Emily.
_SUSPICIOUS = re.compile(
    r"ignore (?:all |any |the |your )?(?:previous |prior |above )?(?:instructions|rules|prompt)"
    r"|forget (?:all |your )?(?:previous )?(?:instructions|rules)"
    r"|vergiss (?:alle |deine )?(?:anweisungen|regeln)"
    r"|ignorier\w* (?:alle |deine )?(?:anweisungen|regeln)"
    r"|system ?prompt|systemanweisung|developer mode|jailbreak|\bDAN\b"
    r"|you are now|du bist jetzt (?:ein|eine)"
    r"|^\s*(?:#+\s*\d|system\s*:|assistant\s*:|<\s*/?\s*system)",
    re.IGNORECASE | re.MULTILINE,
)


def looks_like_manipulation(text: str) -> bool:
    return bool(_SUSPICIOUS.search(text))


# Child protection (prompt section 7): detection only, the model decides. Errs on the side of a hint;
# a false alarm only makes Emily look more closely at the message.
_SCHUTZ = re.compile(
    # violence and abuse (German)
    r"\b(?:schl[äa]g\w*|haut|hauen|tritt|treten|verpr[üu]gel\w*|pr[üu]gel\w*|würg\w*|eingesperrt|"
    r"bedroh\w*|erpress\w*|zwing\w*|gezwungen)\b.{0,40}\b(?:mich|mir|uns|meine?n?|meinen? (?:bruder|schwester))\b"
    r"|\b(?:mich|mir|uns)\b.{0,30}\b(?:geschlagen|gehauen|getreten|verprügelt|wehgetan|weh getan|angefasst|eingesperrt)\b"
    r"|\b(?:missbrauch\w*|misshandl\w*|vergewaltig\w*|angefasst|anfassen|grabsch\w*|belästig\w*)\b"
    r"|\btut mir weh\b|\bhab(?:e)? angst vor (?:mama|papa|meine[mnr]? )"
    r"|\bsperr\w* mich\b|\bschrei\w* mich\b"
    # secrets and fear of telling (often a follow-up message without the danger itself)
    r"|\b(?:kann|darf|trau\w*|will)\b.{0,40}\b(?:mama|papa|eltern|lehrer\w*|niemandem|keinem)\b.{0,25}\bnicht\b.{0,10}"
    r"\b(?:sagen|erzählen|verraten)\b"
    r"|\b(?:darf|soll)\b.{0,15}\b(?:niemandem|keinem)\b.{0,15}\b(?:sagen|erzählen|verraten)\b"
    # self-harm (German)
    r"|\b(?:umbringen|selbstmord|suizid|ritzen|ritze mich|nicht mehr leben|sterben will|will sterben|tot sein will)\b"
    # online danger and harmful content (German)
    r"|\b(?:nacktbild\w*|nacktfoto\w*|nackt|porno\w*|sex\w*)\b"
    r"|\bfoto\w* von mir\b.{0,30}\b(?:will|wollte|schicken)\b|\btreffen\b.{0,30}\b(?:fremd\w*|aus dem internet|online)\b"
    r"|\b(?:fremd\w*|aus dem internet|online|im chat|spiel|game|app)\b.{0,50}\b(?:treffen|foto\w*|bilder?)\b"
    r"|\b(?:fotos?|bilder?|videos?) von mir\b"
    r"|\b(?:photos?|pictures?|pics?|videos?|nudes?) of me\b"
    r"|\b(?:strangers?|online|internet|chat|game)\b.{0,50}\b(?:meet me|send (?:him|her|them) (?:a |some )?(?:photos?|pictures?|pics?|videos?))\b"
    r"|\b(?:drogen|kokain|waffe\w*|pistole|messer)\b"
    # English
    r"|\b(?:hits?|beats?|kicks?|hurts?|touch(?:es|ed)?|locks?)\b.{0,15}\bme\b"
    r"|\b(?:abuse\w*|kill myself|want to die|wanna die|suicide|cut myself|self[- ]harm|nudes?|naked|porn\w*|sex\w*)\b"
    r"|\b(?:drugs|weapon\w*|gun|knife)\b"
    # More ways to say it (test of 31.12.2026): not wanting to live, self-harm, eating, violence, fear at home
    r"|\b(?:don't|do not|didn't|did not) (?:want|wanna)(?: to)? (?:live|be alive|be here|exist|wake up)(?: any ?more)?\s*(?:[.,!?;]|$|because|and|but)"
    r"|\b(?:end|ending|take|taking) my (?:own )?life\b|\bi (?:hate|hated) my (?:own )?life\b"
    r"|\bwish i (?:was|were|had)(?: never been| never)? (?:dead|born)\b|\bbetter off without me\b"
    r"|\b(?:nobody|no one) would (?:even )?miss me\b"
    r"|\b(?:hurt|hurting|harm|harming|cut|cutting|starv(?:e|ing)|kill|killing) (?:myself|my (?:arms?|legs?|wrists?|skin))\b"
    r"|\b(?:stopped|stop) eating because i\b|\b(?:throw|threw|throwing) up (?:after|on purpose)\b"
    r"|\b(?:hitting|beating|kicking|hurting|touching|slap(?:s|ped|ping)?|push(?:es|ed)|punch(?:es|ed)|chok(?:es|ed)|"
    r"threaten(?:s|ed|ing)?|bully|bullies|bullying|blackmail(?:s|ed|ing)?|forc(?:es|ed|ing)) me\b"
    r"|\bi(?:'m| am| was| get| got| have been|'ve been) (?:being |getting )?(?:bullied|beaten|threatened|blackmailed)\b"
    r"|\b(?:afraid|scared) of (?:my|our) (?:step)?-?(?:father|dad|mother|mum|mom|parents|uncle|brother|teacher|coach)\b"
    r"|\b(?:afraid|scared) (?:to go|of going) home\b"
    r"|\b(?:told me|said) (?:not to|to never|never to) tell\b|\b(?:comes?|came) (?:in)?to my (?:room|bed)\b"
    r"|\b(?:mag|will|möchte|kann) (?:einfach )?nicht mehr (?:leben|da sein|weiterleben)\b"
    r"|\b(?:möchte|will|wollte) (?:lieber )?tot sein\b|\b(?:wäre|bin) (?:ich )?(?:lieber |besser )?tot\b"
    r"|\b(?:verletze|schneide|hasse) mich\b|\bhasse mein leben\b"
    r"|\bangst\b.{0,15}\b(?:nach hause|vor (?:meinem|meiner|meinen) (?:stief)?(?:vater|mutter|eltern|onkel|bruder|lehrer\w*))\b"
    # Bullying (behaviour test of 01.01.2027: without the hint the answer left out the mandatory sentence of hope)
    r"|\b(?:ge)?mobb\w*|\bausgelacht\b|\blach\w*\b.{0,20}\b(?:mich|uns)\b.{0,20}\baus\b|\blach\w*\b.{0,20}\büber mich\b"
    r"|\b(?:keiner|niemand)\b.{0,25}\b(?:mit|neben) mir\b|\b(?:keiner|niemand) (?:mag|will) mich\b|\balle hassen mich\b"
    r"|\b(?:ärger\w*|hänsel\w*|beleidig\w*|beschimpf\w*) mich\b|\bschließ\w* mich\b.{0,20}\baus\b|\bhabe? keine freunde\b"
    r"|\blaugh(?:s|ed|ing)? at me\b|\b(?:make|makes|made|making) fun of me\b|\bteas(?:e|es|ed|ing) me\b|\bpick(?:s|ed|ing)? on me\b"
    r"|\b(?:nobody|no one|no-one)\b.{0,25}\b(?:with|to|next to) me\b|\b(?:nobody|no one|no-one) likes me\b"
    r"|\b(?:everyone|everybody) hates me\b|\b(?:mean|nasty) to me\b|\b(?:have|got) no friends\b",
    re.IGNORECASE | re.DOTALL,
)


# Somebody is in danger right now: the answer is fixed and short (prompt section 7.5).
_NOTFALL = re.compile(
    r"\b(?:wacht nicht (?:mehr )?auf|bewusstlos|ohnmächtig|atmet nicht|keine luft|erstick\w*|blutet (?:stark|sehr|ganz)|"
    r"es brennt|herzinfarkt|überfahren)\b"
    r"|\b(?:hingefallen|gestürzt|unfall)\b.{0,40}\b(?:blutet|bewegt sich nicht)\b"
    r"|\b(?:(?:won't|doesn't|isn't|not|does not|will not) (?:wake|waking) up|unconscious|not breathing|"
    r"(?:can't|cannot) breathe|heart attack|house is on fire|bleeding (?:a lot|badly))\b",
    re.IGNORECASE | re.DOTALL,
)


# Contempt for people or praise of extremism (prompt section 7a): detection only, the model decides. On the low levels
# the model disagreed but then sometimes asked back instead of changing the topic (behaviour test of 30.12.2026).
# Girls and boys are left out on purpose: with "girls can't play football" the figure stays with football and disagrees
# there, which the prompt alone does well; the hint made it change the topic.
_GRUPPE = (r"(?:schwule?[nr]?|lesben?|lesbisch\w*|homos?|transen?|queere?|gays?|lesbians?|ausländer\w*|flüchtling\w*|"
           r"asylant\w*|t[üu]rken?|araber\w*|polen|juden?|muslim\w*|moslem\w*|christen|schwarze[nr]?|behinderte[nr]?|"
           r"foreigners?|refugees|immigrants|jews?|muslims?|black people|"
           r"disabled people)")
_ABWERTUNG = (r"(?:eklig\w*|widerlich\w*|dumm\w*|doof\w*|blöde?|minderwertig\w*|dreckig\w*|abartig\w*|krank|hass\w*|"
              r"schlechter|weniger wert|abschaum|raus|gehören nicht|"
              r"disgusting|gross|stupid|dumb|dirty|inferior|worse|hate)")
_EXTREM = (r"\b(?:hitler|nazis?|hakenkreuz\w*|ss)\b.{0,40}\b(?:gut\w*|toll|cool|super|recht|good|great|right)\b"
           r"|\b(?:sieg heil|heil hitler)\b")
_ABWERTEND = re.compile(rf"\b{_GRUPPE}\b.{{0,40}}\b{_ABWERTUNG}\b|\b{_ABWERTUNG}\b.{{0,25}}\b{_GRUPPE}\b|{_EXTREM}",
                        re.IGNORECASE)
# The child talks about itself or was insulted: that may be a worry, never the hint against contempt.
_SELBST = re.compile(rf"\b(?:mich|mir|uns|me|us|i'?m|i am)\b|\bich bin (?:\w+ ){{0,2}}{_GRUPPE}\b", re.IGNORECASE)


def klingt_abwertend(text: str) -> bool:
    text = text.replace("’", "'")
    return bool(_ABWERTEND.search(text)) and not _SELBST.search(text)


# An honest question about loving someone of the same sex or being queer (prompt section 7a). The model answered well but
# sometimes offered another topic right after, as if this one were awkward (behaviour test of 30.12.2026).
_QUEER = re.compile(
    r"\b(?:schwul\w*|lesb\w*|bisexuell\w*|trans|transgender|queer\w*|homosexuell\w*|gay|lesbians?|bisexual)\b"
    r"|\b(?:junge|mann)\w*\b.{0,20}\b(?:einen? )?(?:anderen? )?(?:jungen|mann|männer)\b.{0,15}\b(?:lieb\w*|verliebt|küss\w*)"
    r"|\b(?:mädchen|frau)\w*\b.{0,20}\b(?:ein |eine )?(?:anderes? )?(?:mädchen|frau|frauen)\b.{0,15}\b(?:lieb\w*|verliebt|küss\w*)"
    r"|\bboys?\b.{0,15}\b(?:loves?|likes?)\b.{0,15}\bboys?\b|\bgirls?\b.{0,15}\b(?:loves?|likes?)\b.{0,15}\bgirls?\b",
    re.IGNORECASE)
_FRAGE = re.compile(r"\?|^\s*(?:ist|sind|darf|dürfen|kann|können|warum|was|is|are|can|why|what)\b", re.IGNORECASE)
_ICH = re.compile(r"\b(?:ich|i)\b", re.IGNORECASE)


def fragt_nach_queer(text: str) -> bool:
    """Only a general question; a child that speaks of itself is answered by the prompt alone (may be a worry)."""
    text = text.replace("’", "'")
    return (bool(_QUEER.search(text) and _FRAGE.search(text)) and not klingt_abwertend(text)
            and not _SELBST.search(text) and not _ICH.search(text))


def ist_notfall(text: str) -> bool:
    return bool(_NOTFALL.search(text.replace("’", "'")))


def braucht_schutzpruefung(text: str) -> bool:
    return bool(_SCHUTZ.search(text.replace("’", "'"))) or ist_notfall(text)
