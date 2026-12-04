#!/usr/bin/env python3
"""The long runners' lifeline, both halves (backlog B-332).

1. **Admission.** `test/negatives.py` and `test/certify_mutations.py`, started
   directly on the shared build host outside its queue's slot, refuse with exit 6
   and the slot command BEFORE they lock, copy or plant anything; inside the slot or
   on another host they go. The host and the slot are simulated through the guard's
   own seams (`RESOURCE_GUARD_HOSTNAME`, `STUDIO_SLOT_KIND`,
   `RESOURCE_GUARD_ANCESTRY_STOP`), so the case reads the same on every machine.
2. **Lineage.** Real processes: a run whose parent dies, and a run whose session dies
   above a wrapper that stays alive, each stop within seconds, take their child
   process with them, run their exit handlers and exit 3. A run whose session is
   alive is left alone.

    python3 test/lifeline_test.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_lifeline                                                  # noqa: E402
import negatives                                                     # noqa: E402
import certify_mutations                                             # noqa: E402

CASES = []


def case(name, got, want):
    CASES.append((name, got, want))


# ---- pure: the lineage reading ------------------------------------------------
T = {50: (1, "a"), 60: (50, "b"), 70: (60, "c"), 80: (70, "d"), 81: (80, "e"), 82: (81, "f")}
case("the lineage lists every ancestor above the run, pid 1 excluded",
     run_lifeline.lineage(T, 80), [(70, "c"), (60, "b"), (50, "a")])
case("descendants are found below the run, grandchildren too",
     sorted(run_lifeline.descendants(T, 80)), [81, 82])
O = run_lifeline.orphaned
case("a run started under pid 1 (a container's init) is not an orphan",
     O(1, 1, [], None), None)
case("a live parent and a whole lineage: not an orphan",
     O(70, 70, [(70, "c"), (60, "b")], {70: (60, "c"), 60: (50, "b")}), None)
case("a changed parent is an orphan",
     O(70, 1, [(70, "c")], None) is not None, True)
case("an ancestor gone above a live parent is an orphan",
     O(70, 70, [(70, "c"), (60, "b")], {70: (60, "c")}) is not None, True)
case("a reused pid (another start time) counts as gone",
     O(70, 70, [(70, "c"), (60, "b")], {70: (60, "c"), 60: (50, "later")}) is not None, True)
case("no process table: the parent check alone decides",
     O(70, 70, [(70, "c"), (60, "b")], None), None)


# ---- admission: refused before the lock, on the shared host outside the slot -----
class _Reached(Exception):
    """Not an OSError or RuntimeError: negatives.main() reports those as refusals."""


def _env(host, slot=None):
    env = {k: v for k, v in os.environ.items()
           if k not in ("STUDIO_AGENT_ON_HOST", "STUDIO_SLOT_KIND", "TASK_PIPELINE_STUDIO_HOSTS")}
    env.update(RESOURCE_GUARD_HOSTNAME=host, TASK_PIPELINE_STUDIO_HOSTS="sharedhost",
               # The ancestry walk stops at this test's parent, so a test that itself
               # runs inside a real slot still reads as outside it.
               RESOURCE_GUARD_ANCESTRY_STOP=str(os.getppid()))
    if slot:
        env["STUDIO_SLOT_KIND"] = slot
    return env


def _negatives(host, slot, *args):
    fixture = [("001-alpha.sh", "Negative self-test (alpha)", "")]
    out = StringIO()
    with patch.dict(os.environ, _env(host, slot), clear=True), \
            patch.object(negatives, "scan", return_value=(fixture, [])), \
            patch.object(negatives, "MIN_EXPECTED", 1), \
            patch.object(negatives, "acquire_scratch_lock", side_effect=_Reached()), \
            redirect_stdout(out), redirect_stderr(StringIO()):
        try:
            code = negatives.main(["negatives.py", *args])
        except _Reached:
            return "lock", ""
    return code, out.getvalue()


code, text = _negatives("sharedhost", None, "-k", "alpha")
case("negatives.py on the shared host outside the slot exits 6 before the lock", code, 6)
case("…and prints the slot command that runs it instead",
     "studio slot build -- python3 test/negatives.py -k alpha" in text, True)
case("negatives.py inside the build slot reaches the lock",
     _negatives("sharedhost", "build", "-k", "alpha")[0], "lock")
case("negatives.py on another host reaches the lock",
     _negatives("elsewhere", None, "-k", "alpha")[0], "lock")
case("a listing plants nothing and is never refused",
     _negatives("sharedhost", None, "--list")[0], "lock")


def _certify(host, slot):
    calls = []
    with patch.dict(os.environ, _env(host, slot), clear=True), \
            patch.object(sys, "argv", ["certify_mutations.py", "-k", "blind"]), \
            patch.object(certify_mutations, "run_suite", side_effect=_Reached()), \
            patch.object(run_lifeline, "watch", side_effect=lambda **kw: calls.append(kw)), \
            redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        try:
            return certify_mutations.main(), len(calls)
        except _Reached:
            return "copy", len(calls)


case("certify_mutations.py on the shared host outside the slot exits 6 before a copy",
     _certify("sharedhost", None), (6, 0))
case("certify_mutations.py inside the slot starts its lifeline, then copies",
     _certify("sharedhost", "build"), ("copy", 1))


# ---- lineage: real processes ----------------------------------------------------
RUNNER = r'''
import atexit, os, subprocess, sys, time
sys.path.insert(0, sys.argv[1])
import run_lifeline
copy = sys.argv[2]
open(copy, "w").write("a copy the run must remove")
atexit.register(os.remove, copy)
kid = subprocess.Popen(["sleep", "120"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open(copy + ".kid", "w").write(str(kid.pid))
run_lifeline.watch(poll_s=0.2)
time.sleep(float(sys.argv[3]))
'''
# argv: runner, testdir, copy, seconds, log, mode. `exit` leaves at once; `wrap`
# starts a wrapper that waits on the runner and records its exit code, then leaves.
PARENT = r'''
import subprocess, sys, time
runner, testdir, copy, seconds, log, mode = sys.argv[1:7]
cmd = [sys.executable, runner, testdir, copy, seconds]
if mode == "wrap":
    cmd = [sys.executable, "-c",
           "import subprocess,sys; r=subprocess.call(sys.argv[2:], stderr=open(sys.argv[1], 'w'));"
           "open(sys.argv[1] + '.code', 'w').write(str(r))", log] + cmd
    p = subprocess.Popen(cmd)
else:
    p = subprocess.Popen(cmd, stderr=open(log, "w"))
open(copy + ".pid", "w").write(str(p.pid))
time.sleep(1.5)   # let the run record its lineage, then the session dies
'''


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout
    return bool(out.strip()) and not out.strip().startswith("Z")


def _wait_gone(pids, limit=20.0):
    stop = time.monotonic() + limit
    while time.monotonic() < stop:
        if not any(_alive(p) for p in pids):
            return True
        time.sleep(0.2)
    return False


def _orphan_run(folder, mode):
    runner = os.path.join(folder, "runner.py")
    parent = os.path.join(folder, "parent.py")
    open(runner, "w").write(RUNNER)
    open(parent, "w").write(PARENT)
    copy, log = os.path.join(folder, "copy-" + mode), os.path.join(folder, mode + ".log")
    subprocess.run([sys.executable, parent, runner, HERE, copy, "120", log, mode], timeout=60)
    first = int(open(copy + ".pid").read())
    deadline = time.monotonic() + 10
    while not os.path.exists(copy + ".kid") and time.monotonic() < deadline:
        time.sleep(0.1)
    kid = int(open(copy + ".kid").read())
    gone = _wait_gone([first, kid])
    if not gone:
        for p in (first, kid):
            try:
                os.kill(p, 9)
            except ProcessLookupError:
                pass
    time.sleep(0.5)
    text = open(log).read() if os.path.exists(log) else ""
    code = open(log + ".code").read().strip() if os.path.exists(log + ".code") else None
    return gone, os.path.exists(copy), "ORPHANED" in text, code


with tempfile.TemporaryDirectory(prefix="tp-lifeline-") as folder:
    gone, copy_left, said, _ = _orphan_run(folder, "exit")
    case("a run whose parent died stops itself, and its child process with it", gone, True)
    case("…its exit handlers removed its copy", copy_left, False)
    case("…and it said why on stderr", said, True)

    gone, copy_left, said, code = _orphan_run(folder, "wrap")
    case("a run whose session died above a live wrapper stops itself too", gone, True)
    case("…removes its copy", copy_left, False)
    case("…and exits 3, which the wrapper saw", code, str(run_lifeline.EX_ORPHANED))

    runner = os.path.join(folder, "runner.py")
    copy = os.path.join(folder, "copy-live")
    t0 = time.monotonic()
    live = subprocess.run([sys.executable, runner, HERE, copy, "1.5"],
                          capture_output=True, text=True, timeout=60)
    kid = int(open(copy + ".kid").read())
    case("a run whose session is alive finishes on its own and exits 0",
         (live.returncode, "ORPHANED" in live.stderr, time.monotonic() - t0 >= 1.5), (0, False, True))
    try:
        os.kill(kid, 9)
    except ProcessLookupError:
        pass


def _run():
    bad = 0
    for name, got, want in CASES:
        ok = got == want
        print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"  (got {got!r}, want {want!r})"))
        bad += 0 if ok else 1
    print()
    if bad:
        print(f"FAIL: {bad} of {len(CASES)} lifeline cases behaved wrongly")
        return 1
    print(f"PASS: run lifeline: {len(CASES)} cases")
    return 0


if __name__ == "__main__":
    sys.exit(_run())
