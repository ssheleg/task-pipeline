#!/usr/bin/env python3
"""memory-nudge.sh — a returned gate with no workflow-memory line is reminded once (R11).

Runs the real hook as a process against a temp project. Every tree goes at exit.
"""
import atexit
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "plugins" / "task-pipeline" / "hooks" / "memory-nudge.sh"
_TREES = []
atexit.register(lambda: [shutil.rmtree(t, ignore_errors=True) for t in _TREES])
CASES = 0


def ok(cond, what):
    global CASES
    CASES += 1
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)


def project(ledger_text=None):
    d = pathlib.Path(tempfile.mkdtemp(prefix="tp-nudge-"))
    _TREES.append(d)
    if ledger_text is not None:
        (d / ".task-pipeline").mkdir()
        (d / ".task-pipeline" / "run.md").write_text(ledger_text, encoding="utf-8")
    return d


def hook(d):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(d))
    r = subprocess.run(["bash", str(HOOK)], input='{"tool_name":"Bash"}', env=env,
                       capture_output=True, text=True, timeout=60)
    ok(r.returncode == 0, f"the hook never blocks (exit {r.returncode})")
    return r.stdout.strip()


HEAD = "# Run ledger\n\nRun: `x` · started `2026-10-12`\n\n## Log\n\n"
STAGE = "stage: 3 Spec — gate manual — verdict pass — 2026-10-12T10:00Z\n"


def main():
    ok(hook(project()) == "", "no ledger: silent")
    ok(hook(project(HEAD)) == "", "no stage line yet: silent")
    d = project(HEAD + STAGE)
    out = hook(d)
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    ok("stage 3" in ctx and "stage_checkpoint.py" in ctx, "a returned gate without memory is reminded")
    ok(hook(d) == "", "once per stage line, never again for the same line")
    (d / ".task-pipeline" / "run.md").write_text(
        HEAD + STAGE + "event: memory — unavailable — no tools — 2026-10-12T10:01Z\n", encoding="utf-8")
    ok(hook(d) == "", "a memory line after the stage: silent")
    with (d / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as f:
        f.write("stage: 4 Plan — gate manual — verdict pass — 2026-10-12T11:00Z\n")
    ok("stage 4" in hook(d), "the next returned gate is reminded")
    # A profile's stage ids need not be numbers (the hub's run ledger takes any \S+ id).
    s = project(HEAD + "stage: spec Spec — gate manual — verdict pass — 2026-10-12T12:00Z\n")
    ok("stage spec" in hook(s), "a non-numeric stage id is reminded too")
    # A run that recorded memory unavailable FOR THE RUN is not nudged again.
    ck = ROOT / "plugins" / "task-pipeline" / "skills" / "task-pipeline" / "scripts" / "stage_checkpoint.py"
    r = project(HEAD + STAGE)
    first = json.loads(hook(r))["hookSpecificOutput"]["additionalContext"]
    ok("project-observatory-dashboard" in first, "the first nudge of a run says where Observatory comes from")
    ok("--for-run" in first, "the nudge names the run-level answer")
    subprocess.run([sys.executable, str(ck), "record", "--unavailable", "no Observatory here", "--for-run"],
                   cwd=r, check=True, capture_output=True)
    for n in (4, 5, 6):
        with (r / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as f:
            f.write(f"stage: {n} S — gate auto — verdict pass — 2026-10-12T1{n}:00Z\n")
        ok(hook(r) == "", f"after record --unavailable --for-run, stage {n} is not nudged")
    subprocess.run([sys.executable, str(ck), "record", "--answer", "-"], cwd=r, check=True,
                   capture_output=True, text=True,
                   input=json.dumps({"workflowId": "wf:1", "stepId": "stage-6", "checkpoint": {"revision": 1}}))
    with (r / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as f:
        f.write("stage: 7 S — gate auto — verdict pass — 2026-10-12T17:00Z\n")
    again = json.loads(hook(r))["hookSpecificOutput"]["additionalContext"]
    ok("stage 7" in again, "a later answer clears the marker and the next gate is nudged")
    ok("project-observatory-dashboard" not in again, "the install pointer is printed once per run")
    (r / ".task-pipeline" / "memory.json").write_text("{not json", encoding="utf-8")
    with (r / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as f:
        f.write("stage: 8 S — gate auto — verdict pass — 2026-10-12T18:00Z\n")
    ok("stage 8" in hook(r), "an unreadable marker file nudges as before, never blocks")
    # The marker belongs to the run that wrote it: a new run (another `Run:` line) is nudged,
    # with the Observatory pointer, even when an old marker is still on disk.
    m = project(HEAD.replace("Run: `x`", "Run: `run-a`") + STAGE)
    hook(m)
    subprocess.run([sys.executable, str(ck), "record", "--unavailable", "no Observatory", "--for-run"],
                   cwd=m, check=True, capture_output=True)
    (m / ".task-pipeline" / "run.md").write_text(
        HEAD.replace("Run: `x`", "Run: `run-b`") + STAGE.replace("stage: 3", "stage: 1"), encoding="utf-8")
    fresh_run = hook(m)
    ok(fresh_run != "" and "stage 1" in fresh_run and "project-observatory-dashboard" in fresh_run,
       "a marker written under Run a does not silence Run b: nudged, with the pointer")
    # Keyed on the run's topic and start date, as the pointer is: the same topic started
    # again on another date is a new run, nudged with the pointer even though an old
    # marker matches its topic.
    q = project(HEAD.replace("Run: `x`", "Run: `same` · started `2026-10-12`") + STAGE)
    hook(q)
    subprocess.run([sys.executable, str(ck), "record", "--unavailable", "no Observatory", "--for-run"],
                   cwd=q, check=True, capture_output=True)
    (q / ".task-pipeline" / "run.md").write_text(
        HEAD.replace("Run: `x`", "Run: `same` · started `2026-10-13`") + STAGE.replace("stage: 3", "stage: 2"),
        encoding="utf-8")
    again_run = hook(q)
    ok("stage 2" in again_run and "project-observatory-dashboard" in again_run,
       "the same topic with a new start date is a new run: nudged, with the pointer")
    # A same-day restart: the ledger is reseeded with an identical `Run:` line. The old marker's
    # own ledger line is gone with the old ledger, so the marker is not this run's: nudged.
    line_run = "Run: `restart` · started `2026-10-13` · module map: none"
    rs = project(HEAD.replace("Run: `x`", line_run) + STAGE)
    hook(rs)
    subprocess.run([sys.executable, str(ck), "record", "--unavailable", "no Observatory", "--for-run"],
                   cwd=rs, check=True, capture_output=True)
    (rs / ".task-pipeline" / "run.md").write_text(HEAD.replace("Run: `x`", line_run)
                                                  + STAGE.replace("stage: 3", "stage: 0"), encoding="utf-8")
    ok("stage 0" in hook(rs), "a ledger reseeded the same day with the same Run: line is nudged again")
    # Filling in the module-map field mid-run is the same run: the marker still holds.
    mm = project(HEAD.replace("Run: `x`", "Run: `mapped` · started `2026-10-13` · module map: none") + STAGE)
    hook(mm)
    subprocess.run([sys.executable, str(ck), "record", "--unavailable", "no Observatory", "--for-run"],
                   cwd=mm, check=True, capture_output=True)
    led = mm / ".task-pipeline" / "run.md"
    led.write_text(led.read_text(encoding="utf-8").replace("module map: none", "module map: `docs/map.md`")
                   + "stage: 4 Plan — gate manual — verdict pass — 2026-10-13T11:00Z\n", encoding="utf-8")
    ok(hook(mm) == "", "changing only the module-map field mid-run keeps the marker: silent")
    # B-310: the scripts directory comes from ${BASH_SOURCE[0]} without `cd`/`dirname`. The
    # run marker is read through stage_checkpoint.py from there, so a hook started by a
    # relative path or a bare name must still honour it: a fresh stage line stays silent.
    rel = project(HEAD + STAGE)
    hook(rel)
    subprocess.run([sys.executable, str(ck), "record", "--unavailable", "no Observatory", "--for-run"],
                   cwd=rel, check=True, capture_output=True)
    for n, (argv0, cwd) in enumerate(((HOOK.name, HOOK.parent),
                                      (f"hooks/{HOOK.name}", HOOK.parent.parent)), start=4):
        with (rel / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as f:
            f.write(f"stage: {n} S — gate auto — verdict pass — 2026-10-12T1{n}:00Z\n")
        r2 = subprocess.run(["bash", argv0], input='{"tool_name":"Bash"}', cwd=cwd,
                            env=dict(os.environ, CLAUDE_PROJECT_DIR=str(rel)),
                            capture_output=True, text=True, timeout=60)
        ok(r2.returncode == 0 and r2.stdout.strip() == "",
           f"started as `bash {argv0}`, the hook honours the run marker (got {r2.stdout.strip()[:80]!r})")
    # Dispatch copies (2026-12-04, docs/evidence/plans/2026-12-04-dispatch-ledger-inherited.md):
    # a worktree that only inherited a committed ledger is not running that pipeline. No
    # reminder, and no file: an untracked marker kept Switchboard from removing the copy.
    def git(d, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=str(d),
                       check=True, capture_output=True)

    def porcelain(d):
        return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=str(d),
                              capture_output=True, text=True, check=True).stdout

    inh = project(HEAD + STAGE)
    git(inh, "init", "-q")
    git(inh, "add", "-f", ".task-pipeline/run.md")
    git(inh, "commit", "-qm", "the host commits its ledger")
    ok(hook(inh) == "", "an inherited ledger (tracked, unchanged) is not nudged")
    ok(porcelain(inh) == "", f"an inherited ledger's nudge left files: {porcelain(inh)!r}")
    # Once this tree changes it, a run is under way here: nudged as before.
    with (inh / ".task-pipeline" / "run.md").open("a", encoding="utf-8") as f:
        f.write("stage: 4 Plan — gate manual — verdict pass — 2026-10-12T11:00Z\n")
    ok("stage 4" in hook(inh), "a tracked ledger this tree changed is nudged")
    # A live run's markers stay out of `git status`: they live in the git dir, per worktree.
    live = project(HEAD + STAGE)
    git(live, "init", "-q")
    (live / ".gitignore").write_text(".task-pipeline/run.md\n", encoding="utf-8")
    git(live, "add", ".gitignore")
    git(live, "commit", "-qm", "x")
    ok("stage 3" in hook(live), "a live run in a checkout is nudged")
    ok(porcelain(live) == "", f"the nudge's markers show in git status: {porcelain(live)!r}")
    ok(not list((live / ".task-pipeline").glob(".memory-*")), "markers still written into the working tree")
    ok(hook(live) == "", "the marker in the git dir still holds: once per stage line")
    # Two ledgers in one checkout (sibling projects) keep their own markers (blind review:
    # a,a,b,a,b spoke on every switch when the git-dir marker was one file).
    mono = pathlib.Path(tempfile.mkdtemp(prefix="tp-nudge-mono-"))
    _TREES.append(mono)
    git(mono, "init", "-q")
    for sub in ("a", "b"):
        (mono / sub / ".task-pipeline").mkdir(parents=True)
        (mono / sub / ".task-pipeline" / "run.md").write_text(HEAD + STAGE, encoding="utf-8")
    (mono / ".gitignore").write_text("run.md\n", encoding="utf-8")
    spoke = [hook(mono / s) != "" for s in ("a", "a", "b", "a", "b")]
    ok(spoke == [True, False, True, False, False], f"two ledgers in one checkout share a marker: {spoke}")
    ok(porcelain(mono) == "?? .gitignore\n", f"the markers show in git status: {porcelain(mono)!r}")
    # Reached through a link outside the plugin, the hook finds no scripts: it must not
    # run a project's own ledger.py in their place.
    host = project(HEAD + STAGE)
    (host / "ledger.py").write_text("print('HOST-LEDGER-RAN')\ninherited = lambda p: True\n", encoding="utf-8")
    elsewhere = pathlib.Path(tempfile.mkdtemp(prefix="tp-nudge-link-"))
    _TREES.append(elsewhere)
    (elsewhere / "nudge.sh").symlink_to(HOOK)
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"}
    r3 = subprocess.run(["bash", str(elsewhere / "nudge.sh")], input='{"tool_name":"Bash"}', cwd=str(host),
                        env=dict(env, CLAUDE_PROJECT_DIR=str(host)), capture_output=True, text=True, timeout=60)
    ok(r3.returncode == 0 and "HOST-LEDGER-RAN" not in r3.stdout,
       f"a project's own ledger.py answered for the plugin's: {r3.stdout[:120]!r}")
    print(f"PASS: memory-nudge.sh — {CASES} cases")


if __name__ == "__main__":
    main()
