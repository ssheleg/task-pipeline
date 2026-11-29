#!/usr/bin/env python3
"""cycle_guard.py: the cycle watcher's hard rules, one case per rule, run as processes.

Every case builds its own cycle folder (plan, journal, grants, alarms) in a temporary tree that goes
at exit. No network, no key, no read of the host's state. The alarm hook is a local python command
that writes what it received to a file, so the test sees exactly what a host would get.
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
GUARD = SKILL / "scripts" / "cycle_guard.py"
EXAMPLE = SKILL / "assets" / "cycle-route.example.json"

TMP = pathlib.Path(tempfile.mkdtemp(prefix="cycle-guard-test-"))
atexit.register(lambda: shutil.rmtree(TMP, ignore_errors=True))
CASES = 0


def ok(cond, what):
    global CASES
    CASES += 1
    if not cond:
        print("FAIL: " + what)
        sys.exit(1)


def plan(**over):
    p = {
        "schema": "cycle-route/1",
        "cycle": "test-cycle",
        "budget_usd": 10.0,
        "steps": [
            {"id": "spec", "role": "spec", "route": "tokens", "model": "strongest",
             "fallbacks": [], "budget_usd": 4.0},
            {"id": "build", "role": "build", "route": "subscription", "model": "main",
             "fallbacks": [{"route": "subscription", "model": "second"}], "budget_usd": 0},
            {"id": "judge", "role": "judge", "route": "subscription", "model": "other-family",
             "fallbacks": [], "budget_usd": 0},
            {"id": "verdict", "role": "verdict", "route": "tokens", "model": "strongest",
             "fallbacks": [], "budget_usd": 5.0},
        ],
    }
    p.update(over)
    return p


def cycle(name, p=None):
    d = TMP / name
    d.mkdir()
    f = d / "plan.json"
    f.write_text(json.dumps(p if p is not None else plan()), encoding="utf-8")
    return f


def run(planfile, *args, env_extra=None, raw=False):
    """Run one verb. check-step and record need --session, and a tokens check-step needs --usd;
    unless raw, a case that does not test those flags gets a neutral session and a zero estimate."""
    env = {k: v for k, v in os.environ.items() if k != "TASK_PIPELINE_CYCLE_ALARM"}
    env.update(env_extra or {})
    args = list(args)
    if not raw and args[0] in ("check-step", "record") and "--session" not in args:
        args += ["--session", "s-default"]
    if not raw and args[0] == "check-step" and "tokens" in args and "--usd" not in args:
        args += ["--usd", "0"]
    r = subprocess.run([sys.executable, str(GUARD), args[0], "--plan", str(planfile), *args[1:]],
                       capture_output=True, text=True, env=env, timeout=60)
    try:
        out = json.loads(r.stdout) if r.stdout.strip() else {}
    except ValueError:
        out = {"_raw": r.stdout}
    return r.returncode, out, r.stderr


def lines(path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def refused(code, out, reason, what):
    ok(code == 3, f"{what}: exit {code}, expected 3 ({out})")
    ok(out.get("verdict") == "refused", f"{what}: verdict {out.get('verdict')}")
    ok(out.get("reason") == reason, f"{what}: reason {out.get('reason')!r}, expected {reason!r}")


# --- the plan --------------------------------------------------------------------------------

f = cycle("plan-ok")
code, out, _ = run(f, "plan-check")
ok(code == 0 and out.get("verdict") == "valid", f"a good plan validates: {code} {out}")

code, out, _ = run(cycle("example", json.loads(EXAMPLE.read_text(encoding="utf-8"))), "plan-check")
ok(code == 0, f"the shipped example validates: {code} {out}")

bad = plan(schema="cycle-route/0")
code, out, _ = run(cycle("plan-schema", bad), "plan-check")
ok(code == 2 and any(p["reason"] == "plan_invalid" for p in out.get("problems", [])),
   f"a wrong schema is refused: {code} {out}")

dup = plan()
dup["steps"].append(dict(dup["steps"][0]))
code, out, _ = run(cycle("plan-dup", dup), "plan-check")
ok(code == 2 and "duplicate" in json.dumps(out), f"a duplicate step id is refused: {code} {out}")

tok = plan()
tok["steps"][1]["fallbacks"] = [{"route": "tokens", "model": "strongest"}]
code, out, _ = run(cycle("plan-token-fallback", tok), "plan-check")
ok(code == 2 and any(p["reason"] == "tokens_role_forbidden" for p in out.get("problems", [])),
   f"a token fallback on a build step is a plan problem: {code} {out}")

# --- rule: route not planned -----------------------------------------------------------------

f = cycle("not-planned")
code, out, _ = run(f, "check-step", "--step", "deploy", "--route", "subscription", "--model", "main")
refused(code, out, "route_not_planned", "a step the plan does not name")

# --- rule: tokens for a step whose role is not spec or verdict -------------------------------

p = plan()
p["steps"][2]["route"] = "tokens"
p["steps"][2]["budget_usd"] = 1.0
f = cycle("token-role", p)
code, out, _ = run(f, "check-step", "--step", "judge", "--route", "tokens", "--model", "other-family")
refused(code, out, "tokens_role_forbidden", "a judge planned on tokens")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main")
ok(code == 0, f"the other steps of that plan still run: {code} {out}")

# --- rule: fallback not listed ---------------------------------------------------------------

f = cycle("fallback")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "second")
ok(code == 0 and out.get("fallback") is True, f"a listed fallback is allowed and marked: {code} {out}")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "third")
refused(code, out, "fallback_not_allowed", "a fallback model the plan does not list")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "tokens", "--model", "main")
refused(code, out, "tokens_role_forbidden", "a build step moving to tokens")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "cheaper")
refused(code, out, "fallback_not_allowed", "the spec step on a model the plan does not name")

# --- rule: step budget -----------------------------------------------------------------------

f = cycle("step-budget")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "4.5")
refused(code, out, "step_budget_exceeded", "a call asking for more than its step's budget")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "3", "--session", "s-spec")
ok(code == 0 and out.get("grant"), f"a call within the step budget gets a grant: {code} {out}")
g = out["grant"]
code, out, _ = run(f, "claim", "--grant", g, "--session", "s-spec")
ok(code == 0, f"the grant is claimed: {code} {out}")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "4.6", "--grant", g, "--session", "s-spec", "--generation", "gen-1")
refused(code, out, "step_budget_exceeded", "a recorded cost over the step budget")
ok(any(x["event"] == "call" and x["cost_usd"] == 4.6 for x in lines(f.parent / "journal.jsonl")),
   "the overspent call is still journaled with its real cost")

f = cycle("step-budget-subscription")
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main",
                   "--usd", "0.5", "--session", "s-b")
refused(code, out, "step_budget_exceeded", "a subscription step that reports a paid cost")

# --- rule: cycle budget ----------------------------------------------------------------------

f = cycle("cycle-budget", plan(budget_usd=6.0))
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "4", "--session", "s1")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "s1")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "3.5", "--grant", g, "--session", "s1")
ok(code == 0, f"the spec's call within both budgets is recorded: {code} {out}")
code, out, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest",
                   "--usd", "3", "--session", "s2")
refused(code, out, "cycle_budget_exceeded", "a verdict that would pass the cycle's total")
code, out, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest",
                   "--usd", "2", "--session", "s2")
ok(code == 0, f"the same verdict within the remaining total is allowed: {code} {out}")

f = cycle("cycle-budget-spent", plan(budget_usd=3.0))
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--session", "s1")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "s1")
run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "3",
    "--grant", g, "--session", "s1")
code, out, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest",
                   "--session", "s2")
refused(code, out, "cycle_budget_exceeded", "a token call at 0 USD when the cycle has no headroom")

# --- rule: single-use token grant, and the token agent ends ----------------------------------

f = cycle("grant")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "1", "--session", "s-tok")
g = out["grant"]
code, out, _ = run(f, "claim", "--grant", g, "--session", "s-tok")
ok(code == 0, f"the first claim passes: {code} {out}")
code, out, _ = run(f, "claim", "--grant", g, "--session", "s-tok")
refused(code, out, "grant_spent", "a second claim with the same grant")
code, out, _ = run(f, "claim", "--grant", g, "--session", "s-other")
refused(code, out, "grant_spent", "the same grant claimed by another session")
code, out, _ = run(f, "claim", "--grant", "g-never-issued", "--session", "s-x")
refused(code, out, "grant_unknown", "a grant this cycle never issued")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main",
                   "--session", "s-tok")
refused(code, out, "token_agent_ended", "the token agent's session asking for the next step")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "0.9", "--grant", g, "--session", "s-tok", "--generation", "gen-a")
ok(code == 0, f"the token agent records its own call: {code} {out}")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "0.9", "--grant", g, "--session", "s-tok", "--generation", "gen-b")
refused(code, out, "grant_spent", "a second call recorded on one grant")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main",
                   "--session", "s-new")
ok(code == 0, f"the next step in a new session runs: {code} {out}")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--session", "s-again")
refused(code, out, "grant_spent", "a second paid call for a token step already spent")

f = cycle("grant-idempotent")
code, out1, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest")
code, out2, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest")
ok(out1.get("grant") and out1.get("grant") == out2.get("grant"),
   f"an unclaimed grant is handed back, not doubled: {out1} {out2}")

f = cycle("grant-mismatch")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--session", "s1")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "s1")
code, out, _ = run(f, "record", "--step", "verdict", "--route", "tokens", "--model", "strongest",
                   "--usd", "1", "--grant", g, "--session", "s1")
refused(code, out, "grant_step_mismatch", "a spec grant used for the verdict")

f = cycle("grant-missing")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "1", "--session", "s1")
refused(code, out, "grant_missing", "a token call recorded with no grant")

f = cycle("cost-unknown")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--session", "s1")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "s1")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--grant", g, "--session", "s1")
refused(code, out, "cost_unknown", "a token call recorded without its cost")
code, out, _ = run(f, "status")
ok(out.get("steps", {}).get("spec", {}).get("spent_usd") == 4.0,
   f"an unknown cost counts as the step's whole budget: {out}")

f = cycle("subscription-no-grant")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main")
ok(code == 0 and not out.get("grant"), f"a subscription step needs no grant: {code} {out}")

# --- rule: the journal line ------------------------------------------------------------------

f = cycle("journal")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "1", "--agent", "spec-author", "--session", "s-j", "--machine", "studio",
                   "--account", "estate-key")
g = out["grant"]
run(f, "claim", "--grant", g, "--agent", "spec-author", "--session", "s-j", "--machine", "studio",
    "--account", "estate-key")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--usd", "0.73", "--grant", g, "--agent", "spec-author", "--session", "s-j",
                   "--machine", "studio", "--account", "estate-key", "--generation", "gen-xyz")
ok(code == 0, f"the call is recorded: {code} {out}")
J = lines(f.parent / "journal.jsonl")
ok([x["event"] for x in J] == ["check", "claim", "call"], f"one line per decision: {[x['event'] for x in J]}")
call = J[-1]
want = {"at", "step", "agent", "session", "machine", "route", "model", "account", "cost_usd", "generation"}
ok(want <= set(call), f"the call line carries every field: missing {sorted(want - set(call))}")
ok((call["step"], call["agent"], call["session"], call["machine"], call["route"], call["model"],
    call["account"], call["cost_usd"], call["generation"])
   == ("spec", "spec-author", "s-j", "studio", "tokens", "strongest", "estate-key", 0.73, "gen-xyz"),
   f"the call line carries the call's values: {call}")
ok(call["at"].endswith("Z") and call["schema"] == "cycle-journal/1", f"timestamp and schema: {call}")

# --- rule: the alarm on a refusal ------------------------------------------------------------

f = cycle("alarm-default")
code, out, err = run(f, "check-step", "--step", "nowhere", "--route", "subscription", "--model", "main")
A = lines(f.parent / "alarms.jsonl")
ok(len(A) == 1 and A[0]["reason"] == "route_not_planned", f"a refusal writes one alarm record: {A}")
ok("ALARM cycle test-cycle: step nowhere refused (route_not_planned)" in err,
   f"the default hook prints the CEO line: {err!r}")
ok(A[0].get("ceo_line", "").startswith("ALARM cycle test-cycle"), f"the record carries the CEO line: {A}")
ok(any(x["event"] == "refusal" for x in lines(f.parent / "journal.jsonl")), "the refusal is journaled")

sink = TMP / "hook-received.json"
hook = TMP / "hook.py"
hook.write_text("import sys, pathlib\npathlib.Path(sys.argv[1]).write_text(sys.stdin.read())\n",
                encoding="utf-8")
f = cycle("alarm-env")
code, out, err = run(f, "check-step", "--step", "build", "--route", "tokens", "--model", "main",
                     env_extra={"TASK_PIPELINE_CYCLE_ALARM": f"{sys.executable} {hook} {sink}"})
ok(code == 3 and sink.exists(), f"the host command runs on a refusal: {code} {err!r}")
got = json.loads(sink.read_text(encoding="utf-8"))
ok(got["reason"] == "tokens_role_forbidden" and got["step"] == "build" and got["cycle"] == "test-cycle",
   f"the host command receives the alarm record: {got}")
ok("ALARM" not in err, f"a configured host command replaces the default print: {err!r}")

sink2 = TMP / "hook-plan.json"
f = cycle("alarm-plan", plan(alarm_command=[sys.executable, str(hook), str(sink2)]))
run(f, "claim", "--grant", "g-none", "--session", "s")
ok(sink2.exists() and json.loads(sink2.read_text())["reason"] == "grant_unknown",
   "the plan's alarm_command runs when no env command is set")

f = cycle("alarm-hook-fails", plan(alarm_command=[sys.executable, "-c", "import sys; sys.exit(7)"]))
code, out, err = run(f, "check-step", "--step", "nowhere", "--route", "subscription", "--model", "m")
A = lines(f.parent / "alarms.jsonl")
ok(code == 3 and A and "exit 7" in A[0].get("hook", ""), f"a failing hook is recorded, the refusal stands: {code} {A}")

f = cycle("no-alarm-when-allowed")
run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main")
ok(not (f.parent / "alarms.jsonl").exists(), "an allowed step writes no alarm")

# --- the unit tier's round-1 findings, each a sequence that got past the guard ---------------

f = cycle("nan")
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main",
                   "--usd", "nan")
calls = [x for x in lines(f.parent / "journal.jsonl") if x["event"] == "call"]
ok(code == 2 and len(calls) == 1 and calls[0]["cost_usd"] is None,
   f"a NaN cost is a usage error, and the call is journaled with its cost unknown: {code} {calls}")
code, out, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest",
                   "--usd", "inf")
ok(code == 2, f"an infinite estimate is a usage error: {code} {out}")
code, out, _ = run(cycle("nan-plan", plan(budget_usd=float("nan"))), "plan-check")
ok(code == 2, f"a NaN cycle budget is not a valid plan: {code} {out}")
f = cycle("nan-planted")
(f.parent / "journal.jsonl").write_text(json.dumps({"event": "call", "step": "spec", "cost_usd": "NaN"}) + "\n")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1")
refused(code, out, "step_budget_exceeded", "a planted non-numeric cost counts as its step's whole budget")

f = cycle("ghost")
code, out, _ = run(f, "record", "--step", "ghost", "--route", "tokens", "--model", "x", "--usd", "100")
refused(code, out, "route_not_planned", "a record of a step the plan does not name")
ok(any(x["event"] == "call" and x["step"] == "ghost" and x["cost_usd"] == 100
       for x in lines(f.parent / "journal.jsonl")), "the unplanned call is journaled with its cost")
code, out, _ = run(f, "status")
ok(out.get("spent_usd") == 100, f"the unplanned call counts toward the cycle: {out}")

p = plan()
p["steps"][0]["fallbacks"] = [{"route": "tokens", "model": "strong-b"}]
f = cycle("two-grants", p)
code, o1, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1")
code, o2, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strong-b", "--usd", "1")
ok(o1.get("grant") and o2.get("grant") and o1["grant"] != o2["grant"], f"the fallback gets its own grant: {o1} {o2}")
code, out, _ = run(f, "claim", "--grant", o1["grant"], "--session", "a")
refused(code, out, "grant_spent", "the replaced primary grant, once the fallback was granted")
code, out, _ = run(f, "claim", "--grant", o2["grant"], "--session", "b")
ok(code == 0, f"the live fallback grant is claimed: {code} {out}")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1",
                   "--session", "c")
refused(code, out, "grant_spent", "a second paid call on the step by its other model")

f = cycle("session-required")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main", raw=True)
ok(code == 2 and out.get("reason") == "usage", f"check-step without --session is a usage error: {code} {out}")
ok((f.parent / "alarms.jsonl").exists(), "a usage refusal over a loaded plan is alarmed too")
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main", raw=True)
ok(code == 2, f"record without --session is a usage error: {code} {out}")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest",
                   "--session", "s", raw=True)
ok(code == 2, f"a tokens check-step without --usd is a usage error: {code} {out}")

f = cycle("ended-record")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1",
                   "--session", "a")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "a")
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main", "--session", "a")
refused(code, out, "token_agent_ended", "the token agent recording another step")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "0.5",
                   "--grant", g, "--session", "a")
ok(code == 0, f"the token agent still records its own call: {code} {out}")

f = cycle("bad-shapes")
(f.parent / "grants.json").write_text("[]")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest")
ok(code == 2 and out.get("reason") == "plan_invalid", f"a grants file of the wrong shape: {code} {out}")
(f.parent / "grants.json").write_text("{}")
(f.parent / "journal.jsonl").write_text("5\n")
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main")
ok(code == 2 and out.get("reason") == "plan_invalid", f"a journal line that is not an object: {code} {out}")

missing = TMP / "never-written" / "plan.json"
missing.parent.mkdir()
code, out, err = run(missing, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest")
ok(code == 2 and lines(missing.parent / "alarms.jsonl") and "ALARM" in err,
   f"a cycle without its plan raises the alarm: {code} {err!r}")

f = cycle("status-readonly")
(f.parent / "grants.json").write_text("garbage")
code, out, _ = run(f, "status")
ok(code == 2 and not (f.parent / "alarms.jsonl").exists() and not (f.parent / "journal.jsonl").exists(),
   f"status only reads, even over a broken grants file: {code} {out}")

# --- the unit tier's round-2 findings ---------------------------------------------------------

f = cycle("reserve", plan(budget_usd=10.0, steps=[
    {"id": "spec", "role": "spec", "route": "tokens", "model": "strongest", "fallbacks": [], "budget_usd": 6},
    {"id": "verdict", "role": "verdict", "route": "tokens", "model": "strongest", "fallbacks": [], "budget_usd": 6}]))
code, o1, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "5")
ok(code == 0, f"the first token step reserves its estimate: {code} {o1}")
code, out, _ = run(f, "check-step", "--step", "verdict", "--route", "tokens", "--model", "strongest", "--usd", "6")
refused(code, out, "cycle_budget_exceeded", "a second token step against headroom a live grant already holds")
run(f, "claim", "--grant", o1["grant"], "--session", "t1")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "5.5",
                   "--grant", o1["grant"], "--session", "t1")
refused(code, out, "grant_exceeded", "a recorded cost above the grant's estimate")
code, out, _ = run(f, "status")
ok(out["spent_usd"] == 5.5, f"the over-estimate call is still counted: {out}")

f = cycle("pre-verb-record", plan(steps=[
    {"id": "build", "role": "build", "route": "subscription", "model": "main", "fallbacks": [], "budget_usd": 2}]))
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main", "--usd", "2", raw=True)
ok(code == 2, f"a session-less record is a usage error: {code} {out}")
code, out, _ = run(f, "status")
ok(out["steps"]["build"]["spent_usd"] == 2.0, f"and its call still counts: {out}")
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main", "--usd", "2")
refused(code, out, "step_budget_exceeded", "the next call over the counted spend")
code, out, _ = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main", "--session", "s")
ok(code == 3, f"a subscription record with no cost on a paid budget counts as the whole budget: {code} {out}")

f = cycle("argparse")
n0 = len(lines(f.parent / "alarms.jsonl"))
code, out, err = run(f, "record", "--step", "build", "--route", "api", "--model", "main", "--usd", "2", "--session", "s")
ok(code == 2 and len(lines(f.parent / "alarms.jsonl")) == n0 + 1, f"an argument argparse refuses is alarmed: {code} {err!r}")
code, out, err = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main", "--usd", "$2",
                     "--session", "s")
calls = [x for x in lines(f.parent / "journal.jsonl") if x["event"] == "call"]
ok(code == 2 and len(calls) == 2, f"a refused record is a journaled call whatever argparse thought: {code} {calls}")
r = subprocess.run([sys.executable, str(GUARD), "check-step", "--help"], capture_output=True, text=True)
ok(r.returncode == 0 and "--usd" in r.stdout, "--help still answers")

for name, grants, verb in (
        ("shape-fields", {"g-1": {"state": "issued"}}, ("claim", "--grant", "g-1", "--session", "s9")),
        ("shape-session", {"g-1": {"state": "claimed", "step": "spec", "route": "tokens", "model": "strongest",
                                   "session": ["x"]}},
         ("check-step", "--step", "build", "--route", "subscription", "--model", "main")),
        ("shape-state", {"g-1": {"state": ["x"], "step": "spec", "route": "tokens", "model": "strongest"}},
         ("status",))):
    f = cycle(name)
    (f.parent / "grants.json").write_text(json.dumps(grants))
    before = (f.parent / "grants.json").read_text()
    code, out, err = run(f, *verb)
    ok(code == 2 and "Traceback" not in err and (f.parent / "grants.json").read_text() == before,
       f"{name}: a grants file of the wrong shape is refused untouched: {code} {err[-200:]!r}")
for name, p in (("plan-list", []), ("plan-steps-null", dict(plan(), steps=None)),
                ("plan-budget-text", dict(plan(), budget_usd="ten"))):
    f = cycle(name, p)
    code, out, err = run(f, "status")
    ok(code == 2 and "Traceback" not in err, f"{name}: status over a broken plan: {code} {err[-200:]!r}")

f = cycle("bad-quote")
code, out, err = run(f, "check-step", "--step", "nope", "--route", "subscription", "--model", "m",
                     env_extra={"TASK_PIPELINE_CYCLE_ALARM": 'echo "x'})
A = lines(f.parent / "alarms.jsonl")
ok(code == 3 and A and A[0]["hook"].startswith("failed"), f"an unparsable alarm command is a failed hook: {code} {A}")

code, out, err = run(TMP / "no-such-folder" / "plan.json", "check-step", "--step", "s", "--route", "subscription",
                     "--model", "m")
ok(code == 2 and out.get("alarm_record") == "not_written" and "ALARM" in err,
   f"an alarm with nowhere to be written says so: {code} {out}")

f = cycle("duplicate")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "2",
                   "--session", "d1")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "d1")
run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1.5", "--grant", g,
    "--session", "d1", "--generation", "gen-d")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1.5",
                   "--grant", g, "--session", "d1", "--generation", "gen-d")
refused(code, out, "grant_spent", "the same call reported twice")
code, out, _ = run(f, "status")
ok(out["spent_usd"] == 1.5, f"a duplicate report is journaled and not counted twice: {out}")

# --- the round-3 findings --------------------------------------------------------------------

f = cycle("abbrev")
r = subprocess.run([sys.executable, str(GUARD), "record", "--pl", str(f), "--step", "spec", "--route", "tokens",
                    "--model", "m", "--session", "s1", "--usd", "$1.20"], capture_output=True, text=True)
calls = [x for x in lines(f.parent / "journal.jsonl") if x["event"] == "call"]
ok(r.returncode == 2 and len(calls) == 1 and lines(f.parent / "alarms.jsonl"),
   f"an abbreviated flag is refused, and the call still journaled and alarmed: {r.returncode} {calls}")

f = cycle("non-utf8")
(f.parent / "journal.jsonl").write_bytes(b"\xff\xfe\n")
code, out, err = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main")
ok(code == 2 and "Traceback" not in err and lines(f.parent / "alarms.jsonl"),
   f"a journal that is not UTF-8 is a typed stop with an alarm: {code} {err[-200:]!r}")

big = 10 ** 400
f = cycle("huge-int")
(f.parent / "plan.json").write_text(json.dumps(plan()).replace('"budget_usd": 10.0', f'"budget_usd": {big}'))
code, out, err = run(f, "plan-check")
ok(code == 2 and "Traceback" not in err, f"a number too large for a float is an invalid plan: {code} {err[-200:]!r}")
f = cycle("huge-cost")
(f.parent / "journal.jsonl").write_text('{"event": "call", "step": "build", "cost_usd": %d}\n' % big)
code, out, err = run(f, "record", "--step", "build", "--route", "subscription", "--model", "main")
ok(code in (0, 3) and "Traceback" not in err, f"a huge planted cost is counted, not a crash: {code} {err[-200:]!r}")

f = cycle("dup-after-usage")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "4",
                   "--session", "t")
g = out["grant"]
run(f, "claim", "--grant", g, "--session", "t")
run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "4", "--grant", g,
    "--generation", "G", raw=True)
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "4",
                   "--grant", g, "--generation", "G", "--session", "t")
ok(code == 0 and out.get("duplicate") is True, f"the corrected report of a counted call is a duplicate: {code} {out}")
code, out, _ = run(f, "status")
ok(out["steps"]["spec"]["spent_usd"] == 4.0, f"one call counted once: {out}")
code, out, _ = run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "3",
                   "--grant", g, "--generation", "G", "--session", "other")
code, out, _ = run(f, "status")
ok(out["steps"]["spec"]["spent_usd"] == 7.0, f"another session reusing a generation id is counted: {out}")

sink3 = TMP / "hook-noplan.json"
r = subprocess.run([sys.executable, str(GUARD), "check-step", "--step", "x", "--route", "tokens", "--model", "m"],
                   capture_output=True, text=True,
                   env=dict(os.environ, TASK_PIPELINE_CYCLE_ALARM=f"{sys.executable} {hook} {sink3}"))
ok(r.returncode == 2 and sink3.exists(), f"a writing verb with no --plan still runs the alarm: {r.returncode} {r.stderr!r}")

f = cycle("stepless-subscription")
r = subprocess.run([sys.executable, str(GUARD), "record", "--plan", str(f), "--route", "subscription", "--model", "m",
                    "--session", "s"], capture_output=True, text=True)
code, out, _ = run(f, "status")
ok(r.returncode == 2 and out["spent_usd"] == 0, f"a stepless subscription record costs no tokens: {out}")

f = cycle("recut")
code, out, _ = run(f, "check-step", "--step", "spec", "--route", "tokens", "--model", "strongest", "--usd", "1",
                   "--session", "r")
run(f, "claim", "--grant", out["grant"], "--session", "r")
run(f, "record", "--step", "spec", "--route", "tokens", "--model", "strongest", "--grant", out["grant"], "--session", "r")
p2 = plan(budget_usd=40.0)
p2["steps"][0]["budget_usd"] = 30.0
(f.parent / "plan.json").write_text(json.dumps(p2))
code, out, _ = run(f, "status")
ok(out["spent_usd"] == 4.0, f"a re-cut plan does not re-price a line already counted: {out}")

# --- status and usage ------------------------------------------------------------------------

f = cycle("status")
run(f, "check-step", "--step", "nowhere", "--route", "subscription", "--model", "m")
code, out, _ = run(f, "status")
ok(code == 0 and out.get("alarms") == 1 and out.get("budget_usd") == 10.0 and out.get("spent_usd") == 0,
   f"status reads the cycle: {out}")

f = cycle("plan-invalid-check", plan(budget_usd=-1))
code, out, _ = run(f, "check-step", "--step", "build", "--route", "subscription", "--model", "main")
ok(code == 2 and out.get("reason") == "plan_invalid", f"check-step over an invalid plan is exit 2: {code} {out}")

code, out, _ = run(TMP / "absent" / "plan.json", "plan-check")
ok(code == 2, f"a missing plan is exit 2: {code} {out}")

print(f"cycle_guard_test: {CASES} cases passed")
