"""POST /ask: the pilot LoRA writes a one-sentence answer about a photo already sent to /describe; the cached v5 JSON is
the fact. Sentence readers (norm, mentions, parse_count, parse_yesno) are copies of SGP tools/score_free_text.py, the
scorer behind the accepted pilot numbers (species F1 0.735, yes/no 0.866, count 0.875 on val_select_text_200)."""

import re

from .model_io import SPECIES
from .parser import MAX_PER_SPECIES
from .species import display_names


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_\-]", " ", t.lower())).strip()


def pretty(sp: str) -> str:
    """make_varied_dataset.pretty: 'SpottedSpurge' -> 'spotted spurge' (the names the pilot was trained to write)."""
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", sp.replace("_", " "))
    return " ".join(w if w in {"Benghal", "German"} else w.lower() for w in s.split())


def aliases(scientific: dict) -> dict:
    """species -> regex of its names: pretty, raw, raw without spaces, scientific (+ without ' spp.'), display name."""
    out = {}
    for sp in SPECIES:
        sci = scientific.get(sp, "")
        a = {norm(pretty(sp)), norm(sp), norm(sp).replace(" ", ""), norm(display_names()[sp])}
        a |= {norm(sci), norm(sci.replace(" spp.", ""))} if sci else set()
        alt = "|".join(sorted(map(re.escape, a), key=len, reverse=True))
        out[sp] = re.compile(r"(?<![a-z])(" + alt + r")(?![a-z])")
    return out


NEGATED = re.compile(r"(\bno|\bnot|\bdon'?t see any|\bdo not see any|\bwithout)\s+$")


def mentions(text: str, names: dict) -> list:
    """Species named in the text, in text order, without repeats; a name right after "no"/"not"/"without" is skipped."""
    t = norm(text)
    found = sorted((m.start(), sp) for sp, pat in names.items() for m in pat.finditer(t)
                   if not NEGATED.search(re.split(r"[.;:!?,]", t[:m.start()])[-1]))
    return list(dict.fromkeys(sp for _, sp in found))


NUM_WORDS = {w: i for i, w in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
                                         "ten", "eleven", "twelve"])}
COUNT_RE = re.compile(r"\b(?:(?P<cap>at least 10|10 or more|more than 10|over 10)|(?P<d>\d+)|(?P<w>"
                      + "|".join(NUM_WORDS)
                      + r")|(?P<single>a single)|(?P<zero>none|no|don'?t see|do not see|not see))\b", re.I)


def parse_count(text: str):
    """First count stated in the answer: an int, '10+' for a capped count, or None if unreadable."""
    m = COUNT_RE.search(norm(text).replace("ten or more", "10 or more").replace("at least ten", "at least 10"))
    if not m:
        return None
    if m["cap"]:
        return "10+"
    if m["d"]:
        return int(m["d"])
    if m["w"]:
        return NUM_WORDS[m["w"].lower()]
    return 1 if m["single"] else 0


def parse_yesno(text: str):
    t = norm(text)
    m = re.match(r"\W*(yes|no)\b", t)
    if m:
        return m[1] == "yes"
    if re.search(r"don'?t see|do not see|not present|isn'?t|is no |are no |none", t):
        return False
    if re.search(r"\bthere (is|are)\b|\bi (can )?see\b|present", t):
        return True
    return None


def question_type(question: str, names: dict):
    """(type, asked species or None). The 6 training question types (make_varied_dataset prompt pools); count, locate,
    stage and yes/no always name a species, describe and species never do."""
    t, asked = norm(question), mentions(question, names)
    if not asked:
        return ("species" if re.search(r"\b(species|kinds?|names?)\b", t) else "describe"), None
    if re.search(r"\bhow many\b|\bcount\b|\bnumber of\b", t):
        return "count", asked[0]
    if re.search(r"\bwhere\b|\blocate\b|\bpoint out\b|\bbox\b", t):
        return "locate", asked[0]
    if re.search(r"\bstage\b|\bflower|\bseed|far along|mature", t):  # \b: "dayflower" is a species
        return "stage", asked[0]
    return "yesno", asked[0]


def _plants(n: int) -> str:
    return f"{n} plant" + ("" if n == 1 else "s")


def json_fact(qtype: str, asked, plants: list) -> str:
    """The cached v5 JSON as one sentence (returned instead of the pilot's sentence when they disagree)."""
    counts = {}
    for p in plants:
        counts[p["species"]] = counts.get(p["species"], 0) + 1
    name = display_names()
    if qtype in ("describe", "species"):
        if not counts:
            return "I don't see any weeds."
        parts = [f"{name[s].lower()} ({_plants(n)})" for s, n in counts.items()]
        return "I see " + (parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]) + "."
    n = counts.get(asked, 0)
    if not n:
        return f"No, I don't see any {name[asked].lower()}."
    if qtype == "count":
        return f"I count {'at least 10' if n >= MAX_PER_SPECIES else n} {name[asked].lower()} plant{'s' * (n != 1)}."
    return f"Yes, I see {name[asked].lower()} ({_plants(n)})."


def disagrees(qtype: str, asked, sentence: str, plants: list, names: dict) -> bool:
    """True when the sentence contradicts the JSON on species or count. An unreadable sentence is not a disagreement."""
    have = {p["species"] for p in plants}
    if qtype in ("describe", "species"):
        return set(mentions(sentence, names)) != have
    if qtype == "count":
        said, n = parse_count(sentence), sum(p["species"] == asked for p in plants)
        return said is not None and said != n and not (said == "10+" and n >= MAX_PER_SPECIES)
    said = parse_yesno(sentence) if qtype == "yesno" else asked in mentions(sentence, names)
    return said is not None and said != (asked in have)


def answer(question: str, sentence: str, plants: list, names: dict) -> dict:
    """The /ask fields that come from the sentence and the cached plants (with their masks)."""
    qtype, asked = question_type(question, names)
    disagreement = disagrees(qtype, asked, sentence, plants, names)
    final = json_fact(qtype, asked, plants) if disagreement else sentence
    wanted = set(mentions(question, names)) | set(mentions(final, names))
    shown = plants if qtype == "describe" else [p for p in plants if p["species"] in wanted]
    return {"question_type": qtype, "asked_species": asked, "answer": final, "disagreement": disagreement,
            "model_answer": sentence, "plants": shown}
