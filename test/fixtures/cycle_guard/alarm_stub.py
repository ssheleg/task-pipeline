#!/usr/bin/env python3
"""A fixture escalate hook: records each call and writes a delivered cycle-alarm/1 record (alarm.py's format).
CYCLE_STUB_FAIL=1 makes it record the alarm undelivered and exit 1, as alarm.py does when the board is down;
CYCLE_STUB_SLEEP=N makes it wait N seconds first, as a slow board does. Like alarm.py, it refuses a rule that is not
W-<n> with exit 2."""
import argparse, json, os, re, time
ap = argparse.ArgumentParser()
for k in ("dir", "rule", "step", "reason", "actor"):
    ap.add_argument("--" + k)
a = ap.parse_args()
if not re.match(r"^W-\d+$", a.rule or ""):
    # The estate's hook (fabric-workspace tools/cycle/alarm.py) takes W- rules only and exits 2 on any other.
    raise SystemExit(2)
key = f"{a.rule}:{a.step}"
time.sleep(float(os.environ.get("CYCLE_STUB_SLEEP") or 0))
fail = os.environ.get("CYCLE_STUB_FAIL") == "1"
with open(os.path.join(a.dir, "hook.log"), "a", encoding="utf-8") as fh:
    fh.write(key + "\n")
with open(os.path.join(a.dir, "alarms.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"schema": "cycle-alarm/1", "key": key, "rule": a.rule, "step": a.step, "reason": a.reason,
                         "actor": a.actor, "delivered": not fail}) + "\n")
raise SystemExit(1 if fail else 0)
