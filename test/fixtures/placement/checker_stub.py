#!/usr/bin/env python3
"""A stand-in for the placement checker's command line (fabric-workspace G-17,
`tools/placement/placement.py stage-check`), for a checkout that does not hold it.

It speaks the same contract: `stage-check --stage S --placement P --change C`; exit 0
with `{"verdict": "fits", "rereads": [...]}` on stdout; exit 1 with the refusal JSON on
stderr (`placement-missing`, `placement-drift`, `structure-break`) and, when a placement
was read, the `rereads` array with a `returned` entry; exit 2 on unreadable input.
It applies only the parts the tests plant: state, version, repo, paths, stores and a
second writer.
`test/placement_reread_test.py` runs the real checker as well when
TASK_PIPELINE_PLACEMENT_CHECKER names it."""
import argparse
import fnmatch
import json
import sys


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stage-check")
    s.add_argument("--stage", required=True)
    s.add_argument("--placement", required=True)
    s.add_argument("--change", required=True)
    a = p.parse_args()
    try:
        change = json.load(open(a.change, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(json.dumps({"code": "invalid-arguments", "reason": str(exc)}), file=sys.stderr)
        return 2
    try:
        placement = json.load(open(a.placement, encoding="utf-8"))
    except FileNotFoundError:
        placement = None
    if placement is None or placement.get("state") != "placed":
        print(json.dumps({"code": "placement-missing", "orderId": change["orderId"]}), file=sys.stderr)
        return 1
    where = placement["where"]
    failure = None
    if placement["version"] != change["newestVersion"]:
        failure = {"code": "placement-drift", "part": "version", "found": placement["version"],
                   "expected": change["newestVersion"]}
    elif change["repo"] not in where["repos"]:
        failure = {"code": "placement-drift", "part": "where.repos", "found": change["repo"],
                   "expected": where["repos"]}
    else:
        for path in change["paths"]:
            if not any(fnmatch.fnmatchcase(path, g) for g in where["paths"]):
                failure = {"code": "placement-drift", "part": "where.paths", "found": path,
                           "expected": where["paths"]}
                break
    if failure is None:
        known = {st["id"]: st["writer"] for st in where["stores"]}
        for st in change["stores"]:
            if st["id"] not in known:
                failure = {"code": "placement-drift", "part": "where.stores", "found": st["id"],
                           "expected": sorted(known)}
                break
            if st["writer"] != known[st["id"]]:
                failure = {"code": "structure-break", "kind": "second-writer"}
                break
    entry = {"stage": a.stage, "at": change.get("at", "2026-11-28T00:00:00+00:00"),
             "verdict": "returned" if failure else "fits",
             "reason": (failure or {}).get("part") or (failure or {}).get("kind") or "fits"}
    result = dict(failure or {"verdict": "fits"})
    result["rereads"] = placement["rereads"] + [entry]
    print(json.dumps(result), file=sys.stderr if failure else sys.stdout)
    return 1 if failure else 0


if __name__ == "__main__":
    sys.exit(main())
