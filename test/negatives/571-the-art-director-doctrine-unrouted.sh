#!/usr/bin/env bash
# name: Negative self-test (the art director doctrine unrouted from the entry point)
set -eu
rm -rf /tmp/ad2-copy && cp -R . /tmp/ad2-copy
python3 - <<'EOF2'
# Cut every route to references/art-director.md: the doctrine still ships, and the
# validator must call it dead context rather than let a rule nobody reads stand.
import os, re
root = "/tmp/ad2-copy/plugins/task-pipeline/skills/task-pipeline"
hits = 0
for d, _, fs in os.walk(root):
    for f in fs:
        if not f.endswith(".md") or f == "art-director.md":
            continue
        p = os.path.join(d, f)
        t = open(p, encoding="utf-8").read()
        n = re.sub(r"(references/)?art-director\.md", "art-director-gone", t)
        if n != t:
            hits += 1
            open(p, "w", encoding="utf-8").write(n)
assert hits >= 2, "PLANT DID NOT LAND: ad2: fewer routes than expected"
EOF2
if python3 /tmp/ad2-copy/test/validate.py 2>&1 | grep -q "references/art-director.md: unreachable from SKILL.md"; then
  echo "OK: validator FAILs: the art director doctrine must stay reachable"
else
  echo "ERROR: an unrouted art director doctrine passed"; exit 1
fi
