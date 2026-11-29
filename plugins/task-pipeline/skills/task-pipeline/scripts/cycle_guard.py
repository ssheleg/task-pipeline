#!/usr/bin/env python3
"""cycle_guard.py: a cycle spends only on the routes its plan fixed; every other step is refused in code.

`references/cycle-guard.md` is the doctrine. Standard library only. Every verb takes --plan FILE (a
cycle-route/1 plan); the journal, the grants and the alarms live beside it (journal.jsonl,
grants.json, alarms.jsonl) and are written under one exclusive lock.

    plan-check
             Every structural problem of the plan and every token step or token fallback whose
             role is not spec or verdict. Exit 2 when there is one.
    check-step --step S --route R --model M --session ID [--usd X] [identity]
             Before a step: refuses a step the plan does not name, tokens for a role other than
             spec or verdict, a route or model that is neither the step's own nor a listed
             fallback, a call over its step's budget or the cycle's total, a session that already
             claimed a token grant. A tokens call needs --usd (its most) and gets a single-use
             grant; a step holds one live grant, so granting its fallback voids the earlier one.
    claim    --grant G --session ID [identity]
             The token agent takes its grant, once. A second claim is refused, and the session is
             spent: it may record its own call and take nothing else.
    record   --step S --route R --model M --session ID [--usd X] [--grant G] [--generation ID]
             After the call: appends it with its real cost, then checks it. A refused record is
             still journaled, the unplanned step's included: the money is spent either way.
    status   Spend per step against its budget, the cycle total, grants by state, alarms. Reads only.

identity: --agent, --session, --machine, --account (a label, never a credential). Identity is what
the caller says it is: the guard binds a caller that names its session, and refuses one that does not.

Every verb prints one JSON object. Exit 0 allowed, 2 usage or an invalid plan or state file, 3
refused. Every refusal of check-step, claim and record (usage and an unreadable plan included)
appends an alarm record and runs the host's alarm command ($TASK_PIPELINE_CYCLE_ALARM, else the
plan's alarm_command), the record as JSON on stdin; with neither, the CEO line is printed on stderr.
An unknown or non-numeric cost counts as its step's whole budget (an unplanned step's: the cycle's).
"""
import argparse
import contextlib
import datetime
import json
import math
import os
import pathlib
import shlex
import subprocess
import sys
import uuid

try:
    import fcntl
except ImportError:  # not POSIX: the verbs still run, one writer at a time is the host's to keep
    fcntl = None

SCHEMA = "cycle-route/1"
JOURNAL_SCHEMA = "cycle-journal/1"
ROUTES = ("subscription", "tokens")
TOKEN_ROLES = ("spec", "verdict")
HOOK_TIMEOUT = 30
WRITERS = ("check-step", "claim", "record")


class Refusal(Exception):
    def __init__(self, reason, detail, code=3):
        super().__init__(detail)
        self.reason, self.detail, self.code = reason, detail, code


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _num(v):
    """A finite, non-negative number: NaN or Infinity would make every budget comparison false."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v) and v >= 0
    except OverflowError:  # an integer too large for a float
        return False


def plan_problems(p):
    """Every problem of the plan, each {reason, detail}. An empty list is a valid plan."""
    out = []

    def bad(reason, detail):
        out.append({"reason": reason, "detail": detail})

    if not isinstance(p, dict):
        return [{"reason": "plan_invalid", "detail": "the plan is not a JSON object"}]
    if p.get("schema") != SCHEMA:
        bad("plan_invalid", f"schema is {p.get('schema')!r}, expected {SCHEMA!r}")
    if not isinstance(p.get("cycle"), str) or not p.get("cycle"):
        bad("plan_invalid", "cycle is missing or not a string")
    if not _num(p.get("budget_usd")):
        bad("plan_invalid", "budget_usd is missing, negative or not finite")
    ac = p.get("alarm_command")
    if ac is not None and not (isinstance(ac, list) and ac and all(isinstance(x, str) for x in ac)):
        bad("plan_invalid", "alarm_command is not a non-empty list of strings")
    steps = p.get("steps")
    if not isinstance(steps, list) or not steps:
        bad("plan_invalid", "steps is missing or empty")
        return out
    seen = set()
    for i, s in enumerate(steps):
        where = f"steps[{i}]"
        if not isinstance(s, dict):
            bad("plan_invalid", f"{where} is not an object")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not sid:
            bad("plan_invalid", f"{where}.id is missing")
        elif sid in seen:
            bad("plan_invalid", f"{where}.id {sid!r} is a duplicate step id")
        else:
            seen.add(sid)
            where = f"step {sid!r}"
        for k in ("role", "model"):
            if not isinstance(s.get(k), str) or not s.get(k):
                bad("plan_invalid", f"{where}.{k} is missing")
        if s.get("route") not in ROUTES:
            bad("plan_invalid", f"{where}.route is {s.get('route')!r}, expected one of {list(ROUTES)}")
        if not _num(s.get("budget_usd")):
            bad("plan_invalid", f"{where}.budget_usd is missing, negative or not finite")
        fbs = s.get("fallbacks", [])
        if not isinstance(fbs, list):
            bad("plan_invalid", f"{where}.fallbacks is not a list")
            fbs = []
        for j, fb in enumerate(fbs):
            if not (isinstance(fb, dict) and fb.get("route") in ROUTES
                    and isinstance(fb.get("model"), str) and fb.get("model")):
                bad("plan_invalid", f"{where}.fallbacks[{j}] needs a route of {list(ROUTES)} and a model")
        role = s.get("role")
        if role not in TOKEN_ROLES:
            if s.get("route") == "tokens":
                bad("tokens_role_forbidden", f"{where} has role {role!r} on tokens; tokens only for "
                    f"{' and '.join(TOKEN_ROLES)}")
            for fb in fbs:
                if isinstance(fb, dict) and fb.get("route") == "tokens":
                    bad("tokens_role_forbidden", f"{where} has a tokens fallback ({fb.get('model')}) "
                        f"and role {role!r}")
    return out


class Cycle:
    def __init__(self, plan_path):
        self.plan_path = pathlib.Path(plan_path)
        self.dir = self.plan_path.parent
        self.journal = self.dir / "journal.jsonl"
        self.grants_file = self.dir / "grants.json"
        self.alarms = self.dir / "alarms.jsonl"
        try:
            self.plan = json.loads(self.plan_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise Refusal("plan_invalid", f"no plan at {self.plan_path.name} in its cycle folder", 2)
        except (OSError, ValueError) as e:
            raise Refusal("plan_invalid", f"the plan cannot be read: {e.__class__.__name__}", 2)
        self.problems = plan_problems(self.plan)

    @property
    def cycle_id(self):
        return self.plan.get("cycle", "") if isinstance(self.plan, dict) else ""

    def step(self, sid):
        if not isinstance(self.plan, dict) or not isinstance(self.plan.get("steps"), list):
            return None
        for s in self.plan["steps"]:
            if isinstance(s, dict) and s.get("id") == sid:
                return s
        return None

    @contextlib.contextmanager
    def lock(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        if fcntl is None:
            yield
            return
        with open(self.dir / ".cycle.lock", "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def lines(self):
        """Every journal line. A line that is not a JSON object stops the cycle: a torn or planted line
        could hide a cost, and a cost is never read as zero."""
        if not self.journal.exists():
            return []
        out = []
        try:
            text = self.journal.read_text(encoding="utf-8")
        except (OSError, ValueError) as e:
            raise Refusal("plan_invalid", f"{self.journal.name} cannot be read ({e.__class__.__name__}); "
                          "repair it before the cycle goes on", 2)
        for n, raw in enumerate(text.splitlines(), 1):
            if not raw.strip():
                continue
            try:
                x = json.loads(raw)
            except ValueError:
                x = None
            if not isinstance(x, dict):
                raise Refusal("plan_invalid", f"{self.journal.name} line {n} is not a JSON object; "
                              "repair it before the cycle goes on", 2)
            out.append(x)
        return out

    def append(self, path, rec):
        if path == self.journal and rec.get("event") == "call" and "counted_usd" not in rec:
            rec["counted_usd"] = self.counted(rec)  # frozen: a later re-cut of the plan never re-prices it
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")

    def grants(self):
        if not self.grants_file.exists():
            return {}
        try:
            g = json.loads(self.grants_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            g = None
        def good(v):
            return (isinstance(v, dict) and all(isinstance(v.get(k), str) for k in ("state", "step", "route", "model"))
                    and isinstance(v.get("session", ""), str) and (v.get("usd") is None or _num(v.get("usd"))))
        if not isinstance(g, dict) or not all(good(v) for v in g.values()):
            raise Refusal("plan_invalid", f"{self.grants_file.name} is not an object of whole grants (state, "
                          "step, route, model); nothing is granted until it is repaired", 2)
        return g

    def save_grants(self, g):
        tmp = self.grants_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(g, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.grants_file)

    def counted(self, x):
        """What one call line counts: its cost, or when that is unknown or not a finite number, its
        step's whole budget (the cycle's for a step the plan does not name)."""
        if _num(x.get("counted_usd")):
            return float(x["counted_usd"])
        c = x.get("cost_usd")
        if _num(c):
            return float(c)
        st = self.step(x.get("step"))
        if st and _num(st.get("budget_usd")):
            return float(st["budget_usd"])
        if x.get("route") == "subscription":
            return 0.0  # no tokens move on the subscription; a priced subscription step was handled above
        cb = self.plan.get("budget_usd") if isinstance(self.plan, dict) else None
        return float(cb) if _num(cb) else 0.0  # a plan too broken to price stops every verb anyway

    def spent(self, sid=None):
        return round(sum(self.counted(x) for x in self.lines()
                         if x.get("event") == "call" and (sid is None or x.get("step") == sid)), 8)

    def ended_sessions(self, g):
        return {v.get("session") for v in g.values() if v.get("state") in ("claimed", "spent") and v.get("session")}


def identity(a):
    return {k: getattr(a, k, None) or "" for k in ("agent", "session", "machine", "account")}


def journal_line(c, event, a, step=None, route=None, model=None, cost=None, generation=None,
                 grant=None, fallback=False, verdict="allowed", reason=None, detail=None):
    st = c.step(step) if step else None
    rec = {"schema": JOURNAL_SCHEMA, "at": now(), "cycle": c.cycle_id, "event": event,
           "step": step or "", "role": (st or {}).get("role", ""), **identity(a),
           "route": route or "", "model": model or "", "cost_usd": cost,
           "generation": generation or "", "grant": grant or "", "fallback": bool(fallback),
           "verdict": verdict, "reason": reason}
    if detail:
        rec["detail"] = detail
    return rec


def run_alarm(argv, rec):
    """The alarm record goes to the host's command, or the CEO line is printed. Returns the hook outcome."""
    if not argv:
        print(rec["ceo_line"], file=sys.stderr)
        return "printed"
    try:
        r = subprocess.run(argv, input=json.dumps(rec), text=True, capture_output=True, timeout=HOOK_TIMEOUT)
    except subprocess.TimeoutExpired:
        outcome = f"failed: timeout after {HOOK_TIMEOUT}s"
    except OSError as e:
        outcome = f"failed: {e.__class__.__name__}"
    else:
        outcome = "ran" if r.returncode == 0 else f"failed: exit {r.returncode}"
    if outcome != "ran":
        print(rec["ceo_line"] + f" [alarm command {outcome}]", file=sys.stderr)
    return outcome


def alarm_argv(plan):
    env_cmd = os.environ.get("TASK_PIPELINE_CYCLE_ALARM", "").strip()
    if env_cmd:
        try:
            return shlex.split(env_cmd)
        except ValueError:
            return ["<unparsable TASK_PIPELINE_CYCLE_ALARM>"]
    ac = plan.get("alarm_command") if isinstance(plan, dict) else None
    return ac if isinstance(ac, list) and ac and all(isinstance(x, str) for x in ac) else None


def refuse(c, a, ref, journaled):
    """Journal the refusal (unless the verb already wrote its line), write the alarm, run the hook."""
    step = getattr(a, "step", None) or getattr(a, "_step", None)
    usd = getattr(a, "usd", None)
    event = "call" if getattr(a, "verb", "") == "record" else "refusal"
    line = journal_line(c, event, a, step=step, route=getattr(a, "route", None),
                        model=getattr(a, "model", None), cost=usd if _num(usd) else None,
                        generation=getattr(a, "generation", None), grant=getattr(a, "grant", None),
                        verdict="refused", reason=ref.reason, detail=ref.detail)
    if not journaled:
        try:
            c.append(c.journal, line)
        except OSError:
            pass  # the alarm below still carries it
    rec = dict(line, schema="cycle-alarm/1", ceo_line=(
        f"ALARM cycle {c.cycle_id}: step {step or '?'} refused ({ref.reason}): {ref.detail}"))
    rec["hook"] = run_alarm(alarm_argv(c.plan), rec)
    try:
        c.append(c.alarms, rec)
    except OSError:
        rec["alarm_record"] = "not_written"
    return {"verdict": "invalid" if ref.code == 2 else "refused", "reason": ref.reason,
            "detail": ref.detail, "cycle": c.cycle_id, "step": step or ""}


def refuse_unloaded(plan_path, a, ref):
    """A plan that cannot be loaded is the largest deviation of all: alarm beside where it should be."""
    step = getattr(a, "step", None) or ""
    rec = {"schema": "cycle-alarm/1", "at": now(), "cycle": "", "event": "refusal", "step": step,
           **identity(a), "verdict": "refused", "reason": ref.reason, "detail": ref.detail,
           "ceo_line": f"ALARM cycle ?: step {step or '?'} refused ({ref.reason}): {ref.detail}"}
    rec["hook"] = run_alarm(alarm_argv(None), rec)
    d = pathlib.Path(plan_path).parent if plan_path else None
    written = "not_written"
    if d is not None and d.is_dir():
        try:
            with open(d / "alarms.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            written = "alarms.jsonl"
        except OSError:
            pass
    return {"verdict": "invalid", "reason": ref.reason, "detail": ref.detail, "alarm_record": written}


def match_route(st, route, model):
    """(is_fallback) for an allowed route and model, or a Refusal."""
    role = st.get("role")
    if route == "tokens" and role not in TOKEN_ROLES:
        raise Refusal("tokens_role_forbidden", f"step {st['id']!r} has role {role!r}; tokens only for "
                      f"{' and '.join(TOKEN_ROLES)}")
    if route == st.get("route") and model == st.get("model"):
        return False
    for fb in st.get("fallbacks", []) or []:
        if fb.get("route") == route and fb.get("model") == model:
            return True
    listed = [f"{fb.get('route')}/{fb.get('model')}" for fb in st.get("fallbacks", []) or []]
    raise Refusal("fallback_not_allowed", f"step {st['id']!r} runs {st.get('route')}/{st.get('model')}; "
                  f"{route}/{model} is not among its fallbacks {listed or '(none)'}")


def reserved(c, g, but_step):
    """What live grants of other steps hold: issued or claimed, not yet recorded."""
    return round(sum(float(v.get("usd") or 0) for v in g.values()
                     if v.get("state") in ("issued", "claimed") and v.get("step") != but_step), 8)


def check_budgets(c, st, usd, route, g):
    step_spent, cycle_spent = c.spent(st["id"]), round(c.spent() + reserved(c, g, st["id"]), 8)
    sb, cb = float(st.get("budget_usd", 0)), float(c.plan.get("budget_usd", 0))
    if step_spent + usd > sb + 1e-9 or (route == "tokens" and step_spent >= sb):
        raise Refusal("step_budget_exceeded", f"step {st['id']!r}: spent {step_spent} + {usd} against "
                      f"its budget {sb}")
    if cycle_spent + usd > cb + 1e-9 or (route == "tokens" and cycle_spent >= cb):
        raise Refusal("cycle_budget_exceeded", f"cycle {c.cycle_id}: spent {cycle_spent} + {usd} against "
                      f"its total {cb}")


def _need_valid(c):
    """A structurally broken plan stops every verb. A token-role violation is refused per step, at the
    step that carries it, so the plan's other steps still run."""
    broken = [p for p in c.problems if p["reason"] == "plan_invalid"]
    if broken:
        raise Refusal("plan_invalid", "; ".join(p["detail"] for p in broken[:5]), 2)


def _need_usage(a):
    if not getattr(a, "session", None):
        raise Refusal("usage", f"{a.verb} needs --session: a caller that does not name its session "
                      "cannot be held to the end of a token step", 2)
    usd = getattr(a, "usd", None)
    if usd is not None and not _num(usd):
        raise Refusal("usage", "--usd must be a finite number of at least 0", 2)
    if a.verb == "check-step" and a.route == "tokens" and usd is None:
        raise Refusal("usage", "a tokens check-step needs --usd, the most the call may cost", 2)


def cmd_plan_check(c, a):
    if c.problems:
        return 2, {"verdict": "invalid", "cycle": c.cycle_id, "problems": c.problems}
    steps = c.plan["steps"]
    return 0, {"verdict": "valid", "cycle": c.cycle_id, "steps": len(steps),
               "token_steps": [s["id"] for s in steps if s["route"] == "tokens"],
               "budget_usd": c.plan["budget_usd"]}


def cmd_check_step(c, a):
    st = c.step(a.step)
    if st is None:
        raise Refusal("route_not_planned", f"step {a.step!r} is not in the plan of cycle {c.cycle_id}")
    fallback = match_route(st, a.route, a.model)
    g = c.grants()
    if a.session in c.ended_sessions(g):
        raise Refusal("token_agent_ended", f"session {a.session!r} claimed a token grant; it ends, "
                      "the next step runs in a new session")
    usd = float(a.usd or 0)
    check_budgets(c, st, usd, a.route, g)
    out = {"verdict": "allowed", "cycle": c.cycle_id, "step": st["id"], "role": st["role"],
           "route": a.route, "model": a.model, "fallback": fallback}
    grant = None
    if a.route == "tokens":
        mine = {k: v for k, v in g.items() if v.get("step") == st["id"]}
        used = [k for k, v in mine.items() if v.get("state") in ("claimed", "spent")]
        if used:
            raise Refusal("grant_spent", f"step {st['id']!r} already spent its token grant {used[0]}; "
                          "a retry is a new step in the plan")
        same = [k for k, v in mine.items() if v.get("state") == "issued"
                and v.get("route") == a.route and v.get("model") == a.model]
        if same:
            grant = same[0]
            if g[grant].get("usd") != usd:
                g[grant]["usd"] = usd
                c.save_grants(g)
        else:
            for k, v in mine.items():  # one live grant per step: the fallback replaces the primary
                if v.get("state") == "issued":
                    v.update(state="void", voided_at=now())
            grant = "g-" + uuid.uuid4().hex[:16]
            g[grant] = {"cycle": c.cycle_id, "step": st["id"], "route": a.route, "model": a.model,
                        "state": "issued", "issued_at": now(), "usd": usd}
            c.save_grants(g)
        out["grant"] = grant
    c.append(c.journal, journal_line(c, "check", a, step=st["id"], route=a.route, model=a.model,
                                     grant=grant, fallback=fallback))
    return 0, out


def cmd_claim(c, a):
    g = c.grants()
    v = g.get(a.grant)
    if v is None:
        raise Refusal("grant_unknown", f"grant {a.grant!r} was never issued in cycle {c.cycle_id}")
    a._step = v.get("step")
    if v.get("state") != "issued":
        raise Refusal("grant_spent", f"grant {a.grant!r} is {v.get('state')}"
                      + (f" (by session {v.get('session')!r})" if v.get("session") else ""))
    other = [k for k, w in g.items() if k != a.grant and w.get("step") == v.get("step")
             and w.get("state") in ("claimed", "spent")]
    if other:
        raise Refusal("grant_spent", f"step {v.get('step')!r} already spent its token grant {other[0]}")
    if a.session in c.ended_sessions(g):
        raise Refusal("token_agent_ended", f"session {a.session!r} already claimed a token grant")
    v.update(state="claimed", session=a.session, agent=a.agent or "", claimed_at=now())
    c.save_grants(g)
    c.append(c.journal, journal_line(c, "claim", a, step=v["step"], route=v["route"], model=v["model"],
                                     grant=a.grant))
    return 0, {"verdict": "allowed", "cycle": c.cycle_id, "grant": a.grant, "step": v["step"],
               "route": v["route"], "model": v["model"]}


def cmd_record(c, a):
    st = c.step(a.step)
    cost = round(float(a.usd), 8) if _num(a.usd) else None
    if a.usd is None and a.route != "tokens" and st is not None and not st.get("budget_usd"):
        cost = 0.0  # a subscription step with no budget spends nothing; with a budget an unknown cost is its budget
    g = c.grants()
    line = journal_line(c, "call", a, step=a.step, route=a.route, model=a.model, cost=cost,
                        generation=a.generation, grant=a.grant)
    prior_step = c.spent(a.step) if st else 0.0
    prior_cycle = c.spent()

    def stop(ref):
        # The call happened: its line is written whatever is refused, so the journal holds the money.
        line.update(verdict="refused", reason=ref.reason)
        c.append(c.journal, line)
        a._journaled = True
        raise ref

    if st is None:
        stop(Refusal("route_not_planned", f"step {a.step!r} is not in the plan of cycle {c.cycle_id}; "
                     "its call is journaled and counted"))
    try:
        line["fallback"] = match_route(st, a.route, a.model)
    except Refusal as ref:
        stop(ref)
    v = g.get(a.grant) if a.grant else None
    own = a.route == "tokens" and v is not None and v.get("session") == a.session
    if a.session in c.ended_sessions(g) and not own:
        stop(Refusal("token_agent_ended", f"session {a.session!r} claimed a token grant; it records its "
                     "own call and nothing else"))
    # The same call reported again (same step and generation, by the same or an unnamed session, at the
    # same or an unknown cost) is journaled as a duplicate and never counted twice.
    dup = bool(a.generation) and any(
        x.get("event") == "call" and x.get("step") == st["id"] and x.get("generation") == a.generation
        and x.get("session") in ("", None, a.session)
        and (x.get("cost_usd") is None or cost is None or x.get("cost_usd") == cost) for x in c.lines())
    if dup:
        line.update(event="duplicate")
        if a.route == "tokens" and v is not None and v.get("state") == "spent":
            line.update(verdict="refused", reason="grant_spent")
            c.append(c.journal, line)
            a._journaled = True
            raise Refusal("grant_spent", f"generation {a.generation!r} is already recorded; this report is "
                          "a duplicate and is not counted")
        if (a.route == "tokens" and v is not None and v.get("state") == "claimed"
                and v.get("session") == a.session and v.get("step") == st["id"]):
            v.update(state="spent", spent_at=now(), usd=cost, generation=a.generation)
            c.save_grants(g)
        c.append(c.journal, line)
        a._journaled = True
        return 0, {"verdict": "allowed", "duplicate": True, "cycle": c.cycle_id, "step": st["id"],
                   "cost_usd": cost, "step_spent_usd": prior_step, "cycle_spent_usd": prior_cycle}
    if a.route == "tokens":
        ref = None
        if not a.grant:
            ref = Refusal("grant_missing", f"a tokens call on step {st['id']!r} recorded without a grant")
        elif v is None:
            ref = Refusal("grant_unknown", f"grant {a.grant!r} was never issued in cycle {c.cycle_id}")
        elif v.get("step") != st["id"] or v.get("route") != a.route or v.get("model") != a.model:
            ref = Refusal("grant_step_mismatch", f"grant {a.grant!r} is for step {v.get('step')!r} "
                          f"{v.get('route')}/{v.get('model')}, not {st['id']!r} {a.route}/{a.model}")
        elif v.get("state") == "spent":
            ref = Refusal("grant_spent", f"grant {a.grant!r} already has its call recorded")
        elif v.get("state") != "claimed":
            ref = Refusal("grant_missing", f"grant {a.grant!r} is {v.get('state')}, never claimed")
        elif v.get("session") != a.session:
            ref = Refusal("grant_step_mismatch", f"grant {a.grant!r} was claimed by session "
                          f"{v.get('session')!r}, not {a.session!r}")
        if ref is not None:
            stop(ref)
        a._granted = v.get("usd")
        v.update(state="spent", spent_at=now(), usd=cost, generation=a.generation or "")
        c.save_grants(g)
        if cost is None:
            stop(Refusal("cost_unknown", f"a tokens call on step {st['id']!r} recorded without its cost; "
                         "counted as the step's whole budget"))
    counted = cost if cost is not None else float(st.get("budget_usd", 0))
    if prior_step + counted > float(st.get("budget_usd", 0)) + 1e-9:
        stop(Refusal("step_budget_exceeded", f"step {st['id']!r}: spent {prior_step} + {counted} against "
                     f"its budget {st.get('budget_usd')}"))
    if prior_cycle + counted > float(c.plan.get("budget_usd", 0)) + 1e-9:
        stop(Refusal("cycle_budget_exceeded", f"cycle {c.cycle_id}: spent {prior_cycle} + {counted} "
                     f"against its total {c.plan.get('budget_usd')}"))
    granted = getattr(a, "_granted", None)
    if cost is not None and granted is not None and cost > float(granted) + 1e-9:
        stop(Refusal("grant_exceeded", f"step {st['id']!r} cost {cost} against the {granted} its grant "
                     "was issued for"))
    c.append(c.journal, line)
    a._journaled = True
    return 0, {"verdict": "allowed", "cycle": c.cycle_id, "step": st["id"], "cost_usd": cost,
               "step_spent_usd": round(prior_step + counted, 8), "cycle_spent_usd": round(prior_cycle + counted, 8)}


def cmd_status(c, a):
    _need_valid(c)
    steps = {}
    for s in c.plan.get("steps", []) if isinstance(c.plan, dict) else []:
        if isinstance(s, dict) and s.get("id"):
            steps[s["id"]] = {"role": s.get("role"), "route": s.get("route"), "model": s.get("model"),
                              "budget_usd": s.get("budget_usd"), "spent_usd": c.spent(s["id"])}
    states = {}
    for v in c.grants().values():
        states[v.get("state")] = states.get(v.get("state"), 0) + 1
    alarms = len([x for x in c.alarms.read_text(encoding="utf-8").splitlines() if x.strip()]) if c.alarms.exists() else 0
    return 0, {"cycle": c.cycle_id, "budget_usd": c.plan.get("budget_usd"), "spent_usd": c.spent(),
               "steps": steps, "grants": states, "alarms": alarms, "plan_valid": not c.problems}


class _Parser(argparse.ArgumentParser):
    """argparse's own refusals (an unknown route, a cost that is not a number) are refusals too: they
    reach main as a Refusal, so a writing verb's are journaled and alarmed like any other."""

    def error(self, message):
        raise Refusal("usage", f"{self.prog}: {message}", 2)


def _loose(argv):
    """The flags of an argv argparse refused, read by hand, so its refusal can still be journaled."""
    ns = argparse.Namespace(verb=argv[0] if argv and argv[0] in VERBS else "")
    keys = ("plan", "step", "route", "model", "usd", "grant", "generation", "agent", "session",
            "machine", "account")
    for k in keys:
        setattr(ns, k, None)
    for i, x in enumerate(argv):
        if not x.startswith("--") or len(x) < 3:
            continue
        name, _, val = x[2:].partition("=")
        hits = [k for k in keys if k.startswith(name)]  # the prefix a caller may have typed
        if len(hits) == 1:
            setattr(ns, hits[0], val if _ else (argv[i + 1] if i + 1 < len(argv) else None))
    return ns


def parser():
    ap = _Parser(description=__doc__.split("\n")[0], allow_abbrev=False,
                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)

    def common(p, ident=True):
        p.add_argument("--plan", required=True, help="the cycle-route/1 plan file")
        if ident:
            for k in ("agent", "session", "machine", "account"):
                p.add_argument("--" + k)
        return p

    common(sub.add_parser("plan-check", help="validate the plan", allow_abbrev=False), ident=False)
    p = common(sub.add_parser("check-step", help="before a step: allowed or refused", allow_abbrev=False))
    p.add_argument("--step", required=True)
    p.add_argument("--route", required=True, choices=ROUTES)
    p.add_argument("--model", required=True)
    p.add_argument("--usd", type=float, help="the most the call may cost (required on tokens)")
    p = common(sub.add_parser("claim", help="the token agent takes its grant, once", allow_abbrev=False))
    p.add_argument("--grant", required=True)
    p = common(sub.add_parser("record", help="after the call: its real cost", allow_abbrev=False))
    p.add_argument("--step", required=True)
    p.add_argument("--route", required=True, choices=ROUTES)
    p.add_argument("--model", required=True)
    p.add_argument("--usd", type=float)
    p.add_argument("--grant")
    p.add_argument("--generation")
    common(sub.add_parser("status", help="spend, grants, alarms; reads only", allow_abbrev=False), ident=False)
    return ap


VERBS = {"plan-check": cmd_plan_check, "check-step": cmd_check_step, "claim": cmd_claim,
         "record": cmd_record, "status": cmd_status}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        a = parser().parse_args(argv)
    except Refusal as ref:
        a = _loose(argv)
        if a.verb in WRITERS and not a.plan:
            print(json.dumps(refuse_unloaded("", a, ref)))
            return 2
        if a.verb not in WRITERS:
            print(json.dumps({"verdict": "invalid", "reason": ref.reason, "detail": ref.detail}))
            return 2
        try:
            c = Cycle(a.plan)
        except Refusal:
            print(json.dumps(refuse_unloaded(a.plan, a, ref)))
            return 2
        with c.lock():
            print(json.dumps(refuse(c, a, ref, False)))
        return 2
    try:
        c = Cycle(a.plan)
    except Refusal as ref:
        out = refuse_unloaded(a.plan, a, ref) if a.verb in WRITERS else \
            {"verdict": "invalid", "reason": ref.reason, "detail": ref.detail}
        print(json.dumps(out))
        return ref.code
    if a.verb not in WRITERS:
        # plan-check and status only read: no journal line, no alarm; status waits for writers.
        try:
            with (c.lock() if a.verb == "status" else contextlib.nullcontext()):
                code, out = VERBS[a.verb](c, a)
        except Refusal as ref:
            code, out = ref.code, {"verdict": "invalid", "reason": ref.reason, "detail": ref.detail,
                                   "cycle": c.cycle_id}
        print(json.dumps(out))
        return code
    with c.lock():
        try:
            _need_valid(c)
            _need_usage(a)
            code, out = VERBS[a.verb](c, a)
        except Refusal as ref:
            journaled = getattr(a, "_journaled", False)
            try:
                out = refuse(c, a, ref, journaled)
            except Refusal:  # the journal itself is unreadable: the alarm still goes out
                out = refuse(c, a, ref, True)
            print(json.dumps(out))
            return ref.code
    print(json.dumps(out))
    return code


if __name__ == "__main__":
    sys.exit(main())
