#!/usr/bin/env bash
# name: Negative self-test (the Studio slot guard may not wave a direct run through)
set -eu
rm -rf /tmp/slot705b-copy && cp -R . /tmp/slot705b-copy
python3 - <<'PY'
p = "/tmp/slot705b-copy/plugins/task-pipeline/skills/task-pipeline/scripts/resource_guard.py"
t = open(p, encoding="utf-8").read()
old = "    if in_slot(kind):\n"
assert t.count(old) == 1, "PLANT MISSED"
open(p, "w", encoding="utf-8").write(t.replace(old, "    if True:\n"))
PY
if python3 /tmp/slot705b-copy/test/design_gate_test.py >/dev/null; then
  echo "ERROR: the tests passed a resource guard that lets a heavy suite run on the Studio outside the build slot"
  exit 1
else
  echo "OK: a direct heavy run on the Studio is refused"
fi
