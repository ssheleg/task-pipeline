# Run ledger: `.task-pipeline/run.md`

> **One file per run.** Seeded at stage 0, appended by every stage, never rewritten.
> Two readers depend on it and neither can work from the agent's memory: the skill's
> `references/loop-guard.md` reads the `touch:` lines to detect churn mechanically, and
> its `references/progress.md` reads the `stage:` verdicts and the `iter:` count to
> print the rail.
>
> **This file is the run's memory after a compaction.** Everything else about the
> run's position lives in a context window that will not survive one.

Run: `<topic>` · started `<YYYY-MM-DD>` · module map: `<path or "none">`
owner: session <session-id> - <ISO-8601>

> Seed it with `scripts/ledger.py start --topic <topic>`: it files a finished run's ledger
> under `.task-pipeline/runs/`, refuses to bury an open one, and writes the `owner:` line.

## Contents

- Lines
- Log
- Why it is not the build ledger
- What closes it, and what survives it

## `read:`: which doctrine this run actually opened

The bundle is 60 reference files and nothing recorded which of them a run read, so **a
skipped file and a read one were indistinguishable**: the class every guard in this
pipeline exists to catch, left standing over the doctrine itself.

`read:` is **written by a hook rather than by the agent**, for the same reason `gate:` is: a
claim about what somebody read, written by the party the claim is about, is not evidence. The
hook is in `hooks.example.json`, matches `Read`, records the path only
when it is inside the bundle's `references/`, deduplicates, and **always exits 0**: a hook
that can fail a `Read` would break every turn in every session.

**That is an intent, not a proof, and the line says so.** This file is the one the agent
appends to at every stage, so nothing in it distinguishes a hook-written line from one an
agent typed: there is no writer field, and `scripts/graph.py` has no provenance check
because the format gives it nothing to check. The doctrine here said *hook-written, never
agent-written* until 2026-08-20: a provenance claim in the file whose whole subject is that
a claim by the interested party is not evidence, which is B-014's class committed by the
mechanism built to close it. So `doctrine` and the `gate:` reader both report **`unattested`**
beside their counts, and the two claims that survive are the ones the ledger can support:
*this line is in the ledger*, and *nobody recorded who wrote it*. Attesting a writer needs a
field this format does not have; inventing one that an agent can also fill would restate the
same claim one level down.

`scripts/graph.py doctrine` reads these lines and prints one of three things:

| It prints | When | Why not just a number |
|---|---|---|
| `unmeasured; no run ledger` | there is no ledger | nothing to read from |
| `unmeasured; the ledger carries no read: lines` | the hook is absent, **or** the run opened no doctrine | two opposite facts, and the ledger cannot separate them, so neither is claimed |
| `N of 60 reference files read; unattested`, then each unread one | the hook is installed and fired | the count alone says there is a gap, not where, and `unattested` says the ledger cannot name who wrote the lines |

**It is a disclosure: no floor, no direction, never a target.** A run that needs four files
and reads four is not worse than one that reads thirty; and the moment the number becomes
something to raise, agents will open files to raise it. There is **no per-file reading
floor** in this pipeline; stage 0's mandatory items are the floor that exists, and they are
not per-file. Inventing one inside a measurement would be a doctrine decision smuggled in
as a count.

## Lines

Append-only. These shapes, and nothing else belongs here (the list is the count: a written one drifts, and this one already had):

```
stage: <id> <name> — gate <auto|manual> — verdict <pass|fail|skip> — <ISO-8601>
iter:  <N> — item <B-NNN or task id> — closed at gate <stage id>
touch: <file> — pass <N> (<stage|round|module>) — reason: <finding id / gate item>
hand:  <N|10> — task "<quoted>" — done <n> — surfaced <n> — decisions <n> — amb <n> (<ids or "— no register">)
       scope <commit>/<env>/<REQ ids> — unverified <n|none-in-scope> (<what, or the literal>)
holds: <stage id> — <n> (<class: what, owner>; … or "none") — enumerated <n>/8 classes, <unlooked: classes not enumerable>
gate:  <stage id> — command "<cmd>" — exit <N> — <ISO-8601>
owner: session <session-id> - <ISO-8601>
event: <compact|session-end|subagent> - <detail> - session <session-id> - <ISO-8601>
event: archived - not closed - session <session-id> - <ISO-8601>
event: memory — <detail> — <ISO-8601>
review: <stage id> — surface <name> — rounds <N> — <returned|approved|unresolved> — <ISO-8601>
finding: <id> — blocking:B<n> | deferred:B-NNN | noise — round <N> — base-repro yes|no|n/a
round: <N> — <reading> — new blocking <k>
agents: <N> — <most sub-agents running at once in round N>
finish: done|budget|blocked — rounds <n>/<max> — releases <n>/<max> — agents <n>/<max>
read:  references/<file>.md            # hook-appended, deduped, UNATTESTED (no writer field)
```

- **`stage:`**: written when a gate **returns**, not when the stage is entered. The
  rail's `✓` is derived from this line and from nothing else; a glyph set from memory
  is a summary that is confidently wrong exactly when it matters.
- **`gate:`**: appended by `hooks/gate-observer.sh` rather than by an agent, and
  **unattested** for the reason `read:` is: this file is agent-written at every stage
  and carries no writer field, so the line's provenance is an intent the format cannot
  prove. It is the only line here that records what a command **did** rather than what
  somebody concluded: the exit code of the stage's declared `gate.command`, observed. The
  `stage:` line above it is the agent's claim, and the release gate requires the
  two to agree: without this, a gate reads a claim written by the party it
  constrains and confirms an assertion with itself. Absent where the project
  declares no command, and the release gate then degrades to the claim alone.

- **`event:`**: written by `hooks/run-lifecycle.sh`, the three moments this file
  otherwise cannot show. `compact` marks the boundary the ledger exists *because
  of*: without it a resumed run cannot tell a compaction from nothing happening.
  `session-end` marks a run whose session ended without reaching acceptance, which
  is what `/task-pipeline checkup` looks for and what was previously invisible: the
  ledger simply stopped, and a stopped ledger looks exactly like a run still in
  progress. `subagent` records one finishing, so the `hand:` count below has
  something to be checked against other than itself (`unknown` when the payload
  names no agent type). After acceptance the hook writes none of the three. Its fields
  are separated by ` - `, not an em dash.

  **Only the session that owns the run writes them, and the line names it.** The hook
  once wrote every session's events in a folder into one shared ledger with no session
  id (cycle v2, 2026-11-29: 55 lines in one host's ledger, two same-second pairs nobody
  could attribute). Now the payload's `session_id` must be the run's last `owner:`
  line. A ledger with **no** owner line (seeded before ownership existed, its run
  perhaps in flight) is written as before, now attributed: silence there would blind
  `checkup` to abandoned runs already under way. **Acceptance** is read in three row
  forms hosts write, each starting in column 0, markdown emphasis ignored: the
  canonical row (`accept` before the line's first `verdict`, and that verdict
  `pass`, the rule this line always had), the list form `- stage: 10 acceptance ✓`
  (the same rule, or a check mark right after the name), and a ticked box `- [x] 10
  acceptance` (the stage id, then a word starting `accept`, and nothing after it
  saying fail, pending, blocked or `✗`). An unticked box, a first verdict that is not
  `pass`, or the word `pass` in prose leave the run open. All of it is read from the
  **current run** (the file's last `Run:` header on), never inside a fenced code
  block or from an indented line, so this template's examples and wrapped prose own
  and close nothing. The parser is `scripts/ledger.py`, which the hook calls.
- **`owner:`**: which session owns the run. Written by `scripts/ledger.py start` when
  the run is seeded, and by `ledger.py own` when a successor session takes it over after
  a lost or ended session; the last one wins. The id is the one the host gives the
  session (`CLAUDE_CODE_SESSION_ID` in a Claude Code shell, `session_id` in every hook
  payload), a token of letters, digits and `. _ : -`.
- **`event: archived`**: written by `ledger.py start --archive-open` on an open run it
  files away unclosed, so the archive says the run was never accepted, and by whom.

  **It never writes a `hand:` line.** That shape carries `done`, `surfaced`,
  `decisions` and `amb`: judgements only the agent holds, and a hook filling them
  in would fabricate the evidence the line exists to provide.

- **`iter:`**: one line per iteration closed. The progress line's counter is
  `grep -c '^iter:'`, never a number anyone remembers.
- **`hand:`**: one per hand-back, at an iteration's close and at stage 10
  (`references/progress.md` → *The hand-back*, inside the skill). The
  narrative goes to the operator; **this line is the trace it leaves**, and it exists
  because v1.43.0 shipped a gate criterion with no artefact behind it: every guard could
  check that the instruction was still written, and none could check that a run obeyed
  it. A later audit reads `grep -c '^hand:'` against `grep -c '^iter:'` and the two
  should agree, plus one for stage 10.
  **`amb` prints its ids or `— no register`, never a bare `0` with nothing beside it.**
- **`review:`**: one line each time the person reviewing a visual surface's contact sheet
  answers it: `returned` with triples, `approved`, or `unresolved` items they took over.
  `rounds` is the sheet's `review_rounds` after that answer: the count of human passes the
  surface took, written where it happened rather than recalled at the end
  (`references/browser.md` → *The visual half*). `scripts/stage_checkpoint.py` carries it
  into the checkpoint of the stage it names, and stage 10 copies the last one per surface
  into the acceptance file. **It is a measurement, never a target**: a number of passes to
  beat is an instruction to stop showing the sheet.
- **`finding:`**: one line per finding, written when it is found and before anyone fixes
  it (`references/finish-line.md` → *Triage at discovery*, inside the skill). The class is
  one of `blocking`, `deferred`, `noise`; a blocking line names its test, one of `B1`, `B2`,
  `B3`, `B4`; a deferred line names its board row. `base-repro` says whether the failure
  reproduces at the iteration's Base: `no` is a finding this iteration caused.
- **`round:`**: one line per finish-line round, **clean rounds included**: its number, the
  independent reading it ran (an audit axis, an observer, the post-release readback) and how
  many new blocking findings it produced. A clean round leaves no `finding:` line, so without
  this line two clean rounds and no rounds look the same; `scripts/waves.py finish --ledger`
  counts the rounds from it and refuses when its counts disagree with the inventory.
- **`finish:`**: one line when the iteration stops, beside stage 10's verdict: `done`,
  `budget` or `blocked`, with the rounds and releases spent against their budget. The
  block under it is `references/finish-line.md` → *The finish block*;
  `scripts/waves.py finish` computes the verdict from the inventory.
- **`touch:`**: one line per file per pass, and the reason names **what forced the
  edit**: a finding id, a failed gate item, an operator instruction. *"Cleanup"*,
  *"polish"* and *"while I was there"* are not reasons; they are churn with better
  manners.

A `skip` verdict carries its reason on the same line: a skipped stage and a stage
never entered look identical from outside, and they mean opposite things.

## Log

```
owner: session 6f1c2d3e-0000-4000-8000-000000000001 - 2026-08-10T11:10Z
read:  references/grill.md
read:  references/knowledge-sources.md
stage: 0 Intake — gate manual — verdict pass — 2026-08-10T11:14Z
iter:  1 — item B-025 — closed at gate 0
stage: 1 Docs study — gate auto — verdict pass — 2026-08-10T11:31Z
touch: src/export.ts — pass 1 (stage 5) — reason: TASK-3
touch: src/export.ts — pass 2 (stage 5) — reason: F-014
touch: src/export.ts — pass 3 (stage 5) — reason: F-014
event: compact - auto - session 6f1c2d3e-0000-4000-8000-000000000001 - 2026-08-10T11:58Z
event: subagent - general-purpose - session 6f1c2d3e-0000-4000-8000-000000000001 - 2026-08-10T12:00Z
gate:  6 — command "npm test" — exit 0 — 2026-08-10T12:02Z
review: 6 — surface landing — rounds 1 — returned — 2026-08-10T12:02Z
finding: F-021 — blocking:B3 — round 1 — base-repro no
finding: F-022 — deferred:B-118 — round 1 — base-repro yes
round: 1 — exit checks + audit axis seams — new blocking 1
agents: 1 — 2
finding: F-023 — noise — round 2 — base-repro n/a
round: 2 — exit checks + observer — new blocking 0
round: 3 — exit checks + post-release readback — new blocking 0
stage: 6 Tests — gate manual — verdict pass — 2026-08-10T12:03Z
hand:  3 — task "add CSV export to the orders table" — done 2 — surfaced 1 — decisions 1 — amb 2 (OQ-0007, ledger row 4)
       scope 5f21ac3/node-24-linux/REQ-001,REQ-004 — unverified 1 (XLSX path: no fixture)
holds: 5 — 2 (worktree: build-csv-export, this run; container: pg-test, this run) — enumerated 8/8 classes
holds: 10 — none — enumerated 7/8 classes, unlooked: containers (no docker on this host)
finish: done — rounds 3/3 — releases 1/2 — agents 2/2
```

The last two lines are a **trip**: the same file, two consecutive passes, the same
reason. `references/loop-guard.md` → *Detection* item 2: the fix did not fix it, or
the two passes disagree about what *fixed* means. Stop editing and run the break
protocol; do not dispatch a fourth pass.

## Why it is not the build ledger

`.task-pipeline/build/<plan>/progress.md` covers **one stage**: stage 5's tasks, and
whether a task was already dispatched (`references/build.md`). This file
covers **the run**: stage verdicts, iterations, and every repeating pass anywhere in
the pipeline, including the loops between stages that the build ledger cannot see.

Keeping them separate is deliberate. A run that has no stage-5 work still loops, still
re-enters stages and still needs a rail: and it would have no ledger at all if the
run's memory lived inside the build directory that stage 5 deletes.

## What closes it, and what survives it

**This file is git-ignored**: `.task-pipeline/` is, and this lives inside it. It is
the run's working memory, not its record: it exists to survive a **compaction**, which
is a different problem from surviving the run.

So stage 10 **reads it and copies out what outlives the run**: the pass counts and
any loop-guard ruling go into the acceptance file and the retro stamp, which are
committed. What is not carried out is gone when the directory is cleared, and that is
the correct outcome for a `touch:` line whose finding has been closed.

**One file per run, and the next run does not write into this one.** `scripts/ledger.py
start --topic <topic>` moves a finished ledger to `.task-pipeline/runs/<started>-<topic>.md`
(never overwriting one) with the run's workflow state (`memory.json`) beside it, then
seeds the new run. Over an **open** run it refuses: resume it (`ledger.py own`), or file
it unclosed with `--archive-open`. A run in progress in another session belongs in that
session's own worktree. `ledger.py check` prints how many runs the file holds, its owner,
whether it closed, and whether git tracks it; it fails over one run or a tracked file.
A host that committed this file gets the migration note from `check` and from
`references/artifacts.md` inside the skill.

Never treat it as evidence in a later run. A file that is not in git cannot be quoted
at a commit, and a claim nobody can navigate to is the thing this repository's
documentation canon exists to refuse.
