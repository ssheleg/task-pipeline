#!/usr/bin/env bash
# name: Negative self-test (another session's events written into the run)
set -eu
rm -rf /tmp/ledger-own-copy && cp -R . /tmp/ledger-own-copy
# Disarm the ownership test of the lifecycle hook: every session in the folder
# writes again, the cycle v2 defect 1 (55 unattributable lines in one host's ledger).
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/ledger-own-copy/plugins/task-pipeline/skills/task-pipeline/scripts/ledger.py')
s = p.read_text()
needle = '        if who is None or not SESSION_RE.match(sid) or sid != who:\n            return 0\n'
assert s.count(needle) == 1, "PLANT NO-OP: the ownership branch moved, re-anchor this plant"
p.write_text(s.replace(needle, '        if False:\n            return 0\n', 1))
PY
if python3 /tmp/ledger-own-copy/test/ledger_test.py; then
  echo "ERROR: the hook wrote for sessions that do not own the run and the tests passed"; exit 1
fi
echo "OK: only the session that owns the run writes to it"
