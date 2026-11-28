#!/usr/bin/env python3
"""Which model each step really ran on, and the check that the spec-only tier stayed in its lane.

The owner, 2026-11-28 (~20:48-21:05 UTC, the Fabric CEO window): every session runs on the
main tier; the spec-only tier (Fable at the time of writing) writes a spec's meanings, reviews a
final spec, adjudicates a judges' disagreement and runs an audit the owner ordered, and nothing
else. A step done "with Fable" runs as a subagent with that model or one API call; the main
session keeps its model and never switches itself with `/model`. Doctrine:
`references/model-tiering.md`, *One step on the spec-only tier*.

    model_policy.py record --step NAME --role ROLE
                           (--from-transcript JSONL | --from-response JSON | --model ID)
                           [--ledger .task-pipeline/run.md]
        appends one `model:` line to the run ledger. The model is read from what ran: a
        subagent's transcript (every assistant message's `message.model`) or an API answer
        (`served_by`, else `model`, as `meanings.py write` and `consilium.py` save it).
        `--model` is a declaration and is booked as `source=declared`.
    model_policy.py stage-entry --stage N [--transcript JSONL | --model ID] [--ledger PATH]
        reads the main session's current model (its own transcript, found by
        $CLAUDE_CODE_SESSION_ID when no path is given), books it as step `main@stage-N` when the
        ledger exists, and
        warns on stderr when the main session sits on the spec-only tier at stage 5 or later.
        Exit 0: a warning, never a stop; `check` is the stop.
    model_policy.py check [--ledger PATH]
        exit 1 when the last record of any step puts the spec-only tier on a role outside the
        spec roles, or puts the main session on it at all. No `model:` line is UNMEASURED,
        said so, never a pass by silence. `graph.py certify` runs the same check.

Roles allowed on the spec-only tier: spec, spec-review, adjudicate, audit. The main session's
role is `main`. A re-run of a step under the same name replaces its verdict (the last record
wins) and the ledger keeps both lines.

Host configuration, optional: `$TASK_PIPELINE_MODELS` or `~/.config/task-pipeline/models.json`
as {"specOnly": ["fable"], "specRoles": [...]}: tier words matched case-insensitively inside a
model id. Standard library only.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys

LEDGER = os.path.join(".task-pipeline", "run.md")
SPEC_ROLES = ("spec", "spec-review", "adjudicate", "audit")
SPEC_ONLY = ("fable",)
HOST = os.path.join(os.path.expanduser("~"), ".config", "task-pipeline", "models.json")
BUILD_STAGE = 5
LINE = re.compile(r"^model:\s+(.*)$")


def config(path=None):
    path = path or os.environ.get("TASK_PIPELINE_MODELS") or HOST
    cfg = {"specOnly": list(SPEC_ONLY), "specRoles": list(SPEC_ROLES), "_source": "built-in"}
    if path and os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as fh:
                got = json.load(fh)
        except (OSError, ValueError) as e:
            raise SystemExit(f"model_policy: {path} is unreadable ({e}); fix it or remove it")
        for k in ("specOnly", "specRoles"):
            if isinstance(got.get(k), list) and got[k]:
                cfg[k] = [str(x).lower() for x in got[k]]
        cfg["_source"] = path
    return cfg


def spec_only(model, cfg):
    """The spec-only tier words found in a model value ('a+b' for a mixed transcript)."""
    low = (model or "").lower()
    return [w for w in cfg["specOnly"] if w and w in low]


def clean(v):
    return re.sub(r"\s+", "_", str(v).strip()) or "unknown"


def models_in_transcript(path):
    """Every model a Claude Code transcript's assistant messages name, in first-seen order."""
    seen = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            msg = d.get("message")
            m = msg.get("model") if isinstance(msg, dict) else None
            if d.get("type") == "assistant" and m and not str(m).startswith("<"):
                seen.append(str(m))
    return seen


def model_of_response(path):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    return (d.get("served_by") or d.get("model")) if isinstance(d, dict) else None


def find_transcript(session_id=None):
    sid = session_id or os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    if not sid:
        return None
    homes = [os.environ.get("CLAUDE_CONFIG_DIR"), os.path.join(os.path.expanduser("~"), ".claude")]
    for home in [h for h in homes if h]:
        hits = glob.glob(os.path.join(home, "projects", "*", sid + ".jsonl"))
        if hits:
            return max(hits, key=os.path.getmtime)
    return None


def append(ledger, fields):
    os.makedirs(os.path.dirname(os.path.abspath(ledger)), exist_ok=True)
    fields["at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = "model: " + " ".join(f"{k}={clean(v)}" for k, v in fields.items())
    with open(ledger, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    return line


def records(ledger):
    out = []
    if not os.path.isfile(ledger):
        return out
    with open(ledger, encoding="utf-8", errors="replace") as fh:
        for n, raw in enumerate(fh, 1):
            m = LINE.match(raw.rstrip("\n"))
            if not m:
                continue
            rec = dict(kv.split("=", 1) for kv in m.group(1).split() if "=" in kv)
            rec["_line"] = n
            out.append(rec)
    return out


def violations(recs, cfg):
    """The last record of every step, judged. Returns (problems, steps judged)."""
    last, bad = {}, []
    for r in recs:
        if not r.get("step") or not r.get("model"):
            bad.append(f"run.md:{r['_line']}: a `model:` line without step= and model= cannot be judged; "
                       "write it with model_policy.py record")
            continue
        last[r["step"]] = r
    for step, r in last.items():
        tier = spec_only(r.get("model"), cfg)
        if not tier:
            continue
        role = r.get("role", "").lower()
        where = f"run.md:{r['_line']}"
        if role == "main" or step == "main" or step.startswith("main@"):
            bad.append(f"{where}: the main session ran on the spec-only tier ({r.get('model')}) at "
                       f"step {step}; it keeps the main tier and gives the spec step to a subagent "
                       "or one API call")
        elif role not in cfg["specRoles"]:
            bad.append(f"{where}: step {step} (role {role or 'none'}) ran on the spec-only tier "
                       f"({r.get('model')}); only {', '.join(cfg['specRoles'])} may. Re-run it on the "
                       "main tier and record it under the same step name")
    return bad, len(last)


def check(ledger, cfg, out=sys.stdout, err=sys.stderr):
    recs = records(ledger)
    if not recs:
        print(f"models: unmeasured; {ledger} carries no `model:` line, so nothing says which model "
              "any step ran on (record them with model_policy.py record)", file=err)
        return 0
    bad, n = violations(recs, cfg)
    declared = sum(1 for r in recs if r.get("source") == "declared")
    for line in bad:
        print(line, file=err)
    print(f"models: {n} steps, {len(bad)} off-policy, {declared} declared rather than read "
          f"(spec-only tier: {', '.join(cfg['specOnly'])}; config {cfg['_source']})", file=out)
    return 1 if bad else 0


def cmd_record(a, cfg):
    if a.from_transcript:
        ms = models_in_transcript(a.from_transcript)
        if not ms:
            print(f"model_policy: no assistant message in {a.from_transcript} names a model; "
                  "nothing recorded", file=sys.stderr)
            return 2
        model, source = "+".join(dict.fromkeys(ms)), "transcript"
    elif a.from_response:
        model, source = model_of_response(a.from_response), "api"
        if not model:
            print(f"model_policy: {a.from_response} names no model (served_by or model); "
                  "nothing recorded", file=sys.stderr)
            return 2
    else:
        model, source = a.model, "declared"
    line = append(a.ledger, {"step": a.step, "role": a.role, "model": model, "source": source})
    print(line)
    tier = spec_only(model, cfg)
    if tier and (a.role.lower() == "main" or a.role.lower() not in cfg["specRoles"]):
        print(f"model_policy: off-policy: role {a.role} on the spec-only tier; check will fail",
              file=sys.stderr)
    return 0


def cmd_stage_entry(a, cfg):
    model, source = a.model, "declared"
    if not model:
        path = a.transcript or find_transcript()
        if not path or not os.path.isfile(path):
            print(f"models: stage {a.stage}: unmeasured; no transcript of the main session was found "
                  "(pass --transcript or --model)", file=sys.stderr)
            return 0
        ms = models_in_transcript(path)
        if not ms:
            print(f"models: stage {a.stage}: unmeasured; {path} names no model yet", file=sys.stderr)
            return 0
        model, source = ms[-1], "transcript"
    if os.path.isfile(a.ledger):  # a boundary of a run; elsewhere nothing is created
        append(a.ledger, {"step": f"main@stage-{a.stage}", "role": "main", "model": model,
                          "source": source})
    tier = spec_only(model, cfg)
    if tier and a.stage >= BUILD_STAGE:
        print(f"WARNING: the main session is on the spec-only tier ({model}) entering stage {a.stage}. "
              "The owner's rule: the session runs on the main tier and a spec step alone runs on "
              "the spec-only tier, as a subagent or one API call. Switch the session back "
              "(the operator's /model) before building; `check` and `graph.py certify` refuse "
              "while this record is the last one for this stage.", file=sys.stderr)
    else:
        print(f"models: stage {a.stage}: main session on {model}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="model_policy.py", description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=None, help="host models.json (default $TASK_PIPELINE_MODELS or "
                    "~/.config/task-pipeline/models.json)")
    sub = ap.add_subparsers(dest="verb", required=True)
    r = sub.add_parser("record", help="book the model one step ran on")
    r.add_argument("--step", required=True)
    r.add_argument("--role", required=True, help="spec, spec-review, adjudicate, audit, main, or the "
                   "step's work role (build, tests, research, write ...)")
    src = r.add_mutually_exclusive_group(required=True)
    src.add_argument("--from-transcript", help="the subagent's transcript (.jsonl)")
    src.add_argument("--from-response", help="the API answer or its saved meta (.json)")
    src.add_argument("--model", help="a declaration, booked as source=declared")
    r.add_argument("--ledger", default=LEDGER)
    s = sub.add_parser("stage-entry", help="book the main session's model at a stage boundary; warn "
                       "from stage 5 when it is on the spec-only tier")
    s.add_argument("--stage", type=int, required=True)
    s.add_argument("--transcript", default=None)
    s.add_argument("--model", default=None)
    s.add_argument("--ledger", default=LEDGER)
    c = sub.add_parser("check", help="exit 1 when a step or the main session left the policy")
    c.add_argument("--ledger", default=LEDGER)
    a = ap.parse_args(argv)
    cfg = config(a.config)
    if a.verb == "record":
        return cmd_record(a, cfg)
    if a.verb == "stage-entry":
        return cmd_stage_entry(a, cfg)
    return check(a.ledger, cfg)


if __name__ == "__main__":
    sys.exit(main())
