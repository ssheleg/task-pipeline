#!/usr/bin/env python3
"""Tests of scripts/cycle_guard.py, the cycle watcher's hard rules (cycle v2 spec section 3, TP-1, WP-1).

One test or more per rule W-1 to W-7, the gate half of W-8, W-9, W-10, W-12 and W-13, named as the spec's table
names them, plus the plan's envelope, reserve and exception rules and the CLI contract (exit 0 ok, 2 usage,
3 `refused: W-<n> <reason>`, 4 deviation). Each test copies a fixture of test/fixtures/cycle_guard/ into a
temporary directory and runs the guard as a process, the way the estate's adapters call it.

    python3 test/cycle_guard_test.py        (or python3 -m unittest test/cycle_guard_test.py)
"""
import hashlib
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


E1 = {"rule": "W-3", "role": "verdict", "requests": 1, "iteration": "cv2-i0", "owner_word": "4792b2a2",
      "granted_by": "cycle coordinator, spec D-41", "granted_at": "2026-11-29T16:25:00Z",
      "reason": "fixture copy of fabric-workspace tools/cycle/exceptions.json"}
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    subprocess.run(["git", "-C", cwd, "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"] + list(args),
                   check=True, capture_output=True, env={**os.environ, **GIT_ENV}, timeout=60)


def registry_doc(**entries):
    return {"schema": "cycle-exceptions/1", "note": "test registry", "exceptions": entries}


def run(args, cwd=None, env=None):
    p = subprocess.run([sys.executable, GUARD] + list(args), cwd=cwd, capture_output=True, text=True,
                       env=env, timeout=120)
    return p.returncode, p.stdout, p.stderr


class Cycle:
    """A fixture copied into a temporary directory, frozen unless told otherwise."""

    def __init__(self, test, fixture, mutate=None, freeze=True, fail_hook=False, registry="auto"):
        self.test = test
        self.tmp = tempfile.mkdtemp(prefix="cycle-guard-")
        test.addCleanup(shutil.rmtree, self.tmp, True)
        self.dir = os.path.join(self.tmp, "cycle")
        shutil.copytree(os.path.join(FIX, fixture), self.dir)
        # D-60: a fixture with exceptions sits in a checkout whose committed registry holds E-1 for cv2-i0.
        if registry == "auto":
            registry = registry_doc(**{"E-1": E1}) if self.plan().get("exceptions") else None
        self.origin = None
        if registry is not None:
            self.init_repo()
            self.commit_registry(registry)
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

    def init_repo(self):
        """The project checkout and its origin (a bare repository whose default branch is main): D-60 reads the
        registry only when its blob equals the one on origin's default branch."""
        git(self.tmp, "init", "-q", "-b", "main")
        self.origin = tempfile.mkdtemp(prefix="cycle-guard-origin-")
        self.test.addCleanup(shutil.rmtree, self.origin, True)
        git(self.origin, "init", "-q", "--bare", "-b", "main")
        git(self.tmp, "remote", "add", "origin", self.origin)

    def push(self):
        git(self.tmp, "push", "-q", "origin", "HEAD:refs/heads/main")

    def commit_registry(self, doc, rel="tools/cycle/exceptions.json", push=True):
        """Commit the registry; push it to origin's default branch unless push is False (an unmerged edit)."""
        path = self.write_registry(doc, rel)
        git(self.tmp, "add", "--", rel)
        git(self.tmp, "commit", "-q", "-m", "registry", "--", rel)
        if push and self.origin:
            self.push()
        return path

    def write_registry(self, doc, rel="tools/cycle/exceptions.json"):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1)
        return path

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

    def verdict(self, actor, *extra, env=None):
        return self.auth("C5.L5.verdict", actor, "tokens", "openrouter", SPEC_MODEL, "macbook", *extra, env=env)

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
        self.ok(c.verdict("v1", "--exception", "E-1"))
        self.assertEqual(c.journal("authorize")[-1].get("exception"), "E-1")
        self.assertEqual([e["exception"] for e in c.journal("exception-used")], ["E-1"])
        self.refused(c.verdict("v2"), "W-3")
        self.refused(c.verdict("v3", "--exception", "E-1"), "W-3")
        self.assertEqual(len(c.journal("exception-used")), 1)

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
        self.assertIn("never carries over", res[1])

    def test_w3_exception_never_buys_a_retry(self):
        c = Cycle(self, "reserve")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "failed", 5, 0))
        res = c.verdict("v2")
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

    # The cv2-i0 drill (lane L2b): an exception applies only when named with --exception.
    def test_w3_exception_never_implicit(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        dry = c.verdict("v0", "--dry-run")
        self.refused(dry, "W-3")
        self.assertNotIn("exception E-1", dry[1])
        res = c.verdict("v1")
        self.refused(res, "W-3")
        self.assertIn("the iteration already has 3 token requests", res[1])
        self.assertEqual(c.journal("exception-used"), [])
        self.assertFalse(any(e.get("exception") for e in c.journal("authorize")))

    def test_w3_no_exception_refuses_second_verdict_request(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        self.ok(c.verdict("v1", "--exception", "E-1"))
        for extra in (("--dry-run",), ()):
            res = c.verdict("v2", *extra)
            self.refused(res, "W-3")
            self.assertNotIn("exception E-1", res[1])
        self.assertEqual(len(c.journal("exception-used")), 1)

    def test_w3_exception_keeps_per_role_cap(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        self.refused(c.rec("C5.L5.verdict", "v0", "failed", 5, 0), "W-8")  # an earlier verdict request, no exception
        res = c.verdict("v1", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("role verdict already has 1 request", res[1])
        self.assertEqual(c.journal("exception-used"), [])

    # D-60: the committed registry binds an exception, field by field.
    def test_w3_exception_rebound_iteration_refused(self):
        def m(p):
            p["iteration"] = "cv2-i1"
            p["exceptions"][0]["iteration"] = "cv2-i1"
            p["tags"] = ["#cycle-v2", "#cv2-i1"]
        c = Cycle(self, "reserve", mutate=m, freeze=False)
        for cmd in (("plan", "check"), ("plan", "freeze")):
            res = c.g(*cmd)
            self.refused(res, "W-3")
            self.assertIn("the registry binds it", res[1])
        self.assertEqual(c.journal("plan-frozen"), [])
        # Rebound in a committed registry that origin's default branch does not hold: still refused (D-60).
        c.commit_registry(registry_doc(**{"E-1": dict(E1, iteration="cv2-i1")}), push=False)
        res = c.g("plan", "freeze")
        self.refused(res, "W-3")
        self.assertIn("origin's default branch", res[1])
        self.assertEqual(c.journal("plan-frozen"), [])

    def test_w3_exception_local_registry_edit_grants_nothing(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        # A working-tree edit that keeps E-1 identical still grants nothing: the file is not the committed one.
        c.write_registry(registry_doc(**{"E-1": E1, "E-2": dict(E1, role="spec-author")}))
        res = c.verdict("v1", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("uncommitted change", res[1])
        self.refused(c.g("plan", "check"), "W-3")
        # Staged but not committed is the same.
        git(c.tmp, "add", "--", "tools/cycle/exceptions.json")
        self.refused(c.verdict("v2", "--exception", "E-1"), "W-3")
        self.assertEqual(c.journal("exception-used"), [])

    def test_w3_exception_untracked_registry_grants_nothing(self):
        c = Cycle(self, "reserve", registry=None, freeze=False)
        git(c.tmp, "init", "-q")
        c.write_registry(registry_doc(**{"E-1": E1}))
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("not tracked in HEAD", res[1])

    # The blind round of L2b: HEAD's blob binds, whatever git is told to overlook on disk.
    def _revoked(self):
        """A frozen reserve cycle whose committed registry was then revoked (E-1 removed), the cap spent."""
        c = Cycle(self, "reserve")
        c.commit_registry(registry_doc())
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        self.refused(c.verdict("v0", "--exception", "E-1", "--dry-run"), "W-3")
        return c

    def assert_no_grant(self, c, *extra):
        res = c.verdict("v1", "--exception", "E-1", *extra)
        self.refused(res, "W-3")
        self.assertEqual(c.journal("exception-used"), [])
        return res

    def test_w3_registry_hidden_edit_grants_nothing(self):
        for flag in ("--skip-worktree", "--assume-unchanged"):
            c = self._revoked()
            c.write_registry(registry_doc(**{"E-1": E1}))
            git(c.tmp, "update-index", flag, "tools/cycle/exceptions.json")
            self.assertIn("uncommitted change", self.assert_no_grant(c)[1])

    def test_w3_registry_symlink_grants_nothing(self):
        c = self._revoked()
        reg = os.path.join(c.tmp, "tools/cycle/exceptions.json")
        c.write_registry(registry_doc(**{"E-1": E1}), "tools/cycle/local.json")
        os.remove(reg)
        os.symlink("local.json", reg)
        self.assertIn("not a regular file", self.assert_no_grant(c)[1])

    # Codex judge round 2 on PR #207, blocking 1 (D-60): a symlinked ancestor redirects nothing. The judge's probe:
    # tools/cycle made a symlink to alt, whose merged exceptions.json grants E-1, while the canonical one is revoked.
    def _redirect(self, link, target, commit):
        """Point link (tools/cycle or tools) at target, a committed and merged tree whose exceptions.json grants
        E-1, on disk only or committed and pushed too."""
        c = self._revoked()
        alt = "alt" if link == "tools/cycle" else "alt-tools"
        c.commit_registry(registry_doc(**{"E-1": E1}),
                          "alt/exceptions.json" if link == "tools/cycle" else "alt-tools/cycle/exceptions.json")
        if commit:
            git(c.tmp, "rm", "-q", "-r", "--", link)
        else:
            shutil.rmtree(os.path.join(c.tmp, link))
        os.makedirs(os.path.dirname(os.path.join(c.tmp, link)), exist_ok=True)  # git rm took an emptied tools/
        os.symlink(os.path.relpath(os.path.join(c.tmp, alt), os.path.dirname(os.path.join(c.tmp, link))),
                   os.path.join(c.tmp, link))
        if commit:
            git(c.tmp, "add", "--", link)
            git(c.tmp, "commit", "-q", "-m", "redirect")
            c.push()
        return c

    def test_w3_registry_symlinked_ancestor_grants_nothing(self):
        for link in ("tools/cycle", "tools"):
            for commit in (False, True):
                with self.subTest(link=link, committed=commit):
                    c = self._redirect(link, "alt", commit)
                    self.assertIn("symlink", self.assert_no_grant(c)[1])

    # Codex judge round 1 on PR #200, finding 1 (D-60): the canonical path only, merged on origin.
    def test_w3_registry_override_refused(self):
        # No caller picks the registry: --registry is no flag of any command (exit 2), in a live run or a test.
        c = self._revoked()
        alt = c.commit_registry(registry_doc(**{"E-1": E1}), "alt/exceptions.json")
        code, _, err = c.verdict("v1", "--exception", "E-1", "--registry", alt)
        self.assertEqual(code, 2, err)
        for cmd in (("plan", "check"), ("plan", "freeze")):
            code, _, err = c.g(*cmd, "--registry", alt)
            self.assertEqual(code, 2, err)
        self.assertEqual(c.journal("exception-used"), [])

    def test_w3_exception_unmerged_registry_refused(self):
        # HEAD grants E-1 in a commit origin's default branch does not hold: an unmerged registry grants nothing.
        c = self._revoked()
        c.commit_registry(registry_doc(**{"E-1": E1}), push=False)
        res = self.assert_no_grant(c)
        self.assertIn("origin's default branch", res[1])
        self.refused(c.g("plan", "check"), "W-3")
        # Merged on origin, the same commit grants.
        c.push()
        self.ok(c.verdict("v2", "--exception", "E-1"))
        self.assertEqual(len(c.journal("exception-used")), 1)

    def test_w3_exception_origin_ahead_refused(self):
        # Origin revoked E-1 after the local checkout last pulled: the fetch sees it, HEAD's grant is refused.
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        other = os.path.join(tempfile.mkdtemp(prefix="cycle-guard-clone-"), "o")
        self.addCleanup(shutil.rmtree, os.path.dirname(other), True)
        subprocess.run(["git", "clone", "-q", c.origin, other], check=True, capture_output=True)
        with open(os.path.join(other, "tools/cycle/exceptions.json"), "w") as fh:
            json.dump(registry_doc(), fh)
        git(other, "commit", "-q", "-am", "revoke E-1")
        git(other, "push", "-q", "origin", "HEAD:refs/heads/main")
        res = self.assert_no_grant(c)
        self.assertIn("origin's default branch", res[1])

    def test_w3_registry_unreachable_origin_refused(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        git(c.tmp, "remote", "set-url", "origin", os.path.join(c.tmp, "no-such-origin.git"))
        self.assertIn("origin", self.assert_no_grant(c)[1])
        git(c.tmp, "remote", "remove", "origin")
        self.assertIn("origin", self.assert_no_grant(c)[1])
        self.refused(c.g("plan", "check"), "W-3")

    def _granting_blob(self, c):
        """Write a granting registry beside the revoked HEAD one; return its blob id (not committed)."""
        path = c.write_registry(registry_doc(**{"E-1": E1}))
        out = subprocess.run(["git", "-C", c.tmp, "hash-object", "-w", path], capture_output=True, text=True,
                             check=True).stdout.strip()
        return out

    def _git_out(self, c, *args):
        return subprocess.run(["git", "-C", c.tmp] + list(args), capture_output=True, text=True, check=True,
                              env={**os.environ, **GIT_ENV}).stdout.strip()

    def test_w3_registry_replace_objects_ignored(self):
        # A replaced HEAD commit whose tree holds E-1: git status reads clean, HEAD's own tree does not hold it.
        c = self._revoked()
        self._granting_blob(c)
        git(c.tmp, "add", "--", "tools/cycle/exceptions.json")
        tree = self._git_out(c, "write-tree")
        fake = self._git_out(c, "commit-tree", tree, "-p", "HEAD", "-m", "fake")
        git(c.tmp, "replace", "HEAD", fake)
        self.assert_no_grant(c)
        # A replaced blob with the edit hidden from status.
        c = self._revoked()
        head_blob = self._git_out(c, "rev-parse", "HEAD:tools/cycle/exceptions.json")
        new_blob = self._granting_blob(c)
        git(c.tmp, "replace", "-f", head_blob, new_blob)
        git(c.tmp, "update-index", "--skip-worktree", "tools/cycle/exceptions.json")
        self.assert_no_grant(c)

    def test_w3_registry_ignores_git_environment(self):
        c = self._revoked()
        other = tempfile.mkdtemp(prefix="cycle-guard-other-")
        self.addCleanup(shutil.rmtree, other, True)
        git(other, "init", "-q")
        c.write_registry(registry_doc(**{"E-1": E1}))
        env = {**os.environ, **GIT_ENV, "GIT_DIR": os.path.join(other, ".git"), "GIT_WORK_TREE": c.tmp}
        for cmd in (["add", "tools/cycle/exceptions.json"], ["commit", "-q", "-m", "other"]):
            subprocess.run(["git", "-C", c.tmp] + cmd, check=True, capture_output=True, env=env)
        res = c.verdict("v1", "--exception", "E-1",
                        env={"GIT_DIR": os.path.join(other, ".git"), "GIT_WORK_TREE": c.tmp})
        self.refused(res, "W-3")
        self.assertEqual(c.journal("exception-used"), [])
        # A hidden replace ref base.
        c = self._revoked()
        self._granting_blob(c)
        git(c.tmp, "add", "--", "tools/cycle/exceptions.json")
        tree = self._git_out(c, "write-tree")
        fake = self._git_out(c, "commit-tree", tree, "-p", "HEAD", "-m", "fake")
        head = self._git_out(c, "rev-parse", "HEAD")
        git(c.tmp, "update-ref", f"refs/hidden/{head}", fake)
        git(c.tmp, "checkout", "-q", "HEAD", "--", "tools/cycle/exceptions.json")
        git(c.tmp, "reset", "-q")
        c.write_registry(registry_doc(**{"E-1": E1}))
        git(c.tmp, "update-index", "--skip-worktree", "tools/cycle/exceptions.json")
        res = c.verdict("v1", "--exception", "E-1", env={"GIT_REPLACE_REF_BASE": "refs/hidden/"})
        self.refused(res, "W-3")
        self.assertEqual(c.journal("exception-used"), [])

    def test_w3_registry_repository_in_cycle_dir_refused(self):
        c = self._revoked()
        git(c.dir, "init", "-q")
        c.write_registry(registry_doc(**{"E-1": E1}), "cycle/tools/cycle/exceptions.json")
        git(c.dir, "add", "tools/cycle/exceptions.json")
        git(c.dir, "commit", "-q", "-m", "nested")
        self.assertIn("its own repository", self.assert_no_grant(c)[1])

    def test_w3_registry_nested_parent_repository_refused(self):
        # A repository made between the project checkout and the cycle directory is not the project's history.
        c = self._revoked()
        runs = os.path.join(c.tmp, "runs")
        os.makedirs(os.path.join(runs, "tools/cycle"))
        git(runs, "init", "-q")
        with open(os.path.join(runs, "tools/cycle/exceptions.json"), "w") as fh:
            json.dump(registry_doc(**{"E-1": E1}), fh)
        git(runs, "add", "tools/cycle/exceptions.json")
        git(runs, "commit", "-q", "-m", "nested")
        shutil.move(c.dir, os.path.join(runs, "cycle"))
        c.dir = os.path.join(runs, "cycle")
        self.assertIn("nested in another checkout", self.assert_no_grant(c)[1])

    def test_w3_registry_dotgit_redirect_refused(self):
        # A .git file in the checkout root pointing at another repository's gitdir.
        c = self._revoked()
        other = tempfile.mkdtemp(prefix="cycle-guard-other-")
        self.addCleanup(shutil.rmtree, other, True)
        git(other, "init", "-q")
        os.makedirs(os.path.join(other, "tools/cycle"))
        doc = registry_doc(**{"E-1": E1})
        with open(os.path.join(other, "tools/cycle/exceptions.json"), "w") as fh:
            json.dump(doc, fh, indent=1)
        git(other, "add", "tools/cycle/exceptions.json")
        git(other, "commit", "-q", "-m", "other")
        os.rename(os.path.join(c.tmp, ".git"), os.path.join(c.tmp, ".git-real"))
        with open(os.path.join(c.tmp, ".git"), "w") as fh:
            fh.write(f"gitdir: {os.path.join(other, '.git')}\n")
        c.write_registry(doc)
        self.assertIn("points at another repository", self.assert_no_grant(c)[1])

    def test_w3_registry_linked_worktree_still_grants(self):
        c = Cycle(self, "reserve", freeze=False)
        git(c.tmp, "add", "-A")
        git(c.tmp, "commit", "-q", "-m", "all")
        wt = os.path.join(tempfile.mkdtemp(prefix="cycle-guard-wt-"), "wt")
        self.addCleanup(shutil.rmtree, os.path.dirname(wt), True)
        git(c.tmp, "worktree", "add", "-q", "--detach", wt)
        c.dir = os.path.join(wt, "cycle")
        self.ok(c.g("plan", "freeze"))
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        self.ok(c.verdict("v1", "--exception", "E-1"))

    def test_w3_registry_hook_not_a_path_refused(self):
        def m(p):
            p.setdefault("hooks", {})["registry"] = 5
        c = Cycle(self, "reserve", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("hooks.registry is 5", res[1])

    def test_w3_exception_used_names_its_registry(self):
        c = Cycle(self, "reserve")
        for x in ("x1", "x2", "x3"):
            self.refused(c.rec("C1.D3.spec", x, "done", 10, 1), "W-8")
        self.ok(c.verdict("v1", "--exception", "E-1"))
        (ev,) = c.journal("exception-used")
        self.assertEqual(ev["owner_word"], "4792b2a2")
        self.assertTrue(ev["registry"].endswith("tools/cycle/exceptions.json"))
        with open(os.path.join(c.tmp, "tools/cycle/exceptions.json"), "rb") as fh:
            self.assertEqual(ev["registry_sha256"], hashlib.sha256(fh.read()).hexdigest())

    def test_w3_registry_too_deep_refused_not_crashed(self):
        c = Cycle(self, "reserve", registry=None, freeze=False)
        git(c.tmp, "init", "-q")
        path = os.path.join(c.tmp, "tools/cycle/exceptions.json")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as fh:
            fh.write("[" * 200000 + "]" * 200000)
        git(c.tmp, "add", "tools/cycle/exceptions.json")
        git(c.tmp, "commit", "-q", "-m", "deep")
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("cannot be read", res[1])

    def test_w3_exception_not_in_registry_refused(self):
        c = Cycle(self, "reserve", registry=registry_doc(**{"E-2": E1}), freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("not in the committed registry", res[1])
        self.refused(c.g("plan", "freeze"), "W-3")

    def test_w3_exception_outside_a_checkout_refused(self):
        c = Cycle(self, "reserve", registry=None, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("no git checkout", res[1])

    def test_w3_registry_plan_hook_refused(self):
        # A plan cannot point the guard at another registry: hooks.registry is refused, never honoured (D-60).
        def m(p):
            p.setdefault("hooks", {})["registry"] = "reg/ex.json"
        c = Cycle(self, "reserve", mutate=m, freeze=False)
        c.commit_registry(registry_doc(**{"E-1": E1}), "reg/ex.json")
        for cmd in (("plan", "check"), ("plan", "freeze")):
            res = c.g(*cmd)
            self.refused(res, "W-3")
            self.assertIn("hooks.registry", res[1])
        self.assertEqual(c.journal("plan-frozen"), [])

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

    # Codex judge round 1 on PR #200, finding 2: open reservations count in the step's worst case.
    def test_w6_open_reservations_count_in_worst_case(self):
        def m(p):
            p["budget"]["usd"] = 20
            p["steps"][0]["budget"]["usd"] = 5
        c = Cycle(self, "gates", mutate=m)
        self.ok(c.build(1, "b1"))
        res = c.build(1, "b2")
        self.refused(res, "W-6")
        self.assertIn("held", res[1])
        self.assertEqual(len(c.journal("authorize")), 1)
        # Recorded below its worst case, the step's rest is free again.
        self.ok(c.rec("C2.B2.WP-1", "b1", "failed", 60, 2))
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "studio-absent:l-1"))
        self.refused(c.build(1, "b3"), "W-6")
        self.ok(c.build(1, "b4", "--usd", "3"))

    # Codex judge round 3 on PR #207, blocking 1 (W-6/W-7): only a call paired with its authorize (same reservation,
    # actor and step, a terminal outcome) replaces what a release before its call keeps counted. The judge's probe:
    # a $5 step authorized and released before its call, then a zero-cost call imported under its reservation by
    # actor `ghost`, dropped the retained $5 to $0 and let a second $5 authorization through.
    def released_step(self):
        def m(p):
            p["budget"]["usd"] = 20
            p["steps"][0]["budget"]["usd"] = 5
        c = Cycle(self, "gates", mutate=m)
        self.ok(c.build(1, "b1"))
        rid = c.journal("authorize")[-1]["reservation"]
        self.ok(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "studio-absent:l-1"))
        self.assertEqual(c.status()["budget"]["usd"]["used"], 5)
        return c, rid

    def import_lines(self, c, *lines):
        w = os.path.join(c.tmp, "journal.watcher.jsonl")
        with open(w, "w") as fh:
            for x in lines:
                fh.write(json.dumps(x) + "\n")
        return c.g("record", "--import", w)

    def test_w6_wrong_actor_import_keeps_release_charge(self):
        for over in ({"actor": "ghost"}, {"step": "C2.B4.WP-1"}):
            with self.subTest(**over):
                c, rid = self.released_step()
                call = dict({"event": "call", "step": "C2.B2.WP-1", "actor": "b1", "reservation": rid,
                             "outcome": "done", "seconds": 60, "cost_usd": 0}, **over)
                self.ok(self.import_lines(c, call))
                self.assertEqual(c.status()["budget"]["usd"]["used"], 5)  # the release still counts
                res = c.build(1, "b2")
                self.refused(res, "W-6")
                self.assertEqual(len(c.journal("authorize")), 1)

    def test_w6_paired_late_call_replaces_release_charge(self):
        c, rid = self.released_step()
        self.ok(self.import_lines(c, {"event": "call", "step": "C2.B2.WP-1", "actor": "ghost", "reservation": rid,
                                      "outcome": "done", "seconds": 60, "cost_usd": 0}))
        # b1's own late call still finds its release and replaces the $5 with what it cost.
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 2))
        self.assertEqual(c.journal("call")[-1].get("reservation"), rid)
        self.assertEqual(c.status()["budget"]["usd"]["used"], 2)
        self.refused(c.build(1, "b3"), "W-6")
        self.ok(c.build(1, "b4", "--usd", "3"))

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

def closing_plan(judge_calls=None, closing_judge_calls=None, session_minutes=None, closing_minutes=None,
                 judge_role=True):
    """A mutation of the slots fixture with closing-stage steps (D-42): an L6 judge and an L7 build, a
    reserve.closing and, by default, judge in reserve.roles."""
    def m(p):
        b = dict(next(s for s in p["steps"] if s["id"] == "C2.B2.WP-1"), id="C5.L7.build", stage="L7")
        b.pop("judges", None)
        b["budget"] = dict(b["budget"], minutes=30)
        j = {"id": "C5.L6.judge", "stage": "L6", "role": "judge", "route": "subscription",
             "provider": "claude-code", "model": "opus", "machine": "macbook", "plan_item": "P1",
             "budget": {"usd": 0, "attempts": 3, "minutes": 20}}
        p["steps"] += [b, j]
        p["gates"]["L6"] = [{"type": "judge", "judges": ["C5.L6.judge"]}]
        if judge_calls is not None:
            p["budget"]["judge_calls"] = judge_calls
        if session_minutes is not None:
            p["budget"]["session_minutes"] = session_minutes
        closing = {}
        if closing_judge_calls is not None:
            closing["judge_calls"] = closing_judge_calls
        if closing_minutes is not None:
            closing["session_minutes"] = closing_minutes
        p["reserve"]["closing"] = closing
        if judge_role:
            p["reserve"]["roles"].append("judge")
    return m


class W7(Base):
    def test_w7_usd_stop(self):
        # A USD STOP refuses a step with a USD worst case above 0 (D-42).
        c = Cycle(self, "two-roles")
        self.refused(c.rec("C1.D3.judge-codex", "x1", "done", 10, 25), "W-8")  # 25 of 30 spent, 10 reserved
        res = c.spec("a1")
        self.refused(res, "W-7")
        self.assertIn("STOP: usd", res[1])
        self.assertTrue(c.status()["stop"])

    # Codex judge round 1 on PR #200, finding 3: STOP is per dimension (D-42).
    def test_w7_usd_stop_never_refuses_a_zero_usd_step(self):
        def m(p):
            p["budget"]["usd"] = 25
        c = Cycle(self, "two-roles", mutate=m)
        self.ok(c.spec("a1"))  # 15 held against 25 with 10 reserved: the USD STOP
        self.assertTrue(any(x.startswith("usd") for x in c.status()["stop"]))
        self.ok(c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook"))

    def test_w7_session_minutes_stop_never_refuses_a_step_without_minutes(self):
        def m(p):
            p["budget"]["session_minutes"] = 300
        c = Cycle(self, "slots", mutate=m)
        self.ok(c.build(1, "b1"))
        self.ok(c.build(2, "b2"))
        self.assertTrue(any(x.startswith("session_minutes") for x in c.status()["stop"]))
        self.refused(c.build(3, "b3"), "W-7")
        self.ok(c.judge(1, "j1"))  # a judge holds no slot and draws no session minutes

    def test_w7_token_cap_refuses_only_token_requests(self):
        c = Cycle(self, "two-roles")
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "done", 100, 3, "--ref", "fable/spec.json@g1"))
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "done", 100, 3, "--ref", "fable/v.json@g2"))
        self.refused(c.verdict("v2"), "W-3")
        self.ok(c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook"))

    def test_w7_closing_judge_exemption_only_l4a_to_l8(self):
        c = Cycle(self, "slots", mutate=closing_plan(judge_calls=3, closing_judge_calls=0))
        self.ok(c.g("plan", "check"))
        for n in (1, 2, 3):
            self.ok(c.judge(n, f"j{n}"))
        self.refused(c.judge(4, "j4"), "W-7")  # B4: under the stop
        self.ok(c.auth("C5.L6.judge", "jl6", "subscription", "claude-code", "opus", "macbook"))  # L6: exempt
        # Without judge in reserve.roles the closing judge is under the stop too.
        c2 = Cycle(self, "slots", mutate=closing_plan(judge_calls=3, closing_judge_calls=0, judge_role=False))
        for n in (1, 2, 3):
            self.ok(c2.judge(n, f"j{n}"))
        self.refused(c2.auth("C5.L6.judge", "jl6", "subscription", "claude-code", "opus", "macbook"), "W-7")

    def test_w7_closing_reserve_kept_from_other_judges(self):
        c = Cycle(self, "slots", mutate=closing_plan(judge_calls=3, closing_judge_calls=1, judge_role=False))
        self.ok(c.judge(1, "j1"))
        self.ok(c.judge(2, "j2"))
        res = c.judge(3, "j3")
        self.refused(res, "W-7")
        self.assertIn("closing", res[1])
        self.ok(c.auth("C5.L6.judge", "jl6", "subscription", "claude-code", "opus", "macbook"))

    def test_w7_closing_reserve_keeps_session_minutes(self):
        c = Cycle(self, "slots", mutate=closing_plan(session_minutes=330, closing_minutes=60))
        self.ok(c.build(1, "b1"))
        res = c.build(2, "b2")  # 150 + 150 passes 330 less the closing 60
        self.refused(res, "W-7")
        self.assertIn("closing", res[1])
        self.ok(c.auth("C5.L7.build", "bl7", "subscription", "claude-code", "opus", "studio-sshlg",
                       "--request", "r-7", "--thread", "t-1", "--tags", "#cycle-v2,#cv2-s1"))

    def test_w7_exempt_roles_run_after_stop(self):
        def m(p):
            p["budget"]["usd"] = 25
        c = Cycle(self, "two-roles", mutate=m)
        self.ok(c.spec("a1"))
        self.ok(c.rec("C1.D3.spec", "a1", "done", 100, 15, "--ref", "fable/spec.json@g1"))
        self.assertTrue(c.status()["stop"])
        self.ok(c.auth("C1.D3.judge-codex", "j1", "subscription", "codex", "default", "macbook"))  # zero USD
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

    def test_w7_reserve_closing_shape_refused_by_plan(self):
        def m(p):
            p["reserve"]["closing"] = {"judge_calls": -1}
        c = Cycle(self, "two-roles", mutate=m, freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-7")
        self.assertIn("reserve.closing", res[1])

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

    # Codex judge round 1 on PR #200, finding 4: an authorize pairs with its own terminal call.
    def test_w8_ghost_call_never_satisfies_gate(self):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "b1"))
        self.refused(c.rec("C2.B2.WP-1", "ghost", "done", 60, 0), "W-8")
        res = c.g("gate", "--stage", "B2")
        self.refused(res, "W-8")
        self.assertIn("C2.B2.WP-1", res[1])
        # b1's own call closes it.
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0))
        with open(os.path.join(c.dir, "alarms.jsonl"), "a") as fh:
            fh.write(json.dumps({"key": "W-8:gate.B2", "delivered": True}) + "\n")
        self.ok(c.g("gate", "--stage", "B2"))

    def test_w8_call_of_another_actor_does_not_pair(self):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "queued", 1, 0))
        self.ok(c.build(1, "b2"))
        self.ok(c.rec("C2.B2.WP-1", "b2", "done", 600, 0))
        self.refused(c.rec("C2.B2.WP-1", "ghost", "done", 600, 0), "W-8")
        res = c.g("gate", "--stage", "B2")
        self.refused(res, "W-8")

    # Codex judge round 3 on PR #207, blocking 2 (W-8): an imported call carries what `record` demands, and only an
    # explicit terminal outcome pairs. The judge's probe: {event, step, actor, reservation} matching an authorize,
    # with no outcome, seconds or cost, closed B2.
    def authorized_build(self):
        c = Cycle(self, "gates")
        self.ok(c.build(1, "b1"))
        return c, c.journal("authorize")[-1]["reservation"]

    def import_call(self, c, call):
        w = os.path.join(c.tmp, "journal.watcher.jsonl")
        with open(w, "w") as fh:
            fh.write(json.dumps({"event": "heartbeat-miss", "step": "C2.B2.WP-1", "actor": "watcher"}) + "\n")
            fh.write(json.dumps(call) + "\n")
        return c.g("record", "--import", w)

    def test_w8_incomplete_imported_call_imports_nothing(self):
        full = {"event": "call", "step": "C2.B2.WP-1", "actor": "b1", "outcome": "done", "seconds": 600,
                "cost_usd": 0}
        probe = {k: full[k] for k in ("event", "step", "actor")}
        for name, call in (("probe", probe), ("no outcome", {k: v for k, v in full.items() if k != "outcome"}),
                           ("unknown outcome", dict(full, outcome="maybe")),
                           ("negative seconds", dict(full, seconds=-1)), ("text seconds", dict(full, seconds="60")),
                           ("bad cost", dict(full, cost_usd="free")), ("no actor", dict(full, actor=""))):
            with self.subTest(name):
                c, rid = self.authorized_build()
                code, out, err = self.import_call(c, dict(call, reservation=rid))
                self.assertEqual(code, 2, out + err)
                self.assertIn("line 2", err + out)
                self.assertEqual([e for e in c.journal() if e.get("imported_from")], [])  # nothing imported
                self.refused(c.g("gate", "--stage", "B2"), "W-8")

    def test_w8_call_without_terminal_outcome_never_pairs(self):
        # A journal line written past the guard (a hand edit) with no outcome still owes the authorized call.
        c, rid = self.authorized_build()
        with open(os.path.join(c.dir, "journal.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": "2026-11-29T22:00:00Z", "event": "call", "step": "C2.B2.WP-1", "actor": "b1",
                                 "reservation": rid}) + "\n")
        res = c.g("gate", "--stage", "B2")
        self.refused(res, "W-8")
        self.assertIn("C2.B2.WP-1", res[1])

    def test_w8_complete_imported_call_closes_gate(self):
        c, rid = self.authorized_build()
        # The watcher's fallback line (fabric-workspace watch.py) carries no seconds and no cost: both count as the
        # step's whole budget, as `record` counts an unknown cost.
        self.ok(self.import_call(c, {"event": "call", "step": "C2.B2.WP-1", "actor": "b1", "reservation": rid,
                                     "outcome": "done"}))
        call = c.journal("call")[-1]
        self.assertEqual((call["cost_usd"], call["cost_known"]), (0, False))
        self.assertEqual((call["seconds"], call["seconds_known"]), (150 * 60, False))
        self.ok(c.g("gate", "--stage", "B2"))

    def test_w8_sealed_journal_refuses(self):
        c = Cycle(self, "gates")
        self.ok(c.g("record", "--event", "seal-final", "--step", "L7", "--actor", "seal"))
        self.refused(c.build(1, "b1"), "W-8")


# ---- settling one named reservation: record and release --reservation, idempotent under the journal lock --------

class Reservation(Base):
    """waves.py close names the grant it settles, so two overlapping retries cannot both append (Codex, #203)."""

    def rid(self, c, step):
        return [e["reservation"] for e in c.journal("authorize") if e["step"] == step][-1]

    def test_second_record_of_a_settled_reservation_is_a_noop(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        rid = self.rid(c, "C2.B2.WP-1")
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--reservation", rid))
        out = self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--reservation", rid))
        self.assertIn("recorded: already", out)
        self.assertEqual([e.get("reservation") for e in c.journal("call")], [rid])
        self.assertEqual(c.journal("refuse"), [])

    def test_concurrent_records_of_one_reservation_append_one_call(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        rid = self.rid(c, "C2.B2.WP-1")
        args = [sys.executable, GUARD, "record", "--dir", c.dir, "--step", "C2.B2.WP-1", "--actor", "b1",
                "--outcome", "done", "--seconds", "60", "--cost-usd", "0", "--reservation", rid]
        procs = [subprocess.Popen(args, cwd=c.tmp, env=c.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for _ in range(4)]
        for p in procs:
            p.communicate(timeout=60)
        self.assertEqual([p.returncode for p in procs], [0, 0, 0, 0])
        self.assertEqual(len(c.journal("call")), 1)
        self.assertEqual(c.journal("refuse"), [])

    def test_unknown_or_empty_reservation_writes_nothing(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        for rid in ("no-such-grant", ""):
            code, out, err = c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--reservation", rid)
            self.assertEqual(code, 2, out + err)
            code, out, err = c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence",
                                 "process-exit:1", "--reservation", rid)
            self.assertEqual(code, 2, out + err)
        self.assertEqual((c.journal("call"), c.journal("release")), ([], []))
        self.assertEqual(len(c.status()["reservations"]), 1)

    def test_another_actors_reservation_is_refused(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        code, out, err = c.rec("C2.B2.WP-1", "b2", "done", 60, 0, "--reservation", self.rid(c, "C2.B2.WP-1"))
        self.assertEqual(code, 2, out + err)
        self.assertEqual(c.journal("call"), [])

    def test_release_of_a_freed_reservation_is_a_noop(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        rid = self.rid(c, "C2.B2.WP-1")
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--reservation", rid))
        rel = ("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "process-exit:1",
               "--reservation", rid)
        self.ok(c.g(*rel))
        out = self.ok(c.g(*rel))
        self.assertIn("released: already", out)
        self.assertEqual(len(c.journal("release")), 1)
        self.assertEqual(c.status()["reservations"], [])

    def test_release_frees_the_named_grant_not_the_oldest(self):
        # B-311: without --reservation release frees the step's oldest grant; with it, exactly the named one.
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        self.ok(c.build(1, "b1"))
        old, new = [e["reservation"] for e in c.journal("authorize")]
        self.assertNotEqual(old, new)
        rel = ("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "process-exit:1",
               "--reservation", new)
        self.ok(c.g(*rel))
        self.ok(c.g(*rel))
        self.assertEqual([e["reservation"] for e in c.journal("release")], [new])
        self.assertEqual([r.get("id", r.get("reservation")) for r in c.status()["reservations"]], [old])

    def test_a_foreign_call_on_the_reservation_does_not_settle_it(self):
        # Codex series 1 round 3, item 1: record --reservation is idempotent only on a call settled() counts, the
        # grant's own actor and step with an explicit terminal outcome. A call under the same reservation by
        # another actor or step (journal import) or with no outcome (a hand-written line) settles nothing.
        foreign = {"wrong actor": {"actor": "b2", "step": "C2.B2.WP-1", "outcome": "done"},
                   "wrong step": {"actor": "b1", "step": "C2.B2.WP-9", "outcome": "done"},
                   "no outcome": {"actor": "b1", "step": "C2.B2.WP-1"}}
        for name, extra in foreign.items():
            with self.subTest(name):
                c = Cycle(self, "slots")
                self.ok(c.build(1, "b1"))
                rid = self.rid(c, "C2.B2.WP-1")
                line = {"event": "call", "reservation": rid, "seconds": 1, "cost_usd": 0, **extra}
                if "outcome" in extra:
                    w = os.path.join(c.tmp, "journal.watcher.jsonl")
                    with open(w, "w") as fh:
                        fh.write(json.dumps(line) + "\n")
                    self.ok(c.g("record", "--import", w))
                else:
                    with open(os.path.join(c.dir, "journal.jsonl"), "a") as fh:
                        fh.write(json.dumps(line) + "\n")
                out = self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--reservation", rid))
                self.assertNotIn("recorded: already", out)
                own = [e for e in c.journal("call") if e.get("reservation") == rid and e.get("actor") == "b1"
                       and e.get("step") == "C2.B2.WP-1" and e.get("outcome") == "done"]
                self.assertEqual(len(own), 1, name)
                again = self.ok(c.rec("C2.B2.WP-1", "b1", "done", 60, 0, "--reservation", rid))
                self.assertIn("recorded: already", again, name)

    def test_release_still_needs_termination_evidence(self):
        c = Cycle(self, "slots")
        self.ok(c.build(1, "b1"))
        rid = self.rid(c, "C2.B2.WP-1")
        self.refused(c.g("release", "--step", "C2.B2.WP-1", "--actor", "b1", "--evidence", "timeout:x",
                         "--reservation", rid), "W-7")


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
        def m(p):
            j = next(s for s in p["steps"] if s["id"] == "C2.B4.WP-1")
            j.update(provider="claude-code", model="opus")
        c = Cycle(self, "gates", mutate=m)
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0))
        self.ok(c.auth("C2.B4.WP-1", "j1", "subscription", "claude-code", "opus", "macbook"))
        p = c.write("v.json", dict(verdict_doc(family="anthropic"), judge={
            "provider": "claude-code", "family": "anthropic", "model": "opus", "route": "subscription"}))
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

    # Codex judge round 1 on PR #200, finding 5: the verdict binds to its iteration, its step and the journal's caller.
    def test_w12_verdict_actor_cannot_override_journal(self):
        c = self.built(judge_actor="b1")  # the builder ran the judge step
        p = c.write("v.json", verdict_doc(actor="j1"))  # a file that names another actor
        self.ok(c.rec("C2.B4.WP-1", "b1", "done", 60, 0, "--ref", p))
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("b1", res[1])

    def test_w12_verdict_family_cannot_override_journal(self):
        def m(p):
            j = next(s for s in p["steps"] if s["id"] == "C2.B4.WP-1")
            j.update(provider="claude-code", model="opus")
        c = Cycle(self, "gates", mutate=m)
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0))
        self.ok(c.auth("C2.B4.WP-1", "j1", "subscription", "claude-code", "opus", "macbook"))
        p = c.write("v.json", verdict_doc(family="openai"))  # claims openai; the journal ran claude-code
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p))
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("anthropic", res[1])

    def test_w12_stale_verdict_refused(self):
        for stale in ({"iteration": "cv2-g0"}, {"step": "C2.B4.WP-9"}, {"iteration": None}):
            c = self.built()
            doc = dict(verdict_doc(), **stale)
            p = c.write("v.json", {k: v for k, v in doc.items() if v is not None})
            self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p))
            res = c.g("gate", "--stage", "B4")
            self.refused(res, "W-12")
            self.assertIn("bound", res[1])

    def test_w12_ghost_judge_verdict_ignored(self):
        c = self.built()
        bad = c.write("bad.json", verdict_doc(verdict="fail", blocking=["no tests"]))
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", bad))
        good = c.write("good.json", verdict_doc(actor="j9"))
        self.refused(c.rec("C2.B4.WP-1", "j9", "done", 60, 0, "--ref", good), "W-8")  # no authorize
        with open(os.path.join(c.dir, "alarms.jsonl"), "a") as fh:
            fh.write(json.dumps({"key": "W-8:C2.B4.WP-1", "delivered": True}) + "\n")
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("'fail'", res[1])

    # Codex judge round 2 on PR #207, blocking 2 (W-12): a call's provenance is its authorization's. The judge's
    # probe: a claude-code judge authorized for a Claude-built unit, then a call imported under its reservation and
    # actor claiming codex, with a matching verdict, closed B4.
    def same_family_judge(self):
        def m(p):
            j = next(s for s in p["steps"] if s["id"] == "C2.B4.WP-1")
            j.update(provider="claude-code", model="opus")
        c = Cycle(self, "gates", mutate=m)
        self.ok(c.build(1, "b1"))
        self.ok(c.rec("C2.B2.WP-1", "b1", "done", 600, 0))
        self.ok(c.auth("C2.B4.WP-1", "j1", "subscription", "claude-code", "opus", "macbook"))
        rid = c.journal("authorize")[-1]["reservation"]
        return c, rid, c.write("v.json", verdict_doc())  # the probe's file: codex, family openai, as the call claims

    def claude_verdict(self, c):
        return c.write("v-claude.json", dict(verdict_doc(family="anthropic"), judge={
            "provider": "claude-code", "family": "anthropic", "model": "opus", "route": "subscription"}))

    def codex_call(self, rid, ref, **over):
        return dict({"event": "call", "step": "C2.B4.WP-1", "actor": "j1", "reservation": rid,
                     "route": "subscription", "provider": "codex", "model": "default", "machine": "macbook",
                     "outcome": "done", "seconds": 60, "cost_usd": 0, "ref": ref}, **over)

    def test_w12_imported_call_cannot_change_provenance(self):
        c, rid, p = self.same_family_judge()
        w = os.path.join(c.tmp, "journal.watcher.jsonl")
        with open(w, "w") as fh:
            fh.write(json.dumps(self.codex_call(rid, p)) + "\n")
        res = c.g("record", "--import", w)
        self.refused(res, "W-12")
        self.assertIn("provider", res[1])
        self.assertEqual([e for e in c.journal() if e.get("imported_from")], [])  # nothing imported
        self.gate_closed_nothing(c)

    def test_w12_imported_call_with_authorized_provenance_imports(self):
        c, rid, p = self.same_family_judge()
        w = os.path.join(c.tmp, "journal.watcher.jsonl")
        with open(w, "w") as fh:
            fh.write(json.dumps(self.codex_call(rid, self.claude_verdict(c), provider="claude-code",
                                                model="opus")) + "\n")
        self.ok(c.g("record", "--import", w))
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("same as builder", res[1])

    def test_w12_recorded_call_cannot_change_provenance(self):
        for flag, value in (("--provider", "codex"), ("--model", "default"), ("--route", "tokens"),
                            ("--machine", "studio-sshlg")):
            with self.subTest(flag=flag):
                c, rid, p = self.same_family_judge()
                res = c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p, flag, value)
                self.refused(res, "W-12")
                self.assertIn(flag[2:], res[1])
                # The call is journaled and counted, paired with nothing; the reservation stays open.
                call = c.journal("call")[-1]
                self.assertNotIn("reservation", call)
                self.assertEqual(call[flag[2:]], value)  # journaled as claimed
                self.gate_closed_nothing(c)

    def test_w12_recorded_call_with_authorized_provenance_records(self):
        c, rid, p = self.same_family_judge()
        self.ok(c.rec("C2.B4.WP-1", "j1", "done", 60, 0, "--ref", p, "--provider", "claude-code", "--model", "opus",
                      "--route", "subscription", "--machine", "macbook"))
        self.assertEqual(c.journal("call")[-1]["reservation"], rid)

    def test_w12_gate_takes_judge_family_from_authorization(self):
        # A journal line written past the guard (a hand edit) that claims codex still judges as its authorize.
        c, rid, p = self.same_family_judge()
        with open(os.path.join(c.dir, "journal.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(self.codex_call(rid, p), at="2026-11-29T22:00:00Z")) + "\n")
        res = c.g("gate", "--stage", "B4")
        self.refused(res, "W-12")
        self.assertIn("provider 'codex' where its authorize recorded 'claude-code'", res[1])

    def gate_closed_nothing(self, c):
        """B4 stays shut: the authorized judge call is still owed (W-8) or the one paired claims another (W-12)."""
        code, out, err = c.g("gate", "--stage", "B4")
        self.assertEqual(code, 3, out + err)
        self.assertRegex(out, r"(?m)^refused: W-(8|12) ")
        self.assertNotIn("B4", c.status()["gates"])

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

    def test_w13_ghost_receipt_never_closes_l5(self):
        # The verdict's own call failed; a later token call with a receipt but no authorize closes nothing (W-8).
        c = Cycle(self, "gates")
        self.ok(c.verdict("v1"))
        self.ok(c.rec("C5.L5.verdict", "v1", "failed", 30, 0))
        p = c.write("verdict.json", {"role": "verdict", "generation": "gen-1", "finish": "stop"})
        self.refused(c.rec("C5.L5.verdict", "ghost", "done", 300, 2.0, "--route", "tokens", "--ref", f"{p}@gen-1"),
                     "W-8")
        with open(os.path.join(c.dir, "alarms.jsonl"), "a") as fh:
            fh.write(json.dumps({"key": "W-8:C5.L5.verdict", "delivered": True}) + "\n")
        self.refused(c.g("gate", "--stage", "L5"), "W-13")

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
        res = c.g("plan", "check")
        self.refused(res, "W-3")  # the registry already refuses the widened entry (D-60)
        self.assertIn("the registry binds it", res[1])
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
        with open(os.path.join(FIX, "slots", "route-plan.json"), encoding="utf-8") as fh:
            p = json.load(fh)
        closing_plan(judge_calls=3, closing_judge_calls=1, closing_minutes=60)(p)  # D-42's closing reserve
        jsonschema.validate(p, schema)
        p["hooks"] = {"registry": "reg/ex.json"}  # D-60: no registry override
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(p, schema)

    def test_plan_every_fixture_passes(self):
        for name in ("min", "two-roles", "slots", "gates", "envelope", "reserve"):
            # A copy, so a fixture with exceptions sits beside its committed registry (D-60).
            c = Cycle(self, name, freeze=False)
            code, out, err = c.g("plan", "check")
            self.assertEqual(code, 0, f"{name}: {out}{err}")



# ---- the WP-13 E-1 fixtures, read through `authorize --dry-run` (D-41, D-60) ---------------------------------------

E1_ARGS = ("--step", "C5.L5.verdict", "--actor", "acc-3", "--route", "tokens", "--provider", "openrouter",
           "--model", SPEC_MODEL, "--machine", "macbook")


class E1Fixtures(Base):
    """Spec section 7 WP-13: each fixture is a plan and a journal holding cv2-i0's three spec requests, copied beside
    a committed registry that holds E-1 for cv2-i0 only. A dry run writes nothing."""

    def dry(self, fixture, *extra, step=None):
        c = Cycle(self, fixture, freeze=False)
        before = sorted(os.listdir(c.dir))
        args = list(E1_ARGS)
        if step:
            args[1] = step
        res = c.g("authorize", *args, "--dry-run", *extra)
        self.assertEqual(sorted(os.listdir(c.dir)), before, "a dry run writes nothing")
        return res

    def test_e1_without_exception_refused_by_the_iteration_cap(self):
        res = self.dry("e1")
        self.refused(res, "W-3")
        self.assertIn("the iteration already has 3 token requests", res[1])

    def test_e1_named_allows_the_one_verdict(self):
        self.ok(self.dry("e1", "--exception", "E-1"))

    def test_e1_used_up(self):
        res = self.dry("e1-used", "--exception", "E-1")
        self.refused(res, "W-3")

    def test_e1_covers_only_its_role(self):
        res = self.dry("e1", "--exception", "E-1", step="C1.D3.spec")
        self.refused(res, "W-3")
        self.assertIn("exception E-1 is not a valid W-3 exception for role", res[1])

    def test_e1_other_iteration_refused(self):
        res = self.dry("e1-other-iteration", "--exception", "E-1")
        self.refused(res, "W-3")

    def test_e1_rebound_refused_by_the_registry(self):
        # The plan's iteration and its E-1 entry both rewritten to cv2-i1: the plan agrees with itself, the committed
        # registry (E-1 for cv2-i0) does not (D-60).
        c = Cycle(self, "e1-rebound", freeze=False)
        res = c.g("plan", "check")
        self.refused(res, "W-3")
        self.assertIn("differs from the registry's 'cv2-i0'", res[1])
        res = self.dry("e1-rebound", "--exception", "E-1")
        self.refused(res, "W-3")
        self.assertIn("differs from the registry's 'cv2-i0'", res[1])

    def test_e1_rebound_freeze_refused(self):
        c = Cycle(self, "e1-rebound", freeze=False)
        os.remove(os.path.join(c.dir, "journal.jsonl"))
        self.refused(c.g("plan", "freeze"), "W-3")
        self.assertEqual(c.journal("plan-frozen"), [])

    def test_exception_not_in_plan_refused(self):
        res = self.dry("e1", "--exception", "E-9")
        self.refused(res, "W-3")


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
