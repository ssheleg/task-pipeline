#!/usr/bin/env python3
"""The work graph, walked by a script so the model never reads it.

`.task-pipeline/graph.json` is the queue. A graph for a real release is hundreds of
nodes; a model that re-reads it every iteration spends its context on ground it has
already walked, and the cost grows with the programme. This script answers one
question — *which nodes are runnable right now* — and prints the answer. What enters
a context each iteration is then bounded by the **frontier's width**, not by the
graph's size: four hundred nodes and four cost the same to walk.

That is the whole design rationale, and it is why `next` prints the frontier and
nothing else. Anything else printed there is paid on every turn of every loop.

**Stdlib only.** `references/portability.md`: `scripts/` is the one Claude-Code
capability that travels, because it lives inside the skill directory and every
channel ships it. A dependency here would make the graph Claude-Code-shaped.

**What this file checks, and what it deliberately does not.** `graph.schema.json`
states everything JSON Schema can — the required fields, `owner` non-empty, an edge's
payload, and `done` implying non-empty evidence. What a schema cannot reach is
cross-document and cross-node: whether an `owner` names a role that EXISTS, whether
`serves` resolves, and whether the edges cycle. Those three are here. So is every rule
the format states, because the schema is never applied to a LIVE graph — including
B-080's `check`, without which `agents/verifier.md` instructs an agent to read a field
that does not exist. The split is
where the format actually puts it, which is not where the first draft drew it.

Exit codes are the contract (standing instruction R-004 — the next command is
conditional on the code, never merely sequenced after it):

    0  the verb succeeded; for `next`, runnable nodes were printed
    1  a refusal — an invariant violated, a malformed verdict, a missing reason
    2  usage
    3  nothing left to do: every node in scope is terminal — `done` or `parked`
       (a parked node is finished for the walk; its reason stays on the node)
    4  nothing runnable: an unclassified, running or parked dependency remains
    5  external execution lease contention
    6  nothing runnable: all remaining dependency leaves are recorded watched waits
    7  `certify` stopped at its ceiling: the node is parked with the evidence

**The mutation verbs never leave a half-written queue.** `add` and `park` write to a
temp file in the same directory and `os.replace` it into place, so a crash mid-write
loses the mutation rather than the graph. Both refuse before writing rather than
writing and repairing: a refusal leaves the file byte-identical, which is what lets a
caller retry without first checking what the failed attempt did.

And both refuse outright on a graph that was **already** invalid, naming it as such.
A mutation that reports the pre-existing damage as though the caller's node caused it
sends the next fix to the wrong place.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time

# Who may OWN a node — which is a different axis from who ships as a subagent.
#
# The brief closed the role set at thirteen and the first draft of this set held ten,
# because it silently conflated "is an agent" with "can own work". `manager` and
# `business-analyst` are main-thread doctrine precisely BECAUSE their job is talking
# to the operator, and that is still work a node can be owned by — the refusal message
# below even named the manager while this set rejected it.
#
# `project` is the one deliberate absence: the brief defers it for having no bounded
# job stated, and a role that cannot say what it does cannot own a node either.
#
# It is the ONE place the set lives; a second copy is what
# `references/documentation.md` calls a fact with two homes.
ROLES = {
    # execution — references/build.md
    "implementer", "reviewer", "fixer",
    # main-thread doctrine: these own nodes, they just are not dispatched as agents,
    # because a subagent cannot reach the operator and their job is to ask
    "manager", "business-analyst",
    # dispatched as agents — voluminous reading, small answer
    "verifier", "decomposer", "ux", "ui", "researcher", "market-analyst", "bug-analyst",
}

# TERMINAL answers "is this node's own lifecycle over" — a parked node is over.
# It does NOT answer "did this node produce what its consumers need": that
# predicate is satisfaction, and only `done` satisfies (FIX-PF-04.01). A park
# with reason "producer unavailable" used to make its CONSUMER runnable, which
# ran work without its required input; frontier/close/certify now demand `done`
# on a blocker, and a valid alternative producer is an explicit, versioned edge
# change (`add`/`invalidate` with a revision), never an implicit unblock.
TERMINAL = {"done", "parked"}
NO_GRAPH = {"producer", "doctrine"}
STATUSES = {"pending", "running", "done", "blocked", "parked", "waiting"}
WAIT_KINDS = {"ci", "review", "peer", "release", "time", "lease"}
# The schema enumerates the same mutation verbs.
REVISION_VERBS = {"add", "park", "close", "invalidate", "waive", "wave", "risk", "wait", "resume"}


def wait_errors(record):
    if not isinstance(record, dict) or set(record) != {"id", "kind", "watcher"}:
        return ["waiting_on must contain exactly id, kind and watcher"]
    out = []
    if not isinstance(record['id'], str) or not re.fullmatch(r"[a-f0-9]{32}", record['id']):
        out.append("waiting_on.id must be a 32-character hexadecimal wait identity")
    if not isinstance(record['kind'], str) or record['kind'] not in WAIT_KINDS:
        out.append("waiting_on.kind is not a supported external wait")
    if (not isinstance(record['watcher'], str) or not record['watcher'].strip()
            or any(c in record['watcher'] for c in "\r\n")):
        out.append("waiting_on.watcher needs a nonblank single-line locator")
    return out


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def load(path):
    if not os.path.isfile(path):
        die(f"no graph at {path}: stage 2 writes it", 2)
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except ValueError as e:
        die(f"{path}: not readable as JSON; {e}")


def shape(graph, path):
    """The graph is the shape the rest of this script assumes. Say so, do not crash.

    `nodes` as an object map, `nodes: ["N-001"]`, a top-level list and a top-level
    `null` each produced an `AttributeError` — a traceback carries the same exit code
    as a documented refusal and none of its information.
    """
    if not isinstance(graph, dict):
        die("%s: the graph must be a JSON object; this is a %s"
            % (path, type(graph).__name__))
    for key in ("nodes", "edges"):
        val = graph.get(key)
        if val is not None and not isinstance(val, list):
            die("%s: `%s` must be a list; this is a %s. An object map here is the shape "
                "that makes every per-element check vacuous" % (path, key, type(val).__name__))
        for i, item in enumerate(val or []):
            if not isinstance(item, dict):
                die("%s: %s[%d] is a %s, not an object"
                    % (path, key, i, type(item).__name__))
    return graph


def save(path, graph):
    """Write via a temp file in the same directory, then `os.replace`.

    `os.replace` is atomic on the same filesystem, so a reader either sees the old
    graph or the new one and never a truncated one. Writing in place is the version
    that costs a queue: this repository has destroyed a file that way twice, and both
    times what saved it was a copy somebody had made by hand.
    """
    # A FIXED temp name (`path + ".tmp"`) was the first draft, and the R-005 reader
    # measured what it costs: two concurrent `add`s share one inode, `os.replace`
    # installs whichever bytes were last in it, and the exit codes then lie in BOTH
    # directions — a run exiting 0 whose node is absent, and a run exiting 1 whose node
    # is present. The second is the dangerous one: the docstring promises a refusal
    # leaves the file untouched, so a caller retries and double-adds. A unique temp per
    # writer costs one call and removes the shared inode entirely.
    #
    # `realpath` first: `os.replace` replaces the LINK, not its target, so a graph that
    # is a symlink into a shared directory would silently fork into two queues.
    path = os.path.realpath(path)
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".graph-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(graph, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError as e:
        # A traceback is indistinguishable from a documented refusal by exit code, and
        # this one is reachable from an ordinary read-only directory.
        try:
            os.unlink(tmp)
        except OSError:
            pass
        die("could not write %s: nothing was changed: %s" % (path, e))


# --- the three a schema cannot reach ------------------------------------------

def violations(graph):
    """Every cross-node and cross-document violation, in a stable order.

    All of them, not the first: a caller that fixes one and re-runs to find the next
    is a caller doing the loop this function exists to do once.
    """
    out = []
    nodes = graph.get("nodes") or []
    ids = [n.get("id") for n in nodes]
    known = set(ids)

    seen = set()
    for i in ids:
        if i in seen:
            out.append(f"duplicate node id {i}: two nodes with one id is a graph "
                       "nobody can cite, and a verdict naming it would close the wrong one")
        seen.add(i)

    declared = set(graph.get("requirements") or []) | set(graph.get("goal_clauses") or [])
    if not (graph.get("requirements") or []):
        out.append("the graph declares no `requirements`: `serves` then resolves against "
                   "nothing, and that field is the one edge joining the intent graph to "
                   "this one. Copy the REQ ids the brief froze")

    if not (graph.get("goal") or "").strip():
        out.append("the graph has no `goal`: every iteration is supposed to print it "
                   "above the frontier, and a queue that cannot say what it serves is a "
                   "queue nothing can be parked against")

    vpol = graph.get("verification")
    if vpol is not None and (not isinstance(vpol, dict) or set(vpol) - {"policy"}
                             or vpol.get("policy", "risk-class") not in VERIFY_POLICIES):
        out.append("`verification` is %r: it must be an object whose `policy` is one of %s "
                   "(references/certification.md → *Verify-behind*)"
                   % (vpol, ", ".join(VERIFY_POLICIES)))

    for n in nodes:
        nid = n.get("id")
        if not isinstance(nid, str) or not ID_SHAPE.match(nid):
            out.append(f"node id {nid!r} is not the shape `N-001` the schema requires: "
                       "and an id nothing can parse is an id no verdict can cite")
        status = n.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            out.append(f"{nid}: unknown status {status!r}")
        if status == "waiting":
            out.extend(f"{nid}: {err}" for err in wait_errors(n.get("waiting_on")))
            if n.get("claim") is not None:
                out.append(f"{nid}: a waiting node cannot carry an execution claim")
        elif "waiting_on" in n:
            out.append(f"{nid}: waiting_on is only admitted on a waiting node")
        owner = n.get("owner")
        if owner not in ROLES:
            near = [r for r in sorted(ROLES) if r[:4] == (owner or "")[:4]]
            hint = f": did you mean {near[0]}?" if near else ""
            out.append(f"{nid}: owner {owner!r} is not a role this pipeline "
                       f"ships{hint}. A node nobody can dispatch never leaves the frontier, "
                       "and nothing says why")

        # `graph.schema.json` states the four rules below, and until the R-005 read
        # nothing applied that schema to a LIVE graph — only to the shipped example, at
        # build time. So both `done → evidence` and `parked → reason` rested entirely on
        # the scripts behaving, which is exactly what the validator's own message about
        # them claimed was no longer true. It is true here, where the run actually looks.
        blockers = n.get("blocked_by") or []
        if len(set(blockers)) != len(blockers):
            dupes = sorted({b for b in blockers if blockers.count(b) > 1})
            out.append(f"{nid}: blocked_by repeats {', '.join(dupes)}; the schema calls "
                       "the list unique, and a dependency counted twice is one nobody "
                       "removes on the first pass")
        for b in blockers:
            if b not in known:
                out.append(f"{nid}: blocked_by names {b}, which is not in this graph")

        for field in ("title", "serves"):
            val = n.get(field)
            if not isinstance(val, str) or not val.strip():
                out.append(f"{nid}: `{field}` is {val!r}. The schema requires a non-empty "
                           "string and never ran against a live graph, so this passed: a "
                           "node with no title is a frontier row nobody can act on, and a "
                           "node serving nothing is REQ-012's park case")
            elif any(c in val for c in "\n\r"):
                out.append(f"{nid}: `{field}` contains a line break. `next` prints one row "
                           "per node and the loop reads those rows, so a break here forges "
                           "a row for a node that does not exist")
            elif field == "serves" and declared and val not in declared:
                near = [d for d in sorted(declared) if d[:5] == val[:5]]
                hint = f": did you mean {near[0]}?" if near else ""
                out.append(f"{nid}: serves {val!r}, which is neither a declared requirement "
                           f"nor a declared goal clause{hint}. A node serving something "
                           "nobody asked for is work the brief cannot account for, and the "
                           "coverage relation cannot reach it")

        # B-080 — the node says HOW it will be closed, and shipped doctrine reads it.
        # `agents/verifier.md` told the verifier to run *the check the task named* while
        # the schema had no field to name one, so the instruction pointed at an absence
        # and the verifier's only options were the two that paragraph forbids: invent a
        # check, or run everything. A `parked` node is the one exemption — it is the one
        # node nobody will close, and a placeholder there would be worse than the gap.
        if n.get("status") != "parked":
            chk = n.get("check")
            if not isinstance(chk, str) or not chk.strip():
                out.append(f"{nid}: `check` is {chk!r}; B-080: a node that cannot say how "
                           "it will be closed leaves the verifier inventing a check or "
                           "running everything, and `agents/verifier.md` forbids both. Name "
                           "the command, or the judge where no command can decide it. Only a "
                           "`parked` node is exempt")
            elif any(c in chk for c in "\n\r"):
                out.append(f"{nid}: `check` contains a line break. A completion test that is "
                           "two commands cannot say which one closed the node, and the "
                           "verifier reports its output as one evidence row")

        # The surface class (stage 0, `references/stages.md`) decides whether `certify`
        # owes the fourth, `visual` reading. A class outside the four would silently
        # require nothing, which is the one outcome a typo must not have.
        if "surface_class" in n and n["surface_class"] not in SURFACE_CLASSES:
            out.append(f"{nid}: surface_class is {n['surface_class']!r}; it must be one of "
                       f"{', '.join(SURFACE_CLASSES)}. A class nobody recognises requires no "
                       "visual reading, so a typo here would drop the tier that reads the pixels")

        # The agent surface (stage 0's actor branch, `references/agent-surface.md`) decides
        # whether `certify` owes the `agent` reading. OPTIONAL: absent owes nothing, so a
        # graph written before the field existed validates unchanged. A value outside the
        # three would silently owe nothing, the one outcome a typo must not have; `none`
        # is a brief value, never a node value (a node with no surface omits the field).
        if "agent_surface" in n and n["agent_surface"] not in AGENT_SURFACES:
            out.append(f"{nid}: agent_surface is {n['agent_surface']!r}, and it must be one "
                       f"of {', '.join(AGENT_SURFACES)}. A node that builds no agent surface "
                       "omits the field; a value nobody recognises owes no agent reading, so "
                       "a typo here would drop the tier that calls the product")

        # The risk class (`references/iteration.md` → *Verification starts when a node
        # lands*) sets how many certification rounds a node owes. A class outside the three
        # would owe an unknown number, and the cheapest misreading is one round.
        if "risk" in n and n["risk"] not in RISK_CLASSES:
            out.append(f"{nid}: risk is {n['risk']!r}; it must be one of "
                       f"{', '.join(RISK_CLASSES)}; a class nobody recognises owes no known "
                       "number of rounds")

        # Wave mode (`references/waves.md`). `True` is an int in Python, and a wave of
        # `true` is a typo the ordering check below would read as wave 1.
        if "wave" in n and not _is_wave(n["wave"]):
            out.append(f"{nid}: wave is {n['wave']!r}; it must be an integer from 1. A wave "
                       "nobody can order is a node no `next --wave` ever prints, and the "
                       "order check below cannot see it")

        if n.get("status") == "done":
            ev = n.get("evidence")
            if not isinstance(ev, list) or not [e for e in ev
                                                if isinstance(e, str) and e.strip()]:
                out.append(f"{nid}: status is done and `evidence` carries nothing readable"
                           "; a node called done by assertion is what evidence exists for")
        if n.get("status") == "parked":
            # `isinstance` rather than truthiness: `null` is the shape a schema whose
            # `parked_reason` was typed nullable would let through, and it satisfies
            # every string-only assertion vacuously.
            reason = n.get("parked_reason")
            if not isinstance(reason, str) or not reason.strip():
                out.append(f"{nid}: status is parked and `parked_reason` is {reason!r}; "
                           "REQ-012: a park without a reason is indistinguishable from "
                           "work that was quietly dropped")

    # An edge with no payload, and a dependency with no edge. The graph stored the same
    # fact in two unlinked places — `blocked_by`, which `frontier()` obeys, and `edges`,
    # which carries the payload and which nothing read past a from/to existence check.
    # So `references/planning.md`'s fake-edge test was stated for the markdown plan and
    # unenforceable on the artifact that replaced it. Found by a four-way audit,
    # 2026-08-17, which measured this pipeline's own `add` producing one every run.
    carried = {}
    for e in graph.get("edges") or []:
        for end in ("from", "to"):
            if e.get(end) not in known:
                out.append(f"edge {e.get('from')}→{e.get('to')}: {end} names "
                           f"{e.get(end)}, which is not in this graph")
        pay = e.get("payload")
        if not isinstance(pay, str) or not pay.strip():
            out.append(f"edge {e.get('from')}→{e.get('to')}: `payload` is {pay!r}. An edge "
                       "carrying no named artifact is chronology drawn as architecture: "
                       "`references/planning.md`'s fake-edge test, on the graph rather than "
                       "on the plan")
        else:
            carried[(e.get("from"), e.get("to"))] = pay

    for n in nodes:
        for b in n.get("blocked_by") or []:
            if b in known and (b, n.get("id")) not in carried:
                out.append(f"{n.get('id')}: blocked_by names {b} and no edge {b}→"
                           f"{n.get('id')} carries a payload. The dependency the frontier "
                           "obeys and the payload that justifies it are separate fields, "
                           "and a dependency handing over nothing is the one this check "
                           "exists to refuse")

    # An earlier wave may not wait on a later one: a wave holds only what closes in one
    # pass, and a node whose producer is scheduled after it cannot close in its own.
    wave_of = {n.get("id"): n.get("wave") for n in nodes if _is_wave(n.get("wave"))}
    for e in graph.get("edges") or []:
        src, dst = e.get("from"), e.get("to")
        if src in wave_of and dst in wave_of and wave_of[src] > wave_of[dst]:
            out.append(f"edge {src}→{dst}: {src} is in wave {wave_of[src]} and {dst} in "
                       f"wave {wave_of[dst]}; an earlier wave would wait on a later one, "
                       "so it cannot close in its own pass (references/waves.md). Move "
                       f"{dst} to wave {wave_of[src]} or later, or {src} earlier")

    for i, r in enumerate(graph.get("revisions") or []):
        if not isinstance(r, dict):
            out.append(f"revisions[{i}] is not an object")
            continue
        if "waiting_on" in r:
            out.extend(f"revisions[{i}]: {err}" for err in wait_errors(r['waiting_on']))
        if r.get("verb") not in REVISION_VERBS:
            out.append(f"revisions[{i}] records verb {r.get('verb')!r}, which is not one of "
                       f"{sorted(REVISION_VERBS)}: the schema enumerates them and "
                       "`violations()` never reached the enum, so `close` wrote a revision "
                       "its own shipped schema rejected (found by a probe, not by the "
                       "fixture that asserts the graph still validates)")
        if not isinstance(r.get("why"), str) or not r["why"].strip():
            out.append(f"revisions[{i}] records {r.get('verb')} on {r.get('node')} with "
                       f"`why` = {r.get('why')!r}: a revision log whose reasons are blank "
                       "is the log's own failure mode, not a record")

    out.extend(cycles(nodes))
    return out


def cycles(nodes):
    """Cycles, named by the nodes in them.

    A cycle is why a frontier can be non-empty forever while nothing is runnable —
    the one failure of this design that looks exactly like slow progress.
    """
    dep = {n.get("id"): [b for b in (n.get("blocked_by") or [])] for n in nodes}
    found, state = [], {}

    def walk(nid, stack):
        if state.get(nid) == "done":
            return
        if state.get(nid) == "open":
            ring = stack[stack.index(nid):]
            found.append("cycle: " + " → ".join(ring + [nid]))
            return
        state[nid] = "open"
        for nxt in dep.get(nid, []):
            if nxt in dep:
                walk(nxt, stack + [nid])
        state[nid] = "done"

    for nid in dep:
        walk(nid, [])
    # One ring reports once however many entry points reach it.
    return sorted(set(found))


def unblocks(nodes):
    """How many nodes each node stands in front of, transitively.

    This is the priority, and it is COMPUTED rather than declared. A `priority` field
    would be a number somebody typed once and nobody revisits; this one moves on its
    own when the graph does, which is what REQ-011 means by *re-prioritised after every
    task*. Add a node that waits on N-002 and N-002 rises — no re-ranking pass, no
    field to forget to update.
    """
    dependents = {}
    for n in nodes:
        for b in n.get("blocked_by") or []:
            dependents.setdefault(b, set()).add(n.get("id"))

    def reach(nid):
        seen, stack = set(), [nid]
        while stack:
            for d in dependents.get(stack.pop(), ()):
                if d not in seen:
                    seen.add(d)
                    stack.append(d)
        return seen

    return {n.get("id"): len(reach(n.get("id"))) for n in nodes}


def descendants(nodes, root):
    """Every node transitively DOWNSTREAM of `root` — the nodes whose work
    depends on it through `blocked_by`. Used by `invalidate` to find the proofs
    a change to `root` makes stale (FIX-PF-02.02)."""
    dependents = {}
    for n in nodes:
        for b in n.get("blocked_by") or []:
            dependents.setdefault(b, set()).add(n.get("id"))
    seen, stack = set(), [root]
    while stack:
        for d in dependents.get(stack.pop(), ()):
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return seen


def collisions(ready):
    """Pairs of simultaneously-runnable nodes that mutate the same thing — B-093.

    Only among nodes that are ready TOGETHER: a pair where one waits on the other never
    holds the target at once, and reporting it would be a warning nobody can act on, which
    is how a warning becomes noise.

    Returns (pairs, undeclared) — and the second is why this function returns two things.
    A frontier whose nodes declare no `touches` produces no pairs, which looks exactly like
    a frontier that was checked and found clean. So the count of nodes that said nothing is
    reported beside the pairs, for the same reason `doctrine` refuses to print `0`.
    """
    out, undeclared = [], []
    for n in ready:
        if not (n.get("touches") or []):
            undeclared.append(n.get("id"))
    for i, a in enumerate(ready):
        for b in ready[i + 1:]:
            shared = sorted(set(a.get("touches") or []) & set(b.get("touches") or []))
            if shared:
                out.append((a.get("id"), b.get("id"), shared))
    return out, undeclared


def frontier(graph):
    nodes = graph.get("nodes") or []
    by_id = {n.get("id"): n for n in nodes}
    ready = []
    for n in nodes:
        if n.get("status") not in ("pending", "blocked"):
            continue
        blockers = n.get("blocked_by") or []
        if all(by_id.get(b, {}).get("status") == "done" for b in blockers):
            ready.append(n)
    rank = unblocks(nodes)
    order = {n.get("id"): i for i, n in enumerate(nodes)}
    # Declaration order breaks the tie, so the frontier is stable across runs. An
    # unstable order costs more than it looks: an agent that re-reads `next` between
    # two ties gets a different first row and starts the other one.
    ready.sort(key=lambda n: (-rank.get(n.get("id"), 0), order.get(n.get("id"), 0)))
    return ready


# --- the verdict ---------------------------------------------------------------

VERDICT_KEYS = ("node", "done", "not_done", "not_verified", "blockers", "replan", "evidence")
NODE_ID = "N-"
ID_SHAPE = re.compile(r"^N-[0-9]{3,}$")


def verdict_violations(v):
    """Everything wrong with a verdict, in a stable order.

    The verifier's output is the one artifact in this design a human does not read
    before it acts: `close` consumes it and the graph moves. So the shape is checked
    rather than trusted, and every refusal names the key, because a verdict rejected
    without naming its fault is a verdict the next attempt reproduces.

    The rule that matters most is the smallest: **a `done` claim with no evidence is
    refused.** Everything else here is structure; that one is the difference between
    a node that was verified and a node that was asserted.
    """
    out = []
    if not isinstance(v, dict):
        return ["verdict is not an object"]

    for k in VERDICT_KEYS:
        if k not in v:
            out.append(f"verdict has no `{k}`: all seven are required, because a "
                       "verdict that omits one is silent about it rather than clear")
    if out:
        return out

    # `tested` is the proof identity (FIX-PF-02.01): what the reviewer actually
    # ran the check against. Optional in shape (the 7-key contract is unchanged),
    # but when present every field is typed, and `close` REQUIRES it inside a
    # checkout so a stale proof cannot be stamped onto a moved tree.
    if "tested" in v:
        tv = v["tested"]
        if not isinstance(tv, dict):
            out.append("verdict `tested` must be an object binding the proof to a tree")
        else:
            for k in ("head", "tree", "base", "packet", "graph_revision"):
                if k in tv and not isinstance(tv[k], str):
                    out.append(f"verdict `tested.{k}` must be a string")
            if "checks" in tv and not isinstance(tv["checks"], list):
                out.append("verdict `tested.checks` must be a list")
        if out:
            return out

    if not isinstance(v["node"], str) or not v["node"].startswith(NODE_ID):
        out.append(f"verdict `node` is {v['node']!r}, which is not a node id")

    for k in ("done", "not_done", "not_verified", "evidence"):
        if not isinstance(v[k], list):
            out.append(f"verdict `{k}` must be a list")

    if isinstance(v.get("done"), list) and isinstance(v.get("evidence"), list):
        if v["done"] and not v["evidence"]:
            out.append("verdict claims `done` with empty `evidence`: the field exists "
                       "for exactly this, and a node closed on an unevidenced claim is "
                       "the thing the whole ledger is built to prevent")
        # And each entry must be a non-empty string, because `graph.schema.json`
        # requires exactly that of the node this verdict closes. The first draft
        # checked only that the list was non-empty — so `['', '   ']` passed here and
        # was refused by the schema, and `close` would have written a node its own
        # shipped schema rejects. That is the same class the schema's own prose
        # records fixing one level up: a rule stated about the container while the
        # contents go unchecked. Found by the wave-2 convergence check, not by the
        # per-task review that had already read this function.
        for i, e in enumerate(v["evidence"]):
            if not isinstance(e, str) or not e.strip():
                out.append(f"verdict `evidence[{i}]` is {e!r}: every entry must be a "
                           "non-empty string, and a list of blanks is the shape a script "
                           "emitting an empty command output produces")

    for b in v.get("blockers") or []:
        if not isinstance(b, dict) or "what" not in b:
            out.append("a blocker must say `what` it is")
            continue
        if "blocks" not in b or "can_continue_around" not in b:
            out.append(f"blocker {b.get('what')!r} does not say what it `blocks` and "
                       "whether the run `can_continue_around` it: without both, the "
                       "manager cannot tell a pause from a stop")

    rp = v.get("replan")
    if not isinstance(rp, dict):
        out.append("verdict `replan` must be an object")
    else:
        if "possible" not in rp:
            out.append("verdict `replan` does not say whether a re-plan is `possible`")
        elif rp.get("possible") is False and not (rp.get("why") or "").strip():
            out.append("verdict says a re-plan is not possible and gives no `why`: a "
                       "stop with no reason is indistinguishable from a stall")
        for nid in rp.get("park") or []:
            if not isinstance(nid, str) or not nid.startswith(NODE_ID):
                out.append(f"replan.park names {nid!r}, which is not a node id")
        for nid in rp.get("add") or []:
            if not isinstance(nid, dict) or "title" not in nid:
                out.append("replan.add entries must be nodes with at least a `title`")
                continue
            # B-080 again, at the one place a node is created by a verdict rather than by
            # a person. Checked HERE so the refusal names the key before anything is
            # written: leaving it to `violations()` after the close would abort the whole
            # close over a field the verdict could have been asked for.
            _c = nid.get("check")
            if not isinstance(_c, str) or not _c.strip():
                out.append(f"replan.add entry {nid.get('title')!r} names no `check`: the "
                           "node it creates has to say how IT will be closed, or the next "
                           "verifier faces the absence this one was told to read")
    return out


# --- certification: three tiers, one node ------------------------------------
#
# One verifier reads the diff it was handed. That is the whole limitation this
# section exists for: a change can be correct where it was made, and wrong one
# level out — a caller whose contract moved, a module whose invariant the new
# branch breaks, a documented behaviour nobody re-read. The single verdict cannot
# see any of it, because the context it was given was the change.
#
# So a node is closed by THREE reports at escalating visibility, produced
# independently and blind to each other:
#
#   unit     the code that changed — the functions, classes and branches in the
#            diff, and the node's own `check`
#   seam     one level out — callers, callees, shared state, the contracts and
#            tests of the neighbours the change can reach
#   product  one level out again — the documentation, the scenarios, how this
#            behaviour interacts with the rest of the product
#   visual   the pixels — the contact sheet, the director record, the project
#            linter and the rubric. Owed only where the node's `surface_class` is
#            flagship or product; accepted, and counted, wherever it is given
#   agent    the call an agent makes: the proving call through a real client and
#            the contract tests, executed. Owed only where the node's
#            `agent_surface` is public or internal; accepted wherever it is given
#
# **All three must pass, and blind is the point.** Three agents that read each
# other's reports are one opinion with three signatures; the disagreement is the
# instrument. `certify` refuses a report that cites another tier's verdict.
#
# **A tier cannot pass on an empty `scope`.** This is the rule the rest is built
# around: a report that names nothing it read is a rubber stamp, and a rubber
# stamp at three levels is worse than one verifier, because it costs three times
# as much and reads as three times the assurance.
TIERS = ("unit", "seam", "product")
# The fourth reading, `visual`, reads the PIXELS — the contact sheet, the director
# record, the project linter's output and the rubric — which none of the three opens.
# It is owed by a node whose `surface_class` is one of VISUAL_REQUIRED, accepted when
# given on any other node, and blind to the other three exactly as they are to each
# other. `references/certification.md` → *The fourth reading*.
VISUAL_TIER = "visual"
# The fifth reading, `agent`, CALLS the product the way an agent will: the proving call
# through a real client and the contract tests, executed against the node's build, plus
# the agent tester's pass-B report where one is owed. None of the four runs a call. It is
# owed by a node whose `agent_surface` is one of AGENT_REQUIRED, accepted when given on
# any other node, and blind like the rest. `references/certification.md` → *The agent
# reading*; `references/agent-surface.md`.
AGENT_TIER = "agent"
ALL_TIERS = TIERS + (VISUAL_TIER, AGENT_TIER)
SURFACE_CLASSES = ("flagship", "product", "internal", "ad")
AGENT_SURFACES = ("public", "internal", "library")
# `library` owes no agent tier: its types, docs and doctests are that profile's proof.
AGENT_REQUIRED = ("public", "internal")
RISK_CLASSES = ("R1", "R2", "R3")
# Passing certification rounds a node owes before `close` accepts it, by risk class
# (`references/certification.md` → *Rounds owed by risk class*). A clean round ends the
# node unless it is R3 or a flagship surface: those owe a second passing round, and it is
# the adversarial one, a different question rather than the same reading again. R2 owed
# two blind rounds until 1.98.0, and a clean round did not cancel the next one: the loop
# the 2026-10-20 cost audit measured.
ROUNDS_OWED = {"R1": 1, "R2": 1, "R3": 2}
ROUND_KINDS = ("blind", "adversarial")
# An R1 node certifies with ONE blind tier (any of the three; `unit` is the default
# reading). Every other node owes all three, and a flagship or product surface the fourth.
ONE_TIER_RISK = ("R1",)


def owed_rounds(node):
    """(rounds owed, adversarial owed) for a node, or (0, False) when it owes no count."""
    owed = ROUNDS_OWED.get(node.get("risk"), 0)
    adversarial = node.get("risk") == "R3" or node.get("surface_class") == "flagship"
    if node.get("surface_class") == "flagship":
        owed = max(owed, 2)
    return owed, adversarial


def passing_rounds(cert):
    """The kinds of the rounds that PASSED — every tier of the round `pass` — in order.

    Owed rounds are passing rounds. `certification.round` counts every round, failed ones
    too, so reading it let a fail followed by a pass satisfy an R2 node (verification round 3
    of the release iteration). Rounds recorded before `kinds` existed count as `blind`."""
    cert = cert or {}
    history = list(cert.get("history") or [])
    kinds = list(cert.get("kinds") or [])
    kinds += ["blind"] * (len(history) - len(kinds))
    return [k for h, k in zip(history, kinds) if h and all(v == "pass" for v in h.values())]


def owed_shortfall(node):
    """None when the node's class is satisfied, else a sentence saying what it still owes."""
    owed, adversarial = owed_rounds(node)
    if not owed:
        return None
    passed = passing_rounds(node.get("certification"))
    if len(passed) < owed:
        return "%d of %d owed passing rounds" % (len(passed), owed)
    if adversarial and "adversarial" not in passed:
        cert = node.get("certification") or {}
        kinds = list(cert.get("kinds") or [])
        failed_adv = any(k == "adversarial" and not all(v == "pass" for v in (h or {}).values())
                         for h, k in zip(cert.get("history") or [], kinds))
        return ("%d of %d owed passing rounds, but none of them adversarial: %srun one that "
                "passes with `--kind adversarial`"
                % (len(passed), owed,
                   "a FAILED adversarial round does not count; " if failed_adv else ""))
    return None


# Verify-behind (R57 of the agents base, the owner's standing rule of 2026-11-29,
# `references/certification.md` → *Verify-behind*). A graph that sets
# `verification.policy: "verify-behind"` replaces the risk-class count above with a pass
# counter: at least MIN_PASSES rounds, done only after CLEAN_STREAK consecutive clean
# rounds on the same tree, and STUCK (never done) when MAX_PASSES rounds pass without
# that streak. A clean round is one where every tier passes AND no tier reports a finding
# of any severity: a pass that carries a `risk` is a pass with an error in it. Consecutive
# rounds are read by different model families, so a second clean pass is a second
# opinion and not the first one repeated.
VERIFY_BEHIND = "verify-behind"
VERIFY_POLICIES = ("risk-class", VERIFY_BEHIND)
MIN_PASSES, CLEAN_STREAK, MAX_PASSES = 3, 2, 5
FAMILY = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
# One family under several names is still one family: a pass read by `claude` after one read
# by `anthropic` is the same opinion twice, so names fold to one slug before they compare.
FAMILY_ALIASES = {
    "claude": "anthropic", "gemini": "google", "gpt": "openai", "codex": "openai",
    "kimi": "moonshot", "moonshotai": "moonshot", "glm": "z-ai", "zai": "z-ai",
    "zhipu": "z-ai", "grok": "xai", "x-ai": "xai", "qwen": "alibaba",
}
# What a pass records when it ran outside a git checkout: no tree identity, so it never
# matches another pass, and a streak cannot be built from passes nobody can tell apart.
UNKNOWN_TREE = "unavailable"
STUCK_WAY = ("re-plan it as a new node (`graph.py add`); an operator's `waive` records the "
             "decision on the parked node, which stays parked, never done")


def family_slug(name):
    """The family a reader's name stands for, lowercase, aliases folded.

    A model-style name folds by its first word too: a model name that starts with an
    alias and a dash is that alias's family."""
    f = (name or "").strip().lower()
    if f in FAMILY_ALIASES:
        return FAMILY_ALIASES[f]
    if f in FAMILY_ALIASES.values():
        return f
    head = re.split(r"[-_.]", f, maxsplit=1)[0]
    if head in FAMILY_ALIASES:
        return FAMILY_ALIASES[head]
    if head in FAMILY_ALIASES.values():
        return head
    return f


def same_tree(a, b):
    """True only for two KNOWN, equal trees; an unknown tree vouches for nothing."""
    return bool(a) and a != UNKNOWN_TREE and a == b


def dirty_tracked(exclude):
    """Tracked files whose working copy differs from HEAD, outside `exclude` (real paths).

    `HEAD^{tree}` names the committed tree only: two passes over different uncommitted
    edits would read as one tree, so under verify-behind a dirty pass pairs with nothing.
    The graph's own files (the graph, its tier reports, the verdict, and the graph's folder
    when it is not the repository's top) change on every pass and are left out."""
    import subprocess
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True)
        st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "-z"],
                            capture_output=True, text=True)
    except OSError:
        return []
    if top.returncode or st.returncode:
        return []
    root = top.stdout.strip()
    entries, out, i = st.stdout.split("\0"), [], 0
    while i < len(entries):
        e = entries[i]
        i += 1
        if len(e) < 4:
            continue
        if e[0] in "RC":
            i += 1  # a rename or copy carries its source as the next entry
        path = os.path.realpath(os.path.join(root, e[3:]))
        if not any(path == x or path.startswith(x + os.sep) for x in exclude):
            out.append(e[3:])
    return out


def verify_policy(graph):
    """The graph's verification policy: `verify-behind`, or `risk-class` when unset."""
    v = (graph or {}).get("verification") or {}
    return v.get("policy") or "risk-class"


def clean_streak(cert):
    """Trailing clean rounds read on the tree the LAST round read.

    A clean round on an older tree read different code, so it does not vouch for this one;
    the streak restarts whenever the tree moved."""
    cert = cert or {}
    clean = list(cert.get("clean") or [])
    trees = list(cert.get("trees") or [])
    if not clean or not clean[-1]:
        return 0
    if len(trees) != len(clean):
        # A hand-edited record whose trees do not line up with its passes: no pass can
        # be placed on a tree, so none pairs (the same answer `clean_pair_in` gives).
        trees = [None] * len(clean)
    n = 1
    for i in range(len(clean) - 2, -1, -1):
        if not clean[i] or not same_tree(trees[i], trees[-1]):
            break
        n += 1
    return n


def clean_pair_in(cert, last):
    """True when the last `last` passes hold two consecutive clean passes on one tree."""
    clean = list((cert or {}).get("clean") or [])
    trees = list((cert or {}).get("trees") or [])
    if len(trees) != len(clean):
        # Compared before slicing: two lists of different lengths cut to the same length
        # would line a pass up with another pass's tree.
        return False
    clean, trees = clean[-last:], trees[-last:]
    return any(clean[i] and clean[i + 1] and same_tree(trees[i], trees[i + 1])
               for i in range(len(clean) - 1))


def unrecorded_on(cert, tree):
    """Earlier passes that were not clean on `tree` and whose findings no row holds yet.

    A pass on the same tree means nothing was fixed, so what that pass found must have been
    recorded ahead (`certify --ahead <row>`); otherwise two later clean passes would close
    the node over a finding nobody fixed or wrote down."""
    cert = cert or {}
    clean = list(cert.get("clean") or [])
    trees = list(cert.get("trees") or [])
    if len(trees) != len(clean):
        return []
    held = {p for a in cert.get("ahead") or [] for p in a.get("passes") or []}
    return [i + 1 for i, (c, t) in enumerate(zip(clean, trees))
            if not c and same_tree(t, tree) and (i + 1) not in held]


def behind_shortfall(node):
    """None when a verify-behind node may close, else what it still owes."""
    cert = node.get("certification") or {}
    # Passes are the rounds recorded under this policy: a round from before the graph
    # took it carries no family, clean flag or tree, so it does not count.
    rounds = len(cert.get("clean") or [])
    if cert.get("stuck"):
        return ("STUCK: %d passes without %d clean in a row (verify-behind, "
                "references/certification.md); never done: %s" % (rounds, CLEAN_STREAK, STUCK_WAY))
    missing = []
    if rounds < MIN_PASSES:
        missing.append("%d of at least %d verification passes" % (rounds, MIN_PASSES))
    streak = clean_streak(cert)
    if streak < CLEAN_STREAK:
        missing.append("%d of %d consecutive clean passes on the current tree"
                       % (streak, CLEAN_STREAK))
    _owed, adversarial = owed_rounds(node)
    if adversarial and "adversarial" not in passing_rounds(cert):
        missing.append("no passing adversarial round yet (`--kind adversarial`)")
    return "; ".join(missing) or None


def node_shortfall(graph, node):
    """What `close` and `certify` read: the policy the graph chose decides the count."""
    if verify_policy(graph) == VERIFY_BEHIND:
        return behind_shortfall(node)
    return owed_shortfall(node)


def _is_wave(w):
    """A wave is an integer from 1 — and never a bool, which Python counts as an int."""
    return isinstance(w, int) and not isinstance(w, bool) and w >= 1
VISUAL_REQUIRED = ("flagship", "product")
TIER_KEYS = ("node", "tier", "verdict", "scope", "confirms", "findings",
             "evidence", "not_examined")
TIER_VERDICTS = ("pass", "fail")
SEVERITIES = ("breaks", "risk")
# A tier report that quotes another tier's verdict was not written blind. Cheap
# to detect and worth detecting: the failure it prevents is three reports that
# agree because the second two read the first.
# The verb set was `passed|failed|says` and the R-005 reader measured five
# citations sliding past it ("the seam tier confirmed…", "the unit tier said…",
# "the unit tier's verdict…"). Widened to the tense and possessive forms the
# reader planted; still a closed list on purpose — a looser net here starts
# matching a report's honest prose about its OWN tier.
CROSS_TIER = re.compile(r"\b(?:unit|seam|product|visual|agent)\s+tier(?:'s)?\s+"
                        r"(?:passed|failed|says|said|confirm\w*|verdict|report)"
                        r"|\btier\s+\d\s+(?:passed|failed|says|said|confirm\w*)"
                        r"|as\s+the\s+(?:unit|seam|product|visual|agent)\s+tier", re.I)


def tier_violations(t):
    """Everything wrong with one tier report, in a stable order.

    Same law as `verdict_violations`: the shape is checked rather than trusted,
    and every refusal names the key, because a report rejected without naming its
    fault is a report the next attempt reproduces.
    """
    out = []
    if not isinstance(t, dict):
        return ["tier report is not an object"]

    for k in TIER_KEYS:
        if k not in t:
            out.append("tier report has no `%s`: all eight are required, because a "
                       "report that omits one is silent about it rather than clear" % k)
    if out:
        return out

    if not isinstance(t["node"], str) or not t["node"].startswith(NODE_ID):
        out.append("tier report `node` is %r, which is not a node id" % (t["node"],))
    if t["tier"] not in ALL_TIERS:
        out.append("tier report `tier` is %r: it must be one of %s"
                   % (t["tier"], ", ".join(ALL_TIERS)))
    if t["verdict"] not in TIER_VERDICTS:
        out.append("tier report `verdict` is %r: it must be `pass` or `fail`, because "
                   "a certification that admits a third state admits a maybe"
                   % (t["verdict"],))

    for k in ("scope", "confirms", "findings", "evidence", "not_examined"):
        if not isinstance(t[k], list):
            out.append("tier report `%s` must be a list" % k)
    if out:
        return out

    for k in ("scope", "confirms", "evidence", "not_examined"):
        for i, e in enumerate(t[k]):
            if not isinstance(e, str) or not e.strip():
                out.append("tier report `%s[%d]` is %r: every entry must be a non-empty "
                           "string, and a list of blanks is the shape a script emitting "
                           "empty output produces" % (k, i, e))

    findings = []
    for i, f in enumerate(t["findings"]):
        if not isinstance(f, dict):
            out.append("tier report `findings[%d]` is not an object" % i)
            continue
        for k in ("what", "where", "severity"):
            if not str(f.get(k, "")).strip():
                out.append("tier report `findings[%d]` does not say `%s`" % (i, k))
        sev = f.get("severity")
        if sev is not None and sev not in SEVERITIES:
            out.append("tier report `findings[%d].severity` is %r: it must be `breaks` "
                       "(the node is not done) or `risk` (found, judged survivable, and "
                       "named)" % (i, sev))
        # A break has to say how its fix will be PROVEN, for the same reason
        # `replan.add` does: the node it creates is one the next certification has
        # to close, and handing it the absence is how the defect returns a round
        # later.
        if sev == "breaks" and not str(f.get("check", "")).strip():
            out.append("tier report `findings[%d]` breaks the node and names no `check`"
                       ": the fix node it becomes has to say how IT will be closed" % i)
        findings.append(f)

    breaks = [f for f in findings if isinstance(f, dict) and f.get("severity") == "breaks"]
    if t["verdict"] == "pass":
        # The two rules that make a pass mean something.
        if not t["scope"]:
            out.append("tier report `%s` passes on an empty `scope`: a report that names "
                       "nothing it read is a rubber stamp, and three of those cost three "
                       "times one verifier and read as three times the assurance"
                       % t["tier"])
        if not t["evidence"]:
            out.append("tier report `%s` passes with empty `evidence`: the field exists "
                       "for exactly this" % t["tier"])
        if breaks:
            out.append("tier report `%s` passes while carrying %d finding(s) at severity "
                       "`breaks`: %s. Those two cannot both be true"
                       % (t["tier"], len(breaks),
                          "; ".join(str(f.get("what")) for f in breaks)))
    elif t["verdict"] == "fail":
        if not breaks:
            out.append("tier report `%s` fails and names no finding at severity `breaks`"
                       ": a fail that does not say what broke is a fail the next round "
                       "cannot act on" % t["tier"])

    # Blind, and checked. EVERY prose field can carry it — the scan covered three
    # of the six and a citation hiding in `scope` or a finding's `what`/`fix`
    # passed untouched (certification.md claims the refusal for the whole report).
    for k in ("confirms", "evidence", "not_examined", "scope"):
        for i, e in enumerate(t[k]):
            if isinstance(e, str) and CROSS_TIER.search(e):
                out.append("tier report `%s[%d]` cites another tier's verdict (%r): the "
                           "three run blind, because three reports that read each other "
                           "are one opinion with three signatures" % (k, i, e.strip()[:70]))
    # Enumerated over the RAW list, so the index in this refusal and the index
    # in the shape refusals above name the same object — the filtered list
    # renumbered them (R-005 reader). `check` and `where` scan too: `check` is
    # mandatory on every breaks finding, so it is the field a failing tier most
    # reliably writes prose into.
    for i, f in enumerate(t["findings"]):
        if not isinstance(f, dict):
            continue
        for k in ("what", "fix", "check", "where"):
            v = f.get(k)
            if isinstance(v, str) and CROSS_TIER.search(v):
                out.append("tier report `findings[%d].%s` cites another tier's verdict "
                           "(%r): the three run blind, because three reports that read "
                           "each other are one opinion with three signatures"
                           % (i, k, v.strip()[:70]))
    return out

# --- verbs --------------------------------------------------------------------

def cmd_validate(graph, args):
    bad = violations(graph)
    for line in bad:
        print(line, file=sys.stderr)
    return 1 if bad else 0


def cmd_next(graph, args):
    if violations(graph):
        die("graph does not validate: run `validate` first", 1)
    nodes = graph.get("nodes") or []
    wave = getattr(args, "wave", None)
    if wave is not None:
        # One wave's frontier, and its own endings: `3` is *this wave is done*, which is
        # the close pass's cue, not the release's (references/waves.md).
        if not _is_wave(wave):
            die("--wave %r is not a wave: waves are integers from 1" % wave, 2)
        nodes = [n for n in nodes if n.get("wave") == wave]
        if not nodes:
            die("no node is in wave %d: nothing to walk, and an empty wave is a wave plan "
                "and a graph that disagree" % wave)
    if nodes and all(n.get("status") in TERMINAL for n in nodes):
        return 3
    in_scope = {n.get("id") for n in nodes}
    ready = [n for n in frontier(graph) if n.get("id") in in_scope]
    # A consumer whose producer is PARKED is not runnable and never will be by
    # itself (FIX-PF-04.01) — say so BEFORE the empty-frontier exit, or the one
    # moment the operator most needs the reason is the one moment it is silent.
    _by_id = {n.get("id"): n for n in graph.get("nodes") or []}
    for n in nodes:
        if n.get("status") in TERMINAL or n.get("status") == "running":
            continue
        parked_blockers = [b for b in n.get("blocked_by") or []
                           if _by_id.get(b, {}).get("status") == "parked"]
        if parked_blockers:
            reasons = "; ".join(
                f"{b}: {_by_id[b].get('parked_reason', '?')}" for b in parked_blockers)
            print(f"held: {n.get('id')} waits on parked {', '.join(parked_blockers)} "
                  f"({reasons}); a park does not produce the artifact; if an "
                  f"alternative producer exists, change the edge explicitly",
                  file=sys.stderr)
    if not ready:
        # Follow dependencies outside the selected wave as well. A wait does not
        # hide an independently running/parked prerequisite behind its own label.
        memo = {}
        def held_by_wait(n):
            nid = n['id']
            if nid in memo:
                return memo[nid]
            if n.get('status') not in ('pending', 'blocked', 'waiting'):
                memo[nid] = False
                return False
            deps = [_by_id[b] for b in n.get('blocked_by') or []
                    if _by_id[b].get('status') != 'done']
            memo[nid] = (all(held_by_wait(d) for d in deps)
                         if deps else n.get('status') == 'waiting')
            return memo[nid]
        unresolved = [n for n in nodes if n.get('status') not in TERMINAL]
        if unresolved and all(held_by_wait(n) for n in unresolved):
            # Show each reachable watched leaf once; never print a runnable row.
            todo = list(unresolved); seen = set()
            while todo:
                n = todo.pop()
                if n['id'] in seen:
                    continue
                seen.add(n['id'])
                if n.get('status') == 'waiting':
                    w = n['waiting_on']
                    print(f"waiting: {n['id']} {w['kind']} {w['id']} {w['watcher']}", file=sys.stderr)
                todo.extend(_by_id[b] for b in n.get('blocked_by') or []
                            if _by_id[b].get('status') != 'done')
            return 6
        return 4
    # The frontier and nothing else. This is the line that enters a context on
    # every iteration of every loop, so every word here is paid for repeatedly.
    for n in ready:
        print(f"{n['id']}  {n['owner']}  {n['title']}")

    # On stderr, always. The frontier rows are the one line paid for on every iteration of
    # every loop, and a warning inside them would be paid for the same way — and read as a
    # node by anything parsing rows.
    pairs, undeclared = collisions(ready)
    for a, b, shared in pairs:
        print(f"collision: {a} and {b} are both runnable and both mutate "
              f"{', '.join(shared)}; dispatching them together is the false parallelism "
              "`references/planning.md` refuses: distinct is not independent, and the check "
              "is what they touch", file=sys.stderr)
    if undeclared:
        print(f"undeclared: {len(undeclared)} of {len(ready)} runnable node(s) declare no "
              f"`touches` ({', '.join(undeclared[:6])}); a frontier nobody described cannot "
              "be checked for collisions, and no warning here is not the same as no "
              "collision", file=sys.stderr)
    return 0


def _load_authority(args):
    """External mode's coordinator, fail-closed. Importing beside this script so
    a checkout runs without install."""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location(
        "execution_authority", os.path.join(here, "execution_authority.py"))
    ea = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ea)
    return ea


def cmd_claim(graph, args):
    """External-executor mode: turn one ADVISORY frontier row into a durable,
    arbitrated CLAIM. `next` says what could run; this says who may. Exactly one
    of two racing runs wins; an authority that cannot answer BLOCKS dispatch
    (fail-closed) rather than letting both proceed.

    Exit codes: 0 won (grant on stdout), 5 lost the race (holder on stderr),
    4 the node is not runnable, 1 the authority was unavailable — and 1 means
    NO work starts, which is the whole point of fail-closed."""
    if violations(graph):
        die("graph does not validate: run `validate` first", 1)
    node_id = args.node
    ready = {n["id"]: n for n in frontier(graph)}
    if node_id not in ready:
        die(f"{node_id} is not in the frontier: claim only a runnable node", 4)
    revision = int(ready[node_id].get("revision", 0) or 0)
    ea = _load_authority(args)
    try:
        auth = ea.authority_for(args.authority)
    except ea.AuthorityUnavailable as e:
        die(f"authority unavailable: dispatch BLOCKED, no work started: {e}", 1)
    try:
        grant = auth.claim(node_id, args.owner, revision, now=time.time(),
                           ttl_seconds=args.ttl)
    except ea.AuthorityUnavailable as e:
        die(f"arbitration failed: dispatch BLOCKED, no work started: {e}", 1)
    finally:
        auth.close()
    if grant is None:
        holder = None
        try:
            a2 = ea.authority_for(args.authority)
            holder = a2.holder(node_id)
            a2.close()
        except ea.AuthorityUnavailable:
            pass
        who = holder.get("owner") if holder else "another run"
        print(f"lost: {node_id} is already claimed by {who}", file=sys.stderr)
        return 5
    print(json.dumps(grant, ensure_ascii=False))
    return 0


def cmd_recover(graph, args):
    """External mode: reclaim an EXPIRED node for a new owner, minting a higher
    fence. A still-live claim is not recoverable (that is stealing a working
    node); this exits 5 while the lease holds."""
    if violations(graph):
        die("graph does not validate: run `validate` first", 1)
    node = next((n for n in graph.get('nodes') or [] if n.get('id') == args.node), None)
    if node is not None and node.get('status') == 'waiting':
        die("node is waiting: resolve its recorded wait before recovery", 4)
    ea = _load_authority(args)
    try:
        auth = ea.authority_for(args.authority)
    except ea.AuthorityUnavailable as e:
        die(f"authority unavailable: {e}", 1)
    revision = 0
    ready = {n["id"]: n for n in (graph.get("nodes") or [])}
    if args.node in ready:
        revision = int(ready[args.node].get("revision", 0) or 0)
    try:
        import time as _t
        grant = auth.recover(args.node, args.owner, revision, now=_t.time(), ttl_seconds=args.ttl)
    finally:
        auth.close()
    if grant is None:
        print(f"not recovered: {args.node} still holds a live claim", file=sys.stderr)
        return 5
    print(json.dumps(grant, ensure_ascii=False))
    return 0


def cmd_complete(graph, args):
    """External mode: record completion from the CURRENT fence-holder only. A
    late old worker (stale fence) is refused (exit 5), never overwriting the run
    that took the node over; the current holder completing twice is idempotent."""
    ea = _load_authority(args)
    try:
        auth = ea.authority_for(args.authority)
    except ea.AuthorityUnavailable as e:
        die(f"authority unavailable: {e}", 1)
    import time as _t
    try:
        grant = auth.complete(args.node, args.owner, args.fence, now=_t.time())
    finally:
        auth.close()
    if grant is None:
        print(f"not completed: {args.node} is not held by {args.owner} at fence "
              f"{args.fence}; a late or superseded worker cannot complete it", file=sys.stderr)
        return 5
    print(json.dumps(grant, ensure_ascii=False))
    return 0


def cmd_release(graph, args):
    """Give back a hold this run actually owns (matching fence). A mismatch is a
    no-op, not an error someone can use to steal a live node."""
    ea = _load_authority(args)
    try:
        auth = ea.authority_for(args.authority)
    except ea.AuthorityUnavailable as e:
        die(f"authority unavailable: {e}", 1)
    try:
        ok = auth.release(args.node, args.owner, args.fence)
    finally:
        auth.close()
    if not ok:
        print(f"not released: {args.node} is not held by {args.owner} at fence {args.fence}",
              file=sys.stderr)
        return 5
    print(f"released {args.node}")
    return 0


def cmd_waive(graph, args):
    """An AUTHORIZED EXCEPTION is its own disposition — never a fake PASS
    (FIX-PF-03.02). Where an operator decides a node ships without (or despite)
    certification, that decision is recorded as an exception carrying its
    REASON and the IDENTITY that authorized it. The node is never marked
    certified; a failed certification stays visible beside the exception, and
    `close` stamps the exception into the evidence so a reader six weeks later
    sees a decision, not a green."""
    guard(graph, args.graph)
    nid = args.node
    by_id = {n.get("id"): n for n in graph.get("nodes") or []}
    if nid not in by_id:
        die("no node %s in this graph: nothing was waived" % nid)
    reason = (args.reason or "").strip()
    who = (args.by or "").strip()
    if not reason:
        die("waive needs --reason: an exception with no reason is a green with extra steps")
    if not who:
        die("waive needs --by: an exception nobody signed is nobody's decision")
    node = by_id[nid]
    import subprocess as _sp
    try:
        r = _sp.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
        at = r.stdout.strip() if r.returncode == 0 else "unavailable"
    except OSError:
        at = "unavailable"
    node["exception"] = {"reason": reason, "by": who, "at": at}
    revise(graph, "waive", nid, "authorized exception by %s: %s" % (who, reason),
           precondition=at)
    bad = violations(graph)
    if bad:
        die("waiving %s would break the graph: nothing was written:\n  %s"
            % (nid, "\n  ".join(bad)))
    save(args.graph, graph)
    print("waived %s: authorized exception by %s (never a certification)" % (nid, who))
    return 0


def cmd_invalidate(graph, args):
    """A REQ / interface / brief change supersedes the node it touched and
    INVALIDATES the proofs downstream of it (FIX-PF-02.02).

    A proof is a claim about a tree; when an upstream contract moves, every
    descendant that was certified against the old contract is certified against
    a tree that no longer exists. So `invalidate` records a superseding revision
    on the changed node and, for the node itself and each non-parked DESCENDANT,
    resets it to `pending`, clears its evidence / proof / certification, and
    records why. Nodes NOT downstream of the change keep their proof untouched —
    an invalidation that reached the whole graph would be a reason nobody runs
    it.
    """
    guard(graph, args.graph)
    nid = args.node
    by_id = {n.get("id"): n for n in graph.get("nodes") or []}
    if nid not in by_id:
        die("no node %s in this graph: nothing was invalidated" % nid)
    why = (args.why or "").strip()
    if not why:
        die("invalidate needs --why: a superseding revision with no reason is "
            "indistinguishable from a node quietly reset")

    affected = {nid} | descendants(graph.get("nodes") or [], nid)
    reset = []
    for aid in sorted(affected):
        node = by_id[aid]
        if node.get("status") == "parked":
            continue  # a parked node stays parked; its reason still stands
        had_proof = node.get("status") == "done" or node.get("proof") or node.get("certification")
        prior_wait = node.pop('waiting_on', None)
        if prior_wait is not None:
            revise(graph, 'invalidate', aid, why, waiting_on=prior_wait)
        node["status"] = "pending"
        node["evidence"] = None
        node["proof"] = None
        node["certification"] = None
        if had_proof:
            reset.append(aid)
    revise(graph, "invalidate", nid, why,
           precondition="supersedes proofs downstream of " + nid)

    bad = violations(graph)
    if bad:
        die("invalidating %s would break the graph: nothing was written:\n  %s"
            % (nid, "\n  ".join(bad)))
    save(args.graph, graph)
    print("invalidated %s and %d downstream node(s); reset %d certified proof(s): %s"
          % (nid, len(affected) - 1, len(reset), ", ".join(reset) or "none"))
    return 0


def cmd_goal(graph, args):
    goal = (graph.get("goal") or "").strip()
    if not goal:
        return 3
    print(goal)
    return 0


class held:
    """An exclusive lock around a mutation's whole read-modify-write.

    A unique temp file fixes CORRUPTION and the exit-1-with-the-node-present lie. It
    does not fix the lost update: two processes read the same graph, both append, and
    the second write drops the first node while both exit 0. Measured with four
    concurrent `add`s — 40001 nodes where 40004 had been added.

    That is not a theoretical concurrency: this programme is explicitly built for
    several agents walking one graph, so the queue has to survive two of them arriving
    at once. `flock` releases when the process dies, which is why it is preferred over a
    lock FILE somebody has to clean up after a crash.

    A missing or failed lock refuses before reading or writing the graph. An atomic
    replacement alone cannot prevent concurrent writers from losing an update.
    Read-only verbs remain available where this platform has no `fcntl` support.
    """

    def __init__(self, path):
        self.path = os.path.realpath(path)
        self.fh = None

    def __enter__(self):
        try:
            import fcntl
        except ImportError:
            die("graph mutation needs file locking on this platform: "
                "nothing was written: %s" % self.path)
        d = os.path.dirname(self.path) or "."
        try:
            self.fh = open(os.path.join(d, ".graph.lock"), "a+")
            fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX)
        except OSError as e:
            if self.fh:
                self.fh.close()
                self.fh = None
            die("could not take the graph lock (%s): nothing was written" % e)
        return self

    def __exit__(self, *exc):
        if self.fh:
            self.fh.close()
        return False


def revise(graph, verb, node, why, precondition=None, waiting_on=None):
    """Append the revision. Both verbs call it; neither may skip it.

    `park` demanded a reason from the start and `add` demanded nothing, so half the
    graph's revision surface was silent — and a graph that changed for reasons nobody
    recorded can always explain its own completion by appealing to a plan that existed
    only at the end.

    `precondition` (FIX-PF-02.01) records the tree the mutation was made against — the
    proven HEAD for a `close` — so a revision carries a VERSION, not only a verb and a
    reason. A brief/REQ/interface change that moves this tree is then visibly a
    different precondition, which is what invalidates a proof taken before it.
    """
    entry = {"verb": verb, "node": node, "why": why}
    if precondition:
        entry["precondition"] = precondition
    if waiting_on is not None:
        entry["waiting_on"] = waiting_on
    graph.setdefault("revisions", []).append(entry)


def guard(graph, path):
    """Refuse a mutation on a graph that was already invalid, and SAY it was already.

    Without this a caller adding a well-formed node to a broken graph reads the
    breakage as their own — and goes looking in the one place the fault is not.
    """
    bad = violations(graph)
    if bad:
        die("%s was ALREADY invalid before this mutation: nothing was written. Fix "
            "these first:\n  %s" % (path, "\n  ".join(bad)))


def cmd_wait(graph, args):
    """Record or resolve a graph-local wait; never run a watcher locator."""
    guard(graph, args.graph)
    why = args.why.strip()
    if not why or any(c in why for c in "\r\n"):
        die("wait/resume needs a nonblank single-line --why: nothing was written")
    node = next((n for n in graph['nodes'] if n['id'] == args.node), None)
    if node is None:
        die("no node %s: nothing was written" % args.node)
    if node.get('claim') is not None:
        die("node has a recorded execution claim: release it first; nothing was written")
    if args.verb == 'wait':
        if node['status'] not in ('pending', 'blocked'):
            die("only pending or blocked nodes can wait: nothing was written")
        import uuid
        record = {'id': uuid.uuid4().hex, 'kind': args.kind, 'watcher': args.watcher}
        bad = wait_errors(record)
        if bad:
            die('; '.join(bad) + ': nothing was written')
        node['status'] = 'waiting'
        node['waiting_on'] = record
    else:
        if node['status'] != 'waiting':
            die("node is not waiting: nothing was written")
        record = node['waiting_on']
        if args.wait_id != record['id']:
            die("stale wait identity: nothing was written")
        node.pop('waiting_on')
        node['status'] = 'pending'
    revise(graph, args.verb, args.node, why, waiting_on=record)
    bad = violations(graph)
    if bad:
        die('wait transition would break the graph: nothing was written: ' + '; '.join(bad))
    save(args.graph, graph)
    print('%s %s: %s' % (args.node, args.verb, record['id']))
    return 0


def cmd_park(graph, args):
    """Park one node, carrying the reason — REQ-012.

    Parking is not a soft delete. The reason is the artifact: a node parked without one
    is indistinguishable next week from work that was quietly dropped, which is the
    exact failure parking exists instead of.
    """
    guard(graph, args.graph)
    reason = (args.reason or "").strip()
    if any(c in reason for c in "\n\r"):
        die("--reason contains a line break, and a reason is read back beside the node "
            "it explains: nothing was written")
    if not reason:
        die("`park` needs a --reason with something in it. The flag being present is "
            "not a reason being given, and an empty one parks the node while recording "
            "nothing about why: which is the shape parking exists to prevent")

    node = next((n for n in graph.get("nodes") or [] if n.get("id") == args.node), None)
    if node is None:
        die("no node %s in this graph: nothing was written" % args.node)
    if node.get("status") == "done":
        die("%s is done: parking it would overwrite a closed result and its evidence. "
            "If the close was wrong, say so in a verdict rather than here" % args.node)
    if node.get("status") == "parked":
        die("%s is already parked, and the reason recorded is: %r. A second park would "
            "replace it, and the first reason is the one somebody wrote at the time"
            % (args.node, node.get("parked_reason")))

    node["status"] = "parked"
    node["parked_reason"] = reason
    revise(graph, "park", args.node, reason, waiting_on=node.pop('waiting_on', None))
    bad = violations(graph)
    if bad:
        die("parking %s would break the graph: nothing was written:\n  %s"
            % (args.node, "\n  ".join(bad)))
    save(args.graph, graph)
    print("%s parked: %s" % (args.node, reason))
    return 0


def cmd_wave(graph, args):
    """Move one node to another wave, carrying the reason — wave mode's re-cut.

    The re-cut after every wave is a plan revision, and a revision nobody recorded is
    the dynamic graph `references/planning.md` refuses. So the move is a verb: it
    writes the `revisions` entry, and it refuses a move that would leave an earlier
    wave waiting on a later one (`references/waves.md`).
    """
    guard(graph, args.graph)
    why = (args.why or "").strip()
    if not why:
        die("`wave` needs a --why with something in it: a re-cut nobody gave a reason for "
            "is the quiet edit the revision log exists to refuse; nothing was written")
    if any(c in why for c in "\n\r"):
        die("--why contains a line break: nothing was written")
    if not _is_wave(args.to):
        die("--to %r is not a wave: waves are integers from 1. Nothing was written"
            % args.to)
    node = next((n for n in graph.get("nodes") or [] if n.get("id") == args.node), None)
    if node is None:
        die("no node %s in this graph: nothing was written" % args.node)
    if node.get("status") == "done":
        die("%s is done, in wave %s: moving it would rewrite which pass closed it. "
            "Nothing was written" % (args.node, node.get("wave")))
    if node.get("wave") == args.to:
        die("%s is already in wave %d: nothing was written" % (args.node, args.to))

    before = node.get("wave")
    node["wave"] = args.to
    revise(graph, "wave", args.node, why)
    bad = violations(graph)
    if bad:
        die("moving %s to wave %d would break the graph: nothing was written:\n  %s"
            % (args.node, args.to, "\n  ".join(bad)))
    save(args.graph, graph)
    print("%s: wave %s → %d: %s" % (args.node, before if before is not None else "none",
                                     args.to, why))
    return 0


def next_id(known):
    """The next id, from the MAXIMUM rather than from the count.

    Ids stop being contiguous the first time anything is renumbered or imported, and
    from that moment counting hands out one that already exists — the duplicate
    `validate` reports as a graph nobody can cite.
    """
    used = [int(i[2:]) for i in known if i and i.startswith(NODE_ID) and i[2:].isdigit()]
    return "N-%03d" % ((max(used) + 1) if used else 1)


def cmd_add(graph, args):
    """Add a node mid-flight — the dynamic backlog, REQ-011.

    Everything is checked BEFORE the append, so a refusal leaves the file untouched and
    the caller can retry without first working out what the failed attempt did.
    """
    guard(graph, args.graph)
    title = (args.title or "").strip()
    serves = (args.serves or "").strip()
    if not title:
        die("`add` needs a --title with something in it")
    if not serves:
        die("`add` needs --serves: the REQ or goal clause this node exists for. A node "
            "that serves nothing is not a node to add: it is REQ-012's park case, and "
            "adding it hides the decision that ought to be recorded")
    declared = set(graph.get("requirements") or []) | set(graph.get("goal_clauses") or [])
    if declared and serves not in declared:
        die("--serves %r is neither a declared requirement nor a declared goal clause. The "
            "REQ table is frozen at stage 0: adding to it is free and the BRIEF does it, "
            "not a node. Amend the brief and the graph's `requirements`, or serve one of: "
            "%s. Nothing was written" % (serves, ", ".join(sorted(declared)[:6])))

    if args.owner not in ROLES:
        near = [r for r in sorted(ROLES) if r[:4] == (args.owner or "")[:4]]
        die("owner %r is not a role this pipeline ships%s: nothing was written"
            % (args.owner, (": did you mean %s?" % near[0]) if near else ""))

    check = (args.check or "").strip()
    if not check:
        die("`add` needs a --check with something in it: the command that closes this node, "
            "or the judge where no command can decide it. A node that cannot say how it "
            "will be closed leaves the verifier inventing a check or running everything: "
            "B-080, and `agents/verifier.md` forbids both. Nothing was written")

    for name, val in (("--title", title), ("--serves", serves), ("--check", check)):
        if any(c in val for c in "\n\r"):
            die("%s contains a line break. `next` prints one row per node and the loop "
                "reads those rows, so a break here forges a row for a node that does not "
                "exist: nothing was written" % name)

    nodes = graph.setdefault("nodes", [])
    known = {n.get("id") for n in nodes}
    # Dedupe rather than refuse: `argparse action="append"` makes a repeat trivially easy
    # to type, the intent is unambiguous, and the schema calls the list unique — so the
    # repair is exact. A hand-written graph with the same repeat is caught by `violations`.
    why = (args.why or "").strip()
    if not why:
        die("`add` needs a --why with something in it: a node appearing mid-run is a "
            "revision of the plan, and a revision nobody recorded a reason for is how a "
            "run explains its own completion by a plan that existed only at the end")
    if any(c in why for c in "\n\r"):
        die("--why contains a line break: nothing was written")

    # `dict.fromkeys` for the dependency, and the payloads must survive the same
    # deduplication or they stop pairing by index.
    raw_blocked = args.blocked_by or []
    raw_carries = args.carries or []
    if len(raw_blocked) != len(raw_carries):
        die("--blocked-by was given %d time(s) and --carries %d. Each dependency names "
            "what it hands over, and they pair in the order written: an edge carrying no "
            "named artifact is chronology drawn as architecture. Nothing was written"
            % (len(raw_blocked), len(raw_carries)))
    pairs, seen_b = [], set()
    for b, c in zip(raw_blocked, raw_carries):
        if b in seen_b:
            continue
        seen_b.add(b)
        if not c.strip():
            die("--carries for %s is blank. A payload nobody named is the fake edge with a "
                "field around it: nothing was written" % b)
        pairs.append((b, c.strip()))
    blocked = [b for b, _ in pairs]
    for b in blocked:
        if b not in known:
            die("--blocked-by names %s, which is not in this graph: nothing was written" % b)

    nid = args.id or next_id(known)
    if not ID_SHAPE.match(nid):
        die("--id %r is not a node id; the shape is N-001 and the schema enforces it" % nid)
    if nid in known:
        die("node id %s already exists: nothing was written. Omit --id and one is "
            "allocated from the highest in use" % nid)

    new = {"id": nid, "title": title, "owner": args.owner, "status": "pending",
           "blocked_by": blocked, "serves": serves, "check": check, "evidence": None}
    touches = list(dict.fromkeys(t.strip() for t in (args.touches or []) if t.strip()))
    if touches:
        new["touches"] = touches
    nodes.append(new)
    # The edge lands WITH the node. Writing `blocked_by` and leaving `edges` for later is
    # what made every mid-run node a fake edge by construction.
    edges = graph.setdefault("edges", [])
    for b, payload in pairs:
        edges.append({"from": b, "to": nid, "payload": payload})
    revise(graph, "add", nid, why)
    bad = violations(graph)
    if bad:
        # Belt over the braces: every shape enumerated above is checked before this
        # point, so this fires only on one that was NOT enumerated — and the right
        # answer to an unenumerated shape is to refuse rather than to write and hope.
        die("adding %s would break the graph: nothing was written:\n  %s"
            % (nid, "\n  ".join(bad)))
    save(args.graph, graph)
    print("%s added: %s" % (nid, title))
    return 0


def cmd_coverage(graph, args):
    """The coverage relation, computed rather than walked by hand.

    `references/acceptance.md` defines the path a requirement takes — decision, spec
    section, contract and its failure behaviour, task, change, executed test, surface —
    and until this verb existed an agent walked it one REQ at a time from a checklist,
    which is the pipeline's own definition of a rule that should have been a mechanism.

    **Three of the four directions are here. The fourth is not, and this says so.**
    An evidence row that closes no requirement lives in `docs/evidence/verification.md`,
    which this script does not read; a report silent about that reads as the whole
    relation and is the more dangerous half.
    """
    if violations(graph):
        die("graph does not validate: run `validate` first", 1)
    nodes = graph.get("nodes") or []
    reqs = list(graph.get("requirements") or []) + list(graph.get("goal_clauses") or [])
    by_req = {r: [] for r in reqs}
    for n in nodes:
        by_req.setdefault(n.get("serves"), []).append(n)

    bad = []
    for r in reqs:
        served = by_req.get(r) or []
        if not served:
            bad.append(f"{r}: no node serves it")
            continue
        live = [n for n in served if n.get("status") != "parked"]
        marks = " ".join(f"{n['id']}({n.get('status')})" for n in served)
        if not live:
            bad.append(f"{r}: every node serving it is parked; {marks}. Covered on paper "
                       "and by nothing that will run")
        else:
            print(f"{r}  {marks}")

    for line in bad:
        print(line, file=sys.stderr)
    print("not read here: whether an evidence row in docs/evidence/verification.md closes "
          "no requirement; that is the fourth direction of this relation and it lives in "
          "the ledger, not the graph", file=sys.stderr)
    return 1 if bad else 0


def cmd_producer(graph, args):
    """What produced this proof — B-086.

    Every artifact this pipeline writes records what was done, what proved it, and whether
    a person looked. None recorded what PRODUCED it, so two runs six months apart under
    different generations of this doctrine leave indistinguishable coverage tables, and a
    defect traced to a doctrine change cannot be scoped to the runs that carried it.

    **Every field prints, and one that cannot be resolved says why.** An omitted field is
    indistinguishable from a field that was checked and found empty — the same rule the
    gate disclosures live by. The reason is what tells an operator whether the value is
    wirable or genuinely absent here.

    Four values the harness owns are read from the environment, because a script cannot
    know its own model or trace id. The names are a contract a project wires once; unset,
    each says so rather than guessing. `model` is deliberately not inferred: naming a
    vendor id anywhere in a shipped skill is forbidden, and inferring the wrong one is
    worse than saying nothing.
    """
    import hashlib

    def env(var):
        v = os.environ.get(var, "").strip()
        return v or f"unavailable: {var} is not set by this harness"

    def skill_version():
        # `plugin.json` sits two levels above the bundle in a plugin install and does not
        # exist at all in a plain-skill install — so this resolves on one channel and
        # honestly does not on the others.
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        man = os.path.join(os.path.dirname(os.path.dirname(here)),
                           ".claude-plugin", "plugin.json")
        if not os.path.isfile(man):
            return ("unavailable: no plugin manifest above this bundle; the skill is "
                    "installed as a plain directory, which carries no version of its own")
        try:
            with open(man, encoding="utf-8") as fh:
                v = json.load(fh).get("version")
            return f"task-pipeline@{v}" if v else "unavailable: the manifest states no version"
        except (OSError, ValueError) as e:
            return f"unavailable: the plugin manifest is unreadable; {e}"

    def config_digest():
        for name in ("pipeline.json", os.path.join(".task-pipeline", "pipeline.json")):
            if os.path.isfile(name):
                with open(name, "rb") as fh:
                    return "sha256:" + hashlib.sha256(fh.read()).hexdigest()[:16]
        return ("unavailable: no pipeline.json in this directory; the run's stage and gate "
                "configuration cannot be fingerprinted")

    def commit():
        import subprocess
        try:
            r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
        except OSError as e:
            return f"unavailable: git is not runnable here; {e}"
        out = r.stdout.strip()
        if r.returncode or not out:
            return "unavailable: not inside a git checkout, so no commit identifies the tree"
        return out

    for key, val in (("actor", env("TASK_PIPELINE_ACTOR")),
                     ("model", env("TASK_PIPELINE_MODEL")),
                     ("runtime", env("TASK_PIPELINE_RUNTIME")),
                     ("skill", skill_version()),
                     ("config", config_digest()),
                     ("commit", commit()),
                     ("trace", env("TASK_PIPELINE_TRACE"))):
        print(f"{key}: {val}")
    return 0


def cmd_doctrine(graph, args):
    """Which doctrine this run actually read — B-061.

    The bundle is 61 reference files. A run reads some subset and nothing recorded which,
    so **a skipped file and a read one were indistinguishable** — the class every guard in
    this repository exists to catch, left standing over the doctrine itself.

    `read:` lines are written by a hook rather than by the agent, for the same reason `gate:`
    is: a claim about what somebody read, written by the party the claim is about, is not
    evidence.

    **And that is an intent, not a proof, so every line here is reported as UNATTESTED.**
    The ledger is `.task-pipeline/run.md` — the file the agent appends to at every stage —
    so nothing in it distinguishes a hook-written line from one an agent typed. The doctrine
    said *hook-written, never agent-written*, which is a provenance claim this script cannot
    check and no format here carries; B-014's class, committed by the mechanism built to
    close it. Until the ledger can attest a writer, the honest output is the count plus the
    word: read as *this is what the ledger says, and the ledger cannot say who wrote it*.

    **The one rule that matters here: no `read:` lines means UNMEASURED, never «read
    nothing».** Zero would be the reassuring answer to a question nobody asked, and this
    verb exists because that shape had gone unnoticed for a whole bundle.

    It reports and never scores. There is no per-file floor in this pipeline, and inventing
    one here would be a doctrine decision smuggled in as a measurement — stage 0's
    mandatory items are the floor that exists, and they are not per-file.
    """
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    refs_dir = os.path.join(here, "references")
    if not os.path.isdir(refs_dir):
        die("no references/ beside this script: cannot say what the bundle holds", 2)
    refs = sorted(f for f in os.listdir(refs_dir) if f.endswith(".md"))

    ledger = args.ledger
    if not os.path.isfile(ledger):
        print(f"doctrine: unmeasured; no run ledger at {ledger}")
        print(f"          the bundle holds {len(refs)} reference files; nothing records "
              "which of them this run opened")
        return 0

    read = set()
    with open(ledger, encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("read:"):
                continue
            val = line.split(":", 1)[1].strip().split(" ")[0]
            read.add(os.path.basename(val))
    read &= set(refs)

    if not read:
        # The whole point. An empty set here has two causes with opposite meanings and the
        # ledger cannot tell them apart, so this says so instead of printing 0.
        print("doctrine: unmeasured; the ledger carries no `read:` lines")
        print("          Either the hook that writes them is not installed (see "
              "templates/hooks.example.json) or this run opened no doctrine at all. Those "
              "are opposite facts and nothing here can separate them, so neither is claimed.")
        print(f"          the bundle holds {len(refs)} reference files")
        return 0

    unread = [r for r in refs if r not in read]
    print(f"doctrine: {len(read)} of {len(refs)} reference files read; unattested")
    print("          unattested: the ledger is the file the agent appends to at every stage, "
          "so nothing in it proves the hook wrote these lines rather than an agent. The "
          "count is what the ledger says; who wrote it is not recorded.")
    print("          a disclosure: no floor, no direction, never a target. A run that needs "
          "four files and reads four is not worse than one that reads thirty.")
    for r in unread:
        print(f"          unread: {r}")
    return 0


def cmd_certify(graph, args):
    """Require three independent tier reports, then emit the verdict `close` consumes.

    This is a gate in FRONT of `close`, not a replacement for it. `close`'s contract
    is unchanged and its seven keys are still the only thing that moves the graph —
    what changed is that the verdict is now assembled from three readings at
    different distances instead of written from one.

    **The round is recorded whether it passes or fails.** A failing round that
    wrote nothing would erase the only evidence that a node is churning, which is
    the number the ceiling below reads. The node stays `pending` on a failure; the
    round count is the trail.

    **The ceiling stops** (`references/loop-guard.md`, since 1.98.0). A round that fails
    with the node's failing rounds at the ceiling parks the node with the evidence as its
    reason (exit 7): the run records a blocker row and moves on. It used to measure
    only, and a measured loop is still a loop.

    **No re-run on unchanged input.** A round of the same kind on the same tree as the
    round before it is refused before anything is written: a tier's answer about a tree
    it already read is the answer it gave.
    """
    guard(graph, args.graph)

    nid = args.node
    by_id = {n.get("id"): n for n in graph.get("nodes") or []}
    node = by_id.get(nid)
    if node is None:
        die("no node %s in this graph: nothing was written" % nid)
    if node.get("status") == "waiting":
        die("node is waiting: resolve its recorded wait before certification/close; nothing was written")
    if node.get("status") in TERMINAL:
        if (node.get("certification") or {}).get("stuck"):
            die("%s is STUCK (verify-behind) and parked: another pass does not unstick it: "
                "%s. Nothing was written." % (nid, STUCK_WAY))
        die("%s is already %s: certifying it again would overwrite the record of the "
            "close that already happened" % (nid, node.get("status")))
    open_blockers = [b for b in node.get("blocked_by") or []
                     if by_id.get(b, {}).get("status") != "done"]
    if open_blockers:
        die("%s waits on %s, which %s not closed: certifying work that could not have "
            "run certifies nothing" % (nid, ", ".join(open_blockers),
                                       "is" if len(open_blockers) == 1 else "are"))

    reports, bad = {}, []
    for path in args.tier:
        try:
            with open(path, encoding="utf-8") as fh:
                t = json.load(fh)
        except OSError as e:
            die("cannot read the tier report at %s: %s" % (path, e), 2)
        except ValueError as e:
            die("%s: not readable as JSON; %s" % (path, e))
        v = tier_violations(t)
        if v:
            bad += ["%s: %s" % (os.path.basename(path), line) for line in v]
            continue
        # Reviewer EXPOSURE, stated honestly (FIX-PF-03.02): a report may say
        # what the reviewer actually saw. A syntax lint is not a blind review,
        # and recording one as a tier is the fake this refuses by name.
        exposure = str(t.get("exposure", "")).strip().lower()
        if exposure and re.search(r"\b(lint|syntax[- ]only|grep[- ]only|regex[- ]only)\b", exposure):
            bad.append("%s: exposure is %r; a syntax lint is not a blind review, and a "
                       "tier cannot be certified on one" % (os.path.basename(path), exposure))
            continue
        if t["node"] != nid:
            bad.append("%s: reports on %s while this certification is for %s; a report "
                       "about another node is not evidence about this one"
                       % (os.path.basename(path), t["node"], nid))
            continue
        if t["tier"] in reports:
            bad.append("%s: a second `%s` report; the three tiers are three distances, "
                       "and two readings at one distance leave another unread"
                       % (os.path.basename(path), t["tier"]))
            continue
        reports[t["tier"]] = t
    if bad:
        die("the tier reports are malformed: nothing was written:\n  " + "\n  ".join(bad))

    missing = [x for x in TIERS if x not in reports]
    if node.get("risk") in ONE_TIER_RISK:
        if len(missing) == len(TIERS):
            die("certification of an %s node needs one blind tier report (unit, seam or "
                "product); none was given" % node.get("risk"))
    elif missing:
        die("certification is missing the %s report(s): all three are required, because "
            "the level nobody read is the level the defect survives at (an R1 node "
            "certifies with one)" % ", ".join("`%s`" % m for m in missing))
    sclass = node.get("surface_class")
    if sclass in VISUAL_REQUIRED and VISUAL_TIER not in reports:
        die("certification is missing the `%s` report: %s is a %s surface, and on one the "
            "pixels are part of the requirement: none of unit, seam or product opens the "
            "contact sheet, so without the fourth reading nobody looked at what a user sees "
            "(references/certification.md → *The fourth reading*)" % (VISUAL_TIER, nid, sclass))
    asurf = node.get("agent_surface")
    if asurf in AGENT_REQUIRED and AGENT_TIER not in reports:
        die("certification is missing the `%s` report: %s is a %s agent surface, and on one "
            "the call an agent makes is part of the requirement. None of unit, seam, product "
            "or visual runs the proving call or the contract tests, so without this reading "
            "nobody called the product the way an agent will (references/certification.md "
            "→ *The agent reading*)" % (AGENT_TIER, nid, asurf))
    # The tiers THIS round read, in a stable order: the three always, `visual` and
    # `agent` when given.
    tiers = [x for x in ALL_TIERS if x in reports]

    # The stamp, read here and never accepted from a report — same law as `close`.
    import subprocess
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
        head = r.stdout.strip() if r.returncode == 0 else ""
    except OSError:
        head = ""

    prior = node.get("certification") or {}
    try:
        _t = subprocess.run(["git", "rev-parse", "HEAD^{tree}"], capture_output=True, text=True)
        tree = _t.stdout.strip() if _t.returncode == 0 else ""
    except OSError:
        tree = ""
    prior_kinds = list(prior.get("kinds") or [])
    behind = verify_policy(graph) == VERIFY_BEHIND
    dirty = []
    if behind and tree:
        own = [args.graph] + list(args.tier or []) + ([args.verdict_out] if args.verdict_out else [])
        own = [os.path.realpath(x) for x in own]
        gdir = os.path.realpath(os.path.dirname(args.graph) or ".")
        try:
            _top = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                                  capture_output=True, text=True).stdout.strip()
        except OSError:
            _top = ""
        if _top and gdir != os.path.realpath(_top):
            own.append(gdir)
        dirty = dirty_tracked(own)
        if dirty:
            tree = ""  # recorded as unknown below: it pairs with no other pass
    family = family_slug(args.family)
    prior_families = list(prior.get("families") or [])
    if behind:
        if prior.get("stuck"):
            die("%s is STUCK (verify-behind): %d passes without %d clean in a row. Another "
                "pass does not unstick it: %s. Nothing was written."
                % (nid, len(prior.get("clean") or []), CLEAN_STREAK, STUCK_WAY))
        if not FAMILY.match(family):
            die("this graph runs verify-behind: name the model family that read this pass "
                "with `--family` (a slug such as `anthropic`, `google`, `moonshot`), because "
                "consecutive passes alternate families. Nothing was written.")
        if prior_families and family_slug(prior_families[-1]) == family:
            die("%s: pass %d was read by the `%s` family too: consecutive passes alternate "
                "model families, so a second pass is a second opinion and not the first "
                "repeated (references/certification.md → *Verify-behind*). Nothing was written."
                % (nid, int(prior.get("round") or 0), family))
        owed_rows = unrecorded_on(prior, tree)
        ahead_ref = (args.ahead or "").strip()
        if owed_rows and not ahead_ref:
            die("%s: pass(es) %s found something on this same tree, so nothing was fixed: "
                "record the findings ahead as a row with their evidence and name it "
                "(`--ahead <row>`), or commit the fix first (references/certification.md → "
                "*Verify-behind*). Nothing was written."
                % (nid, ", ".join(str(p) for p in owed_rows)))
    # Under verify-behind a pass by another family on the same tree is a new reading, and
    # the second of the two clean passes is exactly that; the refusal below keeps its
    # meaning for a pass the SAME family would repeat.
    if (tree and prior.get("tree") == tree and not behind
            and (prior_kinds[-1] if prior_kinds else "blind") == args.kind):
        die("%s: round %d already read tree %s as a %s round: re-running a tier on "
            "unchanged input repeats its answer. Change the code, run the other kind of round, "
            "or record a blocker (references/loop-guard.md). Nothing was written."
            % (nid, int(prior.get("round") or 0), tree[:12], args.kind))
    round_no = int(prior.get("round") or 0) + 1
    tiers_now = {x: reports[x]["verdict"] for x in tiers}
    history = list(prior.get("history") or []) + [tiers_now]
    kinds = list(prior.get("kinds") or ["blind"] * (round_no - 1)) + [args.kind]
    node["certification"] = {
        "round": round_no,
        "tiers": tiers_now,
        "at": head or "unavailable: not inside a git checkout",
        "history": history,
        "kinds": kinds,
    }
    if tree:
        node["certification"]["tree"] = tree

    failed = [x for x in tiers if tiers_now[x] == "fail"]
    if behind:
        findings_now = [f for x in tiers for f in reports[x]["findings"]]
        cert = node["certification"]
        cert["families"] = prior_families + [family]
        cert["clean"] = list(prior.get("clean") or []) + [not failed and not findings_now]
        cert["trees"] = list(prior.get("trees") or []) + [tree or UNKNOWN_TREE]
        cert["ahead"] = list(prior.get("ahead") or []) + (
            [{"passes": owed_rows, "ref": ahead_ref}] if owed_rows else [])
        if not cert["ahead"]:
            del cert["ahead"]
        streak = clean_streak(cert)
        print("%s: pass %d of at least %d (family %s): %s; clean streak %d of %d on this tree"
              % (nid, len(cert["clean"]), MIN_PASSES, family,
                 "clean" if cert["clean"][-1] else
                 "%d finding(s)" % len(findings_now) if findings_now else "failed",
                 streak, CLEAN_STREAK), file=sys.stderr)
        if dirty:
            print("  uncommitted changes to tracked files (%s): HEAD's tree is not what this "
                  "pass read, so it is recorded on an unknown tree and pairs with no other; "
                  "commit first" % ", ".join(dirty[:5]), file=sys.stderr)
        elif not tree:
            print("  no git tree here: this pass is recorded on an unknown tree and pairs "
                  "with no other, so two clean in a row need a checkout", file=sys.stderr)
        for x in tiers:
            for f in reports[x]["findings"]:
                print("  finding [%s] %s: %s: fix it before the next pass, or record it "
                      "ahead as a row with this evidence (`graph.py add`, the backlog)"
                      % (x, f.get("where"), f.get("what")), file=sys.stderr)
        passes = len(cert["clean"])
        if (behind_shortfall(node) and passes >= MAX_PASSES
                and not clean_pair_in(cert, MAX_PASSES)):
            cert["stuck"] = True
            reason = ("stuck (verify-behind): %d passes without %d clean in a row; families %s; "
                      "never done. Blocker row owed on the board"
                      % (passes, CLEAN_STREAK, ", ".join(cert["families"])))
            node["status"] = "parked"
            node["parked_reason"] = reason
            revise(graph, "park", nid, reason)
            save(args.graph, graph)
            print("\n%s is STUCK: %d passes without %d clean in a row. Parked, never done; "
                  "record a blocker row with the findings and move on (exit 7)."
                  % (nid, passes, CLEAN_STREAK), file=sys.stderr)
            return 7

    # Churn, measured. A tier that has failed in every round so far is the one the
    # operator needs named; counting it here is what makes the loop visible.
    churning = [x for x in tiers
                if len(history) >= 2 and all(h.get(x) == "fail" for h in history)]
    failed_rounds = sum(1 for h in history if any(v == "fail" for v in h.values()))
    stop = bool(failed) and failed_rounds >= args.ceiling and not behind
    if stop:
        first = next((f for x in failed for f in reports[x]["findings"]
                      if f.get("severity") == "breaks"), {})
        reason = ("certification ceiling: %d failing round(s), ceiling %d; failing tier(s) %s; "
                  "%s; first break %s: %s; check: %s. Blocker row owed on the board"
                  % (failed_rounds, args.ceiling, ", ".join(failed),
                     ("stuck on " + ", ".join(churning)) if churning else "churn across levels",
                     first.get("where", "?"), first.get("what", "?"), first.get("check", "?")))
        reason = " ".join(reason.split())
        node["status"] = "parked"
        node["parked_reason"] = reason
        revise(graph, "park", nid, reason)

    save(args.graph, graph)

    if failed:
        print("%s: certification round %d FAILED at %s"
              % (nid, round_no, ", ".join("`%s`" % f for f in failed)), file=sys.stderr)
        for tier in failed:
            for f in reports[tier]["findings"]:
                if f.get("severity") != "breaks":
                    continue
                print("  [%s] %s: %s" % (tier, f["where"], f["what"]), file=sys.stderr)
                print("      fix:   %s" % f.get("fix", "(not stated)"), file=sys.stderr)
                print("      check: %s" % f["check"], file=sys.stderr)
        if stop:
            print("\n%s has failed %d round(s), at the ceiling of %d. STOPPED: the node is "
                  "parked with this evidence as its reason; record a blocker row and move on."
                  % (nid, failed_rounds, args.ceiling), file=sys.stderr)
            if churning:
                print("The same tier has failed every round: %s. That is not a fix "
                      "away: the level itself is being misread, or the node is the "
                      "wrong shape. references/loop-guard.md."
                      % ", ".join("`%s`" % c for c in churning), file=sys.stderr)
            else:
                print("No single tier is failing every round, so this is churn across "
                      "levels rather than one stuck level.", file=sys.stderr)
        if stop:
            return 7
        print("\nThe node stays open. Round %d is recorded on it." % round_no,
              file=sys.stderr)
        return 1

    # Passed at all three. Assemble the canonical verdict.
    #
    # The mapping is deliberate and uses no field for something it does not mean:
    #   confirms      -> done          (asked for, and now true)
    #   not_examined  -> not_verified  (present, and no check touched it)
    #   risk findings -> blockers      (found, judged survivable, and named, which is
    #                                   exactly what `can_continue_around: true` says)
    verdict = {
        "node": nid,
        "done": [c for x in tiers for c in reports[x]["confirms"]],
        "not_done": [],
        "not_verified": ["%s: %s" % (x, n)
                         for x in tiers for n in reports[x]["not_examined"]],
        "blockers": [
            {"what": "%s (%s, found by the `%s` tier)" % (f["what"], f["where"], x),
             "blocks": [], "can_continue_around": True}
            for x in tiers for f in reports[x]["findings"]
            if f.get("severity") == "risk"
        ],
        "replan": {"possible": True, "add": [], "park": [],
                   "why": "certified at all %d tiers in round %d" % (len(tiers), round_no)},
        "evidence": ["%s: %s" % (x, e) for x in tiers for e in reports[x]["evidence"]],
    }
    # Proof identity (FIX-PF-02.01): the certification tested THIS tree, so it
    # records the commit it tested into the verdict it hands `close`. Without it
    # `close` — which now demands proof inside a checkout — would refuse the
    # verdict certify just assembled. Read from git here, never from a report.
    import subprocess as _sp
    try:
        _h = _sp.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
        _head = _h.stdout.strip() if _h.returncode == 0 else ""
        _tr = _sp.run(["git", "rev-parse", "HEAD^{tree}"], capture_output=True, text=True)
        _tree = _tr.stdout.strip() if _tr.returncode == 0 else ""
    except OSError:
        _head, _tree = "", ""
    if _head:
        verdict["tested"] = {"head": _head}
        if _tree:
            verdict["tested"]["tree"] = _tree
    # Checked against the same gate `close` will apply, HERE, so a certification
    # cannot hand the run a verdict its own consumer refuses.
    broken = verdict_violations(verdict)
    if broken:
        die("every tier passed and the assembled verdict is still malformed: this "
            "is a defect in `certify`, not in the reports:\n  " + "\n  ".join(broken))

    out = args.verdict_out or os.path.join(os.path.dirname(args.graph) or ".",
                                          "verdict-%s.json" % nid)
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(verdict, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, out)
    print("%s: certified at %s in round %d" % (nid, ", ".join(tiers), round_no))
    owed, _adv = owed_rounds(node)
    short = node_shortfall(graph, node)
    if behind:
        if short:
            print("pass %d: %s; not closable yet. The next pass is read by another model "
                  "family (references/certification.md → *Verify-behind*)." % (round_no, short))
            print("verdict written to %s" % out)
            return 0
        print("%d passes, %d clean in a row on this tree: closable (verify-behind)."
              % (round_no, clean_streak(node["certification"])))
        print("verdict written to %s: close it with:" % out)
        print("  graph.py close --verdict %s" % out)
        return 0
    if short:
        print("round %d: %s; not closable yet. The next round reads the node's whole diff at "
              "the new HEAD (references/certification.md → *Rounds owed by risk class*)."
              % (round_no, short))
        print("verdict written to %s" % out)
        return 0
    if owed:
        print("%d of %d owed passing rounds: closable." % (len(passing_rounds(node["certification"])), owed))
    print("verdict written to %s: close it with:" % out)
    print("  graph.py close --verdict %s" % out)
    return 0


def cmd_close(graph, args):
    """Consume a verdict, close one node, and re-plan — T-5, REQ-007.

    The verdict is the one artifact in this design a human does not read before it acts, so
    its shape is checked rather than trusted. `verdict_violations()` had no CLI verb until
    now: the gate this module's docstring calls *the thing `close` consumes* was reachable
    only from the test suite, while `agents/verifier.md` told an agent to run this command.

    **`close` stamps the commit; the verifier never supplies it.** Evidence is prose, and a
    verdict written after the tree moved is evidence about a different tree. An agent cannot
    claim the wrong commit if it is never the one naming it. Outside a checkout the stamp
    says `unavailable` and why — canon 9a.

    **A stop closes the node and refuses the NEXT step.** `replan.possible: false` means the
    run cannot continue around what it found, not that the work just verified did not
    happen. Exiting 0 there would let the loop carry on past a stop; discarding the close
    would throw away a verdict somebody earned.
    """
    guard(graph, args.graph)
    try:
        with open(args.verdict, encoding="utf-8") as fh:
            v = json.load(fh)
    except OSError as e:
        die("cannot read the verdict at %s: %s" % (args.verdict, e), 2)
    except ValueError as e:
        die("%s: not readable as JSON; %s" % (args.verdict, e))

    bad = verdict_violations(v)
    if bad:
        die("the verdict is malformed: nothing was written:\n  " + "\n  ".join(bad))

    nid = v["node"]
    by_id = {n.get("id"): n for n in graph.get("nodes") or []}
    node = by_id.get(nid)
    if node is None:
        die("no node %s in this graph: nothing was written" % nid)
    if node.get("status") == "waiting":
        die("node is waiting: resolve its recorded wait before certification/close; nothing was written")
    if node.get("status") in TERMINAL:
        die("%s is already %s: a second close would overwrite the record of the first"
            % (nid, node.get("status")))
    open_blockers = [b for b in node.get("blocked_by") or []
                     if by_id.get(b, {}).get("status") != "done"]
    if open_blockers:
        die("%s waits on %s, which %s not closed: a verdict about work that could not have "
            "run is a verdict about nothing" % (nid, ", ".join(open_blockers),
                                                "is" if len(open_blockers) == 1 else "are"))

    # Proof identity (FIX-PF-02.01). The stamp is not "the current HEAD, whatever
    # it is" — that stamps a verdict earned at v1 onto a tree already at v2. The
    # verdict must DECLARE the commit and tree it tested, and close COMPARES that
    # to HEAD: an old proof against moved code is refused, never re-stamped.
    import subprocess

    def _git(*a):
        try:
            r = subprocess.run(["git", *a], capture_output=True, text=True)
            return r.stdout.strip() if r.returncode == 0 else ""
        except OSError:
            return ""

    head = _git("rev-parse", "HEAD")
    tree = _git("rev-parse", "HEAD^{tree}")
    tested = v.get("tested") or {}
    if head:
        # Inside a checkout: provenance must be PROVEN, not assumed.
        if not tested.get("head"):
            die("the verdict declares no `tested.head`: inside a checkout close must "
                "confirm the reviewer saw THIS tree; re-run the verifier and record the "
                "commit it tested. Nothing was written.")
        if tested["head"] != head:
            die("the verdict tested %s but HEAD is %s: the code moved under the proof. "
                "A verdict written before the tree changed is evidence about a different "
                "tree; re-verify at HEAD and issue a fresh verdict. Nothing was written."
                % (tested["head"][:12], head[:12]))
        if tested.get("tree") and tree and tested["tree"] != tree:
            die("the verdict tested tree %s but HEAD's tree is %s: the working tree moved "
                "under the proof even though the commit matches. Nothing was written."
                % (tested["tree"][:12], tree[:12]))
        stamp = "proven at " + head + ((" (tree " + tree + ")") if tree else "")
        node["proof"] = {"head": head, "tree": tree or "",
                         "graph_revision": str(len(graph.get("revisions") or []))}
        for k in ("base", "packet", "attempt"):
            if k in tested and isinstance(tested[k], str):
                node["proof"][k] = tested[k]
        if isinstance(tested.get("checks"), list):
            node["proof"]["checks"] = list(tested["checks"])
    else:
        stamp = "observed at unavailable: not inside a git checkout, so no commit " \
                "identifies the tree"
        node["proof"] = {"head": "unavailable"}

    # Completion gate (FIX-PF-03.01): a certification that RAN and FAILED cannot
    # be stepped around by a direct close with a hand-shaped verdict — the
    # enforcement lives here, in the store mutation, not only in a UI or a
    # preflight someone can skip. Where certify never ran, the verdict is the
    # verifier's judgement and close proceeds as before.
    cert = node.get("certification")
    exc = node.get("exception")
    # Rounds owed by risk class (`references/certification.md`). Enforced here, in the
    # mutation, for the reason the failing-tier gate below is: a hand-shaped verdict must
    # not step around it. An authorized exception (`waive`) stays the only way past.
    short = node_shortfall(graph, node)
    if verify_policy(graph) == VERIFY_BEHIND and (cert or {}).get("stuck"):
        die("%s is STUCK (verify-behind): never done, an authorized exception included: "
            "%s. Nothing was written." % (nid, STUCK_WAY))
    if short and not exc:
        die("%s is %s: %s; not closable yet. Run the next round with `graph.py certify`, "
            "or record an authorized exception with `waive`. Nothing was written."
            % (nid, "under verify-behind" if verify_policy(graph) == VERIFY_BEHIND
               else node.get("risk") or "a %s surface" % node.get("surface_class"), short))
    if cert:
        tiers = cert.get("tiers") or {}
        failing = sorted(k for k, val in tiers.items() if val != "pass")
        if failing and not exc:
            die("%s has a certification (round %s) with failing tier(s): %s; a direct "
                "close cannot step around a failed certification; fix the finding and "
                "re-certify, or record an AUTHORIZED EXCEPTION with `waive` (its own "
                "disposition, never a pass). Nothing was written."
                % (nid, cert.get("round"), ", ".join(failing)))
        if failing and exc:
            # The exception authorizes the close; the failure stays VISIBLE and
            # the node is never marked certified.
            stamp += "; closed under authorized exception by %s: %s (tier(s) %s still failing)" % (
                exc.get("by", "?"), exc.get("reason", "?"), ", ".join(failing))
        # Same-candidate check regardless of the exception: a certification of
        # ANOTHER commit is stale either way.
        cert_at = cert.get("at") or ""
        if head and cert_at and not str(cert_at).startswith("unavailable") and cert_at != head:
            die("%s was certified at %s but HEAD is %s: the certification is for a "
                "different candidate; re-certify at the current one. Nothing was written."
                % (nid, str(cert_at)[:12], head[:12]))
    if exc and not (cert and sorted(k for k, val in (cert.get("tiers") or {}).items()
                                    if val != "pass")):
        stamp += "; closed under authorized exception by %s: %s" % (
            exc.get("by", "?"), exc.get("reason", "?"))

    node["status"] = "done"
    node["evidence"] = list(v["evidence"]) + [stamp]

    rp = v["replan"]
    why = (rp.get("why") or "").strip()
    added, parked = [], []
    for spec in rp.get("add") or []:
        title = str(spec.get("title", "")).strip()
        owner = str(spec.get("owner", "implementer")).strip()
        serves = str(spec.get("serves", node.get("serves"))).strip()
        check = str(spec.get("check", "")).strip()
        if not title:
            die("replan.add carries an entry with no title: nothing was written")
        if not check:
            die("replan.add carries an entry with no check: nothing was written")
        if owner not in ROLES:
            die("replan.add names owner %r, which is not a role this pipeline ships" % owner)
        new_id = next_id({n.get("id") for n in graph["nodes"]})
        graph["nodes"].append({"id": new_id, "title": title, "owner": owner,
                               "status": "pending", "blocked_by": [], "serves": serves,
                               "check": check, "evidence": None})
        revise(graph, "add", new_id, why or ("re-planned by the verdict on " + nid))
        added.append(new_id)
    for pid in rp.get("park") or []:
        target = by_id.get(pid)
        if target is None:
            die("replan.park names %s, which is not in this graph: nothing was written" % pid)
        if target.get("status") in TERMINAL:
            continue
        if not why:
            die("replan.park names %s and the verdict gives no `why`: a park without a "
                "reason is indistinguishable from work quietly dropped" % pid)
        target["status"] = "parked"
        target["parked_reason"] = why
        revise(graph, "park", pid, why)
        parked.append(pid)

    revise(graph, "close", nid, why or "closed with no re-plan",
           precondition=(head or "unavailable"))

    bad = violations(graph)
    if bad:
        die("closing %s would break the graph: nothing was written:\n  %s"
            % (nid, "\n  ".join(bad)))
    save(args.graph, graph)

    goal = (graph.get("goal") or "").strip()
    print("goal: %s" % (goal or "unstated"))
    print("%s closed · added %d · parked %d · frontier %d"
          % (nid, len(added), len(parked), len(frontier(graph))))
    if v.get("not_verified"):
        print("not verified: " + "; ".join(str(x) for x in v["not_verified"]))
    else:
        # Canon 9a, one artifact over: an empty list is a claim with a subject, and it says
        # so rather than printing nothing.
        print("not verified: none within the scope this verdict names")
    if rp.get("possible") is False:
        print("STOP: the run cannot continue around what this verdict found: %s"
              % (why or "no reason given"), file=sys.stderr)
        return 1
    return 0


VERBS = {
    "validate": (cmd_validate, "every invariant a schema cannot state"),
    "next": (cmd_next, "the frontier, ordered by what it unblocks"),
    "goal": (cmd_goal, "the release goal this graph serves"),
    "claim": (cmd_claim, "external mode: arbitrate one runnable node to a single owner (fail-closed)"),
    "invalidate": (cmd_invalidate, "a REQ/interface/brief change supersedes a node and invalidates proofs downstream"),
    "waive": (cmd_waive, "record an AUTHORIZED EXCEPTION (reason + identity): its own disposition, never a fake PASS"),
    "recover": (cmd_recover, "external mode: reclaim an EXPIRED node for a new owner (fenced)"),
    "complete": (cmd_complete, "external mode: record completion from the current fence-holder (late worker refused)"),
    "release": (cmd_release, "external mode: give back a hold this run owns"),
    "doctrine": (cmd_doctrine, "which of the bundle's reference files this run opened"),
    "producer": (cmd_producer, "what produced this proof: actor, model, runtime, skill, "
                               "config digest, commit, trace"),
    "coverage": (cmd_coverage, "every requirement and the nodes serving it; exits 1 on a gap"),
    "add": (cmd_add, "add a node mid-run"),
    "park": (cmd_park, "park a node, carrying the reason"),
    "wait": (cmd_wait, "record a watched external wait, without executing its locator"),
    "resume": (cmd_wait, "resolve the exact wait identity and return to pending"),
    "wave": (cmd_wave, "move a node to another wave, carrying the reason"),
    "certify": (cmd_certify, "require three independent tier reports (one on an R1 node, "
                             "four on a flagship or product surface), then emit the verdict "
                             "`close` consumes"),
    "close": (cmd_close, "consume a verdict, close one node and re-plan"),
}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="graph.py", description=__doc__.split("\n")[0])
    # `--graph` hangs off every verb rather than off the top level, so it can be passed
    # after the verb — which is the order every caller writes without thinking.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--graph", default=os.path.join(".task-pipeline", "graph.json"))
    sub = ap.add_subparsers(dest="verb", required=True)

    # The subparsers are built FROM the dispatch table, so a verb argparse accepts and the
    # dispatch lacks cannot exist. It could before: renaming one key raised KeyError, which
    # is a traceback where a named refusal belongs.
    made = {n: sub.add_parser(n, parents=[common], help=h)
            for n, (_, h) in VERBS.items()}

    p_add = made["add"]
    p_add.add_argument("--title", required=True)
    p_add.add_argument("--owner", required=True)
    p_add.add_argument("--serves", required=True)
    p_add.add_argument("--check", required=True,
                       help="the command that closes this node, or the judge where no "
                            "command can decide it: the verifier runs it and reports its "
                            "output as the evidence row")
    p_add.add_argument("--blocked-by", dest="blocked_by", action="append", default=[])
    p_add.add_argument("--carries", action="append", default=[],
                       help="what each --blocked-by hands over; pairs in the order written")
    p_add.add_argument("--why", required=True,
                       help="why this node appeared mid-run: it enters the revision log")
    p_add.add_argument("--id", default=None, help="omit to allocate the next one")
    p_add.add_argument("--touches", action="append", default=[],
                       help="a path, register or resource this node mutates; repeat per target")

    made["doctrine"].add_argument(
        "--ledger", default=os.path.join(".task-pipeline", "run.md"),
        help="the run ledger whose `read:` lines record what was opened")

    made["close"].add_argument("--verdict", required=True,
                               help="path to the verifier's seven-key verdict JSON")

    p_cert = made["certify"]
    p_cert.add_argument("--node", required=True, help="the node being certified")
    p_cert.add_argument("--tier", action="append", required=True, default=[],
                        help="path to one tier report; pass three times, one per tier")
    p_cert.add_argument("--verdict-out", dest="verdict_out", default=None,
                        help="where to write the assembled verdict (default: beside the graph)")
    p_cert.add_argument("--kind", choices=ROUND_KINDS, default="blind",
                        help="the round's kind; R3 owes one `adversarial` round "
                             "(references/certification.md → *Rounds owed by risk class*)")
    p_cert.add_argument("--family", default=None,
                        help="the model family that read this pass (a slug: anthropic, "
                             "google, moonshot...); required under verify-behind, where "
                             "consecutive passes alternate families")
    p_cert.add_argument("--ahead", default=None,
                        help="under verify-behind, the row that records the findings of an "
                             "earlier pass on this same tree (nothing was fixed, so they "
                             "were recorded ahead)")
    p_cert.add_argument("--ceiling", type=int, default=3,
                        help="failing rounds after which certify STOPS: the node is parked "
                             "with the evidence and the run records a blocker row and moves "
                             "on, exit 7 (references/loop-guard.md)")

    for verb in ("claim", "release", "recover", "complete"):
        made[verb].add_argument("--authority", required=True,
                                help="path to the local sqlite execution authority "
                                     "(external mode; a Fabric adapter replaces this seam)")
        made[verb].add_argument("--owner", required=True,
                                help="the session/attempt identity making the claim: NOT a role")
        made[verb].add_argument("--node", required=True, help="the node to act on")
    for verb in ("claim", "recover"):
        made[verb].add_argument("--ttl", type=int, default=1800,
                                help="lease seconds; the OS lock is NOT held this long: the "
                                     "lease is, and a crashed holder frees the node by expiry")
    for verb in ("release", "complete"):
        made[verb].add_argument("--fence", type=int, required=True,
                                help="the fence token from the grant; a stale fence is refused")

    made["invalidate"].add_argument("--node", required=True,
                                    help="the node whose REQ/interface/brief changed")
    made["invalidate"].add_argument("--why", required=True,
                                    help="why the contract changed: enters the revision log")
    made["waive"].add_argument("--node", required=True, help="the node the exception covers")
    made["waive"].add_argument("--reason", required=True,
                               help="why this node ships without/despite certification")
    made["waive"].add_argument("--by", required=True,
                               help="the identity that authorized the exception")

    made["next"].add_argument("--wave", type=int, default=None,
                              help="print only this wave's frontier; exit 3 when the wave "
                                   "is done (references/waves.md)")
    p_wave = made["wave"]
    p_wave.add_argument("node")
    p_wave.add_argument("--to", type=int, required=True, help="the wave to move it to")
    p_wave.add_argument("--why", required=True,
                        help="why the re-cut moved it: it enters the revision log")

    p_park = made["park"]
    p_park.add_argument("node")
    # `required=True` makes the MISSING flag a usage error (exit 2). The empty and
    # whitespace ones reach `cmd_park`, which refuses them — argparse cannot tell a flag
    # that was given from a reason that was written, and only the second is REQ-012.
    p_park.add_argument("--reason", required=True)

    for verb in ('wait', 'resume'):
        made[verb].add_argument('node')
        made[verb].add_argument('--why', required=True)
    made['wait'].add_argument('--kind', required=True, choices=sorted(WAIT_KINDS))
    made['wait'].add_argument('--watcher', required=True)
    made['resume'].add_argument('--wait-id', required=True)

    args = ap.parse_args(argv)
    verbs = {k: v[0] for k, v in VERBS.items()}
    if args.verb in NO_GRAPH:
        return verbs[args.verb](None, args)
    if args.verb in ("add", "park", "wave", "close", "certify", "invalidate", "waive", "wait", "resume"):
        # The READ happens inside the lock too. Loading first and locking second is the
        # same lost update with an extra step: the stale copy is already in memory.
        with held(args.graph):
            return verbs[args.verb](shape(load(args.graph), args.graph), args)
    return verbs[args.verb](shape(load(args.graph), args.graph), args)


if __name__ == "__main__":
    sys.exit(main())
