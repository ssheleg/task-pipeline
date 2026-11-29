#!/usr/bin/env python3
"""streams.py: one stream's ledger for waves (streams/1), so another session resumes it (`references/streams.md`).

A stream orchestrator is a model session whose whole state is this file: its lease, its heartbeat, its steps with
their intents and attempts, its breaker and its results, each result a fact that can be read again. One file per
stream; every write is under an exclusive lock on <ledger>.lock and replaces the file atomically. Standard library
only, no estate knowledge: the queue, the PR state and the load arrive as arguments or as a facts file.

    init      --ledger F --stream ID --holder H [--ttl-min 10]       a new ledger; H takes the lease (generation 1)
    lease     --ledger F --holder H [--ttl-min N]                    renew, or take over a lease past its expiry
                                                                     (generation + 1, resume needed before dispatch)
    heartbeat --ledger F --holder H                                  one line every 2 minutes; renews the lease
    step      --ledger F --holder H --id S [--class heavy|light] [--fact KIND] [--check CMD ...]
                                                                     declare a step (same declaration twice is a no-op)
    dispatch  --ledger F --holder H --step S [--heavy-token T] [--head SHA] [--load1 X] [--ground G]
              [--changed head|load|ground]                           write the intent <stream>-<step>-<attempt>
                                                                     before anything runs; prints `intent: <id>`
    result    --ledger F --by A --intent I --outcome done|failed|red|cut [--fact KIND:VALUE] [--cause C]
                                                                     an attempt's outcome, pulled from the artefact
    note      --ledger F --by A --step S --kind green|return         a gate went green; a unit came back after a gate
    breaker   --ledger F --holder H (--open REASON | --close REASON)
    resume    --ledger F --holder H [--facts FILE]                   the ledger, then the facts; prints the next step
    status    --ledger F [--json]                                    lease, heartbeat ladder, breaker, next step
    measures  --ledger F [--hour YYYY-MM-DDTHH] [--json]             the four hourly measures

Rules (strategy-5h section 3.2), refused with exit 3 and one line `refused: S-<n> <reason>`:
    S-1 a heavy step (class heavy: gate, build, sign, full test suite) dispatches only with a heavy token; the load
        breaker refuses a heavy step at load1 above 32
    S-2 a retry after a failed, red or cut attempt names what changed (a new head, a lower load1, another ground) and
        the change is checked against the failed attempt; at most 3 retries, after 2, 8 and 30 minutes; the fourth
        is refused and the step goes to the stream's judge as a finding
    S-3 (--holder is unique per session: a name reused by two sessions is one holder to the fence)
        only the holder of the current, unexpired lease writes dispatches, steps, breakers, heartbeats and resumes
        (fenced by generation); a live lease of another holder is never taken. Results and notes are facts from
        the artefact and come from anyone (the tick pulls them); a result for an abandoned intent whose step has
        moved on is journaled as a late fact and settles nothing
    S-4 one run per intent: a step with an open attempt is not dispatched again; a step with a result is answered
        from it (exit 0, `done: <fact>`, nothing written)
    S-5 an open breaker refuses every dispatch; two red results of one cause open it (bisect, no third run)
    S-6 after a takeover nothing dispatches before `resume` has read the facts

Heartbeat ladder: under 6 minutes alive, from 6 stale (nudge the session), from 10 restart (the lease has expired
and another session may take it over and resume), from 20 signal (the second miss goes to the CEO).
Exit codes: 0 ok, 2 usage or an unreadable ledger, 3 refused. $STREAMS_NOW (ISO, UTC) replaces the clock for tests.
"""
import argparse
import contextlib
import datetime
import json
import math
import os
import shlex
import statistics
import subprocess
import sys
import tempfile

try:
    import fcntl
except ImportError:  # not POSIX: one writer at a time is then the host's to keep
    fcntl = None

SCHEMA = "streams/1"
CLASSES = ("heavy", "light")
OUTCOMES = ("done", "failed", "red", "cut")
FAILING = ("failed", "red", "cut")
CHANGES = ("head", "load", "ground")
BACKOFF_MIN = (2, 8, 30)  # retry k waits BACKOFF_MIN[k-1] minutes after the failed attempt ended
TTL_MIN = 10
HEARTBEAT_MIN = 2
STALE_MIN, RESTART_MIN, SIGNAL_MIN = 6, 10, 20
LOAD_HEAVY_MAX = 32.0
RED_SAME_CAUSE = 2
MERGED_KINDS = ("merged", "merged-sha")
CHECK_TIMEOUT_S = 30


class Refused(Exception):
    def __init__(self, rule, reason):
        super().__init__(reason)
        self.rule, self.reason = rule, reason


class Usage(Exception):
    pass


def now_dt():
    fixed = os.environ.get("STREAMS_NOW")
    if fixed:
        d = parse_iso(fixed)
        if d is None:
            raise Usage("$STREAMS_NOW is not an ISO time")
        return d
    return datetime.datetime.now(datetime.timezone.utc)


def iso(d):
    return d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    if not isinstance(s, str) or not s:
        return None
    try:
        d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


def minutes_between(a, b):
    return (parse_iso(b) - parse_iso(a)).total_seconds() / 60.0


def hour_of(at):
    return at[:13]


# ---- the file ------------------------------------------------------------------------------------------------------

class Ledger:
    def __init__(self, path):
        self.path = os.path.abspath(path)

    @contextlib.contextmanager
    def lock(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if fcntl is None:
            yield
            return
        with open(self.path + ".lock", "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def read(self):
        try:
            with open(self.path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except FileNotFoundError:
            raise Usage(f"no ledger at {self.path}: run init first")
        except (OSError, ValueError) as e:
            raise Usage(f"the ledger {self.path} cannot be read ({e.__class__.__name__}); repair it first")
        probs = shape_problems(doc)
        if probs:
            raise Usage(f"the ledger {self.path} is not {SCHEMA}: " + "; ".join(probs))
        return doc

    def write(self, doc):
        doc["measures"] = measures(doc)
        fd, tmp = tempfile.mkstemp(prefix=".streams-", dir=os.path.dirname(self.path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False, indent=1)
                fh.write("\n")
            os.replace(tmp, self.path)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise


def shape_problems(doc):
    if not isinstance(doc, dict):
        return ["not a JSON object"]
    out = []
    if doc.get("schema") != SCHEMA:
        out.append(f"schema is {doc.get('schema')!r}")
    if not isinstance(doc.get("stream"), str) or not doc.get("stream"):
        out.append("stream is missing")
    for k in ("steps", "events"):
        if not isinstance(doc.get(k), list):
            out.append(f"{k} is not a list")
    if not isinstance(doc.get("breaker"), dict):
        out.append("breaker is not an object")
    for s in doc.get("steps") or []:
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not isinstance(s.get("attempts"), list):
            out.append("a step lacks an id or an attempts list")
            break
        if not all(isinstance(t, dict) and isinstance(t.get("intent"), str) and isinstance(t.get("n"), int)
                   and (t.get("outcome") is None or parse_iso(t.get("ended_at"))) for t in s["attempts"]):
            out.append(f"an attempt of step {s['id']} lacks an intent, a number or, settled, a readable ended_at")
            break
        if s.get("result") and not (isinstance(s["result"], dict) and parse_fact(s["result"].get("fact"))):
            out.append(f"the result of step {s['id']} carries no KIND:VALUE fact")
            break
    le = doc.get("lease")
    if le is not None and not (isinstance(le, dict) and isinstance(le.get("holder"), str)
                               and isinstance(le.get("generation"), int) and parse_iso(le.get("expires_at"))):
        out.append("lease lacks a holder, a generation or a readable expires_at")
    hb = doc.get("heartbeat")
    if hb is not None and not (isinstance(hb, dict) and parse_iso(hb.get("at"))):
        out.append("heartbeat lacks a readable at")
    if any(not isinstance(e, dict) or not parse_iso(e.get("at")) or not isinstance(e.get("event"), str)
           for e in doc.get("events") or []):
        out.append("an event lacks a readable at or a name")
    return out


def event(doc, name, **kw):
    ev = {"at": iso(now_dt()), "event": name}
    ev.update({k: v for k, v in kw.items() if v is not None})
    doc["events"].append(ev)
    return ev


def step_of(doc, sid):
    return next((s for s in doc["steps"] if s["id"] == sid), None)


def attempt_of(doc, intent):
    for s in doc["steps"]:
        for t in s["attempts"]:
            if t.get("intent") == intent:
                return s, t
    return None, None


def open_attempt(step):
    return next((t for t in step["attempts"] if t.get("outcome") is None), None)


def next_step(doc):
    """The first step without a result read back, in declaration order, or None when every step has one."""
    return next((s for s in doc["steps"] if not s.get("result") or s["result"].get("unread")), None)


# ---- the lease (S-3, S-6) ------------------------------------------------------------------------------------------

def lease_live(doc, at=None):
    le = doc.get("lease")
    if not le:
        return False
    return parse_iso(le["expires_at"]) > (at or now_dt())


def need_holder(doc, holder):
    le = doc.get("lease")
    if not le or le.get("holder") != holder:
        raise Refused("S-3", f"{holder} does not hold the lease of stream {doc['stream']} (holder: "
                             f"{(le or {}).get('holder', 'none')}): only the holder writes")
    if not lease_live(doc):
        raise Refused("S-3", f"the lease of {holder} expired at {le['expires_at']}: renew it with `lease`, or another "
                             "session takes it over")


def check_ttl(ttl):
    if ttl is None or not math.isfinite(ttl) or not 0 < ttl <= 24 * 60:
        raise Usage("--ttl-min must be a number of minutes above 0 and at most 1440")
    return ttl


def renew(doc, holder, ttl):
    at = now_dt()
    le = doc["lease"]
    le["ttl_min"] = ttl
    le["expires_at"] = iso(at + datetime.timedelta(minutes=ttl))
    doc["heartbeat"] = {"at": iso(at), "holder": holder, "generation": le["generation"]}


def ladder(doc, at=None):
    """alive, stale (6 min: nudge), restart (10: take over and resume), signal (20: the second miss, to the CEO)."""
    hb = doc.get("heartbeat")
    if not hb:
        return "none", None
    age = ((at or now_dt()) - parse_iso(hb["at"])).total_seconds() / 60.0
    state = "alive"
    if age >= SIGNAL_MIN:
        state = "signal"
    elif age >= RESTART_MIN:
        state = "restart"
    elif age >= STALE_MIN:
        state = "stale"
    return state, round(age, 1)


# ---- measures (strategy-5h section 3.4) ----------------------------------------------------------------------------

def measures(doc):
    """Four numbers per hour, from the events: units closed, minutes green to merged, reruns, returns after a gate."""
    hours = {}

    def h(at):
        return hours.setdefault(hour_of(at), {"units_closed": 0, "green_to_merged_min": [], "reruns": 0,
                                              "returns_after_gate": 0})

    green = {}
    closed = set()  # a step is one unit, however often a resume re-adopts its fact
    for ev in doc["events"]:
        kind = ev.get("event")
        if kind == "note" and ev.get("kind") == "green":
            green[ev["step"]] = ev["at"]
        elif kind == "note" and ev.get("kind") == "return":
            h(ev["at"])["returns_after_gate"] += 1
        elif kind == "dispatch" and ev.get("attempt", 1) > 1:
            h(ev["at"])["reruns"] += 1
        elif kind == "result" and ev.get("outcome") == "done" and ev.get("step") not in closed:
            closed.add(ev.get("step"))
            m = h(ev["at"])
            m["units_closed"] += 1
            fact_kind = (ev.get("fact") or "").split(":", 1)[0]
            # A merge learned by a resume was found late, not timed: it counts as a unit, never as a merge time.
            if fact_kind in MERGED_KINDS and ev.get("step") in green and ev.get("source") != "resume":
                m["green_to_merged_min"].append(round(minutes_between(green.pop(ev["step"]), ev["at"]), 1))
    for m in hours.values():
        g = m["green_to_merged_min"]
        m["green_to_merged_median_min"] = round(statistics.median(g), 1) if g else None
    return dict(sorted(hours.items()))


# ---- the rules at dispatch -----------------------------------------------------------------------------------------

def retry_checks(doc, step, a):
    """S-2. Returns (the change named, whether the failed attempt recorded no value to compare it with); the change
    is None for a first attempt or a run after an abandoned one. A failed attempt that recorded no --head, --load1 or
    --ground cannot hold its retry: the retry names the new value, and the attempt records the change as unverified
    rather than leaving the step with no retry and no judge."""
    # Abandoned attempts (closed by a resume) are skipped: rerunning one never launders a failure before it.
    settled = [t for t in step["attempts"] if t.get("outcome") not in (None, "abandoned")]
    if not settled or settled[-1]["outcome"] not in FAILING:
        if a.changed:
            raise Usage("--changed names a retry's change; this dispatch follows no failed attempt")
        return None, False
    last = settled[-1]
    retries = sum(1 for t in step["attempts"] if t.get("outcome") in FAILING)
    if retries > len(BACKOFF_MIN):
        e = Refused("S-2", f"step {step['id']} failed {retries} times: no retry after the third; it goes to the "
                           "stream's judge as a finding")
        if not any(x.get("event") == "finding" and x.get("step") == step["id"] and x.get("failed") == retries
                   for x in doc["events"]):
            event(doc, "finding", step=step["id"], failed=retries, to="the stream's judge")
            e.write = True  # the finding is the step's record for the judge
        raise e
    wait = BACKOFF_MIN[retries - 1]
    waited = minutes_between(last["ended_at"], iso(now_dt()))
    if waited < wait:
        raise Refused("S-2", f"retry {retries} of {step['id']} waits {wait} min after the failed attempt "
                             f"{last['intent']}; {round(waited, 1)} passed")
    if not a.changed:
        raise Refused("S-2", f"retry of {step['id']} after {last['outcome']} attempt {last['intent']} names no change: "
                             "--changed head|load|ground; an unchanged retry is refused")
    key, value = {"head": ("head", a.head), "load": ("load1", a.load1), "ground": ("ground", a.ground)}[a.changed]
    flag = "--load1" if key == "load1" else f"--{key}"
    if value is None or value == "":
        raise Refused("S-2", f"--changed {a.changed} needs {flag} with the retry's own value")
    before = last.get(key)
    if before is None:
        return a.changed, True  # nothing to compare with: the change is recorded, unverified
    if (not value < before) if key == "load1" else value == before:
        word = "below" if key == "load1" else "other than"
        raise Refused("S-2", f"--changed {a.changed} needs a {flag} {word} the failed attempt's {before}")
    return a.changed, False


def cmd_dispatch(lg, a):
    if a.changed and a.changed not in CHANGES:
        raise Usage("--changed must be head, load or ground")
    if a.load1 is not None and not (a.load1 >= 0 and a.load1 == a.load1 and a.load1 != float("inf")):
        raise Usage("--load1 must be a finite, non-negative number")
    with lg.lock():
        doc = lg.read()
        try:
            need_holder(doc, a.holder)
            step = step_of(doc, a.step)
            if step is None:
                raise Refused("S-4", f"step {a.step} is not declared in stream {doc['stream']}")
            if doc.get("needs_resume"):
                raise Refused("S-6", f"stream {doc['stream']} was taken over at generation "
                                     f"{doc['lease']['generation']}: run `resume` before the first dispatch")
            if step.get("result") and step["result"].get("unread"):
                raise Refused("S-6", f"step {a.step} has a result no fact has read back ({step['result']['fact']}): "
                                     "resume with --facts naming it; neither rerun nor trusted")
            if step.get("result"):
                print(f"done: {a.step} {step['result']['fact']} (attempt {step['result']['intent']}); nothing run")
                return 0
            op = open_attempt(step)
            if op:
                raise Refused("S-4", f"intent {op['intent']} of {a.step} is open: one run per intent; record its "
                                     "result, or resume to read its facts")
            if doc["breaker"].get("state") == "open":
                raise Refused("S-5", f"the breaker of {doc['stream']} is open: {doc['breaker'].get('reason')}")
            if step.get("class") != "heavy" and a.heavy_token:
                raise Usage(f"--heavy-token is for a heavy step; {a.step} is {step.get('class') or 'light'}")
            if step.get("class") == "heavy":
                if not a.heavy_token:
                    raise Refused("S-1", f"step {a.step} is heavy (gate, build, sign, full test suite): it runs only "
                                         "with the heavy token (--heavy-token)")
                held = next((t["intent"] for s in doc["steps"] for t in s["attempts"]
                             if t.get("outcome") is None and t.get("heavy_token") == a.heavy_token), None)
                if held:
                    raise Refused("S-1", f"heavy token {a.heavy_token} is held by open intent {held}")
                if a.load1 is not None and a.load1 > LOAD_HEAVY_MAX:
                    raise Refused("S-1", f"load1 {a.load1} is above {LOAD_HEAVY_MAX:g}: no new heavy step (load "
                                         "breaker)")
            changed, unverified = retry_checks(doc, step, a)
        except Refused as e:
            if getattr(e, "write", False):
                lg.write(doc)
            print(f"refused: {e.rule} {e.reason}")
            return 3
        n = len(step["attempts"]) + 1
        intent = f"{doc['stream']}-{a.step}-{n}"
        at = iso(now_dt())
        t = {"n": n, "intent": intent, "at": at, "holder": a.holder, "generation": doc["lease"]["generation"],
             "outcome": None}
        for k in ("heavy_token", "head", "load1", "ground"):
            if getattr(a, k) is not None:
                t[k] = getattr(a, k)
        if changed:
            t["changed"] = changed
            if unverified:
                t["changed_unverified"] = True  # the failed attempt recorded no value to compare with
        step["attempts"].append(t)
        event(doc, "dispatch", step=a.step, intent=intent, attempt=n, holder=a.holder,
              generation=doc["lease"]["generation"], changed=changed, heavy_token=a.heavy_token)
        lg.write(doc)
    print(f"intent: {intent}")
    return 0


# ---- results and facts ---------------------------------------------------------------------------------------------

def parse_fact(s):
    if not isinstance(s, str) or ":" not in s:
        return None
    kind, value = s.split(":", 1)
    return f"{kind}:{value}" if kind and value else None


def settle(doc, step, t, outcome, fact=None, cause=None, by=None, source="result"):
    at = iso(now_dt())
    t["outcome"], t["ended_at"] = outcome, at
    if fact:
        t["fact"] = fact
    if cause:
        t["cause"] = cause
    if outcome == "done":
        step["result"] = {"fact": fact, "intent": t["intent"], "at": at, "verified_at": at}
    event(doc, "result", step=step["id"], intent=t["intent"], outcome=outcome, fact=fact, cause=cause, by=by,
          source=source)
    if outcome == "red" and cause:
        since = max((e["at"] for e in doc["events"] if e.get("event") == "breaker" and e.get("state") == "closed"),
                    default="")
        reds = [e for e in doc["events"] if e.get("event") == "result" and e.get("outcome") == "red"
                and e.get("cause") == cause and e["at"] > since]
        if len(reds) >= RED_SAME_CAUSE and doc["breaker"].get("state") != "open":
            doc["breaker"] = {"state": "open", "reason": f"{len(reds)} red results of cause {cause}: bisect, no "
                                                         "third run of the same batch", "at": at, "by": "rule"}
            event(doc, "breaker", state="open", reason=doc["breaker"]["reason"])


def cmd_result(lg, a):
    if a.outcome not in OUTCOMES:
        raise Usage(f"--outcome must be one of {', '.join(OUTCOMES)}")
    fact = parse_fact(a.fact) if a.fact else None
    if a.fact and not fact:
        raise Usage("--fact takes KIND:VALUE (merged-sha:<sha>, version:<v>, release:<n>)")
    if a.outcome == "done" and not fact:
        raise Usage("a done result is a fact that can be read again: --fact KIND:VALUE")
    if a.outcome == "red" and not a.cause:
        raise Usage("a red result names its cause (--cause), so two of one cause open the breaker")
    with lg.lock():
        doc = lg.read()
        step, t = attempt_of(doc, a.intent)
        if t is None:
            print(f"refused: S-4 intent {a.intent} was never dispatched in stream {doc['stream']}")
            return 3
        if t.get("outcome") is not None and t["outcome"] != "abandoned":
            # An abandoned intent (closed by a resume that read no fact for it) still takes its late result.
            if t["outcome"] == a.outcome and t.get("fact") == fact:
                print(f"recorded: {a.intent} {a.outcome} (already)")
                return 0
            print(f"refused: S-4 intent {a.intent} already settled as {t['outcome']}: one result per intent")
            return 3
        if fact and step.get("fact") and fact.split(":", 1)[0] != step["fact"]:
            print(f"refused: S-4 step {step['id']} is proved by a {step['fact']} fact, not {fact.split(':', 1)[0]}")
            return 3
        if t.get("outcome") == "abandoned" and (step.get("result") or any(x["n"] > t["n"] for x in step["attempts"])):
            # A fenced-out run reporting after its step moved on: kept as a late fact, never the step's result. The
            # next resume reads the facts and decides; until then the live attempt owns the step.
            event(doc, "late-result", step=step["id"], intent=a.intent, outcome=a.outcome, fact=fact, by=a.by)
            lg.write(doc)
            print(f"recorded: {a.intent} {a.outcome} as a late fact; the step moved on, so it settles nothing")
            return 0
        settle(doc, step, t, a.outcome, fact, a.cause, a.by)
        lg.write(doc)
    print(f"recorded: {a.intent} {a.outcome}" + (f" {fact}" if fact else ""))
    return 0


UNREADABLE = "unreadable"  # read_check's answer when its check could not read: proves neither presence nor absence


def read_check(step):
    """The step's own fact reader: a command whose first stdout line is the value. None means read and absent (the
    check ran, exited 0 and printed nothing); UNREADABLE means it could not read (it would not start, timed out,
    exited non-zero, as `gh` does on a sign-in failure, or printed what is not text)."""
    cmd = step.get("check")
    if not cmd:
        return None
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=CHECK_TIMEOUT_S)
        out = (p.stdout or b"").decode("utf-8")
    except (OSError, subprocess.SubprocessError, ValueError):
        return UNREADABLE
    line = out.strip().splitlines()[:1]
    if p.returncode != 0:
        return UNREADABLE
    if not line or not line[0].strip():
        return None
    return f"{step.get('fact') or 'fact'}:{line[0].strip()}"


def cmd_resume(lg, a):
    facts = {"steps": {}, "running": []}
    if a.facts:
        try:
            with open(a.facts, encoding="utf-8") as fh:
                got = json.load(fh)
        except (OSError, ValueError) as e:
            raise Usage(f"--facts cannot be read ({e.__class__.__name__})")
        if not isinstance(got, dict) or not isinstance(got.get("steps", {}), dict) \
                or not isinstance(got.get("running", []), list):
            raise Usage("--facts is {\"steps\": {step: \"KIND:VALUE\" | null}, \"running\": [intent, ...]}")
        facts["steps"], facts["running"] = got.get("steps", {}), got.get("running", [])
    with lg.lock():
        doc = lg.read()
        try:
            need_holder(doc, a.holder)
        except Refused as e:
            print(f"refused: {e.rule} {e.reason}")
            return 3
        report = {"adopted": [], "reopened": [], "abandoned": [], "running": [], "verified": []}
        for step in doc["steps"]:
            if step["id"] in facts["steps"]:
                raw = facts["steps"][step["id"]]
                # Only an explicit null says "read, absent"; a value that is not KIND:VALUE read nothing.
                fact = None if raw is None else (parse_fact(raw) or UNREADABLE)
            else:
                fact = read_check(step)
            unreadable = fact == UNREADABLE
            if unreadable:
                fact = None
            if fact and step.get("fact") and fact.split(":", 1)[0] != step["fact"]:
                # The wrong kind of fact proves nothing either way: neither done nor absent.
                fact, unreadable = None, True
            op = open_attempt(step)
            if fact:
                if op:
                    settle(doc, step, op, "done", fact, by=a.holder, source="resume")
                    report["adopted"].append(op["intent"])
                elif step.get("result") and step["result"].get("fact") == fact:
                    step["result"].pop("unread", None)
                    step["result"]["verified_at"] = iso(now_dt())
                    report["verified"].append(step["id"])
                else:
                    # Done before, never recorded here (or recorded with another fact): the fact wins.
                    n = len(step["attempts"]) + 1
                    t = {"n": n, "intent": f"{doc['stream']}-{step['id']}-{n}", "at": iso(now_dt()),
                         "holder": a.holder, "generation": doc["lease"]["generation"], "outcome": None,
                         "adopted": True}
                    step["attempts"].append(t)
                    settle(doc, step, t, "done", fact, by=a.holder, source="resume")
                    report["adopted"].append(t["intent"])
                continue
            if step.get("result") and (unreadable or (step["id"] not in facts["steps"] and not step.get("check"))):
                # No source can read this fact: neither trusted nor rerun (merged work is never redone blind). The
                # step stays the next one, and dispatch refuses it until a facts file names it.
                step["result"]["unread"] = True
                report.setdefault("unread", []).append(step["id"])
            elif step.get("result"):
                # Never trust a predecessor's memory of a result: a source read and found nothing, so it is no result.
                step.setdefault("unverified", []).append(step["result"])
                step["result"] = None
                event(doc, "reopen", step=step["id"], reason="the result's fact was not read back")
                report["reopened"].append(step["id"])
            if op:
                # Abandon only when a source read the step's fact as absent: the facts file names the step, or its
                # own check ran and printed nothing. A check that cannot read, or no source at all, proves nothing.
                read_absent = not unreadable and (step["id"] in facts["steps"] or bool(step.get("check")))
                if op["intent"] in facts["running"]:
                    report["running"].append(op["intent"])
                elif not a.facts or not read_absent:
                    # Nothing says the run stopped short of its effect, so it stays open and the step is not run
                    # twice (a merge or release redone blind).
                    report.setdefault("unknown", []).append(op["intent"])
                else:
                    op["outcome"], op["ended_at"] = "abandoned", iso(now_dt())
                    event(doc, "result", step=step["id"], intent=op["intent"], outcome="abandoned", by=a.holder,
                          source="resume")
                    report["abandoned"].append(op["intent"])
        doc["needs_resume"] = False
        nxt = next_step(doc)
        event(doc, "resume", holder=a.holder, generation=doc["lease"]["generation"],
              next=nxt["id"] if nxt else None)
        lg.write(doc)
    report["next"] = nxt["id"] if nxt else None
    print(json.dumps(report, sort_keys=True))
    if nxt is None:
        print("done: every step has a result read back as a fact")
    else:
        op = open_attempt(nxt)
        if nxt.get("result") and nxt["result"].get("unread"):
            print(f"unread: {nxt['id']} {nxt['result']['fact']} (no facts file or check reads it; resume with --facts)")
        elif op and op["intent"] in report.get("unknown", []):
            print(f"unknown: {op['intent']} (no source reads whether it ran; resume with --facts naming the step)")
        else:
            print(f"running: {op['intent']}" if op else f"next: {nxt['id']}")
    return 0


# ---- the small commands --------------------------------------------------------------------------------------------

def cmd_init(lg, a):
    check_ttl(a.ttl_min)
    with lg.lock():
        if os.path.exists(lg.path):
            print(f"refused: S-3 a ledger already exists at {lg.path}; take its lease with `lease`")
            return 3
        at = now_dt()
        doc = {"schema": SCHEMA, "stream": a.stream, "created_at": iso(at),
               "lease": {"holder": a.holder, "generation": 1, "acquired_at": iso(at), "ttl_min": a.ttl_min,
                         "expires_at": iso(at + datetime.timedelta(minutes=a.ttl_min))},
               "heartbeat": {"at": iso(at), "holder": a.holder, "generation": 1},
               "needs_resume": False, "breaker": {"state": "closed"}, "steps": [], "events": []}
        event(doc, "lease", holder=a.holder, generation=1, takeover=False)
        lg.write(doc)
    print(f"stream: {a.stream} holder {a.holder} generation 1")
    return 0


def cmd_lease(lg, a):
    with lg.lock():
        doc = lg.read()
        le = doc.get("lease") or {}
        ttl = check_ttl(a.ttl_min if a.ttl_min is not None else (le.get("ttl_min") or TTL_MIN))
        if le.get("holder") == a.holder and lease_live(doc):
            renew(doc, a.holder, ttl)
            lg.write(doc)
            print(f"renewed: {a.holder} generation {le['generation']} until {doc['lease']['expires_at']}")
            return 0
        if le and lease_live(doc):
            print(f"refused: S-3 {le['holder']} holds stream {doc['stream']} until {le['expires_at']} (generation "
                  f"{le['generation']}); a live lease is never taken")
            return 3
        at = now_dt()
        gen = (le.get("generation") or 0) + 1
        doc["lease"] = {"holder": a.holder, "generation": gen, "acquired_at": iso(at), "ttl_min": ttl,
                        "expires_at": iso(at + datetime.timedelta(minutes=ttl))}
        doc["heartbeat"] = {"at": iso(at), "holder": a.holder, "generation": gen}
        doc["needs_resume"] = True  # S-6: the predecessor's intents and results are read again before a dispatch
        event(doc, "lease", holder=a.holder, generation=gen, takeover=True, previous=le.get("holder"))
        lg.write(doc)
    print(f"taken over: {a.holder} generation {gen}; run `resume` before the first dispatch")
    return 0


def cmd_heartbeat(lg, a):
    with lg.lock():
        doc = lg.read()
        try:
            need_holder(doc, a.holder)
        except Refused as e:
            print(f"refused: {e.rule} {e.reason}")
            return 3
        renew(doc, a.holder, doc["lease"].get("ttl_min") or TTL_MIN)
        lg.write(doc)
    print(f"heartbeat: {a.holder} {doc['heartbeat']['at']}")
    return 0


def cmd_step(lg, a):
    if a.cls not in CLASSES:
        raise Usage("--class must be heavy or light")
    with lg.lock():
        doc = lg.read()
        try:
            need_holder(doc, a.holder)
        except Refused as e:
            print(f"refused: {e.rule} {e.reason}")
            return 3
        if a.fact is not None and (not a.fact.strip() or ":" in a.fact):
            raise Usage("--fact is a KIND (merged-sha, version, release): not empty, no colon")
        try:
            check = shlex.split(a.check) if a.check else None
        except ValueError as e:
            raise Usage(f"--check cannot be split: {e}")
        decl = {"class": a.cls, "fact": a.fact, "check": check}
        cur = step_of(doc, a.id)
        if cur is not None:
            if {k: cur.get(k) for k in decl} == decl:
                print(f"step: {a.id} (already declared)")
                return 0
            print(f"refused: S-4 step {a.id} is declared with another class, fact or check; a step id is never "
                  "reused")
            return 3
        doc["steps"].append({"id": a.id, **decl, "result": None, "attempts": []})
        event(doc, "step", step=a.id, cls=a.cls)
        lg.write(doc)
    print(f"step: {a.id} {a.cls}")
    return 0


def cmd_note(lg, a):
    if a.kind not in ("green", "return"):
        raise Usage("--kind must be green or return")
    with lg.lock():
        doc = lg.read()
        if step_of(doc, a.step) is None:
            print(f"refused: S-4 step {a.step} is not declared in stream {doc['stream']}")
            return 3
        event(doc, "note", step=a.step, kind=a.kind, by=a.by)
        lg.write(doc)
    print(f"noted: {a.step} {a.kind}")
    return 0


def cmd_breaker(lg, a):
    if bool(a.open) == bool(a.close):
        raise Usage("breaker takes --open REASON or --close REASON")
    with lg.lock():
        doc = lg.read()
        try:
            need_holder(doc, a.holder)
        except Refused as e:
            print(f"refused: {e.rule} {e.reason}")
            return 3
        state = "open" if a.open else "closed"
        doc["breaker"] = {"state": state, "reason": a.open or a.close, "at": iso(now_dt()), "by": a.holder}
        event(doc, "breaker", state=state, reason=a.open or a.close, by=a.holder)
        lg.write(doc)
    print(f"breaker: {state}")
    return 0


def cmd_status(lg, a):
    doc = lg.read()
    state, age = ladder(doc)
    nxt = next_step(doc)
    cur = hour_of(iso(now_dt()))
    out = {"stream": doc["stream"], "lease": doc.get("lease"), "lease_live": lease_live(doc),
           "heartbeat": state, "heartbeat_age_min": age, "needs_resume": doc.get("needs_resume", False),
           "breaker": doc["breaker"], "next": nxt["id"] if nxt else None,
           "open": [t["intent"] for s in doc["steps"] for t in s["attempts"] if t.get("outcome") is None],
           "measures_this_hour": (doc.get("measures") or {}).get(cur)}
    if a.json:
        print(json.dumps(out, sort_keys=True))
    else:
        le = doc.get("lease") or {}
        print(f"stream {doc['stream']}: holder {le.get('holder')} generation {le.get('generation')} "
              f"({'live' if out['lease_live'] else 'expired'}); heartbeat {state}"
              + (f" {age} min" if age is not None else ""))
        print(f"breaker {doc['breaker'].get('state')}; next {out['next'] or 'none'} (from the ledger; `resume` "
              "reads the facts)" + ("; resume needed" if out["needs_resume"] else ""))
    return 0


def cmd_measures(lg, a):
    doc = lg.read()
    m = measures(doc)
    if a.hour:
        m = {a.hour: m.get(a.hour, {"units_closed": 0, "green_to_merged_min": [], "reruns": 0,
                                    "returns_after_gate": 0, "green_to_merged_median_min": None})}
    if a.json:
        print(json.dumps(m, sort_keys=True))
    else:
        for hr, x in m.items():
            print(f"{hr}: units closed {x['units_closed']}, green to merged "
                  f"{x['green_to_merged_median_min'] if x['green_to_merged_median_min'] is not None else '-'} min "
                  f"(median of {len(x['green_to_merged_min'])}), reruns {x['reruns']}, returns after a gate "
                  f"{x['returns_after_gate']}")
    return 0


# ---- the command line ----------------------------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def parser(prog="streams.py"):
    ap = Parser(prog=prog, allow_abbrev=False, description="One stream's ledger (streams/1).")
    sub = ap.add_subparsers(dest="cmd", parser_class=Parser)

    def cmd(name, holder=True, by=False):
        p = sub.add_parser(name, allow_abbrev=False)
        p.add_argument("--ledger", required=True)
        if holder:
            p.add_argument("--holder", required=True)
        if by:
            p.add_argument("--by", required=True)
        return p

    p = cmd("init")
    p.add_argument("--stream", required=True)
    p.add_argument("--ttl-min", type=float, default=TTL_MIN)
    p = cmd("lease")
    p.add_argument("--ttl-min", type=float)
    cmd("heartbeat")
    p = cmd("step")
    p.add_argument("--id", required=True)
    p.add_argument("--class", dest="cls", default="light")
    p.add_argument("--fact", help="the KIND of fact that proves the step done (merged-sha, version, release)")
    p.add_argument("--check", help="a command (one string, split like a shell, never run by one) whose first "
                                   "stdout line is the fact's value")
    p = cmd("dispatch")
    p.add_argument("--step", required=True)
    p.add_argument("--heavy-token")
    p.add_argument("--head")
    p.add_argument("--load1", type=float)
    p.add_argument("--ground")
    p.add_argument("--changed")
    p = cmd("result", holder=False, by=True)
    p.add_argument("--intent", required=True)
    p.add_argument("--outcome", required=True)
    p.add_argument("--fact")
    p.add_argument("--cause")
    p = cmd("note", holder=False, by=True)
    p.add_argument("--step", required=True)
    p.add_argument("--kind", required=True)
    p = cmd("breaker")
    p.add_argument("--open")
    p.add_argument("--close")
    p = cmd("resume")
    p.add_argument("--facts")
    p = cmd("status", holder=False)
    p.add_argument("--json", action="store_true")
    p = cmd("measures", holder=False)
    p.add_argument("--hour")
    p.add_argument("--json", action="store_true")
    return ap


COMMANDS = {"init": cmd_init, "lease": cmd_lease, "heartbeat": cmd_heartbeat, "step": cmd_step,
            "dispatch": cmd_dispatch, "result": cmd_result, "note": cmd_note, "breaker": cmd_breaker,
            "resume": cmd_resume, "status": cmd_status, "measures": cmd_measures}


def main(argv=None, prog="streams.py"):
    try:
        a = parser(prog).parse_args(argv)
        if not a.cmd:
            raise Usage("a command is required: " + ", ".join(COMMANDS))
        for k in ("stream", "holder", "by", "id", "step", "intent", "heavy_token"):
            v = getattr(a, k, None)
            if v is not None and (not v.strip() or v != v.strip()):
                raise Usage(f"--{k.replace('_', '-')} is empty or padded")
        return COMMANDS[a.cmd](Ledger(a.ledger), a)
    except Usage as e:
        print(f"usage: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
