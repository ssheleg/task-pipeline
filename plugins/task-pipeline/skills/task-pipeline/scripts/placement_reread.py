#!/usr/bin/env python3
"""The placement re-read at every stage entry, and the door before it.

A run that builds an IMPROVEMENT order (it changes how a system works) carries a
placement: the designer's record of where the work lives, which stores it writes, which
doors it calls (`placement/1`). Work drifts from its placement one stage at a time, and a
drift found at acceptance costs the whole build. So at the entry of every stage after
intake the pipeline re-reads the newest placement against the work, mechanically, and a
drift sends the task back to the designer instead of on.

This script does the pipeline's half; the seven-part check itself is the placement tool's
(`placement.py stage-check`, one engine, never re-implemented here). The script supplies
the evidence the agent must not type itself, calls the checker, and keeps the count:

    placement_reread.py declare --order ID --class improvement|errand [--placement PATH]
        at intake: one `order:` ledger line with the placement path (default
        docs/placements/<ID>.json) and the base commit the change is measured from
    placement_reread.py enter --stage STATE|ID [--checker PATH] [--evidence PATH] [--at ISO]
        at every stage entry: prints one JSON verdict; exit 0 enter, 1 refused, 2 invalid

What `enter` reads, and from whom:

- `repo` from the git remote and `paths` from `git diff` since the base commit plus the
  untracked files, so the agent cannot under-report them. Paths count from the build stage
  on (rule 3 of the re-read); before it the checker gets an empty list.
- stores written, the store map, new concepts and their gate records, lost pairs, resolved
  pointers and the doors called come from the evidence file the build keeps
  (`.task-pipeline/placement-change.json`); an absent list is an empty one, and an empty
  list never satisfies a pointer the placement names (`dangling-pointer`).

What it decides:

- no `order:` line, or the intake stage: `not-applicable`, exit 0, nothing written. A run
  that is not an order enters exactly as it did before.
- an errand is not placed, but an errand whose work touches a system path is RETURNED for
  a placement (`placement-missing`, reason `errand-touches-system`): the evidence names a
  store written, a new concept or a door called, or, from the build stage on, a changed
  path matches a glob of the project's `docs/placements/system-paths.txt` (one per line,
  `**` spans directories). With no such file only the evidence is read, and the output
  says `systemPaths: undeclared`. Otherwise `not-applicable`.
- `placement-missing`: the placement is absent or not `placed`. This is the declared wait
  `placement` while the designer writes it, so it is refused but never counted as a return.
- `placement-drift` or `structure-break`: refused and RETURNED to the designer; the
  checker's `rereads` array is written into the placement file (the caller's writer), and
  a `reread:` line goes to the ledger. Returns are counted per order over the whole ledger.
- at the spec and acceptance entries a `fits` also names the handoff tier: one reading by
  a model of another family (the run's judge) on whether the stage's text keeps the
  placement's `expected`; that reading is the run's act, not this script's.
- the newest version is the evidence file's `newestVersion` when the build has it from
  the order's ledger, else the placement file's own; the output says which it was.
- the third return gives exactly one signal to the CEO (an `event: placement` line keeps it
  from repeating); nothing is ever addressed to the person who gave the order.
- no checker reachable: `checker-unavailable`, refused and not a return. An improvement
  order is never let through because the tool that reads it is missing.

The checker is found by `--checker`, else TASK_PIPELINE_PLACEMENT_CHECKER. It runs with a
60-second limit (the re-read is the inner tier: no model, under a minute).

Ledger lines it appends (fields split by ` - `; a ledger an older version wrote with a
spaced em dash still reads):

    order: <id> - class <improvement|errand> - placement <path> - base <sha> - <ISO-8601>
    reread: <stage> - fits - placement <placementId> v<n> - order <id> - <ISO-8601>
    reread: <stage> - returned - <code> <part|kind> - order <id> - <ISO-8601>
    reread: <stage> - refused - <placement-missing|checker-unavailable> - order <id> - <ISO-8601>
    event: placement - signalled ceo - order <id> - returns <n> - <ISO-8601>
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

DEFAULT_LEDGER = ".task-pipeline/run.md"
DEFAULT_EVIDENCE = ".task-pipeline/placement-change.json"
SYSTEM_PATHS = "docs/placements/system-paths.txt"
CHANGE_COPY = ".task-pipeline/placement-stage-change.json"
CHECKER_ENV = "TASK_PIPELINE_PLACEMENT_CHECKER"
CHECKER_SECONDS = 60
SIGNAL_AT = 3  # three returns of one order give one signal to the CEO (the release rule D-63)
# At these entries the mechanical re-read is not the whole check: one reading by a model of
# another family also asks whether the stage's text keeps the placement's expected behaviour.
HANDOFF_TIER = ("spec", "acceptance")
HANDOFF_ASK = ("one reading by a model of another family before the stage's first act: does this "
               "stage's text keep the placement's expected behaviour? A no is a return to the designer")
ORDER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
ORDER_LINE = re.compile(r"^order:\s*(\S+)\s+[\u2014-]\s+class\s+(improvement|errand)\s+[\u2014-]\s+placement\s+(\S+)"
                        r"\s+[\u2014-]\s+base\s+(\S+)\s+[\u2014-]\s+\S+\s*$")
EVIDENCE_LISTS = ("stores", "storeMap", "concepts", "gateRecords", "lostPairs",
                  "resolvedPointers", "interactions")


class Invalid(Exception):
    """Input the script cannot read: exit 2, never a verdict."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _git(root: pathlib.Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _root(ledger: pathlib.Path) -> pathlib.Path:
    if ledger.parent.name == ".task-pipeline":
        return ledger.parent.parent
    top = _git(ledger.parent, "rev-parse", "--show-toplevel")
    if not top:
        raise Invalid("the ledger is outside a project: put it in <project>/.task-pipeline/")
    return pathlib.Path(top.strip())


def _append(ledger: pathlib.Path, line: str) -> None:
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write(line.rstrip("\n") + "\n")


def _current_run(text: str) -> list[str]:
    """Only the current run speaks: everything after the last `Run:` header (B-151)."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().startswith("Run:")]
    return lines[starts[-1]:] if starts else lines


def _order(ledger: pathlib.Path) -> dict | None:
    found = None
    for line in _current_run(ledger.read_text(encoding="utf-8")):
        m = ORDER_LINE.match(line.strip())
        if m:
            found = {"orderId": m.group(1), "class": m.group(2), "placement": m.group(3), "base": m.group(4)}
    return found


def _stages(root: pathlib.Path) -> list[str]:
    path = root / "pipeline.json"
    if not path.is_file():
        path = pathlib.Path(__file__).resolve().parents[1] / "pipeline.example.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        states = [s["state"] for s in doc["stages"]]
    except (OSError, ValueError, KeyError, TypeError):
        raise Invalid(f"the stage list cannot be read from {path.name}")
    if not states or not all(isinstance(s, str) and s for s in states):
        raise Invalid(f"the stage list in {path.name} is empty or malformed")
    return states


def _stage(states: list[str], given: str) -> int:
    if given in states:
        return states.index(given)
    if given.isdigit() and int(given) < len(states):
        return int(given)
    raise Invalid(f"unknown stage {given!r}: one of {', '.join(states)}")


def _build_index(states: list[str]) -> int:
    """By role, never by number: the first stage whose state is build or dev."""
    for i, state in enumerate(states):
        if state in ("build", "dev"):
            return i
    return len(states)  # no build stage: paths are never compared


def _repo(root: pathlib.Path) -> str | None:
    url = (_git(root, "remote", "get-url", "origin") or "").strip()
    m = re.search(r"[:/]([^/:]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else None


def _paths(root: pathlib.Path, base: str, placement_rel: str) -> list[str]:
    changed = _git(root, "diff", "--name-only", base)
    untracked = _git(root, "ls-files", "--others", "--exclude-standard")
    if changed is None or untracked is None:
        raise Invalid(f"git cannot list the change since base {base}")
    names = set(changed.split("\n")) | set(untracked.split("\n"))
    # The placement file itself is the record of the work, not the work; its rereads are
    # written by this script, so counting it would make every entry drift.
    return sorted(n for n in names if n and n != placement_rel and not n.startswith(".task-pipeline/"))


def _load_json(path: pathlib.Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise Invalid(f"{path.name} cannot be read as JSON: {exc}")
    if not isinstance(value, dict):
        raise Invalid(f"{path.name} is not a JSON object")
    return value


def _write_json(path: pathlib.Path, value: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".placement-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(value, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def _returns(ledger: pathlib.Path, order_id: str) -> int:
    pat = re.compile(r"^reread:\s*\S+\s+[\u2014-]\s+returned\s+[\u2014-]\s+.*\s+[\u2014-]\s+order\s+%s\s+[\u2014-]\s+\S+\s*$" % re.escape(order_id))
    return sum(1 for line in ledger.read_text(encoding="utf-8").splitlines() if pat.match(line.strip()))


def _signalled(ledger: pathlib.Path, order_id: str) -> bool:
    pat = re.compile(r"^event:\s*placement\s+[\u2014-]\s+signalled ceo\s+[\u2014-]\s+order\s+%s\s+[\u2014-]" % re.escape(order_id))
    return any(pat.match(line.strip()) for line in ledger.read_text(encoding="utf-8").splitlines())


def _glob(path: str, glob: str) -> bool:
    """Repository-relative POSIX globs; `**` spans directory levels, `*` stays in one."""
    parts, pat = path.split("/"), glob.strip("/").split("/")

    def match(i: int, j: int) -> bool:
        if j == len(pat):
            return i == len(parts)
        if pat[j] == "**":
            return match(i, j + 1) or (i < len(parts) and match(i + 1, j))
        return i < len(parts) and fnmatch.fnmatchcase(parts[i], pat[j]) and match(i + 1, j + 1)

    return match(0, 0)


def _system_globs(root: pathlib.Path) -> list[str] | None:
    path = root / SYSTEM_PATHS
    if not path.is_file():
        return None
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def _send_back(ledger: pathlib.Path, base: dict, stage: str, oid: str, when: str, code: str,
               detail: str, refusal: dict, placement: dict | None, answer: str) -> tuple[int, dict]:
    """A return to the designer, counted per order; the third gives the CEO one signal."""
    _append(ledger, f"reread: {stage} - returned - {code} {detail} - order {oid} - {when}")
    count = _returns(ledger, oid)
    out = {**base, "verdict": "returned", "refusal": refusal, "returns": count,
           "return": {"to": "designer", "orderId": oid, "stage": stage, "refusal": refusal, "returns": count,
                      "placementId": (placement or {}).get("placementId"),
                      "version": (placement or {}).get("version"),
                      "answer": answer, "within": "2h",
                      "via": "a board request to the project that filed the order"}}
    if count >= SIGNAL_AT and not _signalled(ledger, oid):
        _append(ledger, f"event: placement - signalled ceo - order {oid} - returns {count} - {when}")
        out["signal"] = {"to": "ceo", "kind": "placement-returns", "orderId": oid, "returns": count,
                         "stage": stage, "refusal": refusal,
                         "via": "a board request to the Fabric CEO's project"}
    return 1, out


def declare(ledger: pathlib.Path, order_id: str, klass: str, placement: str | None) -> dict:
    if not ORDER_ID.match(order_id or ""):
        raise Invalid("the order id must be 1 to 128 letters, digits, dot, colon, underscore or hyphen")
    root = _root(ledger)
    rel = placement or f"docs/placements/{order_id}.json"
    if os.path.isabs(rel) or ".." in pathlib.PurePosixPath(rel).parts or " " in rel:
        raise Invalid("the placement path must be repository-relative, without spaces or ..")
    base = (_git(root, "rev-parse", "HEAD") or "").strip()
    if not base:
        raise Invalid("no base commit: the project must be a git checkout with a commit")
    _append(ledger, f"order: {order_id} - class {klass} - placement {rel} - base {base} - {_now()}")
    return {"declared": True, "orderId": order_id, "class": klass, "placement": rel, "base": base}


def _checker(given: str | None) -> pathlib.Path | None:
    raw = given or os.environ.get(CHECKER_ENV)
    if not raw:
        return None
    path = pathlib.Path(raw).expanduser()
    return path if path.is_file() else None


def enter(ledger: pathlib.Path, stage_arg: str, checker_arg: str | None,
          evidence_arg: str | None, at: str | None) -> tuple[int, dict]:
    root = _root(ledger)
    states = _stages(root)
    index = _stage(states, stage_arg)
    stage = states[index]
    order = _order(ledger)
    if order is None:
        return 0, {"entered": True, "stage": stage, "verdict": "not-applicable", "reason": "no order in this run"}
    if index == 0:
        return 0, {"entered": True, "stage": stage, "verdict": "not-applicable", "reason": "intake precedes the door"}

    oid, when = order["orderId"], at or _now()
    base = {"entered": False, "stage": stage, "orderId": oid, "signal": None}
    evidence = _load_json(pathlib.Path(evidence_arg) if evidence_arg else root / DEFAULT_EVIDENCE) or {}
    built = index >= _build_index(states)

    if order["class"] == "errand":
        globs = _system_globs(root)
        found = [f"{key}: {len(evidence[key])}" for key in ("stores", "concepts", "interactions")
                 if isinstance(evidence.get(key), list) and evidence[key]]
        if built and globs:
            found += [p for p in _paths(root, order["base"], order["placement"]) if any(_glob(p, g) for g in globs)]
        if not found:
            return 0, {"entered": True, "stage": stage, "verdict": "not-applicable",
                       "reason": "an errand that touches no system path",
                       "systemPaths": "declared" if globs is not None else "undeclared"}
        refusal = {"code": "placement-missing", "orderId": oid, "reason": "errand-touches-system", "found": found}
        return _send_back(ledger, base, stage, oid, when, "placement-missing", "errand-touches-system", refusal,
                          None, "a placement for this order, now an improvement (declare it again), "
                                "or the system part taken out of the errand")

    def refused(code: str, extra: dict) -> tuple[int, dict]:
        _append(ledger, f"reread: {stage} - refused - {code} - order {oid} - {when}")
        return 1, {**base, "verdict": "refused", "refusal": {"code": code, **extra},
                   "returns": _returns(ledger, oid), **({"wait": "placement"} if code == "placement-missing" else {})}

    checker = _checker(checker_arg)
    if checker is None:
        return refused("checker-unavailable", {"reason": f"set --checker or {CHECKER_ENV} to the placement "
                                                         "tool's placement.py"})

    placement_path = root / order["placement"]
    placement = _load_json(placement_path)
    repo = _repo(root) or evidence.get("repo")
    if not repo:
        raise Invalid("the repository has no origin remote and the evidence names no repo")
    change = {
        "orderId": oid,
        "newestVersion": evidence["newestVersion"] if "newestVersion" in evidence
        else (placement or {}).get("version", 1),
        "side": evidence.get("side", (placement or {}).get("side", "unknown")),
        "repo": repo,
        "paths": _paths(root, order["base"], order["placement"]) if built else [],
        "at": when,
    }
    for key in EVIDENCE_LISTS:
        change[key] = evidence.get(key, [])
    copy = root / CHANGE_COPY
    copy.parent.mkdir(parents=True, exist_ok=True)
    _write_json(copy, change)

    try:
        r = subprocess.run([sys.executable, str(checker), "stage-check", "--stage", stage,
                            "--placement", str(placement_path), "--change", str(copy)],
                           capture_output=True, text=True, timeout=CHECKER_SECONDS)
    except subprocess.TimeoutExpired:
        return refused("checker-unavailable", {"reason": f"the checker ran past {CHECKER_SECONDS} seconds"})
    except OSError as exc:
        return refused("checker-unavailable", {"reason": str(exc)})
    if r.returncode == 2:
        raise Invalid("the checker could not read its input: " + (r.stderr.strip() or "no reason given"))
    try:
        result = json.loads((r.stdout if r.returncode == 0 else r.stderr).strip() or "{}")
    except ValueError:
        result = {}
    if r.returncode not in (0, 1) or not isinstance(result, dict):
        return refused("checker-unavailable", {"reason": f"the checker answered exit {r.returncode}"})

    if placement is not None and isinstance(result.get("rereads"), list):
        placement["rereads"] = result["rereads"]
        _write_json(placement_path, placement)

    if r.returncode == 0 and result.get("verdict") == "fits":
        _append(ledger, f"reread: {stage} - fits - placement {placement.get('placementId')} "
                        f"v{placement.get('version')} - order {oid} - {when}")
        out = {**base, "entered": True, "verdict": "fits", "returns": _returns(ledger, oid),
               "newestVersionFrom": "evidence" if "newestVersion" in evidence else "placement file"}
        if stage in HANDOFF_TIER:
            out["handoffTier"] = {"required": True, "ask": HANDOFF_ASK}
        return 0, out

    code = result.get("code")
    if code == "placement-missing":
        return refused("placement-missing", {"orderId": result.get("orderId", oid)})
    if code not in ("placement-drift", "structure-break"):
        return refused("checker-unavailable", {"reason": "the checker answered no verdict this script knows"})

    detail = result.get("part") or result.get("kind") or "unknown"
    refusal = {k: v for k, v in result.items() if k != "rereads"}
    return _send_back(ledger, base, stage, oid, when, code, detail, refusal, placement,
                      "a new placement version that accepts the drift with its reason, "
                      "or the work sent back to the stage before")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="placement_reread.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("declare", help="intake: the order line with its placement and base commit")
    d.add_argument("--order", required=True)
    d.add_argument("--class", dest="klass", required=True, choices=("improvement", "errand"))
    d.add_argument("--placement")
    d.add_argument("--ledger", default=DEFAULT_LEDGER)
    e = sub.add_parser("enter", help="a stage entry: re-read the placement against the work")
    e.add_argument("--stage", required=True)
    e.add_argument("--checker")
    e.add_argument("--evidence")
    e.add_argument("--at")
    e.add_argument("--ledger", default=DEFAULT_LEDGER)
    a = p.parse_args(argv)
    ledger = pathlib.Path(a.ledger).resolve()
    try:
        if not ledger.is_file():
            raise Invalid(f"no run ledger at {a.ledger}")
        if a.cmd == "declare":
            print(json.dumps(declare(ledger, a.order, a.klass, a.placement)))
            return 0
        code, out = enter(ledger, a.stage, a.checker, a.evidence, a.at)
        print(json.dumps(out))
        return code
    except Invalid as exc:
        print(json.dumps({"code": "invalid-input", "reason": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
