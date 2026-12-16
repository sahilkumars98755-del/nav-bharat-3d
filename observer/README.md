# observer/

A separate process that reads the simulation's append-only telemetry and writes a report. It has no
write path into the simulation and no socket. See `docs/OBSERVER.md` for the four guarantees and how
each is enforced.

```bash
python3 observer/observer_agent.py --self-check --telemetry ~/nb3d/telemetry.jsonl
python3 observer/observer_agent.py --telemetry ~/nb3d/telemetry.jsonl --out observer/out
python3 observer/observer_agent.py --telemetry ~/nb3d/telemetry.jsonl --follow --max-idle 30
```

Outputs: `out/report.md` (human) and `out/state.json` (machine).
