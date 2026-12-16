"""Labelled benchmark for the news classifier.

The live corpus is a moving target: what it yields depends on the day's news mix, which publishers
serve static HTML, and whether GDELT is reachable. That makes "N events from M articles" a poor test
of the classifier itself. This file fixes a labelled set instead, so precision and recall are
measurable and regressions are caught.

Cases are SYNTHETIC TEST DATA written to exercise the lexicon. They are not real headlines and are
not attributed to any publisher.

The true negatives are the point of this file: they carry civic vocabulary attached to a different
subject ("stray bullet", "water purifier", "heat a pan"). A 100% score on cases written by the person
who wrote the lexicon is an upper bound, not a field estimate -- treat these numbers as a regression
gate, and measure real-world precision against a hand-labelled sample of live articles.

    python3 tools/tests/test_classifier.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS / "news"))
from classify import TAXONOMY, Gazetteer, classify  # noqa: E402

# (id, expected problem type or None, title, body)
CASES = [
    ("flood-1", "FLOODING", "Heavy rain leaves Anna Nagar waterlogged for third day",
     "Residents waded through knee-deep water after the storm water drain overflowed again. "
     "Corporation pumps were deployed but the low-lying streets stayed flooded."),
    ("flood-2", "FLOODING", "Flash flood warning issued for Kuttanad",
     "The district administration issued a flood alert as backwaters rose past the danger mark."),
    ("air-1", "AIR_POLLUTION", "Air quality index slips to very poor across the capital",
     "PM2.5 readings crossed 300 micrograms per cubic metre in several wards, with smog reducing "
     "visibility through the morning."),
    ("air-2", "AIR_POLLUTION", "Stubble burning pushes pollution levels up in the northern belt",
     "Satellite data showed farm fires continuing for a fourth week, worsening air quality."),
    ("water-1", "WATER_CRISIS", "Dry taps for a week as reservoir level hits record low",
     "The municipal body announced water rationing and began tanker supply to affected wards."),
    ("water-2", "WATER_CRISIS", "Borewell dried up, colony turns to private tankers",
     "Groundwater depletion has left several apartment blocks without supply since March."),
    ("traffic-1", "TRAFFIC", "Signal failure causes hours-long jam on the ring road",
     "Traffic congestion stretched for six kilometres after the junction signal failed at peak hour."),
    ("traffic-2", "TRAFFIC", "Wrong-side driving triggers gridlock near the flyover",
     "Traffic police diverted vehicles as a bottleneck formed at the underpass."),
    ("pothole-1", "POTHOLES", "Pothole-ridden stretch injures two riders",
     "The cratered road has not been resurfaced in two years, residents said, demanding road repair."),
    ("pothole-2", "POTHOLES", "Road caved in near market, commuters diverted",
     "A portion of the carriageway collapsed after pipeline work, leaving a deep crater."),
    ("waste-1", "WASTE_MANAGEMENT", "Garbage pile grows at the corner as collection stops",
     "Solid waste has not been picked up for nine days and residents say segregation has collapsed."),
    ("waste-2", "WASTE_MANAGEMENT", "Dump yard fire smoulders for second day",
     "Open burning of waste at the landfill sent smoke across nearby colonies."),
    ("power-1", "POWER_OUTAGE", "Unscheduled power cut leaves ward dark for eleven hours",
     "Residents protested after a transformer burst disrupted power supply overnight."),
    ("power-2", "POWER_OUTAGE", "Grid failure hits water pumping stations",
     "The electricity supply was restored after four hours, officials said."),
    ("health-1", "PUBLIC_HEALTH", "Dengue cases double in a fortnight",
     "Vector-borne disease surveillance flagged a cluster near stagnant water sites."),
    ("health-2", "PUBLIC_HEALTH", "Hospital bed shortage as fever cases rise",
     "Clinics reported a surge in waterborne infections after the floods."),
    ("judge-1", "JUDICIAL_BACKLOG", "Cases pending past five years in the district court",
     "Advocates blamed repeated adjournments and a shortage of benches for the pendency."),
    ("judge-2", "JUDICIAL_BACKLOG", "Undertrials wait years for a hearing",
     "Legal aid lawyers said fast-track courts could clear the backlog."),
    ("stray-1", "STRAY_ANIMALS", "Stray dogs attack children near the school gate",
     "Residents demanded a sterilisation drive after the third dog bite this month."),
    ("stray-2", "STRAY_ANIMALS", "Cattle menace on the highway slows traffic",
     "Stray cattle wandered onto the carriageway, forcing vehicles to a crawl."),
    ("wpol-1", "WATER_POLLUTION", "Foaming river worries residents downstream",
     "Untreated sewage discharge from the industrial estate has turned the water toxic, activists said."),
    ("wpol-2", "WATER_POLLUTION", "River pollution: dissolved oxygen at record low",
     "Sewage discharge and effluents have pushed the stretch to a dead zone."),
    ("heat-1", "HEAT_STRESS", "Heatwave conditions force change in outdoor work hours",
     "The district issued a heat wave alert and opened cooling centres for outdoor workers."),
    ("heat-2", "HEAT_STRESS", "Severe heat: three heatstroke deaths reported",
     "Temperatures stayed above 45 degrees for a fourth consecutive day."),

    # ---- true negatives: nothing here is a civic infrastructure problem
    ("neg-cricket", None, "India seal series win in a last-over thriller",
     "The chase was set up by a century from the opener, who was named player of the match."),
    ("neg-market", None, "Sensex closes 400 points higher on banking stocks",
     "Foreign institutional investors bought into financials ahead of the earnings season."),
    ("neg-politics", None, "Party announces candidates for the coming assembly bypoll",
     "The list was cleared at a meeting of the state unit, the spokesperson said."),
    ("neg-crime", None, "Man arrested for stealing a dog from an official's house",
     "Police recovered the animal and registered a case of trespass and theft."),
    ("neg-film", None, "Film crosses 100 crore at the box office in nine days",
     "Trade analysts expect the weekend collections to hold steady."),
    ("neg-science", None, "Isro completes a static test of the new engine",
     "The test lasted 200 seconds and met all the expected parameters, the agency said."),
    ("neg-education", None, "Board results declared, pass percentage rises marginally",
     "Girls outperformed boys in the science stream for the third year running."),
    ("neg-travel", None, "New direct flight to connect the two cities from next month",
     "The carrier will operate three services a week on the route."),

    # ---- adversarial near-misses: the vocabulary appears, the subject is something else.
    # These are the cases that matter. A lexicon that only passes its own examples is not tested.
    ("adv-water-park", None, "New water park opens with a 90-foot slide",
     "The park has a wave pool and a rain dance floor, and expects 2,000 visitors a day."),
    ("adv-water-stock", None, "Water purifier maker posts 12% rise in quarterly profit",
     "The company said demand for its water purifiers grew in the southern market."),
    ("adv-stray-bullet", None, "Stray bullet hits parked car during a chase",
     "Police said the bullet was fired at a fleeing suspect and hit a car windscreen."),
    ("adv-court-verdict", None, "Court acquits two in a 2019 assault case",
     "The bench said the prosecution failed to establish the chain of evidence."),
    ("adv-heat-cook", None, "Chef on how to heat a pan properly for the perfect dosa",
     "He recommends heating the pan slowly and testing the temperature with a drop of batter."),
    ("adv-dust-storm-film", None, "Dust and drama: the making of a desert epic",
     "The crew shot for 60 days in the desert, battling dust and heat."),
    ("adv-traffic-film", None, "Traffic: a film about a city that never stops moving",
     "The documentary follows commuters over a single day."),
    ("adv-flood-insurance", None, "Insurer launches a policy covering flood damage at home",
     "The product covers contents and structural damage and is aimed at urban households."),
    ("adv-garbage-song", None, "The song everyone is calling garbage is topping the charts",
     "Streams crossed 40 million in a week despite the criticism."),
    ("adv-power-plant-deal", None, "Company signs a power purchase agreement for a solar plant",
     "The 200 MW plant is expected to be commissioned in 2027."),

    # ---- harder true positives: the problem is described without the obvious keyword up front
    ("hard-flood", "FLOODING", "Two hours of rain, three feet of water in the underpass",
     "Commuters abandoned vehicles as the drain could not keep up with the downpour."),
    ("hard-waste", "WASTE_MANAGEMENT", "Residents block the road over an uncleared dump",
     "The pile has been growing at the corner for a fortnight and the collection van has not come."),
    ("hard-traffic", "TRAFFIC", "Ten minutes to cross a 400-metre stretch",
     "The underpass bottleneck has worsened since the metro work began."),
]


def main() -> int:
    # hierarchy.json is a generated artifact and is not committed, so this benchmark must run
    # without it: it tests the lexicon, not the geodata. Geo resolution is exercised separately by
    # the pipeline smoke test, which builds its own hierarchy.
    hierarchy = (TOOLS.parent / "unity" / "Assets" / "StreamingAssets" / "hierarchy.json")
    if hierarchy.exists():
        gz = Gazetteer.from_hierarchy(hierarchy)
    else:
        gz = Gazetteer()
        print("note: hierarchy.json absent (generated artifact) -- running without geo resolution")

    tp = fp = tn = fn = 0
    failures = []
    per_type = {t: [0, 0] for t in TAXONOMY}       # [correct, total]

    for cid, expected, title, body in CASES:
        article = {"id": cid, "source": "fixture", "title": title, "summary": "", "body": body,
                   "link": "", "published": ""}
        rec = classify(article, gz)
        got = rec["problemType"] if rec else None

        if expected is None:
            if got is None:
                tn += 1
            else:
                fp += 1
                failures.append((cid, "false positive", got, title))
        else:
            per_type[expected][1] += 1
            if got == expected:
                tp += 1
                per_type[expected][0] += 1
            elif got is None:
                fn += 1
                failures.append((cid, "missed", "None", title))
            else:
                fn += 1
                failures.append((cid, "wrong type", got, title))

    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    accuracy = (tp + tn) / len(CASES)

    print(f"labelled cases : {len(CASES)}")
    print(f"true positives : {tp}")
    print(f"false positives: {fp}")
    print(f"false negatives: {fn}")
    print(f"true negatives : {tn}")
    print(f"precision      : {precision*100:.1f}%")
    print(f"recall         : {recall*100:.1f}%")
    print(f"accuracy       : {accuracy*100:.1f}%")
    print("\nper problem type:")
    for ptype, (ok, total) in per_type.items():
        mark = "ok " if ok == total else "   "
        print(f"  {mark}{ptype:18s} {ok}/{total}")

    if failures:
        print("\nfailures:")
        for cid, kind, got, title in failures:
            print(f"  {cid:12s} {kind:15s} got={got:16s} | {title[:56]}")

    return 0 if (precision >= 0.85 and recall >= 0.80) else 1


if __name__ == "__main__":
    raise SystemExit(main())
