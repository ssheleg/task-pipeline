#!/usr/bin/env bash
# name: Negative self-test (a heavy suite may not drop the Studio slot guard)
set -eu
rm -rf /tmp/slot705-copy && cp -R . /tmp/slot705-copy
python3 - <<'PY'
import json
p = "/tmp/slot705-copy/package.json"
d = json.load(open(p, encoding="utf-8"))
g = "python3 plugins/task-pipeline/skills/task-pipeline/scripts/resource_guard.py heavy --slot build -- npm run test:all && "
assert d["scripts"]["test:all"].startswith(g), "PLANT MISSED"
d["scripts"]["test:all"] = d["scripts"]["test:all"][len(g):]
open(p, "w", encoding="utf-8").write(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
PY
if python3 /tmp/slot705-copy/test/validate.py; then
  echo "ERROR: validator passed a test:all that runs on the Studio outside the build slot (order 705)"
  exit 1
else
  echo "OK: every heavy suite starts with the Studio slot guard"
fi
