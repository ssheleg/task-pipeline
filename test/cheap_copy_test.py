#!/usr/bin/env python3
"""The negatives runner's clone copy (backlog B-334, first half).

The runner puts a `cp` that clones first on the plants' PATH. These cases hold that
the clone is chosen per platform and only kept when it works, that the shim copies
exactly what plain `cp` copies (trees, symlinks, an overwrite of an existing file),
that a write to the copy never reaches the source, that the opt-out and a missing
clone both leave PATH alone, and that the runner arms it before the first plant.

    python3 test/cheap_copy_test.py
"""
from __future__ import annotations

import filecmp
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cheap_copy                                                    # noqa: E402

CASES = []


def case(name, got, want):
    CASES.append((name, got, want))


REAL = shutil.which("cp")

# ---- the flag, by platform, then probed ----------------------------------------
case("macOS spells the clone `cp -c`", cheap_copy.candidate_flag("darwin"), "-c")
case("Linux spells it `--reflink=auto`, never GNU's unrelated `-c`",
     cheap_copy.candidate_flag("linux"), "--reflink=auto")
case("an unknown platform gets no clone", cheap_copy.candidate_flag("win32"), None)
case("a cp that refuses the flag is not used",
     cheap_copy.clone_flag(cp=shutil.which("false")), None)
case("a platform with no clone flag is not probed",
     cheap_copy.clone_flag(platform="win32"), None)
HOST_FLAG = cheap_copy.clone_flag()
case("on this host the probe keeps the platform's flag or none",
     HOST_FLAG in (cheap_copy.candidate_flag(), None), True)


def _tree(root):
    os.makedirs(os.path.join(root, "a", "b"))
    with open(os.path.join(root, "a", "b", "f.txt"), "w") as fh:
        fh.write("payload\n")
    with open(os.path.join(root, "top.md"), "w") as fh:
        fh.write("# top\n")
    os.symlink("a/b/f.txt", os.path.join(root, "link"))


def _same(a, b):
    cmp = filecmp.dircmp(a, b)
    stack = [cmp]
    while stack:
        c = stack.pop()
        if c.left_only or c.right_only or c.diff_files or c.funny_files:
            return False
        stack.extend(c.subdirs.values())
    return os.readlink(os.path.join(a, "link")) == os.readlink(os.path.join(b, "link"))


with tempfile.TemporaryDirectory(prefix="tp-cheap-copy-test-", dir="/tmp") as folder:
    src = os.path.join(folder, "src")
    _tree(src)
    flag = HOST_FLAG or "-p"   # with no clone here, the shim mechanics still hold
    bindir = os.path.join(folder, "bin")
    os.mkdir(bindir)
    shim = cheap_copy.install_shim(bindir, flag, REAL)
    case("the shim is executable", os.access(shim, os.X_OK), True)

    # The way every case calls it: from inside the snapshot, `cp -R . <dest>`.
    dst = os.path.join(folder, "dst")
    r = subprocess.run([shim, "-R", ".", dst], cwd=src, capture_output=True, text=True)
    case("`cp -R . dest` through the shim exits 0", (r.returncode, r.stderr), (0, ""))
    case("…and the copy equals the source, symlink included", _same(src, dst), True)

    with open(os.path.join(folder, "other"), "w") as fh:
        fh.write("other\n")
    r = subprocess.run([shim, os.path.join(folder, "other"), os.path.join(dst, "top.md")],
                       capture_output=True, text=True)
    case("overwriting an existing file through the shim works",
         (r.returncode, open(os.path.join(dst, "top.md")).read()), (0, "other\n"))
    with open(os.path.join(dst, "a", "b", "f.txt"), "a") as fh:
        fh.write("planted\n")
    case("a write to the copy never reaches the source",
         open(os.path.join(src, "a", "b", "f.txt")).read(), "payload\n")

    # arm(): the PATH the plants inherit.
    env = {"PATH": os.environ.get("PATH", "")}
    line = cheap_copy.arm(os.path.join(folder, "run"), env)
    which = shutil.which("cp", path=env["PATH"])
    if HOST_FLAG:
        case("armed: the run's `cp` resolves to the shim in the run's folder",
             which, os.path.join(folder, "run", "bin", "cp"))
        case("…and the runner says it clones", line, "copies: clone (cp %s)" % HOST_FLAG)
    else:
        case("no working clone here: PATH is left alone", which, REAL)
        case("…and the runner says plain cp", line.startswith("copies: plain cp"), True)
    env = {"PATH": os.environ.get("PATH", ""), cheap_copy.OPT_OUT: "0"}
    before = env["PATH"]
    case("the opt-out leaves PATH alone",
         (cheap_copy.arm(os.path.join(folder, "run2"), env), env["PATH"] == before),
         ("copies: plain cp (%s=0)" % cheap_copy.OPT_OUT, True))
    case("…and writes no shim", os.path.exists(os.path.join(folder, "run2")), False)

# ---- the runner arms it before the first plant -----------------------------------
SRC = open(os.path.join(HERE, "negatives.py"), encoding="utf-8").read()
arm_at, plant_at = SRC.find("cheap_copy.arm("), SRC.find("ThreadPoolExecutor(")
case("negatives.py arms the clone copy, inside its snapshot folder",
     "cheap_copy.arm(_snap)" in SRC, True)
case("…before the first plant runs", 0 < arm_at < plant_at, True)


def _run():
    bad = 0
    for name, got, want in CASES:
        ok = got == want
        print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"  (got {got!r}, want {want!r})"))
        bad += 0 if ok else 1
    print()
    if bad:
        print(f"FAIL: {bad} of {len(CASES)} clone-copy cases behaved wrongly")
        return 1
    print(f"PASS: cheap copy: {len(CASES)} cases")
    return 0


if __name__ == "__main__":
    sys.exit(_run())
