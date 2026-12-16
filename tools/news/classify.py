"""Turn a news article into a typed civic problem, resolved to a hierarchy node.

Rule-based on purpose: it is inspectable, deterministic, costs nothing, and every decision can be
printed. It is a heuristic, not an LLM -- `confidence` reflects keyword evidence and source count,
not semantic understanding. Expect ~0.7 precision on clean feeds; tune TAXONOMY for your own corpus.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

# problem type -> vocabulary. `strong` terms carry 2x weight, `weak` 1x.
TAXONOMY: dict[str, dict] = {
    "AIR_POLLUTION": {
        "label": "Air pollution",
        "strong": [
            "air quality index", "aqi", "pm2.5", "pm10", "smog", "stubble burning",
            "hazardous air", "air pollution", "air quality", "pollution levels",
            "graded response action plan", "smog tower"
        ],
        "weak": [
            "pollution", "dust", "emissions", "vehicular", "smoke", "haze"
        ],
    },
    "WATER_POLLUTION": {
        "label": "Water pollution",
        "strong": [
            "sewage discharge", "contaminated water", "water pollution", "effluent",
            "industrial waste into", "river foam", "untreated sewage", "river pollution",
            "foaming river", "toxic water"
        ],
        "weak": [
            "sewage", "contaminated", "effluent", "toxic", "foam", "dissolved oxygen"
        ],
    },
    "FLOODING": {
        "label": "Urban flooding",
        "strong": [
            "waterlogging", "waterlogged", "flooded", "flooding", "inundated",
            "overflowing drain", "heavy rain alert", "flash flood", "floodwaters",
            "feet of water", "flood alert", "storm water drain"
        ],
        "weak": [
            "rain", "monsoon", "drain", "submerged", "downpour", "flood", "underpass",
            "rainwater"
        ],
    },
    "TRAFFIC": {
        "label": "Traffic congestion",
        "strong": [
            "traffic jam", "gridlock", "traffic congestion", "road closed", "diversion",
            "traffic snarl", "bottleneck", "hours-long jam", "signal failure",
            "wrong-side driving", "vehicles diverted"
        ],
        "weak": [
            "traffic", "congestion", "commute", "vehicles", "jam", "crawled"
        ],
    },
    "POTHOLES": {
        "label": "Road condition",
        "strong": [
            "pothole", "potholes", "cratered road", "road caved in", "broken road",
            "road repair", "pothole-ridden", "bad roads", "crater"
        ],
        "weak": [
            "road", "patchwork", "asphalt", "carriageway", "resurfaced"
        ],
    },
    "WATER_CRISIS": {
        "label": "Water supply crisis",
        "strong": [
            "water crisis", "water shortage", "no water supply", "tanker supply",
            "borewell dried", "reservoir level", "water rationing", "water supply disrupted",
            "dry taps", "water tanker", "groundwater depletion"
        ],
        "weak": [
            "water", "shortage", "supply cut", "drought", "tanker"
        ],
    },
    "WASTE_MANAGEMENT": {
        "label": "Solid waste",
        "strong": [
            "garbage dump", "solid waste", "landfill", "waste segregation", "dumping ground",
            "plastic waste", "open burning of waste", "waste collection", "garbage collection",
            "not been collected", "uncleared", "collection van"
        ],
        "weak": [
            "garbage", "trash", "litter", "dump", "waste", "sanitation"
        ],
    },
    "POWER_OUTAGE": {
        "label": "Power supply",
        "strong": [
            "power outage", "power cut", "blackout", "grid failure",
            "electricity supply disrupted", "power disruption", "unscheduled power cut",
            "transformer burst", "power supply hit"
        ],
        "weak": [
            "outage", "electricity", "load shedding", "power"
        ],
    },
    "PUBLIC_HEALTH": {
        "label": "Public health",
        "strong": [
            "dengue", "malaria", "cholera", "outbreak", "hospital bed shortage", "epidemic",
            "vector-borne", "dengue cases", "malaria cases", "waterborne", "hospital bed"
        ],
        "weak": [
            "health", "cases", "infection", "fever", "hospital"
        ],
    },
    "HEAT_STRESS": {
        "label": "Heat stress",
        "strong": [
            "heatwave", "heat wave", "record temperature", "severe heat", "heatstroke",
            "red alert heat", "heatwave conditions", "heat wave alert"
        ],
        "weak": [
            "heat", "temperature", "hot", "summer"
        ],
    },
    "JUDICIAL_BACKLOG": {
        "label": "Judicial backlog",
        "strong": [
            "pending cases", "cases pending",
            "case backlog", "judicial backlog", "courts adjourned",
            "undertrial", "litigation delay", "adjournment", "fast-track court", "undertrials",
            "legal aid"
        ],
        "weak": [
            "court", "hearing", "verdict", "judiciary", "case"
        ],
    },
    "STRAY_ANIMALS": {
        "label": "Stray animals",
        "strong": [
            "stray dog", "stray cattle", "dog bite", "cattle menace", "monkey menace",
            "stray dogs", "dog menace"
        ],
        "weak": [
            "stray", "animals", "bite", "cattle"
        ],
    },
}

SOURCE_WEIGHT = {"toi": 1.0, "ndtv": 1.0, "gnt": 0.8, "gdelt": 0.7, "fixture": 0.5}

_TOKEN = re.compile(r"[a-z0-9.]+(?:[ -][a-z0-9.]+)?")
_TERM_CACHE: dict[str, "re.Pattern[str]"] = {}


def _term_re(term: str) -> "re.Pattern[str]":
    """Word-boundary matcher, cached.

    Plain substring matching is wrong here: 'aqi' is inside 'Aaqib', 'water' is inside 'watermelon',
    'east' is inside 'easterly'. Boundaries on both sides are what make a lexicon usable.
    """
    compiled = _TERM_CACHE.get(term)
    if compiled is None:
        compiled = re.compile(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])")
        _TERM_CACHE[term] = compiled
    return compiled


def _has(text: str, term: str) -> bool:
    return _term_re(term).search(text) is not None


def _score(text: str, terms: list[str], weight: float) -> float:
    total = 0.0
    for term in terms:
        if _has(text, term):
            total += weight
    return total


# District names that are also ordinary English words. "East" is a Delhi district, but it is also
# how every article describes a direction, so it only counts when its state is named too.
GENERIC_DISTRICT_NAMES = {
    "east", "west", "north", "south", "central", "city", "urban", "rural", "new", "old",
    "nagar", "town", "main", "upper", "lower",
}


@dataclass
class Gazetteer:
    """Name -> hierarchy node. Longest-name-first matching avoids 'Goa' matching inside 'Goa East'."""
    states: dict[str, str] = field(default_factory=dict)      # lowercase name -> node id
    districts: dict[str, tuple[str, str, dict]] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    state_name_by_id: dict[str, str] = field(default_factory=dict)
    aliases: dict[str, tuple[str, str]] = field(default_factory=dict)   # "mumbai" -> (district, state)

    @classmethod
    def from_hierarchy(cls, path: str | Path) -> "Gazetteer":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        gz = cls()
        found: list[tuple[str, str, str, dict, float]] = []   # name, id, parent, bbox, area

        def walk(node):
            name = str(node.get("name", "")).strip().lower()
            if node.get("level") == "state" and name:
                gz.states[name] = node["id"]
                gz.state_name_by_id[node["id"]] = name
            elif node.get("level") == "district" and name:
                found.append((name, node["id"], node["parentId"], node.get("bbox", {}),
                              float(node.get("areaKm2", 0.0))))
            for child in node.get("children", []) or []:
                walk(child)

        walk(data["root"])

        for name, did, parent, bbox, _area in found:
            gz.districts.setdefault(name, (did, parent, bbox))
        gz.order = sorted(gz.districts, key=len, reverse=True)

        # City aliases: news says "Mumbai", the district is "Mumbai City". Derive the alias from the
        # district's own first token rather than a hand-written table, so it stays correct as the
        # boundary data changes. Largest district wins a contested alias ("Mumbai" -> Mumbai City,
        # not Mumbai Suburban).
        for name, did, parent, _bbox, area in sorted(found, key=lambda r: -r[4]):
            tokens = name.split()
            if len(tokens) < 2:
                continue
            alias = tokens[0]
            if len(alias) < 4 or alias in GENERIC_DISTRICT_NAMES:
                continue
            if alias in gz.districts or alias in gz.aliases:
                continue
            gz.aliases[alias] = (did, parent)

        return gz

    def resolve(self, text: str, default_state: str = "") -> tuple[str, str]:
        """Return (stateId, districtId) -- either may be '' when unresolved.

        Matching is on word boundaries, never bare substrings: a district called "Mon" must not be
        found inside "monsoon", and "Goa" must not be found inside "goalkeeper". Longest name first,
        so "Goa East" wins over "Goa".
        """
        low = " " + re.sub(r"[^a-z0-9]+", " ", text.lower()) + " "

        def hits(name: str) -> bool:
            return re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", low) is not None

        for dname in self.order:
            if not hits(dname):
                continue
            did, sid, _ = self.districts[dname]
            if dname in GENERIC_DISTRICT_NAMES:
                state_name = self.state_name_by_id.get(sid, "")
                if not state_name or not hits(state_name):
                    continue          # "east" alone is a direction, not a district
            return sid, did
        for alias, (did, sid) in self.aliases.items():
            if hits(alias):
                return sid, did
        for sname, sid in self.states.items():
            if hits(sname):
                return sid, ""
        return default_state, ""


def classify(article: dict, gz: Gazetteer, default_state: str = "") -> dict | None:
    """article: {id, source, title, summary, link, published}. Returns a ProblemRecord or None."""
    body_lead = (article.get("body", "") or "")[:2500]
    text = f"{article.get('title','')} {article.get('summary','')} {body_lead}".lower()
    text = re.sub(r"\s+", " ", text)
    if len(text) < 25:
        return None

    # Scoring rule, tightened after measuring on full article bodies:
    #   * at least one STRONG term is required. Weak vocabulary alone is how a 6,000-character
    #     crime story ends up classified as a water crisis -- it mentions "water" five times.
    #   * strong terms are capped, so one very repetitive article cannot dominate the taxonomy.
    best_type, best_score, best_strong, evidence = None, 0.0, 0, []
    for ptype, spec in TAXONOMY.items():
        hits = [t for t in spec["strong"] if _has(text, t)]
        weak_hits = [t for t in spec["weak"] if _has(text, t)]
        if not hits:
            continue
        score = 2.0 * min(len(hits), 3) + 0.25 * min(len(weak_hits), 6)
        if score > best_score:
            best_type, best_score, best_strong = ptype, score, len(hits)
            evidence = (hits + weak_hits)[:5]

    if best_type is None or best_strong < 1:
        return None

    # Geo resolution prefers the dateline over the body: a Mumbai masthead sidebar should not win
    # over "in Tamil Nadu" in the lead sentence.
    lead = f"{article.get('title','')} {article.get('summary','')}"
    state_id, district_id = gz.resolve(lead, "")
    if not district_id:
        state_id, district_id = gz.resolve(lead + " " + article.get("body", ""), default_state)
    src_w = SOURCE_WEIGHT.get(article.get("source", ""), 0.6)
    severity = min(1.0, 0.25 + 0.09 * best_score) * (0.85 + 0.15 * src_w)
    confidence = min(0.95, 0.35 + 0.08 * best_score) * src_w

    return {
        "problemType": best_type,
        "label": TAXONOMY[best_type]["label"],
        "stateId": state_id,
        "districtId": district_id,
        "severity": round(severity, 3),
        "confidence": round(confidence, 3),
        "evidence": evidence,
        "sourceId": article.get("source", "unknown"),
        "sourceName": article.get("sourceName", article.get("source", "unknown")),
        "sourceUrl": article.get("link", ""),
        "title": article.get("title", "")[:300],
        "observedAt": article.get("published", ""),
        "articleId": article.get("id", ""),
        "historical": bool(article.get("historical", False)),
    }
