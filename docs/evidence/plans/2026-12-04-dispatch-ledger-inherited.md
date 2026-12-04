# Dispatch copies stay dirty: the hooks write into an inherited ledger

Run `2026-12-03-dispatch-ledger-inherited` · task-pipeline v1.131.1 · Fabric task
`b8c4e19d-e064-4fa9-8bcb-8c33c270c829` · order: the Fabric CEO, 2026-12-04, from the
Observatory disk repair on the Mac Studio (2026-12-03).

## The defect, measured

Switchboard removes a `dispatch-*` worktree after its run only when
`git status --porcelain` prints nothing and HEAD is on a remote branch
(`fabric-switchboard` `crates/switchboard-runtime/src/remote_dispatch.rs:474`). The
Studio held 29 dispatch copies with 5 GB in them; the copies of 2026-12-03 cost about
20 GB. Read on this machine on 2026-12-04 (`git -C <copy> status --porcelain`):

| Copy (repository) | What git called dirty |
|---|---|
| `dispatch-120487d3` (kira-agent) | ` M .task-pipeline/run.md` |
| `dispatch-26627128` (passioncode) | ` M .task-pipeline/run.md` (and the run's own files) |
| `dispatch-547c4d55` (passioncode-platform) | ` M .task-pipeline/run.md`, `?? .task-pipeline/.memory-nudged`, `?? .task-pipeline/.memory-pointer` |
| `dispatch-ad38031a` (project-observatory) | ` M .task-pipeline/run.md`, `?? .task-pipeline/.memory-nudged`, `?? .task-pipeline/.memory-pointer` |

Every `run.md` diff is the same single line, for example
`+event: session-end - other - run not closed, no acceptance recorded - session 2832a036-… - 2026-12-03T19:06:53Z`.

**Cause.** Those four repositories track `.task-pipeline/run.md` (the layout before
v1.119.0) and its last run carries no `owner:` line. A fresh worktree checks the
committed ledger out. `hooks/run-lifecycle.sh` → `ledger.py hook` writes an unowned
ledger "as before, attributed" (v1.119.0's rule, kept so `checkup` still sees abandoned
legacy runs), so every dispatch session's `SessionEnd` (and every `SubagentStop`,
`PreCompact`) appends a line to a run it never took part in. `hooks/memory-nudge.sh`
adds two untracked marker files beside the ledger. Either is enough to keep the copy.

The line is also false evidence: it says a run was abandoned by a session that never
ran it.

## Options

| # | Design | Verdict |
|---|---|---|
| A | The ledger of a dispatch copy lives outside the working tree (the git dir, `~/.local/state`) | Rejected. The ledger here is the host's committed file; moving it means every reader (four hooks, `stage_checkpoint.py`, `graph.py`, `waves.py`) learns a second location, and a dispatch session cannot be told from any other session by anything the hook sees. A real run in a copy would also lose its record with the worktree. |
| B1 | `.git/info/exclude` for `run.md` | Impossible for this case: exclude rules never apply to a tracked file, and `run.md` is tracked. |
| B2 | The hooks write only into a ledger a run is using **here**; generated marker files live in the git dir | **Chosen.** |

## The decision (B2), and why

1. **An inherited ledger takes no hook lines.** A ledger is *inherited* when its bytes are
   HEAD's blob for that path (`git ls-tree HEAD` gives the blob id; the file's blob id is
   computed in Python). Not `git status`: `skip-worktree` and `assume-unchanged` keep it
   quiet while a live run appends. No run is under way in a copy whose ledger is byte-identical to
   the commit: every stage appends a line, so a run in progress here has already changed
   the file. `ledger.py hook` (all three events) and `memory-nudge.sh` stay silent on it.
2. **What still writes, so no evidence is lost.**
   - A tracked ledger this tree has already changed (a run in progress here): written as
     before. The copy is dirty, and rightly: that record must be committed or archived by
     its run before the copy goes.
   - A ledger the session owns (`owner:` names it): written, tracked or not.
   - An untracked or ignored ledger (the v1.119.0+ layout), or no git at all: as before.
3. **Generated files stay out of the dirty check.** `memory-nudge.sh` keeps its two
   once-only markers in the git dir, `<git dir>/task-pipeline/<hash of the ledger's
   folder>/`, per worktree and removed with it, one folder per ledger so two projects in
   one checkout keep their own; the git dir is found by walking up for `.git` (no
   process). Outside a checkout, or under an explicit `GIT_DIR`, they stay beside the
   ledger. They are
   caches, never evidence: losing one costs at most one repeated reminder.
4. **Cost.** One `git ls-tree` on one path, only for an unowned ledger, never touching
   the index (`GIT_OPTIONAL_LOCKS=0` besides), with a 1 s timeout inside the 1.5 s
   `SessionEnd` budget. A git failure or timeout reads as *not inherited*: the hook
   writes as before, never silently drops a live run's line. The nudge reads its marker
   first, so a line already answered or already found inherited costs no git call.

**What it gives up.** An unowned legacy run in progress whose ledger was committed
mid-run gets no `session-end` line while the tree is clean. `checkup` still reads that
run as open (no acceptance recorded), so it is still surfaced; only the annotation is
missing. A checkout that converts line endings or runs a clean filter on `run.md` reads its
ledger as changed and is written as before: such a copy still stays dirty (B-336, found
by the second blind review round; none on this estate's macOS hosts).

**Out of scope, with reason.** `gate-observer.sh` writes a `gate:` line only when the
session runs a command `pipeline.json` declares as a gate, and `release-gate.sh` writes
`event: gate-blind` only when a release command arrives with an unreadable payload. Both
record an act this session made and the release gate relies on them, so they keep
writing; the four copies measured above show neither.

## Requirements

| REQ | Requirement | Verified by |
|---|---|---|
| R1 | SessionEnd, SubagentStop and PreCompact write nothing into a tracked, unchanged, unowned ledger | `test/ledger_test.py` `l2_an_inherited_ledger_takes_no_event` |
| R2 | A tracked ledger this tree already changed still takes the event | `l2_a_changed_tracked_ledger_still_takes_events` |
| R3 | A ledger the session owns takes the event even when tracked and unchanged | `l2_an_owned_tracked_ledger_still_takes_events` |
| R4 | An untracked or ignored ledger, or none in git, is written as before | `d1_an_unowned_ledger_is_written_as_before_attributed` (unchanged), `l2_an_ignored_ledger_is_written_as_before` |
| R5 | memory-nudge is silent on an inherited ledger and writes no file | `test/memory_nudge_test.py` (inherited case) |
| R6 | memory-nudge's markers never show in `git status` | `test/memory_nudge_test.py` (markers case) |
| R8 | A change hidden by `skip-worktree` or `assume-unchanged` is still a change | `l2_a_hidden_change_is_still_a_change` |
| R9 | A git slower than the budget never costs the line | `l2_a_slow_git_never_costs_the_line` |
| R10 | Two ledgers in one checkout keep their own nudge markers; a project's own `ledger.py` never answers for the plugin's | `test/memory_nudge_test.py` (two-ledger and linked-hook cases) |
| R7 | A `git worktree add` copy of a repository with a committed unowned ledger is still clean after all three events and a nudge | `l2_a_dispatch_worktree_stays_clean` |

## Plan

1. Tests R1–R7, run red against v1.131.0.
2. `ledger.py`: `inherited(path)`, `marker_dir(folder)`; `cmd_hook` consults `inherited`
   only for an unowned ledger.
3. `memory-nudge.sh`: silent on an inherited ledger; markers via `marker_dir`.
4. Docs: the hook header, `templates/run.md` (`event:`), `CHANGELOG.md`, `DEC-0008`.
5. Version 1.131.1 on the five surfaces; `npm test`; PR on Forgejo, merge on green,
   tag `v1.131.1`.
