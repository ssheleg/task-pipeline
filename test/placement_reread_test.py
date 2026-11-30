#!/usr/bin/env python3
"""placement_reread.py: the placement re-read at every stage entry (row G-19, statements
V-G5.3 and V-G5.5). A run with no order enters as before; an improvement order's drift
fixture is refused and returned to the designer; three returns give exactly one signal to
the CEO and none to the owner. Every refusal is planted. Standard library only.

The checker is the placement tool's command line (fabric-workspace G-17). This suite runs a
stand-in of its contract (`test/fixtures/placement/checker_stub.py`) always, and the real one
too when TASK_PIPELINE_PLACEMENT_CHECKER names it; otherwise it prints that it did not."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[1]
SK = ROOT / "plugins/task-pipeline/skills/task-pipeline"
PR = SK / "scripts/placement_reread.py"
STUB = ROOT / "test/fixtures/placement/checker_stub.py"
count, failures = 0, []
ORDER = "ord-fixture-1"
LEDGER_HEAD = "# Run ledger\n\nRun: `fixture run` · started `2026-11-28` · module map: `none`\n\n## Log\n\n"


def ok(cond, msg):
    global count
    count += 1
    if not cond:
        failures.append(msg)
        print("FAIL  " + msg)


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def placement(stores=("tasks-table",), paths=("src/**", "docs/**"), state="placed", version=1):
    return {
        "format": "placement/1", "placementId": "pl-fixture-1", "version": version,
        "orderRef": {"orderId": ORDER}, "side": "personal", "at": "2026-11-28T20:00:00Z",
        "writtenBy": {"session": "fixture", "model": "fixture"},
        "where": {"repos": ["example/fixture"], "paths": list(paths),
                  "stores": [{"id": s, "kind": "table", "writer": "fixture-writer"} for s in stores],
                  "cycle": {"na": "fixture"}, "surfaces": {"na": "fixture"}},
        "level": "product", "interactions": [], "expected": {"na": "fixture"},
        "fallback": {"na": "fixture"}, "healing": {"na": "fixture"}, "loops": {"na": "fixture"},
        "memory": {"entry": [], "writes": []}, "conflicts": [], "consult": {"na": "fixture"},
        "rereads": [], "state": state,
    }


def project(tmp, *, order_line=True, klass="improvement", place=None, stores_written=(), writer="fixture-writer",
            system_paths=None):
    root = pathlib.Path(tmp) / "proj"
    (root / ".task-pipeline").mkdir(parents=True)
    (root / "src").mkdir()
    (root / "src/app.py").write_text("print(1)\n")
    git(root, "init", "-q")
    git(root, "config", "user.email", "fixture@example.invalid")
    git(root, "config", "user.name", "fixture")
    git(root, "remote", "add", "origin", "https://github.com/example/fixture.git")
    (root / ".gitignore").write_text(".task-pipeline/\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    (root / ".task-pipeline/run.md").write_text(LEDGER_HEAD)
    if place is not None:
        (root / "docs/placements").mkdir(parents=True)
        (root / f"docs/placements/{ORDER}.json").write_text(json.dumps(place, indent=2))
    if stores_written:
        evidence = {"stores": [{"id": s, "kind": "table", "writer": writer} for s in stores_written],
                    "storeMap": [{"id": s, "kind": "table", "writer": writer, "side": "personal"}
                                 for s in stores_written]}
        (root / ".task-pipeline/placement-change.json").write_text(json.dumps(evidence))
    if system_paths is not None:
        (root / "docs/placements").mkdir(parents=True, exist_ok=True)
        (root / "docs/placements/system-paths.txt").write_text("# system paths\n" + "\n".join(system_paths) + "\n")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "system paths")
    if order_line:
        r = run(root, "declare", "--order", ORDER, "--class", klass)
        ok(r[0] == 0, f"declare writes the order line ({r})")
    return root


def run(root, *args, checker=STUB, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k != "TASK_PIPELINE_PLACEMENT_CHECKER"}
    if checker is not None:
        env["TASK_PIPELINE_PLACEMENT_CHECKER"] = str(checker)
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, str(PR), *map(str, args), "--ledger", str(root / ".task-pipeline/run.md")],
                       capture_output=True, text=True, env=env, cwd=str(root))
    try:
        out = json.loads(r.stdout) if r.stdout.strip() else {}
    except ValueError:
        out = {"raw": r.stdout}
    return r.returncode, out, r.stderr


def ledger(root):
    return (root / ".task-pipeline/run.md").read_text()


def rereads(root):
    return json.loads((root / f"docs/placements/{ORDER}.json").read_text())["rereads"]


def suite(checker, label):
    # 1. Enters today: a run with no order line is untouched, and no line is written.
    with tempfile.TemporaryDirectory() as t:
        root = project(t, order_line=False)
        before = ledger(root)
        code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ok(code == 0 and out.get("entered") is True and out.get("verdict") == "not-applicable",
           f"[{label}] a run with no order enters as before ({code} {out} {err})")
        ok(ledger(root) == before, f"[{label}] a run with no order writes nothing to the ledger")

    # 2. The drift fixture (V-G5.3): the change writes a store absent from where.stores.
    with tempfile.TemporaryDirectory() as t:
        root = project(t, place=placement(stores=("tasks-table",)), stores_written=("tasks-table", "audit-journal"))
        code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ok(code == 1 and out.get("entered") is False, f"[{label}] the drift fixture is refused at stage entry ({code} {out} {err})")
        ref = out.get("refusal") or {}
        ok(ref.get("code") == "placement-drift" and ref.get("part") == "where.stores" and ref.get("found") == "audit-journal",
           f"[{label}] the refusal is typed placement-drift where.stores ({ref})")
        ret = out.get("return") or {}
        ok(ret.get("to") == "designer" and ret.get("orderId") == ORDER and ret.get("stage") == "spec"
           and ret.get("returns") == 1, f"[{label}] the refusal returns the task to the designer ({ret})")
        ok(out.get("signal") is None, f"[{label}] one return signals nobody")
        rr = rereads(root)
        ok(len(rr) == 1 and rr[0]["verdict"] == "returned" and rr[0]["stage"] == "spec",
           f"[{label}] the placement's rereads holds the returned entry ({rr})")
        ok("reread: spec - returned - placement-drift where.stores" in ledger(root),
           f"[{label}] the ledger carries the returned reread line")

    # 3. One reread line per stage entered, on a fitting change; paths from the build stage on.
    with tempfile.TemporaryDirectory() as t:
        root = project(t, place=placement(stores=("tasks-table",), paths=("src/**",)), stores_written=("tasks-table",))
        git(root, "add", "-A")
        git(root, "commit", "-qm", "placement")
        (root / "README.md").write_text("outside the placement's paths\n")
        for stage in ("brainstorm", "spec", "plan"):
            code, out, err = run(root, "enter", "--stage", stage, checker=checker)
            ok(code == 0 and out.get("verdict") == "fits", f"[{label}] {stage} enters on a fitting change ({code} {out} {err})")
            ok(("handoffTier" in out) == (stage == "spec"),
               f"[{label}] the handoff tier is named at spec only, among these ({stage}: {out.get('handoffTier')})")
            ok(out.get("newestVersionFrom") == "placement file", f"[{label}] the version's source is disclosed ({out})")
        ok([r["stage"] for r in rereads(root)] == ["brainstorm", "spec", "plan"],
           f"[{label}] rereads holds one line per stage entered ({rereads(root)})")
        code, out, err = run(root, "enter", "--stage", "dev", checker=checker)
        ok(code == 1 and (out.get("refusal") or {}).get("part") == "where.paths"
           and (out.get("refusal") or {}).get("found") == "README.md",
           f"[{label}] from the build stage on, a path outside where.paths is drift ({code} {out} {err})")
        (root / "README.md").unlink()
        (root / "src/app.py").write_text("print(2)\n")
        code, out, err = run(root, "enter", "--stage", "dev", checker=checker)
        ok(code == 0, f"[{label}] a change inside where.paths enters the build stage ({code} {out} {err})")
        ok(len(rereads(root)) == 5, f"[{label}] five stage entries, five rereads ({len(rereads(root))})")
        code, out, err = run(root, "enter", "--stage", "acceptance", checker=checker)
        ok(code == 0 and (out.get("handoffTier") or {}).get("required") is True,
           f"[{label}] the acceptance entry names the handoff tier ({code} {out} {err})")

    # 3b. Rule 1: a newer version in the order's ledger (the evidence) is drift on part version.
    with tempfile.TemporaryDirectory() as t2:
        root = project(t2, place=placement(stores=("tasks-table",)), stores_written=("tasks-table",))
        ev = root / ".task-pipeline/placement-change.json"
        doc = json.loads(ev.read_text())
        doc["newestVersion"] = 2
        ev.write_text(json.dumps(doc))
        code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ok(code == 1 and (out.get("refusal") or {}).get("part") == "version",
           f"[{label}] a placement older than the ledger's newest version is drift ({code} {out} {err})")

    # 3c. A second writer on a listed store is a structure break, returned like drift.
    with tempfile.TemporaryDirectory() as t3:
        root = project(t3, place=placement(stores=("tasks-table",)), stores_written=("tasks-table",), writer="other-writer")
        code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ok(code == 1 and (out.get("refusal") or {}).get("code") == "structure-break"
           and (out.get("refusal") or {}).get("kind") == "second-writer" and (out.get("return") or {}).get("to") == "designer",
           f"[{label}] a second writer is structure-break, returned to the designer ({code} {out} {err})")

    # 4. Three returns of one order (V-G5.5): exactly one signal to the CEO, none to the owner.
    with tempfile.TemporaryDirectory() as t:
        root = project(t, place=placement(stores=("tasks-table",)), stores_written=("audit-journal",))
        signals = []
        for stage in ("brainstorm", "spec", "plan", "spec"):
            code, out, err = run(root, "enter", "--stage", stage, checker=checker)
            ok(code == 1, f"[{label}] return at {stage} refuses ({code} {err})")
            if out.get("signal"):
                signals.append(out["signal"])
        ok(len(signals) == 1, f"[{label}] four returns give exactly one signal ({signals})")
        sig = signals[0] if signals else {}
        ok(sig.get("to") == "ceo" and sig.get("orderId") == ORDER and sig.get("returns") == 3,
           f"[{label}] the signal goes to the CEO at the third return ({sig})")
        text = ledger(root)
        ok(text.count("event: placement - signalled ceo") == 1, f"[{label}] the ledger records one signal")
        ok("owner" not in json.dumps(signals).lower() and "communicator" not in json.dumps(signals).lower(),
           f"[{label}] no signal is addressed to the owner")

    # 5. The door: an improvement with no placement is placement-missing, a wait, not a return.
    with tempfile.TemporaryDirectory() as t:
        root = project(t, place=None)
        for _ in range(3):
            code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ref = out.get("refusal") or {}
        ok(code == 1 and ref.get("code") == "placement-missing" and ref.get("orderId") == ORDER,
           f"[{label}] no placement refuses placement-missing ({code} {out} {err})")
        ok(out.get("wait") == "placement" and out.get("signal") is None and out.get("returns") == 0,
           f"[{label}] placement-missing is the declared wait, never counted as a return ({out})")

    # 6. Intake is before the door; an errand is not placed.
    with tempfile.TemporaryDirectory() as t:
        root = project(t, place=None)
        code, out, _ = run(root, "enter", "--stage", "intake", checker=checker)
        ok(code == 0 and out.get("verdict") == "not-applicable", f"[{label}] intake enters before the door ({code} {out})")
    with tempfile.TemporaryDirectory() as t:
        root = project(t, klass="errand", place=None)
        code, out, _ = run(root, "enter", "--stage", "dev", checker=checker)
        ok(code == 0 and out.get("verdict") == "not-applicable" and out.get("systemPaths") == "undeclared",
           f"[{label}] an errand touching nothing enters without a placement ({code} {out})")

    # 6b. An errand whose work touches a system path is returned for a placement (section 12).
    with tempfile.TemporaryDirectory() as t:
        root = project(t, klass="errand", place=None, stores_written=("tasks-table",))
        code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ref = out.get("refusal") or {}
        ok(code == 1 and ref.get("code") == "placement-missing" and ref.get("reason") == "errand-touches-system"
           and (out.get("return") or {}).get("to") == "designer" and out.get("returns") == 1,
           f"[{label}] an errand writing a store is returned for a placement ({code} {out} {err})")
    with tempfile.TemporaryDirectory() as t:
        root = project(t, klass="errand", place=None, system_paths=["src/agents/**"])
        (root / "docs/notes.md").write_text("an errand's note\n")
        code, out, err = run(root, "enter", "--stage", "dev", checker=checker)
        ok(code == 0 and out.get("systemPaths") == "declared", f"[{label}] an errand outside the system paths enters ({code} {out} {err})")
        (root / "src/agents").mkdir()
        (root / "src/agents/router.py").write_text("x = 1\n")
        code, out, err = run(root, "enter", "--stage", "spec", checker=checker)
        ok(code == 0, f"[{label}] before the build stage, paths are not compared for an errand either ({code} {out})")
        code, out, err = run(root, "enter", "--stage", "dev", checker=checker)
        ok(code == 1 and "src/agents/router.py" in (out.get("refusal") or {}).get("found", []),
           f"[{label}] from the build stage on, an errand touching a system path is returned ({code} {out} {err})")
        run(root, "declare", "--order", ORDER, "--class", "improvement")
        code, out, _ = run(root, "enter", "--stage", "dev", checker=checker)
        ok(code == 1 and (out.get("refusal") or {}).get("code") == "placement-missing" and out.get("wait") == "placement",
           f"[{label}] re-declared an improvement, the order waits for its placement ({code} {out})")


suite(STUB, "stand-in")
real = os.environ.get("TASK_PIPELINE_PLACEMENT_CHECKER")
if real and pathlib.Path(real).is_file():
    suite(pathlib.Path(real), "G-17 checker")
    real_note = "real checker run"
else:
    real_note = "real checker not run: TASK_PIPELINE_PLACEMENT_CHECKER unset"

# 7. No checker on an improvement order: fails closed, typed, not a return.
with tempfile.TemporaryDirectory() as t:
    root = project(t, place=placement(), stores_written=("tasks-table",))
    code, out, err = run(root, "enter", "--stage", "spec", checker=None, env_extra={"HOME": t})
    ok(code == 1 and (out.get("refusal") or {}).get("code") == "checker-unavailable" and out.get("returns") == 0,
       f"no checker refuses checker-unavailable and counts no return ({code} {out} {err})")

# 8. Invalid input is exit 2, never a verdict.
with tempfile.TemporaryDirectory() as t:
    root = project(t, order_line=False)
    code, _, _ = run(root, "declare", "--order", "", "--class", "improvement")
    ok(code == 2, f"an empty order id is invalid input ({code})")
    code, _, _ = run(root, "enter", "--stage", "no-such-stage")
    ok(code == 2, f"an unknown stage is invalid input ({code})")

# 9. A ledger an older version wrote with the spaced em dash still reads: its order line
#    declares the order, its returned lines count, its signal line keeps the signal single.
D = " \u2014 "
with tempfile.TemporaryDirectory() as t:
    root = project(t, order_line=False, place=placement(stores=("tasks-table",)), stores_written=("audit-journal",))
    old = ["order: %s%sclass improvement%splacement docs/placements/%s.json%sbase 4826d54%s2026-11-28T20:00Z"
           % (ORDER, D, D, ORDER, D, D)]
    old += ["reread: %s%sreturned%splacement-drift where.stores%sorder %s%s2026-11-28T20:0%dZ"
            % (s, D, D, D, ORDER, D, i) for i, s in enumerate(("brainstorm", "spec"), 1)]
    (root / ".task-pipeline/run.md").write_text(LEDGER_HEAD + "\n".join(old) + "\n")
    code, out, err = run(root, "enter", "--stage", "plan", checker=STUB)
    sig = out.get("signal") or {}
    ok(code == 1 and out.get("returns") == 3 and sig.get("to") == "ceo",
       f"an em dash ledger: its order and two returns read, the third return signals ({code} {out} {err})")
    code, out, err = run(root, "enter", "--stage", "spec", checker=STUB)
    ok(code == 1 and out.get("returns") == 4 and out.get("signal") is None,
       f"an em dash ledger: a fourth return signals nobody ({code} {out} {err})")
with tempfile.TemporaryDirectory() as t:
    root = project(t, order_line=False, place=placement(stores=("tasks-table",)), stores_written=("audit-journal",))
    old = ["order: %s%sclass improvement%splacement docs/placements/%s.json%sbase 4826d54%s2026-11-28T20:00Z"
           % (ORDER, D, D, ORDER, D, D)]
    old += ["reread: spec%sreturned%splacement-drift where.stores%sorder %s%s2026-11-28T20:0%dZ"
            % (D, D, D, ORDER, D, i) for i in (1, 2, 3)]
    old += ["event: placement%ssignalled ceo%sorder %s%sreturns 3%s2026-11-28T20:04Z" % (D, D, ORDER, D, D)]
    (root / ".task-pipeline/run.md").write_text(LEDGER_HEAD + "\n".join(old) + "\n")
    code, out, err = run(root, "enter", "--stage", "plan", checker=STUB)
    ok(code == 1 and out.get("returns") == 4 and out.get("signal") is None,
       f"an em dash signal line keeps the signal single ({code} {out} {err})")
    ok("\u2014" not in ledger(root).splitlines()[-1], "new lines are written with the spaced hyphen")

if failures:
    print("FAIL: %d of %d placement re-read checks" % (len(failures), count))
    sys.exit(1)
print("PASS: placement re-read at stage entry: %d cases (%s)" % (count, real_note))
