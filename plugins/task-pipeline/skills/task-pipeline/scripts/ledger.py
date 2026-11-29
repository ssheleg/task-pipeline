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

This script is the one parser of ownership and closure. The hook calls `hook`; a run
calls `start` at stage 0, `own` when a successor session takes the run over, and
`check` whenever it wants to know what the file holds.

    ledger.py start --topic <slug> [--session ID] [--archive-open] [--allow-tracked]
    ledger.py own   [--session ID]
    ledger.py check
    ledger.py hook  < hook payload (JSON)

Every verb takes `--ledger PATH` (default: `$CLAUDE_PROJECT_DIR/.task-pipeline/run.md`,
else `./.task-pipeline/run.md`). The session id defaults to `CLAUDE_CODE_SESSION_ID`.

Exit codes: 0 done; 1 `check` found several runs in one file or a tracked ledger; 2 a
refusal the caller can fix (an open run in the way, no session id, no ledger); 3 the
ledger is tracked by git (`start`). `hook` always exits 0: a hook must never cost a
session.

Standard library only, and nothing slow at import: `SessionEnd` hooks share a
1.5-second budget.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

# A session id is a token, never text. One with a line break or a separator in it
# could carry a forged line into the ledger, so it owns nothing and is never written.
SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
OWNER_RE = re.compile(r"^owner:\s*session\s+(\S+)")
RUN_HEADER_RE = re.compile(r"^\s*Run:\s")
# What may sit before a stage line: a list marker, then an optional checkbox.
PREFIX_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])?\s*(?:\[([ xX])\])?\s*")
# A stage's id and name end at the first separator, mark, bracket or field keyword.
NAME_END_RE = re.compile(r"\s[—-]\s|:|✓|✔|✗|\(|\[|\s(?:gate|verdict)\b")
# The first `verdict <word>` that opens a field (` — verdict pass`), never one in prose.
VERDICT_RE = re.compile(r"(?:^|\s[—-])\s*verdict\s+(\w+)")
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
    """The lines outside fenced code blocks. A fence holds examples (the template's own
    `## Log` example names a session and a stage), never the run's own lines."""
    out, fenced = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line)
    return out


def current_run(lines):
    """The lines of the run the file ends with: from its last `Run:` header on, outside
    fenced examples."""
    lines = unfenced(lines)
    start = 0
    for i, line in enumerate(lines):
        if RUN_HEADER_RE.match(line):
            start = i
    return lines[start:]


def run_count(lines):
    return sum(1 for line in unfenced(lines) if RUN_HEADER_RE.match(line))


def owner(lines):
    """The last owner line of the current run, or None."""
    found = None
    for line in current_run(lines):
        m = OWNER_RE.match(line.strip())
        if m and SESSION_RE.match(m.group(1)):
            found = m.group(1)
    return found


def is_closed(lines):
    """True when the current run recorded acceptance as passed.

    The line is a stage row: `stage:` (any case, after a list marker), or a checkbox
    with an optional `stage` word (`- [x] 10 acceptance`, `- [x] Stage 10 acceptance`);
    markdown emphasis is ignored. Its name, the words up to the first separator or
    mark, ENDS with a word starting `accept` (`10 acceptance`, `7 final acceptance`;
    never `3 spec acceptance criteria` or `9 preacceptance review`). Passed is a ticked
    box, a check mark right after the name, or a `verdict pass` field; a `✗` or a
    `verdict fail|skip` anywhere on the line wins over all three. The word `pass` in
    prose is not a verdict: guessing it would close runs nobody closed.
    """
    for raw in current_run(lines):
        line = raw.replace("**", "").replace("__", "")
        m = PREFIX_RE.match(line)
        box = m.group(1)
        rest = line[m.end():]
        word = re.match(r"(?i)stage\s*:" if box is None else r"(?i)stage\b\s*:?", rest)
        if word:
            rest = rest[word.end():]
        elif box is None:
            continue
        end = NAME_END_RE.search(rest)
        name, tail = (rest[:end.start()], rest[end.start():]) if end else (rest, "")
        words = name.split()
        if len(words) < 2 or not re.match(r"^\d+\w*$", words[0]) \
                or not re.match(r"(?i)^accept", words[-1]):
            continue
        verdict = VERDICT_RE.search(tail)
        if "✗" in tail or (verdict and verdict.group(1).lower() in ("fail", "skip")):
            continue
        if box in ("x", "X"):
            return True
        if box == " ":
            continue
        if re.match(r"^\s*[—:-]?\s*[✓✔]", tail) or (verdict and verdict.group(1).lower() == "pass"):
            return True
    return False


def tracked(path):
    """True when git tracks the ledger. Outside a checkout, or without git, False."""
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", os.path.basename(path)],
                           cwd=os.path.dirname(path) or ".", capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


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


def cmd_start(args):
    path = args.ledger
    sid = session_arg(args)
    if sid is None:
        return 2
    topic = clean(args.topic, 80)
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", topic):
        print("ledger.py: --topic is a slug (letters, digits, . _ -)", file=sys.stderr)
        return 2
    if os.path.exists(path):
        if tracked(path) and not args.allow_tracked:
            print(MIGRATION_NOTE, file=sys.stderr)
            return 3
        lines = read_lines(path)
        closed = is_closed(lines)
        if not closed and not args.archive_open:
            print("ledger.py: the run in %s is open (no acceptance recorded). Resume it "
                  "(`ledger.py own`), or file it as unclosed with --archive-open. A run in "
                  "progress in another session belongs in that session's own worktree."
                  % path, file=sys.stderr)
            return 2
        runs = os.path.join(os.path.dirname(path), "runs")
        os.makedirs(runs, exist_ok=True)
        base = archive_name(lines, path)
        target, n = os.path.join(runs, base + ".md"), 1
        while os.path.exists(target):
            n += 1
            target = os.path.join(runs, "%s-%d.md" % (base, n))
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if not closed:
            if text and not text.endswith("\n"):
                text += "\n"
            text += "event: archived - not closed - session %s - %s\n" % (sid, now())
        with open(target, "x", encoding="utf-8") as fh:
            fh.write(text)
        os.remove(path)
        print("archived: %s (%s)" % (os.path.relpath(target), "closed" if closed else "not closed"))
        # The run's workflow state (`stage_checkpoint.py`, `memory.json` beside the ledger)
        # is bound to the run it was written for and refuses a new one ("selected profile
        # or run changed"). It goes with its ledger, so the next run starts its own.
        state = os.path.join(os.path.dirname(path), STATE_NAME)
        if os.path.isfile(state) and not os.path.islink(state):
            moved = target[:-len(".md")] + "." + STATE_NAME
            if os.path.exists(moved):
                raise SystemExit("ledger.py: %s exists; the run's state was not moved" % moved)
            os.rename(state, moved)
            print("archived: %s (the run's workflow state)" % os.path.relpath(moved))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    seed = ("# Run ledger: %s\n\n"
            "> One file per run (task-pipeline `templates/run.md`): seeded by `ledger.py start`,\n"
            "> appended by every stage, never rewritten. Line shapes: the template's *Lines*.\n\n"
            "Run: `%s` · started `%s` · module map: none\n"
            "owner: session %s - %s\n\n"
            "## Log\n\n") % (topic, topic, today, sid, now())
    with open(path, "x", encoding="utf-8") as fh:
        fh.write(seed)
    print("seeded: %s (owner %s)" % (os.path.relpath(path), sid))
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
    if not os.path.exists(path):
        print("ledger: none at %s" % path)
        return 0
    lines = read_lines(path)
    runs = run_count(lines) or 1
    who = owner(lines)
    is_tracked = tracked(path)
    print("ledger: %s" % path)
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
