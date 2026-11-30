#!/usr/bin/env bash
# PreToolUse — the stage-7 gate, made mechanical.
#
# `stages.md` already says a release does not leave stage 7 until the full suite
# is green at the tests stage. Until now that was a sentence an agent reads and a
# person hopes was obeyed; the tag is public before anybody can check. This
# refuses the irreversible act while the run's own ledger says otherwise.
#
# THREE DELIBERATE NARROWNESSES, each one the difference between a gate people
# keep and a gate people rip out:
#
#   1. Only OUTWARD acts. `git tag`, a tag push, `gh release create`, `npm
#      publish`. Ordinary commits are how stage 5 works — gating them would fight
#      the pipeline's own build loop and be gone within a day.
#   2. Only in a project that is running a pipeline. No `.task-pipeline/run.md`
#      means exit 0 before anything else is read, so installing this plugin
#      changes nothing anywhere else.
#   3. Only what the ledger SAYS, plus what a hook OBSERVED. Nothing here reruns a
#      suite.
#
# WHICH STAGE IS THE TESTS STAGE IS NOT A CONSTANT, and v1.50.0 shipped it as one.
# It matched `stage: 6` literally, so a project whose flow has six stages — tests
# at stage 4, everything green — could never tag anything again. The pipeline's own
# `progress.md` says the rail "is computed, never eleven" because a host project
# replaces the flow; a gate keyed to a stage number is the same error with worse
# consequences, because a wrong rail misinforms and a wrong gate stops the work.
# The stage is now resolved from `pipeline.json` (a stage whose `state` is `tests`,
# or one declaring `gate.command`), and failing that from the ledger by name. When
# it cannot be resolved at all the gate still REFUSES — a run is in flight and
# nothing in it reports a suite passing, and "we could not tell, so we let it go"
# is exactly what a release gate exists to refuse — but the reason says how to make
# the flow readable, because a refusal with no next step is one that gets removed.
#
# AND THE CLAIM IS CORROBORATED. `stage: … verdict pass` is typed by the agent this
# gate constrains, so on its own the gate confirms an assertion with itself. Where
# the stage declares `gate.command`, `hooks/gate-observer.sh` records the OBSERVED
# exit code of that command as a `gate:` line, and both must agree. Declare no
# command and the gate degrades to the claim alone — stated here rather than
# discovered.
#
# Exit 2 blocks the call and shows stderr as the reason. Any other non-zero code
# is NON-blocking in Claude Code, so an internal failure exits 2 as well: a
# crashing gate that fails open is worse than no gate, because it reads as one.
set -uo pipefail

project="${CLAUDE_PROJECT_DIR:-$PWD}"
ledger="$project/.task-pipeline/run.md"

# Narrowness 2, before anything else starts (hub B-310): with no ledger every path
# below ends in `skip` or `exit 0` with no output, so the answer is known without
# reading stdin or starting python3. `-e`, not `-f`: the python below asks
# `os.path.exists`, so a ledger path that is a directory still reaches it and is
# still refused as unreadable. Leaving stdin unread is what memory-nudge.sh has
# always done on a project with no run.
[ -e "$ledger" ] || exit 0

input=$(cat 2>/dev/null || true)

decide() {
  # The payload travels in the environment, NOT on stdin: the heredoc below IS
  # stdin for `python3 -`, so a script fed that way can never also read the hook's
  # JSON from there. Watched failing — the gate allowed every release, silently,
  # because `sys.stdin.read()` came back empty and an empty payload is a skip.
  HOOK_INPUT="$input" python3 - "$ledger" "$project" <<'PY'
import datetime, json, shlex, sys, os, re

ledger, project = sys.argv[1], sys.argv[2]
raw = os.environ.get("HOOK_INPUT", "")
try:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("payload is not a JSON object")
except Exception as exc:
    # An empty or unreadable payload is the gate NOT SEEING — it says nothing
    # about whether a release is happening. With no run in flight that is
    # nobody's business, so stay silent. With a run in flight, a silent skip
    # here is the fail-open this hook exists to close: watched happening —
    # `printf '' | release-gate.sh` exited 0 with no output, and the gate
    # allowed every release for as long as its stdin plumbing was broken. A
    # component that never receives its input is indistinguishable from
    # approval, so it fails CLOSED, and the blindness is written into the
    # ledger (append-only, the lifecycle grammar) so the run can see the gate
    # went blind even after the refusal scrolls away.
    if os.path.exists(ledger):
        why = ("empty payload" if not raw.strip()
               else "unparseable payload (%s)" % type(exc).__name__)
        try:
            stamp = (datetime.datetime.now(datetime.timezone.utc)
                     .replace(microsecond=0).isoformat().replace("+00:00", "Z"))
            with open(ledger, "a", encoding="utf-8") as fh:
                fh.write("event: gate-blind — %s — %s\n" % (why, stamp))
        except Exception:
            pass  # recording failed; the block below still stands
        print("blind\t%s" % why); raise SystemExit(0)
    print("skip"); raise SystemExit(0)

cmd = ((data.get("tool_input") or {}).get("command") or "")
try:
    tokens = shlex.split(cmd)
except ValueError:
    tokens = cmd.split()


def outward(tokens):
    """Is this an act that other people can see the moment it succeeds?"""
    low = [t.lower() for t in tokens]
    for i, t in enumerate(low):
        rest = low[i + 1:]
        # `git -C dir -c k=v tag v1` — the subcommand is the first token after
        # git that is not a flag or a flag's value. Tokenised rather than matched
        # as a substring: `git log --grep=tag` must not count.
        if t.endswith("git"):
            j = 0
            while j < len(rest):
                if rest[j] in ("-C", "-c", "--git-dir", "--work-tree"):
                    j += 2; continue
                if rest[j].startswith("-"):
                    j += 1; continue
                break
            if j < len(rest):
                sub = rest[j]
                args = rest[j + 1:]
                if sub == "tag" and not any(a in ("-d", "--delete", "-l", "--list") for a in args):
                    if any(not a.startswith("-") for a in args):
                        return "git tag"
                if sub == "push":
                    if any(a in ("--tags", "--follow-tags") for a in args):
                        return "git push --tags"
                    if any(a.startswith("refs/tags/") or a.partition(":")[2].startswith("refs/tags/") or re.fullmatch(r"v?\d+\.\d+\.\d+.*", a) for a in args):
                        return "git push <tag>"
        if t.endswith("gh") and rest[:2] == ["release", "create"]:
            return "gh release create"
        if t.endswith("npm"):
            # `publish` must be npm's SUBCOMMAND — the first non-flag token after
            # npm. `"publish" in rest` matched anywhere in the argument list, so a
            # project's own `npm run publish` script was gated as the registry
            # act; fail-closed overmatch is still overmatch, and a gate that
            # fights an ordinary script daily is a gate that gets removed. Known
            # narrowness, stated rather than discovered: a flag whose value is a
            # separate token (`npm --loglevel silent publish`) hides the
            # subcommand from this scan; the `--flag=value` spelling is read
            # correctly.
            for a in rest:
                if a.startswith("-"):
                    continue
                if a == "publish":
                    return "npm publish"
                break
    return None


act = outward(tokens)
if not act:
    print("skip"); raise SystemExit(0)

if not os.path.exists(ledger):
    print("skip"); raise SystemExit(0)

try:
    text = open(ledger, encoding="utf-8").read()
except Exception:
    # The ledger exists and cannot be read: this project IS governed and the
    # gate cannot tell. Fail closed, and say which file to look at.
    print("block\t%s\tthe run ledger could not be read" % act); raise SystemExit(0)

# B-151: the ledger is append-only, and a project that reuses it holds earlier runs
# above this one. Only the CURRENT run speaks — everything after the last `Run:`
# header (templates/run.md writes one per run); a ledger with no header is one run.
# A previous release's `verdict pass` admitted a tag whose own tests were PENDING.
_lines = text.splitlines()
_starts = [i for i, l in enumerate(_lines) if l.strip().startswith("Run:")]
text = "\n".join(_lines[_starts[-1]:] if _starts else _lines)

stage_lines = [l.strip() for l in text.splitlines() if l.strip().startswith("stage:")]


def declared_test_stage():
    """The tests stage, from the project's own flow. `(id, command)` or None.

    TWO PASSES, and the order is the fix. One pass took the first stage that was
    declared `tests` OR merely carried a gate command — so a lint stage declared
    before the tests stage became "the tests stage", and its green observation
    released a tag with the suite never run. A stage the project DECLARED as
    tests outranks any stage that happens to carry a command; the command-bearing
    fallback remains for flows that declare no `tests` state at all."""
    try:
        cfg = json.load(open(os.path.join(project, "pipeline.json"), encoding="utf-8"))
    except Exception:
        return None
    stages = [s for s in cfg.get("stages") or [] if isinstance(s, dict)]
    for s in stages:
        if s.get("state") == "tests":
            return (str(s.get("id")), (s.get("gate") or {}).get("command"))
    for s in stages:
        gate = s.get("gate") or {}
        if gate.get("command"):
            return (str(s.get("id")), gate.get("command"))
    return None


def ledger_test_stage():
    """Failing a declaration, the stage the ledger itself calls the tests one."""
    for l in stage_lines:
        m = re.match(r"stage:\s*(\S+)\s+(.*?)(?=\s+[—-]\s|$)", l)
        if m and re.search(r"test", m.group(2), re.I):
            return (m.group(1), None)
    return None


found = declared_test_stage() or ledger_test_stage()
if not found:
    # A run is in flight and NOTHING in it reports a suite passing. Blocking is
    # right — the alternative reads as "we could not tell, so we let it go", which
    # is what a release gate exists to refuse. The reason says how to be readable.
    print("block\t%s\tno stage in this run reports the suite passing; declare "
          "the tests stage as `\"state\": \"tests\"` in pipeline.json, or record "
          "it in the ledger with `test` in its name" % act)
    raise SystemExit(0)

stage_id, command = found

claimed_at = None
for i, l in enumerate(stage_lines):
    if re.match(r"stage:\s*%s\b" % re.escape(stage_id), l) and re.search(r"verdict\s+pass", l):
        claimed_at = i
        break

if claimed_at is None:
    print("block\t%s\tno `stage: %s … verdict pass` line in the ledger" % (act, stage_id))
    raise SystemExit(0)

# The claim is the agent's. Where the project declared the command, an observation
# by a hook must agree with it — otherwise the gate corroborates an assertion with
# the same assertion.
if command:
    observed = [l.strip() for l in text.splitlines()
                if re.match(r"gate:\s*%s\b" % re.escape(stage_id), l.strip())]
    if not observed:
        print("block\t%s\tthe ledger claims stage %s passed, and no hook observed "
              "`%s` running — the claim is the agent's own" % (act, stage_id, command))
        raise SystemExit(0)
    # THE LAST observation, not any of them. "Some run of the suite was green" is
    # true of almost every repository that has ever been red, and a gate satisfied
    # by history rather than by the current state is satisfied permanently. Found
    # by running the observer against this pipeline's own ledger, where an earlier
    # green sat above a later red and the gate waved it through.
    if not re.search(r"\s[—-]\s+exit\s+0\b", observed[-1]):
        print("block\t%s\tthe most recent observed run of `%s` did not exit 0"
              % (act, command))
        raise SystemExit(0)

print("ok\t%s" % act)
PY
}

verdict=$(decide 2>/dev/null)
status=$?

# A gate that cannot reach its own decision must not wave the release through.
if [ $status -ne 0 ] || [ -z "$verdict" ]; then
  [ -f "$ledger" ] || exit 0
  # B-152: without python3 the command cannot be classified, and refusing EVERY
  # Bash call took the whole session down on a full disk. A pre-filter keeps
  # fail-closed exactly where it matters: anything that could tag, push, release or
  # publish is still refused; `ls` is not.
  # B-153: it matched the WORDS, so `ls .git/sshlg-release-candidates/` was refused
  # as an outward act. It now matches the command shapes: `git … tag|push`,
  # `gh … release`, `npm … publish`, each word standing alone as an argument.
  if ! printf '%s' "$input" | grep -Eq '(^|[^[:alnum:]_./-])(git([[:space:]]+[^[:space:];&|]+)*[[:space:]]+(tag|push)|gh([[:space:]]+[^[:space:];&|]+)*[[:space:]]+release|npm([[:space:]]+[^[:space:];&|]+)*[[:space:]]+publish)([[:space:]"]|$)'; then
    exit 0
  fi
  echo "task-pipeline: the stage-7 gate could not run (python3 missing or failed), and this project has a run in flight ($ledger). Refusing an outward act rather than failing open." >&2
  exit 2
fi

# The verdict is `state<TAB>act<TAB>why`, split in the shell itself rather than by
# three `printf | cut` pipelines (nine processes per call, hub B-310). Each value is
# what `cut -fN` gives on one line: a line with no tab is its own field 1, 2 and 3;
# a line with one tab has an empty field 3; a field ends at the next tab. A verdict
# of more than one line (a newline inside a declared command or stage id) keeps the
# original pipelines, so that case reads exactly as before.
case "$verdict" in
  *$'\n'*)
    state=$(printf '%s' "$verdict" | cut -f1)
    act=$(printf '%s' "$verdict" | cut -f2)
    why=$(printf '%s' "$verdict" | cut -f3) ;;
  *$'\t'*)
    state=${verdict%%$'\t'*}
    rest=${verdict#*$'\t'}
    act=${rest%%$'\t'*}
    case "$rest" in
      *$'\t'*) rest=${rest#*$'\t'}; why=${rest%%$'\t'*} ;;
      *) why= ;;
    esac ;;
  *) state=$verdict act=$verdict why=$verdict ;;
esac

case "$state" in
  skip|ok) exit 0 ;;
  blind)
    # act holds the reason here — the payload never carried a command to name.
    cat >&2 <<EOF
task-pipeline: this project has a run in flight ($ledger) and the release gate
received an unreadable hook payload ($act), so it cannot tell whether this
command is an outward act. A gate that cannot see fails CLOSED — a blind gate
that waves things through is indistinguishable from approval, and that is the
exact shape it once shipped with.

An \`event: gate-blind\` line was appended to the ledger. Check the hook wiring
(stdin must carry the PreToolUse JSON), then re-run the command. To work without
the pipeline, remove the ledger ($ledger) or say «без пайплайна» and take the
route by hand.
EOF
    exit 2 ;;
  block)
    cat >&2 <<EOF
task-pipeline: \`$act\` is an outward, irreversible act and the tests gate has not
passed in this run — $why.

The tag is public the moment it lands; reading the verdict afterwards is not a
gate. Run the full suite, record the tests stage in $ledger, then release.

To release deliberately without the pipeline, remove the ledger or say
«без пайплайна» and take the route by hand.
EOF
    exit 2 ;;
  *) exit 0 ;;
esac
