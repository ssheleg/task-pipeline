#!/usr/bin/env bash
# name: Negative self-test (a run closed in the list form read as open)
set -eu
rm -rf /tmp/ledger-close-copy && cp -R . /tmp/ledger-close-copy
# Take the list form out of the closure test: a host
# writing `- stage: 10 acceptance ✓` is read as never closed again, and every later
# session end files the run as abandoned (cycle v2 defect 2).
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/ledger-close-copy/plugins/task-pipeline/skills/task-pipeline/scripts/ledger.py')
s = p.read_text()
needle = '    m = LIST_RE.match(line) or BARE_RE.match(line)\n'
assert s.count(needle) == 1, "PLANT NO-OP: the list-form branch moved, re-anchor this plant"
p.write_text(s.replace(needle, '    m = None\n', 1))
PY
if python3 /tmp/ledger-close-copy/test/ledger_test.py; then
  echo "ERROR: the list form of acceptance was read as open and the tests passed"; exit 1
fi
echo "OK: a run closed in the list form is read as closed"
