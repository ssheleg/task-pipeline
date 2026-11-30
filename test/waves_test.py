#!/usr/bin/env python3
"""Wave tooling (`scripts/waves.py`, inventory/1) and the wave templates — stdlib only.

CHANGELOG, Unreleased (wave tooling). Wave mode prescribed an inventory file, a canvas, a question queue and "a
committed deterministic script" for node and wave assignment, and shipped none of them, so
every run wrote its own. These cases drive the real script as a process over fixtures built
in temp directories:

  * `validate` exits 1 when one module row is removed from the table — an item that lands
    nowhere is a gap in the canvas, never a silent drop — and 0 on the complete table;
  * `merge` reproduces every item of the survey outputs, refuses a repeated id and an item
    without `evidence` (exit 2, every reason named), and skips what is not an item list;
  * `assign` writes `module`, `node`, `wave` and `release` from the two tables, the same bytes
    every run, and prints the counts;
  * `validate --plan` refuses a recorded wave the plan no longer says, and an open item no
    node closes;
  * `sync-graph` moves graph nodes through `graph.py wave`, and `graph.py validate` agrees
    afterwards; a move graph.py refuses is a refusal here too;
  * the templates ship, are listed, and waves.md links the schema instead of a field table;
  * `finish` computes the finish line (references/finish-line.md) from the triaged items:
    two clean rounds exit 0, one exits 3, forty deferred items change nothing, a blocker open
    at the round budget exits 5, blocking 2 → 3 exits 6, noise is ignored, and a blocking
    item without its B test is malformed (exit 1).

Run bare: prints PASS and exits non-zero on the first failure.
"""
import atexit
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugins" / "task-pipeline" / "skills" / "task-pipeline"
SCRIPT = SKILL / "scripts" / "waves.py"
GRAPH = SKILL / "scripts" / "graph.py"
_TREES = []
atexit.register(lambda: [shutil.rmtree(t, ignore_errors=True) for t in _TREES])
CASES = 0


def ok(cond, what):
    global CASES
    CASES += 1
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)


def tree():
    d = pathlib.Path(tempfile.mkdtemp(prefix="tp-waves-"))
    _TREES.append(d)
    return d


def run(*args, cwd=None):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True,
                       text=True, timeout=60)
    return r.returncode, r.stdout, r.stderr


def item(i, **kw):
    base = {"id": i, "title": f"item {i}", "area": "core", "kind": "bug", "severity": "medium",
            "evidence": f"src/app.py:{len(i)} — reproduced", "proposed_fix": "fix it"}
    base.update(kw)
    return base


def survey(d):
    """Two survey outputs, a plans file, and one file that is not an item list."""
    raw = d / "raw"
    raw.mkdir()
    (raw / "audit-core.json").write_text(json.dumps(
        [item("COR-001"), item("COR-002", severity="high"), item("COR-003", kind="gap")]))
    (raw / "audit-docs.json").write_text(json.dumps(
        [item("DOC-001", kind="doc-wrong"), item("DOC-002", kind="doc-missing", status="fixed-elsewhere")]))
    (raw / "plans.json").write_text(json.dumps(
        [item("PLN-001", kind="plan", severity="low"), item("PLN-002", kind="plan", status="carried")]))
    (raw / "BRIEF.json").write_text(json.dumps({"not": "items"}))
    modules = {"A-core": ["COR-001", "COR-002", "COR-003"], "B-docs": ["DOC-001", "DOC-002"],
               "C-plans": ["PLN-001", "PLN-002"]}
    (d / "modules.json").write_text(json.dumps(modules, indent=1))
    # Canvas ids need not be graph.py's `N-001` shape: `graph_id` maps one to the other.
    plan = {"nodes": [{"id": "A-1", "graph_id": "N-001", "wave": 1, "closes": ["COR-001", "COR-002"]},
                      {"id": "A-2", "graph_id": "N-002", "wave": 2, "closes": ["COR-002", "COR-003"]},
                      {"id": "B-1", "graph_id": "N-003", "wave": 1, "closes": ["DOC-001"]},
                      {"id": "C-1", "graph_id": "N-004", "wave": 3, "closes": ["PLN-001"]},
                      {"id": "C-9", "wave": None, "closes": [], "release": "program"}]}
    (d / "plan.json").write_text(json.dumps(plan, indent=1))
    return raw


def conservative_plan_controls():
    d = tree()
    gp, pp = d / "graph.json", d / "plan.json"
    base = {"goal": "goal", "requirements": ["REQ-001"], "edges": [],
            "nodes": [{"id": "N-001", "title": "t", "owner": "implementer", "status": "pending",
                       "blocked_by": [], "serves": "REQ-001", "check": "test", "wave": 1}]}
    cases = [
        [{"id": "N-001", "wave": 2}, {"id": "N-001", "wave": 3}],
        [{"id": "A", "graph_id": "N-001", "wave": 2}, {"id": "B", "graph_id": "N-001", "wave": 3}],
        [{"id": "A", "graph_id": [], "wave": 2}],
        [{"id": "N-001", "wave": 2}, {"id": "N-002", "wave": 3}],
    ]
    for nodes in cases:
        gp.write_text(json.dumps(base))
        before = gp.read_bytes()
        pp.write_text(json.dumps({"nodes": nodes}))
        rc, out, err = run("sync-graph", "--plan", str(pp), "--graph", str(gp), "--why", "review")
        ok(rc != 0 and gp.read_bytes() == before and "Traceback" not in err,
           f"ambiguous/absent plan target refuses before any write ({rc} {out} {err})")
    rc, out, err = run("sync-graph", "--plan", str(pp), "--graph", str(gp), "--why", "review", "--only-present")
    ok(rc == 0 and json.loads(gp.read_text())["nodes"][0]["wave"] == 2,
       "explicit only-present still supports a plan spanning graphs")
    inv, mods = d / "inventory.json", d / "modules.json"
    inv.write_text(json.dumps({"schema": "inventory/1", "items": [item("FIX-001", module="old",
                          node=["OLD"], wave=1, release="this")]}))
    pp.write_text(json.dumps({"nodes": []}))
    for table in ({}, {"new": ["FIX-001"]}):
        mods.write_text(json.dumps(table))
        before = inv.read_bytes()
        rc, out, err = run("assign", "--inventory", str(inv), "--modules", str(mods),
                           "--plan", str(pp), "--write")
        ok(rc == 1 and inv.read_bytes() == before and json.loads(out)["unplaced"] == ["FIX-001"],
           "incomplete assignment reports gaps but preserves prior assignment bytes")


def finish_cases():
    """`waves.py finish`: the finish line from the triaged items (references/finish-line.md)."""
    d = tree()
    inv = d / "finish.json"
    ledger = d / "run.md"
    GREEN = ("--checks", "4/4", "--artefact", "pkg@abc1234")

    def fin(items, *extra, max_rounds="3"):
        inv.write_text(json.dumps({"schema": "inventory/1", "items": items}))
        return run("finish", "--inventory", str(inv), "--max-rounds", max_rounds,
                   "--max-releases", "2", *extra)

    def blk(i, r, **kw):
        return item(i, triage="blocking", test="B1", round=r, **kw)

    fixed_r1 = [blk("F-001", 1, status="fixed")]
    rc, out, err = fin(fixed_r1, "--rounds", "3", *GREEN)
    ok(rc == 0 and out.startswith("finish: done — rounds 3/3"),
       f"a blocker fixed in round 1 and two clean rounds after it: done, exit 0 ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--rounds", "2", *GREEN)
    ok(rc == 0, f"two clean rounds: done, exit 0 ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--rounds", "1", *GREEN)
    ok(rc == 0 and out.startswith("finish: done — rounds 1/3"),
       f"one clean round ends an iteration by default (1.98.0): done, exit 0 ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--rounds", "1", "--clean-rounds", "2", *GREEN)
    ok(rc == 3 and out.startswith("next round: 2/3"),
       f"with --clean-rounds 2 (R3 or flagship) one clean round owes a second: exit 3 ({rc} {out!r} {err!r})")
    rc, out, err = fin(fixed_r1, "--rounds", "2", *GREEN)
    ok(rc == 0, f"the fix round then one clean round: done by default ({rc} {out!r})")
    rc, out, err = fin(fixed_r1, "--rounds", "2", "--clean-rounds", "2", *GREEN)
    ok(rc == 3, f"the fix round then one clean round owes a second under --clean-rounds 2: exit 3 ({rc} {out!r})")
    rc, out, err = fin([], "--rounds", "1", "--clean-rounds", "3", *GREEN)
    ok(rc == 1 and "not 1 or 2" in err, f"--clean-rounds outside 1..2 is refused ({rc} {err!r})")
    many = [item(f"D-{n:03d}", triage="deferred", severity="high", register_id=f"B-{n:03d}")
            for n in range(40)]
    rc, out, err = fin(many, "--rounds", "2", *GREEN)
    ok(rc == 0 and "deferred: 40 → " in out,
       f"40 deferred, 0 blocking, two clean rounds: done, exit 0, and the 40 counted ({rc} {out!r} {err!r})")
    rc, out, err = fin([blk("O-001", 1, status="fixed"), blk("O-002", 3)], "--rounds", "3", *GREEN)
    ok(rc == 5 and out.startswith("finish: budget — rounds 3/3") and "open: O-002" in out,
       f"round 3/3 with a blocker open: budget spent, exit 5 ({rc} {out!r} {err!r})")
    ok("reached before done" in out, f"the budget line says it was reached before done ({out!r})")
    rc, out, err = fin([blk("R-001", 1)], "--rounds", "1", "--releases", "2", *GREEN)
    ok(rc == 5 and "releases 2/2" in out,
       f"releases 2/2 with a blocker open: budget spent, exit 5 ({rc} {out!r} {err!r})")
    rising = [blk("V-001", 1, status="fixed"), blk("V-002", 1, status="fixed"),
              blk("V-003", 2), blk("V-004", 2), blk("V-005", 2)]
    rc, out, err = fin(rising, "--rounds", "2", *GREEN)
    ok(rc == 6 and out.startswith("finish: blocked") and "2 → 3" in out,
       f"new blocking 2 → 3 did not fall: diverging, exit 6 ({rc} {out!r} {err!r})")
    # Fix 10: the self-inflicted rule applies only when the count did not fall.
    falling = [blk("S-001", 1, status="fixed"), blk("S-002", 1, status="fixed"),
               blk("S-003", 1, status="fixed"), item("S-004", triage="blocking", test="B3", round=2,
                                                      base_repro="no")]
    rc, out, err = fin(falling, "--rounds", "2", *GREEN)
    ok(rc == 3, f"3 → 1 with that one self-inflicted is falling, not diverging: exit 3 ({rc} {out!r} {err!r})")
    from_zero = [item("Z-001", triage="blocking", test="B3", round=2, base_repro="no")]
    rc, out, err = fin(from_zero, "--rounds", "2", *GREEN)
    ok(rc == 6 and "self-inflicted" in out,
       f"0 → 1 and that one self-inflicted did not fall: diverging, exit 6 ({rc} {out!r} {err!r})")
    # 1.100.0: the parallel-agent budget, read from the ledger's `agents:` lines.
    ledger.write_text("round: 1 — exit checks + audit — new blocking 0\nagents: 1 — 3\n")
    rc, out, err = fin([], "--ledger", str(ledger), *GREEN)
    ok(rc == 5 and "agents over budget" in out and "round 1: 3/2" in out,
       f"three sub-agents at once against the default two: budget, exit 5 ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--ledger", str(ledger), "--operator-go", *GREEN)
    ok(rc == 0 and "agents 3/2" in out,
       f"the operator's go lifts the agent budget and the block still shows 3/2 ({rc} {out!r} {err!r})")
    ledger.write_text("round: 1 — exit checks + audit — new blocking 0\nagents: 1 — 2\n")
    rc, out, err = fin([], "--ledger", str(ledger), *GREEN)
    ok(rc == 0 and "agents 2/2" in out, f"two at once is within the default budget: done ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--ledger", str(ledger), "--max-agents", "1", *GREEN)
    ok(rc == 5 and "round 1: 2/1" in out, f"--max-agents 1 makes two over budget ({rc} {out!r} {err!r})")
    ledger.write_text("round: 1 — exit checks + audit — new blocking 0\nagents: one — 2\n")
    rc, out, err = fin([], "--ledger", str(ledger), *GREEN)
    ok(rc == 1 and "not `agents: <N>" in err, f"a malformed agents line is refused ({rc} {err!r})")
    ledger.write_text("round: 1 — exit checks + audit — new blocking 0\nagents: 7 — 3\n")
    rc, out, err = fin([], "--ledger", str(ledger), *GREEN)
    ok(rc == 1 and "only rounds 1..1 ran" in err, f"an agents line for a round that never ran is malformed ({rc} {err!r})")
    ledger.write_text("round: 1 — exit checks + audit — new blocking 0\nagents: 1 — 6\n")
    rc, out, err = fin([], "--ledger", str(ledger), "--operator-go", *GREEN)
    ok(rc == 0 and "on the operator's go" in out and "round 1: 6/2" in out,
       f"the operator's go lifts the agent budget out loud ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--rounds", "1", *GREEN)
    ok(rc == 0 and "agents unrecorded/2" in out, f"without a ledger the agent count reads unrecorded ({rc} {out!r})")
    noisy = [item(f"N-{n}", triage="noise", round=n % 2 + 1) for n in range(6)]
    rc, out, err = fin(noisy, "--rounds", "2", *GREEN)
    ok(rc == 0 and "noise: 6" in out, f"noise in both rounds is ignored: done, exit 0 ({rc} {out!r} {err!r})")
    rc, out, err = fin([item("M-001", triage="blocking", round=1)], "--rounds", "1", *GREEN)
    ok(rc == 1 and "M-001: blocking without `test`" in err,
       f"a blocking item without its B test is malformed, exit 1 ({rc} {out!r} {err!r})")
    rc, out, err = fin([blk("L-001", 3)], "--rounds", "2", *GREEN)
    ok(rc == 1 and "only 2 round(s) ran" in err, f"a round past the rounds run is malformed ({rc} {err!r})")
    rc, out, err = fin([], "--rounds", "2", "--checks", "3/4", "--artefact", "pkg@abc1234")
    ok(rc == 3 and "exit checks not all green" in out,
       f"two clean rounds over a red exit check are not done ({rc} {out!r})")
    rc, out, err = fin([], "--rounds", "2", *GREEN)
    ok(rc == 0 and "4/4 green on pkg@abc1234" in out, f"the exit checks print on their artefact ({out!r})")
    # Fix 2: no exit-check evidence, no done.
    rc, out, err = fin([], "--rounds", "2")
    ok(rc == 3 and "exit checks not supplied" in out,
       f"two clean rounds with no --checks: continue, never done ({rc} {out!r} {err!r})")
    # Fix 1: the round count is explicit — --rounds, or the ledger's round: lines.
    rc, out, err = fin([blk("G-001", 1, status="fixed")], *GREEN)
    ok(rc == 1 and "--rounds" in err and "--ledger" in err,
       f"no --rounds and no ledger: refused, exit 1 ({rc} {out!r} {err!r})")
    ledger.write_text("stage: 5 Dev — gate auto — verdict pass — 2026-10-15T10:00Z\n"
                      "round: 1 — exit checks + audit axis seams — new blocking 1\n"
                      "round: 2 — exit checks + observer — new blocking 0\n"
                      "round: 3 — exit checks + post-release readback — new blocking 0\n")
    rc, out, err = fin([blk("G-001", 1, status="fixed")], "--ledger", str(ledger), *GREEN)
    ok(rc == 0 and "rounds 3/3" in out,
       f"three round: lines, the last two clean: done from the ledger ({rc} {out!r} {err!r})")
    rc, out, err = fin([blk("G-001", 1, status="fixed")], "--ledger", str(ledger), "--rounds", "2", *GREEN)
    ok(rc == 1 and "disagree" in err, f"--rounds and the ledger disagreeing is refused ({rc} {err!r})")
    rc, out, err = fin([], "--ledger", str(ledger), *GREEN)
    ok(rc == 1 and "new blocking 1" in err,
       f"a round: line whose count the inventory does not hold is refused ({rc} {err!r})")
    empty = d / "empty-run.md"
    empty.write_text("stage: 0 Intake — gate manual — verdict pass — 2026-10-15T09:00Z\n")
    rc, out, err = fin([], "--ledger", str(empty), *GREEN)
    ok(rc == 1 and "round:" in err, f"a ledger with no round: lines and no --rounds is refused ({rc} {err!r})")
    # Fix 7: a budget of one round can never see two clean rounds (--clean-rounds 2).
    rc, out, err = fin([], "--rounds", "1", "--clean-rounds", "2", *GREEN, max_rounds="1")
    ok(rc == 1 and "--max-rounds" in err,
       f"--max-rounds 1 under --clean-rounds 2 is refused, exit 1 ({rc} {err!r})")
    rc, out, err = fin([], "--rounds", "1", *GREEN, max_rounds="1")
    ok(rc == 0, f"--max-rounds 1 with one clean round owed is a budget that can be met ({rc} {err!r})")
    # Fix 8: done past the budget needs the operator's go.
    rc, out, err = fin([], "--rounds", "4", *GREEN)
    ok(rc == 5 and "past budget, operator's go required" in out,
       f"done at round 4/3 without the go: exit 5, flagged ({rc} {out!r} {err!r})")
    rc, out, err = fin([], "--rounds", "4", "--operator-go", *GREEN)
    ok(rc == 0 and "past budget" in out, f"done at round 4/3 on the operator's go: exit 0, still disclosed ({rc} {out!r})")
    # Fix 5: next is ranked over every open non-blocking item, never by freshness.
    pool = [item("K-001", triage="deferred", blast=3, register_id="B-201"),
            item("K-002", triage="deferred", rung="I5", register_id="B-202"),
            item("K-003", triage="deferred", register_id="B-203"),
            item("OLD-1", rung="I5", blast=3, register_id="B-007"),
            item("SHUT-1", rung="I5", blast=3, status="fixed", register_id="B-001")]
    rc, out, err = fin(pool, "--rounds", "2", *GREEN)
    ok("known risks: B-202, B-201" in out and "next: B-007 (new iteration)" in out,
       f"next is the top open non-blocking row, an older one outranking this iteration's ({out!r})")
    rc, out, err = fin([], "--rounds", "2", *GREEN)
    ok("next: highest-priority board row (read the board)" in out,
       f"no open row in the inventory: next points at the board ({out!r})")
    # Fix 11: stale/duplicate blockers are not counted; B3 with base_repro yes is refused;
    # the artefact names a commit.
    dup = [blk("D-001", 1, status="fixed"), blk("D-002", 2, status="duplicate"),
           blk("D-003", 3, status="stale")]
    rc, out, err = fin(dup, "--rounds", "3", *GREEN)
    ok(rc == 0, f"a duplicate and a stale blocker count as nothing: done ({rc} {out!r} {err!r})")
    rc, out, err = fin([item("B3-1", triage="blocking", test="B3", round=1, base_repro="yes")],
                       "--rounds", "1", *GREEN)
    ok(rc == 1 and "B3" in err, f"B3 that reproduces at Base contradicts itself: exit 1 ({rc} {err!r})")
    rc, out, err = fin([], "--rounds", "2", "--checks", "4/4", "--artefact", "pkg")
    ok(rc == 1 and "--artefact" in err, f"an artefact without @<sha> is refused ({rc} {err!r})")
    finish_md = (SKILL / "references" / "finish-line.md").read_text()
    ok("waves.py finish --inventory" in finish_md and "--ledger" in finish_md
       and all(f"`{c}`" in finish_md for c in ("0", "1", "3", "5", "6")),
       "finish-line.md carries the exact invocation and its exit codes")


# ---------------------------------------------------------------------------- the cycle guard (TP-11)

CYCLE_FIX = ROOT / "test" / "fixtures" / "cycle_guard"
STEP = ("--step", "C2.B1.dispatch", "--route", "subscription", "--provider", "claude-code",
        "--model", "opus", "--machine", "studio-sshlg")


def guarded_tree():
    """A work graph with two runnable nodes and the WP-13 `min` cycle (one step, frozen) beside it."""
    d = tree()
    shutil.copytree(CYCLE_FIX / "min", d / "cycle")
    shutil.copy(CYCLE_FIX / "alarm_stub.py", d / "alarm_stub.py")
    node = {"title": "t", "owner": "implementer", "status": "pending", "blocked_by": [],
            "serves": "REQ-001", "check": "test"}
    (d / "graph.json").write_text(json.dumps({"goal": "goal", "requirements": ["REQ-001"], "edges": [],
                                              "nodes": [dict(node, id="N-001"), dict(node, id="N-002")]}))
    v = {"node": "N-001", "done": ["the thing was built"], "not_done": [], "not_verified": [], "blockers": [],
         "replan": {"possible": True, "add": [], "park": [], "why": ""}, "evidence": ["test -> PASS"]}
    (d / "verdict.json").write_text(json.dumps(v))
    return d


def wrun(d, *args):
    env = dict(os.environ, CYCLE_GUARD_ESCALATE=f"{sys.executable} {d / 'alarm_stub.py'}")
    env.pop("CYCLE_GUARD_NOW", None)
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=d, capture_output=True, text=True,
                       timeout=120, env=env)
    return r.returncode, r.stdout, r.stderr


def journal(d, event=None):
    p = d / "cycle" / "journal.jsonl"
    evs = [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []
    return [e for e in evs if event is None or e["event"] == event]


def graph_status(d, nid):
    return next(n["status"] for n in json.loads((d / "graph.json").read_text())["nodes"] if n["id"] == nid)


def claim(d, node, owner, *extra, plan=True):
    return wrun(d, "claim", "--graph", "graph.json", "--authority", "auth.sqlite", "--owner", owner,
                "--node", node, *(("--route-plan", "cycle") if plan else ()), *extra)


def cycle_guard_cases():
    # Happy path: authorize before the claim, the claim, then close and record; the stage's gate opens.
    d = guarded_tree()
    code, out, err = claim(d, "N-001", "studio:w1", *STEP)
    ok(code == 0, f"a granted claim exits 0 ({code}: {out}{err})")
    ok(json.loads(out).get("node") == "N-001", "stdout stays graph.py's grant")
    auth = journal(d, "authorize")
    ok([(e["step"], e["actor"]) for e in auth] == [("C2.B1.dispatch", "studio:w1")],
       "the claim journals one authorize, with --owner as the actor")
    code, out, err = wrun(d, "close", "--graph", "graph.json", "--verdict", "verdict.json", "--route-plan", "cycle",
                          "--step", "C2.B1.dispatch", "--actor", "studio:w1", "--seconds", "42", "--cost-usd", "0")
    ok(code == 0, f"close exits 0 ({code}: {out}{err})")
    ok(graph_status(d, "N-001") == "done", "close closed the node")
    calls = journal(d, "call")
    ok([(e["step"], e["actor"], e["outcome"], e["seconds"]) for e in calls]
       == [("C2.B1.dispatch", "studio:w1", "done", 42)], "close journals one call after the node closed")
    ok(calls[0].get("reservation") == auth[0].get("reservation"), "the call settles the claim's reservation")
    g = subprocess.run([sys.executable, str(SKILL / "scripts" / "cycle_guard.py"), "gate", "--dir", str(d / "cycle"),
                        "--stage", "B1"], capture_output=True, text=True, timeout=120)
    ok(g.returncode == 0, f"the stage's gate passes after claim and close ({g.stdout}{g.stderr})")

    # A refusal stops the step with its W-rule: no claim is made, the refusal is journaled.
    for extra, rule in ((("--step", "X") + STEP[2:], "W-1"),
                        (STEP[:7] + ("haiku",) + STEP[8:], "W-2")):
        d = guarded_tree()
        code, out, err = claim(d, "N-001", "studio:w1", *extra)
        ok(code == 3 and out.startswith(f"refused: {rule} "), f"{rule}: the claim exits 3 with the guard's line "
                                                              f"({code}: {out}{err})")
        ok("graph.py claim was not run" in err, f"{rule}: the stop is named")
        ok(not (d / "auth.sqlite").exists(), f"{rule}: graph.py claim never ran (no authority written)")
        ok([e["rule"] for e in journal(d, "refuse")] == [rule], f"{rule}: one refuse event journaled")
        ok(journal(d, "authorize") == [], f"{rule}: nothing authorized")

    # W-6 through waves: the step's one attempt is spent by the first claim, so a second node's claim stops.
    d = guarded_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "first claim granted")
    code, out, err = claim(d, "N-002", "studio:w2", *STEP)
    ok(code == 3 and out.startswith("refused: W-6 "), f"W-6: the second claim stops ({code}: {out}{err})")
    ok(graph_status(d, "N-002") == "pending", "W-6: the refused node stays unclaimed")

    # A grant whose claim then loses: journaled as enqueue-failed, the reservation freed, graph.py's exit kept.
    d = guarded_tree()
    ok(claim(d, "N-001", "someone-else", plan=False)[0] == 0, "an unguarded claim takes the node first")
    code, out, err = claim(d, "N-001", "studio:w1", *STEP)
    ok(code == 5, f"a lost claim keeps graph.py's exit 5 ({code}: {out}{err})")
    ok([e["outcome"] for e in journal(d, "call")] == ["enqueue-failed"], "the lost claim is journaled")
    res = json.loads((d / "cycle" / "reservations.json").read_text())
    ok(res.get("open") == {}, f"the lost claim's reservation is freed ({res})")

    # A lost claim whose enqueue-failed record the guard refuses says so and exits with the guard's code, never
    # claiming a freed reservation; a claim that hangs is a failure (124), journaled, never a traceback.
    sys.path.insert(0, str(SKILL / "scripts"))
    import argparse as _ap
    import contextlib
    import importlib
    import io
    wmod = importlib.import_module("waves")
    d = guarded_tree()
    calls = []

    def fake_guard(*args):
        calls.append(args[0])
        if args[0] == "authorize":
            return subprocess.CompletedProcess(args, 0, "authorized: C2.B1.dispatch attempt 1 reservation r1\n", "")
        return subprocess.CompletedProcess(args, 3, "refused: W-8 the journal is sealed (seal-final)\n", "")

    real_guard, real_run = wmod._guard, wmod._run
    wmod._guard = fake_guard
    wmod._run = lambda cmd: subprocess.CompletedProcess(cmd, 5, "", "lost\n")
    args = _ap.Namespace(graph=str(d / "graph.json"), authority="a.sqlite", owner="studio:w1", node="N-001",
                         ttl=1800, route_plan=str(d / "cycle"), pipeline=None, step="C2.B1.dispatch",
                         route="subscription", provider="claude-code", model="opus", machine="studio-sshlg",
                         request=None, thread=None, tags=None, fallback_from=None, exception=None, usd=None)
    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        code = wmod.cmd_claim(args)
    wmod._guard, wmod._run = real_guard, real_run
    ok(calls == ["authorize", "record"], f"authorize, then the enqueue-failed record ({calls})")
    ok(code == 3 and "keeps its reservation" in err.getvalue() and "reservation freed" not in err.getvalue(),
       f"a refused record is named, not reported as freed ({code}: {err.getvalue()})")
    # A grant whose reservation the guard did not print: no cleanup without --reservation (it could free another
    # attempt's grant); the stop is named and graph.py's code kept.
    calls.clear()
    wmod._guard = lambda *args: (calls.append(args[0]) or subprocess.CompletedProcess(args, 0, "authorized: x\n", ""))
    wmod._run = lambda cmd: subprocess.CompletedProcess(cmd, 5, "", "lost\n")
    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        code = wmod.cmd_claim(args)
    wmod._guard, wmod._run = real_guard, real_run
    ok(calls == ["authorize"] and code == 5 and "named no reservation" in err.getvalue(),
       f"no reservation printed: no cleanup record, the stop named ({calls} {code}: {err.getvalue()})")
    wmod.RUN_TIMEOUT = 1
    hung = wmod._run([sys.executable, "-c", "import time; time.sleep(5)", "claim"])
    wmod.RUN_TIMEOUT = 600
    ok(hung.returncode == 124 and "did not finish" in hung.stderr, f"a hung child is exit 124 ({hung})")

    # A close that does not take is not recorded: the authorize stays open, the gate stays shut.
    d = guarded_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")
    (d / "bad.json").write_text(json.dumps({"node": "N-001", "done": ["x"]}))
    code, out, err = wrun(d, "close", "--graph", "graph.json", "--verdict", "bad.json", "--route-plan", "cycle",
                          "--step", "C2.B1.dispatch", "--actor", "studio:w1", "--seconds", "5")
    ok(code != 0 and "is not recorded" in err, f"a refused close records nothing ({code}: {err})")
    ok(journal(d, "call") == [], "no call journaled for a node that did not close")

    close_settlement_cases(wmod)
    strict_settlement_cases(wmod)

    # Usage: a guarded step needs its route; a named route plan that is missing refuses (W-1, no plan, no run).
    d = guarded_tree()
    code, out, err = claim(d, "N-001", "studio:w1", "--step", "C2.B1.dispatch")
    ok(code == 2 and "--route" in err and "--model" in err, f"a guarded claim without its route is usage ({err})")
    ok(not (d / "auth.sqlite").exists(), "usage: no claim")
    code, out, err = wrun(d, "claim", "--graph", "graph.json", "--authority", "auth.sqlite", "--owner", "w",
                          "--node", "N-001", "--route-plan", "nowhere", *STEP)
    ok(code == 3 and out.startswith("refused: W-1 "), f"a missing cycle directory refuses W-1 ({code}: {out}{err})")
    ok(not (d / "auth.sqlite").exists(), "W-1 missing plan: no claim")

    # The run names the route plan in its pipeline config (run.cycle.routePlan), relative to the project root.
    d = guarded_tree()
    (d / ".task-pipeline").mkdir()
    (d / ".task-pipeline" / "pipeline.json").write_text(json.dumps({"run": {"cycle": {"routePlan":
                                                                                         "cycle/route-plan.json"}}}))
    code, out, err = claim(d, "N-001", "studio:w1", *STEP, plan=False)
    ok(code == 0 and len(journal(d, "authorize")) == 1, f"run.cycle.routePlan arms the guard ({code}: {err})")
    code, out, err = claim(d, "N-002", "studio:w2", "--step", "X", *STEP[2:], plan=False)
    ok(code == 3 and out.startswith("refused: W-1 "), "run.cycle.routePlan: a refusal stops the claim")
    (d / ".task-pipeline" / "pipeline.json").write_text(json.dumps({"run": {"cycle": {"routePlan": ""}}}))
    code, out, err = claim(d, "N-002", "studio:w2", *STEP, plan=False)
    ok(code == 2 and "routePlan is not a path" in err, f"an unreadable routePlan runs nothing ({code}: {err})")

    # No route plan: exactly graph.py claim; guard flags with no route plan found are refused, never run unguarded.
    d = guarded_tree()
    code, out, err = claim(d, "N-001", "w1", *STEP, plan=False)
    ok(code == 2 and "nothing runs unguarded" in err and not (d / "auth.sqlite").exists(),
       f"no route plan but guard flags: refused, no claim ({code}: {err})")
    code, out, err = claim(d, "N-001", "w1", plan=False)
    ok(code == 0 and json.loads(out).get("node") == "N-001", "no route plan: graph.py's claim, unchanged")
    ok(journal(d) == [line for line in journal(d) if line["event"] == "plan-frozen"], "no route plan: nothing journaled")
    code, out, err = wrun(d, "close", "--graph", "graph.json", "--verdict", "verdict.json")
    ok(code == 0 and graph_status(d, "N-001") == "done" and journal(d, "call") == [],
       f"no route plan: graph.py's close, nothing recorded ({code}: {err})")


CLOSE = ("--route-plan", "cycle", "--step", "C2.B1.dispatch", "--actor", "studio:w1")


def wclose(d, *extra):
    return wrun(d, "close", "--graph", "graph.json", "--verdict", "verdict.json", *CLOSE, *extra)


def slot_tree():
    """guarded_tree whose one step holds a Studio slot (so `release` has something to free), frozen again, and its
    node claimed: one open reservation of C2.B1.dispatch by studio:w1."""
    d = guarded_tree()
    rp = d / "cycle" / "route-plan.json"
    plan = json.loads(rp.read_text())
    plan["steps"][0]["slot"] = True
    rp.write_text(json.dumps(plan, indent=1))
    (d / "cycle" / "journal.jsonl").unlink()
    (d / "cycle" / "lessons-read.json").write_text(json.dumps({"schema": "lessons-read/1",
                                                               "iteration": plan["iteration"], "lessons": "none"}))
    f = subprocess.run([sys.executable, str(SKILL / "scripts" / "cycle_guard.py"), "plan", "freeze", "--dir",
                        str(d / "cycle")], capture_output=True, text=True, timeout=120)
    assert f.returncode == 0, f.stdout + f.stderr
    code, out, err = claim(d, "N-001", "studio:w1", *STEP, "--request", "r-1", "--thread", "t-1", "--tags",
                           f"#cycle-v2,#{plan['iteration']}")
    assert code == 0, out + err
    return d


def in_process_close(wmod, d, guard=None, **over):
    """waves.cmd_close called in this process, so a child of the guard can be made to fail or time out."""
    import argparse as _ap
    import contextlib
    import io
    a = dict(graph=str(d / "graph.json"), verdict=str(d / "verdict.json"), route_plan=str(d / "cycle"),
             pipeline=None, step="C2.B1.dispatch", actor="studio:w1", seconds="7", cost_usd="0", outcome=None,
             session=None, account=None, ref=None, finish=None, release_evidence=None)
    a.update(over)
    real = wmod._guard
    if guard:
        wmod._guard = lambda *args: guard(real, *args)
    old_env = dict(os.environ)
    os.environ["CYCLE_GUARD_ESCALATE"] = f"{sys.executable} {d / 'alarm_stub.py'}"
    err = io.StringIO()
    cwd = os.getcwd()
    os.chdir(d)  # graph.py close reads the checkout it runs in; the tree is a scratch directory, as for wrun
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            try:
                code = wmod.cmd_close(_ap.Namespace(**a))
            except wmod.Fail as exc:
                code = exc.code
                err.write("\n".join(exc.reasons))
    finally:
        os.chdir(cwd)
        wmod._guard = real
        os.environ.clear()
        os.environ.update(old_env)
    return code, err.getvalue()


def close_settlement_cases(wmod):
    # Every argument is checked before graph.py close: a bad one closes nothing, and the fixed retry settles once.
    for bad, word in ((("--seconds", "abc"), "--seconds"), (("--seconds", "-1"), "--seconds"),
                      (("--seconds", "nan"), "--seconds"), (("--seconds", "5", "--cost-usd", "x"), "--cost-usd"),
                      (("--seconds", "5", "--outcome", "queued"), "--outcome"),
                      (("--seconds", "5", "--release-evidence", "kill:1"), "--release-evidence")):
        d = guarded_tree()
        ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")
        code, out, err = wclose(d, *bad)
        ok(code == 2 and word in err, f"{bad}: refused before any close ({code}: {err})")
        ok(graph_status(d, "N-001") != "done" and journal(d, "call") == [], f"{bad}: nothing closed or recorded")
    code, out, err = wclose(d, "--seconds", "5")
    ok(code == 0 and graph_status(d, "N-001") == "done", f"the fixed retry closes ({code}: {err})")
    ok(len(journal(d, "call")) == 1, "the fixed retry reaches record exactly once")

    # A close with no authorize of the step by the actor in the journal closes nothing.
    d = guarded_tree()
    code, out, err = wclose(d, "--seconds", "5")
    ok(code == 2 and "no authorize" in err and graph_status(d, "N-001") != "done",
       f"no grant: nothing closed ({code}: {err})")

    # No double record: the same close run twice journals one call; the second run does not close again.
    d = guarded_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")
    ok(wclose(d, "--seconds", "5")[0] == 0, "first close")
    code, out, err = wclose(d, "--seconds", "5")
    ok(code == 0 and "already recorded" in err and len(journal(d, "call")) == 1,
       f"a second close records nothing more ({code}: {err})")

    # The judge's case: the node closed but record never journaled (it timed out); the retry records exactly once.
    d = guarded_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")
    timeout = lambda real, *args: (subprocess.CompletedProcess(args, 124, "", "record did not finish\n")
                                   if args[0] == "record" else real(*args))
    code, err = in_process_close(wmod, d, guard=timeout)
    ok(code == 124 and graph_status(d, "N-001") == "done" and journal(d, "call") == [],
       f"a record timeout leaves the node closed and the step unrecorded ({code}: {err})")
    ok("the same waves.py close again" in err, f"the timeout names how to resume ({err})")
    code, out, err = wclose(d, "--seconds", "7")
    ok(code == 0 and "already closed" in err and len(journal(d, "call")) == 1,
       f"the resumed close records once and does not close again ({code}: {err})")
    ok(journal(d, "call")[0]["reservation"] == journal(d, "authorize")[0]["reservation"],
       "the resumed record settles the claim's reservation")

    # A record that journaled and then timed out is not recorded again, now or on a retry.
    d = guarded_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")

    def late(real, *args):
        out = real(*args)
        return subprocess.CompletedProcess(args, 124, "", "") if args[0] == "record" else out

    code, err = in_process_close(wmod, d, guard=late)
    ok(code == 0 and len(journal(d, "call")) == 1, f"a record that journaled before its timeout counts ({code}: {err})")
    ok(wclose(d, "--seconds", "7")[0] == 0 and len(journal(d, "call")) == 1, "and a retry does not record it again")

    # A release that fails: the call is recorded, the slot held; the retry releases once, never records again.
    d = slot_tree()
    fail = lambda real, *args: (subprocess.CompletedProcess(args, 1, "", "release crashed\n")
                                if args[0] == "release" else real(*args))
    code, err = in_process_close(wmod, d, guard=fail, release_evidence="process-exit:42")
    res = json.loads((d / "cycle" / "reservations.json").read_text())["open"]
    ok(code == 1 and len(journal(d, "call")) == 1 and len(res) == 1 and journal(d, "release") == [],
       f"a failed release keeps the slot and says so ({code}: {err} {res})")
    ok("the same waves.py close again" in err, "the failed release names how to resume")
    code, out, err = wclose(d, "--seconds", "7", "--release-evidence", "process-exit:42")
    res = json.loads((d / "cycle" / "reservations.json").read_text())["open"]
    ok(code == 0 and len(journal(d, "call")) == 1 and len(journal(d, "release")) == 1 and res == {},
       f"the resumed close releases once and records nothing more ({code}: {err} {res})")
    code, out, err = wclose(d, "--seconds", "7", "--release-evidence", "process-exit:42")
    ok(code == 0 and "nothing to release" in err and len(journal(d, "release")) == 1,
       f"a third run releases nothing ({code}: {err})")

    # Codex round 2 (#203): two overlapping retries both read the step as unrecorded before either records. The
    # inner close runs to the end inside the outer one's record call; the outer record is then a no-op on the
    # same reservation (exit 0), so the journal holds exactly one call and no W-8 refusal.
    d = guarded_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")
    inner = {}

    def overlap(real, *args):
        if args[0] == "record" and not inner:
            inner["r"] = wclose(d, "--seconds", "7")
        return real(*args)

    code, err = in_process_close(wmod, d, guard=overlap)
    ok(inner.get("r", (None,))[0] == 0, f"the inner retry closes and records ({inner})")
    ok(code == 0, f"the outer retry's record is a no-op on the settled reservation ({code}: {err})")
    ok(len(journal(d, "call")) == 1, f"two interleaved closes journal exactly one call ({journal(d, 'call')})")
    ok([e for e in journal(d, "refusal") if e.get("rule") == "W-8"] == [], "no W-8 refusal from the overlap")

    # The same overlap at release: the inner retry frees the slot; the outer release is a no-op, exit 0.
    d = slot_tree()
    fail = lambda real, *args: (subprocess.CompletedProcess(args, 1, "", "release crashed\n")
                                if args[0] == "release" else real(*args))
    ok(in_process_close(wmod, d, guard=fail, release_evidence="process-exit:42")[0] == 1, "recorded, slot held")
    inner = {}

    def overlap_release(real, *args):
        if args[0] == "release" and not inner:
            inner["r"] = wclose(d, "--seconds", "7", "--release-evidence", "process-exit:42")
        return real(*args)

    code, err = in_process_close(wmod, d, guard=overlap_release, release_evidence="process-exit:42")
    res = json.loads((d / "cycle" / "reservations.json").read_text())["open"]
    ok(inner.get("r", (None,))[0] == 0 and code == 0, f"both overlapping releases exit 0 ({inner} {code}: {err})")
    ok(len(journal(d, "release")) == 1 and res == {} and len(journal(d, "call")) == 1,
       f"two interleaved releases journal exactly one release ({journal(d, 'release')} {res})")

    # An empty supplied value is refused before graph.py close, never read as absent and forwarded after it.
    for flag in ("--cost-usd", "--session", "--account", "--ref", "--finish", "--outcome", "--release-evidence"):
        d = guarded_tree()
        ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "claim granted")
        code, out, err = wclose(d, "--seconds", "5", flag, "")
        ok(code == 2 and flag in err and "empty" in err, f"{flag} '': refused before any close ({code}: {err})")
        ok(graph_status(d, "N-001") != "done" and journal(d, "call") == [], f"{flag} '': nothing closed or recorded")
    d = guarded_tree()
    code, out, err = wrun(d, "close", "--graph", "graph.json", "--verdict", "verdict.json", "--cost-usd", "")
    ok(code == 2 and "nothing runs unguarded" in err and graph_status(d, "N-001") != "done",
       f"no route plan and an empty guard flag: refused, not closed ({code}: {err})")


def gx(d, *args):
    """cycle_guard.py on the tree's cycle directory, with the tree's alarm stub."""
    env = dict(os.environ, CYCLE_GUARD_ESCALATE=f"{sys.executable} {d / 'alarm_stub.py'}")
    env.pop("CYCLE_GUARD_NOW", None)
    r = subprocess.run([sys.executable, str(SKILL / "scripts" / "cycle_guard.py"), *args, "--dir",
                        str(d / "cycle")], cwd=d, capture_output=True, text=True, timeout=120, env=env)
    return r.returncode, r.stdout, r.stderr


def two_attempt_tree():
    """guarded_tree whose one step allows two attempts, frozen again, nothing claimed: two grants of the same step
    to the same actor can overlap."""
    d = guarded_tree()
    rp = d / "cycle" / "route-plan.json"
    plan = json.loads(rp.read_text())
    plan["steps"][0]["budget"]["attempts"] = 2
    rp.write_text(json.dumps(plan, indent=1))
    (d / "cycle" / "journal.jsonl").unlink()
    (d / "cycle" / "lessons-read.json").write_text(json.dumps({"schema": "lessons-read/1",
                                                               "iteration": plan["iteration"], "lessons": "none"}))
    code, out, err = gx(d, "plan", "freeze")
    assert code == 0, out + err
    return d


def strict_settlement_cases(wmod):
    """Codex series 1 round 3 (#203): waves settles a grant by the guard's own predicates, and a lost claim's
    cleanup is bound to the grant that claim was given."""
    import argparse as _ap
    import contextlib
    import io

    # Item 1: a call under the grant's reservation by another actor or step, or with no outcome, settles nothing:
    # waves close still journals the grant's own call, and the stage's gate opens.
    for name, extra in (("wrong actor", {"actor": "studio:w9", "step": "C2.B1.dispatch", "outcome": "done"}),
                        ("wrong step", {"actor": "studio:w1", "step": "C2.B1.other", "outcome": "done"}),
                        ("no outcome", {"actor": "studio:w1", "step": "C2.B1.dispatch"})):
        d = guarded_tree()
        ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, f"{name}: claim granted")
        rid = journal(d, "authorize")[0]["reservation"]
        line = {"event": "call", "reservation": rid, "seconds": 1, "cost_usd": 0, **extra}
        if "outcome" in extra:
            (d / "watcher.jsonl").write_text(json.dumps(line) + "\n")
            ok(gx(d, "record", "--import", str(d / "watcher.jsonl"))[0] == 0, f"{name}: the foreign call imports")
        else:
            with open(d / "cycle" / "journal.jsonl", "a") as fh:
                fh.write(json.dumps(line) + "\n")
        code, out, err = wclose(d, "--seconds", "7")
        own = [e for e in journal(d, "call") if e.get("reservation") == rid and e.get("actor") == "studio:w1"
               and e.get("step") == "C2.B1.dispatch" and e.get("outcome") == "done"]
        ok(code == 0 and len(own) == 1, f"{name}: close journals the grant's own call ({code}: {err} {own})")
        ok("already recorded" not in err, f"{name}: the foreign call is not read as the settlement ({err})")
        g = gx(d, "gate", "--stage", "B1")
        ok(g[0] == 0, f"{name}: the stage's gate opens after the close ({g[1]}{g[2]})")

    # Item 2: R1's claim fails while R2 (same step, same actor) claims; R1's cleanup frees R1, never R2.
    d = two_attempt_tree()
    real_run = wmod._run
    won = subprocess.CompletedProcess([], 0, json.dumps({"node": "N-001"}) + "\n", "")

    def args_for(owner):
        return _ap.Namespace(graph=str(d / "graph.json"), authority=str(d / "auth.sqlite"), owner=owner,
                             node="N-001", ttl=1800, route_plan=str(d / "cycle"), pipeline=None,
                             step="C2.B1.dispatch", route="subscription", provider="claude-code", model="opus",
                             machine="studio-sshlg", request=None, thread=None, tags=None, fallback_from=None,
                             exception=None, usd=None)

    def is_claim(cmd):
        return str(cmd[1]) == str(wmod.GRAPH_PY) and cmd[2] == "claim"

    def r1_claim(cmd):
        if not is_claim(cmd):
            return real_run(cmd)  # the guard runs for real
        # R2 authorizes and claims while R1's graph.py claim is in flight; R1's then loses.
        wmod._run = lambda c: won if is_claim(c) else real_run(c)
        try:
            inner["code"] = wmod.cmd_claim(args_for("studio:w1"))
        finally:
            wmod._run = r1_claim
        return subprocess.CompletedProcess(cmd, 5, "", "lost\n")

    inner = {}
    old_env = dict(os.environ)
    os.environ["CYCLE_GUARD_ESCALATE"] = f"{sys.executable} {d / 'alarm_stub.py'}"
    wmod._run = r1_claim
    try:
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            code = wmod.cmd_claim(args_for("studio:w1"))
    finally:
        wmod._run = real_run
        os.environ.clear()
        os.environ.update(old_env)
    r1, r2 = [e["reservation"] for e in journal(d, "authorize")]
    calls = journal(d, "call")
    res = json.loads((d / "cycle" / "reservations.json").read_text())["open"]
    ok(code == 5 and inner.get("code") == 0, f"R1 lost its claim, R2 won ({code}, {inner})")
    ok([(e["outcome"], e.get("reservation")) for e in calls] == [("enqueue-failed", r1)],
       f"the lost claim's cleanup journals R1, not R2 ({calls})")
    ok(list(res) == [r2], f"R2's reservation stays open, R1's is freed ({res})")

    # The sweep: a grant that ended as enqueue-failed is never the one a close settles. R2 claims, then a later
    # grant R1 of the same step and actor fails to enqueue; the close settles R2.
    d = two_attempt_tree()
    ok(claim(d, "N-001", "studio:w1", *STEP)[0] == 0, "R2 claims")
    code, out, err = gx(d, "authorize", "--step", "C2.B1.dispatch", "--actor", "studio:w1", "--route",
                        "subscription", "--provider", "claude-code", "--model", "opus", "--machine", "studio-sshlg")
    ok(code == 0, f"a later grant R1 of the same step and actor ({code}: {out}{err})")
    r2, r1 = [e["reservation"] for e in journal(d, "authorize")]
    ok(gx(d, "record", "--step", "C2.B1.dispatch", "--actor", "studio:w1", "--outcome", "enqueue-failed",
          "--seconds", "0", "--cost-usd", "0", "--reservation", r1)[0] == 0, "R1 is journaled as enqueue-failed")
    code, out, err = wclose(d, "--seconds", "7")
    done = [e.get("reservation") for e in journal(d, "call") if e.get("outcome") == "done"]
    res = json.loads((d / "cycle" / "reservations.json").read_text())["open"]
    ok(code == 0 and done == [r2], f"the close settles R2, the claimed grant ({code}: {err} {done})")
    ok(res == {}, f"no grant is left open ({res})")


def main():
    d = tree()
    raw = survey(d)
    inv = d / "inventory.json"

    # --- merge: every item, nothing invented, the non-list skipped aloud
    rc, out, err = run("merge", str(raw), "--out", str(inv))
    ok(rc == 0, f"merge exits 0 on clean survey outputs ({rc} {err})")
    doc = json.loads(inv.read_text())
    ok(doc["schema"] == "inventory/1" and len(doc["items"]) == 7, f"merge reproduces 7 items ({len(doc['items'])})")
    ok({x["source_file"] for x in doc["items"]} == {"audit-core.json", "audit-docs.json", "plans.json"},
       "each item names the survey output it came from")
    ok("BRIEF.json" in out + err and "not an item list" in out + err, "a file that is not an item list is skipped aloud")

    bad = tree()
    (bad / "audit-x.json").write_text(json.dumps([item("X-001"), {k: v for k, v in item("X-002").items() if k != "evidence"}]))
    (bad / "audit-y.json").write_text(json.dumps([item("X-001")]))
    rc, out, err = run("merge", str(bad), "--out", str(bad / "inv.json"))
    ok(rc == 2 and "X-002" in err and "evidence" in err and "X-001" in err and "twice" in err,
       f"merge refuses a missing evidence and a repeated id, naming both ({rc} {err!r})")
    ok(not (bad / "inv.json").exists(), "a refused merge writes nothing")

    # --- validate: the module table is the claim
    rc, out, err = run("validate", "--inventory", str(inv), "--modules", str(d / "modules.json"))
    ok(rc == 0, f"validate exits 0 when every item is on exactly one module ({rc} {out} {err})")
    short = json.loads((d / "modules.json").read_text())
    del short["B-docs"]
    (d / "modules-short.json").write_text(json.dumps(short))
    rc, out, err = run("validate", "--inventory", str(inv), "--modules", str(d / "modules-short.json"))
    ok(rc == 1 and "DOC-001" in out + err and "DOC-002" in out + err,
       f"validate exits 1 and names the items when one module row is removed ({rc} {out!r} {err!r})")
    dbl = json.loads((d / "modules.json").read_text())
    dbl["B-docs"].append("COR-001")
    (d / "modules-double.json").write_text(json.dumps(dbl))
    rc, out, err = run("validate", "--inventory", str(inv), "--modules", str(d / "modules-double.json"))
    ok(rc == 2 and "COR-001" in err, "an id claimed by two modules is a table error (exit 2)")

    # --- the schema rejects an item without evidence, in an inventory too
    broken = json.loads(inv.read_text())
    del broken["items"][0]["evidence"]
    (d / "broken.json").write_text(json.dumps(broken))
    rc, out, err = run("validate", "--inventory", str(d / "broken.json"))
    ok(rc == 2 and "evidence" in err, "validate refuses an item without evidence (exit 2)")
    typo = json.loads(inv.read_text())
    typo["items"][0]["evidense"] = "x"
    (d / "typo.json").write_text(json.dumps(typo))
    rc, out, err = run("validate", "--inventory", str(d / "typo.json"))
    ok(rc == 2 and "evidense" in err, "an unknown field is refused by name; x- fields are the extension point")
    ext = json.loads(inv.read_text())
    ext["items"][0]["x-owner-team"] = "core"
    (d / "ext.json").write_text(json.dumps(ext))
    ok(run("validate", "--inventory", str(d / "ext.json"))[0] == 0, "an x- field is accepted")
    bare = d / "bare.json"
    bare.write_text(json.dumps(doc["items"]))
    ok(run("validate", "--inventory", str(bare))[0] == 0, "a bare array of items is read as inventory/1")

    # --- assign: deterministic, counts printed
    rc, out, err = run("assign", "--inventory", str(inv), "--modules", str(d / "modules.json"),
                       "--plan", str(d / "plan.json"), "--write")
    ok(rc == 0, f"assign --write ({rc} {err})")
    first = inv.read_bytes()
    rc, out2, _ = run("assign", "--inventory", str(inv), "--modules", str(d / "modules.json"),
                      "--plan", str(d / "plan.json"), "--write")
    ok(inv.read_bytes() == first and out2 == out, "assign writes the same bytes and counts every run")
    got = {x["id"]: x for x in json.loads(inv.read_text())["items"]}
    ok(got["COR-002"]["node"] == ["A-1", "A-2"] and got["COR-002"]["wave"] == 2
       and got["COR-002"]["release"] == "this", "an item two nodes close takes the later wave")
    ok(got["COR-001"]["module"] == "A-core" and got["COR-001"]["wave"] == 1, "module and wave are written")
    ok(got["PLN-002"]["release"] == "program" and got["PLN-002"].get("wave") is None,
       "a carried item no node closes goes to the program")
    ok("node" not in got["DOC-002"], "a terminal item no node closes stays off the canvas")
    counts = json.loads(out)
    ok(counts["by_wave"] == {"1": 2, "2": 2, "3": 1, "none": 2} and counts["unplaced"] == [],
       f"assign prints the counts per wave ({counts.get('by_wave')})")
    rc, out, _ = run("count", "--inventory", str(inv), "--by", "module", "--by", "release")
    c = json.loads(out)
    ok(rc == 0 and c["by_module"]["A-core"] == 3 and c["by_release"]["program"] == 1, f"count by field ({c})")

    # --- validate --plan: a wave the plan no longer says, an open item nothing closes
    rc, *_ = run("validate", "--inventory", str(inv), "--modules", str(d / "modules.json"),
                 "--plan", str(d / "plan.json"))
    ok(rc == 0, "validate --plan exits 0 on the assigned inventory")
    moved = json.loads((d / "plan.json").read_text())
    moved["nodes"][1]["wave"] = 3
    (d / "plan-moved.json").write_text(json.dumps(moved))
    rc, out, err = run("validate", "--inventory", str(inv), "--plan", str(d / "plan-moved.json"))
    ok(rc == 1 and "COR-002" in out + err, "a recorded wave the plan no longer says is refused (exit 1)")
    gap = json.loads((d / "plan.json").read_text())
    gap["nodes"] = [n for n in gap["nodes"] if n["id"] != "B-1"]
    (d / "plan-gap.json").write_text(json.dumps(gap))
    rc, out, err = run("assign", "--inventory", str(inv), "--modules", str(d / "modules.json"),
                       "--plan", str(d / "plan-gap.json"))
    ok(rc == 1 and "DOC-001" in out + err, "assign exits 1 on an open item no node closes")

    # --- round-1 fixes: one predicate, names unknown ids, title length
    short_title = json.loads(inv.read_text())
    short_title["items"][0]["title"] = "ab"
    (d / "short.json").write_text(json.dumps(short_title))
    rc, _, err = run("validate", "--inventory", str(d / "short.json"))
    ok(rc == 2 and "title" in err, "a title under 3 characters is refused, as the schema says")
    ghost_mod = json.loads((d / "modules.json").read_text())
    ghost_mod["A-core"].append("COR-404")
    (d / "modules-ghost.json").write_text(json.dumps(ghost_mod))
    rc, out, err = run("validate", "--inventory", str(inv), "--modules", str(d / "modules-ghost.json"))
    ok(rc == 1 and "COR-404" in err, "an id the module table names and the inventory lacks is named")
    ghost_plan = json.loads((d / "plan.json").read_text())
    ghost_plan["nodes"][0]["closes"].append("DOC-404")
    (d / "plan-ghost.json").write_text(json.dumps(ghost_plan))
    rc, out, err = run("validate", "--inventory", str(inv), "--plan", str(d / "plan-ghost.json"))
    ok(rc == 1 and "DOC-404" in err, "an id a node closes and the inventory lacks is named")
    escaped = json.loads(inv.read_text())
    for x in escaped["items"]:
        if x["id"] == "DOC-001":
            x.pop("node"); x["wave"] = None; x["release"] = "program"
    (d / "escaped.json").write_text(json.dumps(escaped))
    rc, out, err = run("validate", "--inventory", str(d / "escaped.json"), "--plan", str(d / "plan-gap.json"))
    ok(rc == 1 and "DOC-001" in err,
       "an open item is not excused by release: program — only status: carried is, in validate as in assign")

    hand = json.loads(inv.read_text())
    for x in hand["items"]:
        if x["id"] == "PLN-002":
            x["release"] = "this"
    (d / "hand.json").write_text(json.dumps(hand))
    rc, out, err = run("validate", "--inventory", str(d / "hand.json"), "--plan", str(d / "plan.json"))
    ok(rc == 1 and "PLN-002" in err and "carried" in err,
       "a carried item whose release was hand-set to this is refused: carried means program")

    # --- sync-graph: through graph.py wave, and graph.py validate agrees
    g = {"goal": "a goal", "requirements": ["REQ-001"], "edges": [
            {"from": "N-001", "to": "N-002", "payload": "the core fix"}],
         "nodes": [
            {"id": "N-001", "title": "t", "owner": "implementer", "status": "pending", "blocked_by": [],
             "serves": "REQ-001", "check": "npm test"},
            {"id": "N-002", "title": "t", "owner": "implementer", "status": "pending", "blocked_by": ["N-001"],
             "serves": "REQ-001", "check": "npm test"},
            {"id": "N-003", "title": "t", "owner": "implementer", "status": "pending", "blocked_by": [],
             "serves": "REQ-001", "check": "npm test"}]}
    gp = d / "graph.json"
    gp.write_text(json.dumps(g))
    rc, out, err = run("sync-graph", "--plan", str(d / "plan.json"), "--graph", str(gp),
                       "--why", "wave plan of the fixture")
    ok(rc == 1 and "N-004" in out + err and json.loads(gp.read_text()) == g,
       f"sync-graph names absent nodes and writes nothing by default ({rc} {out!r} {err!r})")
    rc, out, err = run("sync-graph", "--plan", str(d / "plan.json"), "--graph", str(gp),
                       "--why", "explicit cross-graph plan", "--only-present")
    ok(rc == 0, "explicit only-present permits the partial graph projection")
    waves = {n["id"]: n.get("wave") for n in json.loads(gp.read_text())["nodes"]}
    ok(waves == {"N-001": 1, "N-002": 2, "N-003": 1}, f"sync-graph wrote every wave it could ({waves})")
    revs = json.loads(gp.read_text()).get("revisions") or []
    ok(len(revs) == 3 and all(r.get("verb") == "wave" for r in revs), "each move is a graph.py revision")
    r = subprocess.run([sys.executable, str(GRAPH), "validate", "--graph", str(gp)], capture_output=True, text=True)
    ok(r.returncode == 0, f"graph.py validate agrees after sync-graph ({r.stdout} {r.stderr})")
    rc, out, err = run("sync-graph", "--plan", str(d / "plan.json"), "--graph", str(gp), "--why", "again",
                       "--only-present")
    ok(rc == 0 and "0 moved" in out, f"a second sync moves nothing ({rc} {out!r})")
    back = json.loads((d / "plan.json").read_text())
    back["nodes"][1]["wave"] = 1
    back["nodes"][0]["wave"] = 2
    (d / "plan-back.json").write_text(json.dumps(back))
    before = gp.read_bytes()
    rc, out, err = run("sync-graph", "--plan", str(d / "plan-back.json"), "--graph", str(gp),
                       "--why", "a re-cut graph.py refuses", "--only-present")
    ok(rc == 1 and "N-001" in err, f"an order-breaking move is refused through graph.py ({rc} {err!r})")
    ok(gp.read_bytes() == before, "a refused sync writes nothing: every move is tried on a copy first")
    r = subprocess.run([sys.executable, str(GRAPH), "validate", "--graph", str(gp)], capture_output=True, text=True)
    ok(r.returncode == 0, "graph.py validate still agrees after a refused sync")

    # --- a re-cut that moves a whole chain up: no single step may be judged alone
    chain = {"goal": "a goal", "requirements": ["REQ-001"],
             "edges": [{"from": "N-001", "to": "N-002", "payload": "x"}],
             "nodes": [{"id": "N-001", "title": "t", "owner": "implementer", "status": "pending",
                        "blocked_by": [], "serves": "REQ-001", "check": "npm test", "wave": 1},
                       {"id": "N-002", "title": "t", "owner": "implementer", "status": "pending",
                        "blocked_by": ["N-001"], "serves": "REQ-001", "check": "npm test", "wave": 2}]}
    cp = d / "chain.json"
    cp.write_text(json.dumps(chain))
    (d / "plan-chain.json").write_text(json.dumps({"nodes": [{"id": "N-001", "wave": 3}, {"id": "N-002", "wave": 4}]}))
    rc, out, err = run("sync-graph", "--plan", str(d / "plan-chain.json"), "--graph", str(cp), "--why", "re-cut")
    ok(rc == 0, f"A(w1)->B(w2) moved to A:3, B:4 is one valid re-cut, exit 0 ({rc} {out!r} {err!r})")
    got_chain = {n["id"]: n["wave"] for n in json.loads(cp.read_text())["nodes"]}
    ok(got_chain == {"N-001": 3, "N-002": 4}, f"both moves land ({got_chain})")

    # --- the hand rules and inventory/1 give one verdict on the same items
    try:
        import jsonschema as _js
    except ImportError:
        _js = None
    if _js:
        sys.path.insert(0, str(SKILL / "scripts"))
        import waves as W  # noqa: E402
        sch_inv = json.loads((SKILL / "templates" / "inventory.schema.json").read_text())
        good = item("OK-001")
        cases_ = [good, item("BAD-1", title="ab"), item("BAD-2", severity="urgent"),
                  item("BAD-3", kind="Bug"), item("BAD-4", evidence=""), item("BAD-5", status="done"),
                  item("BAD-6", wave=0), item("BAD-7", release="next"), dict(item("BAD-8"), extra=1),
                  item("BAD-9", node="A-1"), item("BAD-10", needs_operator="yes"), item("9BAD"),
                  item("OK-002", triage="blocking", test="B3", round=2, base_repro="no"),
                  item("OK-003", triage="deferred", blast=3, rung="I4"), item("OK-004", triage="noise"),
                  item("BAD-11", triage="urgent"), item("BAD-12", triage="blocking", round=1),
                  item("BAD-13", triage="blocking", test="B5", round=1),
                  item("BAD-14", triage="blocking", test="B1"), item("BAD-15", triage="deferred", test="B2"),
                  item("BAD-16", test="B1", round=1), item("BAD-17", triage="noise", round=0),
                  item("BAD-18", base_repro="maybe"), item("BAD-19", blast=4), item("BAD-20", rung="I6"),
                  item("BAD-21", triage="blocking", test="B3", round=1, base_repro="yes"),
                  item("OK-005", triage="blocking", test="B1", round=1, base_repro="yes")]
        for it in cases_:
            hand = bool(W.item_errors(it))
            schema_says = bool(list(_js.Draft202012Validator(sch_inv).iter_errors(
                {"schema": "inventory/1", "items": [it]})))
            ok(hand == schema_says, f"{it['id']}: item_errors says {hand}, inventory/1 says {schema_says}")

    # --- sync-graph carries each plan node's risk onto the graph, so `close` enforces it
    rk = {"goal": "a goal", "requirements": ["REQ-001"], "edges": [],
          "nodes": [{"id": "N-001", "title": "t", "owner": "implementer", "status": "pending",
                     "blocked_by": [], "serves": "REQ-001", "check": "npm test"}]}
    rp = d / "risk-graph.json"
    rp.write_text(json.dumps(rk))
    (d / "plan-risk.json").write_text(json.dumps({"nodes": [{"id": "N-001", "wave": 1, "risk": "R3"}]}))
    rc, out, err = run("sync-graph", "--plan", str(d / "plan-risk.json"), "--graph", str(rp), "--why", "plan")
    gn = json.loads(rp.read_text())
    ok(rc == 0 and gn["nodes"][0].get("risk") == "R3"
       and any(r.get("verb") == "risk" and r.get("node") == "N-001" for r in gn.get("revisions", [])),
       f"sync-graph writes the plan's risk onto the graph node, with a revision ({rc} {err!r})")
    tdir = d / "risk-tiers"
    tdir.mkdir()
    tiers = []
    for t in ("unit", "seam", "product"):
        tp = tdir / f"{t}.json"
        tp.write_text(json.dumps({"node": "N-001", "tier": t, "verdict": "pass", "scope": ["read x:1"],
                                  "confirms": ["holds"], "findings": [], "evidence": ["ran it"],
                                  "not_examined": []}))
        tiers += ["--tier", str(tp)]
    subprocess.run([sys.executable, str(GRAPH), "certify", "--node", "N-001", *tiers, "--graph", str(rp)],
                   capture_output=True, text=True, cwd=ROOT)
    r = subprocess.run([sys.executable, str(GRAPH), "close", "--verdict", str(d / "verdict-N-001.json"),
                        "--graph", str(rp)], capture_output=True, text=True, cwd=ROOT)
    ok(r.returncode != 0 and "1 of 2" in r.stdout + r.stderr,
       f"the synced R3 node is refused by close after one round ({r.stdout + r.stderr!r})")
    (d / "plan-lower.json").write_text(json.dumps({"nodes": [{"id": "N-001", "wave": 1, "risk": "R1"}]}))
    before_lower = rp.read_bytes()
    rc, out, err = run("sync-graph", "--plan", str(d / "plan-lower.json"), "--graph", str(rp), "--why", "re-cut")
    ok(rc == 1 and "lower" in err and rp.read_bytes() == before_lower,
       f"lowering a node's risk is refused without --lower-why, nothing written ({rc} {err!r})")
    rc, out, err = run("sync-graph", "--plan", str(d / "plan-lower.json"), "--graph", str(rp), "--why", "re-cut",
                       "--lower-why", "the money path moved to another node")
    gn = json.loads(rp.read_text())
    ok(rc == 0 and gn["nodes"][0]["risk"] == "R1"
       and any(r.get("verb") == "risk" and "money path" in r.get("why", "") for r in gn["revisions"]),
       f"with --lower-why the lowering is written and its reason recorded ({rc} {err!r})")

    # --- an unknown risk value is refused, not skipped with exit 0
    for bad in ("r1", None, "high"):
        (d / "plan-badrisk.json").write_text(json.dumps({"nodes": [{"id": "N-001", "wave": 1, "risk": bad}]}))
        before_bad = rp.read_bytes()
        rc, out, err = run("sync-graph", "--plan", str(d / "plan-badrisk.json"), "--graph", str(rp), "--why", "x")
        ok(rc == 2 and "risk" in err and rp.read_bytes() == before_bad,
           f"a plan risk of {bad!r} is refused (exit 2), nothing written ({rc} {err!r})")

    # --- templates and doctrine
    tpl = SKILL / "templates"
    for name in ("inventory.schema.json", "backlog-sources.schema.json", "canvas.md", "questions.md", "dossier.md"):
        ok((tpl / name).is_file(), f"templates/{name} ships")
        ok(name in (tpl / "README.md").read_text(), f"templates/README.md lists {name}")
    for name in ("inventory.schema.json", "backlog-sources.schema.json"):
        json.loads((tpl / name).read_text())
    waves_md = (SKILL / "references" / "waves.md").read_text()
    ok("templates/inventory.schema.json" in waves_md and "| `release` |" not in waves_md,
       "waves.md links the inventory schema instead of carrying a field table")
    ok("contract is owned by" not in waves_md and "templates/backlog-sources.schema.json" in waves_md,
       "waves.md gives public readers the manifest's shape, not a private owner")
    ok("scripts/waves.py" in waves_md, "waves.md names the script")
    dossier = (tpl / "dossier.md").read_text()
    ok("risk class" in dossier and "per node" in dossier.lower(), "the dossier template puts the risk class on each node")
    try:
        import jsonschema  # optional: the full conformance pass, where installed
    except ImportError:
        jsonschema = None
    if jsonschema:
        sch = json.loads((tpl / "inventory.schema.json").read_text())
        jsonschema.validate(json.loads(inv.read_text()), sch)
        bs = json.loads((tpl / "backlog-sources.schema.json").read_text())
        for ex in bs["examples"]:
            jsonschema.validate(ex, bs)
        bad_bs = {"schema": 1, "repository": "https://github.com/a/b",
                  "sources": [{"path": "docs/B.md", "goal": "reliable-work", "format": "table",
                               "idColumn": "id", "titleColumn": "t"}]}
        try:
            jsonschema.validate(bad_bs, bs)
            ok(False, "a table with neither statusColumn nor defaultStatus is refused by the schema")
        except jsonschema.ValidationError:
            ok(True, "a table with neither statusColumn nor defaultStatus is refused by the schema")
        for bad_path in ("../x.md", ".hidden/x.md", "/abs.md", "a//b.md"):
            src = {"path": bad_path, "goal": "shared-context", "kind": "context"}
            try:
                jsonschema.validate({"schema": 1, "repository": "https://github.com/a/b", "sources": [src]}, bs)
                ok(False, f"backlog-sources refuses the path {bad_path!r}")
            except jsonschema.ValidationError:
                ok(True, f"backlog-sources refuses the path {bad_path!r}")
    else:
        print("note: jsonschema not installed — the schema conformance pass was not run")
    conservative_plan_controls()
    finish_cases()
    cycle_guard_cases()
    print(f"PASS: waves.py — {CASES} cases")


if __name__ == "__main__":
    main()
