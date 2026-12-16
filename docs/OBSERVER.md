# Observer side-agent — the disconnection contract

## What it is

`observer/observer_agent.py` is a **separate OS process**. It tails the runtime's append-only
telemetry file, maintains a rolling model of the world (problems opened, fix chains completed,
verification failures, per-district habit rates), and writes a human-readable report plus a JSON
snapshot to `observer/out/`.

## The four guarantees, and how each is enforced

| Guarantee | Mechanism | Enforced by |
|---|---|---|
| **Read-only** | opens the telemetry file with mode `"r"` only; never `w`, `a`, or `r+` | `observer_agent.py::_open_readonly` refuses a writable handle and re-`stat`s permissions |
| **No write path into the sim** | no socket, no HTTP client, no Unity-side receiver exists | `tools/lint/disconnected_check.py` greps every `.cs` for `observer`/`ObserverReport`/`127.0.0.1` and fails the build |
| **Disconnected** | it is not referenced by the Unity project, not in the build, not on the phone | same linter; plus `observer/` is excluded from the Unity project tree entirely |
| **Non-authoritative** | sim behaviour never depends on observer output; the report is for humans | architecture: `FixChainRunner` has no import of anything in `observer/` |

Recommended deployment: run the observer on a **different machine** against a read-only copy or a
one-way sync of `telemetry.jsonl`. Then even a compromised observer has no reachable write primitive.
On the same machine, `chmod 0444` the telemetry file after each session.

## Modes

```bash
python3 observer/observer_agent.py --telemetry <path>/telemetry.jsonl --out observer/out
python3 observer/observer_agent.py --telemetry ... --follow        # live tail
python3 observer/observer_agent.py --self-check                    # prove read-only + no write path
```

## LLM summarisation

Optional and off by default. Set `OBSERVER_LLM_ENDPOINT` + `OBSERVER_LLM_KEY` to have the rolling
state summarised by a model; otherwise a deterministic rule-based summariser is used so the agent has
zero network dependency. The LLM only ever sees aggregated counters and event labels — never raw
device identifiers, never citizen-level records.

## What it deliberately does not do

It cannot spawn, fix, rewind or grade anything. It has no opinion the simulation can read. If the
observer is wrong, the simulation is unaffected — that is the point of the separation.
