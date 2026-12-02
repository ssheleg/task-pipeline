#!/usr/bin/env python3
"""offerRouters never starts npm (Fabric CEO order 698, 2026-12-02).

The installer's last step writes the family's routing block. It used to spawn
`npx --no-install sshlg-skills routers`, a cold npm that asked the registry on every
run in a fresh HOME; parallel test runs turned that into a storm (load 231 on the
Mac Studio). These cases run the real installer in a scratch HOME with an `npx` on
PATH that records any call, so a regression shows as a recorded call.
"""
import atexit, os, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "bin", "task-pipeline.js")
fails = []


def run(home, extra_env=None, launcher=False):
    shim = tempfile.mkdtemp(prefix="tp-npx-")
    atexit.register(shutil.rmtree, shim, True)
    log = os.path.join(shim, "npx.log")
    with open(os.path.join(shim, "npx"), "w") as fh:
        fh.write('#!/bin/sh\necho "$*" >> "%s"\nexit 1\n' % log)
    os.chmod(os.path.join(shim, "npx"), 0o755)
    marker = os.path.join(home, "launcher-ran")
    if launcher:
        d = os.path.join(home, ".sshlg-skills", "launcher", "9.9.9-abc", "bin")
        os.makedirs(d)
        with open(os.path.join(d, "sshlg-skills.js"), "w") as fh:
            fh.write("require('fs').writeFileSync(%r, process.argv.slice(2).join(' '));\n" % marker)
        open(os.path.join(home, ".sshlg-skills", "launcher", "9.9.9-abc", ".complete"), "w").write("abc\n")
    env = dict(os.environ, HOME=home, CLAUDE_CONFIG_DIR="", PATH=shim + os.pathsep + os.environ["PATH"],
               TASK_PIPELINE_ROUTERS_MAX_LOAD="1000")
    env.pop("SSHLG_SKILLS_LAUNCHER", None)
    env.pop("TASK_PIPELINE_NO_ROUTERS", None)
    env.update(extra_env or {})
    t = time.monotonic()
    p = subprocess.run(["node", BIN], env=env, capture_output=True, text=True)
    secs = time.monotonic() - t
    called = open(log).read() if os.path.exists(log) else ""
    ran = open(marker).read() if os.path.exists(marker) else None
    return p, called, ran, secs


def case(name, cond, detail=""):
    if not cond:
        fails.append(name)
    print(("ok   " if cond else "FAIL ") + name + (("  " + detail) if detail and not cond else ""))


with tempfile.TemporaryDirectory() as h:
    p, called, ran, secs = run(h)
    case("no launcher: installer exits 0", p.returncode == 0, p.stderr[-300:])
    case("no launcher: npx is never called", called == "", called)
    case("no launcher: the command is printed", "sshlg-skills routers --member task-pipeline" in p.stdout)
    print("     timing: installer without launcher %.2f s" % secs)

with tempfile.TemporaryDirectory() as h:
    p, called, ran, _ = run(h, launcher=True)
    case("installed launcher: run with node, not npx", ran == "routers --member task-pipeline" and called == "",
         "ran=%r called=%r" % (ran, called))

with tempfile.TemporaryDirectory() as h:
    p, called, ran, _ = run(h, {"TASK_PIPELINE_ROUTERS_MAX_LOAD": "0"}, launcher=True)
    case("load above the line: launcher not run, command printed",
         ran is None and called == "" and "machine load" in p.stdout, p.stdout[-300:])

with tempfile.TemporaryDirectory() as h:
    p, called, ran, _ = run(h, {"TASK_PIPELINE_NO_ROUTERS": "1"}, launcher=True)
    case("opt-out: launcher not run", ran is None and called == "")

with tempfile.TemporaryDirectory() as h:
    d = os.path.join(h, ".sshlg-skills", "launcher", "1.0.0-partial", "bin")
    os.makedirs(d)
    open(os.path.join(d, "sshlg-skills.js"), "w").write("process.exit(9)\n")
    p, called, ran, _ = run(h)
    case("a copy without .complete is never run", p.returncode == 0 and called == ""
         and "no installed sshlg-skills launcher" in p.stdout, p.stdout[-300:])

sys.exit(1 if fails else 0)
