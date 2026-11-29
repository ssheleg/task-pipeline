#!/usr/bin/env python3
"""model_policy.py: the model each step really ran on, and the spec-only tier kept in its lane.

Runs the real script as a process over fixture transcripts and API answers in a temporary tree.
No network, no read of the host's transcripts: every path is passed in, and the host's models.json
is replaced by $TASK_PIPELINE_MODELS. Every tree goes at exit.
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
SCRIPT = ROOT / "plugins" / "task-pipeline" / "skills" / "task-pipeline" / "scripts" / "model_policy.py"
TMP = pathlib.Path(tempfile.mkdtemp(prefix="model-policy-test-"))
atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))
CASES = []


def case(name):
    def wrap(fn):
        CASES.append((name, fn))
        return fn
    return wrap


def run(*args, env=None, ledger=None):
    e = dict(os.environ, TASK_PIPELINE_MODELS=str(TMP / "absent.json"), CLAUDE_CODE_SESSION_ID="")
    e.update(env or {})
    argv = [sys.executable, str(SCRIPT)] + list(args)
    r = subprocess.run(argv, capture_output=True, text=True, env=e, cwd=TMP)
    return r.returncode, r.stdout, r.stderr


def fresh(name):
    d = TMP / name
    d.mkdir()
    return d


def transcript(d, *models, name="agent.jsonl"):
    p = d / name
    rows = [{"type": "user", "message": {"role": "user", "content": "go"}}]
    rows += [{"type": "assistant", "message": {"model": m, "content": []}} for m in models]
    rows.append({"type": "assistant", "message": {"model": "<synthetic>", "content": []}})
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
    return p


@case("record reads the model from a subagent transcript, skipping synthetic rows")
def _():
    d = fresh("t1")
    L = d / "run.md"
    code, out, err = run("record", "--step", "meanings", "--role", "spec",
                         "--from-transcript", str(transcript(d, "claude-fable-5-2", "claude-fable-5-2")),
                         "--ledger", str(L))
    assert code == 0, err
    line = L.read_text().strip()
    assert "step=meanings role=spec model=claude-fable-5-2 source=transcript" in line, line


@case("record reads served_by from an API answer before model")
def _():
    d = fresh("t2")
    meta = d / "m.json"
    meta.write_text(json.dumps({"model": "anthropic/claude-fable-5.2", "served_by": "anthropic/claude-fable-5.2-2026"}))
    code, out, err = run("record", "--step", "meanings", "--role", "spec", "--from-response", str(meta),
                         "--ledger", str(d / "run.md"))
    assert code == 0 and "model=anthropic/claude-fable-5.2-2026 source=api" in out, out + err


@case("record refuses an answer or transcript that names no model, writing nothing")
def _():
    d = fresh("t3")
    meta = d / "m.json"
    meta.write_text("{}")
    assert run("record", "--step", "x", "--role", "spec", "--from-response", str(meta),
               "--ledger", str(d / "run.md"))[0] == 2
    assert run("record", "--step", "x", "--role", "spec", "--from-transcript", str(transcript(d)),
               "--ledger", str(d / "run.md"))[0] == 2
    assert not (d / "run.md").exists()


@case("a mixed transcript records every model and the spec-only one is still caught")
def _():
    d = fresh("t4")
    L = d / "run.md"
    run("record", "--step", "build", "--role", "build", "--from-transcript",
        str(transcript(d, "claude-opus-5-5", "claude-fable-5-2")), "--ledger", str(L))
    assert "model=claude-opus-5-5+claude-fable-5-2" in L.read_text()
    code, out, err = run("check", "--ledger", str(L))
    assert code == 1 and "step build" in err, out + err


@case("check passes spec, spec-review, adjudicate and audit on the spec-only tier")
def _():
    d = fresh("t5")
    L = d / "run.md"
    for step, role in (("m", "spec"), ("r", "spec-review"), ("j", "adjudicate"), ("a", "audit")):
        run("record", "--step", step, "--role", role, "--model", "claude-fable-5-2", "--ledger", str(L))
    run("record", "--step", "build", "--role", "build", "--model", "claude-opus-5-5", "--ledger", str(L))
    code, out, err = run("check", "--ledger", str(L))
    assert code == 0, err
    assert "5 steps, 0 off-policy, 5 declared" in out, out


@case("check fails the main session on the spec-only tier, whatever the stage")
def _():
    d = fresh("t6")
    L = d / "run.md"
    L.write_text("")
    run("stage-entry", "--stage", "3", "--model", "claude-fable-5-2", "--ledger", str(L))
    code, out, err = run("check", "--ledger", str(L))
    assert code == 1 and "main session" in err, out + err


@case("a re-run under the same step name replaces the verdict; the ledger keeps both lines")
def _():
    d = fresh("t7")
    L = d / "run.md"
    run("record", "--step", "tests", "--role", "tests", "--model", "claude-fable-5-2", "--ledger", str(L))
    assert run("check", "--ledger", str(L))[0] == 1
    run("record", "--step", "tests", "--role", "tests", "--model", "claude-opus-5-5", "--ledger", str(L))
    assert run("check", "--ledger", str(L))[0] == 0
    assert L.read_text().count("step=tests") == 2


@case("no model line is unmeasured and says so; it is not a silent pass")
def _():
    d = fresh("t8")
    L = d / "run.md"
    L.write_text("stage: 1 docs PASS\n")
    code, out, err = run("check", "--ledger", str(L))
    assert code == 0 and "unmeasured" in err, out + err


@case("stage-entry warns at build when the main session sits on the spec-only tier, exit 0")
def _():
    d = fresh("t9")
    L = d / "run.md"
    L.write_text("")
    t = transcript(d, "claude-opus-5-5", "claude-fable-5-2", name="main.jsonl")
    code, out, err = run("stage-entry", "--stage", "5", "--transcript", str(t), "--ledger", str(L))
    assert code == 0 and "WARNING" in err and "claude-fable-5-2" in err, out + err
    assert "step=main@stage-5 role=main model=claude-fable-5-2 source=transcript" in L.read_text()


@case("stage-entry at build on the main tier is quiet; before build it never warns")
def _():
    d = fresh("t10")
    L = d / "run.md"
    code, out, err = run("stage-entry", "--stage", "5", "--model", "claude-opus-5-5", "--ledger", str(L))
    assert code == 0 and "WARNING" not in err and "claude-opus-5-5" in out, out + err
    code, out, err = run("stage-entry", "--stage", "4", "--model", "claude-fable-5-2", "--ledger", str(L))
    assert code == 0 and "WARNING" not in err, err


@case("stage-entry finds the main session's transcript by CLAUDE_CODE_SESSION_ID")
def _():
    d = fresh("t11")
    home = d / "home"
    proj = home / "projects" / "-tmp-x"
    proj.mkdir(parents=True)
    transcript(proj, "claude-fable-5-2", name="sid-123.jsonl")
    (d / "run.md").write_text("")
    code, out, err = run("stage-entry", "--stage", "6", "--ledger", str(d / "run.md"),
                         env={"CLAUDE_CODE_SESSION_ID": "sid-123", "CLAUDE_CONFIG_DIR": str(home)})
    assert code == 0 and "WARNING" in err, out + err


@case("stage-entry with no transcript found is unmeasured, not a guess")
def _():
    d = fresh("t12")
    code, out, err = run("stage-entry", "--stage", "5", "--ledger", str(d / "run.md"))
    assert code == 0 and "unmeasured" in err and not (d / "run.md").exists(), out + err


@case("the host configuration names the spec-only tier and the spec roles")
def _():
    d = fresh("t13")
    cfg = d / "models.json"
    cfg.write_text(json.dumps({"specOnly": ["thinker"], "specRoles": ["spec"]}))
    L = d / "run.md"
    run("record", "--step", "r", "--role", "spec-review", "--model", "acme-thinker-9", "--ledger", str(L),
        env={"TASK_PIPELINE_MODELS": str(cfg)})
    run("record", "--step", "b", "--role", "build", "--model", "claude-fable-5-2", "--ledger", str(L),
        env={"TASK_PIPELINE_MODELS": str(cfg)})
    code, out, err = run("check", "--ledger", str(L), env={"TASK_PIPELINE_MODELS": str(cfg)})
    assert code == 1 and "step r" in err and "step b" not in err, out + err


@case("an unreadable host configuration refuses by name")
def _():
    d = fresh("t14")
    cfg = d / "models.json"
    cfg.write_text("{")
    code, out, err = run("check", "--ledger", str(d / "run.md"), env={"TASK_PIPELINE_MODELS": str(cfg)})
    assert code != 0 and "unreadable" in err, out + err


@case("a step named like main but not the session is judged by its role")
def _():
    d = fresh("t15")
    L = d / "run.md"
    run("record", "--step", "maintenance-audit", "--role", "audit", "--model", "claude-fable-5-2",
        "--ledger", str(L))
    assert run("check", "--ledger", str(L))[0] == 0


@case("a hand-written model line without step= or model= fails by line number")
def _():
    d = fresh("t16")
    L = d / "run.md"
    L.write_text("model: claude-fable-5-2 (main session)\nmodel: role=build model=claude-fable-5-2\n")
    code, out, err = run("check", "--ledger", str(L))
    assert code == 1 and "run.md:1" in err and "run.md:2" in err, out + err


@case("roles are read without case: Spec is a spec role")
def _():
    d = fresh("t17")
    L = d / "run.md"
    L.write_text("model: step=s role=Spec model=claude-FABLE-5-2\n")
    assert run("check", "--ledger", str(L))[0] == 0


@case("malformed input never crashes: non-UTF-8 ledger, a JSON null line, a JSON list answer")
def _():
    d = fresh("t18")
    L = d / "run.md"
    L.write_bytes(b"model: step=b role=build model=claude-opus-5-5\n\xff\xfe\n")
    code, out, err = run("check", "--ledger", str(L))
    assert code == 0 and "Traceback" not in err, err
    t = d / "t.jsonl"
    t.write_text(json.dumps({"type": "assistant", "message": {"model": "claude-opus-5-5"}}) + "\nnull\n[1]\n")
    code, out, err = run("record", "--step", "b", "--role", "build", "--from-transcript", str(t), "--ledger", str(L))
    assert code == 0 and "Traceback" not in err, err
    r = d / "r.json"
    r.write_text("[1]")
    code, out, err = run("record", "--step", "b", "--role", "build", "--from-response", str(r), "--ledger", str(L))
    assert code == 2 and "Traceback" not in err, err


@case("stage-entry outside a run creates no ledger")
def _():
    d = fresh("t19")
    code, out, err = run("stage-entry", "--stage", "2", "--model", "claude-opus-5-5", "--ledger", str(d / "x" / "run.md"))
    assert code == 0 and not (d / "x").exists(), out + err


def main():
    failed = 0
    for name, fn in CASES:
        try:
            fn()
            print(f"  ok  {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}: {e}")
    if failed:
        print(f"\nFAIL: model_policy.py — {failed} of {len(CASES)} cases")
        return 1
    print(f"\nPASS: model_policy.py — {len(CASES)} cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
