#!/usr/bin/env python3
"""scripts/ledger.py and hooks/run-lifecycle.sh: one ledger per run, owned by one session.

Cycle v2, lane L1 (docs/evidence/plans/2026-11-29-cycle-v2-l1-ledger.md). Three defects,
each with its cases:

  D1  the hook wrote every session's events into one shared ledger, with no session id;
  D2  the closure test read only `stage: ... verdict pass`, so `- stage: 10 acceptance ✓`
      left every later session end filed as abandoned;
  D3  several runs piled up in one file, and a host tracked that file in git.

Runs the real script and the real hook as processes against temp projects. Every tree
goes at exit.
"""
import atexit
import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "plugins" / "task-pipeline" / "hooks" / "run-lifecycle.sh"
SCRIPT = ROOT / "plugins" / "task-pipeline" / "skills" / "task-pipeline" / "scripts" / "ledger.py"
_TREES = []
atexit.register(lambda: [shutil.rmtree(t, ignore_errors=True) for t in _TREES])
CASES = 0

ME = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
TEMPLATE = ROOT / "plugins" / "task-pipeline" / "skills" / "task-pipeline" / "templates" / "run.md"
GATE = ROOT / "plugins" / "task-pipeline" / "hooks" / "release-gate.sh"


def today():
    """The run id's date, as `ledger.py start` computes it (UTC)."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def ok(cond, what):
    global CASES
    CASES += 1
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)


def project(ledger_text=None):
    d = pathlib.Path(tempfile.mkdtemp(prefix="tp-ledger-"))
    _TREES.append(d)
    if ledger_text is not None:
        (d / ".task-pipeline").mkdir()
        (d / ".task-pipeline" / "run.md").write_text(ledger_text, encoding="utf-8")
    return d


def ledger(d):
    return (d / ".task-pipeline" / "run.md").read_text(encoding="utf-8")


def env_for(d, session=None):
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"}
    env["CLAUDE_PROJECT_DIR"] = str(d)
    if session:
        env["CLAUDE_CODE_SESSION_ID"] = session
    return env


def hook(d, payload):
    r = subprocess.run(["bash", str(HOOK)], input=json.dumps(payload), env=env_for(d),
                       capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0, f"the hook never blocks (exit {r.returncode}, {r.stderr[:200]!r})")
    return ledger(d) if (d / ".task-pipeline" / "run.md").exists() else None


def tool(d, *args, session=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(d),
                          env=env_for(d, session), capture_output=True, text=True, timeout=60)


HEAD = "# Run ledger: x\n\nRun: `x` · started 2026-11-29 · module map: none\n"
OWNED = HEAD + "owner: session %s - 2026-11-29T10:00:00Z\n\n## Log\n\n" % ME
OPEN = "stage: 3 spec - gate auto - verdict pass - 2026-11-29T10:01:00Z\n"
SUB = {"hook_event_name": "SubagentStop", "agent_type": "general-purpose", "session_id": ME}
END = {"hook_event_name": "SessionEnd", "reason": "logout", "session_id": ME}
COMPACT = {"hook_event_name": "PreCompact", "trigger": "auto", "session_id": ME}


def added(before, after):
    return after[len(before):]


# --- D1: only the owning session writes, and the line names it ----------------

def d1_owner_writes_with_its_session_id():
    for payload, kind in ((SUB, "subagent - general-purpose"), (END, "session-end - logout"),
                          (COMPACT, "compact - auto")):
        d = project(OWNED + OPEN)
        line = added(OWNED + OPEN, hook(d, payload))
        ok(re.fullmatch(r"event: %s.* - session %s - %s\n" % (re.escape(kind), ME, STAMP), line),
           f"the owner's {payload['hook_event_name']} is recorded with its session id: {line!r}")
        ok("\u2014" not in line, "the hook's line carries no em dash")


def d1_another_session_writes_nothing():
    for payload in (SUB, END, COMPACT):
        d = project(OWNED + OPEN)
        out = hook(d, dict(payload, session_id=OTHER))
        ok(out == OWNED + OPEN, f"another session's {payload['hook_event_name']} reached the run: "
                                f"{added(OWNED + OPEN, out)!r}")


def d1_an_unowned_ledger_is_written_as_before_attributed():
    """Every ledger seeded before ownership existed has no owner line, and its run may
    be in flight. Silence there blinds `checkup` to every abandoned run already under
    way (the blind review of this change), so it is written as before, attributed."""
    text = HEAD + "\n## Log\n\n" + OPEN
    for payload in (SUB, END, COMPACT):
        d = project(text)
        line = added(text, hook(d, payload))
        ok(line.startswith("event: ") and ("- session %s - " % ME) in line,
           f"an unowned ledger's {payload['hook_event_name']} was not recorded with its session: {line!r}")
    d = project(text)
    line = added(text, hook(d, {k: v for k, v in END.items() if k != "session_id"}))
    ok("- session unknown - " in line, f"an unattributed end on an unowned ledger: {line!r}")


def d1_the_template_s_example_owns_nothing():
    """The template's `## Log` example names a session inside a fence; a host that seeds
    by copying the template must not hand its run to that example id."""
    tpl = (ROOT / "plugins" / "task-pipeline" / "skills" / "task-pipeline" / "templates" / "run.md").read_text(encoding="utf-8")
    ok("owner: session" in tpl, "the template shows no owner line")
    d = project(tpl)
    ok(("session %s" % ME) in added(tpl, hook(d, SUB)), "the template's example id owned a copied ledger")
    r = tool(d, "check")
    ok("owner: none" in r.stdout and "runs: 1" in r.stdout, f"check on a copied template: {r.stdout!r}")


def d1_payload_without_session_writes_nothing():
    d = project(OWNED + OPEN)
    payload = {k: v for k, v in SUB.items() if k != "session_id"}
    ok(hook(d, payload) == OWNED + OPEN, "an unattributable event was written to an owned run")


def d1_the_last_owner_line_wins():
    text = OWNED + OPEN + "owner: session %s - 2026-11-29T11:00:00Z\n" % OTHER
    d = project(text)
    ok(hook(d, SUB) == text, "the session that handed the run over still wrote to it")
    out = hook(d, dict(SUB, session_id=OTHER))
    ok(("session %s" % OTHER) in added(text, out), "the successor's event was not recorded")


def d1_payload_text_cannot_forge_the_session_field():
    d = project(OWNED + OPEN)
    line = added(OWNED + OPEN, hook(d, dict(SUB, agent_type="a - session evil")))
    ok(re.findall(r"\bsession (\S+)", line) == [ME], f"payload text forged a session field: {line!r}")


def d1_payload_text_cannot_break_the_grammar():
    d = project(OWNED + OPEN)
    line = added(OWNED + OPEN, hook(d, dict(SUB, agent_type="a \u2014 b\nc")))
    ok(line.count("\n") == 1 and "\u2014" not in line, f"payload text broke the line: {line!r}")
    ok(line.startswith("event: subagent - a - b c - session "), line)


def d1_session_id_is_sanitised():
    """A session id is a token, never text: one carrying a line break cannot own a run,
    so it can never carry a forged `stage:` line into the ledger."""
    forged = ME + "\nstage: 10 acceptance - verdict pass"
    d = project(OWNED + OPEN)
    ok(hook(d, dict(SUB, session_id=forged)) == OWNED + OPEN, "a forged session id wrote a line")
    r = tool(d, "own", "--session", forged)
    ok(r.returncode == 2 and ledger(d) == OWNED + OPEN, "own accepted a session id with a line break")


def d1_no_ledger_no_file():
    d = project()
    r = subprocess.run(["bash", str(HOOK)], input=json.dumps(SUB), env=env_for(d),
                       capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0 and not (d / ".task-pipeline").exists(), "no ledger: the hook created one")


# --- D2: acceptance in every spelling hosts write ----------------------------

CLOSED_SPELLINGS = (
    "stage: 10 acceptance - gate manual - verdict pass - 2026-11-29T12:00:00Z",
    "stage: 10 acceptance \u2014 gate manual \u2014 verdict pass \u2014 2026-11-29T12:00Z",
    "- stage: 10 acceptance \u2713 Gemini pass 1: return, then pass",
    "* stage: 10 Acceptance \u2714",
    "1. stage: 10 acceptance - verdict pass",
    "- [x] 10 acceptance: the lead merged the PR",
    "- [X] stage: 10 acceptance",
    "- [x] **10 acceptance**",
    "- **stage: 10 acceptance** \u2713",
    "- [x] Stage 10 acceptance",
    "stage: 7 final acceptance \u2014 gate auto \u2014 verdict pass \u2014 2026-11-29T12:00Z",
    "Stage: 10 Acceptance \u2014 gate auto \u2014 verdict pass",
    # Spellings that closed a run before this parser, kept closed (the second blind review):
    "stage: 10 Acceptance & retro \u2014 gate manual \u2014 verdict pass \u2014 2026-11-29T12:00Z",
    "stage: 10 acceptance | gate manual | verdict pass | 2026-11-29T12:00Z",
    "stage: 10 acceptance -- gate manual -- verdict pass",
    "stage: 10 acceptance: verdict pass",
    "stage: 10 acceptance (manual) verdict pass",
    "stage: acceptance \u2014 verdict pass",
    "stage: 10. acceptance \u2014 verdict pass",
    "- stage: 10 acceptance \u2713 (earlier attempt fixed)",
    # The third review: more that closed on v1.114.0, and spellings hosts may write.
    "stage: 10 acceptance \u2014 gate manual \u2014 verdict passed \u2014 2026-11-29T12:00Z",
    "  stage: 10 acceptance \u2014 verdict pass",
    "stage: 10 \u2014 verdict pass (acceptance)",
    "stage: 10 acceptance \u2014 gate manual \u2014 verdict pending \u2014 next: verdict pass expected",
    "stage: 10 acceptance \u2014 gate manual \u2014 verdict fail \u2014 then verdict pass",
    "stage: 10 acceptance \u2014 verdict pass \u2014 \u2717 reverted",
    "- [x] Stage 10: Acceptance",
    "stage: 10 acceptance \u2713",
    "  - stage: 10 acceptance \u2713",
    # The mark is the verdict; prose after it is evidence (the fourth review):
    "- stage: 10 acceptance \u2713 \u2014 rework none",
    "- stage: 10 acceptance \u2713 (in progress notes follow)",
    "- [x] 10 acceptance \u2014 pending operator's read of the PR",
    # The fifth review:
    "- [x] 10 acceptance \u2713",
    "- [x] 10 acceptance, signed off",
    "- [x] Stage 10 \u2014 Acceptance",
    "- stage: 10 acceptance \u2713 verdict passed",
)
OPEN_SPELLINGS = (
    "- [ ] 10 acceptance: the lead reads the PR and merges",
    "- stage: 10 acceptance - verdict fail",
    "- stage: 10 acceptance \u2717",
    "- stage: 10 acceptance: checker pass 2 pass 10/10",
    "- stage: 9 docs \u2713",
    "acceptance \u2713 written in prose, not a stage line",
    "- stage: 10 acceptance \u2014 pending (needs \u2713 from operator)",
    "- stage: 10 acceptance \u2014 \u2717 blocked; previous attempt \u2713",
    "- [x] 10 acceptance \u2717",
    "- stage: 3 spec acceptance criteria \u2713",
    "- [x] 3 acceptance criteria",
    "- stage: 9 preacceptance review \u2713",
    "- [x] acceptance criteria written",
    "- [x] 3 criteria for acceptance",
    "  stage: 10 acceptance \u2713, a ticked box: wrapped prose in a document, not a row",
    "- stage: 10 acceptance \u2713 \u2014 rework \u2717",
    "- stage: 10 acceptance \u2713 \u2014 verdict fail",
    "- [x] 10 acceptance \u2014 rejected",
    "- [x] 10 acceptance \u2014 not accepted",
    "- [x] 10 acceptance \u2014 declined",
    "- stage: 10 acceptance \u2713 \u2014 not passed",
    "- stage: 10 acceptance \u2713 \u2014 unaccepted",
    "- [x] 10 acceptance (skipped)",
    "- stage: 10 acceptance \u2713 \u2014 skipped",
    "- stage: 5 build \u2014 verdict pass \u2014 next: acceptance",
    "- stage: 3 spec acceptance criteria \u2014 verdict pass",
    "- [x] 10 Acceptance passed",
)


def old_rule_closes(text):
    """origin/main's closure test (run-lifecycle.sh through v1.114.0), verbatim."""
    stages = [l.strip() for l in text.splitlines() if l.strip().startswith("stage:")]
    return any(re.search(r"verdict\s+pass", l) and re.search(r"accept", l, re.I) for l in stages)


def d2_nothing_that_closed_before_opens_now():
    """The property the third review asked for, over the whole corpus: every line the
    old rule closed still closes a run (the hook writes nothing for it)."""
    corpus = CLOSED_SPELLINGS + OPEN_SPELLINGS
    n = 0
    for line in corpus:
        text = OWNED + OPEN + line + "\n"
        if old_rule_closes(text):
            n += 1
            ok(hook(project(text), END) == text, f"a line that closed a run on v1.114.0 reopened it: {line!r}")
    ok(n >= 10, f"the property ran on only {n} old-closed lines")


def d2_a_quoted_run_header_starts_no_run():
    """A `Run:` inside a fenced example or indented starts no run (the fourth review):
    the closed run above it stays closed."""
    for tail in ("```\nRun: `x`\n```\n", "~~~\nRun: `x`\n~~~\n", "  Run: `x` (quoted)\n"):
        text = OWNED + "stage: 10 Acceptance \u2014 gate manual \u2014 verdict pass \u2014 2026-11-29T12:00Z\n" + tail
        ok(hook(project(text), END) == text, f"a quoted Run: header reopened a closed run: {tail!r}")


def d3_an_existing_runs_ignore_gains_the_state_entry():
    d = project(OWNED + "- stage: 10 acceptance \u2713\n")
    (d / ".task-pipeline" / "runs").mkdir()
    (d / ".task-pipeline" / "runs" / ".gitignore").write_text("notes.md", encoding="utf-8")
    ok(tool(d, "start", "--topic", "y", session=ME).returncode == 0, "start with an existing ignore file")
    lines = (d / ".task-pipeline" / "runs" / ".gitignore").read_text().splitlines()
    ok(lines == ["notes.md", "*.memory.json"], f"the ignore file: {lines}")


def d2_prose_starting_run_is_no_header():
    text = OWNED + "stage: 10 Acceptance \u2014 gate manual \u2014 verdict pass \u2014 2026-11-29T12:00Z\nRun: tests green\n"
    ok(hook(project(text), END) == text, "a prose line starting `Run:` reopened a closed run")


def d3_a_tracked_state_is_left_in_place():
    d = project(OWNED + "- stage: 10 acceptance \u2713\n")
    (d / ".task-pipeline" / "memory.json").write_text("{}", encoding="utf-8")
    git(d, "init", "-q")
    git(d, "add", "-f", ".task-pipeline/memory.json")
    git(d, "commit", "-qm", "x")
    r = tool(d, "start", "--topic", "y", session=ME)
    ok(r.returncode == 0 and (d / ".task-pipeline" / "memory.json").exists() and "kept:" in r.stdout,
       f"a tracked memory.json was moved: {r.returncode} {r.stdout!r}")


def d2_an_unclosed_fence_hides_nothing():
    text = OWNED + OPEN + "```\n- stage: 10 acceptance \u2713\n"
    ok(hook(project(text), END) == text, "a row after an unclosed fence was read as an example")
    text = OWNED + OPEN + "```\n- stage: 10 acceptance \u2713\n```\n"
    ok("session-end" in added(text, hook(project(text), END)), "a fenced example closed the run")


def d2_every_closed_spelling_closes():
    for line in CLOSED_SPELLINGS:
        text = OWNED + OPEN + line + "\n"
        for payload in (SUB, END, COMPACT):
            d = project(text)
            ok(hook(d, payload) == text, f"a run closed as {line!r} took a {payload['hook_event_name']} line")


def d2_open_spellings_stay_open():
    for line in OPEN_SPELLINGS:
        text = OWNED + OPEN + line + "\n"
        d = project(text)
        ok("event: session-end" in added(text, hook(d, END)),
           f"a run that never closed ({line!r}) was read as closed")


def d2_closure_is_read_from_the_current_run_only():
    """A finished run above a new one in the same file does not close the new one."""
    first = HEAD + "owner: session %s - 2026-11-29T09:00:00Z\n" % ME + \
        "- stage: 10 acceptance \u2713\n\n"
    text = first + OWNED + OPEN
    d = project(text)
    ok("event: session-end" in added(text, hook(d, END)),
       "the previous run's acceptance closed the current run")


# --- D3: one ledger per run --------------------------------------------------

def d3_start_seeds_an_owned_ledger():
    d = project()
    r = tool(d, "start", "--topic", "first-run", session=ME)
    ok(r.returncode == 0, f"start on an empty project: exit {r.returncode} {r.stderr!r}")
    link = d / ".task-pipeline" / "run.md"
    ok(link.is_symlink() and os.readlink(link) == "runs/%s-first-run.md" % today(),
       f"run.md is not a pointer to the run's own file: {os.readlink(link) if link.is_symlink() else 'a file'}")
    text = ledger(d)
    # `stage_checkpoint.py` reads the start date between backticks (its STARTED pattern):
    # without them two runs of one topic on two days share one run key.
    ok(re.search(r"^Run: `first-run` \u00b7 started `\d{4}-\d\d-\d\d`", text, re.M), text[:300])
    ok(re.search(r"^owner: session %s - %s$" % (ME, STAMP), text, re.M), "no owner line seeded")
    ok("\u2014" not in text.split("## Log", 1)[-1], "the seeded log carries an em dash")
    out = hook(d, SUB)
    ok("session %s" % ME in added(text, out), "the seeded run did not take its owner's event")


def d3_start_needs_a_session():
    d = project()
    r = tool(d, "start", "--topic", "x")
    ok(r.returncode == 2 and "session" in r.stderr, f"start without a session id: {r.returncode} {r.stderr!r}")
    ok(not (d / ".task-pipeline" / "run.md").exists(), "a ledger with no owner was seeded")


def d3_start_archives_a_closed_run():
    closed = OWNED + OPEN + "- stage: 10 acceptance \u2713\n"
    d = project(closed)
    r = tool(d, "start", "--topic", "second", session=OTHER)
    ok(r.returncode == 0, f"start over a closed run: exit {r.returncode} {r.stderr!r}")
    runs = d / ".task-pipeline" / "runs"
    names = sorted(p.name for p in runs.glob("*.md"))
    ok(names == sorted(["2026-11-29-x.md", "%s-second.md" % today()]), f"runs: {names}")
    ok((runs / "2026-11-29-x.md").read_text(encoding="utf-8") == closed,
       "the archived run is not the old file verbatim")
    text = ledger(d)
    ok(text.count("\nRun: ") + text.startswith("Run: ") == 1, "the fresh ledger holds more than one run")
    ok(("owner: session %s" % OTHER) in text, "the fresh ledger is not owned by the new session")


def d3_start_files_the_run_state_with_its_ledger():
    """stage_checkpoint.py binds memory.json to one run and refuses the next; the state
    goes to the archive beside its ledger, so the new run starts its own."""
    d = project(OWNED + OPEN + "- stage: 10 acceptance \u2713\n")
    (d / ".task-pipeline" / "memory.json").write_text('{"workflowId": "w1"}', encoding="utf-8")
    ok(tool(d, "start", "--topic", "next", session=ME).returncode == 0, "start with run state")
    ok(not (d / ".task-pipeline" / "memory.json").exists(), "the old run's state stayed for the new run")
    moved = d / ".task-pipeline" / "runs" / "2026-11-29-x.memory.json"
    ok(moved.exists() and "w1" in moved.read_text(), "the old run's state was not archived beside it")
    ignore = (d / ".task-pipeline" / "runs" / ".gitignore").read_text()
    ok("*.memory.json" in ignore, "the archived state (workflow and lease ids) is not ignored by name")
    (d / ".task-pipeline" / "memory.json").write_text('{"workflowId": "w2"}', encoding="utf-8")
    with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as fh:
        fh.write("- stage: 10 acceptance \u2713\n")
    ok(tool(d, "start", "--topic", "third", session=ME).returncode == 0, "start after a linked run")
    second = d / ".task-pipeline" / "runs" / ("%s-next.memory.json" % today())
    ok(second.exists() and "w2" in second.read_text() and "w1" in moved.read_text(),
       "the second run's state overwrote the first or was not filed beside its own ledger")


def d3_start_refuses_an_open_run():
    d = project(OWNED + OPEN)
    r = tool(d, "start", "--topic", "second", session=OTHER)
    ok(r.returncode == 2 and "open" in r.stderr, f"start over an open run: {r.returncode} {r.stderr!r}")
    ok(ledger(d) == OWNED + OPEN, "an open run was moved without --archive-open")
    r = tool(d, "start", "--topic", "second", "--archive-open", session=OTHER)
    ok(r.returncode == 0, f"--archive-open: {r.returncode} {r.stderr!r}")
    archived = (d / ".task-pipeline" / "runs" / "2026-11-29-x.md").read_text(encoding="utf-8")
    ok(archived.startswith(OWNED + OPEN), "the open run was not archived verbatim")
    ok(re.search(r"^event: archived - not closed - session %s - %s$" % (OTHER, STAMP), archived, re.M),
       "the archived open run does not say it was filed unclosed, and by whom")


def d3_archive_never_overwrites():
    closed = OWNED + OPEN + "- stage: 10 acceptance \u2713\n"
    d = project(closed)
    (d / ".task-pipeline" / "runs").mkdir()
    (d / ".task-pipeline" / "runs" / "2026-11-29-x.md").write_text("older\n", encoding="utf-8")
    ok(tool(d, "start", "--topic", "y", session=ME).returncode == 0, "start with a name taken")
    names = sorted(p.name for p in (d / ".task-pipeline" / "runs").glob("*.md"))
    ok(names == sorted(["2026-11-29-x-2.md", "2026-11-29-x.md", "%s-y.md" % today()]), f"names: {names}")
    ok((d / ".task-pipeline" / "runs" / "2026-11-29-x.md").read_text() == "older\n", "an archive was overwritten")


def git(d, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=str(d),
                   check=True, capture_output=True)


def d3_a_tracked_ledger_is_refused_with_the_note():
    closed = OWNED + OPEN + "- stage: 10 acceptance \u2713\n"
    d = project(closed)
    git(d, "init", "-q")
    git(d, "add", "-f", ".task-pipeline/run.md")
    git(d, "commit", "-qm", "x")
    r = tool(d, "check")
    ok(r.returncode == 1 and "git rm --cached .task-pipeline/run.md" in r.stdout,
       f"check on a tracked ledger: {r.returncode} {r.stdout!r}")
    r = tool(d, "start", "--topic", "y", session=ME)
    ok(r.returncode == 3 and "git rm --cached" in r.stderr, f"start on a tracked ledger: {r.returncode} {r.stderr!r}")
    ok(ledger(d) == closed, "a tracked ledger was moved")
    ok(tool(d, "start", "--topic", "y", "--allow-tracked", session=ME).returncode == 0,
       "--allow-tracked did not let a host that commits its ledgers start")


# --- L2: an inherited ledger takes no hook line (dispatch copies, 2026-12-04) -----
#
# Switchboard removes a dispatch worktree only when `git status --porcelain` is empty.
# Hosts that track `.task-pipeline/run.md` (the layout before v1.119.0, no `owner:` line)
# had every dispatch session's end appended to the committed ledger, so no copy was
# ever clean: 29 copies and 5 GB on the Studio (docs/evidence/plans/
# 2026-12-04-dispatch-ledger-inherited.md).

NUDGE = ROOT / "plugins" / "task-pipeline" / "hooks" / "memory-nudge.sh"
LEGACY = HEAD + "\n## Log\n\n" + OPEN   # unowned, open, its last line a returned gate


def committed(text):
    d = project(text)
    git(d, "init", "-q")
    git(d, "add", "-f", ".task-pipeline/run.md")
    git(d, "commit", "-qm", "the host commits its ledger")
    return d


def porcelain(d):
    return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=str(d),
                          capture_output=True, text=True, check=True).stdout


def append(d, text):
    with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as fh:
        fh.write(text)


def l2_an_inherited_ledger_takes_no_event():
    for payload in (SUB, END, COMPACT, dict(END, session_id=OTHER),
                    {k: v for k, v in END.items() if k != "session_id"}):
        d = committed(LEGACY)
        out = hook(d, payload)
        ok(out == LEGACY, f"an inherited ledger took {payload['hook_event_name']}: {added(LEGACY, out)!r}")
        ok(porcelain(d) == "", f"the copy reads dirty after {payload['hook_event_name']}: {porcelain(d)!r}")


def l2_a_changed_tracked_ledger_still_takes_events():
    """A run in progress here has already appended to the committed ledger: its events
    are evidence, and the copy rightly stays dirty until the run commits them."""
    for staged in (False, True):
        d = committed(LEGACY)
        append(d, "stage: 4 plan - gate auto - verdict pass - 2026-11-29T10:02:00Z\n")
        if staged:
            git(d, "add", ".task-pipeline/run.md")
        for payload in (SUB, END, COMPACT):
            before = ledger(d)
            line = added(before, hook(d, payload))
            ok(line.startswith("event: ") and ("- session %s - " % ME) in line,
               f"a changed tracked ledger lost {payload['hook_event_name']} (staged={staged}): {line!r}")


def l2_an_owned_tracked_ledger_still_takes_events():
    d = committed(OWNED + OPEN)
    line = added(OWNED + OPEN, hook(d, END))
    ok(line.startswith("event: session-end") and ME in line,
       f"the owner's end on its committed ledger was dropped: {line!r}")
    d = committed(OWNED + OPEN)
    ok(hook(d, dict(END, session_id=OTHER)) == OWNED + OPEN, "another session wrote to an owned ledger")


def l2_an_ignored_ledger_is_written_as_before():
    for ignore in (True, False):
        d = project(LEGACY)
        git(d, "init", "-q")
        (d / ".gitignore").write_text(".task-pipeline/\n" if ignore else "other\n", encoding="utf-8")
        git(d, "add", ".gitignore")
        git(d, "commit", "-qm", "x")
        line = added(LEGACY, hook(d, END))
        ok(line.startswith("event: session-end") and ME in line,
           f"an {'ignored' if ignore else 'untracked'} unowned ledger was not written: {line!r}")


def l2_a_hidden_change_is_still_a_change():
    """skip-worktree or assume-unchanged keep `git status` quiet while a live run appends:
    the content is compared with HEAD's blob, so the run keeps its lines (blind review)."""
    for flag in ("--skip-worktree", "--assume-unchanged"):
        d = committed(LEGACY)
        git(d, "update-index", flag, ".task-pipeline/run.md")
        append(d, "stage: 4 plan - gate auto - verdict pass - 2026-11-29T10:02:00Z\n")
        before = ledger(d)
        line = added(before, hook(d, END))
        ok(line.startswith("event: session-end") and ME in line, f"{flag} hid a live run: {line!r}")


def l2_a_slow_git_never_costs_the_line():
    """SessionEnd hooks share 1.5 s. A git that hangs reads as doubt, and doubt writes."""
    d = committed(LEGACY)
    shim = pathlib.Path(tempfile.mkdtemp(prefix="tp-slowgit-"))
    _TREES.append(shim)
    (shim / "git").write_text("#!/bin/sh\nsleep 3\n", encoding="utf-8")
    (shim / "git").chmod(0o755)
    env = dict(env_for(d), PATH="%s:%s" % (shim, os.environ.get("PATH", "")))
    t0 = datetime.datetime.now()
    r = subprocess.run(["bash", str(HOOK)], input=json.dumps(END), env=env, capture_output=True, text=True,
                       timeout=60)
    took = (datetime.datetime.now() - t0).total_seconds()
    ok(r.returncode == 0 and took < 1.5, f"a slow git held the hook {took:.2f}s")
    ok(added(LEGACY, ledger(d)).startswith("event: session-end"), "a slow git lost the line")


def l2_a_dispatch_worktree_stays_clean():
    """The defect end to end: a worktree of a repository that commits an unowned ledger,
    a session that never ran that pipeline, every lifecycle event and a memory nudge."""
    base = committed(LEGACY)
    wt = pathlib.Path(tempfile.mkdtemp(prefix="tp-dispatch-")) / "copy"
    _TREES.append(wt.parent)
    git(base, "worktree", "add", "-q", "-b", "dispatch-x", str(wt))
    for payload in (SUB, COMPACT, END):
        hook(wt, dict(payload, session_id=OTHER))
    r = subprocess.run(["bash", str(NUDGE)], input='{"tool_name":"Bash"}', env=env_for(wt),
                       capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0 and r.stdout.strip() == "", f"the nudge spoke for an inherited run: {r.stdout[:120]!r}")
    ok(ledger(wt) == LEGACY, f"the copy's ledger changed: {added(LEGACY, ledger(wt))!r}")
    ok(porcelain(wt) == "", f"the dispatch copy reads dirty: {porcelain(wt)!r}")


def d3_check_counts_runs_in_one_file():
    one = OWNED + OPEN
    d = project(one)
    r = tool(d, "check")
    ok(r.returncode == 0 and "runs: 1" in r.stdout and ("owner: %s" % ME) in r.stdout
       and "state: open" in r.stdout, f"check on one run: {r.returncode} {r.stdout!r}")
    d = project(one + "\n" + HEAD + "\n" + HEAD)
    r = tool(d, "check")
    ok(r.returncode == 1 and "runs: 3" in r.stdout, f"check on three runs: {r.returncode} {r.stdout!r}")
    d = project(HEAD + OPEN)
    r = tool(d, "check")
    ok(r.returncode == 0 and "owner: none" in r.stdout and "ledger.py own" in r.stdout,
       f"check on an unowned run names the claim: {r.stdout!r}")


def d3_own_claims_for_a_successor():
    d = project(HEAD + OPEN)
    r = tool(d, "own", session=OTHER)
    ok(r.returncode == 0, f"own: {r.returncode} {r.stderr!r}")
    ok(re.search(r"^owner: session %s - %s$" % (OTHER, STAMP), ledger(d), re.M), "no owner line appended")
    ok("session %s" % OTHER in hook(d, dict(SUB, session_id=OTHER)), "the claimed run took no event")
    r = tool(d, "own")
    ok(r.returncode == 2, "own without a session id was accepted")
    r = tool(project(), "own", session=ME)
    ok(r.returncode == 2, "own with no ledger was accepted")


def d3_this_repository_ignores_the_archive():
    r = subprocess.run(["git", "check-ignore", "-q", ".task-pipeline/runs/2026-11-29-x.md"],
                       cwd=str(ROOT), capture_output=True)
    ok(r.returncode == 0, "the run archive is not git-ignored in this repository")


# --- TP-3: one ledger per run, run.md a pointer, spaced hyphens ---------------

def tp3_two_runs_two_ledgers():
    """The cycle v2 spec's row TP-3: two runs leave two files, each one run, and run.md
    names the second. An event of the second run never lands in the first."""
    d = project()
    ok(tool(d, "start", "--topic", "alpha", session=ME).returncode == 0, "first start")
    with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as fh:
        fh.write(OPEN + "- stage: 10 acceptance \u2713\n")
    r = tool(d, "start", "--topic", "beta", session=OTHER)
    ok(r.returncode == 0, f"second start: {r.returncode} {r.stderr!r}")
    runs = d / ".task-pipeline" / "runs"
    first, second = runs / ("%s-alpha.md" % today()), runs / ("%s-beta.md" % today())
    ok(sorted(p.name for p in runs.glob("*.md")) == sorted([first.name, second.name]),
       f"runs: {sorted(p.name for p in runs.glob('*.md'))}")
    for f in (first, second):
        t = f.read_text(encoding="utf-8")
        ok(t.count("\nRun: ") + t.startswith("Run: ") == 1, f"{f.name} holds more than one run")
    ok(os.readlink(d / ".task-pipeline" / "run.md") == "runs/" + second.name, "run.md does not name the second run")
    before_first = first.read_text(encoding="utf-8")
    hook(d, dict(SUB, session_id=OTHER))
    ok(first.read_text(encoding="utf-8") == before_first, "the second run's event reached the first run's file")
    ok("session %s" % OTHER in second.read_text(encoding="utf-8"), "the second run took no event")
    r = tool(d, "check")
    ok(r.returncode == 0 and ("pointer: runs/" + second.name) in r.stdout and "runs: 1" in r.stdout,
       f"check on the pointer: {r.returncode} {r.stdout!r}")


def tp3_a_same_day_topic_gets_its_own_file():
    d = project()
    for _ in range(2):
        ok(tool(d, "start", "--topic", "same", session=ME).returncode == 0, "start")
        with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as fh:
            fh.write("- stage: 10 acceptance \u2713\n")
    names = sorted(p.name for p in (d / ".task-pipeline" / "runs").glob("*.md"))
    ok(names == sorted(["%s-same.md" % today(), "%s-same-2.md" % today()]), f"names: {names}")


def tp3_an_open_linked_run_is_refused_then_filed_in_place():
    d = project()
    ok(tool(d, "start", "--topic", "open", session=ME).returncode == 0, "start")
    own = d / ".task-pipeline" / "runs" / ("%s-open.md" % today())
    r = tool(d, "start", "--topic", "next", session=OTHER)
    ok(r.returncode == 2 and "open" in r.stderr, f"start over an open linked run: {r.returncode} {r.stderr!r}")
    ok(os.readlink(d / ".task-pipeline" / "run.md") == "runs/" + own.name, "the pointer moved off an open run")
    r = tool(d, "start", "--topic", "next", "--archive-open", session=OTHER)
    ok(r.returncode == 0, f"--archive-open on a linked run: {r.returncode} {r.stderr!r}")
    ok(re.search(r"^event: archived - not closed - session %s - %s$" % (OTHER, STAMP),
                 own.read_text(encoding="utf-8"), re.M), "the open run's own file does not say it was filed unclosed")


def tp3_a_pointer_to_a_missing_run():
    d = project()
    (d / ".task-pipeline").mkdir()
    os.symlink("runs/gone.md", d / ".task-pipeline" / "run.md")
    r = tool(d, "check")
    ok(r.returncode == 1 and "missing" in r.stdout, f"check on a dangling pointer: {r.returncode} {r.stdout!r}")
    out = hook(d, SUB)
    ok(out is None and not (d / ".task-pipeline" / "runs" / "gone.md").exists(), "the hook created the missing run")
    r = tool(d, "start", "--topic", "fresh", session=ME)
    ok(r.returncode == 0 and os.readlink(d / ".task-pipeline" / "run.md") == "runs/%s-fresh.md" % today(),
       f"start over a dangling pointer: {r.returncode} {r.stderr!r}")


def tp3_the_template_carries_no_em_dash():
    text = TEMPLATE.read_text(encoding="utf-8")
    ok("\u2014" not in text, "templates/run.md carries an em dash (cycle v2 spec, TP-3: spaced hyphens)")
    block = text.split("## Lines", 1)[1].split("```", 2)[1]
    for line in block.splitlines():
        if re.match(r"^(stage|gate|iter|review|finding|round|finish):", line):
            ok(" - " in line, f"a line shape without the spaced hyphen: {line!r}")


def tp3_both_separators_parse():
    """Every ledger written before v1.119.0 uses the em dash: the readers take both."""
    sys.path.insert(0, str(SCRIPT.parent))
    try:
        import stage_checkpoint as sc
    finally:
        sys.path.pop(0)
    for sep in (" - ", " \u2014 "):
        line = sep.join(["stage: 9 Post-deploy", "gate auto", "verdict pass", "2026-11-29T10:00:00Z"])
        m = sc.STAGE.match(line)
        ok(m and m.groups() == ("9", "Post-deploy", "auto", "pass", "2026-11-29T10:00:00Z"),
           f"stage_checkpoint.py does not read {line!r}")
        ok(sc.MEMORY_EVENT.match("event: memory%swrote w1" % sep), f"memory event with {sep!r}")
        ok(sc.REVIEW.match(sep.join(["review: 6", "surface landing", "rounds 1", "returned", "2026-11-29T10:00Z"])),
           f"review line with {sep!r}")
    for line in TEMPLATE.read_text(encoding="utf-8").split("## Log", 1)[1].splitlines():
        if line.startswith("stage:"):
            ok(sc.STAGE.match(line), f"the template's own example does not parse: {line!r}")
    for verdict, want in (("pass", 0), ("fail", 2)):
        for sep in (" - ", " \u2014 "):
            d = project("Run: `x` \u00b7 2026-11-29\n" + sep.join(
                ["stage: 6 tests", "gate manual", "verdict " + verdict, "2026-11-29T10:00:00Z"]) + "\n")
            payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                       "tool_input": {"command": "git tag v1.0.0"}}
            r = subprocess.run(["bash", str(GATE)], input=json.dumps(payload), env=env_for(d),
                               capture_output=True, text=True, timeout=60)
            ok(r.returncode == want, f"release gate on verdict {verdict} with {sep!r}: exit {r.returncode}")



def tp3_the_checkpoint_follows_the_run_pointer():
    """`stage_checkpoint.py` refuses a ledger that is a link (two places for one run's
    state); the pointer `start` makes is the one it follows, with the state beside
    `run.md` as before, so the next `start` files it beside its own run (the r3 review)."""
    ck = SCRIPT.parent / "stage_checkpoint.py"

    def checkpoint(d, *args):
        return subprocess.run([sys.executable, str(ck), *args], cwd=str(d), env=env_for(d),
                              capture_output=True, text=True, timeout=60)
    d = project()
    ok(tool(d, "start", "--topic", "ckpt", session=ME).returncode == 0, "start")
    with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as fh:
        fh.write("stage: 0 Intake - gate manual - verdict pass - 2026-11-29T10:00:00Z\n")
    for args in (("state",), ("emit", "--project", "project:x"), ("record", "--unavailable", "no tools here")):
        r = checkpoint(d, *args)
        ok(r.returncode == 0, f"stage_checkpoint.py {args[0]} on the run pointer: {r.returncode} {r.stderr.strip()!r}")
    own = d / ".task-pipeline" / "runs" / ("%s-ckpt.md" % today())
    ok(re.search(r"^event: memory .*unavailable", own.read_text(encoding="utf-8"), re.M),
       "the memory line did not reach the run's own file")
    ok((d / ".task-pipeline" / "memory.json").exists() and not (own.parent / "memory.json").exists(),
       "the run's state is not beside run.md, its one place")
    with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as fh:
        fh.write("- stage: 10 acceptance \u2713\n")
    ok(tool(d, "start", "--topic", "after", session=ME).returncode == 0, "start after a checkpointed run")
    ok((own.parent / ("%s-ckpt.memory.json" % today())).exists(), "the state was not filed beside its run")
    # Any other link is still refused, and so is a second state beside the target.
    other = project()
    (other / ".task-pipeline").mkdir()
    (other / "elsewhere.md").write_text(OWNED + OPEN, encoding="utf-8")
    os.symlink("../elsewhere.md", other / ".task-pipeline" / "run.md")
    r = checkpoint(other, "state")
    ok(r.returncode != 0 and "alias" in r.stderr, f"a link outside runs/ was followed: {r.returncode} {r.stderr!r}")
    two = project()
    ok(tool(two, "start", "--topic", "two", session=ME).returncode == 0, "start")
    (two / ".task-pipeline" / "runs" / "memory.json").write_text("{}", encoding="utf-8")
    r = checkpoint(two, "state")
    ok(r.returncode != 0 and "reconcile" in r.stderr, f"two places for one run's state: {r.returncode} {r.stderr!r}")


def tp3_only_the_run_pointer_is_a_pointer():
    """A link made by hand to anywhere else is read and filed as a ledger that is a file,
    its target untouched; a `runs/` that is itself a link makes no pointer (r3 review)."""
    d = project()
    (d / ".task-pipeline").mkdir()
    (d / "docs").mkdir()
    outside = d / "docs" / "ledger.md"
    closed = OWNED + OPEN + "- stage: 10 acceptance \u2713\n"
    outside.write_text(closed, encoding="utf-8")
    os.symlink("../docs/ledger.md", d / ".task-pipeline" / "run.md")
    (d / ".task-pipeline" / "memory.json").write_text('{"workflowId": "w9"}', encoding="utf-8")
    r = tool(d, "start", "--topic", "new", session=ME)
    ok(r.returncode == 0, f"start over a hand-made link: {r.returncode} {r.stderr!r}")
    runs = d / ".task-pipeline" / "runs"
    ok((runs / "2026-11-29-x.md").read_text(encoding="utf-8") == closed, "the linked run was not filed under runs/")
    ok((runs / "2026-11-29-x.memory.json").exists() and not (d / "docs" / "ledger.memory.json").exists(),
       "the state went beside an outside target")
    ok(outside.read_text(encoding="utf-8") == closed, "the outside target was changed")
    ok(os.readlink(d / ".task-pipeline" / "run.md") == "runs/%s-new.md" % today(), "no pointer to the new run")
    e = project()
    (e / ".task-pipeline").mkdir()
    (e / "elsewhere").mkdir()
    (e / "elsewhere" / "a.md").write_text(OWNED + OPEN, encoding="utf-8")
    os.symlink("../elsewhere", e / ".task-pipeline" / "runs")
    os.symlink("runs/a.md", e / ".task-pipeline" / "run.md")
    r = tool(e, "check")
    ok("pointer: none" in r.stdout, f"a linked runs/ made a pointer: {r.stdout!r}")
    r = tool(e, "start", "--topic", "z", "--archive-open", session=ME)
    ok(r.returncode == 2 and sorted(p.name for p in (e / "elsewhere").iterdir()) == ["a.md"],
       f"start wrote through a linked runs/: {r.returncode} {sorted(p.name for p in (e / 'elsewhere').iterdir())}")
    # A pointer-shaped link whose target is itself a link out of the project is no pointer
    # for either script; the outside file and the state stay where they are.
    f = project()
    (f / ".task-pipeline" / "runs").mkdir(parents=True)
    (f / "docs").mkdir()
    (f / "docs" / "out.md").write_text(OWNED + OPEN, encoding="utf-8")
    os.symlink("../../docs/out.md", f / ".task-pipeline" / "runs" / "a.md")
    os.symlink("runs/a.md", f / ".task-pipeline" / "run.md")
    ok("pointer: none" in tool(f, "check").stdout, "a linked target made a pointer")
    ok(tool(f, "start", "--topic", "n", "--archive-open", session=ME).returncode == 0, "start over a linked target")
    ok((f / "docs" / "out.md").read_text(encoding="utf-8") == OWNED + OPEN and
       not (f / "docs" / "out.memory.json").exists(), "start wrote outside the project through a linked target")
    # The two scripts read one rule: a spelling of the same link is a pointer to both.
    ck = SCRIPT.parent / "stage_checkpoint.py"
    for prefix in ("./runs/", "runs//"):
        g = project()
        ok(tool(g, "start", "--topic", "b", session=ME).returncode == 0, "start")
        link = g / ".task-pipeline" / "run.md"
        name = os.path.basename(os.readlink(link))
        os.remove(link)
        os.symlink(prefix + name, link)
        r = tool(g, "check")
        ok(("pointer: runs/" + name) in r.stdout, f"{prefix!r}: ledger.py reads no pointer: {r.stdout!r}")
        r = subprocess.run([sys.executable, str(ck), "state"], cwd=str(g), env=env_for(g),
                           capture_output=True, text=True, timeout=60)
        ok(r.returncode == 0, f"{prefix!r}: the checkpoint refuses what ledger.py follows: {r.stderr!r}")
    # Wherever `--ledger` puts the link, the two scripts agree (the r3-4 review).
    h = project()
    ok(tool(h, "start", "--topic", "w", session=ME).returncode == 0, "start")
    for cwd, path in ((h / ".task-pipeline", "run.md"), (h, ".task-pipeline/run.md")):
        r = subprocess.run([sys.executable, str(ck), "state", "--ledger", path], cwd=str(cwd), env=env_for(h),
                           capture_output=True, text=True, timeout=60)
        ok(r.returncode == 0, f"the checkpoint refused the pointer given as {path!r} from {cwd.name}: {r.stderr!r}")
    elsewhere = project()
    led = elsewhere / "notes" / "run.md"
    ok(tool(elsewhere, "start", "--topic", "e", "--ledger", str(led), session=ME).returncode == 0, "start elsewhere")
    ok(("pointer: runs/") in tool(elsewhere, "check", "--ledger", str(led)).stdout, "no pointer elsewhere")
    r = subprocess.run([sys.executable, str(ck), "state", "--ledger", str(led)],
                       cwd=str(elsewhere), env=env_for(elsewhere), capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0, f"the checkpoint refused ledger.py's pointer elsewhere: {r.stderr!r}")
    d2 = project()
    (d2 / ".task-pipeline").mkdir()
    (d2 / "adir").mkdir()
    os.symlink("../adir", d2 / ".task-pipeline" / "run.md")
    ok(tool(d2, "check").returncode == 1, "check on a link to a folder")
    r = tool(d2, "start", "--topic", "q", session=ME)
    ok(r.returncode == 2 and "Traceback" not in r.stderr, f"start on a link to a folder: {r.returncode} {r.stderr[-200:]!r}")
    ck = SCRIPT.parent / "stage_checkpoint.py"
    r = subprocess.run([sys.executable, str(ck), "state"], cwd=str(e), env=env_for(e),
                       capture_output=True, text=True, timeout=60)
    ok(r.returncode != 0 and "alias" in r.stderr, f"the checkpoint followed a linked runs/: {r.returncode} {r.stderr!r}")


def main():
    for case in (d1_owner_writes_with_its_session_id, d1_another_session_writes_nothing,
                 d1_an_unowned_ledger_is_written_as_before_attributed, d1_the_template_s_example_owns_nothing,
                 d1_payload_without_session_writes_nothing, d1_payload_text_cannot_forge_the_session_field,
                 d1_the_last_owner_line_wins, d1_payload_text_cannot_break_the_grammar,
                 d1_session_id_is_sanitised, d1_no_ledger_no_file,
                 d2_every_closed_spelling_closes, d2_open_spellings_stay_open,
                 d2_closure_is_read_from_the_current_run_only, d2_nothing_that_closed_before_opens_now,
                 d2_an_unclosed_fence_hides_nothing, d2_a_quoted_run_header_starts_no_run,
                 d2_prose_starting_run_is_no_header, d3_a_tracked_state_is_left_in_place,
                 d3_an_existing_runs_ignore_gains_the_state_entry,
                 d3_start_seeds_an_owned_ledger, d3_start_needs_a_session,
                 d3_start_archives_a_closed_run, d3_start_files_the_run_state_with_its_ledger,
                 d3_start_refuses_an_open_run,
                 d3_archive_never_overwrites, d3_a_tracked_ledger_is_refused_with_the_note,
                 d3_check_counts_runs_in_one_file, d3_own_claims_for_a_successor,
                 d3_this_repository_ignores_the_archive,
                 tp3_two_runs_two_ledgers, tp3_a_same_day_topic_gets_its_own_file,
                 tp3_an_open_linked_run_is_refused_then_filed_in_place, tp3_a_pointer_to_a_missing_run,
                 tp3_the_template_carries_no_em_dash, tp3_both_separators_parse,
                 tp3_the_checkpoint_follows_the_run_pointer, tp3_only_the_run_pointer_is_a_pointer,
                 l2_an_inherited_ledger_takes_no_event, l2_a_changed_tracked_ledger_still_takes_events,
                 l2_an_owned_tracked_ledger_still_takes_events, l2_an_ignored_ledger_is_written_as_before,
                 l2_a_hidden_change_is_still_a_change, l2_a_slow_git_never_costs_the_line,
                 l2_a_dispatch_worktree_stays_clean):
        case()
    print(f"PASS: ledger.py and run-lifecycle.sh - {CASES} cases")


class LedgerSuite(unittest.TestCase):
    """The same cases under unittest, so `python3 -m unittest test/ledger_test.py` (the
    cycle v2 spec's acceptance command) runs them. The spec's four named checks are their
    own tests; the full suite is one more. A failed case exits the run, so `ok` raises
    here instead."""

    def setUp(self):
        global ok

        def raising(cond, what):
            global CASES
            CASES += 1
            if not cond:
                raise AssertionError(what)
        self._ok, ok = ok, raising

    def tearDown(self):
        global ok
        ok = self._ok

    def test_foreign_session_writes_nothing(self):
        d1_another_session_writes_nothing()

    def test_a_bullet_line_closes(self):
        d2_every_closed_spelling_closes()

    def test_two_runs_two_ledgers(self):
        tp3_two_runs_two_ledgers()

    def test_no_em_dash_in_the_template(self):
        tp3_the_template_carries_no_em_dash()

    def test_a_dispatch_worktree_stays_clean(self):
        l2_a_dispatch_worktree_stays_clean()

    def test_every_case(self):
        main()


if __name__ == "__main__":
    main()
