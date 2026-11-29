#!/usr/bin/env python3
"""Tests of scripts/streams.py, one stream's ledger for waves (streams/1, `references/streams.md`).

One test or more per rule S-1 to S-6, the heartbeat ladder, the resume (the ledger, then the facts, the first step
without a result) and the four hourly measures. Each test runs the script as a process on a ledger in a temporary
directory, with $STREAMS_NOW as the clock.

    python3 test/streams_test.py        (or python3 -m unittest test/streams_test.py)
"""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "plugins/task-pipeline/skills/task-pipeline/scripts")
STREAMS = os.path.join(SCRIPTS, "streams.py")
WAVES = os.path.join(SCRIPTS, "waves.py")
T0 = datetime.datetime(2026, 11, 30, 9, 0, tzinfo=datetime.timezone.utc)


def at(minutes):
    return (T0 + datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Stream:
    def __init__(self, test, stream="S3", holder="orch-a", ttl=None):
        self.tmp = tempfile.mkdtemp(prefix="streams-")
        test.addCleanup(shutil.rmtree, self.tmp, True)
        self.test = test
        self.ledger = os.path.join(self.tmp, "streams", f"{stream}.json")
        self.stream = stream
        extra = ["--ttl-min", str(ttl)] if ttl else []
        test.assertEqual(self.s("init", "--stream", stream, "--holder", holder, *extra, t=0)[0], 0)

    def s(self, cmd, *args, t=0, script=None):
        env = dict(os.environ, STREAMS_NOW=at(t))
        argv = [sys.executable, script or STREAMS] + ([] if script is None else ["stream"])
        p = subprocess.run(argv + [cmd, "--ledger", self.ledger, *args], capture_output=True, text=True, env=env,
                           timeout=60)
        return p.returncode, p.stdout, p.stderr

    def doc(self):
        with open(self.ledger, encoding="utf-8") as fh:
            return json.load(fh)

    def step(self, sid, cls="light", *extra, holder="orch-a", t=0):
        res = self.s("step", "--holder", holder, "--id", sid, "--class", cls, *extra, t=t)
        self.test.assertEqual(res[0], 0, res)

    def dispatch(self, sid, *extra, holder="orch-a", t=0):
        return self.s("dispatch", "--holder", holder, "--step", sid, *extra, t=t)

    def result(self, intent, outcome, *extra, t=0):
        return self.s("result", "--by", "tick", "--intent", intent, "--outcome", outcome, *extra, t=t)


class Base(unittest.TestCase):
    def refused(self, res, rule):
        code, out, err = res
        self.assertEqual(code, 3, f"expected exit 3 ({rule}), got {code}: {out}{err}")
        self.assertTrue(any(ln.startswith(f"refused: {rule} ") for ln in out.splitlines()), out + err)
        return out

    def ok(self, res):
        code, out, err = res
        self.assertEqual(code, 0, out + err)
        return out


# ---- the ledger's shape and intents --------------------------------------------------------------------------------

class Ledger(Base):
    def test_one_file_per_stream_with_its_lease_and_heartbeat(self):
        st = Stream(self)
        d = st.doc()
        self.assertEqual(d["schema"], "streams/1")
        self.assertEqual(d["stream"], "S3")
        self.assertEqual((d["lease"]["holder"], d["lease"]["generation"]), ("orch-a", 1))
        self.assertEqual(d["lease"]["expires_at"], at(10))
        self.assertEqual(d["heartbeat"]["at"], at(0))
        self.assertEqual(d["breaker"], {"state": "closed"})
        self.refused(st.s("init", "--stream", "S3", "--holder", "orch-b"), "S-3")

    def test_intent_written_before_dispatch_named_stream_step_attempt(self):
        st = Stream(self)
        st.step("pr-12")
        out = self.ok(st.dispatch("pr-12"))
        self.assertIn("intent: S3-pr-12-1", out)
        t = st.doc()["steps"][0]["attempts"][0]
        self.assertEqual((t["intent"], t["outcome"], t["generation"]), ("S3-pr-12-1", None, 1))

    def test_s4_one_run_per_intent(self):
        st = Stream(self)
        st.step("pr-12")
        self.ok(st.dispatch("pr-12"))
        out = self.refused(st.dispatch("pr-12", t=1), "S-4")
        self.assertIn("S3-pr-12-1 of pr-12 is open", out)
        self.assertEqual(len(st.doc()["steps"][0]["attempts"]), 1)

    def test_s4_a_step_with_a_result_is_answered_from_it(self):
        st = Stream(self)
        st.step("pr-12", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("pr-12"))
        self.ok(st.result("S3-pr-12-1", "done", "--fact", "merged-sha:abc123", t=3))
        before = st.doc()
        out = self.ok(st.dispatch("pr-12", t=4))
        self.assertIn("done: pr-12 merged-sha:abc123", out)
        self.assertEqual(st.doc(), before)

    def test_done_needs_a_fact_of_the_steps_kind(self):
        st = Stream(self)
        st.step("pr-12", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("pr-12"))
        self.assertEqual(st.result("S3-pr-12-1", "done")[0], 2)
        self.refused(st.result("S3-pr-12-1", "done", "--fact", "version:1.2.3"), "S-4")
        self.ok(st.result("S3-pr-12-1", "done", "--fact", "merged-sha:abc"))
        self.ok(st.result("S3-pr-12-1", "done", "--fact", "merged-sha:abc"))  # the same result twice is a no-op
        self.refused(st.result("S3-pr-12-1", "failed"), "S-4")
        self.refused(st.result("S3-pr-12-9", "failed"), "S-4")

    def test_a_step_id_is_never_redeclared_differently(self):
        st = Stream(self)
        st.step("gate-1", "heavy")
        st.step("gate-1", "heavy")
        self.refused(st.s("step", "--holder", "orch-a", "--id", "gate-1", "--class", "light"), "S-4")


# ---- S-1 the heavy token -------------------------------------------------------------------------------------------

class S1(Base):
    def test_s1_heavy_step_without_token_refused(self):
        st = Stream(self)
        st.step("gate-1", "heavy")
        out = self.refused(st.dispatch("gate-1"), "S-1")
        self.assertIn("heavy token", out)
        self.assertEqual(st.doc()["steps"][0]["attempts"], [])
        self.ok(st.dispatch("gate-1", "--heavy-token", "studio-1"))
        self.assertEqual(st.doc()["steps"][0]["attempts"][0]["heavy_token"], "studio-1")

    def test_s1_load_breaker_stops_a_new_heavy_step(self):
        st = Stream(self)
        st.step("gate-1", "heavy")
        st.step("rows", "light")
        self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--load1", "40"), "S-1")
        self.ok(st.dispatch("rows", "--load1", "40"))  # a light step is not held by the load breaker
        self.ok(st.dispatch("gate-1", "--heavy-token", "studio-1", "--load1", "20"))


# ---- S-2 retries ---------------------------------------------------------------------------------------------------

class S2(Base):
    def failed(self, st, sid="gate-1", *extra, t=0, n=1):
        self.ok(st.dispatch(sid, "--heavy-token", "studio-1", *extra, t=t))
        self.ok(st.result(f"S3-{sid}-{n}", "failed", t=t + 1))

    def test_s2_unchanged_retry_refused(self):
        st = Stream(self)
        st.step("gate-1", "heavy")
        self.failed(st, "gate-1", "--head", "aaa")
        out = self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--head", "aaa", t=5), "S-2")
        self.assertIn("names no change", out)
        self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head", "aaa", t=5),
                     "S-2")
        self.ok(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head", "bbb", t=5))
        t = st.doc()["steps"][0]["attempts"][1]
        self.assertEqual((t["intent"], t["changed"]), ("S3-gate-1-2", "head"))

    def test_s2_lower_load_and_another_ground(self):
        st = Stream(self)
        st.step("gate-1", "heavy")
        self.failed(st, "gate-1", "--load1", "30", "--ground", "studio")
        self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "load", "--load1", "31", t=4),
                     "S-2")
        self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "ground", "--ground", "studio",
                                 t=4), "S-2")
        self.ok(st.dispatch("gate-1", "--heavy-token", "cloud-1", "--changed", "ground", "--ground", "cloud", t=4))

    def test_s2_waits_2_8_30_then_the_judge(self):
        st = Stream(self, ttl=1440)  # one long lease: this test is about the waits, not the heartbeat
        st.step("gate-1", "heavy")
        self.failed(st, "gate-1", "--head", "h0")
        t = 1
        for n, wait in enumerate((2, 8, 30), 1):
            out = self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head",
                                           f"h{n}", t=t + wait - 0.5), "S-2")
            self.assertIn(f"waits {wait} min", out)
            t += wait
            self.ok(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head", f"h{n}", t=t))
            self.ok(st.result(f"S3-gate-1-{n + 1}", "failed", t=t))
        out = self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head", "h9",
                                       t=t + 600), "S-2")
        self.assertIn("stream's judge", out)
        self.refused(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head", "h9",
                                 t=t + 601), "S-2")
        findings = [e for e in st.doc()["events"] if e["event"] == "finding"]
        self.assertEqual(len(findings), 1)  # written once, whatever the number of refused asks

    def test_s2_changed_without_a_failure_is_a_usage_error(self):
        st = Stream(self)
        st.step("pr-1")
        self.assertEqual(st.dispatch("pr-1", "--changed", "head", "--head", "x")[0], 2)


# ---- S-3 the lease, S-6 the takeover -------------------------------------------------------------------------------

class S3(Base):
    def test_s3_only_the_holder_dispatches(self):
        st = Stream(self)
        st.step("pr-1")
        self.refused(st.dispatch("pr-1", holder="orch-b"), "S-3")
        self.refused(st.s("lease", "--holder", "orch-b", t=5), "S-3")  # a live lease is never taken
        self.refused(st.s("heartbeat", "--holder", "orch-b", t=5), "S-3")

    def test_s3_heartbeat_renews_and_an_expired_lease_refuses_its_holder(self):
        st = Stream(self)
        st.step("pr-1")
        self.ok(st.s("heartbeat", "--holder", "orch-a", t=2))
        self.assertEqual(st.doc()["lease"]["expires_at"], at(12))
        self.refused(st.dispatch("pr-1", t=13), "S-3")

    def test_s6_takeover_needs_resume_before_dispatch(self):
        st = Stream(self)
        st.step("pr-1")
        out = self.ok(st.s("lease", "--holder", "orch-b", t=11))
        self.assertIn("generation 2", out)
        self.refused(st.dispatch("pr-1", holder="orch-b", t=11), "S-6")
        self.refused(st.dispatch("pr-1", holder="orch-a", t=11), "S-3")  # the old holder is fenced out
        self.ok(st.s("resume", "--holder", "orch-b", t=11))
        out = self.ok(st.dispatch("pr-1", holder="orch-b", t=11))
        self.assertIn("intent: S3-pr-1-1", out)
        self.assertEqual(st.doc()["steps"][0]["attempts"][0]["generation"], 2)


# ---- S-5 the breaker -----------------------------------------------------------------------------------------------

class S5(Base):
    def test_s5_two_red_of_one_cause_open_the_breaker(self):
        st = Stream(self)
        for b in ("batch-1", "batch-2", "batch-3"):
            st.step(b, "heavy")
        self.ok(st.dispatch("batch-1", "--heavy-token", "studio-1"))
        self.ok(st.result("S3-batch-1-1", "red", "--cause", "flaky-sim", t=1))
        self.ok(st.dispatch("batch-2", "--heavy-token", "studio-1", t=1))
        self.ok(st.result("S3-batch-2-1", "red", "--cause", "flaky-sim", t=2))
        self.assertEqual(st.doc()["breaker"]["state"], "open")
        out = self.refused(st.dispatch("batch-3", "--heavy-token", "studio-1", t=3), "S-5")
        self.assertIn("bisect", out)
        self.ok(st.s("breaker", "--holder", "orch-a", "--close", "bisected: sim pinned", t=4))
        self.ok(st.dispatch("batch-3", "--heavy-token", "studio-1", t=4))

    def test_s5_red_needs_a_cause_and_manual_open_refuses(self):
        st = Stream(self)
        st.step("pr-1")
        self.ok(st.dispatch("pr-1"))
        self.assertEqual(st.result("S3-pr-1-1", "red")[0], 2)
        st.step("pr-2")
        self.ok(st.s("breaker", "--holder", "orch-a", "--open", "disk under 30 GB"))
        self.refused(st.dispatch("pr-2"), "S-5")


# ---- the heartbeat ladder ------------------------------------------------------------------------------------------

class Heartbeat(Base):
    def test_ladder_alive_stale_restart_signal(self):
        st = Stream(self)
        for t, want in ((5, "alive"), (6, "stale"), (10, "restart"), (20, "signal")):
            out = json.loads(self.ok(st.s("status", "--json", t=t)))
            self.assertEqual(out["heartbeat"], want, t)
        self.assertFalse(json.loads(self.ok(st.s("status", "--json", t=10)))["lease_live"])


# ---- resume: the ledger, then the facts ----------------------------------------------------------------------------

class Resume(Base):
    def facts(self, st, doc):
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return p

    def plan3(self, st):
        for sid in ("pr-1", "pr-2", "pr-3"):
            st.step(sid, "light", "--fact", "merged-sha")

    def test_resume_continues_at_the_first_step_without_a_result(self):
        st = Stream(self)
        self.plan3(st)
        self.ok(st.dispatch("pr-1"))
        self.ok(st.result("S3-pr-1-1", "done", "--fact", "merged-sha:a1", t=2))
        self.ok(st.dispatch("pr-2", t=2))
        self.ok(st.s("lease", "--holder", "orch-b", t=15))
        f = self.facts(st, {"steps": {"pr-1": "merged-sha:a1", "pr-2": None, "pr-3": None}, "running": []})
        out = self.ok(st.s("resume", "--holder", "orch-b", "--facts", f, t=15))
        rep = json.loads(out.splitlines()[0])
        self.assertEqual((rep["verified"], rep["abandoned"], rep["next"]), (["pr-1"], ["S3-pr-2-1"], "pr-2"))
        self.assertIn("next: pr-2", out)
        out = self.ok(st.dispatch("pr-2", holder="orch-b", t=15))
        self.assertIn("intent: S3-pr-2-2", out)  # an abandoned run is rerun without naming a change

    def test_resume_never_trusts_a_result_it_cannot_read_back(self):
        st = Stream(self)
        self.plan3(st)
        self.ok(st.dispatch("pr-1"))
        self.ok(st.result("S3-pr-1-1", "done", "--fact", "merged-sha:a1", t=2))
        f = self.facts(st, {"steps": {"pr-1": None}})
        out = self.ok(st.s("resume", "--holder", "orch-a", "--facts", f, t=3))
        rep = json.loads(out.splitlines()[0])
        self.assertEqual((rep["reopened"], rep["next"]), (["pr-1"], "pr-1"))
        d = st.doc()
        self.assertIsNone(d["steps"][0]["result"])
        self.assertEqual(d["steps"][0]["unverified"][0]["fact"], "merged-sha:a1")

    def test_resume_adopts_a_fact_and_keeps_a_running_intent(self):
        st = Stream(self)
        self.plan3(st)
        self.ok(st.dispatch("pr-1"))
        self.ok(st.dispatch("pr-2", t=1))
        self.ok(st.s("lease", "--holder", "orch-b", t=12))
        f = self.facts(st, {"steps": {"pr-1": "merged-sha:a1"}, "running": ["S3-pr-2-1"]})
        out = self.ok(st.s("resume", "--holder", "orch-b", "--facts", f, t=12))
        rep = json.loads(out.splitlines()[0])
        self.assertEqual((rep["adopted"], rep["running"], rep["next"]), (["S3-pr-1-1"], ["S3-pr-2-1"], "pr-2"))
        self.assertIn("running: S3-pr-2-1", out)
        self.refused(st.dispatch("pr-2", holder="orch-b", t=12), "S-4")  # the predecessor's run is still on

    def test_resume_takes_a_fact_the_ledger_never_saw_and_ignores_another_kind(self):
        st = Stream(self)
        self.plan3(st)
        f = self.facts(st, {"steps": {"pr-1": "merged-sha:a1", "pr-2": "version:9", "pr-3": None}})
        out = self.ok(st.s("resume", "--holder", "orch-a", "--facts", f, t=1))
        rep = json.loads(out.splitlines()[0])
        self.assertEqual((rep["adopted"], rep["next"]), (["S3-pr-1-1"], "pr-2"))
        self.assertEqual(st.doc()["steps"][0]["result"]["fact"], "merged-sha:a1")

    def test_resume_reads_a_steps_own_check(self):
        st = Stream(self)
        st.step("pr-1", "light", "--fact", "merged-sha", "--check", f"{sys.executable} -c \"print('c0ffee')\"")
        st.step("pr-2", "light", "--fact", "merged-sha", "--check", f"{sys.executable} -c \"raise SystemExit(1)\"")
        out = self.ok(st.s("resume", "--holder", "orch-a", t=1))
        self.assertIn("next: pr-2", out)
        self.assertEqual(st.doc()["steps"][0]["result"]["fact"], "merged-sha:c0ffee")

    def test_resume_by_a_non_holder_refused_and_late_result_of_an_abandoned_intent_taken(self):
        st = Stream(self)
        self.plan3(st)
        self.ok(st.dispatch("pr-1"))
        self.refused(st.s("resume", "--holder", "orch-b", t=1), "S-3")
        self.ok(st.s("resume", "--holder", "orch-a", "--facts", self.facts(st, {"steps": {"pr-1": None}}), t=1))
        self.assertEqual(st.doc()["steps"][0]["attempts"][0]["outcome"], "abandoned")
        self.ok(st.result("S3-pr-1-1", "done", "--fact", "merged-sha:late", t=3))
        self.assertEqual(st.doc()["steps"][0]["result"]["fact"], "merged-sha:late")

    def test_resume_says_done_when_every_step_is_proved(self):
        st = Stream(self)
        st.step("pr-1", "light", "--fact", "merged-sha")
        out = self.ok(st.s("resume", "--holder", "orch-a", "--facts",
                           self.facts(st, {"steps": {"pr-1": "merged-sha:x"}}), t=1))
        self.assertIn("done: every step has a result", out)


# ---- the four hourly measures --------------------------------------------------------------------------------------

class Measures(Base):
    def test_four_measures_per_hour(self):
        st = Stream(self, ttl=1440)
        st.step("gate-1", "heavy")
        st.step("merge-1", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("gate-1", "--heavy-token", "studio-1", "--head", "h0", t=1))
        self.ok(st.result("S3-gate-1-1", "failed", t=2))
        self.ok(st.s("note", "--by", "tick", "--step", "merge-1", "--kind", "return", t=3))
        self.ok(st.dispatch("gate-1", "--heavy-token", "studio-1", "--changed", "head", "--head", "h1", t=5))
        self.ok(st.result("S3-gate-1-2", "done", "--fact", "gate:green", t=20))
        self.ok(st.s("note", "--by", "tick", "--step", "merge-1", "--kind", "green", t=20))
        self.ok(st.dispatch("merge-1", t=21))
        self.ok(st.result("S3-merge-1-1", "done", "--fact", "merged-sha:m1", t=27))
        m = st.doc()["measures"]["2026-11-30T09"]
        self.assertEqual((m["units_closed"], m["green_to_merged_min"], m["reruns"], m["returns_after_gate"]),
                         (2, [7.0], 1, 1))
        out = json.loads(self.ok(st.s("measures", "--hour", "2026-11-30T10", "--json", t=70)))
        self.assertEqual(out["2026-11-30T10"]["units_closed"], 0)
        text = self.ok(st.s("measures", t=70))
        self.assertIn("2026-11-30T09: units closed 2, green to merged 7.0 min", text)


# ---- waves reaches the ledger --------------------------------------------------------------------------------------

class Waves(Base):
    def test_waves_stream_runs_the_ledger(self):
        st = Stream(self)
        st.step("pr-1")
        out = self.ok(st.s("dispatch", "--holder", "orch-a", "--step", "pr-1", script=WAVES))
        self.assertIn("intent: S3-pr-1-1", out)
        self.refused(st.s("dispatch", "--holder", "orch-a", "--step", "pr-1", script=WAVES), "S-4")

    def test_unreadable_ledger_is_exit_2(self):
        st = Stream(self)
        with open(st.ledger, "w") as fh:
            fh.write("{torn")
        self.assertEqual(st.s("status")[0], 2)


# ---- round 1 of the blind review: each finding pinned ---------------------------------------------------------------

class Review1(Base):
    def facts(self, st, doc):
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return p

    def test_s2_an_abandoned_retry_never_launders_the_failure(self):
        st = Stream(self)
        st.step("a")
        self.ok(st.dispatch("a", "--head", "X"))
        self.ok(st.result("S3-a-1", "failed", t=2))
        self.ok(st.dispatch("a", "--changed", "head", "--head", "Y", t=5))
        self.ok(st.s("resume", "--holder", "orch-a", "--facts", self.facts(st, {"steps": {"a": None}}), t=5))
        self.refused(st.dispatch("a", "--head", "X", t=5), "S-2")
        self.refused(st.dispatch("a", "--changed", "head", "--head", "X", t=5), "S-2")
        self.ok(st.dispatch("a", "--changed", "head", "--head", "Z", t=5))

    def test_units_closed_counts_a_step_once(self):
        st = Stream(self)
        st.step("a", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("a"))
        self.ok(st.result("S3-a-1", "done", "--fact", "merged-sha:abc", t=1))
        self.ok(st.s("resume", "--holder", "orch-a", "--facts", self.facts(st, {"steps": {"a": None}}), t=2))
        self.ok(st.s("resume", "--holder", "orch-a", "--facts", self.facts(st, {"steps": {"a": "merged-sha:abc"}}),
                     t=3))
        m = json.loads(self.ok(st.s("measures", "--json", t=4)))
        self.assertEqual(m["2026-11-30T09"]["units_closed"], 1)

    def test_a_fenced_out_holders_late_result_settles_nothing(self):
        st = Stream(self)
        st.step("a", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("a"))
        self.ok(st.s("lease", "--holder", "orch-b", t=30))
        self.ok(st.s("resume", "--holder", "orch-b", "--facts", self.facts(st, {"steps": {"a": None}}), t=30))
        self.ok(st.dispatch("a", holder="orch-b", t=30))
        out = self.ok(st.result("S3-a-1", "done", "--fact", "merged-sha:aaa", t=31))
        self.assertIn("late fact", out)
        d = st.doc()
        self.assertIsNone(d["steps"][0]["result"])
        self.assertIsNone(d["steps"][0]["attempts"][1]["outcome"])
        self.ok(st.result("S3-a-2", "done", "--fact", "merged-sha:bbb", t=32))
        d = st.doc()
        self.assertEqual(d["steps"][0]["result"]["fact"], "merged-sha:bbb")
        self.assertEqual(d["measures"]["2026-11-30T09"]["units_closed"], 1)

    def test_resume_without_facts_keeps_an_open_intent(self):
        st = Stream(self)
        st.step("rel", "heavy")
        self.ok(st.dispatch("rel", "--heavy-token", "studio-1"))
        out = self.ok(st.s("resume", "--holder", "orch-a", t=1))
        self.assertIn("unknown: S3-rel-1", out)
        self.refused(st.dispatch("rel", "--heavy-token", "studio-1", t=1), "S-4")

    def test_s6_comes_before_a_predecessors_result(self):
        st = Stream(self)
        st.step("a", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("a"))
        self.ok(st.result("S3-a-1", "done", "--fact", "merged-sha:aaa", t=1))
        self.ok(st.s("lease", "--holder", "orch-b", t=11))
        self.refused(st.dispatch("a", holder="orch-b", t=11), "S-6")

    def test_s5_counts_reds_since_the_last_close(self):
        st = Stream(self)
        for b in ("a", "b", "c", "d"):
            st.step(b)
        for n, b in enumerate(("a", "b")):
            self.ok(st.dispatch(b, t=n))
            self.ok(st.result(f"S3-{b}-1", "red", "--cause", "flaky-x", t=n))
        self.ok(st.s("breaker", "--holder", "orch-a", "--close", "bisected", t=3))
        self.ok(st.dispatch("c", t=4))
        self.ok(st.result("S3-c-1", "red", "--cause", "flaky-x", t=4))
        self.assertEqual(st.doc()["breaker"]["state"], "closed")
        self.ok(st.dispatch("d", t=5))
        self.ok(st.result("S3-d-1", "red", "--cause", "flaky-x", t=5))
        self.assertEqual(st.doc()["breaker"]["state"], "open")

    def test_bad_ttl_and_malformed_ledger_are_usage_errors(self):
        st = Stream(self)
        for v in ("nan", "inf", "0", "-1"):
            self.assertEqual(st.s("lease", "--holder", "orch-a", "--ttl-min", v)[0], 2, v)
        d = st.doc()
        del d["lease"]["expires_at"]
        with open(st.ledger, "w") as fh:
            json.dump(d, fh)
        code, _, err = st.s("status")
        self.assertEqual(code, 2, err)
        self.assertIn("usage:", err)


class Review2(Base):
    def test_a_check_printing_non_utf8_proves_nothing(self):
        st = Stream(self)
        script = os.path.join(st.tmp, "bin.py")
        with open(script, "w") as fh:
            fh.write("import sys\nsys.stdout.buffer.write(b'\\xff\\xfeabc')\n")
        st.step("x", "light", "--fact", "sha", "--check", f"{sys.executable} {script}")
        out = self.ok(st.s("resume", "--holder", "orch-a", t=1))
        self.assertIn("next: x", out)

    def test_a_settled_attempt_without_ended_at_is_a_usage_error(self):
        st = Stream(self)
        st.step("a")
        self.ok(st.dispatch("a"))
        self.ok(st.result("S3-a-1", "failed", t=1))
        d = st.doc()
        del d["steps"][0]["attempts"][0]["ended_at"]
        with open(st.ledger, "w") as fh:
            json.dump(d, fh)
        self.assertEqual(st.dispatch("a", "--changed", "head", "--head", "x", t=5)[0], 2)

    def test_an_unreadable_result_is_held_neither_trusted_nor_rerun(self):
        st = Stream(self)
        st.step("m", "light", "--fact", "merged-sha")
        self.ok(st.dispatch("m"))
        self.ok(st.result("S3-m-1", "done", "--fact", "merged-sha:abc", t=1))
        self.ok(st.s("lease", "--holder", "orch-b", t=20))
        out = self.ok(st.s("resume", "--holder", "orch-b", t=20))
        self.assertIn("unread: m merged-sha:abc", out)
        self.refused(st.dispatch("m", holder="orch-b", t=20), "S-6")
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w") as fh:
            json.dump({"steps": {"m": "merged-sha:abc"}}, fh)
        out = self.ok(st.s("resume", "--holder", "orch-b", "--facts", p, t=21))
        self.assertIn("done: every step", out)
        self.assertIn("done: m merged-sha:abc", self.ok(st.dispatch("m", holder="orch-b", t=21)))

    def test_s1_one_token_one_open_intent_in_a_ledger(self):
        st = Stream(self)
        st.step("g1", "heavy")
        st.step("g2", "heavy")
        self.ok(st.dispatch("g1", "--heavy-token", "studio-1"))
        out = self.refused(st.dispatch("g2", "--heavy-token", "studio-1"), "S-1")
        self.assertIn("held by open intent S3-g1-1", out)
        self.ok(st.result("S3-g1-1", "done", "--fact", "gate:green", t=1))
        self.ok(st.dispatch("g2", "--heavy-token", "studio-1", t=1))

    def test_empty_ids_are_usage_errors(self):
        tmp = tempfile.mkdtemp(prefix="streams-")
        self.addCleanup(shutil.rmtree, tmp, True)
        led = os.path.join(tmp, "s.json")
        p = subprocess.run([sys.executable, STREAMS, "init", "--ledger", led, "--stream", "", "--holder", "h"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertFalse(os.path.exists(led))


class Review3(Base):
    def test_a_check_that_cannot_read_holds_a_merged_step(self):
        st = Stream(self)
        st.step("m", "light", "--fact", "merged-sha", "--check", "/no/such/gh pr view 7")
        self.ok(st.dispatch("m"))
        self.ok(st.result("S3-m-1", "done", "--fact", "merged-sha:abc", t=1))
        self.ok(st.s("lease", "--holder", "orch-b", t=20))
        out = self.ok(st.s("resume", "--holder", "orch-b", t=20))
        self.assertIn("unread: m merged-sha:abc", out)
        self.refused(st.dispatch("m", holder="orch-b", t=20), "S-6")

    def test_a_check_that_exits_non_zero_is_unreadable_and_one_printing_nothing_is_absent(self):
        st = Stream(self)
        st.step("a", "light", "--fact", "merged-sha", "--check", f"{sys.executable} -c \"raise SystemExit(1)\"")
        st.step("b", "light", "--fact", "merged-sha", "--check", f"{sys.executable} -c \"pass\"")
        for sid in ("a", "b"):
            self.ok(st.dispatch(sid))
            self.ok(st.result(f"S3-{sid}-1", "done", "--fact", "merged-sha:x", t=1))
        rep = json.loads(self.ok(st.s("resume", "--holder", "orch-a", t=2)).splitlines()[0])
        self.assertEqual((rep.get("unread"), rep["reopened"]), (["a"], ["b"]))

    def test_a_fact_kind_with_a_colon_and_a_token_on_a_light_step_are_usage_errors(self):
        st = Stream(self)
        self.assertEqual(st.s("step", "--holder", "orch-a", "--id", "m", "--fact", "merged:sha")[0], 2)
        st.step("l")
        before = st.doc()
        self.assertEqual(st.dispatch("l", "--heavy-token", "T1")[0], 2)
        self.assertEqual(st.doc(), before)

    def test_a_merge_found_by_resume_is_a_unit_not_a_merge_time(self):
        st = Stream(self, ttl=1440)
        st.step("m", "light", "--fact", "merged-sha")
        self.ok(st.s("note", "--by", "tick", "--step", "m", "--kind", "green", t=10))
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w") as fh:
            json.dump({"steps": {"m": "merged-sha:abc"}}, fh)
        self.ok(st.s("resume", "--holder", "orch-a", "--facts", p, t=40))
        m = st.doc()["measures"]["2026-11-30T09"]
        self.assertEqual((m["units_closed"], m["green_to_merged_min"]), (1, []))



class Review4(Base):
    def test_s2_a_failed_attempt_with_nothing_recorded_still_gets_its_retries_then_the_judge(self):
        # A first dispatch needs no --head, --load1 or --ground; its failure used to refuse every change as
        # "(none recorded)", so the step had no retry and never reached the judge.
        st = Stream(self, ttl=1440)
        st.step("b", "light")
        self.ok(st.dispatch("b"))
        self.ok(st.result("S3-b-1", "failed", t=1))
        self.refused(st.dispatch("b", "--changed", "head", t=4), "S-2")
        self.ok(st.dispatch("b", "--changed", "head", "--head", "h1", t=4))
        t2 = st.doc()["steps"][0]["attempts"][1]
        self.assertEqual((t2["changed"], t2["head"], t2.get("changed_unverified")), ("head", "h1", True))
        self.ok(st.result("S3-b-2", "failed", t=5))
        self.refused(st.dispatch("b", "--changed", "head", "--head", "h1", t=14), "S-2")
        self.ok(st.dispatch("b", "--changed", "head", "--head", "h2", t=14))
        self.assertNotIn("changed_unverified", st.doc()["steps"][0]["attempts"][2])
        self.ok(st.result("S3-b-3", "failed", t=15))
        self.ok(st.dispatch("b", "--changed", "ground", "--ground", "studio2", t=46))
        self.ok(st.result("S3-b-4", "failed", t=47))
        self.refused(st.dispatch("b", "--changed", "head", "--head", "h3", t=200), "S-2")
        self.assertTrue(any(e.get("event") == "finding" and e.get("step") == "b" for e in st.doc()["events"]))

    def test_resume_with_facts_keeps_an_open_attempt_whose_check_cannot_read(self):
        # A facts file that does not name the step, over a check that cannot read, proved nothing: the open attempt
        # stays open and dispatch refuses a second run (a merge redone blind).
        st = Stream(self)
        st.step("m", "light", "--fact", "merged-sha", "--check", f"{sys.executable} -c \"raise SystemExit(1)\"")
        self.ok(st.dispatch("m"))
        self.ok(st.s("lease", "--holder", "orch-b", t=15))
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w") as fh:
            json.dump({"steps": {}, "running": []}, fh)
        out = self.ok(st.s("resume", "--holder", "orch-b", "--facts", p, t=15))
        rep = json.loads(out.splitlines()[0])
        self.assertEqual((rep["abandoned"], rep.get("unknown")), ([], ["S3-m-1"]))
        self.assertIn("unknown: S3-m-1", out)
        self.refused(st.dispatch("m", holder="orch-b", t=15), "S-4")
        with open(p, "w") as fh:
            json.dump({"steps": {"m": "merged-sha:abc"}, "running": []}, fh)
        rep = json.loads(self.ok(st.s("resume", "--holder", "orch-b", "--facts", p, t=16)).splitlines()[0])
        self.assertEqual(rep["adopted"], ["S3-m-1"])

    def test_resume_abandons_an_open_attempt_only_when_a_source_read_its_fact_as_absent(self):
        st = Stream(self)
        st.step("a", "light", "--fact", "merged-sha")                                   # named absent in facts
        st.step("b", "light", "--fact", "merged-sha", "--check", f"{sys.executable} -c \"pass\"")  # check: empty
        st.step("c", "light", "--fact", "merged-sha")                                   # no source at all
        for sid in ("a", "b", "c"):
            self.ok(st.dispatch(sid))
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w") as fh:
            json.dump({"steps": {"a": None}, "running": []}, fh)
        rep = json.loads(self.ok(st.s("resume", "--holder", "orch-a", "--facts", p, t=1)).splitlines()[0])
        self.assertEqual((sorted(rep["abandoned"]), rep.get("unknown")), (["S3-a-1", "S3-b-1"], ["S3-c-1"]))


class Review5(Base):
    def test_a_facts_entry_of_another_kind_or_not_kind_value_reads_nothing(self):
        # Round 5: a facts file naming the step with `merged:<sha>` on a `merged-sha` step, or with a bare word,
        # was read as "checked, absent": a merged step reopened and an open intent abandoned, both run again.
        st = Stream(self)
        st.step("merge", "light", "--fact", "merged-sha")
        st.step("rel", "light", "--fact", "version")
        self.ok(st.dispatch("merge"))
        self.ok(st.result("S3-merge-1", "done", "--fact", "merged-sha:abc", t=1))
        self.ok(st.dispatch("rel", t=1))
        p = os.path.join(st.tmp, "facts.json")
        with open(p, "w") as fh:
            json.dump({"steps": {"merge": "merged:abc", "rel": "unknown"}, "running": []}, fh)
        rep = json.loads(self.ok(st.s("resume", "--holder", "orch-a", "--facts", p, t=2)).splitlines()[0])
        self.assertEqual((rep["reopened"], rep["abandoned"]), ([], []))
        self.assertEqual((rep.get("unread"), rep.get("unknown")), (["merge"], ["S3-rel-1"]))
        self.refused(st.dispatch("merge", t=2), "S-6")
        self.refused(st.dispatch("rel", t=2), "S-4")
        with open(p, "w") as fh:
            json.dump({"steps": {"merge": "merged-sha:abc", "rel": None}, "running": []}, fh)
        rep = json.loads(self.ok(st.s("resume", "--holder", "orch-a", "--facts", p, t=3)).splitlines()[0])
        self.assertEqual((rep["verified"], rep["abandoned"]), (["merge"], ["S3-rel-1"]))

if __name__ == "__main__":
    unittest.main(verbosity=1)
