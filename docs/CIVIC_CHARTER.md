# The Nav-Bharat Charter (fictional)

**This document is invented game content.** It describes how the fictional world of Nav-Bharat 3D
governs itself. It is not law, not a draft constitution, and not a proposal about India or any real
institution. It exists so that the simulation has explicit, testable rules rather than vibes.
Nothing here has or claims legal effect.

---

## Preamble (in-world)

The world of Nav-Bharat has no parties, no elections and no officeholders. What remains is a
published set of guarantees, a set of duties, and a Civic OS that measures both. A guarantee is not a
promise made by a person; it is a threshold that sensors check and a ledger records. When a guarantee
is breached, a fix chain runs and its outcome is verified. When verification fails, the failure is
recorded rather than hidden.

Amendment is deliberately hard and deliberately boring: a rule changes only if a simulated impact
report shows no regression beyond tolerance on every already-verified metric, and the report itself
is appended to the public ledger.

---

## Part I — Guarantees

Each article binds a measurable threshold to a fix chain and a response window. The numbers below are
the ones the simulation actually enforces.

| Article | Guarantee | Threshold | Chain | Response SLA |
|---|---|---|---|---|
| 1. Clean air | `pm25_ugm3` | ≤ 60 | chain.air_pollution.v1 | 90 s |
| 2. Water pressure | `pressure_bar` | ≥ 1.6 | chain.water_crisis.v1 | 240 s |
| 3. Drainage | `water_level_mm` | ≤ 20 | chain.flooding.v1 | 120 s |
| 4. Roads | `pothole_mm` | ≤ 6 | chain.potholes.v1 | 90 min |
| 5. Waste segregation | `contamination_pct` | ≤ 10 | chain.habit_no_segregation.v1 | 24 h |
| 6. Quiet zones | `honks_10min` | ≤ 8 | chain.habit_honking.v1 | 10 min |
| 7. One-way lanes | `wrong_side_events` | 0 | chain.habit_wrong_side.v1 | 5 min |
| 8. Clean public space | `litter_events` | 0 | chain.habit_littering.v1 | 5 min |
| 9. Dispute disposal | `days_to_disposal` | ≤ 300 | chain.judicial_backlog.v1 | 7 d |
| 10. Heat | `wbgt_c` | ≤ 30.5 | chain.heat_stress.v1 | 15 min |
| 11. Street animals | `sightings` | ≤ 2 / week | chain.stray_animals.v1 | 7 d |
| 12. Vector control | `cases_index` | ≤ 1.0 | chain.public_health.v1 | 6 h |
| 13. Power | `meters_down` | 0 | chain.power_outage.v1 | 60 min |
| 14. Water bodies | `do_mgl` | ≥ 5.0 | chain.water_pollution.v1 | 30 min |

**Article 8 note.** Detection is object-level. No sensor in this world retains facial identity; the
camera sees an item leave a hand and land on a footpath, not who did it.

---

## Part II — Duties

Duties are the citizen-side half. Breaking one is not punished by default; it triggers a nudge, and
only repeat patterns escalate.

1. Put waste in a bin, not on the street.
2. Separate wet and dry waste.
3. Use the horn only to warn.
4. Ride with the flow of traffic.
5. Report a leak you can see.
6. Do not spit in public space.
7. Do not block a drain.
8. Report road damage.
9. Empty standing water at home.
10. Attend the mediation slot offered.
11. Observe work-rest cycles in heat.
12. Do not feed street animals at school gates.
13. Report an outage.
14. Do not discharge untreated water.
15. Do not burn waste in the open.

---

## Part III — The escalation ladder

The world's answer to a repeated civic mistake is a ladder, not a fine.

| Tier | Trigger | Response |
|---|---|---|
| 0 | first occurrence | personal nudge, no record beyond the ledger entry |
| 1 | 3+ occurrences in 30 days | nudge plus a visible local signal (cleanliness score, honk counter) |
| 2 | 8+ occurrences, or a verified breach of an environmental guarantee | infrastructure change: a bollard, a valve, a segregation point |

Tier 3 (exclusion or penalty) exists in the schema but is unused by any shipped chain. That is a
deliberate design choice, not an oversight: the simulation is about making the right behaviour the
easy behaviour.

---

## Part IV — Amendment

A change proposal must carry:

1. a simulated impact report across all currently verified metrics;
2. no regression beyond 2% tolerance on any of them;
3. a public ledger entry naming the proposal, the evidence and the outcome.

If any metric regresses beyond tolerance, the proposal fails and the failure is published. The rule
is intentionally conservative: a system that can quietly weaken its own guarantees is not a guarantee
system.

---

## Part V — What the Civic OS cannot do

Stated plainly, because a system that only advertises its powers is not trustworthy:

* It cannot punish without evidence — every escalation cites a measured metric.
* It cannot claim a fix that failed verification; failed chains stay on the ledger, marked unverified.
* It cannot see people, only objects and metrics.
* It cannot be modified by the observer, which has no write path into the simulation.
* It cannot amend itself; amendment is a separate, published, regression-tested act.

---

## Appendix — mapping to code

| Charter concept | Implementation |
|---|---|
| Guarantees | `unity/Assets/StreamingAssets/law_registry.json` → `articles[]` |
| Duties | same file → `duties[]` |
| Escalation tiers | `mechanism.penaltyTier` per article |
| Amendment gate | `governance.amendment` block |
| Enforcement | `FixChainRunner` + `FixLedger` |
| Audit | `telemetry.jsonl` → observer report |

The charter is data, not code. Changing a threshold is a JSON edit; the compiler refuses to ship a
chain whose resolution metric is not measured by one of its own steps.
