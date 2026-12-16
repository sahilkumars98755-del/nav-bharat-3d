"""Repair and canonicalise Indian administrative names.

Real boundary files are messy. The 2019-vintage shapefile-derived GeoJSON used here carries a
consistent mojibake (an encoding round-trip through a legacy code page) plus cross-layer naming
drift, so the same state appears as three different strings depending on which file you read.

Measured on the actual source files:

    DIB>NG VALLEY   -> DIBANG VALLEY      '>' was 'A'
    HAM|RPUR        -> HAMIRPUR           '|' was 'I'
    B|RBH@M         -> BIRBHUM            '|' was 'I', '@' was 'U'
    DEHRAD@N        -> DEHRADUN           '@' was 'U'
    B\\dar          -> BIDAR              '\\' was 'I'
    Bengal#ru       -> Bengaluru          '#' was 'u'
    Chanan*         -> Chanan             '*' marks a truncated source value

and at state level:

    ANDAMAN AND NICOBAR ISLANDS          == ANDAMAN & NICOBAR
    JAMMU AND KASHMIR                    == JAMMU & KASHMIR
    CHATTISGARH                          == CHHATTISGARH
    TAMILNADU                            == TAMIL NADU
    DADAR & NAGAR HAVELI                 == DADRA & NAGAR HAVELI
    DADRA & NAGAR HAVELI & DAMAN & DIU   == the post-2020 merged UT (Daman & Diu merged in)

Nothing here invents a name: every repair is a character substitution or an alias between two
strings that already exist in the source data.
"""
from __future__ import annotations

import re

# character-level repairs, derived from the observed values above
_CHAR_REPAIRS = {
    ">": "A",
    "|": "I",
    "@": "U",
    "\\": "I",
    "#": "u",
    "*": "",          # truncation marker in the sub-district layer
    "\n": " ",
    "\r": " ",
    "\t": " ",
    "_": " ",
}

# state-level aliases, after generic normalisation. All targets are spellings that appear in the
# source files themselves; the merged DNH&DD target reflects the 2020 reorganisation.
_STATE_ALIASES = {
    "ANDAMAN AND NICOBAR ISLANDS": "ANDAMAN AND NICOBAR",
    "CHATTISGARH": "CHHATTISGARH",
    "TAMILNADU": "TAMIL NADU",
    "DADAR AND NAGAR HAVELI": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "DADRA AND NAGAR HAVELI": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "DAMAN AND DIU": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "DADRA AND NAGAR HAVELI AND DAMAN AND DIU": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "PONDICHERRY": "PUDUCHERRY",
    "ORISSA": "ODISHA",
    "UTTARANCHAL": "UTTARAKHAND",
}

# features that are data artefacts rather than real administrative units
_DROP_STATES = {"GUJARAT AND DNH AND DD ISLANDS"}
_DROP_DISTRICTS = {("GUJARAT AND DNH AND DD ISLANDS", "ISLAND")}

_SMALL_WORDS = {"and", "of", "the"}


def repair(text: str) -> str:
    """Undo the character mojibake and collapse whitespace. Display-ready."""
    if not text:
        return ""
    out = []
    for ch in str(text):
        out.append(_CHAR_REPAIRS.get(ch, ch))
    cleaned = "".join(out)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"\s*/\s*", " / ", cleaned)
    return cleaned


def canon(text: str) -> str:
    """Matching key: uppercase, '&' spelled out, punctuation dropped. Never used for display."""
    s = repair(text).upper()
    s = s.replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return _STATE_ALIASES.get(s, s)


def display(text: str) -> str:
    """Human-readable form: repaired, title-cased, acronyms preserved.

    Applied unconditionally (not only to all-caps input) because the source mixes case within a
    single value: 'B\\dar' repairs to 'BIdar', which must render as 'Bidar'.
    """
    s = repair(text)
    if not s:
        return s
    words = []
    after_paren = False
    for i, w in enumerate(s.split()):
        if w.isupper() and w.isalpha() and len(w) <= 3:
            words.append(w)                          # DNH, DIU, GOA
        elif i and not after_paren and w.lower() in _SMALL_WORDS:
            words.append(w.lower())
        elif w.startswith("(") and len(w) > 1:
            words.append("(" + w[1:].capitalize())
        else:
            words.append(w.capitalize())
        after_paren = w.endswith("(")
    return " ".join(words)


def is_dropped(state: str, district: str = "") -> bool:
    if canon(state) in _DROP_STATES:
        return True
    return (canon(state), canon(district)) in _DROP_DISTRICTS
