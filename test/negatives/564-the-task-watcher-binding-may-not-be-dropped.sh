#!/usr/bin/env bash
# name: Negative self-test (the task's watcher binding may not be dropped)
set -eu
rm -rf /tmp/watcher687-copy && cp -R . /tmp/watcher687-copy
python3 - <<'PY'
p = "/tmp/watcher687-copy/plugins/task-pipeline/skills/task-pipeline/references/continuity.md"
t = open(p, encoding="utf-8").read()
assert "watcher: none - <reason>" in t, "PLANT MISSED"
open(p, "w", encoding="utf-8").write(t.replace("watcher: none - <reason>", "watcher line optional"))
PY
if python3 /tmp/watcher687-copy/test/validate.py; then
  echo "ERROR: validator passed continuity.md without the watcher: none line, so a run with no task watcher could leave the binding out silently"
  exit 1
else
  echo "OK: a run with no task watcher still writes the line"
fi
