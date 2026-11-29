#!/usr/bin/env bash
# name: Negative self-test (an abandoned run must be told from a finished one)
set -eu
rm -rf /tmp/lifecycle-copy && cp -R . /tmp/lifecycle-copy
# Disarm the check that keeps a run which reached acceptance out of the
# abandoned report. Anchored on the structural branch, not on prose: since
# cycle v2 (lane L1) the hook's body is `scripts/ledger.py hook`, and the
# closure exit is the first test it makes, shared by all three events.
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/lifecycle-copy/plugins/task-pipeline/skills/task-pipeline/scripts/ledger.py')
s = p.read_text()
needle = '        if is_closed(lines):\n            return 0\n'
assert s.count(needle) == 1, "PLANT NO-OP: the acceptance branch moved, re-anchor this plant"
p.write_text(s.replace(needle, '        if False:\n            return 0\n', 1))
PY
if python3 /tmp/lifecycle-copy/test/release_gate_test.py; then
  echo "ERROR: the fixtures passed while every finished run was filed as abandoned"; exit 1
fi
echo "OK: the fixtures tell an abandoned run from a finished one"
