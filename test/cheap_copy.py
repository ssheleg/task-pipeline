"""Cheap per-case copies for the negatives runner (backlog B-334, first half).

Every negative case starts with `rm -rf /tmp/<name>-copy && cp -R . /tmp/<name>-copy`:
a whole copy of the run's snapshot, eight cases at a time. Measured on the shared
build host on 2026-12-03, one full run wrote 14.7 GB in 21 minutes and each `cp`
took up to half a core. The copy lines live in more than five hundred case files,
and some payloads search the workflow text for those literal paths (why B-075 kept
them), so the text is not rewritten.

Instead the runner puts a `cp` of its own first on the plants' PATH for the run.
It is the host's own `cp` with the clone flag added: on APFS `cp -c` (clonefile),
on Linux `cp --reflink=auto`. A clone shares the source's blocks until one side
writes, so a copy costs metadata, not data, and a write to the copy never reaches
the source. Where the probe finds no working clone the runner keeps plain `cp`,
and says which it uses. `TASK_PIPELINE_NEGATIVES_CLONE=0` turns it off.

Stdlib only.
"""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile

OPT_OUT = "TASK_PIPELINE_NEGATIVES_CLONE"


def candidate_flag(platform=None):
    """The clone flag this platform's `cp` spells, or None.

    GNU `cp -c` exists and means something else (preserve the SELinux context), so the
    flag is chosen by platform first and only then probed.
    """
    platform = platform or sys.platform
    if platform == "darwin":
        return "-c"
    if platform.startswith("linux"):
        return "--reflink=auto"
    return None


def clone_flag(cp=None, where="/tmp", platform=None):
    """The flag that makes `cp` clone into `where`, or None when it does not work there."""
    flag = candidate_flag(platform)
    cp = cp or shutil.which("cp")
    if not flag or not cp or not os.path.isdir(where):
        return None
    probe = tempfile.mkdtemp(prefix="tp-cheap-copy-probe-", dir=where)
    try:
        src = os.path.join(probe, "src")
        os.mkdir(src)
        with open(os.path.join(src, "f"), "w") as fh:
            fh.write("probe")
        r = subprocess.run([cp, flag, "-R", src, os.path.join(probe, "dst")],
                           capture_output=True, timeout=30)
        with open(os.path.join(probe, "dst", "f")) as fh:
            ok = r.returncode == 0 and fh.read() == "probe"
        return flag if ok else None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        shutil.rmtree(probe, True)


def install_shim(bindir, flag, real):
    """Write `bindir/cp`: the real `cp` with `flag` in front of the caller's arguments."""
    path = os.path.join(bindir, "cp")
    with open(path, "w") as fh:
        fh.write("#!/bin/sh\n# B-334: the negatives runner's clone copy, removed with its run.\n"
                 "exec %s %s \"$@\"\n" % (shlex.quote(real), shlex.quote(flag)))
    os.chmod(path, 0o755)
    return path


def arm(rundir, environ=None, where="/tmp"):
    """Put the clone `cp` first on PATH for this run's plants. Returns a line to print.

    `rundir` is the run's own folder (removed with the run); the shim lives in its
    `bin`. `environ` defaults to `os.environ`, which the plants inherit.
    """
    environ = os.environ if environ is None else environ
    if environ.get(OPT_OUT) == "0":
        return "copies: plain cp (%s=0)" % OPT_OUT
    real = shutil.which("cp", path=environ.get("PATH"))
    flag = clone_flag(real, where) if real else None
    if not flag:
        return "copies: plain cp (no working clone into %s here)" % where
    bindir = os.path.join(rundir, "bin")
    os.makedirs(bindir, exist_ok=True)
    install_shim(bindir, flag, real)
    environ["PATH"] = bindir + os.pathsep + environ.get("PATH", "")
    return "copies: clone (cp %s)" % flag
