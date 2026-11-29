#!/usr/bin/env python3
"""cycle_guard.py: a cycle spends only on the routes its plan fixed; every other step is refused in code.

`references/cycle-guard.md` is the doctrine. Standard library only. Every verb takes --plan FILE (a
cycle-route/1 plan); the journal, the grants and the alarms live beside it (journal.jsonl,
grants.json, alarms.jsonl) and are written under one exclusive lock.

    plan-check
             Every structural problem of the plan and every token step or token fallback whose
             role is not spec or verdict. Exit 2 when there is one.
    check-step --step S --route R --model M [--usd X] [identity]
             Before a step: refuses a step the plan does not name, tokens for a role other than
             spec or verdict, a route or model that is neither the step's own nor a listed
             fallback, a call over its step's budget or the cycle's total, a session that already
             spent a token grant. A tokens call gets a single-use grant.
    claim    --grant G --session ID [identity]
             The token agent takes its grant, once. A second claim is refused, and the session is
             spent: it may record its own call and take nothing else.
    record   --step S --route R --model M [--usd X] [--grant G] [--generation ID] [identity]
             After the call: appends it with its real cost and re-checks the budgets with it. A
             refused record is still journaled: the money is spent either way.
    status   Spend per step against its budget, the cycle total, grants by state, alarms.

identity: --agent, --session, --machine, --account (a label, never a credential).

Every verb prints one JSON object. Exit 0 allowed, 2 usage or an invalid plan, 3 refused. A refusal
appends an alarm record and runs the host's alarm command ($TASK_PIPELINE_CYCLE_ALARM, else the
plan's alarm_command), the record as JSON on stdin; with neither, the line for the CEO is printed on
stderr.
"""
import argparse
import contextlib
import datetime
import json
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


class Refusal(Exception):
    def __init__(self, reason, detail, code=3):
        super().__init__(detail)
        self.reason, self.detail, self.code = reason, detail, code


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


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
    if not _num(p.get("budget_usd")) or p.get("budget_usd") < 0:
        bad("plan_invalid", "budget_usd is missing or negative")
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
        if not _num(s.get("budget_usd")) or s.get("budget_usd") < 0:
            bad("plan_invalid", f"{where}.budget_usd is missing or negative")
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
            raise Refusal("plan_invalid", f"no plan at {self.plan_path}", 2)
        except (OSError, ValueError) as e:
            raise Refusal("plan_invalid", f"the plan cannot be read: {e}", 2)
        self.problems = plan_problems(self.plan)

    @property
    def cycle_id(self):
        return self.plan.get("cycle", "") if isinstance(self.plan, dict) else ""

    def step(self, sid):
        for s in self.plan.get("steps", []):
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
        if not self.journal.exists():
            return []
        out = []
        for raw in self.journal.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(raw))
            except ValueError:
                continue  # a torn line is skipped, never read as a cost
        return out

    def append(self, path, rec):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")

    def grants(self):
        if not self.grants_file.exists():
            return {}
        try:
            return json.loads(self.grants_file.read_text(encoding="utf-8"))
        except ValueError:
            raise Refusal("plan_invalid", f"{self.grants_file.name} is unreadable; nothing is granted "
                          "until it is repaired", 2)

    def save_grants(self, g):
        tmp = self.grants_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(g, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.grants_file)

    def spent(self, sid=None):
        """Journaled spend, of one step or the cycle. An unknown cost counts as its step's whole budget."""
        total = 0.0
        for x in self.lines():
            if x.get("event") != "call" or (sid is not None and x.get("step") != sid):
                continue
            c = x.get("cost_usd")
            if c is None:
                st = self.step(x.get("step")) or {}
                c = st.get("budget_usd", 0) or 0
            total += float(c)
        return round(total, 8)

    def ended_sessions(self, g):
        return {v.get("session") for v in g.values() if v.get("state") in ("claimed", "spent") and v.get("session")}


def identity(a):
    return {"agent": a.agent or "", "session": a.session or "", "machine": a.machine or "",
            "account": a.account or ""}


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


def run_alarm(c, rec):
    """The alarm record goes to the host's command, or the CEO line is printed. Returns the hook outcome."""
    env_cmd = os.environ.get("TASK_PIPELINE_CYCLE_ALARM", "").strip()
    argv = shlex.split(env_cmd) if env_cmd else (c.plan.get("alarm_command") if isinstance(c.plan, dict) else None)
    if not argv:
        print(rec["ceo_line"], file=sys.stderr)
        return "printed"
    try:
        r = subprocess.run(argv, input=json.dumps(rec), text=True, capture_output=True, timeout=HOOK_TIMEOUT)
    except subprocess.TimeoutExpired:
        outcome = f"failed: timeout after {HOOK_TIMEOUT}s"
    except OSError as e:
        outcome = f"failed: {e.__class__.__name__}: {e}"
    else:
        outcome = "ran" if r.returncode == 0 else f"failed: exit {r.returncode}"
    if outcome != "ran":
        print(rec["ceo_line"] + f" [alarm command {outcome}]", file=sys.stderr)
    return outcome


def refuse(c, a, ref, event_step=None, route=None, model=None, cost=None, generation=None, grant=None,
           already_journaled=False):
    """Journal the refusal, write the alarm, run the hook. The caller prints and exits."""
    line = journal_line(c, "refusal", a, step=event_step, route=route, model=model, cost=cost,
                        generation=generation, grant=grant, verdict="refused", reason=ref.reason,
                        detail=ref.detail)
    if not already_journaled:
        c.append(c.journal, line)
    rec = dict(line, schema="cycle-alarm/1", ceo_line=(
        f"ALARM cycle {c.cycle_id}: step {event_step or '?'} refused ({ref.reason}): {ref.detail}"))
    rec["hook"] = run_alarm(c, rec)
    c.append(c.alarms, rec)
    return {"verdict": "refused", "reason": ref.reason, "detail": ref.detail, "cycle": c.cycle_id,
            "step": event_step or ""}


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


def check_budgets(c, st, usd, route):
    step_spent, cycle_spent = c.spent(st["id"]), c.spent()
    sb, cb = float(st.get("budget_usd", 0)), float(c.plan.get("budget_usd", 0))
    if step_spent + usd > sb + 1e-9 or (route == "tokens" and step_spent >= sb):
        raise Refusal("step_budget_exceeded", f"step {st['id']!r}: spent {step_spent} + {usd} against "
                      f"its budget {sb}")
    if cycle_spent + usd > cb + 1e-9 or (route == "tokens" and cycle_spent >= cb):
        raise Refusal("cycle_budget_exceeded", f"cycle {c.cycle_id}: spent {cycle_spent} + {usd} against "
                      f"its total {cb}")


def cmd_plan_check(c, a):
    if c.problems:
        return 2, {"verdict": "invalid", "cycle": c.cycle_id, "problems": c.problems}
    steps = c.plan["steps"]
    return 0, {"verdict": "valid", "cycle": c.cycle_id, "steps": len(steps),
               "token_steps": [s["id"] for s in steps if s["route"] == "tokens"],
               "budget_usd": c.plan["budget_usd"]}


def _need_valid(c):
    """A structurally broken plan stops every verb. A token-role violation is refused per step, at the
    step that carries it, so the plan's other steps still run."""
    broken = [p for p in c.problems if p["reason"] == "plan_invalid"]
    if broken:
        raise Refusal("plan_invalid", "; ".join(p["detail"] for p in broken[:5]), 2)


def cmd_check_step(c, a):
    _need_valid(c)
    st = c.step(a.step)
    if st is None:
        raise Refusal("route_not_planned", f"step {a.step!r} is not in the plan of cycle {c.cycle_id}")
    fallback = match_route(st, a.route, a.model)
    g = c.grants()
    if a.session and a.session in c.ended_sessions(g):
        raise Refusal("token_agent_ended", f"session {a.session!r} spent a token grant; it ends, "
                      "the next step runs in a new session")
    usd = float(a.usd or 0)
    check_budgets(c, st, usd, a.route)
    out = {"verdict": "allowed", "cycle": c.cycle_id, "step": st["id"], "role": st["role"],
           "route": a.route, "model": a.model, "fallback": fallback}
    grant = None
    if a.route == "tokens":
        used = [k for k, v in g.items() if v.get("step") == st["id"] and v.get("state") in ("claimed", "spent")]
        if used:
            raise Refusal("grant_spent", f"step {st['id']!r} already spent its token grant {used[0]}; "
                          "a retry is a new step in the plan")
        open_ = [k for k, v in g.items() if v.get("step") == st["id"] and v.get("state") == "issued"
                 and v.get("route") == a.route and v.get("model") == a.model]
        grant = open_[0] if open_ else "g-" + uuid.uuid4().hex[:16]
        if not open_:
            g[grant] = {"cycle": c.cycle_id, "step": st["id"], "route": a.route, "model": a.model,
                        "state": "issued", "issued_at": now(), "usd": usd}
            c.save_grants(g)
        out["grant"] = grant
    c.append(c.journal, journal_line(c, "check", a, step=st["id"], route=a.route, model=a.model,
                                     cost=None, grant=grant, fallback=fallback))
    return 0, out


def cmd_claim(c, a):
    _need_valid(c)
    g = c.grants()
    v = g.get(a.grant)
    if v is None:
        raise Refusal("grant_unknown", f"grant {a.grant!r} was never issued in cycle {c.cycle_id}")
    a._step = v.get("step")
    if v.get("state") != "issued":
        raise Refusal("grant_spent", f"grant {a.grant!r} is already {v.get('state')} "
                      f"(by session {v.get('session')!r})")
    if a.session in c.ended_sessions(g):
        raise Refusal("token_agent_ended", f"session {a.session!r} already spent a token grant")
    v.update(state="claimed", session=a.session, agent=a.agent or "", claimed_at=now())
    c.save_grants(g)
    c.append(c.journal, journal_line(c, "claim", a, step=v["step"], route=v["route"], model=v["model"],
                                     grant=a.grant))
    return 0, {"verdict": "allowed", "cycle": c.cycle_id, "grant": a.grant, "step": v["step"],
               "route": v["route"], "model": v["model"]}


def cmd_record(c, a):
    _need_valid(c)
    st = c.step(a.step)
    if st is None:
        raise Refusal("route_not_planned", f"step {a.step!r} is not in the plan of cycle {c.cycle_id}")
    cost = None if a.usd is None else round(float(a.usd), 8)
    if cost is None and a.route != "tokens":
        cost = 0.0
    line = journal_line(c, "call", a, step=st["id"], route=a.route, model=a.model, cost=cost,
                        generation=a.generation, grant=a.grant)
    g = c.grants()
    # The call happened: its line is written first, so the journal holds it whatever is refused below.
    prior_step, prior_cycle = c.spent(st["id"]), c.spent()
    try:
        fallback = match_route(st, a.route, a.model)
        line["fallback"] = fallback
    except Refusal as ref:
        line.update(verdict="refused", reason=ref.reason)
        c.append(c.journal, line)
        raise
    if a.route == "tokens":
        v = g.get(a.grant) if a.grant else None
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
            ref = Refusal("grant_missing", f"grant {a.grant!r} was never claimed")
        elif a.session and v.get("session") and a.session != v.get("session"):
            ref = Refusal("grant_step_mismatch", f"grant {a.grant!r} was claimed by session "
                          f"{v.get('session')!r}, not {a.session!r}")
        if ref is None:
            v.update(state="spent", spent_at=now(), usd=cost)
            c.save_grants(g)
        if ref is None and cost is None:
            ref = Refusal("cost_unknown", f"a tokens call on step {st['id']!r} recorded without its cost; "
                          "counted as the step's whole budget")
        if ref is not None:
            line.update(verdict="refused", reason=ref.reason)
            c.append(c.journal, line)
            raise ref
    counted = cost if cost is not None else float(st.get("budget_usd", 0))
    ref = None
    if prior_step + counted > float(st.get("budget_usd", 0)) + 1e-9:
        ref = Refusal("step_budget_exceeded", f"step {st['id']!r}: spent {prior_step} + {counted} against "
                      f"its budget {st.get('budget_usd')}")
    elif prior_cycle + counted > float(c.plan.get("budget_usd", 0)) + 1e-9:
        ref = Refusal("cycle_budget_exceeded", f"cycle {c.cycle_id}: spent {prior_cycle} + {counted} "
                      f"against its total {c.plan.get('budget_usd')}")
    if ref is not None:
        line.update(verdict="refused", reason=ref.reason)
    c.append(c.journal, line)
    if ref is not None:
        raise ref
    return 0, {"verdict": "allowed", "cycle": c.cycle_id, "step": st["id"], "cost_usd": cost,
               "step_spent_usd": round(prior_step + counted, 8), "cycle_spent_usd": round(prior_cycle + counted, 8)}


def cmd_status(c, a):
    steps = {}
    for s in c.plan.get("steps", []) if isinstance(c.plan, dict) else []:
        if isinstance(s, dict) and s.get("id"):
            steps[s["id"]] = {"role": s.get("role"), "route": s.get("route"), "model": s.get("model"),
                              "budget_usd": s.get("budget_usd"), "spent_usd": c.spent(s["id"])}
    g = c.grants()
    states = {}
    for v in g.values():
        states[v.get("state")] = states.get(v.get("state"), 0) + 1
    alarms = len([x for x in c.alarms.read_text(encoding="utf-8").splitlines() if x.strip()]) if c.alarms.exists() else 0
    return 0, {"cycle": c.cycle_id, "budget_usd": c.plan.get("budget_usd"), "spent_usd": c.spent(),
               "steps": steps, "grants": states, "alarms": alarms, "plan_valid": not c.problems}


def parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)

    def common(p, ident=True):
        p.add_argument("--plan", required=True, help="the cycle-route/1 plan file")
        if ident:
            for k in ("agent", "session", "machine", "account"):
                p.add_argument("--" + k)
        return p

    common(sub.add_parser("plan-check", help="validate the plan"), ident=False)
    p = common(sub.add_parser("check-step", help="before a step: allowed or refused"))
    p.add_argument("--step", required=True)
    p.add_argument("--route", required=True, choices=ROUTES)
    p.add_argument("--model", required=True)
    p.add_argument("--usd", type=float, default=0.0, help="the most the call may cost")
    p = common(sub.add_parser("claim", help="the token agent takes its grant, once"))
    p.add_argument("--grant", required=True)
    p = common(sub.add_parser("record", help="after the call: its real cost"))
    p.add_argument("--step", required=True)
    p.add_argument("--route", required=True, choices=ROUTES)
    p.add_argument("--model", required=True)
    p.add_argument("--usd", type=float)
    p.add_argument("--grant")
    p.add_argument("--generation")
    common(sub.add_parser("status", help="spend, grants, alarms"), ident=False)
    return ap


VERBS = {"plan-check": cmd_plan_check, "check-step": cmd_check_step, "claim": cmd_claim,
         "record": cmd_record, "status": cmd_status}


def main(argv=None):
    a = parser().parse_args(argv)
    if a.verb == "claim" and not a.session:
        print(json.dumps({"verdict": "refused", "reason": "usage", "detail": "claim needs --session"}))
        return 2
    if getattr(a, "usd", None) is not None and a.usd < 0:
        print(json.dumps({"verdict": "refused", "reason": "usage", "detail": "--usd is negative"}))
        return 2
    try:
        c = Cycle(a.plan)
    except Refusal as ref:
        print(json.dumps({"verdict": "invalid", "reason": ref.reason, "detail": ref.detail}))
        return ref.code
    # plan-check and status only read: they take no lock, so they create nothing beside the plan.
    with (c.lock() if a.verb in ("check-step", "claim", "record") else contextlib.nullcontext()):
        try:
            code, out = VERBS[a.verb](c, a)
        except Refusal as ref:
            step = getattr(a, "step", None) or getattr(a, "_step", None)
            # An invalid plan met at run time stops the step too: it is alarmed like any refusal,
            # and its exit stays 2 so a caller can tell a broken plan from a refused step.
            out = refuse(c, a, ref, event_step=step, route=getattr(a, "route", None),
                         model=getattr(a, "model", None), cost=getattr(a, "usd", None),
                         generation=getattr(a, "generation", None), grant=getattr(a, "grant", None),
                         already_journaled=(a.verb == "record" and ref.code == 3))
            if ref.code == 2:
                out["verdict"] = "invalid"
            print(json.dumps(out))
            return ref.code
    print(json.dumps(out))
    return code


if __name__ == "__main__":
    sys.exit(main())
