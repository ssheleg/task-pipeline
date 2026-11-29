#!/usr/bin/env python3
"""Tests of scripts/cycle_guard.py, the cycle watcher's hard rules (cycle v2 spec section 3, TP-1, WP-1).

One test or more per rule W-1 to W-7, the gate half of W-8, W-9, W-10, W-12 and W-13, named as the spec's table
names them, plus the plan's envelope, reserve and exception rules and the CLI contract (exit 0 ok, 2 usage,
3 `refused: W-<n> <reason>`, 4 deviation). Each test copies a fixture of test/fixtures/cycle_guard/ into a
temporary directory and runs the guard as a process, the way the estate's adapters call it.

    python3 test/cycle_guard_test.py        (or python3 -m unittest test/cycle_guard_test.py)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "plugins/task-pipeline/skills/task-pipeline/scripts/cycle_guard.py")
FIX = os.path.join(ROOT, "test/fixtures/cycle_guard")
SPEC_MODEL = "anthropic/claude-fable-5.2"
REGISTRY = os.path.join(FIX, "registry", "exceptions.json")


def git(cwd, *args):
    p = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    assert p.returncode == 0, f"git {' '.join(args)}: {p.stdout}{p.stderr}"
    return p.stdout


def git_checkout(tmp, registry=REGISTRY):
    """A scratch checkout whose origin (a local bare repository) holds the exception registry at
    tools/cycle/exceptions.json, committed and pushed: what the guard needs to honour an exception (D-60)."""
    origin, repo = os.path.join(tmp, "origin.git"), os.path.join(tmp, "repo")
    os.makedirs(origin)
    git(origin, "init", "--quiet", "--bare", "-b", "main")
    os.makedirs(os.path.join(repo, "tools", "cycle"))
    git(repo, "init", "--quiet", "-b", "main")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "cycle-guard-test")
    git(repo, "config", "commit.gpgsign", "false")
    if registry:
        shutil.copy(registry, os.path.join(repo, "tools", "cycle", "exceptions.json"))
        git(repo, "add", "tools/cycle/exceptions.json")
    git(repo, "commit", "--quiet", "--allow-empty", "-m", "registry")
    git(repo, "remote", "add", "origin", origin)
    git(repo, "push", "--quiet", "origin", "main")
    return repo


def run(args, cwd=None, env=None):
    p = subprocess.run([sys.executable, GUARD] + list(args), cwd=cwd, capture_output=True, text=True,
                       env=env, timeout=120)
    return p.returncode, p.stdout, p.stderr


class Cycle:
    """A fixture copied into a temporary directory, frozen unless told otherwise."""

    def __init__(self, test, fixture, mutate=None, freeze=True, fail_hook=False, checkout=None):
        self.tmp = tempfile.mkdtemp(prefix="cycle-guard-")
        test.addCleanup(shutil.rmtree, self.tmp, True)
        if checkout is None:  # a plan with an exception needs the committed registry (D-60)
            with open(os.path.join(FIX, fixture, "route-plan.json"), encoding="utf-8") as fh:
                checkout = bool(json.load(fh).get("exceptions"))
        self.repo = git_checkout(self.tmp) if checkout else None
        self.dir = os.path.join(self.repo, "docs", "cycles", fixture) if checkout else os.path.join(self.tmp, "cycle")
        shutil.copytree(os.path.join(FIX, fixture), self.dir)
        shutil.copy(os.path.join(FIX, "alarm_stub.py"), self.tmp)
        self.env = dict(os.environ, CYCLE_GUARD_ESCALATE=f"{sys.executable} {os.path.join(self.tmp, 'alarm_stub.py')}")
        self.env.pop("CYCLE_GUARD_NOW", None)
        if fail_hook:
            self.env["CYCLE_STUB_FAIL"] = "1"
        if mutate:
            p = self.plan()
            mutate(p)
            self.write_plan(p)
        if freeze:
            code, out, err = self.g("plan", "freeze")
            test.assertEqual(code, 0, out + err)

    def plan(self):
        with open(os.path.join(self.dir, "route-plan.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def write_plan(self, p):
        with open(os.path.join(self.dir, "route-plan.json"), "w", encoding="utf-8") as fh:
            json.dump(p, fh, indent=1)

    def g(self, *args, env=None):
        args = list(args)
        i = 2 if args[0] == "plan" else 1
        return run(args[:i] + ["--dir", self.dir] + args[i:], cwd=self.tmp, env={**self.env, **(env or {})})

    def auth(self, step, actor, route, provider, model, machine, *extra, env=None):
        return self.g("authorize", "--step", step, "--actor", actor, "--route", route, "--provider", provider,
                      "--model", model, "--machine", machine, *extra, env=env)

    def build(self, n, actor, *extra, tags=None, env=None):
        it = self.plan()["iteration"]
        return self.auth(f"C2.B2.WP-{n}", actor, "subscription", "claude-code", "opus", "studio-sshlg",
                         "--request", f"r-{n}", "--thread", "t-1", "--tags", tags or f"#cycle-v2,#{it}", *extra,
                         env=env)

    def judge(self, n, actor, env=None):
        return self.auth(f"C2.B4.WP-{n}", actor, "subscription", "codex", "default", "macbook", env=env)

    def spec(self, actor, *extra):
        return self.auth("C1.D3.spec", actor, "tokens", "openrouter", SPEC_MODEL, "macbook", *extra)

    def verdict(self, actor, *extra):
        return self.auth("C5.L5.verdict", actor, "tokens", "openrouter", SPEC_MODEL, "macbook", *extra)

    def rec(self, step, actor, outcome="done", seconds=60, cost=0, *extra, env=None):
        return self.g("record", "--step", step, "--actor", actor, "--outcome", outcome, "--seconds", str(seconds),
                      "--cost-usd", str(cost), *extra, env=env)

    def journal(self, event=None):
        path = os.path.join(self.dir, "journal.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as fh:
            evs = [json.loads(x) for x in fh if x.strip()]
        return [e for e in evs if event is None or e["event"] == event]

    def hook_log(self):
        try:
            with open(os.path.join(self.dir, "hook.log"), encoding="utf-8") as fh:
                return fh.read().split()
        except FileNotFoundError:
            return []

    def status(self):
        code, out, err = self.g("status", "--json")
        assert code == 0, out + err
        return json.loads(out)

    def write(self, name, obj):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(obj, fh)
        return path


class Base(unittest.TestCase):
    def refused(self, res, rule):
        code, out, err = res
        self.assertEqual(code, 3, f"expected exit 3 ({rule}), got {code}: {out}{err}")
        self.assertTrue(any(ln.startswith(f"refused: {rule} ") for ln in out.splitlines()), out + err)

    def ok(self, res):
        code, out, err = res
        self.assertEqual(code, 0, out + err)
        return out


# ---- W-1 no plan, no run ------------------------------------------------------------------------------------------

class W1(Base):
    def test_w1_unplanned_step(self):
        c = Cycle(self, "slots")
        self.refused(c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg"), "W-1")
        self.assertEqual([e["step"] for e in c.journal("refuse")], ["X"])
        self.assertIn("W-1:X", c.hook_log())

    def test_w1_plan_changed_after_freeze(self):
        c = Cycle(self, "slots")
        p = c.plan()
        p["steps"][0]["budget"]["minutes"] = 151
        c.write_plan(p)
        self.refused(c.build(1, "b1"), "W-1")

    def test_w1_unfrozen_plan_refused(self):
        c = Cycle(self, "slots", freeze=False)
        res = c.build(1, "b1")
        self.refused(res, "W-1")
        self.assertIn("no frozen plan", res[1])

    def test_w1_min_fixture_dry_run_refuses_and_writes_nothing(self):
        d = os.path.join(FIX, "min")

        def snapshot():
            out = {}
            for f in sorted(os.listdir(d)):
                with open(os.path.join(d, f), "rb") as fh:
                    out[f] = fh.read()
            return out

        before = snapshot()
        self.assertEqual(sorted(before), ["journal.jsonl", "route-plan.json"])
        code, out, _ = run(["authorize", "--dir", d, "--step", "X", "--actor", "a", "--route", "subscription",
                            "--provider", "claude-code", "--model", "opus", "--machine", "studio-sshlg", "--dry-run"])
        self.assertEqual(code, 3)
        self.assertTrue(out.startswith("refused: W-1"), out)
        self.assertEqual(before, snapshot())

    def test_w1_amend_then_runs(self):
        c = Cycle(self, "slots")
        p = c.plan()
        p["steps"][0]["budget"]["minutes"] = 140
        c.write_plan(p)
        self.ok(c.g("plan", "amend", "--reason", "shorter build", "--by", "lead"))
        self.ok(c.build(1, "b1"))
        self.assertEqual(len(c.journal("plan-amend")), 1)


# ---- W-2 right agent ----------------------------------------------------------------------------------------------

class W2(Base):
    def test_w2_wrong_route(self):
        c = Cycle(self, "two-roles")
        self.refused(c.auth("C1.D3.spec", "a1", "subscription", "codex", "default", "macbook"), "W-2")

    def test_w2_wrong_model(self):
        c = Cycle(self, "slots")
        res = c.auth("C2.B2.WP-1", "b1", "subscription", "claude-code", "sonnet", "studio-sshlg",
                     "--request", "r", "--thread", "t", "--tags", "#cycle-v2,#cv2-s1")
        self.refused(res, "W-2")
        self.assertIn("model sonnet", res[1])

    def test_w2_audit_account_outside_pools(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--pool", "elsewhere", "--account", "acct-7"))
        code, out, _ = c.g("audit")
        self.assertEqual(code, 4, out)
        self.assertIn("deviation: W-2", out)
        self.assertNotIn("acct-7", open(os.path.join(c.dir, "journal.jsonl")).read())

    def test_w2_audit_clean_journal_passes(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--pool", "agents"))
        self.ok(c.g("audit"))

    def test_audit_observed_is_not_a_silent_pass(self):
        c = Cycle(self, "slots")
        code, _, err = c.g("audit", "--observed", "x.json")
        self.assertEqual(code, 2)
        self.assertIn("WP-8", err)


# ---- W-3 token cap ------------------------------------------------------------------------------------------------

class W3(Base):
    def test_w3_second_request_of_role_refused(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "done", 100, 3.2, "--ref", "fable/spec.json@gen-1"))
        res = c.spec("a2")
        self.refused(res, "W-3")
        self.assertIn("role spec-author already has 1 request", res[1])
        self.assertEqual(len(c.journal("authorize")), 1)

    def test_w3_continuation_refused(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "cut", 900, 4.0, "--finish", "length"))
        self.refused(c.spec("a1-continue"), "W-3")

    def test_w3_failed_request_counts(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "failed", 5, 0))
        self.assertEqual(c.status()["token_requests"]["total"], 1)
        self.refused(c.spec("a2"), "W-3")

    def test_w3_third_request_of_iteration_refused(self):
        c = Cycle(self, "two-roles")
        # Two token calls nobody authorized (the cv2-i0 deviation): refused, still counted.
        for x in ("x1", "x2"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        res = c.verdict("v1")
        self.refused(res, "W-3")
        self.assertIn("the iteration already has 2 token requests", res[1])

    def test_w3_exception_allows_one_more_verdict(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        res = c.verdict("v0")
        self.refused(res, "W-3")  # an exception is used only when named (D-41)
        self.assertIn("the iteration already has 3 token requests", res[1])
        self.ok(c.verdict("v1", "--exception", "E-1"))
        self.assertEqual(c.journal("authorize")[-1].get("exception"), "E-1")
        res = c.verdict("v2", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("exception E-1 is used up", res[1])

    def test_w3_exception_without_owner_word_refused(self):
        def m(p):
            p["exceptions"][0]["owner_word"] = ""
        c = Cycle(self, "reserve", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("no owner_word", res[1])

    def test_w3_exception_never_carries_over(self):
        def m(p):
            p["iteration"] = "cv2-i1"
        c = Cycle(self, "reserve", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("exception E-1 is for iteration cv2-i0", res[1])
        self.assertIn("never carries over", res[1])

    def test_w3_exception_never_buys_a_retry(self):
        c = Cycle(self, "reserve")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "failed", 5, 0))
        res = c.verdict("v2")
        self.refused(res, "W-3")
        self.assertIn("never a paid retry", res[1])
        # Named, the exception still buys no retry: the role already has its one request.
        res = c.verdict("v3", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("never a paid retry", res[1])

    def test_w3_second_call_under_one_authorize_counts(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("s1"))
        self.ok(c.rec("C1.D3.spec", "s1", "done", 10, 1, "--ref", "r1@g1"))
        self.refused(c.rec("C1.D3.spec", "s1", "done", 10, 1, "--ref", "r2@g2"), "W-8")
        self.assertEqual(c.status()["token_requests"]["total"], 2)
        self.refused(c.verdict("v1"), "W-3")

    def test_w3_named_exception_must_hold(self):
        c = Cycle(self, "reserve")
        self.refused(c.verdict("v1", "--exception", "E-9"), "W-3")

    def test_w3_token_step_with_retry_attempts_refused_by_plan(self):
        def m(p):
            p["steps"][0]["budget"]["attempts"] = 2
        c = Cycle(self, "two-roles", mutate=m, freeze=False)
        self.refused(c.g("plan", "check"), "W-3")

    def test_w3_token_requests_above_two_need_owner_word(self):
        def m(p):
            p["budget"]["token_requests"] = 3
        c = Cycle(self, "two-roles", mutate=m, freeze=False)
        self.refused(c.g("plan", "check"), "W-3")
        p = c.plan()
        p["owner_word"] = "4792b2a2"
        c.write_plan(p)
        self.ok(c.g("plan", "check"))


# ---- W-4 single-use token actor -----------------------------------------------------------------------------------

class W4(Base):
    def test_w4_closed_actor_refused(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "done", 100, 3, "--ref", "fable/spec.json@gen-1"))
        self.refused(c.auth("C1.D3.judge-codex", "a1", "subscription", "codex", "default", "macbook"), "W-4")

    def test_w4_token_actor_must_be_fresh(self):
        c = Cycle(self, "two-roles")
        self.ok(c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook"))
        self.refused(c.spec("j1"), "W-4")


# ---- W-5 fallback by plan only ------------------------------------------------------------------------------------

class W5(Base):
    def test_w5_unlisted_fallback(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        res = c.auth("C2.B2.WP-1", "b1", "subscription", "kimi-code", "default", "studio-sshlg",
                     "--fallback-from", "C2.B2.WP-1")
        self.refused(res, "W-5")
        self.assertIn("not a listed fallback", res[1])

    def test_w5_tokens_fallback_refused(self):
        c = Cycle(self, "slots")
        self.refused(c.auth("C2.B2.WP-1", "b1", "tokens", "openrouter", SPEC_MODEL, "studio-sshlg"), "W-5")

    def test_w5_cross_machine_fallback_needs_pool(self):
        def m(p):
            del p["steps"][0]["fallback"][1]["pool"]
        c = Cycle(self, "slots", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-5")
        self.assertIn("without a pool", res[1])

    def test_w5_next_listed_fallback_in_order(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "failed", 30, 0))
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "studio-absent:l-1"))
        self.ok(c.auth("C2.B2.WP-1", "b1", "subscription", "claude-code", "opus", "studio-sshlg",
                       "--fallback-from", "C2.B2.WP-1"))
        self.assertEqual(c.journal("fallback")[-1]["fallback_index"], 0)
        res = c.auth("C2.B2.WP-1", "b2", "subscription", "codex", "default", "macbook", "--fallback-from", "C2.B2.WP-1")
        self.refused(res, "W-5")
        self.assertIn("not the next listed fallback", res[1])


    def test_w5_current_fallback_retried_within_its_attempts(self):
        def m(p):
            p["steps"][0]["fallback"][0]["budget"] = {"usd": 0, "attempts": 2}
        c = Cycle(self, "two-roles", mutate=m)
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "cut", 900, 4, "--finish", "length"))
        opus = ("C1.D3.spec", "subscription", "claude-code", "opus", "macbook", "--fallback-from", "C1.D3.spec")
        self.ok(c.auth(opus[0], "o1", *opus[1:]))
        self.ok(c.rec("C1.D3.spec", "o1", "failed", 60, 0))
        self.ok(c.auth(opus[0], "o2", *opus[1:]))
        self.ok(c.rec("C1.D3.spec", "o2", "failed", 60, 0))
        self.refused(c.auth(opus[0], "o3", *opus[1:]), "W-6")


# ---- W-6 step budget ----------------------------------------------------------------------------------------------

class W6(Base):
    def test_w6_attempts_exhausted(self):
        c = Cycle(self, "slots")
        for j in ("j1", "j2", "j3"):
            self.ok(c.judge(1, j))
            self.ok(c.rec("C2.B4.WP-1", j, "failed", 5, 0))
        res = c.judge(1, "j4")
        self.refused(res, "W-6")
        self.assertIn("used 3 of 3 attempts", res[1])

    def test_w6_usd_worst_case(self):
        c = Cycle(self, "two-roles")
        self.refused(c.spec("a1", "--usd", "16"), "W-6")
        self.ok(c.spec("a2", "--usd", "15"))

    def test_w6_record_over_budget_is_a_deviation(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        code, out, _ = c.rec("C1.D3.spec", "a1", "done", 100, 16.5, "--ref", "fable/spec.json@g")
        self.assertEqual(code, 4, out)
        self.assertEqual(len(c.journal("deviation")), 1)

    def test_w6_answer_room_refused_by_plan(self):
        def m(p):
            p["steps"][0]["budget"]["word_cap"] = 20000
        c = Cycle(self, "two-roles", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-6")
        self.assertIn("answer room", res[1])


# ---- W-7 cycle budget, reservations and the stop ------------------------------------------------------------------

class W7(Base):
    def test_w7_usd_stop(self):
        def m(p):
            p["budget"]["usd"] = 25
        c = Cycle(self, "two-roles", mutate=m)
        self.ok(c.spec("a1"))
        res = c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook")
        self.refused(res, "W-7")
        self.assertIn("STOP", res[1])
        self.assertTrue(c.status()["stop"])

    def test_w7_exempt_roles_run_after_stop(self):
        def m(p):
            p["budget"]["usd"] = 25
        c = Cycle(self, "two-roles", mutate=m)
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "done", 100, 15, "--ref", "fable/spec.json@g1"))
        self.refused(c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook"), "W-7")
        self.ok(c.verdict("v1"))

    def test_w7_token_requests_stop(self):
        c = Cycle(self, "two-roles")
        self.refused(c.rec("C5.L5.verdict", "x1", "failed", 1, 0), "W-8")  # a stray verdict request, counted
        res = c.spec("a1")
        self.refused(res, "W-7")
        self.assertIn("token_requests", res[1])

    def test_w7_fifth_slot_refused(self):
        c = Cycle(self, "slots")
        for n in range(1, 5):
            self.ok(c.build(n, f"b{n}"))
        res = c.build(5, "b5")
        self.refused(res, "W-7")
        self.assertIn("slots: 4 of 4", res[1])

    def test_w7_session_minutes_stop(self):
        def m(p):
            p["budget"]["session_minutes"] = 300
        c = Cycle(self, "slots", mutate=m)
        self.ok(c.build(1, "b1"))
        self.ok(c.build(2, "b2"))
        res = c.build(3, "b3")
        self.refused(res, "W-7")
        self.assertIn("session_minutes", res[1])

    def test_w7_judge_calls_stop(self):
        c = Cycle(self, "slots")
        for n in (1, 2, 3):
            self.ok(c.judge(n, f"j{n}"))
        res = c.judge(4, "j4")
        self.refused(res, "W-7")
        self.assertIn("judge_calls", res[1])

    def test_w7_exempt_report_runs_with_slots_full(self):
        c = Cycle(self, "slots")
        for n in range(1, 5):
            self.ok(c.build(n, f"b{n}"))
        self.ok(c.auth("C5.L7.report", "rep", "subscription", "claude-code", "opus", "studio-sshlg",
                       "--request", "r-9", "--thread", "t-1", "--tags", "#cycle-v2,#cv2-s1"))

    def test_w7_concurrent_last_slot_one_grant(self):
        c = Cycle(self, "slots")
        for n in range(1, 4):
            self.ok(c.build(n, f"b{n}"))
        procs = []
        for n in (4, 5):
            args = [sys.executable, GUARD, "authorize", "--dir", c.dir, "--step", f"C2.B2.WP-{n}", "--actor", f"b{n}",
                    "--route", "subscription", "--provider", "claude-code", "--model", "opus", "--machine",
                    "studio-sshlg", "--request", f"r-{n}", "--thread", "t-1", "--tags", "#cycle-v2,#cv2-s1"]
            procs.append(subprocess.Popen(args, cwd=c.tmp, env=c.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        codes = sorted(p.wait(timeout=60) for p in procs)
        self.assertEqual(codes, [0, 3])
        self.assertEqual(len(c.status()["reservations"]), 4)

    def test_w7_expiry_never_releases_slot(self):
        c = Cycle(self, "slots")
        t0 = {"CYCLE_GUARD_NOW": "2026-11-29T18:00:00Z"}
        for n in range(1, 5):
            self.ok(c.build(n, f"b{n}", env=t0))
        late = {"CYCLE_GUARD_NOW": "2026-11-29T21:30:00Z"}  # 210 min later: past 150 + 15
        self.refused(c.build(5, "b5", env=late), "W-7")
        self.assertIn("W-6:C2.B2.WP-1", c.hook_log())
        st = c.g("status", "--json", env=late)
        self.assertEqual(len(json.loads(st[1])["expired"]), 4)

    def test_w7_release_needs_termination_evidence(self):
        c = Cycle(self, "slots")
        for n in range(1, 5):
            self.ok(c.build(n, f"b{n}"))
        self.refused(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "timeout:x"), "W-7")
        self.refused(c.build(5, "b5"), "W-7")
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "studio-absent:launch-1"))
        self.ok(c.build(5, "b5"))

    def test_w7_release_keeps_unrecorded_usd(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        self.ok(c.g("release", "--step", "C1.D3.spec", "--actor", "a1", "--evidence", "process-exit:4242"))
        st = c.status()["budget"]["usd"]
        self.assertEqual((st["used"], st["held"]), (15, 0))
        self.ok(c.rec("C1.D3.spec", "a1", "done", 100, 3.5, "--ref", "fable/spec.json@g1"))
        self.assertEqual(c.status()["budget"]["usd"]["used"], 3.5)

    def test_b1_dispatch_sequence_queued_then_closed(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "studio:q-1"))
        self.ok(c.rec("C2.B2.WP-1", "studio:q-1", "queued", 1, 0, "--ref", "studio-queue:q-1"))
        self.assertEqual(c.status()["reservations"][0]["step"], "C2.B2.WP-1")
        self.ok(c.rec("C2.B2.WP-1", "studio:q-1", "done", 3000, 0, "--ref", "cycle/cv2-s1/WP-1@abc"))
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "studio:q-1", "--evidence", "studio-absent:l-1"))
        self.assertEqual(c.status()["reservations"], [])
        self.assertEqual([e["outcome"] for e in c.journal("call")], ["queued", "done"])

    def test_b1_enqueue_failed_frees_the_slot(self):
        c = Cycle(self, "slots")
        for n in range(1, 5):
            self.ok(c.build(n, f"studio:q-{n}"))
        self.ok(c.rec("C2.B2.WP-4", "studio:q-4", "enqueue-failed", 1, 0))
        self.ok(c.build(5, "studio:q-5"))

    def test_w7_recorded_session_does_not_expire(self):
        c = Cycle(self, "slots")
        t0 = {"CYCLE_GUARD_NOW": "2026-11-29T18:00:00Z"}
        self.ok(c.build(1, "b1", env=t0))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0, env=t0))
        late = {"CYCLE_GUARD_NOW": "2026-11-29T23:00:00Z"}
        self.ok(c.build(2, "b2", env=late))
        self.assertNotIn("W-6:C2.B2.WP-1", c.hook_log())

    def test_w7_late_record_after_release(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "process-exit:4242"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0))
        self.assertEqual(c.status()["budget"]["session_minutes"]["used"], 10)

    def test_w7_reserve_names_builder_refused_by_plan(self):
        def m(p):
            p["reserve"]["roles"].append("builder")
        c = Cycle(self, "two-roles", mutate=m, freeze=False)
        self.refused(c.g("plan", "check"), "W-7")

    def test_w7_verdict_not_covered_by_reserve_refused_by_plan(self):
        def m(p):
            del p["reserve"]["C5.L5.verdict"]
        c = Cycle(self, "two-roles", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-7")
        self.assertIn("not covered by reserve", res[1])


# ---- W-8 journal completeness (the gate half) ---------------------------------------------------------------------

class W8(Base):
    def test_w8_gate_without_call(self):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "b1"))
        res = c.g("gate", "--stage", "B2")
        self.refused(res, "W-8")

    def test_w8_queued_dispatch_does_not_close_its_stage(self):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "studio:q-1"))
        self.ok(c.rec("C2.B2.WP-1", "studio:q-1", "queued", 1, 0))
        self.refused(c.g("gate", "--stage", "B2"), "W-8")
        self.ok(c.rec("C2.B2.WP-1", "studio:q-1", "done", 900, 0))
        with open(os.path.join(c.dir, "alarms.jsonl"), "a") as fh:
            fh.write(json.dumps({"key": "W-8:gate.B2", "delivered": True}) + "\n")
        self.ok(c.g("gate", "--stage", "B2"))

    def test_w8_record_without_authorize_is_counted(self):
        c = Cycle(self, "gates")
        self.refused(c.rec("C2.B2.WP-1", "ghost", "done", 60, 0), "W-8")
        self.assertEqual(len(c.journal("call")), 1)
        code, out, _ = c.g("audit")
        self.assertEqual(code, 4)
        self.assertIn("deviation: W-8", out)

    def test_w8_sealed_journal_refuses(self):
        c = Cycle(self, "gates")
        self.ok(c.g("record", "--event", "seal-final", "--step", "L7", "--actor", "seal"))
        self.refused(c.build(1, "b1"), "W-8")


# ---- W-9 one alarm per deviation; an undelivered alarm shuts the gate ----------------------------------------------

class W9(Base):
    def test_w9_one_alarm_per_key(self):
        c = Cycle(self, "slots")
        for _ in range(2):
            self.refused(c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg"), "W-1")
        self.assertEqual(c.hook_log(), ["W-1:X"])
        self.assertEqual(len(c.journal("alarm")), 1)
        self.assertEqual(len(c.journal("refuse")), 2)

    def test_w9_undelivered_alarm_blocks_gate(self):
        c = Cycle(self, "gates", fail_hook=True)
        self.refused(c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg"), "W-1")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0))
        res = c.g("gate", "--stage", "B2")
        self.refused(res, "W-9")
        self.assertIn("W-1:X", res[1])
        with open(os.path.join(c.dir, "alarms.jsonl"), "a") as fh:
            fh.write(json.dumps({"key": "W-1:X", "delivered": True}) + "\n")
            fh.write(json.dumps({"key": "W-9:gate.B2", "delivered": True}) + "\n")
        self.ok(c.g("gate", "--stage", "B2"))

    def test_w9_no_hook_leaves_an_undelivered_record(self):
        c = Cycle(self, "gates")
        env = {"CYCLE_GUARD_ESCALATE": f"{sys.executable} {os.path.join(c.tmp, 'missing.py')}"}
        code, out, _ = c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg", env=env)
        self.assertEqual(code, 3)
        self.assertEqual(c.status()["alarms_undelivered"], ["W-1:X"])


    def test_w9_guard_record_carries_what_alarm_py_redelivers(self):
        c = Cycle(self, "gates")
        env = {"CYCLE_GUARD_ESCALATE": f"{sys.executable} {os.path.join(c.tmp, 'missing.py')}"}
        self.refused(c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg", env=env), "W-1")
        with open(os.path.join(c.dir, "alarms.jsonl"), encoding="utf-8") as fh:
            rec = json.loads(fh.readline())
        for k in ("key", "rule", "step", "reason", "dir", "iteration", "deadline", "at"):
            self.assertTrue(rec.get(k), k)
        self.assertEqual((rec["event"], rec["delivered"]), ("raise", False))

    def test_w9_slow_hook_does_not_hold_the_journal(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        slow = dict(c.env, CYCLE_STUB_SLEEP="6")
        p = subprocess.Popen([sys.executable, GUARD, "authorize", "--dir", c.dir, "--step", "X", "--actor", "a",
                              "--route", "subscription", "--provider", "claude-code", "--model", "opus",
                              "--machine", "studio-sshlg"], cwd=c.tmp, env=slow, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE)
        import time
        deadline = time.time() + 5
        while not any(e["event"] == "alarm" for e in c.journal()) and time.time() < deadline:
            time.sleep(0.1)
        t0 = time.time()
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0))
        self.assertLess(time.time() - t0, 4, "record waited on the hook")
        self.assertEqual(p.wait(timeout=30), 3)
        p.stdout.close()
        p.stderr.close()
        self.assertEqual(len(c.journal("call")), 1)


    def test_w9_journaled_alarm_without_record_shuts_gate(self):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0))
        with open(os.path.join(c.dir, "journal.jsonl"), "a") as fh:  # a guard killed before it wrote the record
            fh.write(json.dumps({"at": "2026-11-29T19:00:00Z", "event": "alarm", "key": "W-2:C2.B2.WP-1",
                                 "rule": "W-2", "step": "C2.B2.WP-1"}) + "\n")
        res = c.g("gate", "--stage", "B2")
        self.refused(res, "W-9")
        self.assertIn("W-2:C2.B2.WP-1", res[1])

    def test_w9_hook_budget_bounds_the_guard(self):
        import time
        c = Cycle(self, "gates")
        t0 = time.time()
        self.refused(c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg",
                            env={"CYCLE_STUB_SLEEP": "14"}), "W-1")
        self.assertLess(time.time() - t0, 13, "the guard waited on a slow hook past its budget")
        self.assertEqual(c.status()["alarms_undelivered"], ["W-1:X"])

    def test_w9_expiry_alarm_raised_once_not_per_authorize(self):
        c = Cycle(self, "slots")
        t0 = {"CYCLE_GUARD_NOW": "2026-11-29T18:00:00Z"}
        self.ok(c.build(1, "b1", env=t0))
        late = {"CYCLE_GUARD_NOW": "2026-11-29T21:30:00Z", "CYCLE_STUB_FAIL": "1"}
        self.ok(c.build(2, "b2", env=late))
        self.ok(c.build(3, "b3", env=late))
        self.assertEqual(c.hook_log().count("W-6:C2.B2.WP-1"), 1)


    def test_w9_record_written_while_alarm_py_holds_its_lock(self):
        import fcntl
        import time
        c = Cycle(self, "gates")
        with open(os.path.join(c.dir, "alarms.jsonl.lock"), "a") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)  # alarm.py holds this for a whole board call
            t0 = time.time()
            self.refused(c.auth("X", "a", "subscription", "claude-code", "opus", "studio-sshlg"), "W-1")
            self.assertLess(time.time() - t0, 12)
        with open(os.path.join(c.dir, "alarms.jsonl"), encoding="utf-8") as fh:
            self.assertIn("W-1:X", fh.read())


# ---- W-10 tags and links ------------------------------------------------------------------------------------------

class W10(Base):
    def test_w10_missing_tag(self):
        c = Cycle(self, "slots")
        res = c.build(1, "b1", tags="#cycle-v2")
        self.refused(res, "W-10")
        self.assertIn("#cv2-s1", res[1])

    def test_w10_missing_thread(self):
        c = Cycle(self, "slots")
        res = c.auth("C2.B2.WP-1", "b1", "subscription", "claude-code", "opus", "studio-sshlg", "--request", "r-1",
                     "--tags", "#cycle-v2,#cv2-s1")
        self.refused(res, "W-10")
        self.assertIn("missing --thread", res[1])

    def test_w10_restart_inherits_links(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "failed", 30, 0))
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "studio-absent:l-1"))
        self.ok(c.auth("C2.B2.WP-1", "b1", "subscription", "claude-code", "opus", "studio-sshlg"))
        self.assertEqual(c.journal("authorize")[-1]["attempt"], 2)


# ---- W-12 judged gates --------------------------------------------------------------------------------------------

def verdict_doc(step="C2.B4.WP-1", family="openai", actor="j1", verdict="pass", blocking=()):
    return {"schema": "judge-verdict/1", "iteration": "cv2-g1", "step": step, "verdict": verdict,
            "blocking": list(blocking), "non_blocking": [], "call_failed": False,
            "judge": {"provider": "codex", "family": family, "model": "default", "route": "subscription",
                      "actor": actor}}


class W12(Base):
    def built(self, judge_actor="j1"):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0))
        self.ok(c.judge(1, judge_actor))
        return c

    def test_w12_gate_without_verdict(self):
        c = self.built()
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0))
        self.refused(c.g("gate", "--stage", "B4"), "W-12")

    def test_w12_same_family_judge_refused(self):
        c = self.built()
        p = c.write("v.json", verdict_doc(family="anthropic"))
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p))
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("same as builder", res[1])

    def test_w12_blocking_point_refused(self):
        c = self.built()
        p = c.write("v.json", verdict_doc(verdict="pass-with-fixes", blocking=["the seam test is missing"]))
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p))
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("blocking", res[1])

    def test_w12_builder_cannot_judge_own_work(self):
        c = self.built(judge_actor="b1")
        p = c.write("v.json", verdict_doc(actor="b1"))
        self.ok(c.rec("C2.B4.WP-1", "b1", "done", 60, 0, "--ref", p))
        self.refused(c.g("gate", "--stage", "B4"), "W-12")

    def test_w12_cross_family_pass_closes_stage(self):
        c = self.built()
        p = c.write("v.json", verdict_doc())
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p))
        self.ok(c.g("gate", "--stage", "B4"))
        self.assertEqual(c.status()["gates"]["B4"]["passed"], True)


# ---- W-13 typed gates ---------------------------------------------------------------------------------------------

class W13(Base):
    def test_w13_stage_without_gate_refused(self):
        def m(p):
            del p["gates"]["B2"]
        c = Cycle(self, "gates", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-13")
        self.assertIn("stage B2 runs steps and declares no gate", res[1])

    def test_w13_mechanical_exit_mismatch(self):
        def m(p):
            p["gates"]["K3"][0]["expect_exit"] = 1
        c = Cycle(self, "gates", mutate=m)
        res = c.g("gate", "--stage", "K3")
        self.refused(res, "W-13")
        self.assertIn("expected 1", res[1])

    def test_w13_mechanical_passes_and_journals_its_command(self):
        c = Cycle(self, "gates")
        self.ok(c.g("gate", "--stage", "K3"))
        g = c.journal("gate")[-1]["gates"][0]
        self.assertEqual((g["exit"], g["expect_exit"]), (0, 0))
        self.assertEqual(len(g["output_sha256"]), 64)

    def test_w13_mechanical_command_may_call_the_guard(self):
        # D1's gate is `cycle_guard.py plan freeze --check-only` on the same directory: the gate must not hold
        # the journal lock while it runs.
        def m(p):
            p["gates"]["K3"] = [{"type": "mechanical", "repo": "TP", "timeout_s": 30,
                                 "command": [sys.executable, GUARD, "plan", "freeze", "--dir", "cycle",
                                             "--check-only"], "expect_exit": 0}]
        c = Cycle(self, "gates", mutate=m)
        res = c.g("gate", "--stage", "K3", "--repo", f"TP={c.tmp}")
        self.ok(res)

    def test_w8_step_authorized_while_mechanical_gate_runs_keeps_stage_open(self):
        import time

        def m(p):
            p["gates"]["B2"] = [{"type": "mechanical", "repo": "TP", "timeout_s": 30,
                                 "command": [sys.executable, "-c", "import time; time.sleep(3)"], "expect_exit": 0}]
        c = Cycle(self, "gates", mutate=m)
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "failed", 60, 0))
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "studio-absent:l-1"))
        p = subprocess.Popen([sys.executable, GUARD, "gate", "--dir", c.dir, "--stage", "B2"], cwd=c.tmp, env=c.env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1)
        self.ok(c.build(1, "b2"))  # a restart while the gate's command runs
        out, err = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 3, out + err)
        self.assertIn("refused: W-8", out)

    def test_w13_mechanical_command_not_in_plan_refused(self):
        c = Cycle(self, "gates")
        p = c.plan()
        p["gates"]["K3"][0]["command"] = ["python3", "-c", "print('edited')"]
        c.write_plan(p)
        res = c.g("gate", "--stage", "K3")
        self.refused(res, "W-13")
        self.assertIn("frozen plan only", res[1])

    def test_w13_not_final_verdict_closes_l5_but_blocks_acceptance(self):
        c = Cycle(self, "gates")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "cut", 900, 2.5, "--ref", "fable/verdict.json@gen-9", "--finish",
                      "length"))
        self.ok(c.auth("C5.L5.verdict", "opus-1", "subscription", "claude-code", "opus", "macbook",
                       "--fallback-from", "C5.L5.verdict"))
        self.ok(c.rec("C5.L5.verdict", "opus-1", "done", 300, 0))
        c.write("verdict-not-final.json", {"schema": "cycle-verdict/1", "final": False})
        code, out, _ = c.g("gate", "--stage", "L5")
        self.assertEqual(code, 0, out)
        self.assertIn("not final", out)
        self.assertEqual(c.status()["acceptance_blocked"], ["L5"])

    def test_w13_journaled_fallback_event_alone_does_not_close_l5(self):
        c = Cycle(self, "gates")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "failed", 10, 0))
        self.ok(c.g("record", "--event", "fallback", "--step", "C5.L5.verdict", "--actor", "anyone"))
        c.write("verdict-not-final.json", {"schema": "cycle-verdict/1", "final": False})
        self.refused(c.g("gate", "--stage", "L5"), "W-13")

    def test_w13_failed_fallback_does_not_close_l5(self):
        c = Cycle(self, "gates")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "failed", 10, 0))
        self.ok(c.auth("C5.L5.verdict", "opus-1", "subscription", "claude-code", "opus", "macbook",
                       "--fallback-from", "C5.L5.verdict"))
        self.ok(c.rec("C5.L5.verdict", "opus-1", "failed", 60, 0))
        c.write("verdict-not-final.json", {"schema": "cycle-verdict/1", "final": False})
        self.refused(c.g("gate", "--stage", "L5"), "W-13")

    def test_w13_final_verdict_receipt_closes_l5(self):
        c = Cycle(self, "gates")
        self.ok(c.verdict("v1"))
        p = c.write("verdict.json", {"role": "verdict", "generation": "gen-1", "finish": "stop"})
        self.ok(c.rec("C5.L5.verdict", "v1", "done", 300, 2.0, "--ref", f"{p}@gen-1"))
        self.ok(c.g("gate", "--stage", "L5"))
        self.assertEqual(c.status()["acceptance_blocked"], [])

    def test_w13_final_verdict_without_receipt_refused(self):
        c = Cycle(self, "gates")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "done", 300, 2.0, "--ref", "missing.json@gen-1"))
        self.refused(c.g("gate", "--stage", "L5"), "W-13")


# ---- the plan: envelope, amend, freeze ----------------------------------------------------------------------------

class Plan(Base):
    def test_plan_envelope_step_after_d3_refused(self):
        def m(p):
            p["steps"].append({"id": "C2.B2.WP-1", "stage": "B2", "role": "builder", "route": "subscription",
                               "provider": "claude-code", "model": "opus", "machine": "studio-sshlg",
                               "budget": {"usd": 0, "attempts": 1, "minutes": 60}, "plan_item": "P1"})
            p["gates"]["B2"] = [{"type": "mechanical", "repo": "TP", "command": ["true"], "expect_exit": 0}]
        c = Cycle(self, "envelope", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-1")
        self.assertIn("envelope holds step C2.B2.WP-1", res[1])

    def test_plan_amend_envelope_into_full_plan(self):
        c = Cycle(self, "envelope")
        p = c.plan()
        p["kind"] = "full"
        p["steps"].append({"id": "C1.D4.plan", "stage": "D4", "role": "planner", "route": "subscription",
                           "provider": "claude-code", "model": "opus", "machine": "macbook",
                           "budget": {"usd": 0, "attempts": 2, "minutes": 60}, "plan_item": "P1"})
        p["gates"]["D4"] = [{"type": "mechanical", "repo": "TP", "command": ["true"], "expect_exit": 0}]
        c.write_plan(p)
        self.refused(c.auth("C1.D4.plan", "pl", "subscription", "claude-code", "opus", "macbook"), "W-1")
        self.ok(c.g("plan", "amend", "--reason", "D4 full plan", "--by", "lead"))
        self.ok(c.auth("C1.D4.plan", "pl", "subscription", "claude-code", "opus", "macbook"))

    def test_plan_amend_lowers_reserve_refused(self):
        c = Cycle(self, "two-roles")
        p = c.plan()
        p["steps"][2]["budget"]["usd"] = 5
        p["reserve"]["C5.L5.verdict"]["usd"] = 5
        c.write_plan(p)
        self.ok(c.g("plan", "check"))
        res = c.g("plan", "amend", "--reason", "cheaper", "--by", "lead")
        self.refused(res, "W-7")
        self.assertIn("lowers reserve", res[1])

    def test_plan_amend_raises_token_limit_refused(self):
        c = Cycle(self, "two-roles")
        p = c.plan()
        p["steps"][0]["budget"]["max_tokens"] = 48000
        c.write_plan(p)
        self.refused(c.g("plan", "amend", "--reason", "more room", "--by", "lead"), "W-3")

    def test_plan_amend_widening_exception_refused(self):
        c = Cycle(self, "reserve")
        p = c.plan()
        p["exceptions"][0].update(requests=9, role="spec-author")
        c.write_plan(p)
        res = c.g("plan", "amend", "--reason", "more", "--by", "lead")
        self.refused(res, "W-3")
        self.assertIn("covers rule W-3 role spec-author", res[1])
        p["exceptions"][0].update(requests=1, role="verdict", by="someone else")
        c.write_plan(p)
        self.ok(c.g("plan", "check"))
        res = c.g("plan", "amend", "--reason", "more", "--by", "lead")
        self.refused(res, "W-3")
        self.assertIn("changes exception E-1", res[1])

    def test_plan_freeze_needs_lessons_read(self):
        c = Cycle(self, "slots", freeze=False)
        os.remove(os.path.join(c.dir, "lessons-read.json"))
        self.refused(c.g("plan", "freeze", "--check-only"), "W-1")
        self.refused(c.g("plan", "freeze"), "W-1")
        self.assertEqual(c.journal("plan-frozen"), [])

    def test_plan_schema_error_exit_2(self):
        def m(p):
            p["schema"] = "cycle-route/1"
        c = Cycle(self, "slots", mutate=m, freeze=False)
        code, _, err = c.g("plan", "check")
        self.assertEqual(code, 2)
        self.assertIn("route-plan/1", err)

    def test_plan_fixtures_match_the_shipped_schema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed; plan check covers the rules")
        with open(os.path.join(ROOT, "plugins/task-pipeline/skills/task-pipeline/templates/route-plan.schema.json"),
                  encoding="utf-8") as fh:
            schema = json.load(fh)
        for name in ("min", "two-roles", "slots", "gates", "envelope", "reserve"):
            with open(os.path.join(FIX, name, "route-plan.json"), encoding="utf-8") as fh:
                jsonschema.validate(json.load(fh), schema)
        bad = {"schema": "route-plan/1", "iteration": "x", "kind": "full", "budget": {"usd": 1}, "steps": [], "gates": {}}
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(bad, schema)

    def test_plan_every_fixture_passes(self):
        for name in ("min", "two-roles", "slots", "gates", "envelope"):
            code, out, err = run(["plan", "check", "--dir", os.path.join(FIX, name)])
            self.assertEqual(code, 0, f"{name}: {out}{err}")
        for name in ("reserve", "e1", "e1-used"):  # an exception binds only in a checkout with the registry (D-60)
            self.ok(Cycle(self, name, freeze=False).g("plan", "check"))


# ---- D-60 the committed registry binds an exception; the WP-13 E-1 fixtures ---------------------------------------

E1 = ("--step", "C5.L5.verdict", "--actor", "acc-3", "--route", "tokens", "--provider", "openrouter",
      "--model", SPEC_MODEL, "--machine", "macbook")


class E1Fixtures(Base):
    """Spec section 7 WP-13: the E-1 fixtures, each a frozen plan and a journal holding cv2-i0's three spec requests,
    read through `authorize --dry-run` in a checkout whose origin holds the registry (E-1 for cv2-i0 only)."""

    def dry(self, fixture, *extra, step=None):
        c = Cycle(self, fixture, freeze=False, checkout=True)
        before = sorted(os.listdir(c.dir))
        args = list(E1)
        if step:
            args[1] = step
        res = c.g("authorize", *args, "--dry-run", *extra)
        self.assertEqual(sorted(os.listdir(c.dir)), before, "a dry run writes nothing")
        return res

    def test_e1_without_exception_refused_by_the_iteration_cap(self):
        res = self.dry("e1")
        self.refused(res, "W-3")
        self.assertTrue(res[1].startswith("refused: W-3 the iteration already has 3 token requests"), res[1])

    def test_e1_named_allows_the_one_verdict(self):
        out = self.ok(self.dry("e1", "--exception", "E-1"))
        self.assertIn("exception E-1", out)

    def test_e1_used_up(self):
        res = self.dry("e1-used", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertTrue(res[1].startswith("refused: W-3 exception E-1 is used up"), res[1])

    def test_e1_covers_only_the_verdict_role(self):
        res = self.dry("e1", "--exception", "E-1", step="C1.D3.spec")
        self.refused(res, "W-3")
        self.assertTrue(res[1].startswith("refused: W-3 exception E-1 covers rule W-3 role verdict"), res[1])

    def test_e1_other_iteration_refused(self):
        res = self.dry("e1-other-iteration", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("exception E-1 is for iteration cv2-i0", res[1])

    def test_e1_rebound_refused_by_the_registry(self):
        # The plan's iteration and its E-1 entry both rewritten to cv2-i1: the plan alone agrees with itself, the
        # committed registry (E-1 for cv2-i0) does not (D-60).
        c = Cycle(self, "e1-rebound", freeze=False, checkout=True)
        code, out, _ = run(["plan", "check", "--dir", c.dir])
        self.assertEqual(code, 3, out)
        self.assertIn("refused: W-3 exception E-1: the plan's iteration 'cv2-i1' differs from the registry's "
                      "'cv2-i0'", out)
        res = self.dry("e1-rebound", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertTrue(res[1].startswith("refused: W-3 exception E-1: the plan's iteration 'cv2-i1' differs from "
                                          "the registry's 'cv2-i0'"), res[1])

    def test_e1_rebound_freeze_refused(self):
        c = Cycle(self, "e1-rebound", freeze=False, checkout=True)
        os.remove(os.path.join(c.dir, "journal.jsonl"))
        self.refused(c.g("plan", "freeze"), "W-3")
        self.assertEqual(c.journal("plan-frozen"), [])

    def test_exception_on_a_subscription_request_refused(self):
        c = Cycle(self, "reserve")
        res = c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("not on tokens", res[1])

    def test_exception_not_in_plan_refused(self):
        res = self.dry("e1", "--exception", "E-9")
        self.refused(res, "W-3")
        self.assertIn("exception E-9 is not in the frozen route plan", res[1])


class Registry(Base):
    """D-60: the registry counts only when tracked, clean against HEAD and merged on origin's default branch."""

    def setup_e1(self):
        c = Cycle(self, "e1", freeze=False, checkout=True)
        return c, os.path.join(c.repo, "tools", "cycle", "exceptions.json")

    def edit_registry(self, path, **entry):
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        doc["exceptions"]["E-1"].update(entry)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1)

    def test_registry_absent_refused(self):
        c = Cycle(self, "e1", freeze=False, checkout=False)  # no Git checkout around the cycle directory
        res = c.g("authorize", *E1, "--dry-run", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("no committed registry", res[1])
        self.refused(c.g("plan", "check"), "W-3")

    def test_registry_untracked_refused(self):
        tmp = tempfile.mkdtemp(prefix="cycle-guard-")
        self.addCleanup(shutil.rmtree, tmp, True)
        repo = git_checkout(tmp, registry=None)
        shutil.copy(REGISTRY, os.path.join(repo, "tools", "cycle", "exceptions.json"))
        d = os.path.join(repo, "docs", "cycles", "e1")
        shutil.copytree(os.path.join(FIX, "e1"), d)
        code, out, _ = run(["plan", "check", "--dir", d])
        self.assertEqual(code, 3, out)
        self.assertIn("is not tracked", out)

    def test_registry_local_edit_grants_nothing(self):
        c, path = self.setup_e1()
        self.edit_registry(path, granted_by="a local hand")
        res = c.g("authorize", *E1, "--dry-run", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("uncommitted changes", res[1])

    def test_registry_unmerged_commit_grants_nothing(self):
        c, path = self.setup_e1()
        self.edit_registry(path, iteration="cv2-i1")
        git(c.repo, "commit", "--quiet", "-am", "rebind E-1 locally")
        res = c.g("authorize", *E1, "--dry-run", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("differs from origin's main", res[1])

    def test_registry_local_set_head_grants_nothing(self):
        # The default branch is origin's own answer: pointing the local origin/HEAD at an unmerged branch that
        # rebinds E-1 to cv2-i1 does not make the e1-rebound plan pass (blind round, finding 1).
        c = Cycle(self, "e1-rebound", freeze=False, checkout=True)
        path = os.path.join(c.repo, "tools", "cycle", "exceptions.json")
        git(c.repo, "checkout", "--quiet", "-b", "rebind")
        self.edit_registry(path, iteration="cv2-i1")
        git(c.repo, "commit", "--quiet", "-am", "rebind E-1")
        git(c.repo, "push", "--quiet", "origin", "rebind")
        git(c.repo, "fetch", "--quiet", "origin")
        git(c.repo, "remote", "set-head", "origin", "rebind")
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("differs from origin's main", res[1])

    def test_registry_local_replace_grants_nothing(self):
        # A local `git replace` of origin's tip by a commit that rebinds E-1 must not stand in for origin (blind
        # round 2, finding 1).
        c = Cycle(self, "e1-rebound", freeze=False, checkout=True)
        path = os.path.join(c.repo, "tools", "cycle", "exceptions.json")
        tip = git(c.repo, "rev-parse", "HEAD").strip()
        self.edit_registry(path, iteration="cv2-i1")
        git(c.repo, "commit", "--quiet", "-am", "rebind E-1")
        git(c.repo, "replace", tip, git(c.repo, "rev-parse", "HEAD").strip())
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("differs from origin's main", res[1])

    def test_registry_origin_unreachable_refused(self):
        c, _ = self.setup_e1()
        git(c.repo, "remote", "set-url", "origin", os.path.join(c.tmp, "gone.git"))
        res = c.g("authorize", *E1, "--dry-run", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("an unreachable origin grants nothing", res[1])

    def test_registry_without_the_entry_refused(self):
        c, path = self.setup_e1()
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        doc["exceptions"] = {"E-2": doc["exceptions"]["E-1"]}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        git(c.repo, "commit", "--quiet", "-am", "rename")
        git(c.repo, "push", "--quiet", "origin", "main")
        res = c.g("authorize", *E1, "--dry-run", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("is not in the committed registry", res[1])

    def test_registry_field_mismatch_refused(self):
        c, path = self.setup_e1()
        self.edit_registry(path, owner_word="00000000")
        git(c.repo, "commit", "--quiet", "-am", "another owner word")
        git(c.repo, "push", "--quiet", "origin", "main")
        res = c.g("authorize", *E1, "--dry-run", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("the plan's owner_word '4792b2a2' differs from the registry's '00000000'", res[1])


# ---- the CLI: record, import, status, usage -----------------------------------------------------------------------

class Cli(Base):
    def test_record_event_needs_no_plan_step(self):
        c = Cycle(self, "slots")
        self.ok(c.g("record", "--event", "repair", "--step", "watch.peer.watcher", "--actor", "ceo", "--outcome",
                    "restart", "--session", "s-1", "--ref", "rung 2"))
        e = c.journal("repair")[0]
        self.assertEqual((e["step"], e["session"], e["outcome"]), ("watch.peer.watcher", "s-1", "restart"))
        self.assertEqual(c.journal("refuse"), [])

    def test_record_event_outside_the_set_is_usage(self):
        c = Cycle(self, "slots")
        code, _, _ = c.g("record", "--event", "authorize", "--step", "x", "--actor", "a")
        self.assertEqual(code, 2)

    def test_record_import_once(self):
        c = Cycle(self, "slots")
        w = os.path.join(c.tmp, "journal.watcher.jsonl")
        with open(w, "w") as fh:
            fh.write(json.dumps({"at": "2026-11-29T19:00:00Z", "event": "heartbeat-miss", "step": "C2.B2.WP-1",
                                 "actor": "watcher", "outcome": "minutes-80"}) + "\n")
            fh.write(json.dumps({"at": "2026-11-29T19:05:00Z", "event": "repair", "step": "watch.peer.ceo",
                                 "actor": "watcher", "outcome": "repair-request"}) + "\n")
        self.ok(c.g("record", "--import", w))
        out = self.ok(c.g("record", "--import", w))
        self.assertIn("imported: 0 new of 2", out)
        self.assertEqual(len([e for e in c.journal() if e.get("imported_from")]), 2)

    def test_record_import_bad_line_imports_nothing(self):
        c = Cycle(self, "slots")
        w = os.path.join(c.tmp, "journal.watcher.jsonl")
        with open(w, "w") as fh:
            fh.write(json.dumps({"event": "repair", "step": "s"}) + "\n{not json\n")
        code, _, _ = c.g("record", "--import", w)
        self.assertEqual(code, 2)
        self.assertEqual([e for e in c.journal() if e.get("imported_from")], [])

    def test_status_json(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        st = c.status()
        self.assertEqual((st["schema"], st["frozen"], st["plan_intact"]), ("cycle-status/1", True, True))
        self.assertEqual(st["budget"]["usd"]["held"], 15)
        self.assertEqual(st["token_requests"]["by_role"], {"spec-author": 1})
        self.assertEqual(st["closed_actors"], ["a1"])

    def test_dry_run_writes_nothing(self):
        c = Cycle(self, "slots")
        before = c.journal()
        out = self.ok(c.build(1, "b1", "--dry-run"))
        self.assertTrue(out.startswith("would authorize: C2.B2.WP-1"), out)
        self.assertEqual(c.journal(), before)
        self.assertFalse(os.path.exists(os.path.join(c.dir, "reservations.json")))

    def test_usage_exit_2(self):
        self.assertEqual(run(["authorize", "--step", "x"])[0], 2)
        c = Cycle(self, "slots")
        self.assertEqual(c.g("status", "--jso")[0], 2)  # no abbreviated flags
        self.assertEqual(c.g("record", "--step", "C2.B2.WP-1", "--actor", "a", "--outcome", "done",
                             "--seconds", "nan", "--cost-usd", "0")[0], 2)

    def test_torn_journal_line_stops_the_cycle(self):
        c = Cycle(self, "slots")
        with open(os.path.join(c.dir, "journal.jsonl"), "a") as fh:
            fh.write("{torn\n")
        self.assertEqual(c.build(1, "b1")[0], 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
