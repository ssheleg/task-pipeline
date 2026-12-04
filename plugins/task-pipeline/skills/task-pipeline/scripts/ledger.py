#!/usr/bin/env python3
"""ledger.py: one run ledger per run, owned by one session.

The run ledger (`.task-pipeline/run.md`, `templates/run.md`) is the run's memory after a
compaction. Three defects made it something else (cycle v2, lane L1, 2026-11-29;
`docs/evidence/plans/2026-11-29-cycle-v2-l1-ledger.md` in the task-pipeline repository):

  1. `hooks/run-lifecycle.sh` appended every session's events in a folder to one shared
     ledger with no session id, so a host's ledger held 55 lines nobody could attribute;
  2. its closure test read only `stage: ... verdict pass`, so a host writing
     `- stage: 10 acceptance ✓` was read as never closed and every later session end
     filed the run as abandoned;
  3. runs piled up in one file, and a host tracked that file in git.

So each run has its own ledger, `.task-pipeline/runs/<run-id>.md`, and `run.md` is a
pointer to the current one: a relative symbolic link, so every reader and writer that
opens `run.md` (the hooks, `stage_checkpoint.py`, `graph.py`, `waves.py`) reads and appends
the current run's file with no change of its own (cycle v2 spec, row TP-3). A host where a
link cannot be made gets `run.md` as the ledger itself, the layout before v1.119.0, and
the next `start` files it under `runs/`.

This script is the one parser of ownership and closure. The hook calls `hook`; a run
calls `start` at stage 0, `own` when a successor session takes the run over, and
`check` whenever it wants to know what the file holds.

    ledger.py start --topic <slug> [--session ID] [--archive-open] [--allow-tracked]
    ledger.py own   [--session ID]
    ledger.py check
    ledger.py hook  < hook payload (JSON)

Every verb takes `--ledger PATH` (default: `$CLAUDE_PROJECT_DIR/.task-pipeline/run.md`,
else `./.task-pipeline/run.md`). The session id defaults to `CLAUDE_CODE_SESSION_ID`.

Exit codes: 0 done; 1 `check` found several runs in one file, a tracked ledger or a
pointer to a missing run; 2 a
refusal the caller can fix (an open run in the way, no session id, no ledger); 3 the
ledger is tracked by git (`start`). `hook` always exits 0: a hook must never cost a
session.

Standard library only, and nothing slow at import: `SessionEnd` hooks share a
1.5-second budget.
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import stat
import subprocess
import sys

# A session id is a token, never text. One with a line break or a separator in it
# could carry a forged line into the ledger, so it owns nothing and is never written.
SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
OWNER_RE = re.compile(r"^owner:\s*session\s+(\S+)")
# The run header in column 0, outside fenced examples, as `stage_checkpoint.py` reads it
# (`^Run:`): a quoted or indented `Run:` example never starts a run.
RUN_HEADER_RE = re.compile(r"^Run:\s*`")
# The two row forms this parser ADDS to the rule the hook always had (`_old_rule`). Both
# may be indented, since a list nests; a bare indented `stage:` is wrapped prose and only
# the old rule reads it.
LIST_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?i:stage):(.*)$")          # - stage: 10 acceptance ✓
BARE_RE = re.compile(r"^(?i:stage):(.*)$")                                   # stage: 10 acceptance ✓
BOX_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[[xX]\]\s*(?:(?i:stage)\b\s*:?)?\s*(.*)$")  # - [x] 10 acceptance
# The stage's id and name in an added form: the id, at most one more word (`final`) or
# a separator, then a word starting `accept`, then nothing but the end, punctuation, a
# mark or a separator. Never `3 spec acceptance criteria`, never `5 build`.
NAME_RE = re.compile(r"(?i)^\s*\d+\w*[.:]?\s*(?:[—–|-]+\s*|\w+\s+)?accept\w*(?=$|[^\w\s]|\s+[^\w\s]|\s*$)")
# The mark is the verdict; prose after it is evidence and is not parsed (a word list
# over prose never ends, and the fourth review showed it opening runs on "rework none").
# Only an explicit counter-verdict on the same line wins over the mark: a cross, a
# `verdict` other than pass, or the pipeline's own verdict words.
COUNTER_VERDICT_RE = re.compile(r"(?i)✗|\bverdict\s+(?!pass(?:ed)?\b)\w+|\b(?:fail|failed|skip|skipped|"
                                r"rejected|declined|not\s+accepted|not\s+passed|unaccepted)\b")
# `stage_checkpoint.py` keeps the run's workflow state beside the ledger under this name.
STATE_NAME = "memory.json"
EVENTS = {"PreCompact": "compact", "SessionEnd": "session-end", "SubagentStop": "subagent"}

MIGRATION_NOTE = """\
This ledger is tracked by git, and the doctrine keeps it git-ignored and one file per
run (references/artifacts.md). To stop tracking it once, keeping the file and its history:

    git rm --cached .task-pipeline/run.md
    printf '.task-pipeline/\\n' >> .gitignore      # if not already ignored
    git commit -m "chore: the run ledger is per run and git-ignored"

Then `ledger.py start --topic <slug>` files the old file under .task-pipeline/runs/
(`--archive-open` when its last run never closed). A host that decided to commit its
ledgers passes `--allow-tracked`."""


def now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0) \
        .isoformat().replace("+00:00", "Z")


def default_ledger():
    project = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    return os.path.join(project, ".task-pipeline", "run.md")


def clean(text, limit=90):
    """One line, no separator that would break the ledger's own grammar, and no
    `session <id>` field of its own: payload text must not forge the one the hook writes."""
    s = re.sub(r"\s+", " ", str(text or "")).replace("—", "-").strip()
    s = re.sub(r"(?i)\bsession\s+", "session:", s)
    return s[:limit]


def unfenced(lines):
    """The lines outside closed fenced code blocks. A fence holds examples (the
    template's own `## Log` example names a session), never the run's own lines. A fence
    that never closes hides nothing: an odd fence is a typo, not an example."""
    hidden = _fenced(lines)
    return [line for i, line in enumerate(lines) if i not in hidden]


def _fenced(lines):
    """Indexes inside closed fences (``` or ~~~), the fence lines included."""
    fences = [i for i, line in enumerate(lines) if line.lstrip().startswith(("```", "~~~"))]
    hidden = set()
    for k in range(0, len(fences) - 1, 2):
        hidden.update(range(fences[k], fences[k + 1] + 1))
    return hidden


def _headers(lines):
    """Indexes of the run headers: column 0, outside closed fences."""
    hidden = _fenced(lines)
    return [i for i, line in enumerate(lines) if i not in hidden and RUN_HEADER_RE.match(line)]


def current_run(lines):
    """The lines of the run the file ends with: from its last `Run:` header on (the
    whole file when there is none), every line, fenced or not."""
    heads = _headers(lines)
    return lines[heads[-1]:] if heads else lines


def run_count(lines):
    return len(_headers(lines))


def owner(lines):
    """The last owner line of the current run, or None."""
    found = None
    for line in unfenced(current_run(lines)):
        m = OWNER_RE.match(line.strip())
        if m and SESSION_RE.match(m.group(1)):
            found = m.group(1)
    return found


def _old_rule(line):
    """The closure rule the hook shipped with through v1.114.0, verbatim: a line that
    starts `stage:` once stripped, with `verdict pass` and `accept` anywhere in it. It is
    read first and never narrowed, so no line that closed a run before closes none now
    (`test/ledger_test.py` checks that as a property over its whole corpus)."""
    l = line.strip()
    return l.startswith("stage:") and bool(re.search(r"verdict\s+pass", l)) \
        and bool(re.search(r"accept", l, re.I))


def _added_rule(line):
    """What this parser adds, for the spellings hosts write, read outside fenced
    examples with markdown emphasis ignored:

      - stage: 10 acceptance ✓       a list row; or `stage: 10 acceptance ✓` in column 0
      - [x] 10 acceptance            a ticked box (`Stage 10: Acceptance` too)

    The name is the stage id, at most one more word or a separator, then a word starting
    `accept`, then the end, punctuation or a mark (`NAME_RE`). A list row closes on a
    check right after the name or a `verdict pass` field; a ticked box on the name alone.
    The mark is the verdict and the prose after it is evidence, not parsed;
    only an explicit counter-verdict on the line wins (`✗`, a `verdict` other than pass,
    fail, skip, rejected, declined, not accepted, not passed).
    """
    line = line.replace("**", "").replace("__", "").rstrip()
    if COUNTER_VERDICT_RE.search(line):
        return False
    m = BOX_RE.match(line)
    if m:
        return bool(NAME_RE.match(m.group(1)))
    m = LIST_RE.match(line) or BARE_RE.match(line)
    name = m and NAME_RE.match(m.group(1))
    if not name:
        return False
    # The name is right: a check right after it, or a `verdict pass` field, closes it.
    after = m.group(1)[name.end():]
    return bool(re.match(r"^\s*[—:-]?\s*[✓✔]", after) or re.search(r"(?i)\bverdict\s+pass", after))


def is_closed(lines):
    """True when the current run (the file's last `Run:` header on) recorded acceptance
    as passed: the old rule on any of its lines, or an added form outside a fence."""
    run = current_run(lines)
    if any(_old_rule(l) for l in run):
        return True
    return any(_added_rule(l) for l in unfenced(run))


def tracked(path):
    """True when git tracks the ledger. Outside a checkout, or without git, False."""
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", os.path.basename(path)],
                           cwd=os.path.dirname(path) or ".", capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def _git(args, cwd, timeout=1.0):
    """One git call that never takes the index lock (`GIT_OPTIONAL_LOCKS=0`): a hook runs
    beside the session's own git commands. None when git is absent or slower than one
    second, well inside the 1.5 s `SessionEnd` budget, so doubt still has time to write."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    try:
        return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True,
                              timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def inherited(path):
    """True when the ledger is byte for byte the file HEAD commits: this working tree
    only checked it out and no run is under way in it, since every stage appends a line
    (a Switchboard `dispatch-*` worktree, a fresh clone). A hook line there is false
    evidence and makes the copy read dirty, so Switchboard never removes it (29 copies,
    5 GB on the Studio, 2026-12-03: task-pipeline
    `docs/evidence/plans/2026-12-04-dispatch-ledger-inherited.md`).

    The content is compared with HEAD's blob rather than asked of `git status`, which
    `skip-worktree` and `assume-unchanged` keep quiet while a live run appends. One
    process (`git ls-tree`), never the index. The real file is asked about, so a pointer
    link reads as its run. Any doubt (no git, outside a checkout, not in HEAD, a timeout,
    an eol or clean filter that changes the bytes) reads False: the hook writes as before."""
    real = os.path.realpath(path)
    if not os.path.isfile(real):
        return False
    r = _git(["ls-tree", "HEAD", "--", os.path.basename(real)], os.path.dirname(real))
    if r is None or r.returncode != 0:
        return False
    parts = r.stdout.split(None, 3)            # <mode> blob <object id>\t<name>
    if len(parts) < 4 or parts[1] != "blob" or "\n" in r.stdout.strip():
        return False
    oid = parts[2]
    algo = {40: hashlib.sha1, 64: hashlib.sha256}.get(len(oid))
    try:
        with open(real, "rb") as fh:
            data = fh.read()
    except OSError:
        return False
    return algo is not None and algo(b"blob %d\0" % len(data) + data).hexdigest() == oid


def _git_dir(folder):
    """The git dir holding `folder`, found by walking up for `.git` (a folder, or the file
    a worktree or submodule leaves); no process. None outside a checkout or under an
    explicit `GIT_DIR`."""
    if os.environ.get("GIT_DIR"):
        return None
    d = os.path.realpath(folder)
    while True:
        dot = os.path.join(d, ".git")
        if os.path.isdir(dot):
            return dot
        if os.path.isfile(dot):
            try:
                with open(dot, encoding="utf-8") as fh:
                    line = fh.read().strip()
            except OSError:
                return None
            if not line.startswith("gitdir:"):
                return None
            g = line[len("gitdir:"):].strip()
            return g if os.path.isabs(g) else os.path.normpath(os.path.join(d, g))
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def marker_dir(folder):
    """Where a hook keeps its generated once-only markers for the ledger in `folder`:
    `<git dir>/task-pipeline/<folder key>/` (per worktree, gone with it, never in
    `git status`; keyed by the ledger's folder so two projects in one checkout keep their
    own), or `folder` itself outside a checkout. An untracked marker beside the ledger
    kept a dispatch copy dirty as surely as a changed ledger did."""
    gd = _git_dir(folder)
    if gd and os.path.isdir(gd):
        key = hashlib.sha256(os.path.realpath(folder).encode()).hexdigest()[:12]
        here = os.path.join(gd, "task-pipeline", key)
        try:
            os.makedirs(here, exist_ok=True)
            return here
        except OSError:
            pass
    return folder


def read_lines(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().splitlines()


def session_arg(args):
    sid = args.session or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    if not SESSION_RE.match(sid):
        print("ledger.py: no usable session id; pass --session or run inside a session "
              "that sets CLAUDE_CODE_SESSION_ID (letters, digits, . _ : - only)", file=sys.stderr)
        return None
    return sid


def archive_name(lines, path):
    """`<started>-<topic>.md` from the current run's header, else the file's date."""
    topic, started = None, None
    for line in current_run(lines):
        if RUN_HEADER_RE.match(line):
            m = re.search(r"`([^`]+)`", line)
            topic = m.group(1) if m else None
            d = re.search(r"started\s+`?(\d{4}-\d\d-\d\d)", line)
            started = d.group(1) if d else None
            break
    if not started:
        started = datetime.datetime.fromtimestamp(os.path.getmtime(path), datetime.timezone.utc) \
            .strftime("%Y-%m-%d")
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", topic or "run").strip("-.") or "run"
    return "%s-%s" % (started, slug[:80])


def free_stem(runs, base):
    """One free name for a ledger AND its state, chosen before anything moves, so a failure
    can never leave a run half archived (the second blind review)."""
    n = 1
    while True:
        stem = os.path.join(runs, base if n == 1 else "%s-%d" % (base, n))
        if not os.path.lexists(stem + ".md") and not os.path.lexists(stem + "." + STATE_NAME):
            return stem
        n += 1


def pointer(path):
    """The run file `run.md` points at (`runs/<name>.md`, relative), or None when `run.md`
    is not that link: absent, the ledger itself, or a link made by hand to anywhere else,
    which is read and filed as a ledger that is a file (the r3 review: a state filed
    beside an outside target lands where git may pick it up). `stage_checkpoint.py`
    `_run_pointer` follows the same shape and no other."""
    if not os.path.islink(path):
        return None
    try:
        rel = pathlib.PurePosixPath(os.readlink(path))
    except OSError:
        return None
    runs = os.path.join(os.path.dirname(path), "runs")
    if rel.is_absolute() or len(rel.parts) != 2 or rel.parts[0] != "runs" or rel.suffix != ".md" \
            or os.path.islink(runs):
        return None
    try:
        if not stat.S_ISREG(os.lstat(os.path.join(runs, rel.parts[1])).st_mode):
            return None
    except OSError:
        return None
    return str(rel)


def ensure_state_ignored(runs):
    """The archived workflow state carries a workflow and lease id; it is ignored by name
    here, since `stage_checkpoint.py`'s own entry names only `memory.json`."""
    ignore = os.path.join(runs, ".gitignore")
    entry = "*.%s" % STATE_NAME
    have = open(ignore, encoding="utf-8").read() if os.path.exists(ignore) else ""
    if entry not in have.splitlines():
        with open(ignore, "a", encoding="utf-8") as fh:
            fh.write(("" if not have or have.endswith("\n") else "\n") + entry + "\n")


def file_state(path, stem):
    """The run's workflow state (`stage_checkpoint.py`, `memory.json` beside the ledger) is
    bound to the run it was written for and refuses a new one ("selected profile or run
    changed"). It goes with its ledger, so the next run starts its own."""
    state = os.path.join(os.path.dirname(path), STATE_NAME)
    if os.path.isfile(state) and not os.path.islink(state) and tracked(state):
        print("kept: %s is tracked by git; untrack it with the ledger" % os.path.relpath(state))
    elif os.path.isfile(state) and not os.path.islink(state) and os.path.lexists(stem + "." + STATE_NAME):
        # Never overwrite: the next run's checkpoint then refuses the old state by name,
        # which is a stop that says why, not a lost record.
        print("kept: %s, since %s exists" % (os.path.relpath(state), os.path.relpath(stem + "." + STATE_NAME)))
    elif os.path.isfile(state) and not os.path.islink(state):
        moved = stem + "." + STATE_NAME
        os.rename(state, moved)
        print("archived: %s (the run's workflow state)" % os.path.relpath(moved))


def cmd_start(args):
    path = args.ledger
    sid = session_arg(args)
    if sid is None:
        return 2
    topic = clean(args.topic, 80)
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", topic):
        print("ledger.py: --topic is a slug (letters, digits, . _ -)", file=sys.stderr)
        return 2
    folder = os.path.dirname(path)
    runs = os.path.join(folder, "runs")
    if os.path.islink(runs) or (os.path.lexists(runs) and not os.path.isdir(runs)):
        print("ledger.py: %s is a link or not a folder; the runs live in a folder of their own "
              "inside %s. Move it aside and start again." % (runs, folder), file=sys.stderr)
        return 2
    if os.path.exists(path) and not os.path.isfile(path):
        print("ledger.py: %s is not a file; move it aside and start again." % path, file=sys.stderr)
        return 2
    if os.path.lexists(path):
        if tracked(path) and not args.allow_tracked:
            print(MIGRATION_NOTE, file=sys.stderr)
            return 3
        link = pointer(path)
        if os.path.islink(path) and not os.path.exists(path):
            # A pointer to a run that is gone: nothing to file, only the link to replace.
            print("replaced: %s pointed at %s, which does not exist" % (os.path.relpath(path), os.readlink(path)))
            os.remove(path)
        else:
            lines = read_lines(path)
            closed = is_closed(lines)
            if not closed and not args.archive_open:
                print("ledger.py: the run in %s is open (no acceptance recorded). Resume it "
                      "(`ledger.py own`), or file it as unclosed with --archive-open. A run in "
                      "progress in another session belongs in that session's own worktree."
                      % path, file=sys.stderr)
                return 2
            os.makedirs(runs, exist_ok=True)
            ensure_state_ignored(runs)
            if link is not None:
                # The run already lives in runs/: it is filed where it is, and only the
                # pointer moves on.
                target = os.path.realpath(path)
                stem = os.path.splitext(target)[0]
                if not closed:
                    with open(target, encoding="utf-8") as fh:
                        text = fh.read()
                    with open(target, "a", encoding="utf-8") as fh:
                        fh.write(("" if not text or text.endswith("\n") else "\n") +
                                 "event: archived - not closed - session %s - %s\n" % (sid, now()))
                file_state(path, stem)
                os.remove(path)
                print("filed: %s (%s)" % (os.path.relpath(target), "closed" if closed else "not closed"))
            else:
                # The layout before v1.119.0: `run.md` is the ledger itself. It is moved
                # under runs/ verbatim, never overwriting a ledger already there.
                stem = free_stem(runs, archive_name(lines, path))
                target = stem + ".md"
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                if not closed:
                    if text and not text.endswith("\n"):
                        text += "\n"
                    text += "event: archived - not closed - session %s - %s\n" % (sid, now())
                with open(target, "x", encoding="utf-8") as fh:
                    fh.write(text)
                file_state(path, stem)
                os.remove(path)
                print("archived: %s (%s)" % (os.path.relpath(target), "closed" if closed else "not closed"))
    os.makedirs(runs, exist_ok=True)
    ensure_state_ignored(runs)
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    # The run id: `<YYYY-MM-DD>-<topic>`, then `-2`, `-3` ... when a ledger or its state
    # already has the name.
    rid = os.path.basename(free_stem(runs, "%s-%s" % (today, topic[:80])))
    seed = ("# Run ledger: %s\n\n"
            "> One file per run (task-pipeline `templates/run.md`): seeded by `ledger.py start`,\n"
            "> appended by every stage, never rewritten. Line shapes: the template's *Lines*.\n\n"
            "Run: `%s` · started `%s` · module map: none\n"
            "owner: session %s - %s\n\n"
            "## Log\n\n") % (topic, topic, today, sid, now())
    target = os.path.join(runs, rid + ".md")
    with open(target, "x", encoding="utf-8") as fh:
        fh.write(seed)
    try:
        os.symlink(os.path.join("runs", rid + ".md"), path)
    except (OSError, NotImplementedError) as exc:
        # Degraded, and said so: the ledger is `run.md` itself, as before v1.119.0, and the
        # next `start` files it under runs/. Every reader works either way.
        os.remove(target)
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(seed)
        print("degraded: no link could be made here (%s); %s holds the run itself"
              % (type(exc).__name__, os.path.relpath(path)))
        print("seeded: %s (owner %s)" % (os.path.relpath(path), sid))
        return 0
    print("seeded: %s -> runs/%s.md (run %s, owner %s)" % (os.path.relpath(path), rid, rid, sid))
    return 0


def cmd_own(args):
    path = args.ledger
    sid = session_arg(args)
    if sid is None:
        return 2
    if not os.path.exists(path):
        print("ledger.py: no ledger at %s; seed one with `ledger.py start`" % path, file=sys.stderr)
        return 2
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    prefix = "" if (not text or text.endswith("\n")) else "\n"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("%sowner: session %s - %s\n" % (prefix, sid, now()))
    print("owner: %s" % sid)
    return 0


def cmd_check(args):
    path = args.ledger
    if not os.path.lexists(path):
        print("ledger: none at %s" % path)
        return 0
    link = pointer(path)
    if os.path.islink(path) and not os.path.exists(path):
        print("ledger: %s" % path)
        print("pointer: %s (missing: the run it names is gone; `ledger.py start` replaces it)"
              % os.readlink(path))
        return 1
    if not os.path.isfile(path):
        print("ledger: %s is not a file" % path)
        return 1
    lines = read_lines(path)
    runs = run_count(lines) or 1
    who = owner(lines)
    is_tracked = tracked(path)
    print("ledger: %s" % path)
    print("pointer: %s" % (link or "none (run.md is the run itself; the next `start` files it under runs/)"))
    print("runs: %d" % runs)
    print("owner: %s" % (who or "none (no session owns it; claim it with `ledger.py own`)"))
    print("state: %s" % ("closed" if is_closed(lines) else "open"))
    print("tracked: %s" % ("yes" if is_tracked else "no"))
    status = 0
    if runs > 1:
        print("several runs in one file: one ledger per run; the hook reads only the last. "
              "Split by hand if the runs must be kept apart: interleaved runs cannot be "
              "cut back into runs by a parser.")
        status = 1
    if is_tracked:
        print(MIGRATION_NOTE)
        status = 1
    return status


def cmd_hook(args):
    """The hook's body. Writes one line, or nothing; never fails."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        kind = EVENTS.get(data.get("hook_event_name"))
        path = args.ledger
        if kind is None or not os.path.isfile(path):
            return 0
        lines = read_lines(path)
        # A closed run takes no more events: an end would file it as abandoned, and a
        # compaction or subagent later in the session belongs to other work (board
        # finding a6a2f281, 2026-11-11).
        if is_closed(lines):
            return 0
        # Only the session that owns the run writes to it (cycle v2, defect 1); a payload
        # with no usable session id cannot be that session.
        sid = str(data.get("session_id") or "")
        if not SESSION_RE.match(sid):
            sid = None
        who = owner(lines)
        if who is not None and sid != who:
            return 0
        # No owner line: a ledger seeded before ownership existed, with its run perhaps
        # still in flight. Going silent there would blind `checkup` to every abandoned
        # run already under way (the review of this change, 2026-11-29), so the line is
        # written as before, now attributed. `ledger.py own` makes the run strict.
        # Except a ledger this tree only inherited (committed, unchanged here): no run is
        # under way in it, and a line would keep a dispatch copy dirty forever
        # (2026-12-04, `inherited`). Asked only here, so an owned run pays no git call.
        if who is None and inherited(path):
            return 0
        sid = sid or "unknown"
        if kind == "compact":
            detail = clean(data.get("trigger") or "unknown")
        elif kind == "session-end":
            detail = "%s - run not closed, no acceptance recorded" % clean(data.get("reason") or "other", 40)
        else:
            # `unknown`: the SubagentStop payload carried no `agent_type`.
            detail = clean(data.get("agent_type") or "unknown", 40)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        prefix = "" if (not text or text.endswith("\n")) else "\n"
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("%sevent: %s - %s - session %s - %s\n" % (prefix, kind, detail, sid, now()))
    except Exception:
        return 0
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="ledger.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="verb", required=True)
    for name in ("start", "own", "check", "hook"):
        s = sub.add_parser(name)
        s.add_argument("--ledger", default=None)
        if name in ("start", "own"):
            s.add_argument("--session", default=None)
        if name == "start":
            s.add_argument("--topic", required=True)
            s.add_argument("--archive-open", action="store_true")
            s.add_argument("--allow-tracked", action="store_true")
    args = p.parse_args(argv)
    args.ledger = os.path.abspath(args.ledger or default_ledger())
    return {"start": cmd_start, "own": cmd_own, "check": cmd_check, "hook": cmd_hook}[args.verb](args)


if __name__ == "__main__":
    sys.exit(main())
