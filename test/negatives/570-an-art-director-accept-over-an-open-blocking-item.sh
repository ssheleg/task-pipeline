#!/usr/bin/env bash
# name: Negative self-test (an art director accept over an open blocking checklist item)
set -eu
rm -rf /tmp/ad1-copy && cp -R . /tmp/ad1-copy
python3 - <<'EOF2'
# Disarm the one rule R67 makes absolute: an accept with a blocking checklist item
# failed or unknown is refused. The fixtures must notice the gate now passes it.
p = "/tmp/ad1-copy/plugins/task-pipeline/skills/task-pipeline/scripts/visual_gate.py"
t = open(p, encoding="utf-8").read()
old = '    if d == "accept":\n        if blocking_open:'
assert t.count(old) == 1, "PLANT DID NOT LAND: ad1: the accept guard moved"
open(p, "w", encoding="utf-8").write(t.replace(old, '    if d == "accept":\n        if False:', 1))
EOF2
if python3 /tmp/ad1-copy/test/visual_gate_test.py >/tmp/ad1-copy/out.txt 2>&1; then
  echo "ERROR: an accept over an unknown blocking item passed the art director fixtures"; exit 1
elif grep -q "FAIL  accept with a blocking item unknown is refused" /tmp/ad1-copy/out.txt; then
  echo "OK: the fixtures refuse an accept over an open blocking checklist item"
else
  echo "ERROR: the fixtures failed for another reason"; tail -5 /tmp/ad1-copy/out.txt; exit 1
fi
