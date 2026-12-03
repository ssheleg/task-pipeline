"""A long test run's lifeline (backlog B-332): the shared host's slot, and its session.

Two failures, one helper, for the runners that plant mutations for minutes to hours
(`test/negatives.py`, `test/certify_mutations.py`):

  * **Admission.** The npm scripts already open with `resource_guard.py heavy`, which
    refuses a heavy suite on the shared build host outside its queue's slot. A direct
    `python3 test/negatives.py` skipped that line. The runner now asks the same
    guard itself before it locks or copies anything: on the shared host outside the
    slot it exits 6 and prints the slot command to run instead; anywhere else it goes.
    One rule and one implementation: `heavy()` decides, this only calls it.
  * **Lineage.** A run whose session died kept running as launchd's child for four
    hours, planting copies nobody would read (2026-12-03). The runner now records its
    ancestors when it starts and stops itself when the lineage breaks: its parent
    changed (the parent died and the process was re-parented, to launchd or init or a
    subreaper), or an ancestor recorded at the start is gone (the session died above a
    wrapper that is itself still alive, such as the slot client). A process started
    with pid 1 as its parent (a container's init) is not an orphan: only a CHANGE
    counts. When it stops, it signals its own descendants, runs the registered exit
    handlers (which remove its copies) and exits 3.

Stdlib only, macOS and Linux. `ps` missing: the lineage falls back to the parent
check alone, which still catches the case that happened.
"""
import atexit
import importlib.util
import os
import signal
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "plugins", "task-pipeline", "skills", "task-pipeline",
                     "scripts", "resource_guard.py")
EX_ORPHANED = 3
POLL_S = 5.0
PS_ENV = dict(os.environ, LC_ALL="C", LANG="C", TZ="UTC")


def admit(command, kind="build"):
    """(code, message) from `resource_guard.heavy`: 0 go, 6 refused outside the slot.

    The guard file missing is a broken checkout, not a pass: it is reported as 2.
    """
    if not os.path.isfile(GUARD):
        return 2, "run_lifeline: %s is missing, so the slot cannot be checked" % GUARD
    spec = importlib.util.spec_from_file_location("tp_resource_guard", GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    return guard.heavy(kind, list(command))


def process_table():
    """{pid: (ppid, start)} for every process, or None when `ps` cannot be read.

    `lstart` survives an exec, so a recorded ancestor that exec'd is still itself,
    and a reused pid carries another start time.
    """
    try:
        out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,lstart="], env=PS_ENV,
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    table = {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), parts[2].strip())
    return table or None


def lineage(table, pid):
    """[(pid, start)] of every ancestor above `pid`, pid 1 and below excluded."""
    out, seen = [], {pid}
    p = pid
    while table and p in table:
        p = table[p][0]
        if p <= 1 or p in seen or p not in table:
            break
        seen.add(p)
        out.append((p, table[p][1]))
    return out


def orphaned(start_ppid, now_ppid, line, table):
    """The reason this run lost its session, or None. Pure: fed, never reads."""
    if now_ppid != start_ppid:
        return "the parent %d is gone (now %d)" % (start_ppid, now_ppid)
    if table is None:
        return None
    for pid, start in line:
        if pid not in table or table[pid][1] != start:
            return "the ancestor %d recorded at the start is gone" % pid
    return None


def descendants(table, pid):
    """Every pid below `pid` in the table, children first."""
    kids = {}
    for p, (pp, _start) in (table or {}).items():
        kids.setdefault(pp, []).append(p)
    out, todo = [], list(kids.get(pid, []))
    while todo:
        p = todo.pop(0)
        if p not in out and p != pid:
            out.append(p)
            todo.extend(kids.get(p, []))
    return out


def stop_self(why, before=None, grace=2.0):
    """Stop this run: `before()`, TERM then KILL its descendants, exit handlers, exit 3."""
    print("ORPHANED: %s; this run stops its children, removes its copies and exits %d"
          % (why, EX_ORPHANED), file=sys.stderr, flush=True)
    try:
        if before is not None:
            before()
    except Exception as exc:  # noqa: BLE001  stopping must not fail on a cleanup step
        print("ORPHANED: a cleanup step failed (%s)" % exc, file=sys.stderr, flush=True)
    me = os.getpid()
    kids = descendants(process_table(), me)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        for p in kids:
            try:
                os.kill(p, sig)
            except (ProcessLookupError, PermissionError):
                pass
        if sig == signal.SIGTERM and kids:
            time.sleep(grace)
    try:
        atexit._run_exitfuncs()
    finally:
        os._exit(EX_ORPHANED)


def watch(before=None, poll_s=None):
    """Start the watcher thread; returns an Event that ends it. Called once per run."""
    poll_s = float(os.environ.get("TASK_PIPELINE_LIFELINE_POLL_S") or poll_s or POLL_S)
    start_ppid = os.getppid()
    line = lineage(process_table(), os.getpid())
    done = threading.Event()

    def loop():
        while not done.wait(poll_s):
            why = orphaned(start_ppid, os.getppid(), line,
                           process_table() if line else None)
            if why:
                stop_self(why, before)
                return

    threading.Thread(target=loop, name="run-lifeline", daemon=True).start()
    return done
