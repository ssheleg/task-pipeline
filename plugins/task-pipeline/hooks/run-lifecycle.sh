#!/usr/bin/env bash
# PreCompact · SessionEnd · SubagentStop — the three moments the run's own record
# cannot see, written down as they happen.
#
# One line shape for all three:
#
#     event: <kind> - <detail> - session <session-id> - <ISO-8601>
#
# The separator is a spaced hyphen, not the em dash the agent-written lines use
# (board request 9d0eeb27, 2026-11-18): these lines land in a project's committed
# ledger on every subagent stop, and a project that refuses em dashes in text a
# person reads failed its check on them. Readers take the kind as the first word
# and the stamp as the last field, so either separator parses.
#
# **Why one shape and not three.** A ledger grammar is read by four documents and
# two hooks; every shape added is a shape each of them must learn. These three are
# the same kind of fact — something happened to the RUN rather than to a stage —
# and a `kind` field costs one word against three grammars.
#
# WHAT EACH ONE IS FOR
#
#   compact      — the ledger exists because compaction happens; `templates/run.md`
#                  says so in its own header. Until now the boundary itself was the
#                  one event the file could not show, so a resumed run could not
#                  tell "the context was compacted here" from "nothing happened".
#   session-end  — a run whose session ended without reaching acceptance is
#                  ABANDONED, and abandoned runs are exactly what
#                  `/task-pipeline checkup` exists to surface. Before this they
#                  were invisible: the ledger simply stopped, which looks identical
#                  to a run still in progress.
#   subagent     — stage 5 dispatches implementers as subagents, and the `hand:`
#                  line counts them. Both sides of that count are written by the
#                  same agent from the same memory, so the audit comparing them
#                  compares a number with itself.
#
# **It does NOT write `hand:` lines, and that is not a shortcut.** That shape
# carries `done`, `surfaced`, `decisions` and `amb` — judgements only the agent
# holds. A hook filling them in would be fabricating the very evidence the line
# exists to provide. So it records what it can actually see (a subagent of this
# type stopped) and leaves the accounting to whoever can account.
#
# WHOSE RUN IT IS (cycle v2, lane L1, 2026-11-29)
#
# The hook wrote every session's events in a folder into one shared ledger with no
# session id: a host's ledger held 55 lines from several sessions, two same-second
# pairs nobody could attribute. A line is now written only for the run the session
# OWNS: the ledger's last `owner: session <id>` line (written by `ledger.py start`
# at stage 0, or `ledger.py own` by a successor) must be the payload's `session_id`,
# and the line carries it:
#
#     event: <kind> - <detail> - session <session-id> - <ISO-8601>
#
# A ledger with no owner line (seeded before ownership existed) is written as
# before, attributed, so `checkup` still sees its abandoned runs, unless this working
# tree only INHERITED it: git tracks it and this tree has not changed it (a Switchboard
# `dispatch-*` worktree, a fresh clone). No run is under way there, and the line kept
# every such copy dirty, so Switchboard never removed one (29 copies, 5 GB on the
# Studio, 2026-12-03; task-pipeline DEC-0008). Ownership, closure (`stage:` with `verdict pass`,
# the list form `- stage: 10 acceptance ✓`, a ticked `- [x] 10 acceptance`) and the
# current run (the file's last `Run:` header on) are parsed in one place,
# `scripts/ledger.py`, which this hook calls; the parser and the tool that seeds the
# ledger cannot drift apart.
#
# Silent with no ledger, and never blocking: none of these events should ever cost
# a session. `SessionEnd` hooks share a 1.5-second budget, so this appends one line
# and exits.
set -uo pipefail

project="${CLAUDE_PROJECT_DIR:-$PWD}"
ledger="$project/.task-pipeline/run.md"
[ -f "$ledger" ] || exit 0
# The scripts directory without `$(cd "$(dirname ...)" && pwd)`, as memory-nudge.sh
# finds it (hub B-310): no extra processes on the SessionEnd budget.
here=${BASH_SOURCE[0]}
case "$here" in */*) here=${here%/*} ;; *) here=. ;; esac
script="$here/../skills/task-pipeline/scripts/ledger.py"
# Reached through a symlink, `$here` is the link's directory: try the plugin root.
[ -f "$script" ] || script="${CLAUDE_PLUGIN_ROOT:-/nonexistent}/skills/task-pipeline/scripts/ledger.py"
[ -f "$script" ] || exit 0
python3 "$script" hook --ledger "$ledger" 2>/dev/null || true
exit 0
