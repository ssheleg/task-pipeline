#!/usr/bin/env python3
"""cycle_guard.py: the cycle watcher's hard rules, refused in code (cycle v2 spec section 3, TP-1, WP-1).

`references/cycle-guard.md` is the doctrine; `templates/route-plan.schema.json` the plan's shape. Standard
library only, no estate knowledge: the estate's adapters (alarm, dispatch, judges, the token caller, the
watcher) call this file and nothing else decides a route.

Every command takes --dir docs/cycles/<iteration>, the cycle directory. It holds route-plan.json
(route-plan/1), journal.jsonl (cycle-journal/1, appended under an exclusive lock on <dir>/.lock),
reservations.json, alarms.jsonl (the alarm hook's file, read for W-9), lessons-read.json and frozen/
(one copy of every frozen or amended plan, by SHA-256).

    plan check                     the plan's rules; exit 3 with one `refused:` line per problem
    plan freeze [--check-only]     check, need lessons-read.json, journal `plan-frozen` with the hash
    plan amend --reason R --by A   re-check, refuse a lowered reserve or raised token limits, journal it
    authorize --step --actor --route --provider --model --machine [--fallback-from S] [--request
              --thread --tags a,b] [--usd X] [--exception E] [--pulse-dir D] [--dry-run]
                                   W-1 to W-7 and W-10 before a step runs; reserves its budget atomically
    record --step --actor --outcome done|cut|failed|unfinished|queued|enqueue-failed --seconds N --cost-usd X [--session
           --account --pool --ref --finish --tokens-in --tokens-out --reservation RID]
                                   the call after the step; settles its USD, token and judge reservation
                                   (with --reservation that grant's only; a settled one is a no-op, exit 0)
    record --event E --step S --actor A [--outcome --session --ref]   a watcher event (no plan step needed)
    record --import FILE           a watcher journal (journal.watcher.jsonl), each line once
    release --step --actor --evidence <kind>:<ref> [--reservation RID]   frees a slot and its minutes, verified
                                   termination only (with --reservation that grant's; a no-op once it holds none)
    gate --stage S [--repo NAME=PATH]   every gate the frozen plan declares for S, by type (W-8, W-9, W-12, W-13)
    audit [--stage S]              the journal against the plan after the fact (W-2, W-8); exit 4 per finding
    status [--json]                budgets, reservations, token requests, alarms, gates, STOP reasons

Exit codes: 0 ok, 2 schema or usage, 3 refused (stdout `refused: W-<n> <reason>`), 4 deviation found.
Every refusal outside --dry-run and `plan check` journals a `refuse` event and raises one alarm per key
`W-<n>:<step>` through the plan's `hooks.escalate` (or $CYCLE_GUARD_ESCALATE), called with --dir --rule
--step --reason --actor. A hook that fails leaves an undelivered record in alarms.jsonl, and `gate` stays
shut until it is delivered (W-9). $CYCLE_GUARD_NOW (ISO, UTC) replaces the clock for fixtures.
An exception (W-3 only, D-41) applies only when named with --exception, and only when the committed registry
(cycle-exceptions/1 at tools/cycle/exceptions.json in the cycle directory's checkout, no override) holds an
identical entry, read from HEAD's blob, a regular file whose bytes on disk equal it, and that blob equal to the
one on origin's default branch after a bounded fetch (D-60; an unreachable origin refuses); `plan check`
and `plan freeze` refuse a plan exception the registry does not hold.
Not in this build (WP-8): `audit --observed` (exit 2, never a silent pass) and W-11 pulses (--pulse-dir is
accepted and journaled, not checked).
"""
import argparse
import contextlib
import datetime
import hashlib
import json
import math
import os
import shlex
import signal
import subprocess
import sys
import time
import uuid

try:
    import fcntl
except ImportError:  # not POSIX: one writer at a time is then the host's to keep
    fcntl = None

PLAN_SCHEMA = "route-plan/1"
JOURNAL_SCHEMA = "cycle-journal/1"
ROUTES = ("subscription", "tokens")
PROVIDERS = ("claude-code", "codex", "kimi-code", "openrouter")
FAMILY = {"claude-code": "anthropic", "codex": "openai", "kimi-code": "moonshot"}
TOKEN_ROLES = ("spec-author", "verdict")
NEVER_EXEMPT = ("builder", "analyst", "spec-author")
STAGES = tuple([f"I{n}" for n in range(1, 8)] + [f"D{n}" for n in range(1, 6)]
               + [f"B{n}" for n in range(1, 6)] + [f"K{n}" for n in range(1, 6)]
               + [f"R{n}" for n in range(1, 4)] + [f"L{n}" for n in range(1, 9)] + ["L4a"])
# D-42: `judge` in reserve.roles exempts only judges of these stages, which draw on reserve.closing.
CLOSING_STAGES = ("L4a", "L5", "L6", "L7", "L8")
CLOSING_DIMS = ("judge_calls", "session_minutes")
ENVELOPE_STAGES = tuple([f"I{n}" for n in range(1, 8)] + ["D1", "D2", "D3"])
GATE_TYPES = ("judge", "mechanical", "final-verdict")
OUTCOMES = ("done", "cut", "failed", "unfinished", "queued", "enqueue-failed")
# `queued` (the dispatcher's record after `studio idle queue --add`) journals the call and keeps the reservation
# open for the session's own close; `enqueue-failed` journals it and frees it, since no session started.
OPEN_OUTCOMES = ("queued",)
# A call settles its authorize only with one of these, named explicitly (W-8): a call with no outcome settles nothing.
TERMINAL_OUTCOMES = tuple(o for o in OUTCOMES if o not in OPEN_OUTCOMES)
EVIDENCE = ("studio-absent", "idle-stop", "dispatch-ended", "process-exit")
# Events a caller may journal with `record --event` or `--import`: observations, never grants.
OBSERVED_EVENTS = ("heartbeat-miss", "repair", "alarm", "refuse", "wait", "drill", "fallback", "degraded",
                   "owner-touch", "plan-item", "small-fix", "stop", "deviation", "control-takeover",
                   "control-handback", "seal-boundary", "seal", "seal-final", "judge")
IMPORT_EVENTS = OBSERVED_EVENTS + ("call",)
# A call's provenance: its authorize fixes all four, a call may repeat them, never change them (W-12).
PROVENANCE = ("route", "provider", "model", "machine")
EXPIRY_GRACE_MIN = 15
GATE_TIMEOUT = 900
REASONING_DEFAULT = 12000  # the token caller's default reasoning cap inside max_tokens


class Refused(Exception):
    def __init__(self, rule, reason, step=None, extra=None):
        super().__init__(reason)
        self.rule, self.reason, self.step, self.extra = rule, reason, step, extra


class Usage(Exception):
    pass


def now_dt():
    env = os.environ.get("CYCLE_GUARD_NOW")
    if env:
        try:
            return datetime.datetime.strptime(env, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            raise Usage("CYCLE_GUARD_NOW must be YYYY-MM-DDTHH:MM:SSZ")
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return None


def num(v):
    """A finite, non-negative number (bool excluded): NaN would make every budget comparison false."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        return math.isfinite(v) and v >= 0
    except OverflowError:
        return False


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def plan_hash(plan):
    return hashlib.sha256(canon(plan).encode("utf-8")).hexdigest()


def hashed_account(a):
    if not a:
        return None
    return a if a.startswith("h:") else "h:" + hashlib.sha256(a.encode("utf-8")).hexdigest()[:6]


def split_tags(s):
    return [t for t in (x.strip() for x in (s or "").replace(" ", ",").split(",")) if t]


# ---- the plan's rules -------------------------------------------------------------------------------------------

def schema_problems(p):
    """Shape problems that make the plan unreadable (exit 2)."""
    if not isinstance(p, dict):
        return ["the plan is not a JSON object"]
    out = []
    if p.get("schema") != PLAN_SCHEMA:
        out.append(f"schema is {p.get('schema')!r}, expected {PLAN_SCHEMA!r}")
    if not isinstance(p.get("iteration"), str) or not p.get("iteration"):
        out.append("iteration is missing")
    if p.get("kind") not in ("envelope", "full"):
        out.append(f"kind is {p.get('kind')!r}, expected envelope or full")
    steps = p.get("steps")
    if not isinstance(steps, list) or not steps:
        out.append("steps is missing or empty")
        return out
    seen = set()
    for i, s in enumerate(steps):
        if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not s.get("id"):
            out.append(f"steps[{i}] is not an object with an id")
        elif s["id"] in seen:
            out.append(f"step {s['id']} is a duplicate id")
        else:
            seen.add(s["id"])
    for k in ("budget", "gates"):
        if not isinstance(p.get(k), dict):
            out.append(f"{k} is missing or not an object")
    for k in ("reserve", "hooks", "pools"):
        if k in p and not isinstance(p[k], (dict, list) if k == "pools" else dict):
            out.append(f"{k} is not an object")
    if "exceptions" in p and not isinstance(p["exceptions"], list):
        out.append("exceptions is not a list")
    return out


def owner_word_of(p):
    w = p.get("owner_word") or (p.get("budget") or {}).get("owner_word")
    return w if isinstance(w, str) and w.strip() else None


def valid_exceptions(p):
    """Exceptions that hold: rule W-3, a token role, a positive request count, this iteration, an owner_word."""
    out = []
    for e in p.get("exceptions") or []:
        if (isinstance(e, dict) and e.get("rule") == "W-3" and e.get("role") in TOKEN_ROLES
                and isinstance(e.get("requests"), int) and not isinstance(e.get("requests"), bool)
                and e["requests"] > 0 and e.get("iteration") == p.get("iteration")
                and isinstance(e.get("owner_word"), str) and e["owner_word"].strip()
                and isinstance(e.get("id"), str) and e["id"]):
            out.append(e)
    return out


# ---- the committed exception registry (D-60) --------------------------------------------------------------------

REGISTRY_SCHEMA = "cycle-exceptions/1"
REGISTRY_DEFAULT = os.path.join("tools", "cycle", "exceptions.json")
REGISTRY_FIELDS = ("rule", "role", "requests", "iteration", "owner_word")
GIT_TIMEOUT = 20
ORIGIN_TIMEOUT = 10  # D-60: the bounded fetch of origin's default branch, in seconds, for all its calls together


def _git_env():
    """The caller's environment without any GIT_* variable (GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE,
    GIT_REPLACE_REF_BASE, GIT_CONFIG_* and the rest would choose another repository or other objects), and with
    replace objects off, so what git reads is the checkout's own HEAD."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    return env


def _git(cwd, *args, binary=False):
    """A git call on the checkout at cwd: literal pathspecs (a glob in a file name never matches another file), no
    replace objects, no GIT_* variable from the caller. None when git cannot run."""
    try:
        p = subprocess.run(["git", "--no-replace-objects", "--literal-pathspecs", "-C", cwd] + list(args),
                           capture_output=True, text=not binary, timeout=GIT_TIMEOUT, env=_git_env(),
                           **({} if binary else {"errors": "replace"}))
    except (OSError, subprocess.SubprocessError):
        return None
    return p


def _git_net(cwd, deadline, *args):
    """A git call that may reach origin, bounded by deadline (time.monotonic()): no prompt, its own process group,
    killed whole when time runs out. None when it cannot run or runs out of time."""
    left = deadline - time.monotonic()
    if left <= 0:
        return None
    env = dict(_git_env(), GIT_TERMINAL_PROMPT="0")
    try:
        p = subprocess.Popen(["git", "--no-replace-objects", "-C", cwd] + list(args), stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", env=env,
                             start_new_session=True)
    except OSError:
        return None
    try:
        out, err = p.communicate(timeout=left)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(OSError):
            os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return None
    return subprocess.CompletedProcess(p.args, p.returncode, out, err)


def origin_mismatch(root, rel, head_blob):
    """None when HEAD's registry blob is the one on origin's default branch, read after a bounded fetch (D-60);
    else why not. An unreachable origin, one that names no default branch, or a branch without the file refuses:
    an unmerged registry edit grants nothing."""
    deadline = time.monotonic() + ORIGIN_TIMEOUT
    url = _git(root, "config", "--get", "remote.origin.url")
    if url is None or url.returncode != 0 or not url.stdout.strip():
        # Without a configured remote git would read a directory named origin as a repository path.
        return "the checkout has no origin remote, so the registry cannot be shown merged"
    ls = _git_net(root, deadline, "ls-remote", "--symref", "origin", "HEAD")
    if ls is None or ls.returncode != 0:
        return f"origin is unreachable within {ORIGIN_TIMEOUT} s, so the registry cannot be shown merged"
    ref = sha = None
    for ln in ls.stdout.splitlines():
        head, _, name = ln.partition("\t")
        if name.strip() != "HEAD":
            continue
        if head.startswith("ref: "):
            ref = head[len("ref: "):].strip()
        elif len(head.strip()) in (40, 64):
            sha = head.strip()
    if not ref or not ref.startswith("refs/heads/") or not sha:
        return "origin names no default branch, so the registry cannot be shown merged"
    have = _git(root, "cat-file", "-e", f"{sha}^{{commit}}")
    if have is None or have.returncode != 0:
        f = _git_net(root, deadline, "fetch", "--quiet", "--no-tags", "origin", ref)
        have = _git(root, "cat-file", "-e", f"{sha}^{{commit}}")
        if f is None or f.returncode != 0 or have is None or have.returncode != 0:
            return (f"origin's default branch {ref} cannot be fetched within {ORIGIN_TIMEOUT} s, so the registry "
                    "cannot be shown merged")
    ob = _git(root, "rev-parse", "--verify", "--quiet", f"{sha}:{rel}")
    blob = ob.stdout.strip() if ob is not None and ob.returncode == 0 else None
    if blob != head_blob:
        return (f"the registry in HEAD differs from origin's default branch {ref} at {sha[:12]}"
                + ("" if blob else " (no registry there)") + ": an unmerged registry grants nothing")
    return None


def git_root(path):
    """The top of the git checkout holding path (a directory), or None."""
    p = _git(path, "rev-parse", "--show-toplevel")
    return p.stdout.strip() if p is not None and p.returncode == 0 and p.stdout.strip() else None


def project_checkout(root):
    """True when root is a working tree its own repository knows (a .git file pointing at another repository's
    gitdir is not), and not a repository made inside another checkout (a submodule excepted). What this cannot tell
    is a .git replaced wholesale: the guard trusts the checkout's own repository, and D-60's origin check pins it."""
    wt = _git(root, "worktree", "list", "--porcelain")
    trees = {os.path.realpath(ln[len("worktree "):]) for ln in (wt.stdout.splitlines() if wt and wt.returncode == 0
                                                                 else []) if ln.startswith("worktree ")}
    if os.path.realpath(root) not in trees:
        return False
    parent = os.path.dirname(os.path.realpath(root))
    outer = git_root(parent) if parent != os.path.realpath(root) else None
    if outer:
        sup = _git(root, "rev-parse", "--show-superproject-working-tree")
        if sup is None or sup.returncode != 0 or os.path.realpath(sup.stdout.strip() or "/nonexistent") != \
                os.path.realpath(outer):
            return False
    return True


def registry_path(cy):
    """(the registry, the checkout it sits in): tools/cycle/exceptions.json under the git root of the cycle
    directory, the only path D-60 reads. No flag, plan field or variable picks another file or repository."""
    root = git_root(cy.dir)
    if root:
        # The cycle directory must sit inside the project's checkout: a repository made in the cycle directory
        # itself (git init, or a .git file there) is not the project's history and grants nothing.
        rr, cd = os.path.realpath(root), os.path.realpath(cy.dir)
        if rr == cd or rr.startswith(cd + os.sep) or not project_checkout(rr):
            root = None
    return (os.path.join(root, REGISTRY_DEFAULT) if root else None), root


def registry_blob(path, root):
    """(the committed bytes, None, the blob id and the path git knows) when path is a regular file tracked in HEAD
    of the cycle's checkout and its bytes on disk equal that blob, else (None, why not, None, None). The bytes
    parsed are HEAD's, never the disk's, so an edit git does not report (skip-worktree, assume-unchanged), a
    symlink or a staged change grants nothing (fabric-workspace tools/cycle/fable_call.py registry_committed, made
    stricter). Whether origin holds the same blob is origin_mismatch's, asked after the parse."""
    if not root:
        return None, ("the cycle directory is in no git checkout of the project (none; its own repository; a "
                      "repository nested in another checkout; or a .git that points at another repository), so no "
                      "committed registry can be read"), None, None
    # The blob is read at the literal canonical Git path, never at where the disk resolves it: a symlinked
    # ancestor (tools, tools/cycle) would point both the HEAD and the origin reads at another merged file (Codex
    # round 2 on PR #207). So the path must be the canonical one under root, and no component of it a symlink.
    if not path or os.path.normpath(path) != os.path.normpath(os.path.join(root, REGISTRY_DEFAULT)):
        return None, f"the registry {path} is not {REGISTRY_DEFAULT} of the checkout {root}", None, None
    parts = REGISTRY_DEFAULT.split(os.sep)
    for i in range(1, len(parts)):
        anc = os.path.join(root, *parts[:i])
        if os.path.islink(anc):
            return None, (f"the registry's ancestor {os.path.join(*parts[:i])} is a symlink: a redirected path "
                          "grants nothing"), None, None
    if not os.path.lexists(path):
        return None, f"no registry file at {path}", None, None
    if os.path.islink(path) or not os.path.isfile(path):
        return None, f"the registry {path} is not a regular file (a symlink or another kind)", None, None
    real_root = os.path.realpath(root)
    rel = "/".join(parts)
    t = _git(real_root, "ls-tree", "HEAD", "--", rel)
    if t is None or t.returncode != 0 or not t.stdout.strip():
        return None, f"the registry {path} is not tracked in HEAD", None, None
    mode, _, blob_id = t.stdout.split()[:3]
    if mode not in ("100644", "100755"):
        return None, f"the registry {path} is not a regular file in HEAD (mode {mode})", None, None
    b = _git(real_root, "cat-file", "blob", f"HEAD:{rel}", binary=True)
    if b is None or b.returncode != 0:
        return None, f"the registry {path} cannot be read from HEAD", None, None
    try:
        with open(path, "rb") as fh:
            disk = fh.read()
    except OSError as e:
        return None, f"the registry {path} cannot be read: {e.__class__.__name__}", None, None
    st = _git(real_root, "status", "--porcelain", "--", rel)
    if disk != b.stdout or st is None or st.returncode != 0 or st.stdout.strip():
        return None, f"the registry {path} has an uncommitted change", None, None
    return b.stdout, None, blob_id, rel


def load_registry(path, root, want_sha=False):
    """(entries keyed by exception id, None) from a committed cycle-exceptions/1 file, or ({}, why it grants
    nothing). Never raises: a missing, edited or malformed registry grants no exception. With want_sha, a third
    item: the SHA-256 of the very blob that was parsed, for the journal."""
    out = _load_registry(path, root)
    return out if want_sha else out[:2]


def _load_registry(path, root):
    blob, why, blob_id, rel = registry_blob(path, root)
    if why:
        return {}, why, None
    sha = hashlib.sha256(blob).hexdigest()
    try:
        doc = json.loads(blob.decode("utf-8"))
    except (ValueError, RecursionError) as e:
        return {}, f"the registry {path} cannot be read: {e.__class__.__name__}", None
    if not isinstance(doc, dict) or doc.get("schema") != REGISTRY_SCHEMA or not isinstance(doc.get("exceptions"),
                                                                                          dict):
        return {}, f"the registry {path} is not {REGISTRY_SCHEMA} with an exceptions object", None
    why = origin_mismatch(os.path.realpath(root), rel, blob_id)
    if why:
        return {}, why, None
    return doc["exceptions"], None, sha


def registry_mismatch(e, reg, why, path):
    """Why the registry does not grant plan exception e, or None when an identical entry is registered."""
    eid = e.get("id")
    if why:
        return f"exception {eid} grants nothing: {why}"
    r = reg.get(eid) if isinstance(eid, str) else None
    if not isinstance(r, dict):
        return f"exception {eid} is not in the committed registry {path}"
    for k in REGISTRY_FIELDS:
        if r.get(k) != e.get(k) or type(r.get(k)) is not type(e.get(k)):
            return (f"exception {eid}: the plan's {k} {e.get(k)!r} differs from the registry's {r.get(k)!r}; "
                    "the registry binds it")
    return None


def registry_problems(cy, plan):
    """W-3 problems of the plan's exceptions against the committed registry (D-60): one per exception."""
    excs = [e for e in plan.get("exceptions") or [] if isinstance(e, dict)]
    if not excs:
        return []
    path, root = registry_path(cy)
    reg, why = load_registry(path, root)
    out = []
    for e in excs:
        m = registry_mismatch(e, reg, why, path)
        if m:
            out.append(("W-3", m))
    return out


def pool_hosts(p, pool):
    pools = p.get("pools")
    if isinstance(pools, dict):
        hosts = pools.get(pool)
        return hosts if isinstance(hosts, list) else None
    if isinstance(pools, list):
        return pools if pool in pools else None
    return None


def rule_problems(p):
    """Every rule the plan breaks, as (rule, reason). An empty list is a valid plan."""
    out = []

    def bad(rule, reason):
        out.append((rule, reason))

    steps = p["steps"]
    by_id = {s["id"]: s for s in steps}
    budget = p["budget"]
    gates = p["gates"]
    reserve = p.get("reserve") or {}
    owner = owner_word_of(p)

    hooks = p.get("hooks") if isinstance(p.get("hooks"), dict) else {}
    if "registry" in hooks:
        bad("W-3", f"hooks.registry is {hooks['registry']!r}: D-60 reads tools/cycle/exceptions.json only, with no "
                   "override")
    if not num(budget.get("usd")):
        bad("W-7", "budget.usd is missing, negative or not finite")
    for k in ("token_roles", "token_requests"):
        if not isinstance(budget.get(k), int) or isinstance(budget.get(k), bool) or budget[k] < 0:
            bad("W-3", f"budget.{k} is missing or not a whole number")
        elif budget[k] > 2 and not owner:
            bad("W-3", f"budget.{k} is {budget[k]}, above 2 without an owner_word board message id")
    for k in ("slots", "session_minutes", "judge_calls"):
        if k in budget and not num(budget[k]):
            bad("W-7", f"budget.{k} is negative or not a number")

    token_roles = set()
    stages_run = set()
    for s in steps:
        sid = s["id"]
        for k in ("stage", "role", "route", "provider", "model", "machine", "plan_item"):
            if not isinstance(s.get(k), str) or not s.get(k):
                bad("W-1", f"step {sid} lacks {k}")
        stage, role, route, provider = s.get("stage"), s.get("role"), s.get("route"), s.get("provider")
        if isinstance(stage, str) and stage:
            if stage not in STAGES:
                bad("W-1", f"step {sid} is on stage {stage}, not a stage of the cycle (I1..L8)")
            stages_run.add(stage)
        if route not in ROUTES:
            bad("W-2", f"step {sid} route {route!r} is neither subscription nor tokens")
        if provider not in PROVIDERS:
            bad("W-2", f"step {sid} provider {provider!r} is outside {', '.join(PROVIDERS)}")
        elif (route == "tokens") != (provider == "openrouter"):
            bad("W-2", f"step {sid}: tokens go through openrouter only, and openrouter is never a subscription")
        sb = s.get("budget")
        if not isinstance(sb, dict) or not all(num(sb.get(k)) for k in ("usd", "attempts", "minutes")):
            bad("W-6", f"step {sid} lacks a budget with usd, attempts and minutes")
            sb = {}
        fbs = s.get("fallback", [])
        if not isinstance(fbs, list) or not all(isinstance(f, dict) for f in fbs):
            bad("W-5", f"step {sid} fallback is not a list of objects")
            fbs = []
        is_token_role = route == "tokens" or any(f.get("route") == "tokens" for f in fbs)
        if is_token_role:
            if role not in TOKEN_ROLES:
                rule = "W-5" if route != "tokens" else "W-3"
                bad(rule, f"step {sid} role {role!r} has a tokens route; tokens are only for spec-author and verdict")
            else:
                token_roles.add(role)
        if route == "tokens":
            if sb and sb.get("attempts", 0) > 1:
                bad("W-3", f"token step {sid} has attempts {sb.get('attempts')}: one request, no paid retry")
            if any(f.get("route") == "tokens" for f in fbs):
                bad("W-5", f"token step {sid} lists a tokens fallback: its only fallback is its subscription route")
        for j, f in enumerate(fbs):
            fr = f.get("route", route)
            if fr not in ROUTES or f.get("provider", provider) not in PROVIDERS:
                bad("W-5", f"step {sid} fallback[{j}] has a route or provider outside the plan's sets")
            if fr == "tokens" and route != "tokens" and role in TOKEN_ROLES:
                bad("W-5", f"step {sid} fallback[{j}] moves a token role back onto tokens")
            fm = f.get("machine", s.get("machine"))
            if role == "builder" and fm != s.get("machine"):
                if not f.get("pool"):
                    bad("W-5", f"step {sid} fallback[{j}] moves to {fm} without a pool (D-35)")
                elif pool_hosts(p, f["pool"]) is None:
                    bad("W-5", f"step {sid} fallback[{j}] names pool {f['pool']}, not in the plan's pools")
        if role == "spec-author" and route == "tokens":
            mt, rm, wc = sb.get("max_tokens"), sb.get("reasoning_max", REASONING_DEFAULT), sb.get("word_cap")
            if not (num(mt) and num(rm) and num(wc)):
                bad("W-6", f"spec step {sid} needs budget.max_tokens and budget.word_cap (answer room check)")
            elif mt - rm < 2 * wc:
                bad("W-6", f"spec step {sid} answer room {mt - rm} is under 2 tokens per word of word_cap {wc}")
        if "judges" in s and not (isinstance(s["judges"], list) and all(isinstance(j, str) for j in s["judges"])):
            bad("W-12", f"step {sid} judges is not a list of step ids")
        for j in (s.get("judges") if isinstance(s.get("judges"), list) else []):
            if j not in by_id or by_id[j].get("role") != "judge":
                bad("W-12", f"step {sid} names judge {j}, not a planned judge step")
        cf = s.get("cross_family_of")
        if cf is not None and cf not in by_id:
            bad("W-12", f"judge step {sid} is cross_family_of {cf}, not a planned step")

    cap_roles = budget.get("token_roles") if isinstance(budget.get("token_roles"), int) else 2
    if len(token_roles) > cap_roles:
        bad("W-3", f"{len(token_roles)} token roles ({', '.join(sorted(token_roles))}) outnumber "
                   f"budget.token_roles {budget.get('token_roles')}")

    # Gates (D-33, W-13).
    for stage, gl in gates.items():
        if stage not in STAGES:
            bad("W-13", f"gates name stage {stage}, not a stage of the cycle")
        if not isinstance(gl, list) or not gl:
            bad("W-13", f"stage {stage} has an empty gate list")
            continue
        for i, g in enumerate(gl):
            t = g.get("type") if isinstance(g, dict) else None
            where = f"gate {stage}[{i}]"
            if t not in GATE_TYPES:
                bad("W-13", f"{where} type {t!r} is not judge, mechanical or final-verdict")
            elif t == "judge":
                js = g.get("judges")
                if not isinstance(js, list) or not js:
                    bad("W-13", f"{where} names no judge step")
                else:
                    for j in js:
                        if j not in by_id or by_id[j].get("role") != "judge":
                            bad("W-13", f"{where} names {j}, not a planned judge step")
            elif t == "mechanical":
                cmd = g.get("command")
                if not isinstance(g.get("repo"), str) or not g.get("repo"):
                    bad("W-13", f"{where} lacks repo")
                if not (isinstance(cmd, list) and cmd and all(isinstance(c, str) for c in cmd)):
                    bad("W-13", f"{where} command is not an argv list")
                if not isinstance(g.get("expect_exit"), int) or isinstance(g.get("expect_exit"), bool):
                    bad("W-13", f"{where} lacks expect_exit")
                if "timeout_s" in g and not (num(g["timeout_s"]) and g["timeout_s"] > 0):
                    bad("W-13", f"{where} timeout_s is not a positive number")
            elif t == "final-verdict":
                if stage != "L5":
                    bad("W-13", f"{where} is a final-verdict gate on {stage}; it belongs to L5 only")
                st = by_id.get(g.get("step"))
                if not st or st.get("role") != "verdict":
                    bad("W-13", f"{where} names {g.get('step')!r}, not a planned verdict step")
    for stage in sorted(stages_run):
        if stage in STAGES and not gates.get(stage):
            bad("W-13", f"stage {stage} runs steps and declares no gate")
    for s in steps:
        if s.get("role") == "builder" and any(isinstance(g, dict) and g.get("type") == "judge"
                                               for g in gates.get(s.get("stage"), []) or []):
            if not s.get("judges"):
                bad("W-12", f"builder step {s['id']} lacks judges and its stage has a judge gate")

    # Reserve (D-29).
    roles = reserve.get("roles", [])
    if not isinstance(roles, list):
        bad("W-7", "reserve.roles is not a list")
        roles = []
    for r in roles:
        if r in NEVER_EXEMPT:
            bad("W-7", f"reserve.roles names {r}: builders, analysts and the spec are never exempt (judge exempts "
                       "only the closing-stage judges, D-42)")
    closing = reserve.get("closing", {})
    if not isinstance(closing, dict) or any(k not in CLOSING_DIMS or not num(v) for k, v in closing.items()):
        bad("W-7", f"reserve.closing must map {' and '.join(CLOSING_DIMS)} to non-negative numbers (D-42)")
    for s in steps:
        if s.get("role") == "verdict":
            r = reserve.get(s["id"])
            sb = s.get("budget") or {}
            if not isinstance(r, dict) or not num(r.get("usd")) or (s.get("route") == "tokens"
                                                                    and (r.get("token_requests") or 0) < 1):
                bad("W-7", f"verdict step {s['id']} is not covered by reserve")
            elif num(sb.get("usd")) and r["usd"] < sb["usd"]:
                bad("W-7", f"reserve for {s['id']} holds {r['usd']} USD, under its step budget {sb['usd']}")
            if "verdict" not in roles:
                bad("W-7", "reserve.roles does not name verdict")
    for k, r in reserve.items():
        if k not in ("roles", "closing") and k not in by_id:
            bad("W-7", f"reserve names {k}, not a planned step")

    # Envelope (D-27).
    if p.get("kind") == "envelope":
        for s in steps:
            if s.get("stage") not in ENVELOPE_STAGES and not (s.get("stage") == "L5" and s.get("role") == "verdict"):
                bad("W-1", f"envelope holds step {s['id']} on {s.get('stage')}: after D3 only the L5 verdict")

    # Cycle USD.
    total = sum((s.get("budget") or {}).get("usd", 0) for s in steps if num((s.get("budget") or {}).get("usd")))
    if num(budget.get("usd")) and total > budget["usd"] + 1e-9:
        bad("W-7", f"step USD sums to {round(total, 6)}, above the cycle's {budget['usd']}")

    # Exceptions (D-41).
    for i, e in enumerate(p.get("exceptions") or []):
        if not isinstance(e, dict):
            bad("W-3", f"exceptions[{i}] is not an object")
            continue
        eid = e.get("id") or f"exceptions[{i}]"
        if not isinstance(e.get("owner_word"), str) or not e.get("owner_word", "").strip():
            bad("W-3", f"exception {eid} has no owner_word board message id")
        if e.get("rule") != "W-3" or e.get("role") not in TOKEN_ROLES:
            bad("W-3", f"exception {eid} must cover rule W-3 and a token role")
        if not (isinstance(e.get("requests"), int) and not isinstance(e.get("requests"), bool) and e["requests"] > 0):
            bad("W-3", f"exception {eid} lacks a positive request count")
        if e.get("iteration") != p.get("iteration"):
            bad("W-3", f"exception {eid} is for iteration {e.get('iteration')!r}, the plan is "
                       f"{p.get('iteration')}: an exception never carries over")
    return out


def amend_problems(old, new):
    """An amend never lowers a reserve or raises a token limit."""
    out = []
    ob, nb = old.get("budget") or {}, new.get("budget") or {}
    for k in ("token_roles", "token_requests"):
        if isinstance(nb.get(k), int) and isinstance(ob.get(k), int) and nb[k] > ob[k]:
            out.append(("W-3", f"amend raises budget.{k} from {ob[k]} to {nb[k]}"))
    oldsteps = {s["id"]: s for s in old.get("steps") or [] if isinstance(s, dict) and "id" in s}
    for s in new.get("steps") or []:
        o = oldsteps.get(s.get("id"))
        if o and s.get("route") == "tokens":
            for k in ("usd", "attempts", "max_tokens"):
                a, b = (o.get("budget") or {}).get(k), (s.get("budget") or {}).get(k)
                if num(a) and num(b) and b > a:
                    out.append(("W-3", f"amend raises token step {s['id']} budget.{k} from {a} to {b}"))
    ores, nres = old.get("reserve") or {}, new.get("reserve") or {}
    for k, r in ores.items():
        if k == "roles":
            lost = set(r or []) - set(nres.get("roles") or [])
            if lost:
                out.append(("W-7", f"amend drops reserve roles {', '.join(sorted(lost))}"))
            continue
        n = nres.get(k)
        for dim in ("usd", "token_requests") + CLOSING_DIMS:
            a = (r or {}).get(dim)
            b = (n or {}).get(dim) if isinstance(n, dict) else None
            if num(a) and (not num(b) or b < a):
                out.append(("W-7", f"amend lowers reserve {k}.{dim} from {a} to {b}"))
    oe = {e.get("id"): e for e in old.get("exceptions") or [] if isinstance(e, dict)}
    for e in new.get("exceptions") or []:
        if not isinstance(e, dict):
            continue
        if e.get("id") not in oe:
            out.append(("W-3", f"amend adds exception {e.get('id')}: an exception is frozen with the plan"))
        elif canon(e) != canon(oe[e["id"]]):
            out.append(("W-3", f"amend changes exception {e.get('id')}: an exception is frozen with the plan "
                               "(remove it, never widen it)"))
    return out


# ---- the cycle directory ----------------------------------------------------------------------------------------

class Cycle:
    def __init__(self, d):
        self.dir = os.path.abspath(d)
        self.plan_path = os.path.join(self.dir, "route-plan.json")
        self.journal_path = os.path.join(self.dir, "journal.jsonl")
        self.res_path = os.path.join(self.dir, "reservations.json")
        self.alarms_path = os.path.join(self.dir, "alarms.jsonl")
        self.plan = None
        self.plan_error = None
        try:
            with open(self.plan_path, encoding="utf-8") as fh:
                self.plan = json.load(fh)
        except FileNotFoundError:
            self.plan_error = f"no route-plan.json in {d}"
        except (OSError, ValueError) as e:
            self.plan_error = f"route-plan.json cannot be read: {e.__class__.__name__}"

    # plan
    def need_plan(self):
        if self.plan_error:
            raise Usage(self.plan_error)
        probs = schema_problems(self.plan)
        if probs:
            raise Usage("route-plan.json: " + "; ".join(probs))
        return self.plan

    @property
    def iteration(self):
        return self.plan.get("iteration") if isinstance(self.plan, dict) else os.path.basename(self.dir)

    def step(self, sid):
        for s in (self.plan or {}).get("steps") or []:
            if isinstance(s, dict) and s.get("id") == sid:
                return s
        return None

    # lock
    @contextlib.contextmanager
    def lock(self):
        os.makedirs(self.dir, exist_ok=True)
        if fcntl is None:
            yield
            return
        with open(os.path.join(self.dir, ".lock"), "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    # journal
    def events(self):
        if not os.path.exists(self.journal_path):
            return []
        out = []
        with open(self.journal_path, encoding="utf-8", errors="strict") as fh:
            for n, raw in enumerate(fh, 1):
                if not raw.strip():
                    continue
                try:
                    x = json.loads(raw)
                except ValueError:
                    x = None
                if not isinstance(x, dict) or not isinstance(x.get("event"), str):
                    # A torn or planted line could hide a cost: stop, never read it as nothing.
                    raise Usage(f"journal.jsonl line {n} is not a cycle-journal/1 event; repair it first")
                out.append(x)
        return out

    def append(self, ev):
        ev = {"at": iso(now_dt()), "iteration": self.iteration, **ev}
        with open(self.journal_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, ensure_ascii=False, sort_keys=False) + "\n")
        return ev

    def frozen_hash(self, evs):
        h = None
        for e in evs:
            if e.get("event") in ("plan-frozen", "plan-amend"):
                h = e.get("plan_sha256")
        return h

    def sealed(self, evs):
        return any(e.get("event") == "seal-final" for e in evs)

    # reservations
    def reservations(self):
        if not os.path.exists(self.res_path):
            return {}
        try:
            with open(self.res_path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            raise Usage("reservations.json cannot be read; repair it first")
        res = doc.get("open") if isinstance(doc, dict) else None
        if not isinstance(res, dict):
            raise Usage("reservations.json has no `open` object")
        return res

    def save_reservations(self, res):
        tmp = self.res_path + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"schema": "cycle-reservations/1", "open": res}, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, self.res_path)

    # alarms (the hook's file, alarm.py's format: newest record per key wins)
    def alarms(self):
        state = {}
        try:
            with open(self.alarms_path, encoding="utf-8") as fh:
                for raw in fh:
                    try:
                        rec = json.loads(raw)
                    except ValueError:
                        continue
                    if isinstance(rec, dict) and rec.get("key"):
                        state[rec["key"]] = {**state.get(rec["key"], {}), **rec}
        except FileNotFoundError:
            pass
        return state

    def undelivered(self, evs=None):
        """Keys whose alarm is not delivered: an undelivered record, or a journaled alarm with no record at all
        (a guard killed before it wrote one)."""
        state = self.alarms()
        keys = {k for k, r in state.items() if not r.get("delivered")}
        try:
            evs = self.events() if evs is None else evs
        except Usage:
            evs = []
        keys |= {e.get("key") for e in evs if e.get("event") == "alarm" and e.get("key") and e["key"] not in state}
        return sorted(keys)


# ---- usage arithmetic -------------------------------------------------------------------------------------------

def holds_slot(step):
    """A Studio session holds one of the cycle's slots and its minutes until verified termination (D-10, D-34):
    subscription steps planned on a studio machine, judges excepted, and their fallbacks (a MacBook fallback run
    keeps the slot). A step says otherwise with `slot`. Slot-holding steps are the dispatches W-10 checks."""
    if isinstance(step.get("slot"), bool):
        return step["slot"]
    return (step.get("route") == "subscription" and step.get("role") != "judge"
            and str(step.get("machine", "")).startswith("studio"))


def exempt_step(plan, step):
    """Exempt from the W-7 stop (D-29, D-42): a role in reserve.roles, a judge only on a closing stage."""
    roles = set((plan.get("reserve") or {}).get("roles") or [])
    if step.get("role") == "judge":
        return "judge" in roles and step.get("stage") in CLOSING_STAGES
    return step.get("role") in roles and step.get("role") not in NEVER_EXEMPT


def settled(evs):
    """Reservation ids whose authorize has its own terminal call: the same reservation, actor and step, with an
    explicit terminal outcome (W-8). Only such a call replaces what a release before it keeps counted (W-6, W-7); a
    call under another actor or step, or with no outcome, leaves the release's minutes and USD counted."""
    owner = {e["reservation"]: (e.get("step"), e.get("actor")) for e in evs
             if e.get("event") == "authorize" and e.get("reservation")}
    return {e["reservation"] for e in evs if e.get("event") == "call" and e.get("reservation")
            and e.get("outcome") in TERMINAL_OUTCOMES
            and owner.get(e["reservation"]) == (e.get("step"), e.get("actor"))}


def step_usd(cy, evs, res, sid):
    """What step sid has spent or holds in USD: its calls, its open reservations, and what a release before its
    call keeps counted (W-6: two reservations together never pass the step's budget)."""
    recorded = settled(evs)
    out = sum(e["cost_usd"] for e in evs if e.get("event") == "call" and e.get("step") == sid and num(e.get("cost_usd")))
    out += sum(r.get("usd_open", 0) for r in res.values() if r.get("step") == sid and num(r.get("usd_open")))
    out += sum(e["usd_counted"] for e in evs if e.get("event") == "release" and e.get("step") == sid
               and e.get("reservation") not in recorded and num(e.get("usd_counted")))
    return out


def token_requests(evs):
    """Every token request, one entry each: per step and actor, the larger of its tokens `authorize` events and its
    tokens `call` events, so a call nobody authorized, or a second call under one authorize, still counts."""
    groups = {}
    for e in evs:
        if e.get("route") != "tokens" or e.get("event") not in ("authorize", "call"):
            continue
        g = groups.setdefault((e.get("step"), e.get("actor")), {"authorize": [], "call": []})
        g[e["event"]].append(e)
    out = []
    for g in groups.values():
        rep_ev = (g["authorize"] or g["call"])[0]
        out += [rep_ev] * max(len(g["authorize"]), len(g["call"]))
    return out


def usage(cy, evs, res):
    plan = cy.plan
    exempt_roles = set((plan.get("reserve") or {}).get("roles") or [])
    used = {"usd": 0.0, "token_requests": 0, "slots": 0, "session_minutes": 0.0, "judge_calls": 0}
    held = {"usd": 0.0, "token_requests": 0, "slots": 0, "session_minutes": 0.0, "judge_calls": 0}
    recorded = settled(evs)
    for e in evs:
        if e.get("event") == "call":
            c = e.get("cost_usd")
            used["usd"] += c if num(c) else 0
            st = cy.step(e.get("step")) or {}
            if holds_slot(st) and num(e.get("seconds")):
                used["session_minutes"] += e["seconds"] / 60.0
        elif e.get("event") == "authorize" and e.get("role") == "judge":
            used["judge_calls"] += 1
        elif e.get("event") == "release" and e.get("reservation") not in recorded:
            # Released before its call was recorded: the elapsed minutes and the reserved USD stay counted
            # until a late `record` replaces them.
            if num(e.get("minutes_counted")):
                used["session_minutes"] += e["minutes_counted"]
            if num(e.get("usd_counted")):
                used["usd"] += e["usd_counted"]
    used["token_requests"] = len(token_requests(evs))
    for r in res.values():
        held["usd"] += r.get("usd_open", 0)
        if r.get("slot"):
            held["slots"] += 1
            held["session_minutes"] += max(0.0, r.get("minutes", 0) - r.get("minutes_used", 0))
    # Money and token requests set aside for exempt roles that have not drawn them yet.
    reserve = {"usd": 0.0, "token_requests": 0}
    for k, r in (plan.get("reserve") or {}).items():
        if k in ("roles", "closing") or not isinstance(r, dict):
            continue
        drawn = any(e.get("event") == "authorize" and e.get("step") == k for e in evs)
        if not drawn:
            reserve["usd"] += r.get("usd", 0) if num(r.get("usd")) else 0
            reserve["token_requests"] += r.get("token_requests", 0) if num(r.get("token_requests")) else 0
    # D-42: the closing reserve, less what the closing stages (L4a to L8) have drawn of it.
    closing = (plan.get("reserve") or {}).get("closing")
    closing = closing if isinstance(closing, dict) else {}
    on_closing = lambda sid: (cy.step(sid) or {}).get("stage") in CLOSING_STAGES  # noqa: E731
    drawn = {"judge_calls": sum(1 for e in evs if e.get("event") == "authorize" and e.get("role") == "judge"
                                and on_closing(e.get("step"))),
             "session_minutes": closing_minutes(cy, evs, res, on_closing)}
    for k in CLOSING_DIMS:
        reserve[k] = max(0.0, closing[k] - drawn[k]) if num(closing.get(k)) else 0
    return used, held, reserve, exempt_roles


def closing_minutes(cy, evs, res, on_closing):
    """Session minutes the closing stages have used or hold, counted as usage() counts them."""
    out = 0.0
    recorded = settled(evs)
    for e in evs:
        if not on_closing(e.get("step")):
            continue
        if e.get("event") == "call" and holds_slot(cy.step(e.get("step")) or {}) and num(e.get("seconds")):
            out += e["seconds"] / 60.0
        elif e.get("event") == "release" and e.get("reservation") not in recorded and num(e.get("minutes_counted")):
            out += e["minutes_counted"]
    for r in res.values():
        if r.get("slot") and on_closing(r.get("step")):
            out += max(0.0, r.get("minutes", 0) - r.get("minutes_used", 0))
    return out


def caps(plan):
    b = plan.get("budget") or {}
    return {k: b.get(k) for k in ("usd", "token_requests", "slots", "session_minutes", "judge_calls")}


def stop_reasons(cy, evs, res):
    """The STOP per dimension (D-42), {dimension: reason}: a step is refused only for a dimension it draws on."""
    used, held, reserve, _ = usage(cy, evs, res)
    c = caps(cy.plan)
    out = {}
    spent = used["usd"] + held["usd"]
    if num(c["usd"]) and spent > 0 and spent >= c["usd"] - reserve["usd"] - 1e-9:
        out["usd"] = f"usd {round(used['usd'] + held['usd'], 6)} of {c['usd']} (reserve {reserve['usd']} kept)"
    if num(c["session_minutes"]) and used["session_minutes"] + held["session_minutes"] >= c["session_minutes"]:
        out["session_minutes"] = (f"session_minutes {round(used['session_minutes'] + held['session_minutes'], 1)} "
                                  f"of {c['session_minutes']}")
    return out


def expired(cy, res):
    out = []
    t = now_dt()
    for rid, r in res.items():
        if not r.get("slot") or r.get("recorded"):
            continue  # a recorded session has ended and waits only for its release
        at = parse_iso(r.get("at"))
        if at and (t - at).total_seconds() / 60.0 > r.get("minutes", 0) + EXPIRY_GRACE_MIN:
            out.append(rid)
    return out


# ---- alarms -----------------------------------------------------------------------------------------------------

def escalate_cmd(cy):
    env = os.environ.get("CYCLE_GUARD_ESCALATE")
    hook = env if env else ((cy.plan or {}).get("hooks") or {}).get("escalate") if isinstance(cy.plan, dict) else None
    if isinstance(hook, list) and hook and all(isinstance(x, str) for x in hook):
        return list(hook)
    if isinstance(hook, str) and hook.strip():
        return shlex.split(hook)
    return None


PENDING_ALARMS = []  # raised under the journal lock, delivered by flush_alarms() after every lock is released


def raise_alarm(cy, rule, step, reason, actor, retry=True):
    """One alarm per key W-<n>:<step> (W-9), journaled once. Called under the journal lock, it only journals and
    queues: the hook runs in flush_alarms() once the lock is released, so a slow board never holds an adapter's
    `authorize` or `record` past its timeout. A delivered key is never raised again."""
    key = f"{rule}:{step}"
    prior = cy.alarms().get(key)
    if prior and prior.get("delivered"):
        return key
    journaled = any(e.get("event") == "alarm" and e.get("key") == key for e in cy.events())
    if journaled and not retry:
        return key  # a standing condition re-found by a scan: redelivery is `alarm.py retry`'s
    if not journaled:
        cy.append({"event": "alarm", "step": step, "actor": actor, "rule": rule, "key": key, "hook": "queued"})
    if not any(k == key and c.dir == cy.dir for c, k, *_ in PENDING_ALARMS):
        PENDING_ALARMS.append((cy, key, rule, step, reason, actor))
    return key


HOOK_BUDGET = 10  # seconds the guard waits on all hooks together; a slower hook goes on in its own session


def flush_alarms():
    """Deliver the queued alarms without ever holding an adapter past its timeout.

    First every record, one O_APPEND write each, never waiting on alarm.py's lock: an undelivered record in alarm.py's raise shape
    (deadline, dir, iteration), so `alarm.py retry` can redeliver it and a guard killed later still leaves the gate
    shut. Then each hook, started in its own session (never killed with the guard); the guard waits for them
    together at most HOOK_BUDGET seconds and returns, and a slower hook finishes on its own."""
    batch, PENDING_ALARMS[:] = list(PENDING_ALARMS), []
    t = now_dt()
    for cy in {id(c): c for c, *_ in batch}.values():
        # One O_APPEND write per record, never waiting on alarm.py's lock (it holds that lock for a whole board
        # call): an appended line cannot tear alarm.py's, and its newer record of a key wins over this one.
        have = cy.alarms()
        for c, key, rule, step, reason, actor in batch:
            if c is not cy or key in have:
                continue
            have[key] = {}
            line = json.dumps({
                "schema": "cycle-alarm/1", "at": iso(t), "key": key, "event": "raise", "attempt": 1,
                "iteration": cy.iteration, "rule": rule, "step": step, "reason": reason[:1000],
                "actor": actor, "dir": cy.dir, "deadline": iso(t + datetime.timedelta(minutes=15)),
                "delivered": False, "by": "cycle_guard",
                "error": None if escalate_cmd(cy) else "no escalate hook"}, ensure_ascii=False) + "\n"
            fd = os.open(cy.alarms_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                os.write(fd, line.encode("utf-8"))
            finally:
                os.close(fd)
    procs = []
    for cy, key, rule, step, reason, actor in batch:
        cmd = escalate_cmd(cy)
        if not cmd:
            print(f"CEO: cycle {cy.iteration}: {key} {reason}", file=sys.stderr)
            continue
        try:
            procs.append(subprocess.Popen(
                cmd + ["--dir", cy.dir, "--rule", rule, "--step", step, "--reason", reason[:500],
                       "--actor", actor or "cycle-guard"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True))
        except OSError:
            pass  # the undelivered record stands
    deadline = datetime.datetime.now().timestamp() + HOOK_BUDGET
    for p in procs:
        try:
            p.wait(timeout=max(0.0, deadline - datetime.datetime.now().timestamp()))
        except subprocess.TimeoutExpired:
            pass  # it delivers on its own, or its record stays undelivered and the gate stays shut


def refuse(cy, rule, reason, step, actor, dry=False, extra=None):
    """Print the refusal; outside a dry run journal it and alarm once per key. Returns exit 3."""
    print(f"refused: {rule} {reason}")
    if dry:
        return 3
    if not os.path.isdir(cy.dir):
        # No cycle directory to journal in: the refusal still reaches a person.
        print(f"CEO: cycle {os.path.basename(cy.dir)}: {rule} {reason}", file=sys.stderr)
        return 3
    try:
        evs = cy.events()
        if cy.sealed(evs):
            return 3
    except Usage:
        pass
    ev = {"event": "refuse", "step": step, "actor": actor, "rule": rule, "reason": reason[:500]}
    ev.update(extra or {})
    cy.append(ev)
    raise_alarm(cy, rule, step or "cycle", reason, actor)
    return 3


# ---- commands ---------------------------------------------------------------------------------------------------

def cmd_plan(a):
    cy = Cycle(a.dir)
    plan = cy.need_plan()
    probs = rule_problems(plan)
    if a.plan_cmd in ("check", "freeze"):
        # D-60: an exception holds only when the committed registry holds an identical entry.
        probs += registry_problems(cy, plan)
    if a.plan_cmd == "check":
        for rule, reason in probs:
            print(f"refused: {rule} {reason}")
        if probs:
            return 3
        print(f"ok: plan {plan['iteration']} ({plan['kind']}) sha256 {plan_hash(plan)[:16]}")
        return 0
    with cy.lock():
        evs = cy.events()
        if cy.sealed(evs):
            print("refused: W-8 the journal is sealed (seal-final)")
            return 3
        if probs:
            for rule, reason in probs:
                print(f"refused: {rule} {reason}")
            if a.plan_cmd == "amend" or not a.check_only:
                return refuse(cy, probs[0][0], f"plan {a.plan_cmd}: {probs[0][1]}", "plan", getattr(a, "by", None))
            return 3
        h = plan_hash(plan)
        current = cy.frozen_hash(evs)
        if a.plan_cmd == "freeze":
            lr = os.path.join(cy.dir, "lessons-read.json")
            try:
                with open(lr, encoding="utf-8") as fh:
                    lessons = json.load(fh)
                ok = isinstance(lessons, dict) and (lessons.get("lessons") == "none"
                                                    or (isinstance(lessons.get("lessons"), list)
                                                        and all(isinstance(x, dict) and x.get("stamp")
                                                                for x in lessons["lessons"])))
            except (OSError, ValueError):
                ok = False
            if not ok:
                reason = "plan freeze needs lessons-read.json with stamps, or lessons: none for a first iteration"
                if a.check_only:
                    print(f"refused: W-1 {reason}")
                    return 3
                return refuse(cy, "W-1", reason, "plan", None)
            if current == h:
                print(f"ok: plan already frozen sha256 {h[:16]}")
                return 0
            if current is not None:
                reason = "the plan differs from the frozen one: change it with plan amend --reason --by"
                if a.check_only:
                    print(f"refused: W-1 {reason}")
                    return 3
                return refuse(cy, "W-1", reason, "plan", None)
            if a.check_only:
                print(f"ok: plan would freeze sha256 {h[:16]}")
                return 0
            save_frozen(cy, plan, h)
            cy.append({"event": "plan-frozen", "plan_sha256": h, "kind": plan["kind"]})
            print(f"ok: plan frozen sha256 {h[:16]}")
            return 0
        # amend
        if current is None:
            return refuse(cy, "W-1", "plan amend before any freeze: freeze first", "plan", a.by)
        if current == h:
            print(f"ok: plan unchanged sha256 {h[:16]}")
            return 0
        old = load_frozen(cy, current)
        if old is None:
            return refuse(cy, "W-1", f"the frozen plan {current[:16]} has no copy in frozen/; cannot compare",
                          "plan", a.by)
        ap = amend_problems(old, plan)
        if ap:
            for rule, reason in ap:
                print(f"refused: {rule} {reason}")
            return refuse(cy, ap[0][0], f"plan amend: {ap[0][1]}", "plan", a.by)
        save_frozen(cy, plan, h)
        cy.append({"event": "plan-amend", "plan_sha256": h, "previous_sha256": current, "kind": plan["kind"],
                   "reason": a.reason, "by": a.by})
        print(f"ok: plan amended sha256 {h[:16]} (was {current[:16]})")
        return 0


def save_frozen(cy, plan, h):
    d = os.path.join(cy.dir, "frozen")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, h + ".json"), "w", encoding="utf-8") as fh:
        json.dump(plan, fh, ensure_ascii=False, indent=1)


def load_frozen(cy, h):
    try:
        with open(os.path.join(cy.dir, "frozen", h + ".json"), encoding="utf-8") as fh:
            p = json.load(fh)
        return p if plan_hash(p) == h else None
    except (OSError, ValueError):
        return None


def check_plan_intact(cy, evs):
    """W-1: a frozen plan whose file still hashes to the last freeze or amend."""
    h = cy.frozen_hash(evs)
    if h is None:
        raise Refused("W-1", "no frozen plan: run plan freeze first")
    if plan_hash(cy.plan) != h:
        raise Refused("W-1", "route-plan.json differs from the frozen plan and no plan-amend records it")
    probs = rule_problems(cy.plan)
    if probs:
        raise Refused(probs[0][0], "the frozen plan breaks a rule: " + probs[0][1])


def route_of(step, entry):
    """A fallback entry's fields, inheriting route and machine from the step. A missing model is the step's on the
    same provider (another account), and the provider's default (any model) on another provider."""
    provider = entry.get("provider", step.get("provider"))
    model = entry.get("model") or (step.get("model") if provider == step.get("provider") else None)
    return {"route": entry.get("route", step.get("route")), "provider": provider,
            "model": model, "machine": entry.get("machine", step.get("machine")),
            "pool": entry.get("pool"), "budget": entry.get("budget")}


def matches(want, a):
    return (want["route"] == a.route and want["provider"] == a.provider and want["machine"] == a.machine
            and (want["model"] is None or want["model"] == a.model))


def authorize_checks(cy, a, evs, res):
    """Every refusal of W-1 to W-7 and W-10 for this request. Returns the reservation to write."""
    plan = cy.plan
    if cy.sealed(evs):
        raise Refused("W-8", "the journal is sealed (seal-final): nothing more runs in this iteration")
    step = cy.step(a.step)
    if step is None:
        raise Refused("W-1", f"step {a.step} is not in the frozen plan")
    check_plan_intact(cy, evs)
    role = step.get("role")
    mine = [e for e in evs if e.get("event") == "authorize" and e.get("step") == a.step]

    # W-4: token actors are single use.
    actor_auth = [e for e in evs if e.get("event") == "authorize" and e.get("actor") == a.actor]
    if any(e.get("route") == "tokens" for e in actor_auth) or any(
            e.get("event") == "call" and e.get("route") == "tokens" and e.get("actor") == a.actor for e in evs):
        raise Refused("W-4", f"actor {a.actor} made a token request and is closed: a token agent ends after its step")
    if a.route == "tokens" and actor_auth:
        raise Refused("W-4", f"actor {a.actor} already ran step {actor_auth[0].get('step')}: a token request needs "
                             "a fresh single-use actor")

    # W-2 and W-5: the route is the step's own or the next listed fallback.
    fbs = step.get("fallback") or []
    used_idx = [e["fallback_index"] for e in mine if isinstance(e.get("fallback_index"), int)]
    used_fb = max(used_idx) + 1 if used_idx else 0  # fallback entries reached so far, in list order
    cur = route_of(step, fbs[used_fb - 1]) if used_fb else None  # the entry in use, retried within W-6
    primary = route_of(step, {})
    primary["model"] = step.get("model")
    fb_index = None
    if a.fallback_from:
        if a.fallback_from not in (a.step, step.get("route"), step.get("provider")):
            raise Refused("W-5", f"--fallback-from {a.fallback_from} names neither step {a.step} nor its route")
        want = route_of(step, fbs[used_fb]) if used_fb < len(fbs) else None
        if want and matches(want, a):
            fb_index = used_fb
        elif cur and matches(cur, a):
            fb_index = used_fb - 1
        elif want is None:
            raise Refused("W-5", f"step {a.step} has no listed fallback left ({used_fb} used of {len(fbs)})")
        else:
            listed = any(matches(route_of(step, f), a) for f in fbs)
            raise Refused("W-5", f"{a.route}/{a.provider}/{a.model}@{a.machine} is "
                                 + ("not the next listed fallback" if listed else "not a listed fallback")
                                 + f" of {a.step} (next: {want['route']}/{want['provider']}/"
                                   f"{want['model'] or 'any'}@{want['machine']})")
    elif not matches(primary, a):
        nxt = route_of(step, fbs[used_fb]) if used_fb < len(fbs) else None
        if nxt and matches(nxt, a):
            fb_index = used_fb
        elif cur and matches(cur, a):
            fb_index = used_fb - 1
        elif a.route == "tokens" and step.get("route") != "tokens":
            raise Refused("W-5", f"step {a.step} ({role}) never falls back to tokens")
        elif any(matches(route_of(step, f), a) for f in fbs):
            raise Refused("W-5", f"{a.provider}/{a.model}@{a.machine} is a listed fallback of {a.step} but not the "
                                 "next one")
        else:
            field = next(k for k in ("route", "provider", "model", "machine")
                         if primary[k] is not None and primary[k] != getattr(a, k))
            raise Refused("W-2", f"{field} {getattr(a, field)} is not the planned {primary[field]} of {a.step} "
                                 "nor a listed fallback")
    chosen = primary if fb_index is None else route_of(step, fbs[fb_index])
    if fb_index is not None:
        if chosen["route"] == "tokens":
            raise Refused("W-5", f"a fallback of {a.step} onto tokens is never allowed")
        if chosen["machine"] != step.get("machine") and role == "builder":
            if not chosen.get("pool") or a.machine not in (pool_hosts(plan, chosen["pool"]) or []) \
                    and not (a.machine == "macbook" and "local" in (pool_hosts(plan, chosen["pool"]) or [])):
                raise Refused("W-5", f"fallback of {a.step} to {a.machine} lacks a pool holding that host (D-35)")

    # W-3: the token cap, every request counted.
    exception = None
    if a.route == "tokens":
        reqs = token_requests(evs)
        role_of = {s["id"]: s.get("role") for s in plan["steps"]}
        by_role = {}
        for e in reqs:
            r = e.get("role") or role_of.get(e.get("step"))
            by_role[r] = by_role.get(r, 0) + 1
        budget = plan["budget"]
        cap = budget.get("token_requests", 2)
        # An exception applies only when the caller names it (--exception): never implicitly (cv2-i0 drill).
        excs, granted_by = [], None
        if a.exception:
            excs = [e for e in valid_exceptions(plan) if e["role"] == role and e["id"] == a.exception]
            if not excs:
                raise Refused("W-3", f"exception {a.exception} is not a valid W-3 exception for role {role} in "
                                     "this frozen plan (rule, role, iteration, owner_word)")
            # D-60: the plan's entry alone grants nothing; the committed registry must hold the same entry.
            path, root = registry_path(cy)
            reg, why, sha = load_registry(path, root, want_sha=True)
            m = registry_mismatch(excs[0], reg, why, path)
            if m:
                raise Refused("W-3", m)
            granted_by = {"path": path, "sha256": sha, "owner_word": excs[0]["owner_word"]}
        roles_now = set(by_role) | {role}
        if by_role.get(role, 0):
            # One request per role, always: an exception never buys a retry (D-3, no paid retry).
            raise Refused("W-3", f"role {role} already has {by_role[role]} request: a token role has one "
                                 "request; a failed or cut answer falls back to its subscription route, never "
                                 "a paid retry")
        normal_ok = len(reqs) < cap and len(roles_now) <= budget.get("token_roles", 2)
        if not normal_ok:
            # An exception lifts only the iteration's count for its role's one request (D-41, E-1).
            for e in excs:
                spent = sum(1 for x in evs if x.get("event") == "authorize" and x.get("exception") == e["id"])
                if spent < e["requests"]:
                    exception = e["id"]
                    break
            if exception is None:
                if len(reqs) >= cap:
                    raise Refused("W-3", f"the iteration already has {len(reqs)} token requests (cap {cap})")
                raise Refused("W-3", f"role {role} would be token role {len(roles_now)}, above budget.token_roles "
                                     f"{budget.get('token_roles', 2)}")

    # W-6: attempts and the worst case.
    sb = (chosen.get("budget") if isinstance(chosen.get("budget"), dict) else None) or step.get("budget") or {}
    attempts = (step.get("budget") or {}).get("attempts", 0)
    tried = mine
    if step.get("route") == "tokens":
        # A token step's attempts are its token requests; each subscription fallback has its own count
        # (fallback budget.attempts, default 1), so the one paid request never starves the D-3 fallback.
        tried = [e for e in mine if e.get("fallback_index") == fb_index]
        if fb_index is not None:
            attempts = (fbs[fb_index].get("budget") or {}).get("attempts", 1)
    if len(tried) >= attempts:
        raise Refused("W-6", f"step {a.step} used {len(tried)} of {attempts} attempts")
    spent_step = step_usd(cy, evs, res, a.step)  # calls, open reservations, released but unrecorded
    if fb_index is not None and chosen["route"] == "subscription" and not isinstance(chosen.get("budget"), dict):
        sb = {"usd": 0}  # a subscription fallback costs no money unless its entry says so
    worst = a.usd if a.usd is not None else sb.get("usd", 0)
    if a.usd is not None and a.usd > sb.get("usd", 0) + 1e-9:
        raise Refused("W-6", f"worst case {a.usd} USD is over step {a.step}'s {sb.get('usd', 0)} USD")
    if spent_step + worst > (step.get("budget") or {}).get("usd", 0) + 1e-9 and worst > 0:
        raise Refused("W-6", f"step {a.step} spent or held {round(spent_step, 6)} USD; {worst} more passes its "
                             f"{(step.get('budget') or {}).get('usd', 0)} USD")

    # W-10: a dispatch carries its links; a restart of the same step inherits them.
    slot = holds_slot(step)
    tags = split_tags(a.tags)
    linked = any(e.get("request") and e.get("thread") and e.get("tags") for e in mine)
    if slot and not linked or a.request or a.thread or a.tags:
        if slot and not linked:
            for k in ("request", "thread"):
                if not getattr(a, k):
                    raise Refused("W-10", f"missing --{k}: a dispatch carries request id, thread id and tags")
        need = [t for t in (plan.get("tags") or ["#cycle-v2", "#" + plan["iteration"]]) if isinstance(t, str)]
        if "#cycle-v2" not in need:
            need.append("#cycle-v2")
        if (slot and not linked) or a.tags:
            missing = [t for t in need if t not in tags]
            if missing:
                raise Refused("W-10", f"missing tag {', '.join(missing)} (have {', '.join(tags) or 'none'})")

    # W-7: the cycle's dimensions, reserved atomically; exempt roles still count but are not stopped.
    # Each dimension on its own (D-42): a step is refused only for a dimension it draws on.
    exempt = exempt_step(plan, step)
    used, held, reserve, _ = usage(cy, evs, res)
    c = caps(plan)
    minutes = (step.get("budget") or {}).get("minutes", 0) if slot else 0
    closing = step.get("stage") in CLOSING_STAGES  # draws on reserve.closing, so the closing reserve is its own
    keep = {k: (0 if closing else reserve[k]) for k in CLOSING_DIMS}
    if not exempt:
        stops = stop_reasons(cy, evs, res)
        drawn = [d for d, draws in (("usd", worst > 0), ("session_minutes", slot and minutes > 0)) if draws]
        hit = [stops[d] for d in drawn if d in stops]
        if hit:
            raise Refused("W-7", "STOP: " + "; ".join(hit))
        if num(c["usd"]) and used["usd"] + held["usd"] + worst > c["usd"] - reserve["usd"] + 1e-9 and worst > 0:
            raise Refused("W-7", f"usd: {round(used['usd'] + held['usd'], 6)} used or held + {worst} passes the "
                                 f"cycle's {c['usd']} less the reserve {reserve['usd']}")
        if a.route == "tokens" and exception is None and num(c["token_requests"]) \
                and used["token_requests"] + 1 > c["token_requests"] - reserve["token_requests"]:
            raise Refused("W-7", f"token_requests: {used['token_requests']} used; the rest is the reserve's "
                                 f"({reserve['token_requests']})")
        if role == "judge" and num(c["judge_calls"]) and used["judge_calls"] + 1 > c["judge_calls"] - keep["judge_calls"]:
            raise Refused("W-7", f"judge_calls: {used['judge_calls']} of {c['judge_calls']} used"
                                 + (f", {keep['judge_calls']} kept for the closing judges" if keep["judge_calls"]
                                    else ""))
        if slot and num(c["slots"]) and held["slots"] + 1 > c["slots"]:
            raise Refused("W-7", f"slots: {held['slots']} of {c['slots']} held until verified termination")
        if slot and num(c["session_minutes"]) and used["session_minutes"] + held["session_minutes"] + minutes > \
                c["session_minutes"] - keep["session_minutes"] + 1e-9:
            raise Refused("W-7", f"session_minutes: {round(used['session_minutes'] + held['session_minutes'], 1)} "
                                 f"used or held + {minutes} passes {c['session_minutes']}"
                                 + (f" less {round(keep['session_minutes'], 1)} kept for the closing stages"
                                    if keep["session_minutes"] else ""))
    return {"step": a.step, "actor": a.actor, "role": role, "route": a.route, "provider": a.provider,
            "model": a.model, "machine": a.machine, "usd_open": worst, "slot": slot, "minutes": minutes,
            "minutes_used": 0, "at": iso(now_dt()), "exempt": exempt,
            "attempt": len(mine) + 1, "fallback_index": fb_index, "exception": exception,
            "registry": granted_by if exception else None,
            "links": {"request": a.request, "thread": a.thread, "tags": tags}}


def cmd_authorize(a):
    cy = Cycle(a.dir)
    if cy.plan_error:
        return refuse(cy, "W-1", f"{cy.plan_error}: no plan, no run", a.step, a.actor, dry=a.dry_run)
    cy.need_plan()
    if a.route not in ROUTES:
        raise Usage("--route must be subscription or tokens")
    if a.usd is not None and not num(a.usd):
        raise Usage("--usd must be a finite, non-negative number")
    # A dry run reads only: no lock file, no journal line, no reservation, no alarm.
    with (contextlib.nullcontext() if a.dry_run else cy.lock()):
        evs = cy.events()
        res = cy.reservations()
        try:
            for rid in expired(cy, res):
                r = res[rid]
                if not a.dry_run:
                    raise_alarm(cy, "W-6", r["step"], f"reservation {rid} of {r['step']} passed its "
                                                      f"{r['minutes']} min + {EXPIRY_GRACE_MIN}: stop it "
                                                      "(studio idle stop), the slot stays held", r.get("actor"),
                                retry=False)
            r = authorize_checks(cy, a, evs, res)
        except Refused as e:
            return refuse(cy, e.rule, e.reason, a.step, a.actor, dry=a.dry_run)
        if a.dry_run:
            print(f"would authorize: {a.step} attempt {r['attempt']} route {a.route}"
                  + (f" fallback {r['fallback_index']}" if r["fallback_index"] is not None else "")
                  + (f" exception {r['exception']}" if r["exception"] else ""))
            return 0
        rid = uuid.uuid4().hex[:12]
        res[rid] = r
        cy.save_reservations(res)
        ev = {"event": "authorize", "step": a.step, "actor": a.actor, "role": r["role"], "route": a.route,
              "provider": a.provider, "model": a.model, "machine": a.machine, "attempt": r["attempt"],
              "planned": True, "reservation": rid, "usd_reserved": r["usd_open"]}
        if r["fallback_index"] is not None:
            ev["fallback_index"] = r["fallback_index"]
        if r["exception"]:
            ev["exception"] = r["exception"]
        for k in ("request", "thread"):
            if getattr(a, k):
                ev[k] = getattr(a, k)
        if r["links"]["tags"]:
            ev["tags"] = r["links"]["tags"]
        if a.pulse_dir:
            ev["pulse_dir"] = a.pulse_dir
        cy.append(ev)
        if r["exception"]:
            # The W-3 row's record of a used exception (D-41, D-60): which request it lifted, under which owner
            # word, granted by which committed registry blob.
            g = r.get("registry") or {}
            cy.append({"event": "exception-used", "step": a.step, "actor": a.actor, "exception": r["exception"],
                       "reservation": rid, "owner_word": g.get("owner_word"), "registry": g.get("path"),
                       "registry_sha256": g.get("sha256")})
        if r["fallback_index"] is not None:
            cy.append({"event": "fallback", "step": a.step, "actor": a.actor, "fallback_index": r["fallback_index"],
                       "route": a.route, "provider": a.provider, "model": a.model, "machine": a.machine,
                       "from": a.fallback_from or a.step})
        print(f"authorized: {a.step} attempt {r['attempt']} reservation {rid}")
        return 0


def granted_reservation(evs, a):
    """--reservation RID, checked against the journal: an authorize of this step by this actor must hold it, or
    nothing is written. None when the flag is not given (the step's newest open grant is settled, as before)."""
    rid = getattr(a, "reservation", None)
    if rid is None:
        return None
    if not rid.strip():
        raise Usage("--reservation is empty")
    if not any(e.get("event") == "authorize" and e.get("reservation") == rid and e.get("step") == a.step
               and e.get("actor") == a.actor for e in evs):
        raise Usage(f"--reservation {rid}: no authorize of {a.step} by {a.actor} holds it; nothing written")
    return rid


def cmd_record(a):
    cy = Cycle(a.dir)
    if a.import_file:
        return record_import(cy, a)
    if not a.step or not a.actor:
        raise Usage("record needs --step and --actor (or --import FILE)")
    if a.event:
        if a.event not in OBSERVED_EVENTS:
            raise Usage(f"--event must be one of {', '.join(OBSERVED_EVENTS)}")
        with cy.lock():
            evs = cy.events()
            if cy.sealed(evs):
                print("refused: W-8 the journal is sealed (seal-final)")
                return 3
            ev = {"event": a.event, "step": a.step, "actor": a.actor}
            for k in ("outcome", "session", "ref"):
                if getattr(a, k):
                    ev[k] = getattr(a, k)
            cy.append(ev)
        print(f"recorded: {a.event} {a.step}")
        return 0
    if a.outcome not in OUTCOMES:
        raise Usage(f"--outcome must be one of {', '.join(OUTCOMES)}")
    if a.seconds is None or not num(a.seconds):
        raise Usage("--seconds must be a finite, non-negative number")
    cost_known = a.cost_usd is not None and num(a.cost_usd)
    with cy.lock():
        evs = cy.events()
        if cy.sealed(evs):
            print("refused: W-8 the journal is sealed (seal-final)")
            return 3
        res = cy.reservations() if not cy.plan_error else {}
        want = granted_reservation(evs, a)
        if want and a.outcome not in OPEN_OUTCOMES and want in settled(evs):
            # settled() is the one predicate: the grant's own actor and step with an explicit terminal outcome. A
            # call under the same reservation by another actor or step, or with no outcome, settles nothing here
            # either, so the grant's own call is still journaled (Codex series 1 round 3, item 1).
            done = next(e for e in evs if e.get("event") == "call" and e.get("reservation") == want
                        and e.get("actor") == a.actor and e.get("step") == a.step
                        and e.get("outcome") in TERMINAL_OUTCOMES)
            if done:
                # Idempotent on the reservation, decided under the journal lock: an overlapping retry that read
                # the step as unrecorded before another settled it appends nothing and is not a W-8 call.
                print(f"recorded: already, {a.step} reservation {want} is settled ({done.get('outcome')}); "
                      "nothing appended")
                return 0
        mine = [(rid, r) for rid, r in res.items() if r.get("step") == a.step and r.get("actor") == a.actor
                and not r.get("recorded") and (not want or rid == want)]
        mine.sort(key=lambda x: x[1].get("at", ""))
        step = cy.step(a.step) if not cy.plan_error else None
        rid, r = mine[-1] if mine else (None, None)
        late = None
        if r is None:
            # A session released before its call was recorded: the authorize stands, nothing is left to settle.
            calls = settled(evs)
            late = next((e for e in reversed(evs) if e.get("event") == "release" and e.get("step") == a.step
                         and e.get("actor") == a.actor and e.get("reservation") not in calls
                         and (not want or e.get("reservation") == want)), None)
            if late:
                rid, r = late["reservation"], dict(late)
        cost = a.cost_usd if cost_known else ((step or {}).get("budget") or {}).get("usd", 0) or 0
        # W-12: a call claiming a route, provider, model or machine its authorize did not record is another call.
        # It is journaled and counted as claimed, paired with nothing, and its reservation stays open.
        moved = provenance_moved(r, {k: getattr(a, k) for k in PROVENANCE}) if r is not None else []
        prov = {k: (getattr(a, k) if moved else None) or (r or {}).get(k) or getattr(a, k) or (step or {}).get(k)
                for k in PROVENANCE}
        ev = {"event": "call", "step": a.step, "actor": a.actor, **prov,
              "account": hashed_account(a.account),
              "session": a.session, "seconds": a.seconds, "cost_usd": cost, "cost_known": cost_known,
              "tokens_in": a.tokens_in, "tokens_out": a.tokens_out, "outcome": a.outcome, "ref": a.ref,
              "finish": a.finish}
        if a.pool:
            ev["pool"] = a.pool
        if rid and not moved:
            ev["reservation"] = rid
        cy.append({k: v for k, v in ev.items() if v is not None})
        if moved:
            pass  # paired with nothing: the reservation is the authorized call's, still owed
        elif r is not None and late is None and a.outcome in OPEN_OUTCOMES:
            pass  # the dispatch is journaled; the reservation waits for the session's own close
        elif r is not None and late is None and a.outcome == "enqueue-failed":
            del res[rid]
            cy.save_reservations(res)
        elif r is not None and late is None:
            r["recorded"] = True
            r["usd_open"] = 0
            if r.get("slot"):
                r["minutes_used"] = min(r.get("minutes", 0), a.seconds / 60.0)
                res[rid] = r
            else:
                del res[rid]
            cy.save_reservations(res)
        if step is None:
            return refuse(cy, "W-1", f"a call of {a.step}, a step not in the plan, was journaled and counted",
                          a.step, a.actor)
        if r is None:
            return refuse(cy, "W-8", f"a call of {a.step} by {a.actor} with no authorize before it was journaled "
                                     "and counted", a.step, a.actor)
        if moved:
            return refuse(cy, "W-12", f"the call of {a.step} by {a.actor} claims {moved_text(moved)}: journaled and "
                                      "counted, paired with no authorize", a.step, a.actor)
        sb = (step.get("budget") or {}).get("usd", 0)
        spent = sum(e.get("cost_usd", 0) for e in cy.events() if e.get("event") == "call"
                    and e.get("step") == a.step and num(e.get("cost_usd")))
        if spent > sb + 1e-9:
            print(f"deviation: W-6 step {a.step} spent {round(spent, 6)} USD of {sb}")
            cy.append({"event": "deviation", "step": a.step, "actor": a.actor, "rule": "W-6",
                       "reason": f"spent {round(spent, 6)} USD of {sb}"})
            raise_alarm(cy, "W-6", a.step, f"step spent {round(spent, 6)} USD of its {sb}", a.actor)
            return 4
    print(f"recorded: call {a.step} {a.outcome}" + ("" if cost_known else " (cost unknown: counted as the step's "
                                                                          "whole budget)"))
    return 0


def provenance_moved(auth, claimed):
    """[(field, claimed, authorized)] where a call's claimed provenance differs from its authorize's. A field the
    call leaves out is the authorize's; one the authorize left out (an older journal) binds nothing."""
    return [(k, claimed.get(k), auth.get(k)) for k in PROVENANCE
            if claimed.get(k) is not None and auth.get(k) is not None and claimed.get(k) != auth.get(k)]


def moved_text(moved):
    return "; ".join(f"{k} {have!r} where its authorize recorded {want!r}" for k, have, want in moved)


def call_problem(x):
    """Why an imported call is not one `record` would journal, or None (W-8): an actor, an explicit outcome of
    OUTCOMES and, when given, seconds and cost_usd, each a finite non-negative number, never a string. A watcher's
    fallback line leaves both numbers out; record_import counts them as the step's whole budget."""
    if not (isinstance(x.get("actor"), str) and x["actor"].strip()):
        return "actor"
    if x.get("outcome") not in OUTCOMES:
        return "outcome"
    for k in ("seconds", "cost_usd"):
        if x.get(k) is not None and not num(x[k]):
            return k
    return None


def record_import(cy, a):
    try:
        with open(a.import_file, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except (OSError, ValueError) as e:
        raise Usage(f"--import {a.import_file} cannot be read: {e.__class__.__name__}")
    recs, bad = [], []
    for n, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        try:
            x = json.loads(raw)
        except ValueError:
            x = None
        if not (isinstance(x, dict) and x.get("event") in IMPORT_EVENTS and isinstance(x.get("step"), str)) \
                or (x.get("event") == "call" and call_problem(x)):
            bad.append(n)
            continue
        recs.append((hashlib.sha256(canon(x).encode("utf-8")).hexdigest()[:24], x))
    if bad:
        raise Usage(f"--import {a.import_file}: line{'s' if len(bad) > 1 else ''} {', '.join(map(str, bad))} "
                    f"{'are no watcher events' if len(bad) > 1 else 'is no watcher event'} (a call needs an actor "
                    f"and an outcome of {', '.join(OUTCOMES)}; seconds and cost_usd, when given, are numbers); "
                    "nothing imported")
    src = os.path.basename(a.import_file)
    with cy.lock():
        evs = cy.events()
        if cy.sealed(evs):
            print("refused: W-8 the journal is sealed (seal-final)")
            return 3
        seen = {e.get("import_id") for e in evs if e.get("import_id")}
        # W-12: an imported call under an authorize's reservation and actor carries that authorize's provenance.
        # One that claims another route, provider, model or machine refuses the whole file, before anything lands.
        auth_of = {(e.get("reservation"), e.get("actor")): e for e in evs
                   if e.get("event") == "authorize" and e.get("reservation")}
        fill = {}
        for iid, x in recs:
            au = auth_of.get((x.get("reservation"), x.get("actor"))) if x.get("event") == "call" else None
            if au is None or au.get("step") != x.get("step"):
                continue
            moved = provenance_moved(au, x)
            if moved:
                return refuse(cy, "W-12", f"--import {src}: the call of {x['step']} by {x.get('actor')} under "
                                          f"reservation {x.get('reservation')} claims {moved_text(moved)}; "
                                          "nothing imported", x["step"], x.get("actor"))
            fill[iid] = {k: au[k] for k in PROVENANCE if x.get(k) is None and au.get(k) is not None}
        n = 0
        for iid, x in recs:
            if iid in seen:
                continue
            seen.add(iid)
            ev = {k: v for k, v in x.items() if k not in ("at", "iteration")}
            ev.update(fill.get(iid, {}))
            if ev.get("event") == "call":
                # As `record` does for cost: an unknown cost or duration counts as its step's whole budget.
                sb = ((cy.step(ev["step"]) if not cy.plan_error else None) or {}).get("budget") or {}
                if ev.get("cost_usd") is None:
                    ev.update(cost_usd=sb.get("usd", 0) if num(sb.get("usd")) else 0, cost_known=False)
                if ev.get("seconds") is None:
                    ev.update(seconds=sb.get("minutes", 0) * 60 if num(sb.get("minutes")) else 0,
                              seconds_known=False)
            ev.update({"import_id": iid, "imported_from": src, "source_at": x.get("at")})
            if "account" in ev:
                ev["account"] = hashed_account(ev["account"])
            cy.append(ev)
            n += 1
    print(f"imported: {n} new of {len(recs)} from {src}")
    return 0


def cmd_release(a):
    cy = Cycle(a.dir)
    cy.need_plan()
    kind, _, ref = (a.evidence or "").partition(":")
    with cy.lock():
        evs = cy.events()
        res = cy.reservations()
        if kind not in EVIDENCE or not ref.strip():
            return refuse(cy, "W-7", f"release of {a.step} needs --evidence <kind>:<ref> with kind one of "
                                     f"{', '.join(EVIDENCE)} (verified termination, D-34)", a.step, a.actor)
        want = granted_reservation(evs, a)
        if want and want not in res:
            # Idempotent on the reservation: it was released already, or recorded without a slot, so an
            # overlapping retry frees nothing, and never another grant's slot.
            print(f"released: already, {a.step} reservation {want} holds no slot; nothing appended")
            return 0
        mine = sorted(((rid, r) for rid, r in res.items() if r.get("step") == a.step and r.get("actor") == a.actor
                       and (not want or rid == want)), key=lambda x: x[1].get("at", ""))
        if not mine:
            return refuse(cy, "W-7", f"no open reservation of {a.step} by {a.actor} to release", a.step, a.actor)
        rid, r = mine[0]
        if not r.get("recorded") and r.get("slot"):
            at = parse_iso(r.get("at"))
            r["minutes_used"] = min(r.get("minutes", 0), (now_dt() - at).total_seconds() / 60.0) if at else \
                r.get("minutes", 0)
        del res[rid]
        cy.save_reservations(res)
        ev = {"event": "release", "step": a.step, "actor": a.actor, "reservation": rid, "evidence": a.evidence,
              "slot": bool(r.get("slot"))}
        if not r.get("recorded"):
            # No call yet: the elapsed minutes and the reserved USD count until the call is recorded (a late
            # record replaces them), so a paid request whose record failed never leaves the cycle's cap.
            if r.get("slot"):
                ev["minutes_counted"] = round(r["minutes_used"], 2)
            ev["usd_counted"] = r.get("usd_open", 0)
            ev.update({k: r[k] for k in ("route", "provider", "model", "machine")})
        cy.append(ev)
    print(f"released: {a.step} reservation {rid} ({kind})")
    return 0


def _ref_path(cy, ref):
    path = ref.split("@", 1)[0] if ref else ""
    for p in (path, os.path.join(cy.dir, path)):
        if p and os.path.isfile(p):
            return p
    return None


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def family_of(provider, model):
    if provider == "openrouter":
        return (model or "").split("/", 1)[0] or None
    return FAMILY.get(provider)


def paired_calls(evs, sid):
    """(authorize events of step sid, the terminal call of each, None where it has none). A call pairs with an
    authorize only by the same reservation id and the same actor (W-8): a call recorded with no authorize before it
    (a ghost) or under another actor's reservation pairs with nothing."""
    auths = [e for e in evs if e.get("event") == "authorize" and e.get("step") == sid]
    calls = {}
    for e in evs:
        if (e.get("event") == "call" and e.get("step") == sid and e.get("reservation")
                and e.get("outcome") in TERMINAL_OUTCOMES):
            calls[(e["reservation"], e.get("actor"))] = e  # the newest terminal call of a reservation
    return auths, [calls.get((x.get("reservation"), x.get("actor"))) if x.get("reservation") else None
                   for x in auths]


def judge_gate(cy, evs, g):
    for j in g["judges"]:
        jstep = cy.step(j)
        auths, terminal = paired_calls(evs, j)
        pairs = sorted(((au, e) for au, e in zip(auths, terminal) if e is not None and e.get("outcome") == "done"),
                       key=lambda x: evs.index(x[1]))
        if not pairs:
            raise Refused("W-12", f"judge {j} has no done call, paired with its authorize, with a judge-verdict/1 "
                                  "file")
        # Who judged, on what, is the authorize's: the guard checked it against the plan. The paired call only
        # carries the ref; a provenance it claims (an imported or hand-written line) changes nothing (W-12).
        auth, call = pairs[-1]
        p = _ref_path(cy, call.get("ref"))
        v = _load(p) if p else None
        if not isinstance(v, dict) or v.get("schema") != "judge-verdict/1":
            raise Refused("W-12", f"judge {j}'s ref is not a readable judge-verdict/1 file")
        # The file binds to this iteration and this judge step; a stale or borrowed verdict judges nothing.
        if v.get("iteration") != cy.iteration or v.get("step") != j:
            raise Refused("W-12", f"judge {j}'s verdict file is bound to {v.get('iteration')!r} step "
                                  f"{v.get('step')!r}, not {cy.iteration!r} step {j!r}")
        if v.get("call_failed") or v.get("verdict") not in ("pass", "pass-with-fixes"):
            raise Refused("W-12", f"judge {j} verdict is {v.get('verdict')!r}" + (" (call failed)" if v.get(
                "call_failed") else ""))
        if v.get("blocking"):
            raise Refused("W-12", f"judge {j} lists {len(v['blocking'])} blocking point(s)")
        judge = v.get("judge") if isinstance(v.get("judge"), dict) else {}
        moved = provenance_moved(auth, call)
        if moved:
            raise Refused("W-12", f"judge {j}'s call claims {moved_text(moved)}")
        if judge.get("route") not in (None, "subscription") or auth.get("route") != "subscription":
            raise Refused("W-12", f"judge {j} ran on {auth.get('route')}, not a subscription")
        # Who judged is the journal's: the caller authorize recorded. The file may repeat it, never change it.
        jactor = auth.get("actor")
        jfam = family_of(auth.get("provider"), auth.get("model"))
        for k, have, want in (("actor", judge.get("actor"), jactor), ("family", judge.get("family"), jfam),
                              ("provider", judge.get("provider"), auth.get("provider"))):
            if have is not None and have != want:
                raise Refused("W-12", f"judge {j}'s verdict file names {k} {have!r}; the journal recorded "
                                      f"{want!r} for its call")
        builders = [s for s in cy.plan["steps"] if j in (s.get("judges") or [])]
        if jstep.get("cross_family_of") and cy.step(jstep["cross_family_of"]) not in builders:
            builders.append(cy.step(jstep["cross_family_of"]))
        for b in builders:
            # The builder's side counts its authorizations and its calls both, so neither can hide a family.
            bcalls = [e for e in evs if e.get("event") in ("authorize", "call") and e.get("step") == b["id"]]
            if any(e.get("actor") == jactor for e in bcalls):
                raise Refused("W-12", f"judge {j} actor {jactor} also built {b['id']}")
            if jstep.get("cross_family_of") == b["id"]:
                bfams = {family_of(e.get("provider"), e.get("model")) for e in bcalls} or {
                    family_of(b.get("provider"), b.get("model"))}
                if jfam in bfams:
                    raise Refused("W-12", f"judge {j} is family {jfam}, the same as builder {b['id']}; "
                                          "cross_family_of needs another family")
    return {"type": "judge", "judges": g["judges"], "passed": True}


def mechanical_gate(cy, g, repos):
    root = repos.get(g["repo"]) or os.environ.get("CYCLE_REPO_" + g["repo"].upper().replace("-", "_")) or os.getcwd()
    try:
        p = subprocess.run(g["command"], cwd=root, capture_output=True, timeout=g.get("timeout_s", GATE_TIMEOUT))
        code, out = p.returncode, p.stdout + p.stderr
    except (OSError, subprocess.SubprocessError) as e:
        code, out = None, str(e).encode()
    rec = {"type": "mechanical", "repo": g["repo"], "command": g["command"], "exit": code,
           "expect_exit": g["expect_exit"], "output_sha256": hashlib.sha256(out).hexdigest()}
    if code != g["expect_exit"]:
        raise Refused("W-13", f"mechanical gate {shlex.join(g['command'])} exited {code}, expected "
                              f"{g['expect_exit']}", extra={"gate": rec})
    rec["passed"] = True
    return rec


def final_gate(cy, evs, g):
    sid = g["step"]
    # Only a call paired with its authorize counts (W-8): a ghost receipt closes nothing.
    _, terminal = paired_calls(evs, sid)
    calls = sorted((e for e in terminal if e is not None), key=evs.index)
    for e in reversed(calls):
        ref = e.get("ref") or ""
        if e.get("route") == "tokens" and e.get("outcome") == "done" and "@" in ref:
            gen = ref.rsplit("@", 1)[1]
            p = _ref_path(cy, ref)
            doc = _load(p) if p else None
            if gen and gen != "none" and isinstance(doc, dict) and doc.get("generation") == gen:
                return {"type": "final-verdict", "step": sid, "final": True, "receipt": ref, "passed": True}
    nf = _load(os.path.join(cy.dir, "verdict-not-final.json"))
    # Only a fallback the guard authorized counts (it carries fallback_index), and its actor's call must be journaled.
    fb_actors = {e.get("actor") for e in evs if e.get("event") == "fallback" and e.get("step") == sid
                 and e.get("fallback_index") is not None and not e.get("imported_from")}
    fell = any(e.get("actor") in fb_actors and e.get("outcome") == "done" for e in calls)
    if isinstance(nf, dict) and nf.get("final") is False and fell:
        return {"type": "final-verdict", "step": sid, "final": False, "ruling": "verdict-not-final.json",
                "passed": True}
    raise Refused("W-13", f"final-verdict gate: no verdict receipt with its generation id in a journal call, and no "
                          f"verdict-not-final.json (final: false) after a fallback of {sid}")


def cmd_gate(a):
    cy = Cycle(a.dir)
    cy.need_plan()
    repos = {}
    for r in a.repo or []:
        name, _, path = r.partition("=")
        if not name or not path:
            raise Usage("--repo takes NAME=PATH")
        repos[name] = path
    step_key = f"gate.{a.stage}"

    def preconditions(evs):
        if cy.sealed(evs):
            raise Refused("W-8", "the journal is sealed (seal-final)")
        und = cy.undelivered(evs)
        if und:
            raise Refused("W-9", f"undelivered alarm {', '.join(und)}: the gate stays shut until it is delivered "
                                 "(alarm.py retry --dir, or alarm.py --dir --key <key> for a key only the journal has)")
        try:
            check_plan_intact(cy, evs)
        except Refused as e:
            raise Refused("W-13", "gate commands come from the frozen plan only: " + e.reason)

    def journal_gates(evs):
        """W-8 over the stage's steps, then the judge and final-verdict gates; None for each mechanical gate."""
        preconditions(evs)
        gl = cy.plan["gates"].get(a.stage)
        if not gl:
            raise Refused("W-13", f"stage {a.stage} declares no gate in the frozen plan")
        for s in cy.plan["steps"]:
            if s.get("stage") != a.stage:
                continue
            # Each authorize closed by its own terminal call (same reservation, same actor; a queued dispatch has
            # not run yet); a ghost call pairs with nothing and closes nothing.
            auths, terminal = paired_calls(evs, s["id"])
            open_ = [x for x, t in zip(auths, terminal) if t is None]
            if not auths or open_:
                who = ", ".join(f"{x.get('actor')} ({x.get('reservation')})" for x in open_)
                raise Refused("W-8", f"step {s['id']} has {len(auths)} authorize and {len(auths) - len(open_)} "
                                     "paired call events" + (f"; open: {who}" if who else "")
                                     + ": every authorize is closed by its own call before its stage closes")
        return gl, [judge_gate(cy, evs, g) if g["type"] == "judge" else final_gate(cy, evs, g)
                    if g["type"] == "final-verdict" else None for g in gl]

    # Phase 1, under the lock: the journal's own checks and the judge and final-verdict gates.
    with cy.lock():
        evs = cy.events()
        try:
            frozen = cy.frozen_hash(evs)
            gl, results = journal_gates(evs)
        except Refused as e:
            return refuse(cy, e.rule, f"stage {a.stage}: {e.reason}", step_key, a.actor, extra=e.extra)
    # Phase 2, without the lock: a mechanical command may itself call the guard (D1's `plan freeze --check-only`)
    # and may run for minutes (K1's suites); the adapters' authorize and record must not wait on it.
    failure = None
    for i, g in enumerate(gl):
        if g["type"] == "mechanical":
            try:
                results[i] = mechanical_gate(cy, g, repos)
            except Refused as e:
                failure = e
                break
    # Phase 3, under the lock again: the plan still the one whose commands ran, then the gate event.
    with cy.lock():
        evs = cy.events()
        try:
            if failure:
                raise failure
            if cy.frozen_hash(evs) != frozen:
                raise Refused("W-13", "the plan was amended while the gate's commands ran; run the gate again")
            # Everything the journal decides is decided again on the fresh events: a step authorized or a
            # judge call recorded while the commands ran is seen (W-8, W-12, W-13).
            mech = {i: r for i, r in enumerate(results) if gl[i]["type"] == "mechanical"}
            _, results = journal_gates(evs)
            results = [mech.get(i, r) for i, r in enumerate(results)]
        except Refused as e:
            return refuse(cy, e.rule, f"stage {a.stage}: {e.reason}", step_key, a.actor, extra=e.extra)
        final = all(r.get("final", True) for r in results)
        cy.append({"event": "gate", "stage": a.stage, "actor": a.actor, "passed": True, "final": final,
                   "gates": results})
    print(f"gate: {a.stage} passed ({len(results)} gate(s))" + ("" if final else
                                                               "; verdict not final: cycle acceptance stays blocked"))
    return 0


def audit_findings(cy, evs, stage=None):
    out = []
    plan = cy.plan
    for e in evs:
        if e.get("event") != "call":
            continue
        st = cy.step(e.get("step"))
        if stage and (st or {}).get("stage") != stage:
            continue
        if st is None:
            out.append(("W-1", f"call of {e.get('step')} is not a planned step"))
            continue
        cands = [dict(route_of(st, {}), model=st.get("model"))] + [route_of(st, f) for f in st.get("fallback") or []]
        if not any(c["route"] == e.get("route") and c["provider"] == e.get("provider")
                   and c["machine"] == e.get("machine") for c in cands):
            out.append(("W-2", f"call of {e.get('step')} ran {e.get('route')}/{e.get('provider')}@{e.get('machine')}, "
                               "neither the step nor a listed fallback"))
        if e.get("pool") and pool_hosts(plan, e["pool"]) is None:
            out.append(("W-2", f"call of {e.get('step')} ran in pool {e['pool']}, outside the plan's pools"))
        elif e.get("pool") and e.get("machine") not in pool_hosts(plan, e["pool"]) and not (
                e.get("machine") == "macbook" and "local" in pool_hosts(plan, e["pool"])):
            out.append(("W-2", f"call of {e.get('step')} ran on {e.get('machine')}, not a host of pool {e['pool']}"))
        if not any(x.get("event") == "authorize" and x.get("step") == e.get("step") and x.get("actor") == e.get("actor")
                   for x in evs):
            out.append(("W-8", f"call of {e.get('step')} by {e.get('actor')} has no authorize"))
    return out


def cmd_audit(a):
    cy = Cycle(a.dir)
    cy.need_plan()
    if a.observed:
        raise Usage("audit --observed is WP-8 and not in this build: no comparison was made")
    evs = cy.events()
    f = audit_findings(cy, evs, a.stage)
    for rule, reason in f:
        print(f"deviation: {rule} {reason}")
    if f:
        return 4
    print(f"audit: {len([e for e in evs if e.get('event') == 'call'])} calls, no deviation")
    return 0


def cmd_status(a):
    cy = Cycle(a.dir)
    cy.need_plan()
    evs = cy.events()
    res = cy.reservations()
    used, held, reserve, exempt = usage(cy, evs, res)
    c = caps(cy.plan)
    h = cy.frozen_hash(evs)
    reqs = token_requests(evs)
    role_of = {s["id"]: s.get("role") for s in cy.plan["steps"]}
    by_role = {}
    for e in reqs:
        r = e.get("role") or role_of.get(e.get("step"))
        by_role[r] = by_role.get(r, 0) + 1
    gates = {}
    for e in evs:
        if e.get("event") == "gate":
            gates[e.get("stage")] = {"passed": True, "final": e.get("final", True), "at": e.get("at")}
    stops = list(stop_reasons(cy, evs, res).values()) if h else []
    doc = {"schema": "cycle-status/1", "iteration": cy.iteration, "kind": cy.plan.get("kind"),
           "frozen": h is not None, "plan_sha256": plan_hash(cy.plan),
           "plan_intact": h is not None and h == plan_hash(cy.plan), "sealed": cy.sealed(evs),
           "budget": {k: {"cap": c[k], "used": round(used[k], 6), "held": round(held[k], 6)} for k in c},
           "reserve_kept": reserve, "exempt_roles": sorted(exempt), "stop": stops,
           "token_requests": {"total": len(reqs), "by_role": by_role},
           "closed_actors": sorted({e.get("actor") for e in reqs if e.get("actor")}),
           "reservations": [{"id": k, **{x: v[x] for x in ("step", "actor", "role", "slot", "minutes", "at")}}
                            for k, v in res.items()],
           "expired": expired(cy, res), "alarms_undelivered": cy.undelivered(), "gates": gates,
           "acceptance_blocked": [s for s, g in gates.items() if not g["final"]],
           "not_enforced": ["W-8 audit --observed (WP-8)", "W-11 pulses (WP-8)"]}
    if a.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    else:
        print(f"cycle {doc['iteration']} ({doc['kind']}) frozen={doc['frozen']} intact={doc['plan_intact']}")
        for k, v in doc["budget"].items():
            print(f"  {k}: used {v['used']} held {v['held']} cap {v['cap']}")
        print(f"  token requests {len(reqs)} {by_role}")
        print("  STOP: " + "; ".join(stops) if stops else "  no STOP")
        if doc["alarms_undelivered"]:
            print("  undelivered alarms: " + ", ".join(doc["alarms_undelivered"]))
    return 0


# ---- CLI --------------------------------------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def parser():
    ap = Parser(prog="cycle_guard.py", allow_abbrev=False,
                description="The cycle watcher's hard rules (cycle v2 spec section 3).")
    sub = ap.add_subparsers(dest="cmd", parser_class=Parser)

    def common(p):
        p.add_argument("--dir", required=True, help="the cycle directory, docs/cycles/<iteration>")

    pp = sub.add_parser("plan", allow_abbrev=False)
    psub = pp.add_subparsers(dest="plan_cmd", parser_class=Parser)
    for name in ("check", "freeze", "amend"):
        x = psub.add_parser(name, allow_abbrev=False)
        common(x)
        if name == "freeze":
            x.add_argument("--check-only", action="store_true")
        if name == "amend":
            x.add_argument("--reason", required=True)
            x.add_argument("--by", required=True)
    au = sub.add_parser("authorize", allow_abbrev=False)
    common(au)
    for k in ("step", "actor", "route", "provider", "model", "machine"):
        au.add_argument("--" + k, required=True)
    for k in ("fallback-from", "request", "thread", "tags", "pulse-dir", "exception"):
        au.add_argument("--" + k)
    au.add_argument("--usd", type=float, help="the request's worst case in USD (default: the step budget)")
    au.add_argument("--dry-run", action="store_true", help="check only, write nothing")
    rc = sub.add_parser("record", allow_abbrev=False)
    common(rc)
    for k in ("step", "actor", "outcome", "session", "account", "pool", "ref", "finish", "event", "route",
              "provider", "model", "machine"):
        rc.add_argument("--" + k)
    rc.add_argument("--import", dest="import_file")
    rc.add_argument("--reservation", help="settle this grant's reservation only; a second record of a settled "
                                          "reservation is a no-op (exit 0)")
    rc.add_argument("--seconds", type=float)
    rc.add_argument("--cost-usd", type=float)
    rc.add_argument("--tokens-in", type=int)
    rc.add_argument("--tokens-out", type=int)
    rl = sub.add_parser("release", allow_abbrev=False)
    common(rl)
    for k in ("step", "actor", "evidence"):
        rl.add_argument("--" + k, required=True)
    rl.add_argument("--reservation", help="free this grant's reservation only; a no-op (exit 0) once it holds "
                                          "no slot")
    gt = sub.add_parser("gate", allow_abbrev=False)
    common(gt)
    gt.add_argument("--stage", required=True)
    gt.add_argument("--actor")
    gt.add_argument("--repo", action="append", help="NAME=PATH: the checkout a mechanical gate runs in")
    ad = sub.add_parser("audit", allow_abbrev=False)
    common(ad)
    ad.add_argument("--observed")
    ad.add_argument("--stage")
    st = sub.add_parser("status", allow_abbrev=False)
    common(st)
    st.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    try:
        a = parser().parse_args(argv)
        if not a.cmd or (a.cmd == "plan" and not a.plan_cmd):
            raise Usage("a command is required: plan check|freeze|amend, authorize, record, release, gate, audit, "
                        "status")
        try:
            return {"plan": cmd_plan, "authorize": cmd_authorize, "record": cmd_record, "release": cmd_release,
                    "gate": cmd_gate, "audit": cmd_audit, "status": cmd_status}[a.cmd](a)
        finally:
            flush_alarms()  # every lock is released by now
    except Usage as e:
        print(f"usage: {e}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("usage: a cycle file is not UTF-8; repair it first", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
