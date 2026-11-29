# Cycle v2, lane L1: one ledger per run, owned by one session (#cycle-v2)

Spec and plan of the change, 2026-11-29. Input: fabric-workspace branch
`cycle-v2/spec-20261129`, `docs/plans/2026-11-29-cycle-v2/analysis/a-task-pipeline-engine.md`
section 3, defects 1 to 3 (analysis A, read at that branch's tip on 2026-11-29). The
owner's binding words for the cycle are in the same folder, `input/owner-words.md`.

## The three defects, as measured

| # | Defect | Evidence (before this change) |
|---|---|---|
| D1 | `hooks/run-lifecycle.sh` appends to `.task-pipeline/run.md` for **every** session in the folder, with no session id in the line | `run-lifecycle.sh:48-49` (path from `CLAUDE_PROJECT_DIR`, no ownership test), `:98-99` (the line has no session field); fabric-workspace's ledger held 55 hook lines from several sessions, two same-second pairs unattributable |
| D2 | The closure test reads only lines that start with `stage:` and carry `verdict pass`, so a host writing `- stage: 10 acceptance ✓` is read as never closed, and every later session end files the run as abandoned | `run-lifecycle.sh:83-85`; fabric-workspace `run.md` lines 146 and 192 (list form, check mark), line 62 (a checkbox, `- [ ] 10 acceptance`) |
| D3 | Three runs in one tracked file, against the doctrine that the ledger is git-ignored and one file per run | `references/artifacts.md:95`, `references/progress.md:431`; fabric-workspace tracks `.task-pipeline/run.md` and holds runs HB-24, F-15 and N-6 interleaved |

## Shapes each defect can take, and which this change covers (R-008)

D1, who may write: (a) a second session in the same checkout while the run is open
(covered: ownership); (b) the same session after the run closed (already covered by the
closure exit, kept); (c) a successor session resuming after a lost session (covered:
`ledger.py own` appends a new owner line, the last one wins); (d) a payload with no
`session_id` (covered: nothing is written when the ledger has an owner, since the line
could not be attributed); (e) a ledger with no owner line, every ledger written before
this change (covered: written as before, with the session id, or `session unknown`;
the blind review of the first cut found that silence there blinds `checkup` to every
abandoned run already in flight, a regression; `ledger.py own` makes it strict); (f)
the template's own fenced example naming a session (covered: fenced lines own and close
nothing); (g) payload text carrying ` - session X - ` (covered: neutralised).

D2, how acceptance is spelled: `stage: 10 acceptance ... verdict pass` (kept);
`- stage:` / `* stage:` / `+ stage:` / `1. stage:` list forms (covered); `✓` or `✔`
right after the name in place of `verdict pass` (covered); `- [x] 10 acceptance`, `- [x]
stage: 10 acceptance`, `- [x] Stage 10 acceptance` checkboxes and `**emphasis**`
(covered); an unticked `- [ ]` box, and in an added form `verdict fail` or a `✗`
(stay open, tested); false closes the reviews found in the added forms (a mark later in
prose, `spec acceptance criteria`, `preacceptance review`, `- [x] acceptance criteria`,
`- [x] 10 acceptance — rejected`) stay open, tested. Lines the old rule already closed
(`verdict pass` after `next:`, `verdict fail — then verdict pass`) stay closed: the old
rule is not narrowed by this change; `acceptance: ... pass 10/10` with no verdict word or mark (stays open:
the word `pass` inside prose is not a verdict, and guessing it would close runs that
are not closed).

D3, how runs pile up: (a) a new run seeded over a finished one (covered: `ledger.py
start` archives it to `.task-pipeline/runs/`); (b) a new run seeded over an open one
(covered: refused unless `--archive-open`, which files it as archived open); (c) a
ledger tracked by git (covered: `start` refuses and `check` fails with the migration
note; `--allow-tracked` for a host that decided to commit ledgers); (d) a file that
already holds several runs (covered: `check` counts the `Run:` headers and fails over
one; the hook reads only the last run in the file).

## Contract

**Owner line**, a new ledger shape:

```
owner: session <session-id> - <ISO-8601>
```

Written by `scripts/ledger.py start` when the run is seeded, and by `ledger.py own`
when a successor session takes the run over. Append-only; the last `owner:` line of
the current run is the owner. The session id is the one Claude Code gives the session
(`CLAUDE_CODE_SESSION_ID` in its shell, `session_id` in every hook payload).

**Event line**, the hook's shape, one field added before the stamp:

```
event: <compact|session-end|subagent> - <detail> - session <session-id> - <ISO-8601>
```

Readers take the kind as the first word and the stamp as the last field, as before, so
an old reader still parses the new line.

**The current run** of a ledger is everything from its last `Run:` header line to the
end (the whole file when there is none). Ownership and closure are read from it only.

**The hook writes a line only when** the event is one of its three, the current run
is not closed, and either the current run's owner is the payload's `session_id` or the
run has no owner line (then as before, attributed). Every other case exits 0 silently.

**Closed** means the old rule (v1.114.0's, verbatim: a line that starts `stage:` once
stripped, with `verdict pass` and `accept` anywhere) on any line of the current run, or
one of two added forms outside closed fences, emphasis ignored: a list row (or a column-0
`stage:` row) with a `✓`/`✔` right after an id and a name ending in a word starting
`accept`, or a ticked box whose id is followed by at most one more word or a separator,
then a word starting `accept`, then a colon, the end, punctuation or a separator
(`- [x] 10 final acceptance` closes). The mark is the verdict and prose after it is evidence,
never parsed (the fourth review showed a word list over prose both closing and opening
runs it should not); only an explicit counter-verdict on the line wins: `✗`, a
`verdict` other than pass, or fail, skip, rejected, declined, not accepted, not passed.
A `Run:` header counts in column 0 outside closed fences only, as `stage_checkpoint.py`
reads it. Two stricter cuts reopened spellings that closed runs on v1.114.0 (the second and
third blind reviews); the old rule is now read first and never narrowed, and the test
suite checks that as a property.

**`scripts/ledger.py`**, stdlib only, the one parser the hook calls:

| Verb | Does | Exit |
|---|---|---|
| `start --topic T [--session ID] [--archive-open] [--allow-tracked]` | archives an existing ledger to `.task-pipeline/runs/<started>-<topic>.md`, seeds a fresh one with its `Run:` header and `owner:` line | 0 seeded; 2 an open run is in the way, or no session id; 3 the ledger is tracked by git |
| `own [--session ID]` | appends an `owner:` line for a successor session | 0; 2 no ledger or no session id |
| `check` | prints runs in the file, owner, closed or open, tracked or not | 0 one run, ignored; 1 several runs or tracked (with the migration note) |
| `hook` | the hook's body: reads the payload on stdin, appends the event line under the rules above | always 0 |

## Plan

1. Tests first: `test/ledger_test.py` (the four verbs, the closure shapes, the owner
   rules, the hook end to end) and the existing lifecycle cases in
   `test/release_gate_test.py` moved to owned fixtures; seen failing on the old hook.
2. `scripts/ledger.py`; `hooks/run-lifecycle.sh` delegates to its `hook` verb.
3. Negative self-test `005` re-anchored on the new closure branch; a new negative for
   the ownership branch.
4. Doctrine in the same change: `templates/run.md` (the `owner:` and event shapes),
   `references/progress.md` (*The run's own lifecycle*), `references/artifacts.md`
   (one ledger per run, the archive, the migration note), `references/exposure.md`
   (checkup reads the archive too), `references/continuity.md` (a resuming session
   claims the run), `references/stage-00-intake.md` (seed or claim),
   `commands/task-pipeline.md` (its resume line names `ledger.py own`).
5. `npm test` and `npm run test:hooks` green; version, CHANGELOG, handoff.

## Migration note for a host that committed `run.md`

A host that tracks `.task-pipeline/run.md` (fabric-workspace does) stops tracking it
once, keeping the file on disk and its history in git:

```
git rm --cached .task-pipeline/run.md
printf '.task-pipeline/\n' >> .gitignore      # if not already ignored
git commit -m "chore: the run ledger is per run and git-ignored (task-pipeline v1.119.0)"
python3 <skill>/scripts/ledger.py check       # prints the runs the old file holds
```

Then the next run starts with `ledger.py start --topic <slug>`, which files the old
file under `.task-pipeline/runs/` (`--archive-open` when its last run never closed). The
old interleaved runs are not split by the tool: a file whose runs interleave cannot be
cut back into runs by a parser, and a split that guessed would be evidence nobody wrote.
What outlives a run is copied out at stage 10 into committed files, as before.

## Out of scope, filed

The release and build gates (`release-gate.sh:174`, `build-gate.sh:82`) and
`memory-nudge.sh:40` also read only the canonical `stage:` grammar. They are gates, so
the list form fails closed there (a block, never a false pass); widening a gate's
reading is a separate decision, filed as a board row rather than folded into this fix.

## Alignment with the cycle v2 spec (follow-up r3, 2026-11-29)

The spec was written after this branch: fabric-workspace `cycle-v2/spec-20261129`,
`docs/plans/2026-11-29-cycle-v2/spec.md` section 6 rows TP-2 and TP-3, section 7 WP-2
(decision D-17 puts analysis A items 1 to 4 in this package). Read against it, the
branch met TP-2 and missed three things of TP-3 and WP-2:

| Spec says | Branch had | Now |
|---|---|---|
| ledger per run in `.task-pipeline/runs/<run-id>.md`, `run.md` as a pointer | `run.md` was the ledger; a finished one was archived under `runs/` | `start` seeds `runs/<YYYY-MM-DD>-<topic>.md` and makes `run.md` a relative link to it |
| `templates/run.md` with spaced hyphens; `grep -c` of the em dash prints 0 | 35 lines with an em dash (88 dashes, the field separator) | 0; every line shape separates with ` - ` |
| `python3 -m unittest test/ledger_test.py` prints OK | an import error: `test` resolved to the standard library's package | `test/__init__.py`; a `unittest` suite with the spec's four named checks and the whole suite |

**Why a link is the pointer.** Every reader and writer of the ledger opens
`.task-pipeline/run.md` by name: five hooks, `stage_checkpoint.py`, `graph.py`,
`waves.py`, `lessons.py`. A pointer they would have to resolve is a change in each of
them and a miss in any; a link is resolved by the file system, so they read and append
the current run unchanged. `graph.py` already writes through links by `realpath`;
nothing else replaces the file. The one reader that changed is `stage_checkpoint.py`,
which refuses any ledger that is a link (two places for one run's state): the r3 blind
review found every checkpoint refused after `start`. It now follows this one link only
(`run.md` to a regular file in its own `runs/`), keeps the state beside `run.md` and
refuses a second state beside the target; `test/ledger_test.py` runs it through the
pointer, and that case fails on the script before the fix. A host where `os.symlink` fails gets
`run.md` as the ledger itself, printed as `degraded:`, and the next `start` files it.

**Why readers take both separators.** Every ledger written before this release uses
` — `; a reader that took only ` - ` would stop reading every run in flight. So
`stage_checkpoint.py` (stage, review, memory lines), `build-gate.sh` and
`release-gate.sh` (the stage name; the observed exit) and the validator's FL-G4 read
both, spaced, so a hyphen inside a name (`Post-deploy`) never splits it. The writers
that still print ` — ` (`gate-observer.sh`, `stage_checkpoint.py`'s memory events,
`lessons.py`, `waves.py finish`) stay readable; moving them is a backlog row, not this
package (B-259; the review's two narrower readings are B-260).

**Route-plan exceptions (spec D-41, E-1).** They are checked by `cycle_guard.py plan
check`, which is package WP-13's file (PR #200); the spec keeps the two packages' files
apart (section 7), so nothing of it is in this package. PR #200 carries it: at its head
`2f3eaa9` `cycle_guard.py` reads `exceptions` (`valid_exceptions`: rule W-3, a token role,
a positive request count, the plan's own iteration, an `owner_word`), the checks
`fable_call.py exception_allows` makes. At `dbab07a`, when this follow-up began, it read
none.

The template's line shapes also stand in `references/progress.md`'s examples (`holds:`,
`gate:`, `event: memory`, the `stage:`/`iter:`/`touch:` trio); those now use ` - ` too.

## Review rounds (Claude subagents on the subscription, each blind to the others)

| Round | Commit read | Blocking | What changed after it |
|---|---|---|---|
| 1 | `f2cd655` | 1 | an unowned ledger went silent (checkup blind to runs in flight): written as before, attributed; the seeded `Run:` date between backticks; fenced examples own nothing |
| 2 | `2a44a41` | 3 | a wrapped template line closed copied ledgers; stricter parsing reopened old spellings; the state archive could be lost half way |
| 3 | `5851c41` | 3 | old spellings still reopened: the v1.114.0 rule is read first, verbatim, with a property test |
| 4 | `769fc4d` | 1 | a word list over prose closed and opened runs wrongly: in the added forms the mark is the verdict, prose is evidence |
| 5 | `c8d7018` | 1 | a list row with `verdict pass` closed on any name (`5 build`): the added forms need the acceptance name; `verdict passed` is no counter-verdict |
| 6 | `0f76b88` | 0 | doc wording fixed; verdict words inside evidence prose filed as B-214 |
| 7 | `e82f3ed` | 0 | documentation-only delta verified true against the code; this table added |
| r3-1 | `c3a934b` | 1 | the spec alignment: `stage_checkpoint.py` refused the `run.md` link (every checkpoint dead after `start`); it follows that one link now, with a test seen failing first; B-259, B-260 filed |
| r3-2 | `a9ecd07` | 0 | `ledger.py` took any link for its pointer and `stage_checkpoint.py` a linked `runs/`: both follow only `run.md` to `runs/<name>.md` with `runs/` a folder now, tests seen failing first; the gates' other separator readings added to B-260 |
| r3-3 | `571f5c7` | 1 | `ledger.py` took a pointer whose target is itself a link out of the project (state and an `archived` line written outside): both scripts now read one rule (normalised `runs/<name>.md`, a regular-file target, `runs/` a folder); `start` refuses a linked `runs/` and a `run.md` that is a folder; tests seen failing first |
| r3-4 | `555ed95` | 1 | the checkpoint's pointer rule kept a name test `ledger.py` lacks (`--ledger run.md` from inside `.task-pipeline/` was an alias): dropped, test seen failing first; the CHANGELOG line narrowed to `start`; older hand-made-shape paths filed as B-261 |
| r3-5 | `e4332a1` | 1 (docs) | two readers, code and claims. Code: nothing blocking (the normal flow, a legacy ledger mid-run, the degraded path and both gates old against new on the same ledgers). Claims: the handoff's round count, PR #200's head moved on (it reads `exceptions` now), `progress.md`'s ledger examples still with the em dash: fixed; the template's `gate:` shape against its em-dash writer added to B-259 |
| r3-6 | `eec99e3` | 0 | code and claims, with the spec rows: nothing blocking. Notes only: PR #200 moved one commit on and still reads `exceptions`; the *Contract* table above describes `start` and `check` before the pointer (this section supersedes it); the release gate now wants a space before `exit`; two racing `start`s end in the degraded branch with a misleading line and no ledger lost (B-261's class) |

The prompt-lint word ratchet (`test/prompt_lint.py`, never above the committed baseline)
held the doctrine to one statement: `templates/run.md` *Lines* carries the rules, the
other references point there, and `SKILL.md` is unchanged.

<!-- docgate:known-dead 2f3eaa9 dbab07a f2cd655 2a44a41 5851c41 769fc4d c8d7018 0f76b88 e82f3ed c3a934b a9ecd07 571f5c7 555ed95 e4332a1 eec99e3 -->
**Branch commits cited above (29.11.2026).** PR #199 and PR #200 were squash-merged while hosted CI was locked
(#199 as `2707a47`, #200 as `22afc11`), so the branch commits this record names are not in `main`'s history. They
are kept, unchanged, at `refs/archive/2026-11-29/fix/ledger-per-run-cycle-v2` (PR #199's head) and
`refs/archive/2026-11-29/feat/cycle-guard` (PR #200's head); `git fetch origin 'refs/archive/2026-11-29/*'` brings them
back. The marker above lists exactly those SHAs for the documentation gate.
