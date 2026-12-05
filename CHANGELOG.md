## v1.134.0: a later rotation archives only its own stamps and links the earlier block (B-316)

Guards: 544 → **544** (unchanged; the fix is in `retro_budget.py` and its regression suite, not a validator guard).

On a floor whose stamps had already rotated (a `Rotated out: 63 oldest …` line over a table of eleven rows),
`retro_budget.py migrate --write` printed `64 oldest rotated` and copied the 63 earlier stamps into the quarter's
archive a second time. `verify` passed, and the duplicate hid a planted defect of sheleg-design's own self-check
(Fabric board finding aef6efd4, 2026-11-23; reverted there in sheleg-design PR #68). The cause was the B-246 rule
for one pointer line per archive, which kept that line by re-archiving the earlier blocks with each new rotation.

- `scripts/retro_budget.py`: a later rotation writes a block with only its own stamps and one
  `Continues: N oldest run stamps, verbatim above sha256:<64 hex>` line per earlier block. The floor still holds
  one `Rotated out:` line per archive, with the total count. The legacy merge of several lines for one quarter
  names the earlier blocks the same way. `verify` follows every link and names a link that does not resolve;
  `resolved_text()` returns everything a pointer proves.
- `test/audit_regressions/diet_retro_budget.py`: the new case rotates six stamps, then one more. It checks that
  the archive is appended to and not rewritten, that each earlier stamp appears exactly once, that the new block
  holds only the new stamp and links the earlier one, and that the pointer still proves all seven. A negative
  control edits the earlier block after it was linked; `verify` must fail and name the link. The case is red on
  `main` (`an already archived stamp was archived again`) and green here. The B-246 cases now prove the stamps
  through the chain, and the legacy-merge case also checks that no stamp is archived twice.
- `references/retrospective.md`: the rotation sentence says what the archive now holds.

## v1.133.0: the owner's task cycle in the stages (entry check, Figma, A/B by traffic, the release planned whole, production by the direction lead, a PDF report)

Guards: 544 → **544** (this version adds none; the six rules are doctrine).

The owner set one cycle for every task of the harness on 2026-12-04 (fabric-workspace `knowledge/authority.md`, the
task cycle section). Each rule now sits in the stage that owns it:

- Stage 0 (`stage-00-intake.md`): **the entry check** inside the gap check, so the short path runs it too: the context
  is enough, the task is understood, the resources (access, accounts, data, design, budget) are available and verified;
  a gap is closed or recorded as a prerequisite with its owner, never a silent start.
- Design review (`design-review.md` → *Mockups live in Figma*): a task with a design has its mockups in Figma, found
  through the owner's admin access (Figma MCP, the web API as the fallback); a missing frame or a refused access is a finding
  with its gate, never a skipped step.
- Stage 4 (`stage-04-plan.md`): **A/B by traffic**, decided by the strategist, product and analyst roles, naming the
  traffic it read (no traffic, no A/B test); **the release planned whole**, post-release support included, also when
  the run does not roll out.
- Stage 7 (`stage-07-lint-deploy.md`): **production by the direction lead's recorded decision**; dev, test and a notice
  to everyone involved go first; other approvals only where the project's automation mode asks for them.
- Stage 10 (`stage-10-acceptance.md`): **every task ends with a PDF report** (what, how, how it works), the acceptance
  file staying the record.

To keep `prompt_lint.py`'s word ratchet from rising, history sentences that changed no rule were cut from
`retrospective.md`, `loop-guard.md`, `stages.md`, `spec.md`, `exposure.md`, `gates.md` and `artifacts.md` (what a
section said until a date); the rules they sat beside are unchanged, and the baseline is lowered to the new totals.

Doctrine only: no mechanical check yet. A plan-template section and an acceptance item for the PDF are the candidates
for one.

## v1.132.0: a long test run asks for the build slot itself, stops when its session is gone, and clones its copies (B-332, B-334)

Guards: 544 → **544** (unchanged; the change is a runner's lifeline and its suite, not a validator guard).

A mutation run of `test/negatives.py`, started as a direct `python3` command rather than through npm, ran on the
shared build host outside its queue's slot and went on for four hours as launchd's child after the session that
started it had ended. It was the largest share of that host's overload. The npm scripts already open with
`resource_guard.py heavy`; the direct command never passed that line, and nothing tied the run to its session.

- `test/run_lifeline.py` (new): `admit()` calls the same `heavy()` the npm scripts use, so there is one rule and
  one implementation; `watch()` records the run's ancestors at the start and stops the run when its parent changes
  or a recorded ancestor is gone (the session died above a wrapper that is still alive, such as the slot client).
  Stopping signals the run's own descendants, runs its exit handlers (which remove its copies) and exits 3. A run
  started under pid 1, as in a container, is not an orphan: only a change counts.
- `test/negatives.py`: asks for the slot before it locks or copies anything (exit 6 with the slot command on the
  shared host outside the slot; a listing is never refused), and on losing its session cancels its plants and
  removes the fixed copies and the snapshot.
- `test/certify_mutations.py`: the same admission and lifeline; the copies alive at that moment are removed.
- `test/lifeline_test.py` (new, in `npm test` and `npm run test:all`): 22 cases. Admission for both runners on the
  simulated shared host inside and outside the slot and on another host; the lineage reading as pure cases; and real
  processes for a dead parent, a dead session above a live wrapper and a live-session control.
- `test/cheap_copy.py` (new, B-334 first half): every negative case copies the whole run snapshot (`cp -R .`),
  eight at a time; one full run on the shared build host wrote 14.7 GB in 21 minutes (2026-12-03). The runner now
  puts a `cp` of its own first on the plants' PATH for the run, the host's `cp` with the clone flag (`cp -c`,
  APFS clonefile; `cp --reflink=auto` on Linux), kept in the run's folder and removed with it. A clone shares
  blocks until one side writes, so a copy costs metadata, not data, and a write to it never reaches the source.
  No case file changes: some payloads search the workflow text for the literal copy paths (why B-075 kept them).
  A probe keeps plain `cp` where no clone works, the runner prints which it uses, and
  `TASK_PIPELINE_NEGATIVES_CLONE=0` turns it off.
- `test/cheap_copy_test.py` (new, in `npm test` and `npm run test:all`): 17 cases. The flag per platform (never
  GNU's unrelated `cp -c`), the probe refusing a `cp` that rejects it, the shim copying a tree with a symlink
  and overwriting a file exactly as plain `cp` does, a write to the copy not reaching the source, the opt-out, and
  the runner arming it in its own folder before the first plant.
- `docs/evidence/backlog.md`: B-332 closed with this change; B-333 opened for the two sibling copies of the runner
  in other family members, which have neither half yet. B-334 opened for the copy volume of a full negatives
  run (14.7 GB in 21 minutes, measured) and its fixed copy names in the shared temporary folder; its first half
  (clone copies) ships here. B-335 opened: a listing of the runner waits for the family scratch lock.

## v1.131.2: the last four living Russian lines leave the system text (order 72185b98)

Guards: 544 → **544** (this version adds none).

- **`scripts/cycle_guard.py`:** the W-26 comment carries the owner's rule of 2026-11-30 as an English paraphrase and
  points at CHANGELOG v1.121.0, where his words stay verbatim. The scanner reads a code comment line by line, so a
  quote opened on one line and closed two lines later left the middle line unquoted.
- **`test/spec_protocol_test.py`:** the Russian `Exceeded` heading the parser must accept is written with `\u` escapes;
  the string the test builds is byte-identical, and no Cyrillic sits in the source.
- `python3 tools/lang/cyrillic_scan.py check .` goes from 4 lines to exit 0. This closes the family's English-docs row
  for this repository: the translation PR #195 of 2026-11-30 was overtaken by `main`, which already carried the rest.

## v1.131.1: a copy that only inherited a committed run ledger stays clean, so Switchboard can remove it

Guards: 544 → **544** (1.131.0 brought 544; this version adds none; the new checks are cases in `test/ledger_test.py`
and `test/memory_nudge_test.py`).

The Observatory disk repair on the Mac Studio (2026-12-03) found 29 `dispatch-*` worktrees holding 5 GB, and the copies
of that day alone about 20 GB. Switchboard removes a dispatch copy only when `git status --porcelain` is empty. Four
host repositories track `.task-pipeline/run.md` from before v1.119.0, with no `owner:` line, and v1.119.0 kept writing
an unowned ledger so `checkup` would still see abandoned legacy runs. So every dispatch session's end appended
`event: session-end ... run not closed` to a run it never took part in, and `memory-nudge.sh` left two untracked
markers beside it: no copy was ever clean, and the line was false evidence of an abandoned run.

- `ledger.py hook` writes nothing into a ledger this working tree only **inherited**: byte for byte HEAD's blob for
  that path (`ledger.inherited`: one `git ls-tree`, the file's blob id computed in Python, so `skip-worktree` cannot
  hide a live run; 1 s timeout inside the 1.5 s `SessionEnd` budget; asked only for an unowned ledger; the whole hook
  about 0.05 s). A tracked ledger this tree already changed, an owned one, an untracked or ignored one and
  one outside git are written as before, so no run's evidence is lost: a real run keeps its copy dirty until the run
  commits or archives its ledger.
- `memory-nudge.sh` is silent on an inherited ledger, and keeps its markers in the git dir
  (`<git dir>/task-pipeline/<hash of the ledger's folder>/`, per worktree, gone with it, found without a process);
  outside a checkout, beside the ledger as before. It reads the marker before asking git, and loads `ledger.py` by
  file from the plugin (or `CLAUDE_PLUGIN_ROOT`), never off the working directory, so a host's own `ledger.py` or
  `stage_checkpoint.py` cannot answer for the plugin's.
- Decision and the options weighed: `DEC-0008`, `docs/evidence/plans/2026-12-04-dispatch-ledger-inherited.md`.
- A blind unit review of the first cut found the shared marker (two ledgers in one checkout nudged on every
  switch), the 2 s timeout over the budget, `skip-worktree` hiding a live run and the working-directory import; each
  has its case and its fix here.
- Tests: `test/ledger_test.py` seven new cases, end to end in `l2_a_dispatch_worktree_stays_clean` (a
  `git worktree add` copy of a repository that commits an unowned ledger, every lifecycle event and a nudge, then
  `git status --porcelain` empty); `test/memory_nudge_test.py` the inherited and marker cases. Both were run red
  against v1.131.0 first.

Two checks were already red on main after #210 and blocked any release, so they are fixed here: README's conformance
sentence states the measured `description` (294) and `SKILL.md` lines (214), and `SKILL.md` is back under its
16,650-byte headroom bound (`test/audit_regressions/diet_proportional.py`) by four words, with no change of meaning.

Copies already left dirty by earlier versions carry only that one line and the two markers; this version does not
touch them.

## v1.131.0: decisions carry their origin, and a better way found is said (order 807)

Guards: 544 → **544** (1.130.0 brought 544; this version adds none; the new checks are cases in `test/spec_protocol_test.py`).

The owner's standing principle of 2026-12-03 (order 807, relayed by the Fabric CEO): know why a decision stands,
check the operator's words against what he recorded, and when research finds a better way within the same meaning,
do it and say so, at the plan and again at acceptance; with no open question, move on.

- `spec_protocol.py check` refuses a `## Decisions` section without a table of decision, origin (`decided` or
  `undecided`), by, when and why (`none: <why>` passes), and a spec whose research dossier names a better option in
  `## Better than decided` without an `## Exceeded` (or `## Превзошли`) block carrying `Decided:`, `Found better:`
  and `How it works now:`.
- `spec_protocol.py gate --plan` refuses a plan that does not repeat the spec's `## Exceeded` block.
- Doctrine: `references/spec-protocol.md` section 5; stage 0 checks the request against recorded decisions; stage 4
  opens the plan with the block; stage 10 repeats it as the result.
- Tests: `test/spec_protocol_test.py` 37 cases (4 new); the medium fixture now carries a Decisions table.

First cut as v1.130.0 on PR #205; main took v1.130.0 for the spec-only tier (PR #206, 03.12 11:03 UTC), so this
change is merged onto main and takes the next number (CEO decision, 03.12 11:12 UTC).

## v1.130.0: the spec-only tier for one step, the session on the main tier, and the check that holds it

Guards: 544 → **544** (1.129.0 brought 544; this version adds none).

First built as v1.117.0 on GitHub PR #197, stacked on the release train #192 to #196. The train stopped on
2026-11-30 while main shipped to 1.129.0 without it, and the work never depended on it (its base, `4826d54`, is on
main), so the same change is re-cut onto main 1.129.0 with no content change and takes the next free number.

The owner's order of 2026-11-28, relayed by the Fabric CEO: every session runs on Opus; Fable writes specs, analyses
and checks final specs, adjudicates judges and runs an audit the owner ordered. A step the owner asks to do with Fable
uses Fable for that step alone, the session returns to Opus, and the pipelines must enforce and check it. Until now the
pipeline recorded one model at preflight and nothing about which model a step really ran on, so a session left on the
expensive tier for the whole run passed every gate.

- **`scripts/model_policy.py`** (new, standard library): `record` books one `model:` line per step in the run ledger,
  read from what ran (a subagent's transcript, every assistant message's model; an API answer's `served_by`), a
  `--model` declaration booked as `source=declared`; `stage-entry` books the session's own model at each boundary
  (found by `$CLAUDE_CODE_SESSION_ID`) and warns from stage 5 when the session sits on the spec-only tier; `check`
  exits 1 when the last record of a step puts that tier on a role other than `spec`, `spec-review`, `adjudicate`,
  `audit`, or on the session at all. No `model:` line is reported as unmeasured, never as a pass. A re-run under the
  same step name replaces the verdict; the ledger keeps both lines. A host renames the tier in
  `~/.config/task-pipeline/models.json`; the built-in tier word is `fable` (a tier name, not a vendor id).
- **`graph.py certify`** runs the same check first and refuses before anything is written (`--ledger`, default the
  `run.md` beside the graph).
- **`plan_audit.py --models`** refuses a stage map naming the spec-only tier: a stage map moves the session.
- **`meanings.py write`** books the served model in the run ledger when one exists (`--ledger`).
- Doctrine: `references/model-tiering.md` *One step on the spec-only tier*; the default is the main tier, not "the
  most capable model"; the plan-then-execute profile never names the spec-only tier. `SKILL.md` *Model*, stages 2 to 5,
  `spec-protocol.md` (steps 2 and 5) and `consilium.md` (the judge's role) follow. The prompt-lint words stay at main's
  baseline of 194,901 (one phrase in `spec-protocol.md` cut on the re-cut); bold and em dash fell and are rebaselined.
- Tests: `test/model_policy_test.py` (19 cases), `test/graph_test.py` three certify cases, `test/spend_test.py` the
  ledger line of `meanings.py write`, `plan_audit.py --self-test` the stage-map case.

## v1.129.1: 1.129.0 as it reaches GitHub; two backlog rows reworded

Guards: 544 → **544** (unchanged; no code, doctrine or test changed).

**1.129.0 was never published on GitHub.** Its tag stands on our Forgejo only. The mirror that carries the default
branch and release tags to the public GitHub repository runs an IP gate on the diff it would publish, and that diff
held text the gate matched to a private store. 1.129.1 carries exactly 1.129.0's code and doctrine to GitHub; install
1.129.1, not 1.129.0. The 1.129.0 tag is left where it is (a published tag is never moved).

- `docs/evidence/backlog.md`: B-330 (negatives share fixed scratch paths) and B-331 (the release gate reads the
  session's project instead of the tagged repository) are rewritten in plain words: the defect, how to check it and
  the fix shape, with no machine paths, times, run numbers or internal ids. Both now sit at the top of the open table,
  so the change no longer borders rows the gate holds.

## v1.129.0: the task's watcher, a session bound to the one watcher that keeps its task (order 687); heavy suites on the Studio only in the build slot (order 705)

Guards: 541 → **544** (1.121.0 brought 541; this version adds 3, negatives 564 to 566).

The owner, 2026-12-02 (relayed by the Fabric CEO, order 687): every running task gets a watcher at harness level,
independent of sessions; an order goes to the task's watcher at once, and the watcher assigns or raises a session,
records why none existed, prioritises and regulates load. Built on order 677's route stage (#223, merged as
`96d6be1`), so the stage 0 bullets do not conflict.

- `references/continuity.md`: *What a watcher may do unasked* and *Waits outlive turns* merged and tightened (no rule
  dropped); the task's watcher is the first durable trigger; new *The task's watcher*: one watcher per board task, a
  `watcher:` ledger line and first board note, heartbeat while held, release with a handoff (task id, state, next
  step, evidence), subtasks under a watcher, no start the watcher holds for load, `watcher: none - <reason>` where the
  host has none. The full norms on Fabric (acceptance with cause classes, load against the runway, the journal in
  `fabric-event/1`, the registry part) live in `working-with-fabric` (fabric-agent-adapter).
- `references/stages.md` stage 0: the run is bound to its task's watcher.
- `templates/run.md`: the `watcher:` line shape and a Log example; `references/progress.md` header line 4 names it.
- `test/validate.py` G3: the two watcher clauses in continuity.md and the stage 0 binding are contractual; negative 564
  plants the loss.
- Order 705 (the CEO, 2026-12-02, after a direct `npm test` and `test:all` of this repository on the Studio drove the
  shared host's load to 596): `resource_guard.py heavy [--slot build] [-- <command>]` refuses a heavy suite on the
  Studio host (`hostname` in `TASK_PIPELINE_STUDIO_HOSTS`, default `aiteam1`, or `STUDIO_AGENT_ON_HOST`) unless it
  runs inside the queue's slot of that kind (`STUDIO_SLOT_KIND`, or a `studio slot <kind>` ancestor); exit 6 names
  `studio slot build -- <command>`. `npm test`, `npm run test:all` and `npm run test:negatives` start with it;
  `references/stage-06-tests.md` names it. Tests: 8 cases in `test/design_gate_test.py`; `test/validate.py` fails a
  heavy suite without the guard; negatives 565 (the guard dropped from `test:all`) and 566 (the guard waving a direct
  run through).
- Prompt-lint words held at the baseline of 194901 by tightening continuity.md's intro, the merged watcher paragraphs
  and one rationalization row that restated them.

## v1.121.2: the X link opens the profile, not the follow dialog

Guards: 541 → **541** (1.121.1 brought 541; this version adds none).

- **README's link to @sshlg93 is the profile itself.** It pointed at `x.com/intent/follow`, which
  opens X's follow dialog instead of the profile; it now points at https://x.com/sshlg93, with the
  visible text unchanged. Owner order of 2026-12-02, relayed by the Fabric CEO. Nothing else changes.

## v1.121.1: the installer never starts npm for the routing block (order 698)

Guards: 541 → **541** (1.121.0 brought 541; this version adds none; the new case file is a test, not a guard).

`offerRouters()` in `bin/task-pipeline.js` spawned `npx --no-install sshlg-skills routers --member task-pipeline` at
the end of every plain install. In a fresh HOME, which is how `test/install_test.sh` (4 runs) and `test/validate.py`
(1 run) drive the installer, that was a cold npm asking the registry for the launcher and then giving up. On
2026-12-02 about 15:18 UTC dozens of them ran at once on the Mac Studio (load 231 on 16 cores) while agents ran this
suite in parallel (Fabric CEO order 698: «если не работает, сразу чинить»).

Now the step runs the launcher's own installed copy with node (`~/.sshlg-skills/launcher/<version>-<digest>`, the
newest with `.complete`; `SSHLG_SKILLS_LAUNCHER` names one), never npm and never the network. It prints the command
instead when no copy is installed, when the machine's load per core is above `TASK_PIPELINE_ROUTERS_MAX_LOAD`
(default 1.5, W), or when `TASK_PIPELINE_NO_ROUTERS` is set. Test: `test/offer_routers_test.py` (7 cases, a recording
`npx` on PATH proves no call), in `npm test`.

## v1.121.0: W-26, the previous task runs again after a change to the system or the harness (#cycle-v2)

Guards: 541 → **541** (1.120.0 brought 541; this version adds none).

This is also the first version npm can carry B-375 in (the family's refusal phrases "no docs", "on my word",
«без доков», «на словах» in `evidence-docs` and "no diagnosis", «без диагностики» in `project-audit`, from 1.120.0):
the `v1.120.0` tag's own tree fails its validator, because its retro declaration landed after the tag (#210), so
that tag cannot be published as it stands. It also carries the cycle guard's Codex round 1 fixes (#207) and the
rule for merging while hosted CI is unavailable (#204). `references/cycle-guard.md` is tightened back under the prompt-lint word ratchet
(#212 left `main` 2 words over the baseline of 194901 after #207's growth; now 194897), with no rule dropped.

The owner, 2026-11-30 ~16:02 UTC, relayed by the Fabric CEO: «когда мы работаем проектами и улучшаем какую-то систему
или харнесс, мы сразу же применяем и пробуем по новой предыдущую задачу, проверяя, как она работает ... как можно
меньше прогонов, но не меньше трёх». `cycle_guard.py`: `plan check` refuses a step with `harness_change` that plans
fewer than 3 reruns (`rerun_of`, each naming its `rerun_task`); `record --findings N` stores what a run left; `audit`
finds a harness change that ran with fewer than 3 reruns or its last 2 not clean (W-26). Schema: the three step fields.
Doctrine: `references/cycle-guard.md`. Tests: 8 in `test/cycle_guard_test.py` (W-26). Cycle v2 spec D-105.

## v1.120.0: the cycle guard, the cycle watcher's rules W-1 to W-13 refused in code (#cycle-v2)

Guards: 541 → **541** (1.119.0 brought 541; this version adds none).

The owner's words of 2026-11-29 (cycle v2, the cycle watcher): every step of the cycle marked in advance
`subscription` or `tokens`, tokens only for the spec and the final verdict; a token agent ends right after its step;
a fallback only to a route the plan allows; a budget per step and per cycle with a stop; a journal of every call; an
alarm to the CEO on any deviation; a test for every rule. Before it, the only token rule was doctrine
(`model-tiering.md` *Roles and money*), and spend that drifted to forbidden roles was found afterwards, in a report.
This release follows the cycle v2 spec, revision 3 (fabric-workspace `cycle-v2/spec-20261129`,
`docs/plans/2026-11-29-cycle-v2/spec.md` sections 3, 6 row TP-1 and 7 WP-1); an earlier draft of this PR had its own
CLI (`plan-check`, `check-step`, `claim`, `cycle-route/1`) and was replaced before any release.

- **`scripts/cycle_guard.py`** (new, standard library only): `plan check|freeze|amend`, `authorize` (with
  `--dry-run`), `record` (a call, `--event` for a watcher's observation, `--import` of a watcher journal), `release`,
  `gate`, `audit` and `status --json`, all over `--dir docs/cycles/<iteration>`. Exit 0 ok, 2 schema or usage, 3
  refused with stdout `refused: W-<n> <reason>`, 4 deviation. Rules: W-1 (only frozen-plan steps, the plan's hash
  checked against the last freeze or amend), W-2 (route, provider, model, machine), W-3 (two token roles, one request
  each, every request counted, failed and cut ones included; an `exceptions` entry with an `owner_word` board message
  id lifts the iteration's cap for that role's single request, never a retry, never across iterations, D-41 E-1;
  it applies only when named with `authorize --exception <id>`, and only when the committed registry
  `tools/cycle/exceptions.json` (`cycle-exceptions/1`; no override: no `--registry` flag, and a plan's
  `hooks.registry` is refused) holds an identical entry, the file is tracked and unchanged, and its blob equals the
  one on origin's default branch after a bounded 10 s fetch (an unreachable origin refuses), D-60: the cv2-i0 drills
  showed `authorize` applying E-1 unasked and never reading the registry, and the Codex judge (round 1 on PR #200)
  an unmerged registry commit granting it; the blob is read at the literal Git path in HEAD and on origin, and a
  symlinked `tools`, `tools/cycle` or file grants nothing, since round 2 on PR #207 redirected both reads to a merged
  `alt/exceptions.json`), W-4 (a token actor is single use), W-5
  (fallbacks in list order, never onto tokens, a builder's cross-machine move only with a pool), W-6 (attempts; the
  worst case plus what the step spent and holds in open reservations, so two reservations never pass one step's
  budget), W-7 (USD, token requests, slots, session minutes and judge calls reserved under `fcntl.flock`, each
  dimension on its own, D-42: a USD STOP refuses only a step with a USD worst case, a session-minute STOP only a step
  holding a slot, so a zero-USD subscription judge still runs; reserve roles exempt from the stop, `judge` among them
  only for the closing stages L4a to L8, which draw on `reserve.closing`, the judge calls and session minutes kept
  from the other stages; a slot freed only by `release --evidence` with verified termination, expiry alarms and never
  frees; a release before the record keeps the reserved USD and minutes counted until a call paired with that
  authorize replaces them, since round 3 on PR #207 imported a zero-cost call under the released reservation by
  another actor, dropped the retained USD to zero and let a second authorization pass the step's budget; the
  dispatcher's `queued` record keeps the
  reservation open and closes no stage), the gate half of W-8 (each `authorize` closed by its own terminal call, the
  same reservation id and actor, with an explicit terminal outcome; a call with no authorize closes no gate, L5's
  final-verdict gate included; `record --import` refuses a file whose call lacks an actor or an outcome of the set,
  or gives seconds or cost that are not numbers, and counts missing ones as the step's whole budget, since round 3
  on PR #207 imported a call with no outcome and closed B2), W-9 (one alarm per key through `hooks.escalate`, every record in alarm.py's shape appended first in one write, never waiting on alarm.py's lock, then the
  hooks started in their own session after the journal lock is released, at most 10 s waited; a journaled alarm with
  no record counts as undelivered; an undelivered alarm in
  `alarms.jsonl` shuts every gate), W-10 (a Studio dispatch carries request id, thread id and tags; a restart inherits
  them), W-12 (a verdict file bound to the iteration and the judge step; who judged, and in which family, is the
  judge's authorize, never the file's or the call's claim: `record` and `record --import` refuse a call whose route,
  provider, model or machine differs from its authorize's, since round 2 on PR #207 imported a `codex` call under a
  `claude-code` judge's reservation and closed B4) and W-13 (typed gates: `judge`, `mechanical` from the frozen plan with `expect_exit`, `final-verdict` on
  L5 with the receipt or the `not-final` ruling, which blocks cycle acceptance; a mechanical command runs outside
  the journal lock, so a gate command may call the guard itself, as D1's `plan freeze --check-only` does). The plan's envelope, reserve and
  answer-room rules are `plan check` refusals. Watcher events (`watch.peer.<role>`, the session ladder) are journaled
  by `record --event` without a plan step: they observe and grant nothing.
- **`templates/route-plan.schema.json`** (new): the route-plan/1 shape; the rules stay in `plan check`.
- **`references/cycle-guard.md`** (rewritten): the plan, the commands, the rules, where the guard sits, its
  rationalizations. Reached from `SKILL.md` through `iteration.md` (the envelope is frozen before intake) and
  `waves.md` (the planning gate amends it), with notes in `model-tiering.md`, `consilium.md`, `spec-protocol.md`, the
  doctrine map and the portability manifest.
- To hold the prompt-lint word ratchet, the lessons index mechanics move verbatim from `iteration.md` to a comment
  block at the end of `scripts/lessons.py`, so no line number cited elsewhere moves; `iteration.md` keeps a pointer.
- **`test/cycle_guard_test.py`** (rewritten, in `npm test`): 99 cases named as the spec's table names them, over the
  fixtures `test/fixtures/cycle_guard/` (`min/`, `two-roles/`, `slots/`, `gates/`, `envelope/`, `reserve/` and a stub
  escalate hook), the two-process race for the last slot included. `test/__init__.py` lets
  `python3 -m unittest test/cycle_guard_test.py` find it.
- Not in this release: `audit --observed` and W-11 pulses (WP-8; `--observed` exits 2, `--pulse-dir` is journaled
  only), `graph.py claim` refusing a tokens route (TP-6, WP-6), the council's judge and `research validate` inside a
  cycle (B-205), the alarm's hand-back and retro lines (B-206).

## v1.119.0: one run ledger per run, owned by one session (#cycle-v2, lane L1)

Guards: 539 → **541**.

Cycle v2's analysis A (fabric-workspace, branch `cycle-v2/spec-20261129`,
`docs/plans/2026-11-29-cycle-v2/analysis/a-task-pipeline-engine.md` section 3) read a
host's run ledger and found the record the pipeline resumes from was not one run's
record: three defects, each measured there, each fixed here with its tests. The spec and
plan, with the shapes each defect can take and which are covered, are
`docs/evidence/plans/2026-11-29-cycle-v2-l1-ledger.md`.

- **The lifecycle hook writes only for the session that owns the run, and names it.**
  `hooks/run-lifecycle.sh` appended every session's compactions, subagent stops and
  session ends in a folder to the one ledger there, with no session id: the host's
  ledger held 55 such lines, two same-second pairs nobody could attribute. A ledger now
  carries `owner: session <id>`, and the hook writes only when the payload's
  `session_id` is the last owner; the line is
  `event: <kind> - <detail> - session <id> - <ISO-8601>` (readers still take the first
  word and the last field). A ledger with no owner line, every one written before this
  release, is written as before and now attributed: the blind review of the first cut
  found that silencing it blinds `checkup` to abandoned runs already in flight.
  `ledger.py own` makes such a run strict.
- **Acceptance is read in the spellings hosts write.** The closure test read only lines
  starting `stage:` with `verdict pass`, so the host's `- stage: 10 acceptance ✓` was
  never closed and every later session end filed the run as abandoned. It now reads the
  old rule first and unchanged (a `stage:` row with `verdict pass` and `accept`), then
  two added spellings outside fenced examples, markdown emphasis ignored: a list row with
  a check right after the stage name, and a ticked `- [x] 10 acceptance`. The mark is
  the verdict and the prose after it is evidence, never parsed: a word list over prose
  never ends, and one opened runs on "rework none". Only an explicit counter-verdict on
  the line wins (`✗`, a `verdict` other than pass, fail, skip, rejected, declined, not
  accepted, not passed). Within a run's own lines, nothing that closed a run on v1.114.0 opens
  one now, and `test/ledger_test.py` checks that as a property over its corpus; what
  changed is that only the file's last run is read. Seven blind review rounds (the last two found nothing blocking) (Claude
  subagents on the subscription) found false closes, lost spellings and a template line
  read as a row; each is a case now.
- **One ledger per run, and `run.md` points at it** (cycle v2 spec, fabric-workspace
  `cycle-v2/spec-20261129`, `docs/plans/2026-11-29-cycle-v2/spec.md` section 6 row TP-3).
  `start --topic` seeds the run's own file, `.task-pipeline/runs/<YYYY-MM-DD>-<topic>.md`
  (`-2`, `-3` on a same-day repeat), and makes `.task-pipeline/run.md` a relative link to
  it. A link is the pointer every existing reader already follows: the hooks, `graph.py`
  and `waves.py` open `run.md` and read or append the current run with no change of
  their own, and `graph.py` already writes through links by `realpath`.
  `stage_checkpoint.py` refuses a ledger that is a link (two places for one run's
  state), so it follows this one link only, `run.md` to a regular file in its own
  `runs/`, keeps the state beside `run.md` as before and refuses a second state beside
  the target; any other link is still refused (found by the r3 blind review). `ledger.py`
  `pointer()` reads the same rule, wherever `--ledger` puts the link: `start` files a
  link of any other shape at `run.md` as a ledger that is a file, its target untouched,
  and refuses a linked `runs/` (the third r3 round found a pointer-shaped link to an
  outside file written through). `own` and the hook still append through whatever
  `run.md` resolves to, as every hook did before this release (B-261). The next `start` leaves the finished run where it is and only moves the
  pointer; `check` prints it and fails on a pointer to a missing run. A host where no link
  can be made gets `run.md` as the ledger itself, said so on the output, and the next
  `start` files it. **`scripts/ledger.py`** (new, stdlib only) is the one parser
  the hook calls, and the tool a run uses: `start --topic` files a ledger that is still
  `run.md` itself (the layout before this release) under
  `.task-pipeline/runs/<started>-<topic>.md` with its workflow state (`memory.json`,
  which `stage_checkpoint.py` binds to one run and refuses the next with) and seeds the
  new run with its owner (`started` between backticks, the date `stage_checkpoint.py`
  keys a run on), refusing an open run unless `--archive-open` and a ledger git
  tracks (exit 3) unless `--allow-tracked`; `own` lets a successor session claim a run;
  `check` fails over several runs in one file or a tracked ledger and prints the
  migration note. The note, for a host that committed `run.md` (the host analysed did):
  `git rm --cached .task-pipeline/run.md`, ignore `.task-pipeline/`, commit; the next
  `start` archives the old file. Interleaved runs are not split by the tool: a split
  that guessed would be evidence nobody wrote.
- **Doctrine in the same change.** `templates/run.md` (the `owner:` and `event:` shapes,
  the archive), `references/progress.md` (*The run's own lifecycle*),
  `references/artifacts.md` (one file per run, the migration note),
  `references/exposure.md` (checkup reads the archive too), `references/continuity.md`
  (a resuming session claims the run), `references/stage-00-intake.md` (stage 0 seeds with `ledger.py start`), the
  command's resume line. The prompt-lint word ratchet holds: the doctrine says it once, in `templates/run.md`'s
  *Lines*, and the other files point there.
- **Tests.** `test/ledger_test.py` (new, in `npm test`): 483 cases over the owner rules,
  sixty-three spellings of acceptance, the old rule as a property, the four verbs and the hook end to end, seen failing
  on the old hook first. The lifecycle cases in `test/release_gate_test.py` run on owned
  fixtures. Negative self-tests: `005` re-anchored on the closure exit in `ledger.py`;
  `562` (another session's events written into the run) and `563` (a run closed in the
  list form read as open) new.
- **Spaced hyphens in the ledger grammar** (analysis A, defect 4; spec row TP-3, decision
  D-17 puts it in this package). `templates/run.md` carries no em dash: every line shape
  separates its fields with ` - `, and `amb` prints `no register`. Every ledger written
  before this release uses ` — `, so the readers take both, spaced, so a hyphen inside a
  name (`Post-deploy`) never splits it: `stage_checkpoint.py`'s stage, review and memory
  lines, the build and release gates' stage-name reading and the release gate's
  observed exit, and the validator's FL-G4 reading of the `finding:` shape. Writers that
  still print the em dash (`gate-observer.sh`, `stage_checkpoint.py`'s memory events,
  `lessons.py`, `waves.py finish`) stay readable; moving them is B-259, and the two
  narrower readings the review found (a spaced hyphen inside an old stage name, a
  dangling link) are B-260.
- **The acceptance command runs.** `python3 -m unittest test/ledger_test.py` (the spec's
  WP-2 check) resolved `test` to the standard library's own package; `test/__init__.py`
  makes it this folder, and the file carries a `unittest` suite beside its script entry:
  the spec's four named checks (another session writes nothing, a bullet line closes,
  two runs leave two ledgers, the template has no em dash) and the whole suite.
- **Not in this change, filed.** The release and build gates and `memory-nudge.sh` still
  read only the canonical `stage:` closure grammar, so the list form fails closed there
  (a block, never a false pass); widening a gate's reading is its own decision. The route
  plan's `exceptions` (spec D-41, E-1) are checked by `cycle_guard.py plan check`, which
  belongs to package WP-13 (PR #200, which carries them), not to this one: the spec keeps
  the two packages' files apart.

## v1.114.0: money by role (the spec's meanings by tokens, its text on the subscription, every token call booked) and the project brain's minimum

Guards: 539 → **539**.

The owner's order of 2026-11-23 18:58 UTC (relayed by the Fabric CEO; host instructions, *Model and token budget by
role*): tokens buy only the thinking that decides (the strongest model, without stinting); the spec's text is written by
a writer on the subscription from the thinker's meanings; main work, code and mathematics agents run on subscriptions;
decision validators (GLM, Kimi, Grok, Gemini, Astra) answer by tokens, one call each; every token route is tracked. It
replaces the 2026-11-22 rule of v1.110.0 (the session's own model writes the whole spec, a paid author only on request).

- **`scripts/spend.py`** (new): one JSON line per token call (route, model, USD, cost source, task, tokens) in
  `~/.local/state/task-pipeline/spend.jsonl` or `$TASK_PIPELINE_SPEND_LOG`; `summary` gives the day and the month by
  route, model and task plus the estate's month as Observatory measures it at the providers; `ceiling` exits 3 at 80 %
  of the development-mode ceiling (USD 5,000) with the one question for the owner and its default. An unknown cost is
  counted apart, never as zero.
- **`scripts/meanings.py`** (new): `write` is the thinker's ONE call (the consilium config's `thinker`, else its judge)
  that returns the meanings in seven fixed sections; `check` holds them whole and short (decisions with reasons, at most
  2,500 words); `writer-task` is the subscription writer's task, which passes `task_prompt.py check --kind work`.
  `review-brief` gives the council its brief over the meanings: from size M the council judges the meanings BEFORE
  the writer starts (the A/B test found the thinker's short call can bend an order, and the writer carries it on).
- **`scripts/consilium.py`**: a call billed to our own provider key (BYOK) answers `usage.cost = 0`; its cost is now the
  upstream cost (measured 2026-11-23 on `openai/gpt-6.2-astra-pro`; the memory healing council booked Astra's 300,026
  tokens over two rounds as free). `--judge-only` no longer zeroes the panel's paid spend. A panelist with `"route": "subscription"` is
  never called by tokens; `--import ID=FILE` brings its verdict in. Every call goes to the spend ledger with `--task`.
- **`scripts/spec_protocol.py`**: the loop's definition step is the thinker's meanings and the writer's text; scouts
  and specialists on the subscription; `research validate` books its call (one, never retried); an M or L spec without
  `Meanings: <file>` is warned (an error in a later release), a `Meanings:` naming no file fails.
- Doctrine: `references/model-tiering.md` *Roles and money* replaces *The spec's author is the session's own model*;
  `consilium.md` and `spec-protocol.md` follow; the prompt-lint word ratchet fell from 195,147 to 195,100.
- `assets/consilium.example.json`: a `thinker` role and a subscription panelist.
- Tests: `test/spend_test.py` (34 cases), `test/consilium_test.py` 21 → 33, `test/spec_protocol_test.py` (the 2026-11-22
  author case replaced by the money-by-role case, the validator's booking, the `Meanings:` header).
- Review of the routes and the A/B test of quality and price on two real specs: `docs/research/2026-11-23-model-budget-ab/`.
- **The project brain, minimum** (the Fabric CEO's decision of 2026-11-23 on the owner's rule «любая задача агентов
  сначала идёт в мозг»; report `docs/reports/2026-11-21-brain-task-pipeline`): `scripts/brain.py recall <nouns>` gives
  stage 0 at most ten lines of this project's own memory (the lessons it wrote, the retro's standing instructions,
  decisions, open backlog rows, past specs and plans, shipped-state recipes), each with kind, source line, date,
  freshness and side. Read-only and removable; a line is a pointer, re-derived before use; nothing of another project
  is read until records carry a side. `brain.py stats` is the two-week measurement (recalls, empty share, used-hit
  rate). `knowledge-sources.md` row 0a. `test/brain_test.py` (17 cases).
- **The shared lesson index is no longer empty (B-163):** `lessons.py` read a Lesson line only with an em dash after
  the key, which the owner's rule forbids, and only on one line; `rebuild` read only the artifact root's retro. All
  three fixed; the machine's index holds its first lesson.

## v1.113.1: v1.113.0 released, its verification citation fixed

Guards: 539 → **539**.

- The same change as v1.113.0 (the consilium). The v1.113.0 tag (on 26bb446) was refused by its release run
  (45238108083): `docs/evidence/verification.md` cited a branch commit that the squash merge left unreachable from
  `main`. The citation now names the squash commit; v1.113.0 never reached npm.

## v1.113.0: the consilium, a council of models judges and the strongest rules last

Guards: 539 → **539**.

The operator's order of 2026-11-23 16:17 UTC (Telegram, relayed by the Fabric CEO, requests 6f5b7054 and 62e0c402):
every evaluation and decision goes to a council of models of different vendors by default, and the strongest model of
the host's map rules last, even when it is paid by tokens.

- **`scripts/consilium.py`** (standard library): `panel` prints the resolved council; `review` runs one blind round
  (each panelist through its own lens, a `verdict/1` answer) and then the judge's ruling over the anonymised verdicts
  (each finding accepted or rejected with a reason, what all missed, the verdict); `decide` does the same for a choice;
  `check` is the gate (three verdicts of three families, a ruling, spend within the cap). Every call's cost, tokens and
  serving model land in `ledger.json`. An empty answer that ran out of tokens is an error, not a verdict.
- **`references/consilium.md`**: when the council sits (spec of size M and L, design choices, an L plan, a judgment gate
  with no person named, an L or outward acceptance, a delegated pick), two to three rounds, money, what it is not.
  `spec-protocol.md` adds the council to the M and L verification; `gates.md` names it as the default judge.
- **`assets/consilium.example.json`**: a template that names roles, never model ids; the script refuses to call a
  placeholder. A host keeps its own council in `~/.config/task-pipeline/consilium.json` from its model map.
- `consilium.py review --judge-only` reruns only the judge over the round's saved verdicts (a failed judge is never a
  reason to pay the panel again); a judge's reasoning is capped in the host file.
- `test/consilium_test.py`: 21 cases against a local fake endpoint (blind panel, failures recorded, anonymised judge,
  cap skips the judge, three families required, placeholders never called). Doctrine trimmed elsewhere so the
  prompt-lint word ratchet holds; `SKILL.md` unchanged (its byte headroom).
- First real use: the memory healing spec of fabric-workspace (2026-11-23), six vendors and Fable 5.2 as the judge.
- Carries v1.112.0 and v1.112.1 (the novice walk in the design review), whose release runs were refused: the documentation
  gate could not resolve a fabric-workspace commit cited in `docs/evidence/backlog.md`; the citation now names that
  repository in prose. Neither reached npm; this release ships them.

## v1.112.1: v1.112.0 released, with its retro declaration

Guards: 539 → **539**.

- The same change as v1.112.0 (the novice walk in the design review). The v1.112.0 tag (on ec4bd15) was refused by its own
  release run (45116896034) because `docs/evidence/retro.md` did not name it under *Releases that carry no stamp*; it never
  reached npm. This release adds that declaration for both tags.

## v1.112.0: the novice walk in the design review

Guards: 539 → **539**.

Operator order 2026-11-23 00:47 Europe/Warsaw (Telegram, relayed by the Fabric CEO, request dcc725be): simple, grouped screens with few actions that a user new to the app understands, checked by the pipeline. Research: https://github.com/ssheleg/sheleg-design-skill/tree/main/docs/reports/2026-11-23-ui-guidelines

- **`design_gate.py panel`** reads the experience level that opens each `needs` line (`novice`, `regular`,
  `expert`). A panel that names any level owes it on every portrait and holds at least two novices and one
  expert; a panel that names none passes with a warning in this release (staged). Five new cases in
  `test/design_gate_test.py`.
- **`agents/design-tester.md`**: the design pass checks the frame against the screen's action map and has a
  novice run the panel's Novice walk (super-ux `templates/test-panel.md`); word count within the prompt-lint
  baseline.

## v1.111.0: a task for an executor is read before it leaves: end result, finish criterion, a pass for what was missed, no stops

Guards: 539 → **539**. The owner, 2026-11-22 (Telegram 02:54 UTC, relayed by the CEO of Fabric,
board request bd16f215): «…верификацию промптов … всегда описываем конечный результат, к
которому хотим прийти; всегда идем волнами, находим то, что пропускали, и не раскладываем в
гейты.»

- **`scripts/task_prompt.py check <file|->`** reads a task written for a subagent, a wave's node
  owner or another session, with the brief it points to, and answers six questions by name: the
  end result (P1), the finish criterion (P2), a closing pass for what was missed (P3), no stop
  for approval between steps (P4), the return form (P5), the pointers and limits (P6). A task
  that changes something owes P1 to P4; a lookup owes P1 and P5; a verdict owes P1, P2 and P5.
  A brief nobody can read leaves its questions open and says so. `corpus` runs it over many.
- **The hook `task-prompt-nudge.sh`** runs the check before every subagent dispatch, in any
  project (the one hook here that needs no run ledger), and adds a note naming the missing
  part. It never blocks; `TASK_PROMPT_NUDGE=off` silences it.
- **The doctrine.** `references/build.md` 4.1: the dispatch is checked before it goes out; the
  implementer contract now ends with a closing pass and a list of what was not examined, and
  an ambiguous brief returns `NEEDS_CONTEXT` instead of "ask before starting".
  `references/waves.md`: a node's task passed the check before it was handed over. The skill's
  word count did not rise.
- **Why: measured.** `docs/reports/2026-11-22-task-prompts/`: 2,410 tasks of three days from 41
  projects. Of 1,058 working tasks given to subagents, 105 asked for a closing pass and 68
  carried all four parts; 3 tasks stopped for approval. The family had rules for the end
  result and against stops, none for the executor's own closing pass, and nothing read a task
  when it was written.
- **Proof.** `test/task_prompt_test.py` 13 cases (each question against a planted prompt, both
  languages, a brief on disk, a brief that cannot be read); `test/task_prompt_nudge_test.py` 11
  cases over the real hook process (a note, silence, the switch, four malformed payloads).

## v1.110.0: the session's own model writes the spec; the spec loop is one command away

Guards: 539 → **539**. The owner, 2026-11-22 (Telegram 02:36 UTC, relayed by the CEO of Fabric,
board request 94a61249): «Мне не нужно, чтобы все спеки писались на Fable 5.2. Это только по
моему отдельному запросу … мы просто будем писать спеки на Fable на подписочных наших Claude
Code. Это дефолтный сетап … Весь этот луп, который у нас есть, пожалуйста, пусть будет
зафиксирован где-то под рукой.»

- **Who writes the spec.** The skill named no vendor model, but two lines let a run buy one:
  the preflight recommendation of the top tier, and the spec protocol's decider described as
  "top tier". Now stages 2 to 4 are written by the model the session already runs on (on a
  subscription host, the subscription session), and a paid call to another model to write the
  spec runs only on the operator's recorded request for that piece of work
  (`references/model-tiering.md` → *The spec's author is the session's own model*). The rule
  limits who writes, not who checks: scouts and validators of another family keep their spend
  line. `research plan` names the decider as the session's model.
- **The loop, at hand.** `spec_protocol.py loop` prints the five steps in order (analysis,
  definition, research planning, research by other agents, verification), each with its stage,
  who does it, what it takes and what it leaves; `--json` for a script. The same table opens
  `references/spec-protocol.md`, and stages 2, 3 and 4 point at it. Research is done by other
  agents than the author: working-tier scouts with web search and a specialist agent for code,
  mathematics or science where the host has one. `SKILL.md`, the README and the Cursor rule
  carry the rule in one sentence each. The skill's word count did not rise: the
  model policy and stage 2 were tightened to make room (`test/prompt_lint.py` ratchet).
- **Proof.** `test/spec_protocol_test.py`, 24 cases, two new (the loop's order and fields; the
  decider is the session's model and a paid author needs the operator's request), both red on
  1.109.0's code, which has no `loop` verb.

## v1.109.0: the author's family is recorded as a validator, with a warning, never counted

Guards: 539 → **539**. The owner's order of 2026-11-21 (board request f6537624, item 3), lifted
pause (reconciler A-3, step 7): continue the spec protocol. 1.108.0 refused a validator of the
author's family on a bias the literature measures as preference, not as missed errors; two
measurements on this repository, with their decision rules committed before each run, tested it.

- **`research validate` with the author's family** now records the verdict, prints `WARN`, adds
  `same_family: true` to the record and "the author's family, not counted" to the row.
  `research check` still counts only other families toward the tier's minimum.
  `references/spec-protocol.md`: the decider answers every validator gap, `agree` included.
- **Why: B-175 and B-176** (`docs/research/2026-11-21-validator-route/refutation/`,
  `docs/research/2026-11-21-family-rule/`). B-175, four plain plants at temperature 0: every family
  caught all four. B-176, eight quieter plants, three runs a cell at temperature 0.7: the author's
  family (anthropic) caught 24 of 24, moonshotai 18, google 12 (google named the plant in 23 but
  kept `agree` in 11). Each family wrote the same dossier with the author withheld: the author's
  family agreed least with its own family's text (0 of 3), and one judge of another family met the
  preference rule on its own text, which is why the minimum still asks for another family.
  Parse failures: 0 in 125 validator calls, so tolerant parsing stays. The dossier passed
  `research check` with Kimi and Gemini `agree`. Cost USD 4.16 on the research key.
- **Proof.** `test/spec_protocol_test.py`, 22 cases: the family case now proves the warning, the
  record field and that a same-family row does not meet the minimum; red on 1.108.0's code.

## v1.108.0: the spec protocol calls a validator of another model family

Guards: 539 → **539**. The owner's order of 2026-11-21 (board request f6537624, item 3) asked for
research by agents with calls to other models; 1.107.0 counted cross-family validators but left
the call to the host. Lifted pause of 2026-11-21 (reconciler A-3, step 7): continue the protocol.

- **`spec_protocol.py research validate <dir> --model <id> --family <f>`** sends the dossier to
  any OpenAI-compatible endpoint (`--endpoint` or `SPEC_PROTOCOL_ENDPOINT`; the key only from the
  variable `--key-env` names, never an argument) and records the verdict: a row in
  `## Validation` and `validation/<family>-<model>.json` with the gaps, the usage and the time.
  The validator is blind: other validators' rows and `## Resolution` are removed from what it
  reads. It refuses the author's family. A failed call (HTTP error, no JSON, an unknown verdict,
  an empty key) records nothing. `--dry-run` prints the blind prompt and calls nothing. The
  model id and the endpoint come from the caller: the shipped skill names no vendor model.
- **Proof.** `test/spec_protocol_test.py`, 22 cases, three new against a local fake endpoint
  (the key sent only as a header and never echoed; the recorded verdict makes `research check`
  pass; blindness; the author's family refused; four failed calls leave the dossier unchanged).
  Three planted mutations (blindness off, the family check off, a bad verdict accepted) each
  turned a case red.
- **The doc graph's format table, corrected.** `references/doc-graph.md` gave Fabric Memory's
  edge as `src`, `dst`, `rel`; Fabric's model (`@fabric/graph`) is `from`, `to`, `kind`, with
  `group` and `conf` for area and basis (Fabric's answer on the board, 2026-11-21, after Sound
  Engine noticed it while shipping the mapping, REQ-0538).
- **First live run.** `docs/research/2026-11-21-validator-route/`: the question this release
  answers, run by the protocol itself. Two working-tier scouts with web search read 11 sources
  (9 official docs, 2 papers), the decider rechecked two quotes against the pages, and two
  validators of other families were called through OpenRouter: Kimi `partial` (four gaps),
  Gemini `agree` (one gap, the same as Kimi's first). The decider took the gaps into the dossier.
  Cost USD 0.105, 52 seconds of model time.

## v1.107.0: the spec protocol, stages 0 to 4 as checks; only strategy reaches the owner

Guards: 539 → **539**. The owner, 2026-11-21 (Telegram, relayed by the CEO of Fabric, board
request f6537624, brief `2026-11-21-spec-protocol-prioritization-process-brief.md`, item 3): a
working spec protocol, not a description: the spec sized by the task's complexity, grilling,
research by agents with web search and other models, technical and research questions decided
by agents, the owner asked only about concept, vision and meaning, and the order spec, board,
build. The 2026-11-21 system plan's amendment A-2 (board request 460f0599, OT-07) asks the same
of the grill: each question classed strategy, tactics or known domain.

- **`scripts/spec_protocol.py`**, standard library only. `size` gives S, M or L from the
  brief's facts with the sections each owes and the research depth; `questions` reads the
  spec's classed ledger (`strategy`, `tactics`, `known-domain`, `unknown`) and prints the
  owner's batch: tactics and known domains are decided and recorded, a known-domain answer
  cites its source, strategy is never decided by the agent, every owner question carries a
  default, an unknown is researched first; `research init|plan|check` writes the dossier
  skeleton first, plans scouts, a decider, blind validators of another model family and a
  merge, and fails an unresolved citation, an unopened source or a model's answer used as
  evidence, too few sources or validators, a disagreement without a resolution; `check`
  holds the spec to its size; `gate` opens the build only when the board and the plan cite
  the spec.
- **`references/spec-protocol.md`** is the doctrine, built on Sound Engine's research method
  (a scout who recommends nothing, a decider who sends gaps back, blind cross-family
  validators, sources counted only when read). The grill's phase 2 classes each material
  unknown; stages 1 to 4 each name their step.
- **OT-07's acceptance holds:** a planted spec with five tactical and one strategic question
  sends the owner exactly one (`test/spec_protocol_test.py`, first case).
- **Proof.** `test/spec_protocol_test.py`, 19 cases, in `npm test`; ten planted mutations of
  the script (each rule disabled in turn) each turned a case red.
- **Words held.** The prompt-lint word count stays at its baseline: grill phase 2 and stage
  3's restated UX chain and COPY/VISUAL summary now point to their one home in `spec.md`.

## v1.106.0: documentation is a graph from the first day; the hidden refactoring converts the rest

Guards: 539 → **539**. The operator, 2026-11-20 (CEO window of Fabric, brief
`2026-11-20-release-ui-rounds-and-graph-docs-brief.md`, items 2 and 3): documentation and
data rooms are built on a data graph from the start, with updatable nodes and basic
self-healing; a starter pack («пакет новичка») that is useful at once and installs with one
command; and a hidden refactoring in which an agent converts documentation that is not yet
agent-ready during any task, marks it in the task and keeps a separate refactoring backlog.

- **`scripts/docgraph.py`, the starter pack.** Python standard library only, no model, no
  network. `init` writes `docs/graph/` (settings, README, a generated map of the project,
  its decisions, scenarios and documents by area), `docs/refactor-backlog.md` and one
  `.gitignore` line, then builds the derived graph in `.docgraph/graph.json`; it is
  idempotent (three runs, same bytes). `search` ranks passages by Russian and English word
  forms and returns each verbatim at `path#La-Lb`; `cite` accepts a quote only when it
  stands verbatim and refuses one that adds a number; `neighbours` walks edges both ways.
  `npx --yes task-pipeline-skill doc-graph init` runs the same file without a skill install.
- **Basic self-healing and cleanup.** `check` exits 1 on a broken Markdown link or an
  expired `valid_until`; a `path:line` citation that does not resolve warns (the estate
  cites other repositories' files in prose), and findings in dated records (`HANDOFF.md`,
  `CHANGELOG.md`, `docs/reports/`, `docs/evidence/`) are counted, never failed. `heal --fix`
  repairs only links with one answer: the one file whose path ends with the link's path
  (a root-relative link written without its slash, `file.py:232` becoming `#L232`), or the
  one file of that name for a link with no folder; it never rewrites a citation or a dated
  record. Stale facts go to the map's "Needs re-checking"; orphans are reached through the
  map. `prune --apply` moves superseded documents to `docs/archive/` with `git mv` and
  rewrites their inbound links. Nothing is deleted. Measured on a copy of the agents
  database (163 documents): 44 failing links before, `heal --fix` repaired 44 in two files
  without touching a citation, 0 after; `init` took 4.3 s.
- **One format, not three.** The graph is `knowledge-graph/1`, profile `starter`: the node
  and edge fields of the agents database's knowledge-graph design (D5), with a field map
  for Sound Engine's brain and Fabric's Memory in `references/doc-graph.md`. Board requests
  to both owners and to the agents database ask them to confirm it.
- **Hidden refactoring.** `references/doc-graph.md` says when and how: `docgraph.py detect`
  says not agent-ready, the task runs `init` and `heal --fix` in a commit of its own, adds
  one row with `docgraph.py refactor-note`, and one line in its ledger; it never widens the
  task and never blocks it. Stage 0's harvest searches through the graph where it exists;
  stage 9 rebuilds and checks it, or converts.
- **`SKILL.md` is unchanged.** It sits 15 bytes under its headroom bound
  (`test/audit_regressions/diet_proportional.py`, 16 650); the doctrine is reached from
  stage 0's harvest (`knowledge-sources.md`) and stage 9 (`stage-09-docs-wiki.md`), and a
  shorter paragraph that made room dropped the code graph's "where a graph exists".
- **evidence-docs** carries a byte copy of the script and of `doc-graph.md` (the sync guard
  `test/audit_regressions/fix-ed-01.01.py` now covers scripts). **project-audit** gains the
  read-only probe `docs-graph` (`detect`, then `check --no-write`).
- **Proof.** `test/docgraph_test.py`, 18 cases, in `npm test`; each was watched failing
  under a planted mutation (severity lowered, the moved-file repair disabled, stemming
  disabled, the verbatim check disabled) or on the earlier script (the false-alarm,
  root-relative and citation cases).
- **The lifecycle hook's ledger lines carry no em dash** (built as 1.105.2 on
  `fix/run-lifecycle-separator`, PR #172, never released alone; it ships here). `hooks/run-lifecycle.sh` wrote its `event: compact`, `session-end` and
  `subagent` lines with an em dash between fields, though its `clean()` already took the character
  out of the detail. Every subagent stop appended one to a project's committed ledger, and a project
  that refuses the em dash in text a person reads failed its copy check on 115 of them (board request
  9d0eeb27, from clawdbot-app on 2026-11-18). The hook now separates fields with ` - `. Readers take
  the kind as the first word and the stamp as the last field (`checkup` looks for `session-end`), so
  lines an older hook wrote still parse. The grammar in `references/progress.md` and
  `templates/run.md` says so; `memory`, `lessons` and `gate-blind` lines keep their em dash until the
  whole ledger grammar moves (its own Fabric task). `test/release_gate_test.py` gains "the hook's
  lines carry no em dash" over all three kinds.

## v1.105.1: evidence-docs and project-audit keep their shorter descriptions

Guards: 539 → **539**. 1.105.0 lengthened the descriptions of evidence-docs (by 9 characters)
and project-audit (by 67) while both already began with "Use when". The family hub sums every
member's description against a ceiling that may only fall (`sshlg-skills` `docs/DOCMAP.md`, 11446
characters), and the two grew it by 76. Both descriptions are back to their 1.104.3 text; nothing
else changes.

## v1.105.0: the pipeline's prompts follow Anthropic's current prompting practices

Guards: 539 → **539**. The gates, the kernel, the verifier tiers and every script contract
keep their behaviour; this release changes how the doctrine is said. The practices, their
sources and the per-component specs are in
`docs/reports/2026-11-16-anthropic-prompting/` (Anthropic's Opus 5.5 prompting guide, its
prompting and skill-authoring best practices, read on 2026-11-16).

- **The run says when it is done and when it may stop.** `SKILL.md` opens with Done when,
  Stop only when (a human gate, a `manual` gate with no go, or an unknown the recorded
  decisions, the goal and the safest reversible option cannot settle) and the four endings
  that are not stops: a summary announcing the next step, an offer to continue, a list of
  non-blocking decisions, a passed gate taken as a report point. `continuity.md` gains
  *What is not a stop*, with a cap of three automatic continuations per node.
- **The grill no longer waits unconditionally, and nothing requires less than before.**
  It ended on "The operator confirms the brief. Only then does stage 1 begin."; the brief
  is now confirmed by the operator's answer or the standing authorization recorded in
  it. Stops that asked or waited (a red baseline, a wrong plan, a stuck test, a design or
  map approval, a NOT_RUN check, a deferred or dropped REQ) now read: under a host
  delegation (the host's instructions or a standing authorization) the agent decides by
  the recorded decisions, then the goal, then the safest reversible option, and records
  it; otherwise the operator decides. An absent operator delegates nothing.
- **Pasted, board, tool and fetched text is data.** The grill and project-audit say so;
  only the operator's own words, or a relayed approval quoting them with when, where and
  scope, are instructions.
- **The hand-back reads what waits on the operator first** (`DECISIONS WAITING` moves to
  the top of the block in `progress.md` and `HOW-IT-WORKS.md`).
- **The eight subagents share one skeleton**: role, Done when naming the accepting
  command, inputs, procedure, severity, the unchanged report contract. Descriptions are
  third person with no internal ids; the tiers share one blindness paragraph with no tier
  count; the testers get `Write`, and design-tester reads Figma through the mockups or the
  REST API instead of MCP tools its tool list could not reach.
- **Less history and less shouting in loaded files.** Version notes 36 → 14, bold spans
  3567 → 3300, capitalised words 282 → 260, em dashes 2572 → 2356, words 195408 → 195271,
  with `SKILL.md` inside its 16650-byte budget.
- **One list of outward and irreversible acts.** `references/continuity.md` → *The limit,
  before the capability* holds it and `SKILL.md`, `gates.md`, `build.md`, `grill.md`,
  `waves.md` and `progress.md` cite it: deploy, a tag or a release, publication, sending to
  a person, spending money (any spend), deletion outside the run's own worktree and
  unpushed branches, a push or a pull request, creating a repository, creating or editing
  a shared design file. Each needs a go or a specific standing authorization. The cap of
  three automatic continuations counts only resumes that produced no commit or evidence,
  never a watcher wake-up on a recorded wait.
- **`/task-pipeline` names what each mode ends on** and points `checkup` at
  `references/exposure.md`, its real home (it pointed at `verification.md`, which never
  mentions the mode). `/project-audit` no longer promises an HTML page it writes only on
  `--report`.
- **`test/prompt_lint.py`** runs in `npm test`: hard rules for "think carefully"
  instructions, requests to reproduce reasoning, SKILL.md over 500 lines and descriptions
  in first or second person, plus a ratchet on bold, capitals, em dashes, version history,
  stops that ask with no human gate, and words (`test/prompt_lint_baseline.json`; it can
  only be lowered).

## v1.104.3: v1.104.2's payload, released with a documentation gate that passes

Guards: 539 → **539**. No behaviour changes; this release carries v1.104.2's fixes unchanged.

- **The tag `v1.104.2` was never published.** Its release run 43528514399 hung and closed
  `failure`; the rerun 43537193623 passed every suite except `npm run test:docs`, so no
  package reached npm or the plugin channel. Install 1.104.3; 1.104.2 exists only as a tag.
- **The documentation gate read a board finding id as a commit.** `docs/evidence/verification.md`
  wrote the id of board finding 6580c2ff in backticks, and `templates/docgate.sh` treats
  eight hex characters in backticks as a commit reference a clone must resolve. The id is
  now plain text, as this changelog already wrote it. The PR suite (`npm test`) does not
  run `test:docs`, only the release's `npm run test:all` does, which is why the PR was
  green; running the documentation gate on PRs is filed as its own row.
- **`test/lessons_test.py` failed about half its runs on git 2.54.** Fixture F1d ran
  `git init` and later `git branch -f main <sha>`; git 2.54 names the first branch `main`,
  so whenever the first R1 try qualified the command hit the checked-out branch and
  refused. The fixture now starts on a scratch branch. Four consecutive runs pass all
  431 cases (board task 0766af5a recorded the flake on 2026-11-13).

## v1.104.2: `retro_budget.py migrate` no longer crashes on a stamps table, and a closed run takes no more ledger lines

Guards: 539 → **539**. Two defects reported on the project board on 2026-11-11, each with a regression case
that fails on v1.104.1.

- **`migrate` crashed on a floor with a table in Run stamps** (board finding 6580c2ff,
  a 549 KB retro with 140 stamps). The loop over table stamps rebound `head`, the Run
  stamps heading's line number, to the table header's cells; when the floor was also
  over budget, placing the pointer for the moved prose paragraphs added 1 to that list:
  `TypeError: can only concatenate list (not "int") to list`. The header now lives in
  its own variable. The case needs both at once (a table stamp over the row limit and
  loose prose moved), which is why no earlier fixture reached it:
  `test/audit_regressions/diet_retro_budget.py`, case `6580c2ff`.
- **A closed run's ledger took lines after acceptance** (board finding a6a2f281). The
  acceptance check in `hooks/run-lifecycle.sh` covered only `SessionEnd`; a subagent or
  a compaction later in the same session still appended `event: subagent ... unknown`
  to a ledger the project had already committed as final, and that project's
  pre-commit check refused the em dash in it. All three events now stop at a recorded
  acceptance (`test/release_gate_test.py`, "a run closed at acceptance takes no
  subagent or compaction line"). `unknown` means the SubagentStop payload named no
  agent type. The em dash separators of the ledger grammar itself are unchanged: v1.104.1
  kept them because the parsers read them, and moving the grammar is filed as its own
  row rather than changed in a patch. The negative self-test that disarms this check
  (`test/negatives/005-an-abandoned-run-must-be-told-from-a-finished-one.sh`) anchored
  on the old `if closed:` line inside the `SessionEnd` branch; it now anchors on the
  shared early exit. The manual `validate` run 43195479628 caught it as a `PLANT NO-OP`
  before the tag.
- **The agents-disclosure check ran the installers against the host's real config.** It
  gave both installers a scratch `HOME` but kept `CLAUDE_CONFIG_DIR`, so in a session an
  account manager points at its own config folder the installers found the real plugin,
  refused, and `npm test` failed on clean `main`. The scratch environment now drops it.
- **`test/lessons_test.py` ran only on Python 3.12+.** Its cleanup helper passed
  `shutil.rmtree(onexc=...)`, so on the macOS system `python3` (3.9) `npm test` stopped
  with a TypeError before the later suites ran. It now falls back to `onerror` below 3.12.

## v1.104.1: the run stops only at a human gate, and text for people carries no em dash

Guards: 537 → **539**; property checks 15 → **15**. Negatives 557 and 558 are new: one
plants an em dash into a seeded template's prose, one into a string a script prints, and
both require `test/validate.py` to fail.

Fixes from the family audit of 2026-11-11, each generic: where the host's instructions
delegate or state the thing, the host wins; otherwise the previous default holds.

- **Preflight is a notice, never a stop.** It ended on "Install the ✗ items you want,
  answer the model line, then say continue", so every run halted before stage 0 on
  choices that are not human gates. It now prints once, keeps the current model and
  records it, lists what is missing with its fallback, and continues. Family members are
  installed by the agent through the family launcher (`npx --yes sshlg-skills@latest
  update`) where the host delegates installs, else recorded absent. `model-tiering.md`
  no longer calls preflight interactive.
- **The short-path triage runs first.** `short_path.py` is decided from the request, its
  files and the instruction file before the companion block and the full harvest; a
  short-path run prints neither. A three-file change no longer reads the whole harvest
  to learn that it was small.
- **Stage 0 is the gap check, not a grill.** `stage-00-intake.md` said "grill the
  operator" against SKILL.md's "a complete brief yields zero intake questions". The brief
  is built from the sources; only a material unknown is asked, and under a host
  delegation it is decided (recorded decisions, then the project's goal, then the safest
  reversible option) and written into the brief.
- **Stage 10 writes a closing statement.** "Ask the operator the closing question ... even
  when the table is green" is now a statement in the hand-back (shipped and deferred,
  listed); no sign-off is waited for, and only a human gate is asked. A deferred row
  carries the operator's agreement or, under a delegation, the agent's recorded decision.
- **A finish line the host states wins** (`finish-line.md`, SKILL.md): two consecutive
  clean rounds where the host says so (`waves.py finish --clean-rounds 2`), the
  proportional default otherwise.
- **Opening a PR and shipping a `partial` read the standing grant** (`build.md`,
  `stages.md`, `pipeline.example.json`): where the host's instructions authorize it, that
  is the go, cited with its source.
- **Companion install lines corrected.** sheleg-design's repository is
  `ssheleg/sheleg-design-skill`; family members point at the launcher instead of bare
  `/plugin install` lines; the wiki setup line says to back up `~/.obsidian-wiki/` first
  (setup rewrites the active profile; `obsidian-wiki` on PyPI checked 2026-11-11);
  chrome-devtools is no longer offered at preflight and stays the Chrome-only exception.
- **The description routes audit fixes, not a bare "audit, PR review".** The bare words
  collided with project-audit, make-skill, seo-aeo-audit and ux-audit, and "PR review"
  contradicted the hub boundary (reading code is not through the pipeline). Same length.
  The `## Triggers` bodies (task-pipeline, project-audit, evidence-docs) no longer claim
  they "still route to this skill": a host's skill selection reads the description, and
  the body is what the family hub's routing hook matches, which is why it stays.
- **project-audit writes where the host keeps reports.** `--out` takes a reports
  convention's folder (`docs/reports/<date>-<topic>/`), and the new `--prior` names the
  previous run's sidecar so the ratchet survives a dated folder; an unreadable `--prior`
  exits 2. The SKILL.md said `--out-dir`, a flag that never existed.
- **No em dash in text for people.** Templates (prose outside code) and the strings the
  scripts print use a colon, a comma or a full stop; run-ledger record formats, regexes and
  input recognisers keep the character, because the parsers read it. A new validator
  check covers those paths.
- `evals/RESULTS.md` notes that the last trigger run (2026-10-14) predates the v1.98.0
  and v1.104.1 descriptions; the runs were not repeated.

## v1.104.0: the pipeline designs for agents as well as people, without a new stage

Guards: 531 → **537**; property checks 15 → **15**. Negatives 551 to 556 are new: five
plant the agent-tier rules into `graph.py` and require `graph_test.py` to fail, one plants
a short path blind to `--agent-facing` and requires `diet_proportional.py` to fail.

- **The actor branch replaces the single UI question at stage 0** (operator, 2026-11-09:
  products are AI-native, every function available to agents; the design order is jobs and
  stories, then agent capabilities and the contract, and only then the interfaces). The grill
  now asks who acts on what a change touches and records two forecasts, `capability_change`
  and `contract_change`, and on either the product's `agent_surface` (`public`, `internal`,
  `library`, or `none` with its reason). Until now a change only an agent could see (a tool, a
  schema, an error body) passed every UI-shaped gate, because the only question was whether a
  person would see it.
- **New `references/agent-surface.md`: how the pipeline applies the canon, stage by stage.**
  The canon (`AN-1` to `AN-10`) is stated once in its owners' files, super-ux contract v5 and
  agent-stack's `agent-interop` and `agent-evals`, and cited here by id and raw URL; nothing is
  restated. Inside the existing stages: the capability map before the screens (2), the
  contract source and agent scenarios before any human flow, dossier section 4 owed by every
  capability or contract change (3), contract tasks first with `CAP-` traces (4), TDD from a
  failing contract test (5), the proving call and the contract tests as the gate with the agent
  tester's pass B as judgment (6), a contract snapshot diff that re-decides the stage 0
  forecast (7), "called, not curled" (8), `AGENTS.md` generated (9), a `C→B` seam and the parity
  matrix (10). Risk follows the contract: R3 on a break or a ceiling change, R2 when additive.
  No stage number moves (`plan_audit.py` and the stage-route checks hold eleven).
- **The `agent` tier.** A work-graph node may carry `agent_surface` (`public`, `internal`,
  `library`); on `public` or `internal`, `graph.py certify` refuses a round without an `agent`
  report and names the tier, because none of unit, seam, product or visual makes the call an
  agent makes. `library` owes none; a node without the field owes nothing, so every graph
  written before this release validates and certifies unchanged. New agents
  `agents/verifier-agent.md` (with its portable `assets/` mirror) and `agents/agent-tester.md`
  (report `agent-review/1`, on the design tester's pattern). `graph_test.py` carries nine new
  cases, `certify_mutations.py` three new mutations, and six new negative plants prove the
  owed, not-owed, absent-field and library rules and the short-path flag each fail when broken.
- **The short path's answer 3 is "a user or an agent observes".** `short_path.py` takes
  `--agent-facing yes|no` beside `--user-facing`, default `no`, so every older call decides as
  before.
- **A drift fixed on the way (BN-22).** Stage 0, stage 6, the design review and the design
  tester said "any class but `none`" while no `surface_class` enum has `none`; they now say a
  recorded class, absent meaning no human surface, and the class is recorded per human-surface
  node. The design tester also checks the attention budget (super-ux `AN-5`).
- **Measured.** `SKILL.md` body 3890 tokens before, 3894 after (`audit_skill.py --house`,
  `tiktoken:cl100k_base`, working limit 4750); one stage-table cell changed.
- Design record: hub `docs/evidence/specs/2026-11-09-ai-native-pipeline.md` and
  `docs/evidence/plans/2026-11-09-ai-native.md`, packet P-TP.

## v1.103.1: a prompt of several asks is split, researched in parallel, merged, and the rest filed

> **Why 1.103.1 and not 1.103.0.** The `v1.103.0` tag was cut against a tree that did not yet carry this release's line in `docs/evidence/retro.md` → *Releases that carry no stamp*; its release round stopped on that rule (run 42365245798), publish was skipped, and npm never left 1.102.4. The tag ruleset forbids deletion, so `v1.103.0` is declared dead there and this version carries the same payload.

- **Stage 0 splits a request that carries several asks** (operator, 2026-11-06: a big
  dictated request is cut into modules first, each module researched in parallel, the
  findings merged into one plan and run through once more, the top item first and the rest
  on the project's backlog; a simple single task gets none of it). New
  `references/intake-split.md`, phase 1a of `stage-00-intake.md`: list the asks as `ASK-n`
  with the operator's phrase, triage each with `short_path.py`; one ask, or only small asks,
  means no fan-out; otherwise modules by capability, one read-only researcher per module
  (dossier shape plus the four fields of `prioritisation.md` §4, at most six at once, after
  the 2026-10-28 quota run-out), the merge by iteration's integration pass, and a second pass
  by a fresh reader over the merged plan alone. An order the operator states is kept; the
  ladder orders the rest and drops none; the top item becomes the brief and every other one
  gets a row on the board before stage 1. «Всё сразу», or items that share a seam no cut
  separates, go to `/task-pipeline waves` instead.
  Until now `grill.md` read every prompt as one brief and the module cut waited for stage 2
  and a platform build.
- **The board is found before anything is filed: `backlog_sources.py --discover`.** Stage 0
  seeded `<artifacts>/backlog.md` whenever that one path was absent. Of the 156 repositories
  measured on the operator's machine on 2026-11-06 (selection below), 30 have a home
  `--discover` finds and neither `docs/evidence/backlog.md` nor `docs/superpowers/backlog.md`,
  and at least 10 more keep a board or tracker it reports as signals (usa-immigration,
  cmo-creative-agent, project-observatory, sshlg-brand-agent, nicegram-desktop, blog-cms,
  underline-node, underline-chat, esim-ai-funnels-aptabase, nicegram-product-workspace): 1.102.4 would have started a second board beside
  each. The 30 homes: `docs/backlog.md` 11, `docs/BACKLOG.md` 7, a roadmap 6, `TASKS.md` or
  `docs/TASKS.md` 2, another backlog file 3, Linear 1.
  `--discover` collects board files from the manifest, the instruction files, agent-sync
  registers (an `outline` or `notion` backend marked remote) and known paths (the run's own
  `<artifacts>/backlog.md` first, wherever `paths.artifacts` moved the root; anything else at that
  path, a link out or another letter case, is a signal and never seeded over), and picks the
  home strongest first: the manifest; a file named in an instruction clause about tracking
  ("open work is tracked in", «записывай в»), a board before a roadmap; a tracker named that
  way (Linear, Jira, GitHub issues, the Fabric board); a file named backlog; any candidate. A
  file a filing rule negates ("do not file in", "no longer in", "is retired") is `negated`
  unless another line states it, the manifest declares it or agent-sync names it; a board
  whose own header says frozen or not canonical is `negated` unless the manifest declares it.
  No home is not yet no board. A negated board, a tracked file named as a board elsewhere in the
  tree (a closed report excepted), an instruction line about where work lives (a sibling data
  folder, "не здесь, а в ssheleg/underline", "goes to", tickets, an issue-key template such as
  `ESM-<number>`), a file its own clause calls the place of work ("Open defects live in X"), a
  tracker named in any words (Linear, Jira, GitHub or GitLab issues, Trello, Notion, YouTrack,
  Asana, ClickUp, Redmine, Azure DevOps, Shortcut, monday.com, Basecamp; the Fabric board only
  when stated), and always the project's instruction files themselves are `signals`, exit 5:
  read them before seeding. Exit 4 and a `seed` path are left for a tree with none of `CLAUDE.md`,
  `AGENTS.md`, `.claude/CLAUDE.md`, `.github/copilot-instructions.md` (a symlink of any kind
  counts) or a README, and none of the above. Forty-two blind readings reported 210 findings on
  the earlier cuts, among them substring names (`cloud-board.md`, `build.md`) taken for boards,
  prose ("if there is no docs/backlog.md") read as a negation that erased the board, a frozen
  copy returned as the home (project-observatory), and, round after round, a realistic way of
  saying where work lives that the vocabulary missed, so a project with a board got a blind
  seed (usa-immigration, cmo-creative-agent, sshlg-brand-agent, nicegram-desktop, blog-cms,
  underline-node, underline-chat, esim-ai-funnels-aptabase, nicegram-product-workspace). Each
  is now a case, and the last class is closed by the rule rather than by the list: the
  project's own instructions are read before a board is seeded, the matched lines only rank
  what to read first. Names are matched exactly, because on a case-insensitive disk
  `docs/BACKLOG.md` opens `docs/backlog.md`. Read back on the same 156: 14 homes from a
  manifest, 22 from an instruction clause, 3 from a stated Linear tracker, 39 known paths, 69
  with signals (exit 5, read before seeding), 9 with no instruction file and nothing else
  (exit 4, seed). Selection: each direct child of `~/DATA` that is not a symlink and has a
  `.git` directory, except names starting with `_`, ending in `-data`, or containing `backup`,
  `-wt-` or `obsidian`; a 157th, created at 18:23 that day, exits 5. An instruction file is read up to 1 MB, the negated paths are kept in a set, finding a file lists each directory and reads each path prefix once per run, and a path that text, agent-sync or git names counts only up to 16 segments (a manifest's declared path is read as the plain CLI reads it), every run in the patterns that could overlap the literal after it is bounded (a fuzzer over all 35 patterns flags none), so a pathological file (a 1 MB line of one stem glued to itself included), a folder of thousands of boards or chains 340 directories deep cost seconds, not minutes. A board path the walk refuses (deeper than that, hidden, over 700 characters, or reached through a link inside the repository) and an agent-sync register that is absent are signals, and while one stands no fallback file is picked as the home. With `docs/` unreadable, or a manifest path past the platform's limit, the plain CLI now exits 1 `not readable` instead of a traceback (3.9 to 3.13) or a silent "no manifest" (3.14), and `--discover` names the manifest as unreadable and picks no fallback home past it (a home a stated rule or a stated tracker names still stands, with a note on stderr). `test/backlog_sources_test.py`: 40 → 330 cases, green on Python 3.9, 3.11, 3.12, 3.13 and 3.14.
- `prioritisation.md`: several tasks named at once are ordered, none dropped. `decomposition.md`
  points to the earlier cut. `backlog.md` and the grill's `0 Work-list` row run the discovery
  before seeding. Board rows B-162 to B-166 filed from the retro harvest and from what this
  change leaves out (a behavioural eval, a tracker adapter, the open `--discover` choices).

## v1.102.4: the Bash hooks start no process in a project with no run

- **Fewer processes per Bash call, same verdicts** (hub board row B-310). The plugin's Bash
  hooks run on every Bash call in every project, and they started processes before learning
  there was no run. Measured by PID delta (macOS allocates PIDs in order; minimum of 25 runs,
  the hook's own bash included): `release-gate.sh` 14, `gate-observer.sh` 3 and
  `memory-nudge.sh` 1, so 18 per Bash call in a project with no `.task-pipeline/run.md`, and 23
  with a run in flight (14, 4 and 5). Now 3 (1, 1, 1) and 11 (5, 4, 2). Three changes:
  `release-gate.sh` tests for the ledger before it reads stdin or starts python3 (`-e`, as
  the python asks `os.path.exists`, so a ledger path that is a directory is still refused as
  unreadable); it splits its `state`, `act`, `why` verdict with parameter expansion instead
  of three `printf | cut` pipelines, keeping `cut`'s field rules, and a verdict of more than
  one line still goes through the pipelines; `gate-observer.sh` reads stdin after the ledger
  test; `memory-nudge.sh` finds its scripts directory from `${BASH_SOURCE[0]}` without
  `$(cd "$(dirname …)" && pwd)`. Behaviour is unchanged: a differential run of the old and
  new hooks over 4,950 cases (eight ledger states, five flows, 30 payloads, python3 working
  and broken) gave 0 differences in exit code, stdout, stderr and ledger contents.
  `test/release_gate_test.py` (74, three new): with no ledger each Bash hook exits 0 silent and starts
  none of python3, cat, cut, dirname (PATH shims log any start; red on 1.102.3, which started
  cat and python3), a negative control that the shims do see python3, and a refusal that
  carries its act and whole reason. `test/memory_nudge_test.py` (43, two new): the run marker is still
  honoured when the hook is started by a bare name or a relative path.

## v1.102.3: stamp rows keep their table's shape, one rotation line per quarter, apply_patch gated

Guards: 531 → **531**; property checks 15 → **15**. No negative was added: the new checks are
cases in `test/audit_regressions/diet_retro_budget.py` and `test/release_gate_test.py`.

- **A shortened stamp row keeps its own table** (hub board row B-258): `retro_budget.py migrate`
  assumed every stamp table was `Date | Topic | Commit | Verdict`. On sheleg-design-skill's
  `Date | Commit | Task | Diverged?` it cut the Commit cell (`working tree` to `working…`) and kept
  the long Task, so eight rows stayed over 300 characters; on super-ux's three columns it added a
  fourth cell and broke the table. The row now keeps its header's column count, leaves date,
  commit and version cells whole, caps the long prose cells at one common length and ends the
  last cell with the pointer. An escaped `\|` stays inside its cell, and a row that already
  carries a pointer is not archived again. Five new cases in
  `test/audit_regressions/diet_retro_budget.py`, red on 1.102.2.
- **One `Rotated out:` line per archive quarter, also on floors written before 1.101.0** (hub
  board row B-246): 1.101.0 merged the earlier lines only when a new rotation went into the same
  quarter. A floor that already held several lines for one quarter, or for a quarter this run
  does not rotate into, now has them merged on the next `migrate --write`, each block appended to
  its own quarter's archive; a line whose block no longer hashes still stays. Two new cases: three
  rotations in a row leave one line, and a planted five-line floor over two quarters leaves two.
- **The build gate acts in Codex** (hub board row B-211, task-pipeline part; CODEX-4 in the hub's
  2026-10-16 compatibility report): Codex edits through `apply_patch` with the patch text in
  `tool_input.command`, so `hooks/build-gate.sh` read no `file_path` and stayed silent. Its
  matcher and memory-nudge's now name `apply_patch`, and the gate asks when any `*** Add File:`,
  `*** Update File:`, `*** Delete File:` or `*** Move to:` path is gated. Codex has no
  `PostToolUseFailure`, which `references/hooks.md` now states for `gate-observer.sh`. Four new
  checks in `test/release_gate_test.py` (71).
- **Three more trigger phrases** (hub board row B-84): SKILL.md's `## Triggers` advertises
  'write tests'/«напиши тесты», 'cut a release'/«зарелизь»/«выпусти релиз» and 'remove dead
  code'/«удали мёртвый код», so the hub's route table may carry them; the description is
  unchanged. Three should-trigger cases in `evals/task-pipeline.evals.json` (TRIG-13 to 15).

## v1.102.2: v1.102.1 republished

- **v1.102.1 republished.** Its tag was pushed and the release run (40241842429) refused it before
  publishing: `docs/evidence/retro.md` → *Releases that carry no stamp* did not name v1.102.1. That
  section now names v1.102.1 and v1.102.2, and v1.102.2 ships v1.102.1's content (the three
  descriptions within a 300-character budget). `v1.102.1` stays as an unpublished tag.

## v1.102.1: descriptions within a 300-character budget

- **Descriptions within a 300-character budget** (hub board row B-255 (a)): Claude Code lists every
  skill's description in one ~30,000-character budget, and on the operator's machine the listing
  stood at 51,178. Measured the hub's way (whitespace collapsed, front matter only): task-pipeline
  388 to 294, project-audit 401 to 295, evidence-docs 397 to 283. The full trigger lists stay in each
  `## Triggers`; B-001 and the README conformance sentence carry the new figure. Release impact card:
  `docs/evidence/specs/2026-10-25-v11021-release-impact.md`.

## v1.102.0 (2026-10-24)

Guards: 530 → **531**; property checks 15 → **15**. Negative 550 is new; the release impact
checks are `test/release_impact_test.py` (47 cases), wired into `npm test` and `test:all`.

- **B-155:** `_is_dated_record()` read a section as dated when its heading and the first two
  blocks under it carried an ISO date; under `## Closed` the second block is the newest closed
  item, so one dated item exempted every number in the section and negative 442 stopped firing.
  The section stamp is now the heading and the one block beneath it. Negative 550 plants a
  dated first Closed item beside a skewed fixture count and must fail.

**Every release in a project with users owes a release impact card** (operator, 2026-10-24):
before a release harms anyone, it says who it touches and how, how it is watched, what tells
someone it went wrong, and the way back.

- **`references/release-impact.md`** and **`templates/release-impact.md`**: the card
  (`release-impact/1`) is owed at stage 7 before any outward act (tag, publish, deploy) when
  `pipeline.json` → `release.users` is `external` or `internal`; absent is unknown and treated as
  `external`; `none` owes no card and prints `users: none` beside the stage 7 verdict. Four
  sections, each answered or `n/a: <reason>`: who is affected and how (segments, changes,
  breakage, rollout, timing), tracking (signals, baseline, where, watch window), alerting
  (condition, receiver, whether it was ever seen firing), rollback or hotfix (procedure, time,
  data reversibility, kill switch, hotfix path, decision trigger). Worked examples for a package
  release and for a web or mobile product.
- **`scripts/release_impact.py check`** refuses a missing, empty or duplicated section, `n/a`
  without a reason, a `TODO`, tracking without a watch window, alerting that does not say
  whether it ever fired, a rollback without a decision trigger, tracking, alerting or rollback
  answered `n/a` on a release with users, and a card whose `users:` disagrees with the project;
  no card where one is owed is NOT_RUN (exit 3). `--outcome` checks stage 8's record.
- **Stages:** the stage 7 GATE in `references/stages.md` owes the card; stage 8 watches its
  signals for the window, records the outcome and acts on the decision trigger per the card.
  `pipeline.schema.json` declares `release.users`; this repository's own `pipeline.json` says
  `external`.

## v1.101.2 (2026-10-24)

**Not tagged.** Its candidate failed the tagged documentation gate: the B-150 closure cited
the two fw07 branch heads by SHA, and after the branches were deleted a clone cannot follow
them. The citation now names the pull request refs; everything below ships in v1.102.0.

Guards: 530 → **530**; property checks 15 → **15**. No negative was added.

- **The family member gate** (sshlg-skills B-108, B-109): `test/family_gate.py`, a byte-for-byte
  copy of the hub's `member-gate/family_gate.py` with its `# shared-mechanism: family-gate` and
  `# diverges: none` declaration, runs with `--self-test` from
  `test/audit_regressions/family_gate_member.py` (the board parses; `release.yml` keeps the
  tag-ancestry check).
- **B-156:** `test/lessons_test.py` cleanup tolerates a file git's background maintenance
  already removed (`_rm()`), the race that failed the v1.101.1 release run's first attempt.
- **B-150 closed:** the two kept fw07 branches were deleted; their heads stay reachable as
  `refs/pull/123/head` and `refs/pull/124/head`.

## v1.101.1 (2026-10-23)

Guards: 530 → **530**; property checks 15 → **15**. No negative was added: the new checks are
two cases in `test/release_gate_test.py` (65 to 67).

- **B-153:** when the release gate's python3 decision fails, its fallback refused any command
  that spelled `tag`, `push`, `release` or `publish` anywhere, so reading
  `.git/sshlg-release-candidates/` was refused as an outward act (2026-10-22). It now matches the
  command shapes (`git … tag|push`, `gh … release`, `npm … publish`); every outward act it
  refused before is still refused. Filed as B-152, an id v1.91.1 had already used.

## v1.101.0 (2026-10-22)

Guards: 530 → **530**; property checks 15 → **15**. No negative was added: the new checks are
sixteen cases in `test/design_gate_test.py` (75 to 91) and two in
`test/audit_regressions/diet_retro_budget.py`.

**Cancel parity and one clear offer on every subscription surface** (hub milestone M2, G8 and
R2, from GP Bullhound's *Consumer Subscription Software*, October 2025, p. 18).

- **`design_gate.py report --subscription`** (or a `subscription` block in the report): the
  surface sells, renews or cancels a subscription, so the report counts the steps to subscribe
  and to cancel. Cancelling in more steps fails, a `pass` over a longer cancel path is refused, a
  paywall without one clear offer fails, a check not walked is NOT_RUN with its reason, and a
  missing pause is reported, not gated. `agents/design-tester.md` step 7 walks it;
  `references/design-review.md` and the stage 6 gate in `references/stages.md` state it.
- **The panel counts locals and tourists** (M2 R3): `design_gate.py panel` requires each
  retention line to open with `local` or `tourist` and at least two of each, the rule super-ux
  0.65.0's test panel template states.
- **One rotation line per archive** (B-151, found as sshlg-skills B-246): `retro_budget.py
  migrate` re-archives a quarter's earlier rotated stamps with the new ones as one block and
  keeps one `Rotated out:` line per archive, so a floor that rotates every run no longer grows by
  a line per run. A line whose block no longer hashes stays as its own line.
- **Board:** B-044 collapsed into B-040 (the same finding); B-150 files the two fw07 branches
  kept on purpose.
- **A test that raced the clock:** `test/lessons_test.py` H1 waited a fixed 1.5 s for a rebuild
  to reach its read; under a load average near 300 the add ran first and the tagged gate failed
  on negative 502. The rebuild's read now blocks on a handshake until the add has landed (431
  cases).

## v1.100.0 (2026-10-22)

Guards: 530 → **530**; property checks 15 → **15**. No negative was added: the new checks are
`test/design_gate_test.py` (75 cases) and eight new cases in `test/waves_test.py`.

**The design review is a gate** (operator, 2026-10-22). Every node that changes an interface
owes it, in a single run, a wave or a release iteration.

- **`design-tester`** (`agents/design-tester.md`) walks the project's ten-portrait test panel
  (super-ux 0.64.0, `docs/ux/test-panel.md`) through the changed scenarios: pass D over the
  Figma frames or mockups before build (stage 3), pass B in a real browser over the build after
  it (stage 6). Every step answers a fixed checklist (frame, primary action, controls, focus,
  states, text fit, outcome); a `breaks` finding names the item that failed.
- **`scripts/design_gate.py`** gates the panel (ten portraits, each with basis, features,
  composite scenarios, activation and retention), the report `design-review/1` (coverage of
  scope scenario × persona, the checklist, no open `breaks`, one pass of each kind per round,
  the resource receipt) and the recorded browser (`browser.storageState` outside the repo).
- **The tester's browser** (`references/browser.md`): asked once per project and recorded in
  `pipeline.json` → `browser`, WebKit first, a prepared signed-in session, a fallback that is
  said, never silent.
- **`scripts/resource_guard.py`**: load, memory pressure and free disk before a run (wait over
  the line), caps on browsers, pages and dev servers, a ledger of what the run started, and a
  close that touches only that, verified empty.
- **The stop, in every run**: stage 10 computes the finish verdict with `waves.py finish` over
  the run's own ledger, and `run.finish.maxAgents` (default 2) fails a round whose `agents:`
  line ran more sub-agents at once.
- `scripts/backlog_sources.py` no longer cites a private repository.
- **Reviewed under its own budget:** three blind unit readings found 4, then 2, then 2 `breaks`
  (each fixed with a regression case); the round budget of 3 was reached, so no fourth reading
  ran.

## v1.99.1 (2026-10-21)

Guards: 530 → **530**; property checks 15 → **15**. No negative was added: the new cases
are regression tests in `test/audit_regressions/diet_retro_budget.py`.

**`retro_budget.py` reads an older retro's floor and migrates it** (B-149, from sshlg-skills
B-244). That retro writes its standing instructions as a numbered list and its run stamps as
`- **date: title** ...` narrative items beside a table. `check` printed `standing 0/10 rows`
for ten instructions, and `migrate` answered `nothing to move` on a 103,737-byte floor with 89
stamps, so stage 10's byte budget could never pass there.

- `check` counts numbered-list standing instructions and list stamps, measures each item
  whole and names it (`standing row #6`, `stamp 2026-09-06 (list)`).
- `migrate` rotates the oldest stamps past the cap of ten, ordered by their date and never by
  position, verbatim into the quarter's archive (a table row travels under its table's
  header); keeps a long list item's bold rule and its `*(Retire ...)*` trigger and moves the
  rest; keeps a long list stamp's bold title; and, only over budget, moves the Run stamps
  section's loose prune paragraphs. Every move leaves a `sha256:` pointer that `verify` proves.
- Edge rules from two review rounds: a lead of several bold spans stays whole and a date-only
  lead refuses by name; a same-day tie follows its own block's direction; a paragraph holding
  a heading stays in the floor; the script's own pointer notes never move again, so a floor
  still over budget is left alone by the next run; a table's header leaves only with the rows
  this run rotated; a list marker, a quote, a rule or a `*(` note ends an item; a rule still
  over 600 characters after its story moved is reported, never moved again.
- On a copy of the sshlg-skills retro: 103,737 bytes to 6,446, every pointer proved, no
  non-blank line lost, the text outside the floor unchanged.
- Tests: `test/audit_regressions/diet_retro_budget.py` gains seventeen cases. Each failed on the
  1.99.0 script (it crashed with no archive to read) or on a reviewed intermediate version.

## v1.99.0 (2026-10-21)

Guards: 448 → **530**; property checks 15 → **15**. There are 82 new negatives in
`lessons.py`. Each one plants a revert, and the suite must catch it:

- the whole-scan refusal put back;
- the carry-forward removed;
- status computed without carried origins;
- prune on every run;
- git worktrees no longer discovered;
- memory ids keyed by retro anchor;
- one memory id left on two class keys;
- problems attributed by path prefix;
- `emit`/`record` ignoring the origin that holds the memory id;
- memory ids compared together with their `@revision`;
- a stranger at the same path not recognised;
- `record` putting one memory id on two class keys;
- an origin removed on its own;
- a memory id moved to another project's origin;
- an origin carried as `checkout holds another project` counted;
- a project key taken from the checked-out branch;
- a stranger called on a key alone, though the origin's commit resolves;
- `record` taking another project's id;
- `record` writing an id the loader refuses;
- a title carrying a Unicode line separator;
- the index split on Unicode line breaks;
- a rebuild printing absolute paths;
- `--prune-carried-reason` accepted alone, or taking any string, or offering a reason that
  never occurs;
- merged duplicate lines dropping an id silently;
- `add` counting a phantom project after a re-init;
- a shallow check trusted when it times out;
- an index line accepted with `mem:x@0` or with an unknown `carried` reason;
- an origin v1.95.0 wrote kept as a second project, by `rebuild` or by `add`;
- that re-key made for an origin with provenance, between two candidate repositories, or
  merging two memory ids (in `rebuild` and in `add`);
- `record` re-attaching an id from another checkout;
- one memory id left on two live projects, or kept by the later holder;
- a project key skipping the main worktree's HEAD or `init.defaultBranch`;
- redaction replacing a relative name, or inside a longer name;
- a session note, a newer-format notice or a refusal printing an absolute path;
- a stage id carrying a line break or a path;
- a same-revision duplicate decided by the order of lines;
- a re-key taking a commit from a merged history, ignoring the key v1.95.0 would compute, or
  moving a project read this run;
- `add` leaving one id on two live projects; the id kept by the smaller key instead of the
  earlier holder;
- a rebuild asking git the same question again;
- `query`, an `add` refusal or the repository top printing an absolute path;
- an index set aside for a stage id v1.95.0 accepted, or one normalised past 32 characters;
- the schema admitting a blank stage id;
- a partial rebuild or an `add` moving an origin of a project the index already knows;
- an origin carried as `checkout holds another project` counted as a live holder of its id;
- a re-key that does not record where the id came from, in `rebuild` or `add`, or loses that
  source on a repeated `add` or a rebuild;
- `rebuild`, `add` or `record` never giving a re-keyed id back to its source project, or
  giving it back while leaving it on the other project too, or over that project's own id;
- an index line accepted with an impossible `rekeyedFrom`;
- an id dropped by the one-project or the one-class rule keeping its `rekeyedFrom`, a re-key
  source given to every project holding that id, a reclaim to a project never read, the main
  worktree's HEAD keying the repository before `init.defaultBranch`, and `save` writing a line
  the loader refuses;
- `record --replace` keeping the replaced id's `rekeyedFrom`, and an `add` or rebuild re-key
  giving a twin's own id a source it never had.

These are the fixes from verification rounds 6 to 18 of release iteration 1.

- **A replaced id takes its source with it** (round 18). `record --replace` gave the origin a
  new id but kept the `rekeyedFrom` of the re-keyed id it replaced, so the next read of that
  source project took X's own record, and X's later record of it was refused. An origin given
  another id now drops the source. A re-key whose legacy origin held no id no longer tags the
  twin's own id with the legacy project as its source.

- **No write leaves a line the loader refuses; only a read project reclaims** (round 17).
  When the one-project or the one-class rule took a memory id off an origin, `rekeyedFrom`
  stayed behind; the loader refuses a source beside no id, so the next command set the whole
  index aside as `.corrupt-<date>` and every lesson in it left the live index. The source now
  leaves with the id, and it follows the (id, project) it was recorded for: another project
  holding the same id is never given one. `save` reads every line back as the loader does and
  refuses to write one it would refuse, the previous index intact. A re-keyed id goes back
  only to a project actually read (an origin with provenance, not carried), never to a
  v1.95.0 origin that could not be re-keyed in the same run. `init.defaultBranch` now keys
  the repository before the main worktree's HEAD, so a main worktree on an orphan branch does
  not move the key. Known, not fixed here, each with a backlog row: a `git replace --graft`
  moves the key (B-141); a v1.95.0 origin with no twin still counts as a second project
  (B-142); the known-project set is index-wide (B-143); a case-insensitive path read twice
  (B-144).

- **Ownership is recoverable, not predicted** (round 16). A re-key can only judge the projects
  it has already seen, so an `add` in X, or a rebuild of X's root alone, could take an id
  from a repository Y that had never been read. A re-key now records its source key on the
  origin (`rekeyedFrom`). The first time Y is read with an origin of that class key, by
  `add` or `rebuild`, or Y records the id, the id moves back to Y, is dropped from X, and a
  `reclaimed:` line names it. Whichever verb runs first, the final owner is the project
  whose key the legacy store used. When Y already holds its own id for that class, nothing
  moves, and that is said. Each lesson plant now requires its own expected failure line, not
  any non-zero exit. Known, not fixed here: the known-project set is index-wide, not per
  class key.

- **Ownership no longer depends on verb order** (round 15). The live-project rule now covers
  every project the previous index records with provenance, not only the projects this run
  read: an `add` in a repository, or a rebuild over its root alone, never re-keys another
  known project's origin, and a later full rebuild agrees. That rule subsumes the separate
  "no re-key with provenance" check (an origin with provenance names a known project), so the
  check and its plant (492) are retired; the F1c test stays. Known limit, not fixed here: on a
  case-insensitive file system one checkout reached by two spellings of its path is read
  twice (real paths do not fold case), which can count a phantom second project; no memory
  id ends on two projects.

- **The re-key and the one-project rule, closed** (round 14).
  - A provenance-less origin is re-keyed only when, in the checkout that re-derived its anchor,
    its commit descends from the root the new key names (so it resolves there) and v1.95.0
    would have computed its key there. Round 13's separate "commit resolves" plant (490) is
    retired: the roots check subsumes it, so reverting it alone changes nothing. So is its
    "own key re-derived" plant (493): an origin whose own key is re-derived belongs to a project
    read this run, which the next rule already keeps. A monorepo that merged another repository's history keeps
    its hands off that repository's origin and memory id.
  - An origin whose project key any checkout read this run holds is never re-keyed, whatever
    its anchor.
  - `add` keeps one memory id on one live project, against the index as it read it.
  - The M/M2 fixtures put the earlier holder's key above the later one, so "the smaller key"
    fails every run.
  - One `cat-file` per (checkout, commit) in a run.
  - Every verb's messages name files, the index home-relative; `path` alone prints a path.
  - A stage id v1.95.0 accepted that lesson/1 now refuses is normalised on read and said, so no
    line and no memory id goes to the corrupt file. The schema's string stage ids are not blank.
  - The pre-tag admission packet cites the v1.94.0 commit, not the tag object, which a clone
    without tags does not hold.

- **Upgrade and ownership in `lessons.py`** (round 13).
  - An index written by v1.95.0 (keyed on the smallest root of HEAD, no provenance) no longer
    turns a repository that merged an unrelated history into two projects. An origin with no
    provenance whose `retro#anchor` this run re-derives under exactly one other key, and whose
    commit resolves in that checkout, is re-keyed: its memory id follows, and `emit` and
    `record` keep using it. `add` does the same for its own checkout. Never with provenance,
    never when its own key is re-derived, never between two candidates, never merging two ids.
  - `record` re-attaches an id held by an origin carried as `checkout holds another project`
    only from a checkout in that origin's provenance (a re-init at the same path).
  - A rebuild never leaves one memory id on two live projects: the earlier holder keeps it,
    and the other origin is named and keeps its place without it.
  - Without `origin/HEAD`, `main` or `master`, the project key is the main worktree's HEAD,
    then `init.defaultBranch`, so a linked worktree on an orphan branch is the same project.
  - Redaction replaces only absolute paths, as whole path components (`--roots .` deleted every
    dot), and stderr (the session's notes, the newer-format notice, a refusal) is redacted
    like stdout (in `rebuild`; every verb since round 14).
  - A stage id given as a string gets the text checks: one line, at most 32 characters, no
    path or credential shape.
  - Two copies of one origin at the same revision keep the lexically smaller id, whatever the
    order of the lines.

- **Identity and safety in `lessons.py`** (round 12).
  - The project key is the repository's: the first-parent root of its default branch, once
    per git common dir. A worktree on a branch that merged an unrelated history, or a checkout
    on an orphan `gh-pages`, is still its project.
  - `checkout holds another project` applies only when the origin's own commit does not
    resolve in that checkout. `add` applies the same rule to its checkout's old-key origin, so
    a re-init never counts a phantom project, even before the next rebuild.
  - `record` refuses an id another project's origin holds, naming the project (exit 1), and an
    id the loader would refuse (exit 2).
  - lesson/1 text (a string stage id too, since round 13) refuses every line separator,
    including U+2028, U+2029 and U+0085. The index
    is split on `\n` only, so a value can never make it read as corrupt.
  - Rebuild messages name checkouts and files, never an absolute path.
  - `--prune-carried-reason` needs `--prune-carried` and offers only the reasons a rebuild
    produces; otherwise it is a usage error, exit 2.
  - Merged duplicate lines name the id they drop and keep the higher revision.
  - A shallow check that does not answer is refused: no source, and a problem named.

- **`lessons.py rebuild` never removes or moves anything on its own** (round 11, narrowed
  under the loop guard).
  - Every previous origin the run does not re-derive is carried with everything recorded on
    it, its memory id included, and marked `carried: <reason>`.
  - `--prune-carried`, optionally narrowed by `--prune-carried-reason <reason>`, is the only way
    an origin leaves the index.
  - Nothing supersedes and nothing moves: a memory id stays on the origin that holds it, and is
    re-attached only to the same `(project, classKey)`.
  - The reasons are `checkout not read`, `retro file not read`, `no checkout read holds it`
    (the checkout read the file and the entry is gone), `commit does not resolve`,
    `retro cites a commit that does not resolve`, `lesson refused`, `no provenance` and
    `checkout holds another project`. The last one is kept but not counted in `seen`,
    `projects` and `status`; the others count as temporary unavailabilities. So no phantom
    project appears, and an unreadable root never demotes a lesson.
  - A shallow clone is never a source: a problem owned by its checkout, with nothing derived
    under its unstable key. `add`, `emit-observatory` and `record` refuse there, exit 1, and say
    to deepen it.
  - Known limit: a project whose root commit changes (re-init, unshallow) starts new store
    records. The operator re-attaches by `record`-ing the old id on the new origin of the same
    class key.
  - `record` over a different id the origin already holds needs `--replace`. It also refuses an
    id another class key holds and a revision older than the one held.
  - Each origin records its provenance, `checkouts`, the real paths it was derived from. It
    decides only the carried reason; it stays in the local index, is never emitted, and `show`
    omits it. A path is not an identity.
  - Git worktrees of every checkout found are discovered, including those under
    `.worktrees/` and `.claude/worktrees/`. Problems carry a structural owner and are printed by
    name, never by absolute path or prefix match.
  - Retro files are stamped when read and again under the lock. A file that changed in
    between, such as an `add` landing mid-run, leaves its checkout not read for that run.
  - Memory ids follow `(project, classKey)`, compare on the part before `@`, start at revision
    1, and keep the highest revision everywhere. One id is never on two class keys, and the run
    refuses to write if an id would vanish other than by `--prune-carried`.
  - Index lines are re-derived from their origins on every read: `seen`, `projects`, `status`
    and the rest are never trusted from disk, and duplicate origins and duplicate lines merge.
    A line with wrong types, an origin lesson that fails lesson/1, a `carried` outside the
    enum, or `mem:…@0` is a corrupt line. It is salvaged around and never causes a traceback.
    A memory id that only a bad line held is named in the output.
  - Exit 1 means nothing could be read: every root was missing or unreadable. A readable empty
    root, or one holding only a shallow clone, exits 0.

- **`lessons.py rebuild` never loses what it cannot re-derive.** Round 6's narrowed refusal
  dropped an origin and its memory id while a project's root was unreadable. It also still
  refused the routine case: an indexed lesson whose commit was pruned after a squash merge.
  Rebuild now derives every lesson it can read. Every previous origin whose source it could
  not re-derive is carried forward with everything recorded on it, marked `carried`, and
  named. That covers a root not read or outside the scan, a commit that no longer resolves,
  and a refused entry. Carried origins count toward `seen`, `projects` and `status`. They are
  re-derived and un-marked when the source reads again, and are removed only by the new
  `--prune-carried`. Rebuild exits 0 whenever anything was read, and exits 1, touching
  nothing, only when nothing could be read. The loss guard and `--force` are gone.
  `templates/lesson.schema.json` declares the `carried` field.
- The merge notice no longer says "read both" when the family index was corrupt and set aside.
- Docs: `continuity.md` names `graph.py next` exit `6` beside `4`, pinned by
  `continuity_doc_test.py`, and `waves.md` lists `6` for `next --wave N`. The `graph.py`
  docstring says exit `3` counts parked nodes as finished. In `stages.md` and `README.md`,
  `checks` mode puts the release run on a watcher. The release-authority rule has one home,
  `deploy-targets.md`, and `pipeline.schema.json` points to it.
- Lessons of this run, now doctrine: `iteration.md` checks for parallel work on the same
  nodes before each cycle, across every tool's branch prefixes. `build.md` adds a
  command-hygiene block that every background dispatch carries.

## v1.98.0 (2026-10-20)

Guards: 448 → **448**; property checks 15 → **15**.

A cheaper run that stops looping, and the operators' retro insights in the retro doctrine.
Measured on 2026-10-20: before any code a run was told to read about 236 KB of doctrine
(the command 14 KB restating `SKILL.md` 21 KB, plus companion-skills, model-tiering,
continuity, stages, stage 0, grill, knowledge-sources and gates.md "at every stage"); a
small fix met eleven stages because the short path was only proposed and silence took the
full flow; every node closed through three blind tiers, R2 owed two rounds, the
certification ceiling only measured, the review loop ran to five rounds; and the retro
floor stage 0 reads in full ran up to ~76k tokens in one project, 27 620 bytes here.

**A. Proportional run.** Stage 0's short-path triage now decides instead of proposing:
when the gap check leaves no material unknown and the change is R1, at most five files,
no public contract, no user-facing change and no deploy, the run takes the short path and
says so in one line (brief in the run ledger, build with tests, one verification, docs
and handoff, a retro entry only for a new lesson). `scripts/short_path.py` computes it.
The example's gates at stages 0, 2, 3, 7 and 10 are `auto`; the operator's answer or the
standing authorization recorded in the brief is the go, and a project that wants the wait
sets a gate `manual` in its own `pipeline.json`.

**B. Reading diet.** At entry a run reads `SKILL.md` only (its stage table is the index);
each stage's section of `stages.md` and its detail load when the stage starts; grill,
knowledge-sources, companion-skills, continuity, model-tiering and gates.md load on named
triggers. The command is a 1.5 KB pointer. Measured, the floor before code on the short
path is 35 KB (was 236 KB; 80 KB when the grill and knowledge-sources triggers fire);
`SKILL.md` is 16.2 KB, 3 753 cl100k tokens of body (was 4 709, cap 5 000). The three descriptions are 386, 399 and 395 characters; every trigger phrase
they dropped moved verbatim into a `## Triggers` section of the same `SKILL.md`.

**C. Anti-loop.** `graph.py certify`: an R1 node certifies with one blind tier; R2 owes one
passing round, R3 two (one blind, one adversarial), a flagship surface two with one
adversarial; a round of the same kind on an unchanged tree is refused; at the ceiling the
node is parked with its evidence (exit 7) instead of measured. `waves.py finish
--clean-rounds` (default 1; 2 for an R3 or flagship iteration). The fix loop and the
review loop cap at three rounds and stop.

**D. Retro doctrine.** The floor (standing instructions plus run stamps) has a 12 000-byte
budget, a standing row at most 600 characters, a stamp at most 300; stage 0 prints the
bytes and bytes/4 tokens, gate 10 fails over budget. `scripts/retro_budget.py`
(`check`, `migrate --write`, `verify`) moves narrative to the archive verbatim with a
sha256 per block; this repository's floor went from 27 620 to 6 532 bytes that way. Each
entry names its Class (13 classes) and Cost; a standing row is searched against
`learned.md` and the lesson index first; a lesson standing in two projects goes upstream
in the same run. `learned.md` gains rules 33 to 39 from the 2026-10-20 audit of ~54
retrospectives. evidence-docs' 34.7 KB copy of the retro doctrine is now a pointer.

Tests: `graph_test.py` 171 → 173 cases (tier count by risk, unchanged-input refusal,
ceiling stops), `waves_test.py` 135 cases with `--clean-rounds`,
`test/audit_regressions/diet_retro_budget.py` (9 cases, over-budget plants must fail) and
`diet_proportional.py` (6 cases). Twelve negative plants retargeted to the new wording
(stage 0 and 10 gates name their authorization and the hand-back instead of `manual`).

## v1.97.1 — 2026-10-17

The same source as v1.97.0, plus its release declaration. The v1.97.0 tag failed its own release run
([38976060549](https://github.com/ssheleg/task-pipeline/actions/runs/38976060549)): `retro.md` named no
release after its newest stamp, so the validator on the tag's tree refused and `publish` was skipped. Tags
are immutable here, so v1.97.0 stays as a failed tag and this patch carries the declaration (the v1.94.0 →
v1.94.1 precedent). No doctrine change.

## v1.97.0 — 2026-10-16

Source candidate; not published.

Guards: 447 → **448**; property checks 15 → **15**.

The look now runs on WebKit first. Every browser example in the bundle opened the
tool's default engine, a Chromium-family browser, and `chrome-devtools` drives Chrome
only — so the look the pipeline taught was a Chromium look reported as *tested in a
browser*, and a layout that breaks only in Safari passed it. `references/browser.md`
opens with *Engine order — WebKit (Safari) first*: Safari through `safaridriver` for a
real browser, Playwright's `webkit` for automation (`playwright-cli open --browser
webkit`, the MCP's `--browser webkit`, read from each tool's `--help`), Safari Web
Inspector for debugging, and `open -a Safari` instead of the system default browser.
Chromium is a stated exception — Lighthouse, a CDP trace, a heap snapshot, a
Chrome-only API — named with its reason, on a temporary profile the run closes; a
surface checked only in Chromium is reported as exactly that. The recipe, the
sign-in example and the library example (`const { webkit } = require('playwright')`)
now open WebKit.

`references/companion-skills.md` makes `playwright` on WebKit the default look and
`chrome-devtools` the stated Chromium exception, in the matrix, the preflight lines
and the one rule for both channels; stages 5, 6 and 8, `tdd.md`, the README, the
Cursor rule, the skill card and the contact-sheet template say the same. `DEC-0007`
records the order: the engine is ranked, the tools' quality still is not, so
`DEC-0004` keeps its other two parts. The new guard holds the section above the model
and the recipe's `--browser webkit`; its negative self-test strips the flag and
requires the validator to refuse.

## v1.96.0 — 2026-10-15

Source candidate; not published.

Guards: 439 → **447**; property checks 15 → **15**.

An iteration now stops at a finish line instead of when a search runs dry. The new
`references/finish-line.md` fixes a contract at intake — objective, exit checks run on
the released, installed or deployed artefact, scope, budget and base — in the brief's
`## Finish line`. Every finding is triaged when found: blocking only by one of four
tests (a red exit check, a hotfix-lane entry, a regression against base, a verified
REQ or published claim false on the artefact), deferred to the board with its
evidence, or noise as one ledger line. Severity words and effort never change the
class. An iteration is done after two consecutive rounds with no new blocking
finding; it stops at `run.finish.maxRounds` (default 3) or `maxReleases` (default 2)
with each open blocker handed back as a `needs-operator` row, and diverging rounds go
to the loop guard. Stopping is not idle: the next iteration starts from the board by
priority, never by re-opening the closed one.

`scripts/waves.py finish` computes the verdict from the inventory's new optional item
fields (`triage`, `test`, `round`, `base_repro`, plus `blast` and `rung` for known
risks) and prints the finish block; deferred and noise items never change it. The round
count is explicit — `--rounds` or the run ledger's new `round:` lines, which must agree
with the inventory — because a clean round leaves no item to count. Done needs the exit
checks supplied and green (`--checks`), stays within `maxRounds` (at least 2) unless the
operator's go is passed, and `next:` ranks every open non-blocking row by priority,
never by freshness. B2 also covers a defect that would be a hotfix-lane entry once
released; a defect in a node's own diff stays with review. Stage 0's
gate requires the finish line filled; stage 10's requires the `finish:` line printed.
Iteration, waves, loop-guard, audit, continuity, review and progress doctrine point to
the one rule, and seven validator guards hold its vocabulary, budgets, hotfix set,
brief fields, hand-back field and script enums equal across their surfaces.

## v1.95.0 — 2026-10-13

Source candidate; not published.

Guards: 438 → **439**; property checks 15 → **15**.

The default stage list keeps every full gate and routes each stage to its own
procedure before work on entry or resume. Custom profiles keep their own stages
and doctrine. The split preserves the original stage text and reduces the measured
entry reading component; it does not claim a native-host or billed-token result.
Scenario artifacts remain mandatory for user-facing work, while an equivalent
provider or the documented inline fallback can supply them without installing a
specific companion plugin. The new route refusal and relocated source checks keep
these obligations addressable after the split.

Checkpoint recovery now follows the selected project profile's declared stage order,
including custom names and nonconsecutive ids. Malformed or changed profiles refuse
instead of silently injecting default stages into a saved workflow. Run-local profile
binding survives record/retry; relocated ledgers can name their project root explicitly.
This is an offline-tested payload correction, not a live Observatory acceptance claim.

Owner release preparation now records an unpublished local annotated tag before the
complete suite, binds its exact source/context/evidence, and publishes only the
verified annotation to one destination. The existing release hook recognizes
explicit tag-destination refspecs. Mechanical evidence does not confer external
authority, native interception or successful registry publication.

Test runners use one safely opened family scratch lock across TMPDIR settings and
owners, matching their shared fixed scratch paths. The lock now stays held while a
plant's Bash or its synchronously writing child is alive, even if the runner itself is
killed; an interrupted runner signals and drains its own process groups before it
closes its copy, and on macOS a group of exited-but-unreaped members no longer aborts
that cancellation. An interrupted run no longer leaves its repository snapshot in
TMPDIR. Existing older runner versions, deliberately detached descendants and direct
plant invocation remain outside that mechanism.

The owner-gate helpers' seam headers declare `diverges: none` with their extraction
scope on a separate line, so the umbrella's shared-copy check reads them as identical
to the other members' copies.

## v1.94.1 — 2026-10-13

Records the missing retrospective declarations that stopped the v1.94.0 release
before publication. The accepted release-iteration payload is unchanged; the
version metadata advances so the failed tag remains immutable. Local-tag
structural validation reads both declarations before another release attempt.

## v1.94.0 — 2026-10-13

Guards: 438 → **438**; property checks 15 → **15**. The owner validator and
focused regression suites gain coverage; the counted negative-file corpus is unchanged.

The accepted feature now also rejects loss of node identity or evidence during
inventory synchronization. Waiting nodes retain typed wait IDs and watcher
locators, cannot certify or close while waiting, and report the runnable frontier
with distinct exit states. Release authority is recorded separately from a locator;
source policies and scoped grants are carried into execution packets. Local regression
and history checks cover these boundaries. Native Observatory/Fabric handoff
execution remains unverified in this release receipt.

**The release iteration — the loop around the waves** (`references/iteration.md`). The
project moves in whole releases: survey, module dossiers integrated into one canvas,
question rounds in batches, a parallel build, verification as each node lands, one release
verified as released, the next pool handed back. A finding made mid-iteration joins the
inventory; a closed hotfix lane of five entries is the only exception.

- **Trigger.** "release iteration" / "итерация релиза" reaches the mode beside "waves" /
  "волнами"; `/task-pipeline iteration` is listed in the command, and the Cursor rule's
  wave paragraph names the loop.
- **Risk classes R1–R3** on each node (`graph.schema.json` and `graph.py validate` accept
  `risk`; any other value is refused). A round is the three blind tiers plus one fix cycle;
  the first is always the full three; R1 owes one passing round, R2 two, R3 three, one of
  them recorded adversarial. A wave's stage 7 integrates without tagging; the release's stage-7 gate and
  stage 8's trio run once, at steps 10 and 11.
- **Lessons across projects.** lesson/1 (`templates/lesson.schema.json`) and
  `scripts/lessons.py`: a retro entry with a `**Lesson:**` line becomes a lesson in a local
  index every install has (`~/.sshlg-skills/lessons/index.jsonl` where the family's directory
  exists — hosted there as task-pipeline's by the family: sshlg-skills B-181 and its
  `state-json.md` section *Other members' files under `~/.sshlg-skills/`* (#209);
  `~/.task-pipeline/lessons/index.jsonl` otherwise, moved there once, aloud, if the family's
  directory appears later; `$TASK_PIPELINE_LESSONS` or `--index` move it). Source 7b
  of the harvest reads it by the task's nouns, then a shared store whose search filters by
  kind. Writing to Observatory works today through `observatory_record`. The redaction list
  binds every lesson; on the estate it relaxes rule 2 for the evidence commit and a
  pseudonymous project key only.
- **Wave tooling.** `scripts/waves.py` (merge, assign, count, validate, sync-graph) with
  inventory/1 (`templates/inventory.schema.json`), and the canvas, question-queue, dossier
  and backlog-sources templates. waves.md links the schemas instead of a field table and
  no longer sends public readers to a private repository; the shipped
  `backlog-sources.schema.json` is the rule, the Fabric contract its provenance.
- **Continuity.** The loop is armed by `run.loop`, the preflight answer or a standing
  instruction the host carries, cited as `loop: armed by <source>`; a watcher may merge,
  release a lease, rebase or notify where a standing instruction names the act; waits that
  outlive the session go on a durable trigger; at the compaction signal the next task is
  written down, not started.
- New suites in `npm test`: `lessons_test.py`, `waves_test.py`, `continuity_doc_test.py`;
  eval INSTR-08 (wave 0).
- **Rounds owed are enforced.** `graph.py close` refuses a node with a `risk` until its
  class's rounds have passed — passing rounds, read from the certification history; a
  failed round counts for nothing (R1 one, R2 two, R3 three, one of them a passing round
  recorded with `certify --kind adversarial`); `certify` prints `round N: k of M owed passing
  rounds — not closable yet`. certification.md
  gains *Rounds owed by risk class*, and the churn doctrine exempts owed rounds from "a clean
  round ends the loop".
- `waves.py sync-graph` judges a re-cut as a whole, so a chain moved up a wave is never
  refused halfway. `backlog_sources.py` refuses unknown keys and applies every source rule
  to every source, and the shipped schema where `jsonschema` is installed.
- `lessons.py emit-observatory` sends the commit as `commit:` + 12 hex (the store's redactor
  keeps that form and removes a 40-hex SHA) and revises a recorded lesson instead of minting
  a second; a git that does not answer in time is its own refusal.
- `waves.py sync-graph` also writes each plan node's `risk` onto its work-graph node (a
  `risk` revision; lowering a class needs `--lower-why`), so the rounds `close` enforces
  apply to every planned node, not only to a hand-edited graph.
- `lessons.py` reads stdin as UTF-8 and prints machine output as ASCII-escaped JSON, so a
  non-UTF-8 locale loses nothing a lesson carries. `rebuild` reports unreadable sources
  and preserves the prior index. A complete scan can replace a corrupt index after
  keeping its backup (`python3 test/lessons_test.py`).
- Every lessons-index operation runs under one lock (the index directory's `.lock`, plus the
  standalone directory's on the default path). A file that cannot be READ is a refusal that
  names it and writes nothing; one that cannot be PARSED — the family index or the
  standalone one alike — is kept as `.corrupt-<date>` and never makes a command exit 1. Lines
  in a newer index format are skipped, counted and kept on write. When both index files
  exist they are merged once: only lessons the family index lacks are copied, its own copy
  wins, newer-format lines are carried across, and the old file becomes `.migrated`.
- `emit-observatory --tool observatory_lesson` emits the engine's lesson-kind arguments
  (the lesson's own fields, plus `origin{projectId, commit}` — the engine's inputSchema); the agent
  picks it where the session lists that tool, `observatory_record` otherwise.
- `waves.py` refuses a plan whose risk, wave, closes or release value it does not know.
- **Memory unavailable, said once per run.** `stage_checkpoint.py record --unavailable
  "<why>" --for-run` appends one `unavailable for this run` line and leaves a marker in
  `.task-pipeline/memory.json` keyed to the run's topic and start date (the module-map field
  may change mid-run; a ledger with no `Run:` line is refused, exit 2); `hooks/memory-nudge.sh`
  and `stage_checkpoint.py state` honour it only while that run's ledger still carries the
  marker's own line — a ledger reseeded at stage 0, even the same day, does not — and any
  later `record --answer` clears it. The first nudge of a run names the Observatory engine.
- **Plain and npm installs deliver all three skills.** `./install.sh` and
  `npx task-pipeline-skill` now install `task-pipeline`, `evidence-docs` and
  `project-audit` into `~/.claude/skills/<name>`, plus the command; every source is
  verified present before anything is copied. **`--force` now overwrites all three skill
  directories and the command**, not the task-pipeline skill alone. The closing notice
  names the role agents and every hook a plain copy cannot carry, and the plugin command.
  **A partial earlier install is refused as mixed versions** (some of the three skills
  present, others not), nothing written, until `--force` brings all three to one version.
- Suite `test/install_test.sh` (both installers, fresh `HOME`) joins `npm test`.

## v1.93.3 — the wave-2 evidence declares its dead commits; a retried handoff stays one offer

A re-certification reading of v1.93.2 and an independent observer found six things.

- **The v1.93.2 evidence rewrite passed the documentation gate by de-backticking.** Six
  pre-squash SHAs of PR #109 (`941bed8`, `36cfc1c`, `ffa42ab`, `933cf63`, `340556e`,
  `7357522`) were left as plain text beside a branch that no longer exists; `docgate.sh`
  only resolves backticked SHAs, so it read none of them. They are backticked again and
  listed in a `docgate:known-dead` marker in `docs/evidence/retro.md`, with the reason and
  the way to reach them: `git fetch origin pull/109/head` (all six are ancestors of that
  ref). The deleted branch name is gone. The make-skill commit `60ca8e2` in row R09 and
  B-120 is declared there too: it is make-skill's commit, not this repository's. A fresh
  clone still cannot resolve the seven; the gate now passes because they are declared.
- **A retried handoff no longer replaces itself (R11).** `stage_checkpoint.py handoff` put
  the ledger's whole length in the idempotency key, so a `gate:` line from
  `hooks/gate-observer.sh` or a `record --unavailable` line between two retries made the
  retry a new offer, and Observatory replaces an unaccepted older offer with a new one.
  The key now counts only memory events (checkpoint, refused, handoff offered), so
  unrelated appends leave it alone and a recorded offer still moves it.
  `test/stage_checkpoint_test.py` pins both; `references/continuity.md` Part 3 says it.
- **Declared task sources have a mechanism and a test (R13).**
  `scripts/backlog_sources.py` reads `docs/backlog-sources.json` (the Fabric workspace's
  `knowledge/backlog.md` contract), prints the sources a wave-0 harvest reads, refuses a
  manifest the harvest could not follow (exit 1) and reports a discovered source the
  manifest does not list (exit 3). `test/backlog_sources_test.py` builds fixture
  repositories: 19 malformed manifests, a symlinked source, the finding and the no-manifest
  case. The script accepted all 22 manifests in the operator's checkouts.
- **The release approval mode has a test (R16).** `test/release_approval_test.py` pins
  the schema's `checks | reviewers` enum (six other values refused under `jsonschema`),
  the example's value and the doctrine section in `references/deploy-targets.md`. No
  script reads the mode, because the agent reads it at stage 7, so the test pins the
  schema, the example and the doctrine.
- **CI runs every suite of the `npm test` equation.** The validate job's explicit list
  lacked `memory_nudge_test.py`, which `npm test` has run since v1.93.0. It now runs that
  suite and the two new ones.
- **Recorded late, from v1.93.0:** the eight `negatives` shards report as one status,
  *Negative self-tests*, and the ruleset on `main` requires it beside `validate` and
  *House skill audit*, so a red shard blocks a merge.
- **Correction to v1.93.2's entry:** it says the SHAs "now name the squash commit". They
  were still unresolvable, and only the gate stopped seeing them. This entry fixes that.

Guards: 438 → **438**; property checks 15 → **15**. No plant changed; two suites were added
to `npm test` and `test:all`.

## v1.93.2 — v1.93.0's payload, with evidence a clone can follow

`v1.93.1` published nothing either: its release suite reached the documentation gate
(`npm run test:docs`, run by `release.yml` and not by the PR's checks) and refused 17
commit references in `docs/evidence/` — the wave-2 branch SHAs became unreachable when
PR #109 was squash-merged as `8260042`, and five CI run ids in backticks read as SHAs.
They now name the squash commit and the runs as plain numbers (corrected in v1.93.3: the six SHAs
were de-backticked, not resolved). Same payload; this is
the third tag for it, and `docgate.sh` passed locally before this one was pushed.

Guards: 438 → **438**; property checks 15 → **15**. No check changed.

## v1.93.1 — v1.93.0's payload, released with its stamp declaration

`v1.93.0` published nothing: `release.yml` ran the suite on the tag's own tree and
`validate.py` refused it, because `docs/evidence/retro.md` → *Releases that carry no
stamp* did not name it — the check working as written (the same shape as `v1.91.1`).
The tag cannot be removed, so this release ships the same payload with that declaration.
Everything below under v1.93.0 is what 1.93.1 contains.

Guards: 438 → **438**; property checks 15 → **15**. No check changed.

## v1.93.0 — the negative self-tests leave the workflow; temp state leaves with the run

Integration wave 2 of the family's waves run (R07–R16), one release. The headline is
the workflow: `.github/workflows/validate.yml` was **507,836 of GitHub's 512,000 bytes**,
and past that limit a workflow does not go red — it creates no runs and `gh pr checks`
says *no checks reported*. 448 of its 464 steps were plants and property checks, run one
after another in one job for 90–111 minutes (runs 38127381666, 38112068258,
38104711459).

- **Every plant is a file (R08, #91).** The 433 negative self-tests and 15 property checks
  moved verbatim into `test/negatives/NNN-<slug>.sh`: line 1 the shebang, line 2
  `# name: <the step's name>`, then the step's `run` value exactly as GitHub parsed it —
  checked byte for byte against the YAML on the commit that moved them. The directory is
  the only list. `validate.yml` fell to 12,181 bytes.
- **CI shards them.** A `negatives` job runs `python3 test/negatives.py --shard N/8` on an
  eight-value matrix, fail-fast off; each shard is its own runner, so the fixed
  `/tmp/<name>-copy` scratch names still never meet. `--shard I/N` takes every Nth check
  by position, so a red shard is the same set of checks on a maintainer's machine.
  `--list` and `-k` work as before and with `--shard`.
- **The runner reads the directory, and refuses what it cannot read.** A file with no
  `# name:` header, a name that is neither kind, a bad file name, a duplicate number or
  name — each one stops the run before it starts, and `test/validate.py` fails on the
  same list, because a check the loader drops is a guard nobody proves while every count
  stays green. MIN_EXPECTED and MIN_PROPS count the directory, before any shard.
- **The runner runs `bash -e`, what GitHub ran.** A `run:` block with no `shell:` is
  `bash -e {0}`; the local runner used plain `bash -c`, and it is now the thing CI runs.
- **Scratch copies are judged and removed inside each worker.** They were swept only
  after the whole pool returned, so one local run held every copy at once — 433 copies of
  the tree with its `.git`, ~6 GB, measured filling a disk with 4 GB free.
- **Every check that read the workflow reads the directory**, through the runner's own
  loader: the guard and property counts, the newest CHANGELOG section's counts, the
  floors, `sed -i`, scratch-directory reuse, a scratch dir wiped by a step that does not
  own it, the plant-landed assertion, and the anchor census (`test/anchors.py`). The
  plant-landed check used to skip a name with `)` inside its parentheses; it reads every
  one now. The ten plants whose payload was the workflow text were re-pointed to the
  check files and assert on the value the re-pointed guard reads; the YAML plant breaks
  the first plain step name that is still in the workflow.
- **New guards, each with its plant:** a `Negative self-test` or `Property check` written
  inline in the workflow again; a shard matrix that does not list every slice the
  runner cuts; a check file the loader cannot read. The workflow-size guard had no
  plant while the file sat 4 KB under the limit — it has one now.
- **Temp state leaves with the run (R07).** `tp-b80` in `test/validate.py`, the
  `tp-stage-ckpt` trees and 15 test files with bare `mkdtemp` clean up after
  themselves; one machine's TMPDIR held 15,146 `tp-b80-*` trees. A new validator check
  refuses a test file under `test/` — the check files included — that calls `mkdtemp(`,
  `mkstemp(` or keeps a `NamedTemporaryFile(..., delete=False)` and carries no cleanup.
  It is per file, so a file with one cleanup and two leaks passes; writing it found two
  such leaks in `test/validate.py` itself — the graph-coverage tree and the installers'
  fake HOME, ~1.8 MB per validator run and so per plant — and both are fixed.
- **Budget (R09).** The description is 890 of 1024 chars (909 before; ≤ 900 was the
  target, B-154 in the family board), and the `SKILL.md` body 4646 of the 4750-token
  working limit (4736 before; B-120 asked for 100 spare, and 104 are). The Optional-bridge
  paragraph is trimmed to a pointer (its full text was already in
  `references/companion-skills.md`); the kernel-precedence rule stays
  in `SKILL.md`, which `fix-tp-03.01` pins.
- **Execution packets carry a namespaced id (R14):** `task-pipeline/execution-packet/1`.
  Fabric's former packet used the bare `execution-packet/1` until it renamed its format
  `session-handoff/1`; `packet.py`, `context_packets.py` and the schema still read the bare
  id: 19 live packets in one consumer repository carry it (B-135), so it is refused only
  after they are migrated.
- **Wave mode reads declared task sources (R13).** Where a repository declares them in
  `docs/backlog-sources.json`, the harvest reads exactly those, updates status only in
  the owning files and never edits a generated view.
- **The release stage reads the approval mode (R16).** `pipeline.json` `release.approval`
  is `checks` (tag, watch, report) or `reviewers` (the direct link to the run that is
  actually waiting); absent, it is read from the organisation or the environment, never
  assumed.
- **Fabric's pipeline adapter is a pinned contract (R15).** `test/fixtures/
  fabric-pipeline-contract.json` pins `passioncode-ai/fabric` main `5bf15e5c`, and
  `fix-pf-06.01` checks the gate types and the example config against it with no Fabric
  checkout.
- **Continuity through Observatory (R11).** `stage_checkpoint.py` gains `handoff` and
  `accept`; `hooks/memory-nudge.sh` reminds once per returned gate that wrote no memory
  event.
- **Ledgers (R10).** The verification headers say *released*; this repository's merged
  branches are gone.

Guards: 433 → **438**; property checks 15 → **15**. The five new plants are files in
`test/negatives/` (449–453); every guard's plant was run on this tree, and the CI wall
clock per shard is in `docs/evidence/verification.md`.

## v1.92.0 — wave mode: the whole board, closed in its final form; the grill asks one batch

The operator's standard approach, decided on 2026-10-11 and codified here: when the request
is not one change but **the whole board** — every open item plus the new requests — gather
it all first, close every question the sources can close, ask what remains **once, as one
batch, at the end of planning**, lay the target state over the current logic on one canvas,
plan from the post-integration target, and cut the work into waves that each close in one
pass, with a verification, finishing, fixing and documentation pass after every wave. The
run takes the next wave without asking, says once when the board is empty, and leaves every
sign-in, consent, payment, message to a person and outward act to a human. The rule under
all of it: **build the system in its final form, never through intermediate states.**

- **`references/waves.md`, invoked as `/task-pipeline waves`** — a third mode beside `setup`
  and `checkup`, and a program mode of the existing stages, not a parallel cycle: stages 0–4
  once for the whole board, 5–8 per wave, 9–10 to close the release. Wave 0 is the survey
  (with `project-audit` as a read-only sidecar for whole-project scope) and **one
  machine-readable inventory**, every item by id with `id`, `source`, `status`, `area`,
  `node`, `wave`, `release`, verified against the code — stale rows closed with their
  receipt, duplicates clustered — and assigned to nodes and waves by a committed,
  deterministic script. The **canvas** extends the module map: as-is → to-be per module and
  contract, the integration seams, REQ → module → wave, and what the new version deletes.
  No wave builds a shape a later wave undoes; a stub only at a declared contract with its
  removal named. Wave 1 is the walking skeleton, and each wave names its exit criteria
  before it starts. The close pass after each wave certifies, re-measures `audit.md`'s
  exit, runs **one fix round** under the loop guard's caps, documents through the Doc Loop
  scoped to the wave, marks the canvas, re-reads the goal, and re-cuts what is left. A board
  bigger than one release becomes a program, carried on the canvas by node, never dropped.
  The name is not "dynamic": that word is `run.loop.mode: dynamic`'s.
- **The grill's default changed — a decision by the operator, 2026-10-11.** It was *one
  question per turn, never bundle*. It is now: close from the sources first, then ONE batch
  of the material unknowns, ordered by dependency, each with a recommended answer and what
  each answer changes; one question at a time only where answers depend on each other
  (then depth-first) or when the operator asks for it. The reason is the operator's time: a
  question asked alone costs a human round and a batch costs one, and
  `prioritisation.md` → *5. Where the human goes* already said so for the rest of the run.
  Mirrored in `grill.md`, `stages.md` (stages 0 and 2), `brainstorm.md`, the command, the
  Cursor rule, `HOW-IT-WORKS.md`, the README, `pipeline.example.json`, this repository's
  `pipeline.json`, and eval TRIG-01; TRIG-11 is the wave-mode trigger in Russian.
- **`continuity.md`: a block or an ambiguity stops its node, not the run.** The node is
  parked `needs-operator` with the question written into it, the run continues on what it
  does not block, and stops only when the whole frontier is blocked. An empty board is said
  once. A goal re-read that moves the queue is a committed `revisions` entry.
- **`planning.md`: a wave re-cut keeps the static-graph decision** — every move is a
  `revisions` entry plus a canvas edit, written before the next pass begins.
  **`decomposition.md`**: the whole board runs one wave at a time, and a wave may hold several
  bricks. **`build.md`**: "fix wave" is now "fix round", so *wave* means one thing.
  **`project-audit`**: its rows and sidecar are wave mode's wave-0 input.
- **The work graph carries the wave.** `graph.schema.json` gains `nodes[].wave` (an integer
  from 1) and the `wave` revision verb. `graph.py validate` refuses an edge from a later
  wave's node into an earlier wave's node; `graph.py next --wave N` prints that wave's
  frontier only, exiting `3` when the wave is done; `graph.py wave N-007 --to 3 --why …`
  moves a node, writes the revision, and refuses a move that breaks the order, a `done`
  node, or no reason. `test/graph_test.py` 158 → **166** cases.
- **The description names the mode** and paid for it: `'waves' / 'волнами' closes the whole
  board`, while the stage list reads *through gated stages: …* instead of *… with explicit
  gates*, `docs study` reads `docs`, and `docs/wiki sync` reads `docs/wiki`. 901 → 909 of
  1024 chars — inside the umbrella's 60-character reserve below the 970 working limit,
  which a longer description would have broken. The `SKILL.md` body is 4736 tokens
  (cl100k), one under where it was: the new sentence in *How to run* displaced a restated
  kernel clause and the compiler sentence's tail.

Guards: 430 → **433**. The three new negatives live in `test/plant_wave.py` (the workflow
sits near GitHub's 512 000-byte limit) and disarm the order check, the `--wave` filter and
the re-cut's revision in turn; each was watched turning `test/graph_test.py` red before the
step was written.

## v1.91.2 — v1.91.1's payload, released with its no-stamp declaration

`release.yml` refused the `v1.91.1` tag's own tree: the release carried no run stamp and was
not named in `## Releases that carry no stamp`. Nothing was published under it. This
release is the same payload with the declaration in `docs/evidence/retro.md`. What v1.91.1
ships is described in its section below.

## v1.91.1 — the gates read the current run only, and a broken python3 stops only releases

- **The release gate read every run in the ledger.** `.task-pipeline/run.md` is
  append-only, and a project that reuses it holds earlier runs above the current one.
  The gate took the FIRST `stage: … tests … verdict pass` in the whole file, so a
  previous release's pass admitted `git tag` while this run's tests were still PENDING
  (reported 2026-10-11 from a live ledger: the 0.2.0 pass would have released 0.4.0).
  Both gates now read only what follows the last `Run:` header — the line
  `templates/run.md` writes once per run; a ledger with no header is one run.
- **The build gate had the same leak.** A previous run that had entered dev silenced
  the ask for a new run still in planning. Same scoping, same fixture shape.
- **A failed python3 no longer blocks every command.** With the disk full, python3
  could not start, and the gate refused `ls` in any project with a run in flight. A
  shell pre-filter now lets a command through when it carries none of
  `tag`/`push`/`release`/`publish`; anything that could release still fails closed.

Four fixtures in `test/release_gate_test.py`, each watched failing before its fix.

## v1.91.0 — the description says «баг», and a lightweight tag is refused before release

v1.90.0 added `bug` to the description so "fix this bug" routes here by name. The Russian
word stayed out, so «почини баг в оплате» reached the pipeline only through the umbrella's
prompt hook, never through the skill's own description. «баг» now stands beside «фикс».
This is the one-word change of the unmerged PR #102, redone on current `main` because that
branch carried a version that v1.90.1 has since taken. To pay for it, the trigger quoted as
'full cycle, the full cycle' is now 'the full cycle': the umbrella routes on that phrase,
and the shorter one is inside it. 908 → 901 of 1024 chars, 69 under the 970 working
limit, where the umbrella counts a skill within 60 of that limit as crowding it.

- **`release.yml` refuses a lightweight tag.** `git describe` and `git submodule status`
  see annotated tags only. On 2026-10-09 four family members were cut with lightweight
  tags, and the umbrella read each one as its previous release. A step right after the
  tag checkout now runs `git cat-file -t` on the tag and stops with a remedy unless it is
  a tag object. Nothing has been published by the time it runs. It is the same step the
  umbrella's own `release.yml` has run since its B-93.
- **`test/project_audit_test.py` closes what it opens.** Four reads left their file handle
  to the garbage collector, and `python3 -W always` printed a `ResourceWarning` for each.
  They now read inside `with`, and the same run prints none.

Guards: 430 → **430**. The validator is unchanged. The new release step is a workflow
check, and a lightweight tag planted in a scratch repository was watched failing it.

## v1.90.2 — release evidence survives squash integration

The host-portability payload from v1.90.1 is unchanged. Its release stopped at the
documentation gate because source-branch test receipts were written as local
ancestor citations, while squash integration preserves their files but not their
ancestry. Those historical receipts now link to their immutable GitHub commits.
The published v1.90.1 tag stays unchanged; this patch carries the corrected evidence.

## v1.90.1 — independent skill payloads on every host

Project audit now carries its own offline method instead of requiring a sibling
skill's files. Certification includes the four portable verifier procedures with
body parity against plugin agents. Hook guidance names the shipped adapter and
requires observed adapter operation; other hosts retain explicit manual gate execution.

## v1.90.0 — Code Connect is kept, and token names are measured against the file

The build stage already said a component with a Code Connect mapping is used, never
rewritten. Nothing said the mapping had to stay true. A mapping that still names a
component's old props hands the next agent a snippet that does not compile, and the agent
reimplements the component, which is the fork the rule exists to prevent. Token names had
the same gap: rule 4 made `get_variable_defs` the canon, and no check compared it with the
code. A variable that is `color/primary` in the file and `--brand-primary` in CSS split in
two without anything noticing. The scope comes from a 2026-10-08 reading of Figma's own
guidance ([Code Connect integration][fcc-cl], [Figma MCP use cases][fuc-cl], both accessed
2026-10-08).

Guards: 430 → **430**. The new check is a verb of a shipped script with a suite of its
own, and the validator is unchanged.

- **`references/build.md` → *Code Connect, kept*.** A component whose API changes updates
  its Code Connect mapping in the same change, quoting Figma's own line. A core component
  the file draws and nothing maps gets an **offer** to map it with `/figma-code-connect`,
  Figma's public plugin skill. Mapping publishes to the file, so it runs only on a go. The
  rule against rewriting a mapped component stands unchanged. Figma's measured benefit is
  quoted as **Figma's unaudited number**: a vendor's eval of its own feature, not
  reproduced here.
- **`visual_gate.py tokens --figma <variables.json> --css <tokens.css>`, the token drift
  probe.** It reads the `get_variable_defs` map, the REST export (`meta.variables`) or a
  `variables` list, and the custom properties the pack's token file declares (comments
  stripped, `var()` uses not counted). It names each variable with no property, each
  property with no variable, each variable whose WEB code syntax is not the property the
  file declares, and two variables that land on one property. Exit `0` PASS · `1` FAIL ·
  `2` unreadable · `3` NOT_RUN. No export, or an export holding no variables, is NOT_RUN
  and never PASS. A nested token tree is refused as unreadable, so the check never
  compares the code with group names.
- **Wired in** to `references/browser.md` → *The visual half* (the deterministic floor),
  `references/stages.md` stage 5 (after a task that touches tokens, beside the project
  linter) and stage 6 (over the whole token file, inside the contact-sheet check). It is
  also a row in `companion-skills.md` → *Visual lanes* for `figma-code-connect`.
- **Routing words.** The description now carries `bug` as its own word next to `fix`, so
  "fix this bug" is claimed by name and not through `bug hunt`. 903 → 908 of 1024 chars,
  inside the 970 working limit. The body is unchanged at 4748/4750 tokens.
- **Tests:** `test/visual_gate_test.py` 24 → **40** cases. The 16 new ones are planted
  defects, and all 16 were watched failing before `tokens` existed. A sweep of 15
  mutations of the new code was run, and every mutation was killed.

[fcc-cl]: https://developers.figma.com/docs/figma-mcp-server/code-connect-integration/
[fuc-cl]: https://www.figma.com/resource-library/figma-mcp-use-cases/

## v1.89.1 — v1.89.0's payload, released with its no-stamp declaration

`v1.89.0` was refused by its own release check: the release carried no run stamp and was not
named in `## Releases that carry no stamp`. Nothing was published under it. This release is the
same payload with the declaration in `docs/evidence/retro.md`, the tenth such instance. What
v1.89.0 ships is described in its section below.

Guards: 430 → **430** — a declaration and a version bump; no check changes.

## v1.89.0 — the visual layer is checked by its trace, and a fourth reading opens the picture

Until now the stage-3 VISUAL track passed on the fact that it ran, the look at stages 5–6
read the accessibility tree and never the pixels, and none of the three verifiers opened a
picture. A landing could pass every gate while nobody compared what shipped with what was
designed. This release adds the visual half, gated by a class the brief now records
(`DEC-0006`).

Guards: 430 → **430** — the new checks are suites of their own and the validator is unchanged.

- **Stage 0 records `surface_class: flagship | product | internal | ad`** for every
  user-facing task (`references/stages.md` → *The surface class*, the grill's UI branch,
  `templates/brief.md`). The class selects the gate profile for stages 3, 6 and 10.
- **Stage 3 reads the director record's fields, not the fact the track ran.**
  `scripts/visual_gate.py record <file> --class <c>` checks the headings each class owes
  (the full set on `flagship`; Brief, Mode, References, Markers, Open on `product`) and runs
  sheleg-design's `--check-record` where it is installed and new enough. Where it is not,
  the validator reads NOT_RUN beside the verdict, never PASS. `Mode: declined` with a reason
  is the refusal, and it passes (`references/spec.md`).
- **Figma: one file per surface (App, Web, ASO), not one for every frame.**
  `visual_gate.py filekeys` checks every `screens.md` frame link's key against the recorded
  set (`grill.md`, `stages.md`, `audit.md`'s `→F` seam).
- **The visual half of the look** (`references/browser.md` → *The visual half*). Checks
  run cheapest first: the project linter (`visual_gate.py lint`, NOT_RUN exit 3 where
  absent), regression against the baseline, then the state × axes matrix (pairwise plus
  the mandatory pairs dark × large text and RTL × narrow). Each frame carries its capture
  record and a diff against its Figma frame or baseline. A judge reads the rubric. J items
  stay NOT_ASSESSED until a labelled set calibrates the judge, and no judge overrides a G
  FAIL. It is a gate on `flagship`, `product` and `ad`, and recommended on `internal`.
  Re-render budget: one, two at most, then `unresolved` to the person. Only external,
  specific feedback starts a round (`loop-guard.md` → *The re-render loop*).
- **The contact sheet is `templates/browser-claims.json`, extended rather than replaced**
  — row fields `axes`, `capture`, `figma_frame`, `baseline`, `diff`, `rubric[]`; file
  fields `surface`, `revision`, `review_rounds`, `approved_by`, `approved_at`.
  `visual_gate.py sheet` validates it and exits 0 · 1 · 2 · 3. The browser-claims rules now
  live in that shipped script, so a host can run them. `test/browser_claims_test.py`
  imports them under the old names.
- **`agents/verifier-visual.md` — the fourth blind reading.** `graph.py certify` requires
  a `visual` report on a node whose new `surface_class` is `flagship` or `product`, and
  accepts one on any other node. `graph.schema.json` gains the field and the tier
  (`references/certification.md` → *The fourth reading*).
- **Acceptance walks visual intent ↔ the approved contact sheet** (`audit.md`'s `V→R`
  seam). The run ledger gains a `review:` line. `stage_checkpoint.py` carries it into the
  checkpoint of the stage it names, so the passes a surface took are measured.
- **Visual lanes in `companion-skills.md`.** These are tools, never entry points:
  `break-ui`, `review-animations` / `improve-animations`, `mobile-native`, `animate-expo`,
  `webapp-testing` / `chrome-devtools`, `accessibility-review` / `a11y-debugging`, and the
  platform audits.
- **Tests:** `test/visual_gate_test.py` (24 cases); `test/browser_claims_test.py` (35
  cases, 27 of them new contact-sheet plants); six `graph_test.py` cases for the visual tier and
  the class; one `stage_checkpoint_test.py` case; and a `certify_mutations.py` mutation for
  the visual requirement. A hand mutation pass over `visual_gate.py` disabled each of 34
  rules in turn, and a fixture failed for every one. CI now also runs the three suites
  `npm test` already ran.

## v1.88.1 — v1.88.0's payload, released with its no-stamp declaration

The same payload as `v1.88.0`: the stage-boundary checkpoint writer, `scripts/stage_checkpoint.py`
(PB-137 N-024). `release.yml` refused the `v1.88.0` tag's tree because that version was named
nowhere in `docs/evidence/retro.md` → *Releases that carry no stamp*. Nothing published under
it. This release names both versions there first, and its tag was cut locally before
`npm run test:all` ran against its tree (`R-010`).

## v1.88.0 — a stage boundary leaves a checkpoint the next executor can continue from

The run ledger survives a compaction. It does not survive a quota that ran out on another
account, or a run continued by a different agent. When the host has Project Observatory's
memory tools (`observatory_checkpoint_write`, or `memory.checkpoint.write` under
memory/0.1), every gate that returns now also writes a workflow checkpoint. Without the
tools, nothing changes except one ledger line. This is PB-137 N-024 of the agent-memory
program.

- **`scripts/stage_checkpoint.py`** ships in the bundle and needs only the standard library.
  It never talks to Observatory itself: `emit` builds the tool's arguments from the ledger,
  and `record` keeps the answer.
  - `emit` takes the run's topic as the goal, the verdicts as `done`, and the next stage
    (named from `pipeline.example.json`) as `open`. Operator constraints and key *names*
    are given once and carried to every later boundary.
  - The idempotency key comes from the exact `stage:` line, so a retry replays and a stage
    that runs again is a new checkpoint.
  - `record` keeps `workflowId` and `leaseId` in `.task-pipeline/memory.json` (0600,
    git-ignored). On a `LeaseLost` refusal it drops the token, so a stale writer stops
    after one refusal.
  - `record --unavailable` appends one `event: memory — unavailable` line and exits 0.
- **`references/continuity.md` → Part 3** says when and how to write the checkpoint, and
  what it is not: a second ledger, or the narrative.
- **`event:` gains the `memory` kind** in `templates/run.md` and `references/progress.md`,
  written by the script rather than the hook.
- **`test/stage_checkpoint_test.py`** (39 cases), run by `npm test` and `test:all`:
  - a boundary built from the ledger;
  - retry versus repeat;
  - continuation across boundaries, with the token absent from every output;
  - provider loss;
  - a stale writer and its successor;
  - credentials by name only;
  - a failed gate stays open and acceptance closes;
  - no ledger.
- **A live receipt against the Observatory engine** (main after PR #159, 7 of 7):
  - the first write starts a workflow;
  - a retry replays;
  - `memory.checkpoint.write` continues it, with the constraints carried;
  - after a handoff the old writer is refused `LeaseLost` and drops its token;
  - no token reaches the ledger.

  It also found the one defect fixed before release: constraints were lost after the
  first boundary.

## v1.87.1 — the SessionEnd timeout no host gave

Codex 0.157 prints `clamping SessionEnd hook timeout to 3s in …/task-pipeline/…/hooks.json`
at every session start. `hooks.json` declared 10 s for `run-lifecycle.sh`; Codex clamps a
SessionEnd handler to 3 s, and Claude Code sizes its SessionEnd wait from the largest
handler timeout. The script already fitted: it appends one line, and its own header states
the 1.5-second budget. So the number was the only defect, and a warning on every Codex
start the only cost.

Guards: 429 → **430**.

- **`hooks/hooks.json` declares `timeout: 3`** for SessionEnd. `test/validate.py` now reads
  the plugin's OWN hooks file, which it never checked before (only the template), and holds
  it and `templates/hooks.example.json` to a 3 s SessionEnd cap. The new negative step
  plants the shipped 10 through `test/plant_sessionend_timeout.py`, which asserts that the
  plant landed.
- **`validate.yml` gets room again, 512 419 → 506 050 bytes.** The new step on its own
  pushed the workflow past GitHub's 512 000-byte limit, where it stays `active` and never
  runs. The largest inline plant (*a release MENTIONED but not declared*, 7.9 kB) moved
  verbatim into `test/plant_gap_mention.py`, with the same exit-9 skip. It is watched
  rejecting its planted defect through `test/negatives.py -k MENTIONED`.
- **The dormancy guard reads the script a step calls.** Moving that plant took its `SKIP:`
  branch out of the step text, and `anchors.py` read only the step. So it stopped calling
  the step skip-capable, and deleting its `# dormant-when:` passed. `test:all` caught this
  through *a plant that can decline to run and never says when*. `Step.skip_capable` now
  also follows `python3 test/plant_*.py` into the file. A new `anchors_test.py` case is red
  without the fix.

## v1.87.0 — stage 4 stops handing over a plan the next agent cannot execute

The operator's finding, 2026-09-13: **agents change between sessions, and whatever a
task does not say, the next one re-derives or gets wrong.** The doctrine for this was
already here — the cold reader's eight questions, the leaf compiler, executor-sized
tasks and their context budgets — and none of it was mechanical. Nothing read the plan
and refused it. A task whose context lived in the planning conversation reached an
executor and failed there, four stages after it was written.

Guards: 429 → **429**. The gate ships its own eleven-case `--self-test` plus
`test/audit_regressions/fix-hk-20.py`, not a workflow step: `validate.yml` sits 59
bytes under GitHub's ceiling (#91).

- **`scripts/plan_audit.py`** — stage 4's gate, reading the plan the way somebody who
  was not there will read it. Four questions no other gate asks: does every live node
  carry a packet a **cold reader** can execute; do two nodes the graph leaves
  **unordered** name one edit target (the parallel-safety rule reads the groups the
  planner declared — this reads the graph, and two nodes in different groups race just
  as hard); what does each node **unblock**, transitively, so priority is computed
  rather than declared; and does a recorded per-stage **model map** name stages this
  pipeline has. A `done`/`parked`/`waived` node needs no packet; a packet attached to
  no node is reported, never guessed at. It imports the eight questions from
  `context_packets.py` rather than restating them — one home for the contract, or the
  gate drifts from the compiler that fills it.
- **`references/planning.md` → *Plan audit*** states the four questions, what the gate
  deliberately does NOT judge (a packet can answer all eight wrongly and pass), and
  where its four numbers go in `## Self-review`. `references/stages.md`'s stage-4 GATE
  and the SKILL.md stage row both name the script.
- **`references/model-tiering.md` → *The plan-then-execute profile*** — the top
  reasoning tier for stages 0–4 and 10, the strongest working tier for 5–9, with the
  basis written down: stages 0–4 produce judgment the later stages consume, and a weak
  plan is not recovered by a strong build. It changes nothing about the rule it sits
  under — still an override the operator states and the brief records, and task size
  still switches nothing.

## v1.86.3 — the release declares the stamp it does not carry, eighth time

`v1.86.2` was tagged and refused by its own release workflow: `npm run test:all` against
the tag's tree found the version named nowhere in `retro.md`'s `## Releases that carry no
stamp`. Nothing published under it — the tag exists, the release does not, npm never
served it. The tree had passed `npm test` locally and CI's `validate` job; the release
runs `test:all`, and `R-010` says to run exactly that against the tree you are about to
tag. Read that evening, skipped that evening.

The v1.86.2 payload is unchanged. This release adds the declaration for both versions.

## v1.86.2 — the filter this skill exported filtered nothing

Claude Code 2.1.270 started printing `hooks.json: unknown key "if" … ignored` at session
start for a sibling plugin. The same shape has been in this skill's one shipped template
since 2026-08-03, and every project that copied it into `.claude/settings.json` got a
documentation gate that ran on **every** Bash call — a red gate refused `ls`, not commits.

Guards: 429 → **429**, property checks 15 → **15** — the regression for this release is
`test/audit_regressions/fix-hk-02.py`, run by `npm test`, and NOT a workflow step:
`validate.yml` sits at 511,941 of GitHub's 512,000 bytes (#91), and a 59-byte headroom holds
no step. It plants the old shape into a copy and requires the validator to refuse it by name.

- **`"if": "Bash(git commit *)"` sat beside `matcher`, and a matcher group is only
  `matcher` + `hooks`.** Read out of the 2.1.270 binary's schema: `if` exists on a command
  handler only. Moved there in `templates/hooks.example.json`; the group's `_note` moved to
  a top-level `_filter_note` for the same reason, since the block is copied verbatim into a
  settings file.
- **`references/hooks.md` said "beside `matcher`" and now says "inside the handler,
  beside `type` and `command`"** — the worked example too; the evidence-docs mirror was
  regenerated with `fix-ed-01.01.py --sync`. The dated 2026-08-03 documentation-track plan
  keeps its wording.
- **A new validator check refuses any key the hook schema does not know** at either level
  and requires exactly one handler-level `Bash(git commit *)`; `fix-hk-02.py` plants the
  pre-v1.86.2 shape back and watches the check fire. `claude plugin validate
  --strict` passes the defective file, so a repo gate is the only place this fails before a
  session start.

## v1.86.1 — the release declares the stamp it does not carry

`v1.86.0` was tagged and refused: the run-stamp gate reads the tag's own tree, a
branch push cannot see a tag that does not exist yet, and the declaration was not
in the tree when the tag was cut. Nothing published under it — the tag exists,
the release does not, npm never served it.

This is the seventh instance of a mechanism this repository's `retro.md` names
six times, and `R-010` already held the rule: run the suite the RELEASE runs,
against the tree you are about to tag. The lesson was written and read past,
which is what its own retirement condition — "it becomes a mechanical pre-push
hook" — exists to end.

The v1.86.0 payload is unchanged. This release adds the declaration.

## v1.86.0 — the audit closes, and three guards stop passing on a wording

Sherlock external-v3 (37 findings) plus the context-ready handoff (PR #85),
each finding carrying its own executable regression.

Guards: 429 → **429**, property checks 15 → **15** — no guard was added or
removed. Three plants were REPOINTED to follow their subjects to the wording
those subjects had moved to, and the conditionals check became a script when
the workflow hit GitHub's size limit. A repointed plant is the same guard
proving the same thing about a sentence that moved.

- **A guard keyed to a wording had silently stopped running.** The retrospective
  gained rule CLASSES — a cold rule is marked review-needed rather than deleted,
  and the trigger reads *five exposure opportunities* instead of *five run
  stamps*. The check requiring the condition to name BOTH units was keyed to the
  old words, so its corpus predicate matched nothing, every surface dropped out
  of scope, and it passed everything. Found only because a NEGATIVE SELF-TEST
  refused to plant. The discovery predicate and the assertion are now built from
  one pattern, and the failure message no longer names a unit — naming one is
  what tied it to a wording.
- **A property check pinned a count.**  went red when the graph
  schema gained a fourth conditional, all four correctly behind a . It
  compares the refs against the entries now, so inlining one still fails at any
  number of rules.
- Explaining that fix inline pushed  past
  GitHub's 512,000-byte limit — above which the workflow stays `active`, creates
  no runs, and `gh pr checks` says "no checks reported". The size guard names its
  own remedy, and taking it moved the check into `test/property_graph_conditionals.py`.
- The doctrine map moved to `references/doctrine-map.md` when the body breached
  the 5000-token budget; the reachability walker is transitive, so every
  reference it names is still reachable. `evidence-docs/references/GENERATED.md`
  — the note saying those copies are generated — was reachable from nothing, so
  the agent most likely to edit a copy never read it.

## v1.85.2 — the two-merge protocol, followed this time

**v1.85.1 is a burned tag** — the third of this wave's choreography lessons, and
this member's own: the release gate on the tag's tree demands a run stamp inside
the tag's range, the branch run cannot see a tag that does not exist yet, and the
stamp was never written. Nothing shipped; npm never saw 1.85.1. This version is
the same change released by the protocol B-134 wrote down: the payload merges
first, the stamp merges second citing the payload's merge commit, and the tag
lands on the stamp.

Guards: 429 → **429** — nothing but version surfaces, this record, and the
stamp's own choreography move in this release.

## v1.85.1 — five surfaces a reader trusts, each disagreeing with the tree it ships from

The family audit of 2026-09-06 (wave `AUDIT-WAVE-0906`) read every member's shipped
surfaces at once, and five of this member's disagreed with what the tree holds. No
behaviour changed in this release; what changed is what a reader — a person on the
marketplace page, or a resolver following a path — is told.

- **The marketplace entry taught the old gate vocabulary.** `plugin.json` says *typed
  auto/judgment/manual gates*; `.claude-plugin/marketplace.json` said *typed
  auto/manual*. The `judgment` type has been in the schema since v1.73.0 and the
  v1.80.0 sweep put it on seven surfaces — the marketplace blurb was not one of them,
  because the cross-surface guard reads the schema and `SKILL.md`, never the
  marketplace entry. The two descriptions are byte-equal now, compared rather than
  eyeballed: `json.load` both, `==` → `True` (the sole difference was 9 bytes at
  character 298, the string `judgment/`).
- **Two in-directory references in `project-audit`'s `SKILL.md` resolved only in the
  sibling skill.** Its §6 named `references/backlog.md` and
  `references/prioritisation.md` bare — directories the flagship skill carries and
  `project-audit` does not — while the routing table at the top of the same file
  already used the `../task-pipeline/references/…` form. Both now use that form, as
  links that resolve from the file that carries them.
- **`certification.md` pointed at a file no install of this plugin can resolve.**
  `references/statistics.md` lives in `agent-stack`'s `agent-evals` skill, another
  member entirely; the sentence carried it as a bare path beside the owner's name. It
  is a named-owner prose pointer now, with no bare in-repo path left to resolve.
- **Front matter inside the pack moves together.** `evidence-docs` carried neither
  `license:` nor `compatibility:`; `project-audit` carried no `license:`. Both now
  carry the flagship's keys — `license: MIT`, and a compatibility line true of each
  skill rather than copied: `evidence-docs` ships no scripts, and its line says so.
- **The `quick` opt-out is retired; the canon refusal replaces it.** *"quick fix"*
  carries the trigger `fix` and the opt-out `quick` in one natural breath, and the
  board already records the escape being used on work that should not have taken it
  (`B-095`). The description now names *'no pipeline' / 'без пайплайна'* — the refusal
  wording the operator's routing doctrine states — and the opt-out guard in
  `test/validate.py` demands exactly that pair, so a description that drops either
  valve fails. No recorded decision protects the old token: the only decision-bearing
  surfaces that name it are `B-095`, which argues against it, and dated records, which
  are not rewritten. No advertised trigger phrase was removed. Measured with
  make-skill's auditor before and after: description 897 → 903 of 1024, inside the
  970-character working limit, all sixteen description checks green both times.

The dated spec `docs/evidence/specs/2026-08-10-routing-taxonomy.md` still quotes the
old opt-out pair, deliberately: it records what was true at its commit, and this
repository has already decided that dated records are counted, not rewritten.

Guards: 429 → **429** — no planted-defect step added or removed; one existing guard's
needle moved with the surface it reads (`quick` → `no pipeline`). And the gate earned
its keep on this very release: its first run refused three restated figures this entry's
own change had gone stale — the board's description budget (897 → 903), its headroom
(127 → 121 spare), and the README's conformance figure (899 → 905) — each rewritten to
the value the owning check computes, so the next drift fails the same way this one did.

## v1.85.0 — a release stamp names the tag, and the amend rule's sibling one level up

`B-124`, filed by the umbrella's coordinator after watching the same class three times:
`v1.79.1` twice and `v1.80.0`. It recurred again on 2026-09-05 in the umbrella
repository and **burned two tags** in one afternoon, which is what turns it from a
memory gap into a mechanism gap — this repository's retro had recorded the lesson twice
already.

**Each step is right on its own**, which is why the amend rule did not cover it: the
stamp is written on the PR branch → it cites that branch's HEAD → `main` is
**rebase-merge-only** by ruleset → the rebase mints new SHAs → the object the stamp names
dies with the branch. Two correct refusals follow, and both cost a full CI round measured
at 57–97 minutes here:

1. the unstamped-release guard reads the tag's own commit range and finds no stamp that
   resolves;
2. the documentation gate resolves every backticked SHA against a **fresh clone**, where
   the branch commit never existed.

**A SHA the author can know before the merge is precisely the SHA the merge destroys**,
so the rule cannot be *write a better SHA*. `references/retrospective.md` now carries the
two shapes that survive — cite the release **tag**, or write the stamp **after** the
merge naming the merge commit, which is the default because the amend rule already
requires the SHA to exist before a file names it — and the step that ends the class: cut
the tag locally, run `npm run test:all` against **its** tree, and push only if that is
green. A tag cannot be repaired; deleting or re-pointing one is refused by repository
rule, correctly, because a tag is a promise about a tree.

`test/validate.py` asserts the section names all five load-bearing strings, so the rule
cannot rot into an intention the next author reads past — which is how it recurred.

Guards: 424 → **429** — one plant per named string, each removing **every** occurrence
inside the section.

### And adding those five plants broke CI silently

Not a side note — the mechanism this repository's whole assurance story rests on has a
budget, and this release spent the last of it.

The five plants, written inline, took `.github/workflows/validate.yml` from **508 189 to
518 928 bytes**, and GitHub **stopped creating runs entirely**. The workflow still
reported `active` through the API, `head_sha` had zero runs, and `gh pr checks` printed
*no checks reported* — which reads like a queue delay, not a refusal. The PR sat with no
CI and nothing said why.

**Bracketed by measurement rather than by the documentation alone:**

| workflow size | runs created |
|---|---|
| 508 189 bytes | yes |
| **518 928 bytes** | **none** |
| 511 096 bytes, after the plants were factored into a script | yes |

GitHub's documented ceiling is 512 KB and it falls inside that bracket, which is why the
hard number in the guard is the documented one rather than a guess dressed as a
measurement. The guard has **two bands**: it fails past 512 000, and it *prints* the
remaining room past 505 000 — because a ceiling you only learn about by crossing it is
the defect, not the ceiling.

It prints **904 bytes remaining** today.

**The rule that bought the room:** a plant's body belongs in `test/plant_*.py`, called
with an argument. Five inline copies cost 10 739 bytes; one script and five four-line
steps cost 2 907.

**My own measurement was wrong first.** I sized the file with `len(s)` — characters — and
read 509 350 for a file of 511 096 bytes, because the workflow carries Cyrillic. The
guard uses `os.path.getsize`.

**The check's first draft was itself the defect it guards against.** It searched the whole
file, and `git merge-base --is-ancestor` already appears under *Every lesson carries its
commit* — so the plant that removed the command from the new rule **passed**, and the
check was resting on a different section's sentence. Scoped to the section now, with all
five needles watched refusing their plant. Two of those plants had to be rewritten to
remove **every** occurrence: a plant that leaves a second copy behind proves the check is
inert when it is not.

## v1.84.1 — the conformance sentence is computed, and two of its five figures were wrong

**A sentence of five measured figures, and nothing derived any of them.** The README's
*Held to Anthropic's own Skill authoring guidance* paragraph states `name` length,
`description` length, `SKILL.md` lines, the reference count and the bundle size. Measured
2026-09-05:

| stated | measured |
|---|---|
| `name` 13/64 | 13 ✓ |
| `description` inside 1024 | 899 ✓ |
| `SKILL.md` **334**/500 lines | **262** |
| all **38** references | 38 ✓ |
| **436 KB** against 30 MB | **1128 KB** |

**The line figure was wrong when it was written.** At commit `297a0cb`, which added the
sentence, the file was **339** lines — not 334. It was never a measurement, and a reader
had no way to tell which of the five to trust.

**The size figure changed SHAPE rather than value, and that is the decision worth
recording.** It moved on four of the eight commits before this one — 950 → 970 → 980 →
1128 KB — so an exact figure in prose goes stale by construction, and a check over it
would fire on nearly every edit. *A check that fires constantly is one somebody turns
off.* It is a bound now — **far under the 30 MB ceiling** — which stays true across three
orders of magnitude and still says what the sentence exists to say.

The other four are derived and compared on every run. The parser **asserts it found all
four**: a sentence reworded past it fails here saying so rather than passing quietly,
which is the shape that has twice made a healthy guard in this family report itself
broken. Line count is `splitlines()`, stated in the failure message because `wc -l` over
a file without a trailing newline gives a different number.

Both directions watched failing, each plant asserting it landed first: a wrong figure
gives *states lines = 999 and the tree gives 262*; deleting the reference clause gives
*no longer states references in a shape this check can read*.

Guards: 424 → **424** — the new check is an ordinary step, not a planted-defect guard.

## v1.84.0 — fifteen filed findings, and the two rules they mostly refine

Every one of the fifteen `ssheleg/sshlg-skills` issues this repository owned, closed in one
release because they are one subject: **what a check is allowed to conclude.**

**Ten new rules in `references/learned.md` (22 → 32), and two existing ones strengthened
rather than duplicated** — the distinction matters, because a table that grows a row for
every refinement stops being readable at exactly the point it starts being complete.

- rule **4** (probe the detector) now demands the plant assert it **changed the file**, and
  that the expected verdict be stated before the run — a green suite and an unlanded plant
  are the same output (`#94`);
- rule **8** (compute, never restate) now demands the matched items be printed classified
  beside the count — *eighteen lines containing these three digits* and *eighteen throttle
  events* are different claims, and only one was true (`#79`).

The ten new ones, each carrying the incident it came from: a commit reference is a
prediction until the object resolves (`#80`); a guard outliving the name it guards goes
vacuous rather than red (`#81`); an item leaving a ranked list is not evidence about that
item (`#87`); a model too small to reproduce cannot certify (`#89`); a sweep states its
denominator before it starts (`#90`); guard capability, not incompleteness (`#91`); a
census over a localised corpus reports per locale (`#92`); a gate scoped by exclusion
judges every newcomer silently (`#93`); a gate needs a third verdict — *could not measure*
(`#95`); a test whose assertion is implied by compilation is not a test (`#97`).

**Three sub-canons in `evidence-docs`**, placed under the canons they refine rather than as
an eleventh: **1a** a token that looks like evidence is not evidence until resolved; **2a**
a number out of the shell is not a measurement until you look at what matched; **5a** a
model too small to reproduce the defect is too small to prove the fix.

**`prioritisation.md`** gains the half the existing rule was silent about (`#82`): the
finder still may not rank by effort, the **fixer** weighs cost against *measured* harm, a
zero-harm row is priced latent rather than deleted, and where the path is irreversible cost
loses.

**`retrospective.md`** gains two (`#85`, `#88`): what the prune does when it **cannot**
run — an undefined case is where the spread between a careful run and a careless one lives
— and that a fix to one call site closes a call site, not a class, with the sibling census
taken by behaviour rather than from a list of names.

**The high-water mark is derived now**, not typed: the validator caught `Numbers issued so
far: 22` against a table reaching 32, which is the same defect these rules are about.

Guards: 424 → **424** — doctrine, no mechanism.

## v1.83.1 — the tag that could not be moved, and why that is right

**No change to the skill.** `v1.83.0`'s tree carried a run stamp with `—` where its
commit belongs, so the release gate refused it on the tag's own tree — correctly, and in
the only place that can see it, because `validate.yml` ignores tag pushes.

The stamp names `48544ac` now. **The tag was not moved**: a repository rule refuses to
delete or re-point one, and that rule is right. A tag is a promise about a tree, the tree
at `v1.83.0` genuinely lacked the stamp, and quietly re-cutting the same version over a
different tree would make every future reader of that tag wrong about what it contained.
So the repair is a version, not a rewrite.

This is `ssheleg/sshlg-skills#80` met from the inside on the run that closed its
neighbours: **a commit reference is written after the commit exists.** The record ships
in a following commit rather than claiming a sha that did not exist when it was written.

Guards: 424 → **424** — no mechanism changed.

## v1.83.0 — an audit report is asked for, and four findings that had already cost something

`project-audit`, closing `ssheleg/sshlg-skills#77`, `#78`, `#83`, `#84`.

**A report is written when somebody wants a report.** The run wrote
`docs/audit/<date>-audit.html` and opened it every time; it now writes the page only
with **`--report`** (`--no-open` beside it to write without opening). The split is not
symmetry: the **sidecar stays unconditional**, because `carry_forward` reads the previous
one and skipping it would silently turn every future run into a first run. The page is
different — a report outlives the conversation, and one nobody asked for is untracked
HTML under `docs/`, one `git add -A` from the product's history.

**`#83` — the telemetry probe read manifests and asserted about the product.** A project
with a working home-grown error channel and no SDK dependency was reported as *"no error
reporting found"*. The evidence is ordered and cheapest-first now, stopping at the first
hit: a manifest dependency, a module named for the capability, a table or migration named
for it, a mention in a documentation entry point. **And the KIND of evidence decides the
verdict** — code or schema is `clean` with the channel named; a document alone is
`blind`, because it establishes neither that the channel works nor that it is absent.
The remedy sentence survives, which was the valuable half.

**`#77` — a finding carries its consequence, or it is a hypothesis.** One audit had
**eight consecutive rows** rewritten by measuring against production, two of which would
have destroyed inventory if remedied as written, because both read an absence of sales as
an absence of demand. A row now states how often the mechanism fires, or that it never
has — in which case it is priced as **latent** and the remedy weighed against zero — or
that the measurement is impossible, which is a `blind` on the consequence and not a
finding.

**`#78` — already decided is not a finding, and not nothing either.** Five of eight rows
in one run reported decisions the project had already made, in the project's own words,
because the decision sits a few lines from the cited code. The call site is read before a
row is written, every row states which of three it is (undecided / decided here / decided
elsewhere and not propagated), and where it is the third the remedy is **a mechanical
check rather than an edit** — a written rule nobody verifies reaches exactly as far as
the place it was written.

**`#84` — an ordered preflight before any datastore read.** Resolve the store from the
platform's own attachment rather than from a script or a document; prove liveness with a
freshest-write aggregate and put that timestamp beside every figure it underwrites; name
every attached store with its freshness; and treat the repository's connect helper as
evidence about the repository, which is a finding of its own when the two disagree.

Guards: 424 → **424** — this release adds no planted-defect guard. The three new checks
live in `test/project_audit_test.py`, which `validate.yml` runs as an ordinary step
rather than as one of its 429 `Negative self-test` steps, and the floor
(`negatives.MIN_EXPECTED`) is unchanged. The new checks were still each watched failing
against the un-fixed code, which is the property the count exists to protect and not the
count itself.

**One defect of my own, caught before it shipped:** the widened probe's first draft
guarded with `hasattr(ctx, "excluded")` against a method that does not exist, producing a
filter that was permanently false and silently did nothing. It reads `ctx.out_rel`, which
is the real field.

## v1.82.4 — the plant the harness could not see

`v1.82.3` is a dead tag, and its cause is the **fourth distinct one**. Its stamp was
correct and in the right order: the payload merged as `9e2ab3e`, the stamp cited it and
landed as `e4e0eb4`, the tag was cut there, and the gate had accepted that tree.

What failed was a negative self-test added in the same programme. `test/negatives.py`
locates a plant's scratch directory by searching its script for a literal
`cp -R . <dir>`, then diffs that copy against the repository to tell a real defect from a
no-op. The duplicate-id plant copied **one file** and mutated the live tree, restoring it
afterwards — correct as a workflow step, invisible to the harness. With no scratch
directory it could not confirm the plant had landed, and reported the guard as one that
**did not fire**. Correctly, by its own rule.

The plant now follows the convention every other one uses: copy the tree, mutate the
copy, run the validator from the copy, leave it mutated. Verified with the harness itself
before shipping — `PASS: a board id naming two rows must fail`, the step that had never
been run locally across four attempts.

**`npm test` cannot see this**, because `negatives.py` is a CI step and not part of the
suite. Four dead tags, four different mechanisms — a stamp in the wrong shape, a tag cut
before the stamp existed twice, and now a plant the harness cannot verify — and one
shared shape behind all of them: a green local gate that does not cover what the release
runs. `B-134` carries it, and now asks for a preflight that runs the plant harness too.

Guards: 424 → **424** — the plant is repaired, not added.

**Landed 2026-09-02, and the release-gap check refused this tree first.** The repair above
was green on every branch check and still declared no stamp for the release it was
creating — a fifth instance of the same shape, caught because the tag was cut locally and
`npm run test:all` was run against the tag's own tree before anything was pushed. The
preflight `B-134` asks for is therefore not a new check: it is `test:all` on that tree,
which is the only tree where four of the five failures can be seen at all. `npm test` runs
three of its thirteen.

## v1.82.3 — the release protocol is two merges, and their order is written down now

**`v1.82.2` is a dead tag for the same reason `v1.82.1` was, and the run that burned it
had just written the rule into this file.** A release here needs a stamp on the tag's own
tree; the declaration v1.82.2 carried was for v1.82.1, the tag already dead. The payload
merged as `9195590`, the tag was cut there, and nothing in that tree stamped the run.

**The mechanism, stated so nobody pays for it a fourth time.** A stamp must cite a commit
inside the NEW tag's own range, and that commit does not exist until the payload merges —
the ruleset rebase-merges and mints every SHA at merge time. So a release is **two merges
and their order is load-bearing**: the payload lands as `X`, a second change stamps the
run citing `X` and lands as `Y`, and the tag is cut on `Y`.

**Nothing refuses the wrong order before the tag exists.** `validate.yml` ignores tag
pushes; `release.yml` is the first thing to run on the tag's own tree. So the branch is
green either way and the cost is always a burned version, because the ruleset forbids
deleting a tag. Three in one day: `v1.82.0` (stamp written in the sibling repository's
bullet shape into a section this gate reads as a table), `v1.82.1` and `v1.82.2` (tag cut
on the payload commit). That gap is now `B-134`, which asks for a preflight that resolves
the range the tag would create and asserts a stamp falls inside it — a check that can run
*before* anything is spent.

Guards: 424 → **424** — this release records a protocol and adds no mechanism; the
mechanism it asks for is the board row.

## v1.82.2 — one id, one finding, and a status read from the wrong place

**A board id identified two findings for the whole of v1.82.x.** `B-114` and `B-115`
each named two rows: the pair filed on 2026-08-31 from the harness-engineering
articles, and the pair this programme appended on 2026-09-01 without reading what was
already there. Four rows, two ids — so a run stamp saying *"B-115 filed"*, a CHANGELOG
naming the range `B-114…B-117`, and a sibling board citing either one all pointed at
two different findings at once. The newer pair is renumbered `B-119` and `B-120`, and
the stamp that cited them is repointed in the same change.

**The guard, because renumbering fixes the case and not the class.** `test/validate.py`
collected board ids into a **set**, where a repeat collapses leaving no trace — which
is precisely why this shipped and stayed invisible. The new check reads row-leading ids
only (`| B-NNN |`, first cell), so a prose citation of another row stays a citation
rather than becoming a second definition, and it names both line numbers in its
refusal. Watched failing before it shipped: a planted collision returns
*"docs/evidence/backlog.md:110: id B-119 identifies a second row (the first is line
109)"*. The umbrella has carried this guard for its own board; this repository is where
the defect actually landed, and it had none. Guards: 423 → **424**.

**Shipped as 1.82.2 because `v1.82.1` is a dead tag.** Its tree carried no stamp for its
own run, so the release suite — which runs on the tag's own tree, where `validate.yml`
never looks — refused it. The round was not lost to skipping the check: the gate **was**
run against the merge commit, and its exit status was read from a trailing `echo` in the
same command rather than from the suite, so a zero belonging to the `echo` was taken for
the suite's verdict. An explicit re-run returned 1 seconds later. The rule from v1.82.0
therefore gains its second half: verify with the gate rather than a grep of your own
prose, **read the gate's own exit status**, and cut the tag locally, run the suite on the
tag's tree, and push only then — a local tag can be moved, a pushed one cannot.

## v1.82.1 — the second axis of blindness, and the scope the two-severity rule never had

**This release is 1.82.0 and not 1.81.0, and the reason is worth recording.** 1.81.0 was
already in flight in a concurrent session — the anchors-are-derived release — and this run
picked the same number by reading `package.json` at branch time without asking whether
anyone else held it. Worse, the tag was pushed **immediately after a `gh pr merge` that had
printed a conflict and not merged**, so `v1.81.0` landed on the other session's commit and
started its release before its run stamp was written. That release failed on exactly the
guard that exists for it — *a release named nowhere in `Releases that carry no stamp`* — and
published nothing. The tag cannot be deleted (a repository rule refuses it), so 1.81.0 stays
spent and this work moves up. Standing instruction #8 in the umbrella's retro covers the
mechanism: a wrapper's exit status is not the verdict, and it was not read.

**Shipped as 1.82.1 because `v1.82.0` is a dead tag, and the reason is a check that read the
wrong thing.** The run stamp for this release was written as a **list item** — the shape the
sibling `sshlg-skills` uses — into a section this repository keeps as a **table**. The release
suite therefore found no stamp covering the tag, refused it, and published nothing. Worse than
the format slip: the verification run before tagging grepped for the stamp's own title and
reported it present. **That confirmed the text existed, not that the gate could read it.** The
tag cannot be deleted, so it is declared in `retro.md`'s no-stamp section and the payload moves
one patch up.

Guards: 423 → **423** — this release adds doctrine and no mechanism. Both findings argue
against a rule rather than against a missing check, and the vertical blindness rule is
explicitly one `certify` cannot verify from a report.

**`certification.md` decoupled the three readers from each other and never decoupled the
fixer from the grader.** Tier blindness is horizontal — no tier reads another's report, and
`certify` refuses a report whose prose cites another tier. Nothing said the *vertical* half:
the agent that produced a change may not be the agent that certifies it.

That gap matters because the optimisation which closes it is attractive. The fixer already
holds the context; a fresh reader has to re-derive it. Taking that saving converts
certification into self-assessment **while every report it writes stays sincere** — an
optimiser that grades itself learns to game the metric rather than improve the work, and
`certify` cannot detect the collapse from a report. It is now a dispatch rule beside the
one it belongs with.

**And the two-severity rule shipped without its scope.** *There are two severities and no
third, because a certification that admits a maybe admits everything* is correct — for a
**finding**, which is a claim a reader makes about a diff and either blocks or does not.
It is the wrong shape for the **verdict of a check** whose subject is non-deterministic,
where binary pass/fail has been measured at **0% detection** of regressions and trace
fingerprinting at **86%**. A third value there is not laxity: `INCONCLUSIVE`, grounded in
hypothesis testing, is how a run says *this sample cannot decide* instead of flipping a coin
and reporting the result as a severity. Sequential testing cuts the trials it needs by
**78%**.

So the rule now carries its boundary: **two severities for a finding, three verdicts for a
stochastic check**, with the second axis pointed at `agent-stack`'s `agent-evals` —
`references/statistics.md` for how many runs make a difference real — and at the skill's
`references/gates.md` → *Axis A* for where such a gate belongs.

**A fourth invisible class, with a measurement.** *Why one verifier is not enough* listed
three defects a diff-reader cannot see; the fourth is the one a blended score cannot see
either: **the internal state is right and the message about it is stale.** The value was
stored correctly and the final sentence to the user echoed the old one — passing on state,
failing on truth, so any grader that averages the two calls it mostly fine. It was caught by
a rubric with categorical outcomes rather than a number, and closing it moved the violation
rate from **21% to 4%**. Its general form is this pipeline's own worst case: work that
**looks like it is working** while quietly missing what was asked — which is the product
tier's whole job, and why the tier that reads no code is not the soft one.

# Changelog

## v1.81.1 — the anchors are derived, and a dormant plant stops reading as a pass

> **Why 1.81.1 and not 1.81.0.** A `v1.81.0` tag was cut from outside this run, against a tree that did not yet carry the run stamp, and its release round failed on the release-gap check. Nothing published; npm never left 1.80.0. The tag ruleset forbids deletion, so `v1.81.0` is declared dead in `docs/evidence/retro.md` → *Releases that carry no stamp* and this version carries the payload.

Board row **B-113**, filed 2026-08-22 and confirmed four times since: *negative-test
anchors are pinned to literals that the releases they guard move, so a release
disarms its own checks.* Every confirmation had the same cause and the same reason
nobody noticed — the plants were disarmed by the repository getting **healthier**.
The board re-derived its ages and `bd5`'s needle stopped existing; the first blind
eval runs shipped and `pf1`'s guard went dormant; a release finally carried an honest
run stamp and `gap1`'s precondition emptied. All four were found by the 35-minute
negatives suite at release time, one release after the damage, and until it ran
everything was green.

**The census, measured rather than estimated.** `test/anchors.py` reads all 422
negative self-tests out of the workflow and answers the row's own question — *is the
number the plant WRITES, or the number it LOOKS FOR?* — from the AST rather than by
grep. A needle is only what a plant reads out of a file, before it writes that path:
provenance is tracked from `open(...).read()` through derived names, read-backs are
tracked per path (a plant-wide "after the first write" rule exempts `pf1`'s second
file, which is a genuine anchor), regex shape is stripped (`[0-9a-f]{7,40}` is a
shape, `\u2192` in a raw string is an escape and not the year 2192), and a
`validate.py | grep 'message'` is assertion 3 rather than a needle. Counted over the
corpus at the commit this release branched from: **26 of 419 plants pinned a value a
release can move.** The row's own count of 27 came from a grep that both over- and
under-reported — it missed `bd5`'s single-digit `| 1 | **6** |` entirely — and this
release's own first figure of 21 was wrong for the same reason one level in: the
detector could not see a needle read through `enumerate()`, `pathlib` or a compiled
pattern. The R-005 reader found that by fixture, and it is why the number moved twice
before it was true.

**25 of the 26 are derived now**, one declared. Each reads its anchor out of the tree at run
time: the high-water mark by shape, the rule number the stage map binds, the seeded
templates' open row and worked example, the carry-over ledgers' board pointers, the
live board's rows, the criterion numbers, the caps, the container count and its date,
the recipe fence. The live-board plants were the sharpest: `bd10` pinned `| B-008 |`
and `tbl`/`tbl2` pinned `| B-015 |`, so all three would have stopped landing the day
those rows closed. One literal stays and says so: `res15` pins `^13\.` because the
criterion NUMBER is the *guard's* contract — `test/validate.py` locates the teardown
criterion as `^13\.` and its refusal names 13 — and deriving it would prove some other
criterion's guard fired instead.

**Dormant is no longer counted as passing.** `test/negatives.py` folded every plant
that printed `SKIP` into *all N guards provably reject their planted defect*: a check
that could not construct its precondition, reported inside the claim that every check
rejected one. Skips now have their own bucket, print with the reason they gave, and
the aggregate says *N of M · K DORMANT, named above — not counted as passing*. In CI
each plant is its own step and a green step carrying SKIP is invisible, so the half
that is checkable everywhere is the declaration: every plant that can decline to run
carries `# dormant-when: <the state it cannot construct, and what that costs>`, and
all four now do.

**The class is self-reporting, in the cheap gate rather than the 35-minute one.**
`test/validate.py` refuses a plant whose needle pins a moving value unless it declares
why, refuses a declaration that resolves to nothing the plant reads, refuses a skip
branch with no dormancy declaration, and refuses an empty census — because "no anchors
found" and "the parser matched nothing" are otherwise the same sentence. Four checks
ride into the suite with it, each watched red before shipping, and `test/anchors_test.py`
is **47 whole-workflow fixtures, 27 of them watched firing** — a number that itself moved
three times as the reader found what the census could not see. **Eighteen of the 45 cases assert SILENCE, and 16 of
those 18 are retractions** — the other two are positive controls (`a derived needle passes`,
`a declared anchor is accepted`) (the other two of the 47 checks are the empty-corpus
census and a source check, which assert neither) — a `{7,40}` quantifier read as a year, `\u2192` in a raw
string read as 2192, a payload built from local strings, a `validate.py | grep` read as a
needle, a plant echoing `B-008` into its own replacement, `json.dump(d, open(p, "w"))`
unrecognised as a write, a comprehension variable outliving its comprehension, and an
unquoted `grep` taking a filename for its pattern. The other 25 fire, and four of them
name blind spots the R-005 reader found: `enumerate()`, `pathlib.Path.read_text()`,
`re.compile` and a heredoc spelling.

**The R-005 reader found five blocking defects the author's own fixtures did not, and
this is the part worth keeping.** A dispatched independent reader wrote twenty
fixtures against the census and nineteen of them slipped past it. Provenance was lost
through `enumerate()`, and **two live plants — `wv1` and `wv2` — were still pinned to
`B-005` behind that blind spot** while the census called the corpus clean; the same for
`pathlib.Path(...).read_text()` (seven plants) and `re.compile` (one). `bd2` and `bd13`
had collapsed onto one row, so the dangling-id guard's well-formed branch went unprobed
and `bd13` no longer proved what its name claims. And three documents restated a census
of 21 that the detector itself put at 24. All five are closed, each with its own
fixture; the true figure moved **21 → 24 → 26** as the detector stopped being blind, and
that is the whole argument for the rule the reader exists to serve.

Consequently the census now reads provenance through builtin wrappers, `pathlib`,
`with`-handles, compiled patterns, `json.load`/`yaml.safe_load` and their structured
looks, `sed`, `awk`, an unquoted `grep` and a `subprocess` argv; it keys read-backs by
path SOURCE TEXT so a computed path matches itself; it refuses a heredoc spelling it
cannot read rather than reporting silence — while ignoring one quoted inside a payload,
because a guard reads what would RUN; and it judges a declaration on characters **and**
distinct words, because sixty dots satisfy a length floor.

**Round two of the same reader found four more, and one of them is this row's own
class for the third time.** `json.dump(d, open(p, "w"))` was not recorded as a write, so
the own-read-back of every plant that writes that way was one string literal from being
refused — 39 plants write that way and **none was flagged yet**, which is a latent false
positive and is said as one — the write side had been extended to
`Path().write_text()` and not to `json.dump`, two halves of one rule landing unmatched in
one commit. A loop or comprehension variable kept its file provenance for the rest of the
body, so an unrelated later local read as file text. Needles 891 → **832**, and most of that
drop is a second defect: a comprehension was dispatched twice, so needles inside its `iter`
and `ifs` were counted twice over. The size of that share is **not stated here** — two
methods of counting it disagreed (50 and 88) and neither has a command written beside it,
which is the same defect one level up. 891 shipped as a measurement in a ledger row.
The no-needle disclosure explained 39 plants as *a JSON key, which raises rather than
passing*, and by the classifier that now ships exactly **1 of those 39** was a JSON or
dict key: 13 were shell-only, 11 read no file, 10 compared whole-file bytes and 4 lost
provenance at a helper function — so the breakdown is computed now — **five**
reasons at this tree, none of them a gloss, and the fifth (`provenance stopped at a helper
function`) is the one the gloss was hiding. And the fixture count was **stated as 18/8 in one sentence
and 35/20 in the next**, which is B-113 itself, third occurrence inside its own fix
(21 → 24 → 26, then 18/8 → 44/25 → 47/27). Every number in this entry and in the ledger rows is
now pasted from the command that prints it.

**A pure module for the arithmetic nobody can reach.** The dormant branch cannot fire on
a healthy machine — all four skip-capable plants ran and their guards fired when the
reader drove them end to end, because the runner rebuilds `.git` in its snapshot and CI
fetches tags. So the two declarations that claimed otherwise were corrected after
measurement, and `verdict()` and `claim()` became pure functions with
`test/runner_test.py` calling them directly: 14 cases, two of them the empty-set branch
that used to print `PASS: K DORMANT` over nothing at all.

**One defect this change surfaced in a neighbour, fixed in the same commit.**
`CONTRIBUTING.md`'s invariant list cites the guard literal that enforces each entry, and
`test/validate.py` looked for those literals in its own source only — so the first
citation of an anchors-census refusal was reported as *an enforcement that does not
exist* while the check printing it sat in the same suite. The corpus is now this file
plus the sibling modules it imports, discovered rather than listed. Invariant **64**
carries the rule.

**The loop guard tripped, and the trip is the release's own best evidence.** The fixture
count returned twice with the same stale figure — inside the paragraph that narrates a
stale figure as the row's lesson — because each fix APPENDED a corrected sentence instead
of correcting the one already there. `build.md:417` says a tripped guard is not another
round: stop, name the two shapes, escalate to the layer that owns the conflict. The layer
is canon 8, and the escalation is mechanical: **`anchor-census fixtures` and
`anchor-census fixtures watched firing` are registered claim classes now**, computed from
the fixture file, with a plant watching them fail. Registered classes 13 → 15. Three
figures this entry cannot compute are **deleted rather than corrected** — the share of the
891 that was double-counted, the number of plants narrowing by order, and one the reader
retracted itself — because a number whose definition is not written beside it is the
defect this whole release is about.

Guards: 419 → **423** — the re-pinned needle, the undeclared dormancy and the
declaration that resolves to nothing, plus a property check that the census prints its
disclosure beside the verdict.

## v1.80.0 — the doctrine pack: one home per rule, and the boundaries said out loud

The largest doctrine reconciliation since the corpus was audited whole. The
wave-2/3 audit read all ~717KB of shipped doctrine against itself and this
release closes its deferred pack: every contradiction between a short-form
gate and its long form, every count restated where a list already was the
count, and the two closure protocols that had no boundary sentence between
them.

**Two closure protocols, one boundary.** A work-graph node closes through the
three blind tiers and `graph.py certify` (ceiling 3); a prose-plan task closes
through `build.md` §4.4's single reviewer (five-round cap). Both were true and
nothing said which applied — a run could pick whichever was cheaper at the
moment of closing. The boundary sentence now lives in `SKILL.md`'s routing
row, `certification.md` and `build.md`: the artifact the queue is decides.

**The COPY/VISUAL track doctrine moved into `spec.md` whole** — its one home —
and `stages.md`'s stage 3 keeps a routed summary; the example config's stage-3
check now demands the tracks and their convergence record. `references/
probing.md` is new: the four probe-authoring sections extracted from
`gates.md` (plant/run/restore, how a probe rots, the neighbour probe, the
landed-mutation rule), routed from the gate doctrine they prove; the guards
and plants that read those sections moved with them, and the bundle's
reference-file counts were re-derived to 38 by the registry that refuses a
stale one.

**The `judgment` gate type reaches every surface that taught `auto`/`manual`**
— SKILL.md (three places), stages.md, the command, the Cursor rule, README,
plugin.json — and a new cross-surface guard compares the schema's enum against
the sentence that teaches it, so the next type cannot sit seven releases in
the schema alone. The browser gate cells say when the look binds and what the
weaker claim is; brainstorm's GATE names the queue-artifact and loop-arming
criteria; the loop arms where `run.loop.arm` says, not unconditionally at
preflight; stage-0 seeding covers the three gate scripts stages 5–10 run;
the template board's State vocabulary admits `parked`/`waived`; project-audit
prices with the board header's declared formula and never effort, and its
disambiguation table gains the fifth audit (`/seo-aeo-audit`). Four domain
companions (sheleg-dev, agent-stack, telegram-dev, seo-aeo-audit) enter the
matrix, the preflight block and the stages they bind — recommended, never a
gate. `model-tiering.md` gains the per-generation stress-test rule and the
judgment gate the rubric-steering note, both with dated sources.

**Mechanics: the PR gate now runs what `npm test` documents.** `graph_test.py`
and `project_audit_test.py` reached CI only at tag time; a PR breaking
`graph.py` merged green. The blind rule covers every prose field of a tier
report — a cross-tier citation hiding in `scope` or a finding's `what`/`fix`
is refused, fixtured, and mutation-proven (17/17 noticed, control 22).
`gate-observer.sh` reads the documented `tool_response` payload with
`tool_output` as fallback — the exit-code branch had been dead on the
documented shape — with fixtures on both shapes, each watched red against the
reverted hook. The upstream strict validation is its own CI job, so an npm
outage and a house failure stop masking each other.

**Ledgers: the board re-ranks on real ages.** Every open row's Age and Prio
re-derived against its Source date — rows filed 08-17/08-20 still said Age 0
on 08-29 under a header claiming re-derivation. The verification ledger's
`Shipped state` header is gated against `package.json` (it had sat six
releases stale), the two 2026-08-22 run stamps stop claiming retro entries
that do not exist, the two rows frozen at `unreleased` gain superseding rows
naming v1.72.0, and v1.76.0's absence from the ledger is stated beside the
08-20 note. Five board rows filed from the harness-engineering articles
(B-114…B-117) and from this release's own probes (B-118).

**Evals: three blind runs, one per model.** evidence-docs and project-audit
gain behavioural suites with near-miss negatives («аудит модуля» one word
from «аудит проекта»); `evals/run.py` discovers every suite instead of the
one filename it shipped pinned to; and 147 fresh-subagent probes (49 queries
× haiku/sonnet/opus) produced the first dated blind rows in both RESULTS
files — opus 42/42, sonnet 40/42, haiku 39/42, with haiku's three misses
sharing one shape that is now B-118. Method and limits stated in the ledgers,
INSTR cases recorded as not reproducible rather than guessed.

`compatibility` frontmatter on task-pipeline and project-audit; a 3-line
Degradation block in SKILL.md paid for by the model blockquote it displaced;
`$schema` in both manifests.

Guards: 417 → **419** — the gate-type vocabulary plant and the stale
shipped-state-header plant, both watched red locally before shipping.

## v1.79.1 — the probe that a healthy release disarmed

The first round of `v1.79.0` failed in the release job on the
mentioned-vs-declared probe — not because that guard regressed, but because
v1.79.0 was the first release in seven to carry a run stamp, which emptied the
trailing set the probe's mutation lived in. A plant that inherits its
precondition from repository history switches itself off the moment the history
improves; the healthiest possible release is exactly what disarmed it.

The plant now manufactures the guard's own refusal state rather than a proxy
for it: it computes the trailing set exactly the way the guard does — tag
ranges walked against the stamp-row commits, matching the stamp-row shape,
because one draft matched "any line naming the sha" and deleted a standing
instruction's `Fired at` cell instead — un-stamps the newest stamped release
when nothing trails, mentions every trailing release unbolded, and then
un-bolds the declarations. The proxy version died twice on the way here: first
on the inherited precondition, then on a bold span that truthfully named a
stamped release. Watched both ways on both trees: the correct guard refuses, a
deliberately regressed guard that reads mentions as declarations accepts.

**`v1.79.0` is a dead tag.** Its round shipped nothing — the suite failed before
the release step, publish was skipped, npm never saw it — and the tag ruleset
forbids deleting the tag, so it stays pointed at a tree whose own release suite
refuses it. The version is burned, not reused: this release carries the whole
v1.79.0 payload below, plus the probe repair.

Guards: 417 → **417** — the repaired plant changed shape, not count.

## v1.79.0 — the gate that could not see, and the example that disarmed it

Four defects in the release machinery, each demonstrated live before it was
fixed, plus the two commits that had been sitting on `main` unreleased — one
version string was serving different trees through different channels.

**A blind release gate now fails closed.** `printf '' | release-gate.sh` exited
0 with no output, with a run in flight — an empty or unparseable hook payload
was a silent skip, so the gate allowed every release for as long as its stdin
plumbing was broken. That is the exact shape this repository's own retro names:
a component that never receives its input fails open and is indistinguishable
from approval. With a ledger present the gate now refuses (exit 2), names the
payload failure and the next step, and appends an `event: gate-blind` line to
the ledger so the blindness survives the refusal scrolling away. With no run in
flight it stays silent, as before — installing the plugin still changes nothing
in an ungoverned repository.

**A green lint stage can no longer stand in for the tests stage.** The stage
scan took the first stage that was declared `tests` *or* merely carried a gate
command — so a lint stage declared before the tests stage captured the gate,
and its green observation released a tag with the suite never run. The scan is
two-pass now: a stage the project declared as `tests` outranks any stage that
happens to carry a command. The observer had the same first-match break — only
the first command-bearing stage was ever recorded — and now records every
declared command under its own stage id, so the real suite's runs leave the
trace the release gate corroborates against.

**`npm run publish` is a project's script, not the registry act.** `"publish"
anywhere in npm's argument list` classified it as `npm publish`; the subcommand
must now be the first non-flag token. Fail-closed overmatch is still overmatch —
a gate that fights an ordinary script daily is a gate that gets removed.

**The build gate now fires on the flow this plugin ships.** It matched
`state == "build"` while the shipped `pipeline.example.json` names its build
stage `dev` — the canonical config, copied verbatim per its own note, disarmed
the hook it ships beside. The declaration path now matches `build` or `dev`,
mirroring the hook's own ledger fallback, and the fixture loads the example
unmodified so the two cannot drift apart silently again.

**The example no longer arms a loop its own note calls off, and no longer
teaches the retro deadlock.** `run.loop.mode` was `dynamic` under a `_run_note`
saying "shipped explicitly OFF" — every project copying the example verbatim
armed the loop. It is `off` now, with queue, arm and command kept as
documentation of the shape. And stage 10's check ordered "prune before you add …
then stamp", which is the deadlock the retro doctrine records: the
cold-retirement trigger reads the stamp, so a prune placed ahead of it can never
run on real data. The check now orders stamp → prune → entry and carries the
sixty-day cold clause the doctrine already had.

**Three stage-0 surfaces stopped telling the run to read the uncapped log in
full.** `templates/retro.md`, `references/knowledge-sources.md` and
`templates/brief.md` each instructed reading the retro's Recent log end to end —
contradicting the retro's own header, measured at 74% of the file with nothing
capping it. All three now say what the command surface already said: standing
instructions and run stamps are read in full because they are bounded by
construction; the Recent log and the archive are queried by the task's nouns.

**Also in this release, previously on `main` with no section here:**
`references/prioritisation.md` — the impact ladder that dominates (a gate, not a
factor: confidence × ease orders within a rung and never across one) with the
operator above it, and `references/stages.md`'s note on what a stage that
produces user-facing text owes. Both shipped commits now share a heading with
the version that carries them.

**And this file itself is repaired:** the `# Changelog` H1 sat below five
version sections with an unheaded block attached — the split half of v1.78.0's
own entry, orphaned when the section was inserted above the title instead of
below it. The H1 leads the file again and the orphan is back in its section.

Guards: 413 → **417**. Four new plants, one per gate fix — a blind gate reverted
to skip, the two-pass scan collapsed to first-match, the npm overmatch restored,
the build-state match narrowed back — each watched failing against the fixtures
before it shipped. `test/negatives.py`'s floor moved with the count, in this
change.

## v1.78.4 — the channel that sends the installs, on npm too

- The `skills.sh` badge and the canonical `homepage` reached GitHub in the previous cycle and stopped
  there: npm serves the README and the metadata from the last **publish**, so the package
  page still showed a badge-less README and a homepage pointing at GitHub.
  This release carries both across.
- No behaviour changes. Cut because a change that lands on `main` and never publishes is a
  change the package's own readers cannot see.

## v1.78.3 — the shared seam is explicit

Both shared validators now state `diverges: none`, completing the umbrella
mechanism contract.

## v1.78.2 — the router and the shared mechanisms agree with the umbrella

The description restores the exact `the full cycle` carrier used by the family
router. The eval and social-preview validators now declare their umbrella-owned
shared mechanisms.

## v1.78.1 — one discovery contract from intake to release

The description now starts with the family's `Use when` shape while preserving
both routing boundaries and the explicit `Not for:` clause; its working headroom
is recomputed and gated. Portable trigger and behavior evals, a generated social
preview, and a one-command README viewport now ship. CI adds the pinned house
audit and the eval validator's planted failure; the existing self-observed suite
remains labelled separately from blind model evidence.

## v1.78.0 — the run names the standard, not a person

The banner the pipeline prints before its first question read *"Running **Proof of
Done** by Sergey Sheleg"*, and the sign-off repeated the attribution. A run should
tell the operator which standard the output will be held to; whose name is on the
standard is not what the work will be measured by.

Both lines now carry the title alone, and the sign-off — which prints only after
every gate has closed — carries the two addresses instead:

    — **Proof of Done**
    https://github.com/ssheleg/sshlg-skills · https://skills.sshlg.me

The rule around it is unchanged and is the point: the sign-off comes **after** the
work, never instead of a finding, and a run that ended red, ended early or ended
with rows still open prints the attribution and drops the request. Asking to be
endorsed while something is still open is asking to be judged on manner rather
than on evidence.

**The flow diagram now reads top to bottom, and cannot trip GitHub's renderer.** It
was reported failing with *"Could not find a suitable point for the given
distance"* — the error mermaid's edge routing raises on long curved edges, which is
exactly the shape of the two dotted returns from acceptance. The chain carries a
linear-curve directive now and the loop labels are short. Rendered locally with the
mermaid engine before and after: that proves the source is valid, and it does not
prove GitHub's server-side renderer agrees, which is what the directive is for.

**Two negative self-tests were seeding nothing, and held this release.** Both
CHANGELOG count probes asserted that the topmost section already stated a guard
count, and this entry legitimately says nothing about guards — so they planted
nothing, reported `BROKEN`, and stopped the release. Correct as a signal, wrong as a
finding: the sibling probe at `## Unreleased` had already learned to **create its own
precondition** and says so in its own comment. Both now write the count they are about
to break, derived from the same thing the guard counts rather than from a literal,
because a literal is what went stale on three consecutive releases.

Guards: 413 → **413** — unchanged. Nothing was added; two were repaired to fire at all.

## v1.77.0 — a mention is not a declaration

The release-gap check counted every `vX.Y.Z` token in `## Releases that carry no stamp` as a
declaration that the release carries no stamp. So one sentence explaining a *stamped* release
— the words "the figure was already false at the `v1.76.0` tag" — exempted that release from
the check, and the negative self-test that exists to catch exactly this read as accepted for
the same reason: it too was reading the section's prose.

Declarations are bold now, which is the convention every entry in that section already
followed. Prose about a release can no longer excuse it.

Two plants cover it. The new one leaves the trailing release in the section in the same
words and removes only its bold — a mention where a declaration was — and requires the
refusal; watched firing in a standalone clone of 122 tags, and printing SKIP with its reason
in a submodule checkout, where no tags are visible and the check it probes cannot look.

Also: the README no longer presents `npm test` as runnable from a package that ships no
`test/` directory, and `test/residue.py` tags each workspace with the process group that made
it, so a scan of the shared `$TMPDIR` stops reporting another session's trees — and an
earlier run's deliberately kept evidence — as this run's leak.

Guards: 412 → **413**. `test/negatives.py`'s floor moved with it, in this change, because a
floor below the count cannot notice losing the difference.

## v1.76.1 — the number the published README had never checked

The README's validator line said **all 23 references** and the tree it shipped
held **36**. Not drift: the count was already wrong at the `v1.76.0` tag, so npm
has been serving a false figure since that release, while a checkout of the
umbrella — whose pin points at the branch tip — has been serving the true one.
One version string, two documents, and the difference was a fact about the skill.

Found by comparing trees rather than version strings, which is the only way this
class is visible: `npm view` answered `1.76.0` for both.

    published README   all 23 references
    references in the tarball's own tree   36

Nothing else changed. The tag exists so the published document stops lying.

Guards: 412 → **412**. Flat, and stating it is not decoration: the claim registry
reads the topmost section for this number, and a section that omits it reports the
class as *dormant* — which is how a release with no live count silently disarmed the
two plants that probe it. Omitting the line is a change to the guard suite's own
coverage, so it is written even when the number does not move.

## v1.76.0 — the audit that starts cold

**`project-audit` ships as this plugin's third skill.** `references/audit.md` has
been the family's audit *method* since v1.20.0 — the L0→L7 ladder, seams over
artifacts, axis rotation, the exit criterion. It assumes a brief with REQ rows
and a module map, which most repositories do not have; pointed at one that does
not, its true first finding is *"your spine is missing"*, and that is not an
audit. The new skill is the **procedure** around the method: discover what the
project is, probe it from that, read the production evidence a repository cannot
hold, hand phase 4 back to the ladder, and leave two artefacts. The method is
not copied — a second copy would be a second rule.

**Probes return three verdicts, and the third one is the design.** `clean`,
`finding`, `blind`. A probe whose need is unmet, whose command is missing or
whose output is empty returns `blind` **with the reason**, and the reason reaches
the page as a section of its own rather than an appendix. Without it, "no error
tracker is configured" and "no errors" render identically and a reader takes the
second meaning. This is `audit.md`'s *silence is not a reading* raised from a
command to a probe.

**The class a version check cannot see.** A registry serves the **tag**; a plugin
marketplace and a skills CLI serve the **branch tip**. Measured in this family on
2026-08-22: npm served one file at 4344 lines while the marketplace served it at
4575, and all three channels answered `1.15.0` — with the pin checker green
throughout, correctly, because it compared the two strings. `channel-divergence`
compares **trees**, and three of its traps are fixtures rather than prose:

- the first draft compared the tarball against the **tag** and reported clean.
  Those agree by construction, because the registry publishes *from* the tag —
  a tautology returning green, which is the *false success* shape `gates.md`
  names;
- counting a path present in one channel and absent from the other produced
  **22 findings** on a member where one file had moved. A tarball ships what its
  `files` allowlist permits; that is packaging, not divergence;
- a branch already bumped past its tag makes no common claim, so it is `blind`.

Re-derived against a differently-shaped command: `git diff --name-only
v1.15.0..HEAD` returns the same eight paths the probe reports for `agent-sync`,
`sheleg-design` sits exactly on its tag and the probe is silent, and `make-skill`
is one commit past and the probe returns one.

**Two artefacts, and the second is what makes it a ratchet.**
`docs/audit/<date>-audit.html` for a person and `docs/audit/<date>-audit.json`
for the next run. A finding's id is derived from its probe and its place, so it
survives a rewording; the next audit prints what closed, what is new, and what
has now survived three runs — which is itself a finding, because a defect nobody
picks up is a decision nobody wrote down.

**Read-only, and the report is shareable by construction.** Findings leave as
proposed board rows priced with the project's own formula; nothing is written.
The page carries aggregates and pointers, never raw bodies — a secret is reported
by `file:line` and class with the value in neither artefact nor on stdout, and
the redaction is total rather than a prefix.

**Found by the fixtures rather than by reading**, and both are now checks:

- the audit read **its own output** as project state. Run 1 saw a clean tree; run
  2 saw `docs/audit/` and reported the project dirty. Standing instruction #2 —
  prove idempotence at the layer that repeats — is exactly this shape, and the
  three-run fixture is what surfaced it;
- the obvious fix was worse than the bug. `git status --porcelain` collapses an
  untracked directory to its shallowest path, so excluding by path silently
  failed to match; widening the match to *either is a prefix of the other* would
  have hidden every new file under `docs/`. `-uall` asks git for the full list
  instead, and a fixture holds the sibling case.

**The refusal phrase is «без диагностики», not «без аудита».** `аудит` is this
plugin's own trigger — kept deliberately after re-derivation — and
`triggers_test.js` refuses any refusal phrase containing a trigger, because
saying it would fire the hook it exists to silence.

`npm test` now runs three suites: the validator, `graph.py`'s 149 cases and
`project_audit_test.py`'s 43. The validator refused the release until the new
suite joined both documented equations — a suite outside the full run is a suite
CI does not have.

Guards: 412 → **412**. Flat, and the flatness is the point: every check this
release adds guards the shipped collector, so it lives in `project_audit_test.py`
where the code it exercises is, not in the structural validator. Counting them
as validator guards would inflate a number whose whole job is to make a dormant
check visible.

## v1.75.0 — 2026-08-22 — the day's findings become doctrine

Nothing new ships behind a flag here; what ships is the doctrine the previous release
earned, written where the next run will read it instead of in a changelog nobody greps.

**`documentation.md` canon 2 gains its dual.** *Numbers are computed, never restated* had
a half nobody had written down: **an example that instantiates a number IS one.** A release
note explaining that a count was written in the wrong shape — with the digits in it — places
a second readable count in a section a gate reads, so a probe that removes the real one
leaves the narrative matching and the guard silent. Measured three times in one hour, each
time inside prose *about* this very failure. The umbrella already said it for commands:
name a dead command, never claim it. It holds for a number, a version and a shape.

**`gates.md` gains three sections.**

*A probe rots, and every way it rots reports green.* The three assertions prove a probe
works today; the thing it guards is the thing that moves it. An anchor pinned to a literal
dies on the release that changes the number it guards. A precondition inherited from the
tree evaporates **when the system works correctly** — an honest run stamp leaves nothing
"after the newest stamp", a release absorbs the `## Unreleased` section — and the probe
lands and proves nothing. The triage is one question: *what does this probe look for, and
who is allowed to change it?*

*A ratchet prices the rule, not the exception.* A coverage check that asserts once per
exception and falls through on the ordinary case makes the correct remediation lower the
count — so the gate goes red on the stricter answer and a legitimate lowering becomes
indistinguishable from the failure the floor exists to catch. One assertion per subject
examined, whatever its verdict. And measure the floor **after** the last edit: read, keep
editing, restate is how every floor ends up below its true count, silently, because a floor
is a minimum.

*Run the whole suite locally before you push the tag.* Also **R-010**, because it is a
run-level obligation rather than a note. One tag took five CI rounds where the last four
were a single twelve-minute local run apart — and the second half is what makes it a rule:
a branch push cannot see a tag that does not exist yet, so three checks have no earlier
chance to fire.

### And R-010 failed on its own release, which is the finding

The local suite was green and CI was not. The difference was one precondition asking
`os.path.isdir(".git")` — false in a **submodule** checkout, where `.git` is a file holding a
gitdir pointer. The whole release-gap check had been switching itself off in the only checkout
this family is developed in, since the day it was written, with no line of output. It ran in CI
alone, which clones standalone, so a class of defect reached four tag pushes before anyone asked
why the local run was green.

This repository had already recorded that class **twice**, in `docgate.sh` and in the retro log,
both naming `[ -d .git ]` as the wrong question. This instance was missed both times. Knowing a
class is not sweeping it — which is standing instruction R-003, also already in force.

Two fixes, and the second is the general one: ask `exists`, never `isdir`, of anything named
`.git`; and **a precondition that fails must disclose rather than skip**. A check guarded by a
bare `and` evaporates without output, and it evaporates most reliably in the environment its
authors work in. R-010 gains the half it learned by failing: *a green local suite is not
evidence until you know which checks looked* — tag locally first, run, then read the `unlooked`
line before believing the exit code.

Seven board citations into `gates.md` were re-pointed across two passes, which is the ordinary
cost of inserting text above them and the reason those citations carry a phrase as well as a
range.

Guards: 412 → **412**. Flat by construction: this release adds doctrine, not checks, and a
guard count that rose on a documentation change would be a number borrowed from a suite that
never ran. The shape of that line is the one canon 2's new half is about, so it is written
here in the form the guard reads and described nowhere else in this section.

## v1.74.0 — 2026-08-20 — a node is closed by three readings, not one

**A verifier reads the diff it was handed, and that is the definition of its context, not a
shortcoming.** It also means a class of defect is invisible to it by construction: the change is
correct where it was made and a caller's contract moved under it; a second implementation of the
same rule did not get the fix; a documented behaviour is now false and the document still reads
as true; another feature reaches the same path and nobody considered the interaction. None of
those is a bug in the changed lines. All of them ship.

A node is now closed by **three independent readings at escalating visibility**, and the run may
not advance until all three pass.

| Tier | Subject | Characteristic finding |
|---|---|---|
| `unit` | the changed functions, classes and branches, plus the node's own `check` | a branch nothing exercises; a boundary that moved |
| `seam` | everything that can reach the change — callers, callees, implementors, shared state, the neighbours' tests | a contract that moved under a dependent; the duplicate that did not get the fix |
| `product` | documentation, scenarios, user-visible strings, the neighbouring features sharing this path | a documented behaviour that is now false; an interaction nobody listed |

**Blind is the design, not a detail.** The three dispatch in parallel and no tier reads another's
report, because three readings that inform each other are one opinion with three signatures — and
the failure is specific: an agent that has just read a convincing account of the implementation
will paraphrase it back as product truth. `certify` refuses a report whose prose cites another
tier's verdict.

**`certify` is a gate in front of `close`, and `close`'s contract is unchanged.** It takes one
report per tier, requires all three to pass, and assembles the same seven-key verdict `close`
already consumed — then runs that verdict through `close`'s own `verdict_violations` before
writing it, so a certification cannot hand the run a verdict its consumer refuses. No field is
used for something it does not mean: `confirms` → `done`, `not_examined` → `not_verified`, a
`risk` finding → a blocker with `can_continue_around: true`.

**Two rules give a pass its meaning.** A tier cannot pass on an empty `scope` — a report naming
nothing it read is a rubber stamp, and three rubber stamps cost three times one verifier while
reading as three times the assurance, which is strictly worse than what they replaced. And a tier
cannot pass while carrying a `breaks` finding. There are two severities and no third, because a
certification that admits a maybe admits everything.

**The fix cycle records itself.** A failing round leaves the node open and writes its round number,
this round's three verdicts and the whole history onto the node — on failure too, because a failing
round that wrote nothing would erase the only evidence that a node is churning. Every `breaks`
finding carries the `check` that will prove its fix, so it becomes a node the next round can close.
At the ceiling (`--ceiling`, default 3) the gate **measures rather than stops**: it names the tier
that has failed *every* round, because the same tier failing three times is a planning defect
wearing a verification failure's clothes, and different tiers each round is churn across levels.

### The verification of this change, and what it caught in itself

`test/certify_mutations.py` disables each of the gate's sixteen rules in a copy of the tree and
requires a fixture whose name begins `certify:` to notice. **16 of 16 noticed.** It is wired into
`test:all`, and it exists because the first two attempts at this pass were both wrong:

* The first reported **11 of 11 killed** and proved nothing — every mutant had died of the same
  unrelated fixture, because the copy has no `.git` and one pre-existing case checks the commit
  stamp. A mutant is killed only by a `certify:` fixture now.
* Fixing that reported **0 of 16** and explained why: the twenty new fixtures had been inserted
  **below** `graph_test.py`'s `if failures: sys.exit(1)`, so any earlier failure skipped all of
  them. Locally everything was green and they ran; in CI, on the run where they mattered, they
  would not have. The block moved above the summary, and the mutation pass now asserts its own
  control — that exactly twenty ran and none was red — before reporting a single result.

149 graph fixtures, 20 of them new. `references/certification.md` is the doctrine; the three
agents ship beside `verifier.md`, which now points at them.

### The first live dispatch, and what it caught

The fixtures prove the **gate**. Whether the shipped agent prose yields a usable report is a live
dispatch, so one was run: all three tiers against `sheleg-design@f88c14b`, a strict reduced-motion
check that had shipped green through a single verdict hours earlier.

All three returned a well-formed eight-key report. **Two returned `fail`, with five `breaks`
findings between them.** The unit tier ran the node's check in an isolated worktree at the
certified commit, ran its own negative control, and put a cross-level observation in
`not_examined` rather than claiming it — which is the instruction that keeps the levels apart.

What the independence bought, stated as measurements rather than as a claim about the design:

* the **seam** tier instrumented the gate's `check()` calls and found the ratchet prices the
  *exception* rather than the rule — collapsing the four durations the requirement names as its
  first remediation dropped the count by 4 against its floor and turned the suite red on the
  stricter answer
* the **product** tier planted a defect and watched it pass: a duration whose token name carries
  no duration word was outside the walk entirely, and thirteen such tokens across ten layers were
  clean by habit rather than by the check
* **both outer tiers independently** found a propagation-matrix row still stating the obligation
  the change had replaced — two blind readings converging is the signal that they are reading
  different things

None of the five is a bug in the changed lines, which is the class this gate was built for. They
are fixed in `sheleg-design@874ba17`; four further findings are filed there as decisions rather
than repairs. The one about the author is filed too: every ratchet floor set that day sits below
its true count, because the sequence was measure, keep editing, restate.

Guards: 412 → **412**, and the flatness is the honest number — written in that exact shape
because the guard reads it:  this release adds no validator
negative, because every rule it adds lives in `scripts/graph.py` rather than in `validate.py`, and
`.github/workflows/validate.yml` plants defects for the second. The certification's own negative
control is `npm run test:certify` — **16 mutations, 16 noticed** — wired into `test:all` beside
the 14 property checks. A guard count that rose here would be a number borrowed from a suite that
never ran.

**The shape of that line is load-bearing, and this is the second time it has bitten.** The
v1.39.0 entry wrote the count with no colon, the pattern missed, and `npm test` was green over
a number it had never read. This release first wrote it with the bold around the whole phrase
instead of around the second number, and the same guard went silent again. The readable shape is
`Guards: N → **M**`, and the negative test that plants a stale count is the only reason either
miss was caught.

**Neither wrong form is reproduced here, and that is deliberate.** Writing the bad example with
real digits makes it a second readable count in this section — which is exactly what happened on
the first attempt: the plant removed the real count, the narrative about the mistake still
matched, and the guard stayed silent over a section that no longer stated anything. A document
that quotes a form as an example is indistinguishable from the form itself.

## v1.73.0 — 2026-08-20 — the registry could not see the templates, the scripts, or its own registers


**The claim registry had the class for this exact incident and it fired on nothing.** Three
shipped surfaces said *34 reference files* over a directory of 35 — `scripts/graph.py`'s
`doctrine` docstring and `templates/run.md` twice — and `npm test` printed
`reference files: dormant (truth 35)`. Two holes, either of which was enough: the pattern
knew only the word order ``N files under `references/` ``, and the corpus was eight named
files plus `references/**`, so `templates/` and `scripts/` were never opened. The class now
reads any phrasing of the count, the corpus reads the templates and the shipped script, and
the class is armed at three agreeing sites instead of dormant.

**And it never read this repository's own registers.** `docs/DOCMAP.md` names decisions,
open questions, the board, the ledger and the retro as the registers, and its propagation
matrix sends *a number stated in a living document* to this registry — which could not see
any of them. `docs/OPEN_QUESTIONS.md` said *the 250 guards* against a workflow defining 390,
in a phrasing the guard class already knew. Bringing them in refused 26 statements and every
one was narration, so a number inside a **dated item** is a record and exempt; on the board
the discriminator is the State cell rather than the date, because every row names the day it
was filed and B-001 — open — was stating its description budget and its reference-file count
as facts about now.

**Fourteen consecutive releases carry no run stamp**, `v1.60.1` through `v1.72.0`, and the
retro's honest-gap section named only `v1.16.0`–`v1.23.0`. Its *Measured, not recalled*
receipt could not produce the measurement: it grepped `docs/superpowers/retro.md`, removed at
v1.53.0, and grepped for a tag's own commit when a stamp names the commit the *run* ended on.
Rewritten as a tag-range walk that reads the archive too, and a guard now requires every
release after the newest stamp to be named in that section.

Also: `## Unreleased` is where the guard count lives between a tag and the next bump (B-104);
`Environment` is a required cell on every verification row with the vocabulary read out of
the shipped template (B-099's other half); the graph schema states its three node rules
behind `$ref`s and the checker follows them (B-079, proved by moving them, not by a fixture);
an open board row's `file:N-M` must quote the phrase it points at, which caught five stale
citations and then caught this change's own edits four more times; the acceptance ladder is
policy **`AP-1`** with an owner and an in-force date, and `gates.md`'s *the framework fixes
no stage count* is scoped to the pipeline's shape; `read:` and `gate:` are reported
**unattested** instead of claimed *never agent-written*, because the ledger is the file the
agent appends to at every stage; `validate.yml` no longer re-validates a SHA on its own tag
push; and every documented `npm` equation is compared against `package.json` — `CLAUDE.md`
had `npm test` as `validate.py` alone, dropping 129 graph cases.

**What the suite found that no reading did.** This change broke **thirteen** existing
plants and `npm run test:all` named every one: the two verification-header probes spell
the whole header and it gained a column; two CHANGELOG probes scoped themselves to
`^## v` and the count now lives in `## Unreleased`; **seven** graph-schema probes walk
`node.allOf` inline and the rules moved behind `$ref`. All thirteen were repaired by
deriving the guard's own scope rather than restating it, which is what `learned.md`'s
*sweep the class* asks for — and the sweep needed two rounds: six schema probes were
repaired together and the seventh surfaced on the next full run, having died on
`KeyError: 'if'` where the others had died on their own asserts. A class fixed in six of
seven places is the shape standing instruction R-003 exists for.

One of the twelve was sharper than the rest, and it was self-inflicted twice over: the
honesty note explaining that `OQ-0002` no longer restates a total put an ISO date in the
row, which made the row a dated record and **disarmed the register plant** — green over
exactly the stale total it had been written to catch. `OQ-####` now uses its `Status`
cell, the discriminator the board already uses, and the register plant sits on an open
board row where no prose edit beside it can turn it off.

Guards: 390 → **412** · property checks 9 → **14**


## v1.72.0 — a node says how it will be closed

**B-080 closed, and with it the last of four requirements this pack's own manifesto named
as unbuilt.** The Proof of Done manifesto cites this repository as its reference
implementation and filed four gaps against it by id; three closed on 2026-08-17, and this
is the fourth. The public document now says all four are built and names the commit for
each.

### `check` — the per-node completion test

A node could not say how it would be closed, while shipped doctrine told the verifier to
"run the checks the task named". The doctrine read a field the schema did not have.

`check` is a string, **required on every node whose status is not `parked`** — the parked
node being the one nobody will close, where a placeholder would be confidence without
correctness. Never a list: a node needing two unrelated checks is a node doing two jobs, and
one gate made of two commands is `a && b`, which is still one gate. Stated twice on purpose,
in the schema and in `violations()`, because the schema never runs against a live graph.
`add --check` is required like `--why`, and a replan entry naming no check is refused before
the close writes anything.

### The record the manifesto opens with now reads as one event

`residue.md`'s opening record is quoted by an external document and permalinked from a public
site. It said the inventory was queried "one minute later" beside a `ps` line showing the
process at 3:12 — two accurate observations of different things, framed so a reader had to
reconcile them by hand. Both moments are now stated, the interval between them named, and
**what the record never carried is named too**: the wall-clock times, which `git log --follow`
proves were never in it. A disambiguation, not a correction — no number changed.

The E4 sentence claimed more than its own block: "that **they** have been up for three days"
from a measurement of the oldest one. Now "the oldest of them".

### Three plants that could not run, and one row that could not be parsed

CI failed twice on this release's work, and neither failure was noise.

A ledger row wrote a pytest filter as a backticked `-k a|b|c`; markdown does not care about
backticks, so two pipes split one cell into three and that row carried ten cells against a
header of eight. Locally the damage sat in a column nothing read, so every gate run passed.
Every `REQ` row must now match the header's cell count, with the remedy named in the refusal.

Then three schema plants died on `KeyError` before reaching their own `PLANT DID NOT LAND`
assert, because the new `check` rule added an `allOf` branch keyed on `not: {const: parked}`
and each plant indexed the const directly. All three traverse tolerantly now. **The assert
catches a plant that does not land; nothing catches a plant that cannot run** — the third
instance of that class in three days, and it is filed family-wide rather than here.

Guards: 389 → **390**. The new rule arrived without a plant, which this repository's own standard refuses; that is the plant. `graph.py` 114 → 129 cases.



## v1.71.1 — four shapes of a green that measured nothing

> **v1.71.0 is a burned tag.** Its entry was prepended **above** `# Changelog`, so
> `test/validate.py`'s newest-section parser read the *previous* release while the
> negative self-test planted its defect in *this* one. The two looked at different
> sections, the plant proved nothing, and CI failed with *"the release entry claimed a
> guard count the workflow does not define"* — which is the R-001 failure the plant's
> own comment describes, reproduced by the release that shipped the doctrine about it.

Four issues, one class: a signal that reports success while checking nothing. All four
survived at least one release in a real project, and none is visible to inspection — the
command reads correctly, the test name is accurate, the document's rows look settled.

### The false-success table gains two shapes, and its rules go from two to four (#48, #49)

**Read through a pipe.** GitHub Actions runs `run:` under `bash -e` **without** `pipefail`, so
`npm test 2>&1 | tee ../test.log` concluded `success` over its own `# fail 55`. Then the same
author did it by hand hours after fixing it: `check-docs.sh | grep -E '^(OK|FAIL)' | tail && git
commit` committed over a `FAIL` printed to their own screen. **This is the least visible entry
in the table because the command reads as diligence** — `check.sh | grep FAIL` looks like
somebody being careful.

**An absence with no subject.** A viewport suite pinned a responsive rule as a pair: the column
visible at 1280, absent at 1279. The column had been removed from the product months earlier, so
the desktop half failed and the compact half **passed at every width**. The test named after the
compact band proved nothing about it. This is the complement of *watch the green fail against a
planted defect*: that rule finds a check which **cannot fail**; this one finds a check which
**cannot succeed meaningfully**.

### A check with a wrong premise can still be the thing that finds the defect (#40)

A new check going red on day one invites one reflex — *the check must be wrong, relax it*.
A guard asserted two constants for "the price of one unit per year" were equal; the premise was
wrong, they belong to two different products. Reading further, the disagreement was **visible to
customers**: both still sell from one page, and the note under the volume table promised a
discount computed from the header's price while the table's numbers gave roughly half of it.

`gates.md` now says to **separate the premise from the observation before touching either**, and
to relax the assertion only after what it surfaced has its own record — otherwise the finding
leaves with the check that found it.

### A hand-corrected document drifts back within one run (#39)

Four boards consolidated into one, every row re-checked; within 24 hours a row settled in code
that morning read `open` again — in **two** places, because a row in a section table and again
in a summary has to be closed twice. **A document's claims are never executed**, so nothing
distinguishes a row that *is* true from one that *was* true, and the audit correcting it is the
only reader that checks.

`documentation.md` gains the rule: a correction is done not when the rows are right but when
**something other than the next audit** will notice them going wrong — with the four claim types
and what makes each self-checking. Where a claim genuinely cannot be derived, **say so in the
row**; correcting it silently a second time teaches readers that somebody else is checking.

> **After the tag, on the same tree.** `v1.71.1` is cut, and the guard-count claim
> `test/validate.py` reads is the newest `## vX.Y.Z` section's — which post-tag is this one,
> with no version heading yet open for the work that follows. So the live figure is stated
> here rather than inside a released sentence, and the released sentence below is not edited:
> B-080 closed on 2026-08-19 with eight plants and TP-02 with five on the same day, so
> Guards: 376 → **389**. The guard has no home for a count between a tag and the next bump;
> filed as `B-104`, and the note is what keeps the number true meanwhile. **The bold belongs
> on the number alone**: the plant that corrupts this count reads `Guards: N → **M**` out of
> the raw section, so bolding the whole phrase left the validator reading a count no plant
> could still corrupt — which is the form this note was introduced with, and no second
> count-shaped figure belongs in this section for the same reason.

Guards at the tag: 376 → 376. No guard was added or removed — that release is doctrine, and
each of the four rules is cited from the reference that owns it rather than restated.

Closes #39, #40, #48, #49.

## v1.70.0 — the stemmer cannot conjugate, so the description says the other form

`запиши решение` — the imperative a person actually types — reached no route at all, while
`evidence-docs` advertised the infinitive `записать решение`. The umbrella's matcher stems
`записать` to `записа-` and cannot reach `запиш-`: the с/ш alternation is a conjugation class,
not an ending, and `lib/triggers.js` says in its own header that it is *deliberately NOT a
morphological analyser*.

**So the fix is here rather than there.** Teaching a load-bearing stemmer one conjugation
class for one trigger was measured and refused (`B-84` on the umbrella's board); advertising
the second form costs **19 characters in a description with 124 free**. The description now
carries both, and the umbrella routes `запиши решение`, `запишите решение` and
`запиши решение по архитектуре` to `evidence-docs`.

**One false positive, measured rather than overlooked.** It also fires on «запиши решение
суда». A court decision does not occur on this machine and the cost of the hit is one injected
line — where `аудит` was refused against `аудитория` precisely because that word is common.
The trade is named here so a later reader does not have to re-derive it.

Coverage on the umbrella's own corpus: **64/15 → 65/14** of 79 prompts.

Guards: 376 → **376**. No guard was added or removed — this release changes one description
and nothing it asserts is new; the umbrella's fixture that every trigger is advertised is what
holds the pair together, and it lives there rather than here.

## v1.69.0 — the work graph, and a check that mentions is not a check that binds

**Module 1 of the role-agent programme, complete** — T-1 through T-7, briefed in
`docs/evidence/specs/2026-08-17-role-agent-graph-brief.md`. The graph is on disk, a script
walks it, a verifier closes one node at a time against a seven-key verdict, and the loop
reads a queue rather than its own recollection.

**Counted at the close, not carried from a section above:** 376 guards · 114 graph fixtures · 24 exposure fixtures · 9 verbs on `graph.py` · 35 reference files · `npm run test:all` exits 0 over eight suites. The figures in the sub-sections below are each true at the moment that sub-section landed, which is why this line exists.


**`graph.schema.json` and `graph.example.json` ship**, and `test/validate.py` reads
them. `.task-pipeline/graph.json` is the queue the loop walks — a run artifact, never
committed by the skill, so what ships is the schema and one example that exercises it.

**The first draft of the check asserted membership in `required` and nothing else,
and an independent reader defeated every requirement it claimed to enforce.** Standing
instruction `R-005` exists for exactly that — *your own reading of your own check is
the reading that missed it* — and this is the first time it has been run on a check
this repository added. Eight bypasses, all now refused and each watched refusing:

| Bypass | Why it worked |
|---|---|
| `nodes` declared an object map, `items` left as decoration | `items` constrains arrays only, so every element check was vacuous — REQ-001, 002 and 003 defeated at once |
| `owner` in `required`, `minLength` dropped | a node whose owner is `""` satisfies `required` and dispatches to nobody |
| `owner` typed `["string", "null"]` | the same, with `null` |
| `edges` requiring `payload` and neither endpoint | an edge is from, to, and what it carries |
| `items` given as a tuple | binds element 0, frees the rest — and crashed the check rather than failing it |
| a name in `required` that `properties` never declares | constrains nothing at all |
| a two-hop `$ref` | reported five fields missing that were not missing |
| an example of `{"nodes": [], "edges": []}` | validates against any schema and demonstrates none of it |

**And one claim in the schema's own prose was false.** It said `done` implying
evidence was beyond JSON Schema. Draft-07 `if`/`then` states it exactly, and now does
— so a node called done by assertion is refused **by the format**, before any script
runs. The line between "the schema's job" and "the script's job" moved to where the
format actually puts it: what remains for `graph.py` is cross-document — whether an
owner names a role that exists, whether `serves` resolves, whether the edges cycle.

**A NameError, found by the reader and not by the author.** The skip path appended to
`_skips`, which exists in a **sibling repository's** validator and not in this one. On
any machine without `jsonschema` the run died on a bare traceback and the ~250 checks
below it never ran; CI could not see it, because CI installs `jsonschema` first. The
accumulator here is `_UNLOOKED`, and the one-line fix that defines `_skips` would have
been worse — a silent skip, which `test/validate.py:395` forbids by name.

### T-2 — the walk, and the promise it exists to keep

`scripts/graph.py` ships: `validate`, `next`, `goal`. Stdlib only, verified by
parsing its own imports — `references/portability.md` makes `scripts/` the one
Claude-Code capability that travels, and a dependency here would have made the
graph Claude-Code-shaped.

**The design's central claim is now a measurement.** A 400-node graph is 51 KB on
disk and produces a **27-byte** frontier; a 4-node graph produces the same 27
bytes. Context cost is **flat in graph size**, which is the property every other
part of this programme rests on — and it is why `next` prints the frontier and
nothing else. That line enters a context on every iteration of every loop.

It checks the three things a schema cannot reach, and only those: whether `owner`
names a role that **exists** (with the misspelt near-miss caught separately from
the absent one, per `R-008`'s enumerate-the-shapes rule), whether `blocked_by` and
the edges name nodes that exist, and whether the edges **cycle** — the one failure
of this design that looks exactly like slow progress.

Exit codes are the contract per `R-004`: `3` is *nothing left to do* and `4` is
*nothing runnable*, because a finished graph and a stalled one are different facts
and a caller that cannot tell them apart will wait on the wrong one.

`test/graph_test.py`, **14 cases**, joins `npm test`. This is also the first
`scripts/` in this repository, so `CLAUDE.md`'s sentence about the only executable
code being two installers and the validator was false the moment it landed, and is
corrected in the same change.

Guards: 351 → **376**. Twenty-three plants across the module, structurally distinct rather than variations,
each asserting it landed before the validator runs.

### Stage 9 — the third artifact, and one false alarm I raised myself

The code graph was **33 commits behind** and its report described a *different* graph: 1787
nodes and 1847 edges in `GRAPH_REPORT.md` against 1535 nodes in the `graph.json` beside it,
with the report the older of the two. `graphify update .` re-extracts without an LLM call, so
the refresh cost nothing but time: **1866 nodes · 1983 edges · 231 communities**, stamped at
`26ac6dd`, and the report now agrees with the graph exactly.

**The hubs are seven doctrine sections and three test helpers, and no undocumented code
seam.** `project()`, `exposure()` and `row()` are hubs because twenty-four fixtures call them
— scaffolding, not architecture. That `graph.py`'s own functions are *not* hubs is the
informative part: nine verbs with little internal coupling is what the design intended.

**And I raised a false alarm on the way, which is worth recording because of how it read.**
The first measurement said *1535 nodes and zero edges* — a graph that answers no reach
question at all, which is exactly the failure `references/knowledge-graph.md` warns of, since
a wrong graph carries the authority of a machine. It was wrong: edges live under `links` in
this format, and there were 1585 of them. A check that reads the wrong field reports the most
alarming possible state with total confidence — the same shape as a check that reads the
wrong subject, one axis over, and the reason the second measurement was taken before anything
was filed.

**Disclosed rather than skipped in silence:** 231 communities now carry 156 saved labels, 154
of them renamed by their hub. Refreshing the names needs an LLM call and was not made, so the
community names in the report are hub-derived and not semantic.

### Stage 6 — the full suite, and the thing it found was the suite itself

`npm run test:all` ran six suites and **`graph_test.py` was not one of them.** 114 fixtures —
the whole of module 1 — lived in `npm test` and outside the command named *all*. Every command
in `test:all` passed, so *the full suite is green* had been a true sentence about a smaller set
than it names. `exposure_test.py` was worse off: **24 fixtures in no script at all**, testing
the very file this release extended with the staleness section.

Both are in now, and a guard **discovers** the suites rather than listing them — every
`test/*_test.py` and `negatives.py` must be reachable from `test:all`, resolving one level of
`npm run`. A list there would drift exactly the way the thing it checks drifted.

**Its own first run was wrong, and said so.** Substituting script names in declaration order
made `npm run test` a prefix of `npm run test:probe`, so four suites were reported absent that
the chain reaches. Longest name first.

**Then the full suite found two rotted CI plants — both rotted by edits made in this release.**

- *coverage stops refusing a requirement nothing serves* replaced the first
  `return 1 if bad else 0`, and that line **stopped being unique** the day `cmd_close` landed:
  the plant disarmed `cmd_validate` instead and the guard, correctly, stayed green. This is a
  new shape of an old class — a plant pinned to a literal usually rots because the literal
  disappears; this one rotted because the literal **multiplied**. It anchors inside
  `cmd_coverage` now.
- *a worked GATE verdict that prints no disclosures* matched a sentence that B-064 appended
  `· holds: 0` to, hours earlier. It matches the line's **shape** now.

Both were watched landing and firing before the suite was re-run. `test:all` → **exit 0**
across eight suites: 376 guards, 114 graph fixtures, 24 exposure fixtures, 9 property checks,
7 + 7 artifact fixtures, the release-gate harness and the documentation gate.

### T-7 — the doctrine that names the graph, and module 1 closes

`scripts/graph.py`, `graph.schema.json` and `.task-pipeline/graph.json` had shipped and **no
doctrine file named any of them.** The schema disclosed it about itself: its `queue`
description said `continuity.md` did not yet know about `work-graph`. A capability with no
doctrine is one an agent meets by accident, and the run that meets it by accident is the run
that reads the graph itself — which is the one thing the design exists to prevent.

`references/work-graph.md` ships: what each field is for and the failure it prevents, the
nine verbs with their exit codes, the three invariants a schema cannot state and the fourth
reason `violations()` restates the ones it can (**the schema is never applied to a live
graph** — `graph.py` is stdlib by design, so a rule checked only against the shipped example
is a rule the run does not have), and what the graph deliberately does not do.

**Stage 2 now writes it and its gate reads it.** The queue was already declared there — *the
queue exists here, so the loop arms here* — and the graph is where that declaration becomes
walkable: the frozen REQ ids so `serves` resolves, one node per unit of work with its owner
and what it touches, an edge per dependency **naming what it hands over**, then
`graph.py validate`. A graph that does not validate is not a queue, and `next` refuses to
walk one. `continuity.md` prefers it over the module map and the task list for a measured
reason rather than a taste: 400 nodes and 4 produce the same 27-byte frontier.

**The verb list is discovered from the script, not typed into the doctrine.** Two homes for
one list is the class B-084 recorded twice in a day, and the plant is a tenth verb shipped
without a doctrine row — refused.

**And the position hole appeared a third time.** `graph.py validate` is named in stage 2's
body and in stage 2's gate, so a file-wide search was satisfied by either: removing it from
the body left the gate to cover for it. Body and gate are checked separately now, as are
`SKILL.md`'s stage-table row and `stages.md`'s prose — the stage list is compared across
three surfaces, so a criterion on one is a criterion the others quietly drop.

Six planted defects watched refused. **Module 1 of the role-agent programme is complete:
T-1 through T-7.**

### T-5 — `close` consumes a verdict, and the verdict grew its seventh key

`verdict_violations()` had **no CLI verb**: the gate this module's own docstring calls *the
thing `close` consumes* was reachable only from the test suite, while `agents/verifier.md`
told an agent to run `graph.py close`. Shipped doctrine pointing at an absence — the class
B-080 is about, in the file that names it.

`close <id> --verdict <path>` checks the verdict, closes the node, applies `replan.add` and
`replan.park`, records a revision, and prints the goal with the new frontier count.

**A stop closes the node and refuses the next step.** `replan.possible: false` means the run
cannot continue around what it found — not that the work just verified did not happen.
Exiting 0 there would let the loop carry on past a stop; discarding the close would throw
away a verdict somebody earned. Both directions are fixtured, and the CI plant is the first
of them.

**`close` stamps the commit; the verifier never supplies it.** Evidence is prose, and a
verdict written after the tree moved is evidence about a different tree. An agent cannot name
the wrong commit if it is never the one naming one. Outside a checkout the stamp says
`unavailable` and why — canon 9a.

**The seventh key is `not_verified`, and it is the one people collapse into `not_done`.**
`not_done` is *asked for and absent*; `not_verified` is *present and unchecked* — the second
ships and the first does not. `npm test` has printed `unlooked: N` for releases, so the
pipeline named the concept everywhere except in the verdict that closes work with it. An
empty list is a valid answer; silence is not.

**And it walked straight into B-084's class again.** `close` wrote `verb: "close"` into the
revision log while the schema enumerated only `add` and `park` — so the first `close` wrote a
graph its own shipped schema rejects. The fixture asserting *the graph after a close still
validates* **passed**, because `violations()` never reaches an enum; a `jsonschema` probe
caught it. Both ends now agree from one place, the runtime enforces the set, and a fixture
compares the two homes directly rather than trusting either.

`test/graph_test.py` → **114 cases**.

### B-092 — the report an operator actually reads

Every gate computes exactly what a not-verified field needs: `abstained` for claims the run
declined to make, `unlooked` for checks that did not look. **None of it reached the
hand-back** — four sections and two counters, none of which said what the claim covers or
what was never checked. So a run could hand back a report honest sentence by sentence and
still be **indistinguishable from a run whose checks never looked**, which is the failure
`references/progress.md` names three separate times about other things.

`SCOPE` and `NOT VERIFIED` are in the block now, and in the `hand:` ledger shape beside it —
the block is transient and the ledger is what survives a compaction, so a field in one and
not the other is lost exactly when it is needed.

`NOT VERIFIED` is **populated from the disclosures rather than composed**: the `abstained`
and `unlooked` sets in words, plus anything built this iteration that no check touched.
Composed by hand it becomes a summary of the parts somebody remembered. And the literal
`none within the stated scope` is required for the empty case, because an empty field and
*nothing inside what SCOPE names is unverified* read the same and are not the same — canon
9a, one artifact over.

**Three of the five plants defeated the guard first, all by the same hole: either side
satisfying a check meant for both.** A search for the words anywhere in `progress.md` passed
a block that carried neither, since the doctrine discusses them in prose throughout — it
reads **inside the block** now. And a search for `scope` among `run.md`'s `hand:` lines was
satisfied by the *example* while the *shape* had lost it, and vice versa — each `hand:` line
is now checked against its own continuation, shape and worked example alike, because an
example that omits what the shape mandates teaches the omission.

One miss was mine rather than the guard's: the plant harness filtered failures for `B-092`
while that check cited only canon 9a, so a working guard read as a hole. The attribution now
names both.

### Canon 9a — a measured zero and an unmeasured quantity may not print the same

This arrived **three times under three names** in one programme before anyone named it:
*State zero out loud* for the code graph, `unanchored`/`unresolvable` for the verification
ledger, and `unmeasured` for `graph.py doctrine` — joined this release by `next` reporting
how many runnable nodes declared no `touches`. Four sites, one rule, and
`references/audit.md` is explicit that a class seen twice becomes a mechanism rather than
another paragraph.

Canon 9 already said *carry the absence*. 9a says **refuse the number**: `0 of 34 files
read` and *the recorder was never installed* are opposite facts, and a `0` claims the first
while meaning the second — the most reassuring answer available, derived from an instrument
nobody switched on.

**The check is over the shape, not the four sites.** Any verb of `graph.py` that prints a
count must carry, in the same function, a word for the case where nothing measured it. A
list of the four would not catch the fifth, which is the whole reason the rule is written
down — and the plant is exactly that fifth: a new counting verb, added and refused.

**It also caught the difference between a word being present and a word being said.** The
first version searched the whole function body, so a site that kept its `undeclared`
variable and printed `note:` instead passed. It reads **printed text only** now — the same
lesson as four substring failures earlier in this release, arriving once more in a new
costume.

Measured before writing, and it changed the work: `templates/stage-coverage.sh` prints three
counts and no absence word, which looked like a fourth instance — and is not. It
**enumerates** every unaccounted stage by name, so its `accounted for 0` is a measurement
rather than a claim. The check was scoped to what actually has the defect.

### B-093 — two runnable nodes, one mutable target

`references/planning.md` states the rule with the right teeth — *distinct is not the same as
independent, and the check is what they touch, never what they are called* — and it lived
**entirely in the markdown plan**. The role-agent design replaced that plan with
`graph.json` as the thing deciding what runs next, and the node had no field for what it
mutates. So `frontier()` ranked by `blocked_by` alone and could hand two agents two runnable
nodes that write the same file, with nothing able to report it.

`touches` ships on the node — paths, register names, remote resource ids — and `next` reports
a pair of **simultaneously-runnable** nodes sharing one. Only simultaneously: a pair where
one waits on the other never holds the target at once, and reporting it would be a warning
nobody can act on, which is how a warning becomes noise.

**Both reports go to stderr, and that is a contract rather than a preference.** The frontier
rows are parsed one per node and are the one line paid for on every iteration of every loop
— a warning among them reads as a node.

**And the third state is the one that matters: nobody declared anything.** A frontier whose
nodes carry no `touches` produces no pairs, which looks exactly like a frontier that was
checked and found clean. So `next` prints how many runnable nodes said nothing — the same
shape `doctrine` refuses to print `0` for, one axis over.

**Three existing fixtures went red, and they were right to.** They asserted *the frontier
and nothing else* by reading stdout and stderr merged, so a disclosure written to stderr
looked like a violation of the width contract. The contract is about stdout; the helpers
`run_out` and `run_at_out` read that stream alone, and a helper that merges the two cannot
tell the contract from its breach. Six planted defects watched refused, including both
disclosures relocated to stdout.

`test/graph_test.py` → **101 cases**.

### B-065 — what the invariants bind together, coordination must guard together

Two halves of this row had gone stale and the third could not be mechanised, so it was
closed by measuring all three rather than by taking the easy one.

**Stale, and the measurement says so.** *«six registers under lease»* — `idRegisters` is
deliberately **empty**: the `fs` backend cannot reserve an id safely, and a declaration that
cannot be served reads as a capability nobody then writes the procedure for. *«the same
config in the other projects»* — measured: **all eight** family repositories carry one.

**Genuinely open, and now closed.** The version-sync invariant names **five** surfaces that
must move together; four were lease-guarded. The fifth is `SKILL-CARD.md` — whose omission
had already surfaced once on a release bump, from the validator rather than from a reader.
Two agents bumping a version collided there with no lease, which is not hypothetical: this
project lost four version numbers and a `files[]` entry to exactly that. `SKILL-CARD.md` and
the carry-over ledgers are guarded now.

**The surfaces are discovered, not listed.** A file *declaring* the current version — JSON
`"version": "x"` or the card's `| **Version** | x |` row — is a surface a bump touches, and
each must match a `guardedFiles` glob. A list here would drift from the invariant exactly
the way the last one did; watched catching a `registry.json` created for the test and never
mentioned to the check.

**And the habit was promoted rather than left as a row nobody can close.** *Take the lease
before the edit, not after the collision* is `R-009` now, with the retirement condition the
doctrine requires. It is a standing instruction and not a mechanism because whether a write
is *about to* happen is not a state a script can read — the guard refuses an unleased edit
*at* the edit, which is already too late to have avoided the race. B-75 is the evidence: a
second session committed to the umbrella with no leases and **invisible to `agent_sync
status`**, so the config being present is not the habit being held.

Five planted defects watched refused.

### B-061 — which doctrine a run actually read, and the one number it must refuse to print

The bundle is **34 reference files**. A run reads some subset and nothing recorded which,
so **a skipped file and a read one were indistinguishable** — the class every guard in this
repository exists to catch, left standing over the doctrine itself.

A `PostToolUse` hook on `Read` now appends `read: references/<file>.md` to the run ledger,
deduplicated, and **always exits 0**: a hook that can fail a `Read` breaks every turn in
every session, including sessions of packs that never asked for this one. It is
hook-written for the same reason `gate:` is — a claim about what somebody read, written by
the party the claim is about, is not evidence.

`scripts/graph.py doctrine` reports it, and **the state that matters is the one where it
must not print a number.** No ledger, or a ledger with no `read:` lines, prints
`unmeasured` and says why: the hook being absent and the run having opened no doctrine are
**opposite facts**, the ledger cannot separate them, so neither is claimed. `0 of 34` there
would be the reassuring answer to a question nobody asked, over 34 files nobody checked —
and that is precisely the shape that went unnoticed for a whole bundle.

Where the hook did fire, it prints the count **and every unread file**, because a number
says there is a gap and not where. It is a disclosure — no floor, no direction, never a
target: a run that needs four files and reads four is not worse than one that reads thirty,
and the moment the number becomes something to raise, a run will open files to raise it.

**No per-file reading floor was invented.** Stage 0's mandatory items are the floor that
exists and they are not per-file; declaring one inside a measurement would be a doctrine
decision smuggled in as a count.

Two existing guards caught this change as it landed, both correctly: a relative link in a
seeded template (which resolves from `templates/` and nowhere it is seeded to), and **a
ledger shape with no reader** — `read:` had to be named in the doctrine that consumes it
before the template could declare it. Seven planted defects watched refused.

### B-064 — a worked example is the executable half of doctrine, and now something checks one

Three times in one release a rule moved and its own example did not. An agent copies the
example literally and paraphrases the prose, so **the example is what ships** — and nothing
compared one against the rule it illustrates.

Now something does. Every `GATE <n> <name>: PASS|FAIL` block across `references/` and
`templates/` is read and required to carry the `holds:` line `gates.md` says every gate
prints. Three of the seven did not; they do now. And the page that **states** a mandate must
carry a conforming example of its own — the prose gets paraphrased and the example gets
copied, so the page stating a rule is the page that most needs one.

**The unit is the block, and that is not a detail — it is the whole finding.** A verdict is
its `GATE …` line plus the indented continuation beneath it. Measuring by *line* said five
examples lacked `holds:`. Measuring by *block* says three did: two carried it on a
continuation line all along.

**So the first version of this fix was wrong, and this check caught it ten minutes later.**
Reading line-wise, `holds: 0` was appended to two blocks that already said
`holds: 10 — none — enumerated 8/8 classes`. Two values for one disclosure in one verdict is
**worse than none**, because a reader picks one and copies whichever they picked. Both
duplicates are reverted, and the guard now refuses a repeated disclosure as well as a
missing one — a rule it learned from being broken by the change that introduced it.

Six planted defects watched refused: a continuation-line disclosure removed, an inline one
removed, the disclosure renamed inside an example, a **new** example added without it, a
second contradicting value, and the stating page losing its own example.

### B-076 — a ruling is not a measurement

Gate types were `auto` and `manual`, and that was one short. A reviewer's ruling, a check
that the scenarios are coherent, a verdict that a mockup is good — none has a complete
deterministic check, and all three rode in `auto`, **indistinguishable from an exit code**.
A coverage table then cannot tell a measured row from an opinion, and the role-agent
programme multiplies it: `reviewer`, `ux`, `ui` and `market-analyst` produce judgement by
design.

`judgment` ships. `auto` now means only what a machine established, and a judgment gate
**must name its `judge`** — the schema refuses it otherwise. That obligation is not
bookkeeping: a ruling with no author cannot be weighed for independence, and independence
is not a property of *having* a reviewer. This pipeline's own `R-005` reader shares a
model, instructions and repository with the author it reviews, differing only in context.
It is a real second reading and it is **not** a deterministic runner, a contract at another
boundary, or an external system. Naming the judge is what makes that difference visible
instead of assumed.

**It generalises a rule this repository already had in one place.**
`templates/verification.md` turns a coverage verdict of `review` into `none` in the `Auto`
column, because that column records what a machine established. That is the `judgment` type
applied to one column, and it has been sitting there being right.

**Which of this pipeline's own gates are judgement is deliberately not decided.**
`references/gates.md` says gate assignment is the operator's call and the framework fixes
none — so shipping a reclassified stage list would contradict the sentence above it.

**Eight planted defects, all refused on the first attempt — including the two shapes that
defeated every guard before this one.** Renaming the doctrine row to `judgement` and the
section to *About judgment gates* both fail now, because the checks anchor on a line's
opening cell rather than searching for a word. That was the session's repeated lesson —
four guards had been beaten by a substring — and this is the first one written with it in
hand.

### B-081 — proof expires, and the ledger had only one end of it

The verification ledger tracked rows nobody had **ever** confirmed and had no notion of a
row whose confirmation the tree has since **overtaken**. A row verified at commit A read
`verified` after commit B, forever. Those are the same failure from two ends, and only one
end was instrumented — so a ledger could read fully green over a tree where every check ran
against code that has since moved.

**This is a port, not a design.** `references/knowledge-graph.md` already gives the code
graph a stamp, a distance, three states, and a marker on every non-current one. The same
contract, applied to the ledger: `Observed at` is the commit the check ran against, and
`exposure.sh` reports **current · behind · unresolvable · unanchored** — a disclosure with
no floor, no direction and never a target, exactly like the `never` column beside it.

`behind` means **unproven for this tree, never wrong.** The section knows the distance and
does not know whether the commits between touched anything the row covers; claiming more
would be the estimate-printed-as-measurement this pipeline refuses elsewhere. And
**invalidation is not deletion** — an overtaken row is true about the tree it observed and
stays; re-observing appends.

**Where it prints turned out to matter as much as what it prints.** The first placement put
the section after the check-list, and `exposure.sh` exits early when nothing is unverified
— so the counts were invisible in exactly the state where they matter most. `0 unverified`
is the sentence most likely to be read as *nothing to look at*.

**Three of the eight plants defeated the guard on the first attempt, and one of them for the
fourth time this session.** Checking `"staleness" not in output` passed a section renamed to
`was-staleness`, because the old string is a substring of the new one; the guard anchors on a
line *beginning* `staleness —` now. Checking `"not trusted" not in output` passed a plant
that stripped the marker from the `behind` row only, because the unresolvable row still
carried one — it is checked **per state** now. And nothing asserted the **shipped** template
carried the column at all, so every project seeding it would have got a section dormant
forever, and dormant is green. All eight refused now.

### B-087 — the pointer is not the path

Stage 10 already required `git submodule status` with no `+` and every repository clean
and pushed. That is a statement about **commits**: the parent points at the child's newest
one. It proves nothing about whether the two versions work *together*. A parent can point
at a green submodule whose contract the parent's own code calls with the previous
signature, and every check passes — the child's suite ran against the child, the parent's
against the parent, and no check ran across the pointer. Neither repository looks wrong
alone, which is how this survived being written down twice.

`templates/convergence.sh` ships, and the criterion fires **only where a component
pointer moved in the range being accepted** — a range that crossed no boundary has no seam
to prove, and demanding a record for it is how a gate becomes noise. Where one moved, the
acceptance owes a named cross-component path, the exact versions it observed, and the
observation to the same standard a single REQ meets.

It also checks the thing `git submodule status` **cannot see: whether the pinned commit is
published at all.** Measured here on 2026-08-16 — a release tag failed CI at checkout
because the parent pinned a commit that existed only on one machine, and `submodule
status` showed no `+` because the pointer matched the *local* head.

**Two things happened on its first live run, and both are the point.** It found a real,
current defect in the umbrella: the parent's pointer and the child's HEAD disagree, so a
clone would get a different tree than the one tested. And it found a defect **in itself** —
the published-pin section read `git -C <c> rev-parse HEAD`, the *child's* HEAD, where it
needed `git rev-parse HEAD:<path>`, the parent's pointer. Those are the same fact only
while they agree, and they disagree in precisely the case the section exists for. So its
first live run reported about a commit the parent does not pin.

**The gate does not read the script; it runs it over four shapes built from real git
repositories** — a repository pinning nothing (dormant and green, because a gate that
starts red teaches its project the gate is noise), a range touching no component, a moved
pointer with no record, and a record that names no version. Five planted defects watched
refused, including a verdict block that prints FAIL and returns 0.

### B-086 — what produced the proof

Every artifact here recorded what was done, what proved it, and whether a person looked.
None recorded what **produced** it. Two runs six months apart, one under v1.40 doctrine
and one under v1.69, leave indistinguishable coverage tables — so a defect traced to a
doctrine change cannot be scoped to the runs that carried it.

`graph.py producer` prints seven fields, and **needs no graph**, because it is wanted
beside an acceptance artifact rather than inside a run. Three resolve from the tree —
the skill version from the plugin manifest, a digest of the project's `pipeline.json`,
and `git rev-parse HEAD`. Four belong to the harness (`actor`, `model`, `runtime`,
`trace`) and are read from named environment variables a project wires once.

**A field that cannot be resolved prints anyway and says why.** An omitted field is
indistinguishable from one that was checked and found empty — the rule every disclosure
in this pipeline already follows, applied to the one artifact that had no disclosures at
all. And `model` is deliberately **not inferred**: naming a vendor id in a shipped skill
is forbidden here, and inferring the wrong one is worse than saying nothing.

`templates/verification.md` carries the block above its rows, with the command that
computes it, so it is pasted rather than typed.

**Two harness defects surfaced while building this, and both were worth more than the
feature.** A fixture raising anything but `AssertionError` used to abort the whole suite —
one `KeyError` hid every case after it, and a harness that stops at the first crash
reports fewer failures than exist. It reports a `CRASH` line now and keeps going: the
count went from 1 visible failure to 4. And the guard could not observe the
no-manifest branch, because this repository always has a manifest — so a version *guessed*
as `task-pipeline@unknown` passed. That branch has its own fixture now, copying the bundle
alone, which is exactly what a plain-skill install is; watched failing against the guess.

`test/graph_test.py` → **93 cases**.

### B-085 and B-077 — the one edge between intent and execution, and the relation over it

`serves` was a non-empty string and nothing more, so `serves: "REQ-999"` and
`serves: "asdf"` passed every gate identically — and that field is the **only** edge
joining the intent graph to the execution graph. T-2's own DoD claimed *«every `serves`
resolves»* and nothing did.

The graph now carries `requirements`: the REQ ids the brief froze, **required and
non-empty**, plus optional `goal_clauses` for release work no requirement names.
Enumerated rather than substring-matched against the goal's prose, because matching a
sentence is the kind of check that produces confidence without correctness. A `serves`
resolving to neither is refused, with a near-miss hint.

**And `add` refuses to invent a requirement.** The REQ table is frozen at stage 0 —
adding to it is free and the *brief* does it, not a node. The refusal says so and lists
what is available, because an agent told only «no» will try a synonym.

**`graph.py coverage` computes the relation, and says which quarter of it it cannot
see.** `references/acceptance.md` defines the path a requirement takes and an agent
walked it from a checklist, one REQ at a time — the pipeline's own definition of a rule
that should have been a mechanism. Three directions are now computed: a requirement no
node serves, a requirement whose every node is **parked** (covered on paper and by
nothing that will run), and each requirement with the nodes and statuses serving it. The
fourth — an evidence row closing no requirement — lives in `docs/evidence/verification.md`,
which this script does not read, and **the report says that out loud**, because a report
silent about its own blind spot reads as the whole relation.

**Two of the guards for this were defeated on their first attempt, and both by shapes
this file has now met three times.** A source scan for `cmd_coverage` passed a
renamed-and-unwired `_cmd_coverage_disabled`, because the old name is a substring of the
new one. And the guard ran `coverage` only against the shipped example, which is fully
covered on paper — so a `return 0` that had stopped refusing anything passed. Both are
behavioural now: the example supplies the **failing** control (it has a parked-only
requirement, and refusing it is correct), a copy with the parked node removed supplies
the passing one, and the subparsers are **built from the dispatch table**, so a verb
argparse accepts and the dispatch lacks cannot exist — it used to raise `KeyError`, which
is a traceback where a named refusal belongs. Seven planted defects watched refused.

`test/graph_test.py` → **85 cases**.

### B-084 — the mutation verb was drawing chronology

The graph stored one fact in two unlinked places. `blocked_by` is what `frontier()`
obeys; `edges` carries the `payload` the schema requires — and nothing read it past a
from/to existence check. So `references/planning.md`'s fake-edge test, stated for the
markdown plan, was **unenforceable on the artifact that replaced the plan**, and
`graph.py add` wrote the first field and never the second. Every node added mid-run
therefore created a dependency whose payload was unnamed *by construction*. Measured by
the four-way manifesto audit: adding a node to the shipped example gave 5 nodes, 2
edges, `validate` exit 0.

Four things move together, because separately each leaves a hole the others cover:

- **`violations()` refuses an edge whose `payload` is missing or blank**, and refuses a
  `blocked_by` with no payload-bearing edge **in the blocker→blocked direction** — a
  backwards edge no longer satisfies a dependency.
- **`title` and `serves` must be non-empty at runtime.** Both were schema-only, and the
  schema has never run against a live graph, so `serves: ""` passed the gate while the
  format forbade it.
- **`add` takes `--carries`**, one per `--blocked-by`, pairing in the order written, and
  writes the edge **with** the node. A count mismatch is refused and names both counts.
- **`add` takes `--why`, and there is now a revision log.** `park` demanded a reason
  from the start and `add` demanded nothing, which left half the graph's revision
  surface silent — and a graph that changed for reasons nobody recorded can always
  explain its own completion by appealing to a plan that existed only at the end. Both
  verbs append `{verb, node, why}`; the schema requires all three and requires `why` to
  hold a non-whitespace character; `next` never prints the log, because the frontier's
  width is what a loop pays for on every iteration and this grows.

**Tightening the rule invalidated the fixtures that had relied on it being loose**,
which is the clearest evidence it bites: the test helper now *derives* an edge for every
`blocked_by` it builds, and the one fixture that needs a dependency with no edge asks
for it explicitly. Four planted defects were watched being refused, including a
`why` pattern of `^.*$` and a nullable `why` — the two shapes that defeated this file
twice already today.

`test/graph_test.py` → **75 cases**.

### The npx install path lost the verifier without saying so

`agents/` is a Claude Code plugin capability, and `install.sh` and
`bin/task-pipeline.js` copy the skill directory and the command and nothing else. That
absence is the **design** — the brief chose plugin agents with honest degradation. It
was silent, which is the part that was not: an operator on the npx path reads doctrine
naming `task-pipeline:verifier`, finds a name that resolves to nothing, and nothing they
ran ever mentioned it.

Both paths now print what they are not installing, how many files it is, that **every
role still runs** — on the main thread rather than in its own context, which costs
context and speed and not doctrine — and the two commands that get the agent-backed
version.

**The guard RUNS the installers against a throwaway `HOME` rather than reading them**,
and that decision was forced twice. The first version scanned the source for the printed
string — and the first draft of this very fix defined `discloseAgents()` and never
called it, which satisfies a source scan exactly. The second was defeated by a
substring: `bin/task-pipeline.js` already prints *"Any agent (70+): npx skills add…"*,
about the seventy agent products this skill installs into, and a check for the word
`agent` passed it while the real gap stood untouched. It matches `agents/` with the
slash, in output, from a real run. Three planted defects watched being refused, the
dead-code one included.

### The R-005 read of T-3 — fourteen findings, and two of them were critical

The reader that standing instruction `R-005` requires was given the wave and told to
defeat it. It did, and the two worst were in checks written that same hour:

**The new schema check read the rule's shape and never its behaviour.** It asserted
that `parked_reason` carried a `pattern` — and `"^.*$"` is a pattern. Swap it in, drop
`minLength`, and the whole gate stays green over a schema that accepts `parked_reason:
""`. This is the fourth time this file has been defeated by the same class: a name in
`required` constraining nothing, a nullable type, a decorative `items`, and now a
pattern that matches everything. **The check now RUNS the regex** — it must reject
`""` and `"   "` and accept ordinary text — because presence has never once been
behaviour here.

**And the same field was left nullable.** `pattern` and `minLength` are string-only
assertions, so `type: ["string", "null"]` satisfies both vacuously and `parked_reason:
null` sailed through. The check three screens above tests `owner`'s type for exactly
this reason; the new field did not inherit it. It does now, at both ends of the rule.

**The third was worse than either, because it disarmed both rules at once.** Add one
impossible name to each `if.required` and, under `additionalProperties: false`, no node
can ever match — `done → evidence` and `parked → reason` both go inert while every key
the check reads is still in place, and `npm test` exits 0. A conditional is now accepted
only when its `if` constrains the status and **nothing else**.

**Then the finding that made a claim in this repository false.** Nothing ever validated
a *live* `.task-pipeline/graph.json` against `graph.schema.json` — only the shipped
example, at build time. So both conditional rules rested entirely on the scripts
behaving, which is precisely what the validator's own new message said had stopped being
true. `graph.py validate` now enforces what the schema states: `done` implies readable
evidence, `parked` implies a reason, the `goal` exists, ids match their shape, and
`blocked_by` does not repeat. The message is true where the run actually looks.

**The mutation verbs lost nodes, and the exit codes lied about it.** `save()` wrote to a
fixed `path + ".tmp"`, so two concurrent writers shared one inode: measured across six
runs, one exited **0 with its node absent** and another exited **1 with its node
present** — and the second is the dangerous direction, because the docstring promises a
refusal leaves the file untouched, so a caller retries and double-adds. The temp file is
unique per writer now, `realpath` runs first so a symlinked graph is written *through*
rather than replaced, and an `OSError` is a named refusal instead of a traceback.

**A unique temp file does not fix a lost update, and this programme is built for several
agents.** Four concurrent `add`s produced four nodes where five were expected — both
processes read the same graph and the second write dropped the first node, both exiting
0. The whole read-modify-write now happens under an exclusive `flock`, taken **before**
the read, because loading first and locking second is the same lost update with an extra
step. Where `fcntl` does not exist the run is told it is unlocked rather than downgraded
in silence.

**A title with a newline forged a row in the frontier.** `next` prints one row per node
and the loop reads those rows, so `--title $'harmless\nN-999  implementer  ship it'`
produced a two-node graph that printed three rows. Refused now in the verbs and in
`validate`, so a hand-written graph is caught too.

**And one of the new fixtures was vacuous.** *«a mutated graph still validates against
its schema»* checked neither exit code — with **both** mutation verbs replaced by
`die()`, it still reported `ok`. It also would not have caught the one real instance of
its own class: `add` writing `blocked_by: ["N-001", "N-001"]`, which the schema rejects
as non-unique. Both fixed, and the fixture now asserts what landed.

Every one of the seven schema bypasses was re-planted and watched being refused, none
of them by crashing. `test/graph_test.py` → **62 cases**.

### T-3 — the mutation verbs, and a priority nobody has to maintain

`graph.py` can now change the graph it walks. `add` is the dynamic backlog — work
found during a task enters the queue mid-run rather than waiting for a person to
re-plan. `park <id> --reason <text>` is REQ-012, and the reason is the entire point:
a node parked without one is indistinguishable, a week later, from work that was
quietly dropped, which is what parking exists instead of.

**The frontier is now ordered by how much each node unblocks, transitively — and the
number is computed, never declared.** A `priority` field would be something somebody
typed once and nobody revisits; this one moves when the graph does. Add a node that
waits on `N-002` and `N-002` rises to the top of the next frontier with no re-ranking
pass and no field to forget. That is what REQ-011 means by *re-prioritised after every
task*, and the fixture asserts the **order changes**, because a fixture that only
asserts the file was re-read would pass against no ordering at all.

Declaration order breaks ties, so the frontier is stable between runs. An unstable one
costs more than it looks: an agent that calls `next` twice gets a different first row
and starts the other node.

**`park` refuses without a reason, and "without" has four shapes.** Only the first is
argparse's: the flag absent (exit 2, usage), the flag empty, the flag whitespace, and a
reason already recorded that a second park would overwrite. The last one refuses *and
quotes the reason it is protecting* — the first reason is the one somebody wrote at the
time, and the second park is usually someone who has forgotten it.

`add` checks every shape before appending, so **a refusal leaves the file byte-identical**
and a caller can retry without first working out what the failed attempt did. Ids are
allocated from the **maximum in use, never the count** — ids stop being contiguous the
first time anything is renumbered, and from that moment counting hands out one that
already exists. Both verbs refuse outright on a graph that was *already* invalid and say
so in those words: a mutation that reports pre-existing damage as though the caller
caused it sends the next fix to the wrong place.

`save()` writes to a temp file beside the graph and `os.replace`s it. A crash mid-write
now loses the mutation instead of the queue. This repository has destroyed a file by
writing it in place twice, and both times what saved it was a copy somebody had made by
hand.

**REQ-012 moved from the script into the format.** The reason used to live in `note` —
a free-text field with no description and no rule, which made a park carrying a reason
and a park carrying an unrelated remark the same shape to every reader and every check.
It is `parked_reason` now, **required by the schema when the status is `parked`**,
exactly as `evidence` is required when the status is `done`, with the same
non-whitespace `pattern` the wave-2 convergence check taught this file to write.

**And that broke a guard, which is the guard working.** draft-07 allows one `if`/`then`
per schema object, so the second rule went into an `allOf` beside the first — and
`test/validate.py` read `node["if"]` literally and went red immediately. It walks `allOf`
recursively now, so a schema stating both rules inline, both in `allOf`, or one of each
reads the same. Six planted defects were watched refusing, including the inverse: the
old inline shape is still accepted, which is what a widening has to prove it did not
break. Two of the six are now CI plants; the section's running count is at the top.

`test/graph_test.py` → **52 cases**.

### Wave 2 — T-4 and T-6, and the check `build.md` puts over a fan-out

`agents/verifier.md` ships — the first agent this plugin has. It closes one node and
returns a six-key verdict, and `graph.py`'s `verdict_violations()` refuses one that
omits a key or claims `done` with no evidence. The agent file says what it cannot do
and why that matters: **it cannot ask the operator anything**, so a verdict meaning
*«I need a decision»* has to say so in `replan.why` rather than end in a question
nobody will see.

`pipeline.json` moves to `mode: dynamic` — `interval` dropped, because the schema
calls it meaningless there — and records `release.goal`.

**Then the convergence check `references/build.md` §4.2a requires over a fanned-out
group, and it earned its place.** Nine contradictions, every one of them invisible to
the three per-task reviews that had already passed:

| Found | Between |
|---|---|
| the verdict gate accepted `evidence: ["", "  "]` that the **schema refuses** — `close` would write a node its own shipped schema rejects | `graph.py` ↔ `graph.schema.json` |
| `release.goal` was undeclared in the schema, so the guard T-6 shipped **could not see the field T-6 shipped** — `additionalProperties` is true, and renaming it away kept every gate green | `pipeline.json` ↔ `pipeline.schema.json` |
| `ROLES` held ten of the brief's thirteen — and its own refusal message **named the manager while the set rejected it** | `graph.py` ↔ the brief |
| `verifier.md` told an agent to run `graph.py close`, which is T-5 and does not exist | the agent ↔ the script |
| `_goal_note` claimed the goal is *"printed above the frontier every iteration"*; nothing prints them together | the config ↔ the script |
| the schema's `queue` cited `continuity.md`, which still describes a two-item queue set that does not include `work-graph` | the schema ↔ the doctrine |
| the brief's REQ-005 required `plugin.json` to **declare** `agents`, and declaring it fails `--strict` | the brief ↔ the platform |
| *«five keys»* over a six-key object, in five places | everywhere at once |
| T-6's new guard shipped with **no negative self-test**, against this repo's own stage-6 gate | the change ↔ the gate |

Every one is fixed. Two are worth naming for the shape rather than the fix:

**`ROLES` conflated two different axes.** Whether a role ships as a subagent and
whether it may **own a node** are separate questions, and the first draft answered
the second with the first. `manager` and `business-analyst` are main-thread doctrine
*because* their job is asking the operator — that is precisely why they cannot be
agents, and it says nothing about whether work can belong to them. Both own nodes
now; `project` still cannot, because the brief defers it for having no stated job,
and a role that cannot say what it does cannot own work either.

**And the fix for the evidence bug was itself incomplete.** A cross-check fixture —
asking the gate and the schema the same question and requiring the same answer —
caught `["  "]` surviving one and not the other: the gate strips, and `minLength: 1`
counts a space. The schema now requires a non-whitespace character, and the fixture
that found it is in the suite.

`test/graph_test.py` → **29 cases**. Two of them were added here.
## v1.68.0 — the worst body in the family, and the rule that was wrong about it

**6685 tokens against a 5000 budget → 4735**, under the 4750 working limit, by
splitting rather than trimming. This was the largest `SKILL.md` body in the
ssheleg family and the furthest over — 34% — and the body loads on every turn of
every session that resolves the skill.

Most of the overrun sat in the **stage table's Gate column**, which restated
`references/stages.md` under a heading that literally says *(detail in
`references/stages.md`)*. The table is the index and the run order now; the
reference is what you read while standing in the stage. Nothing was deleted:

| Moved | To | Why there |
|---|---|---|
| Stage 10 in a project of several repositories | `references/acceptance.md` | it owns stage-10 close-out |
| Step 5's cross-cutting rules | `references/gates.md` | they fire at any stage, not inside step 5 |

and five *Prerequisites* paragraphs that restated a reference in full were cut to
the rule plus the failure it prevents — which is what a body is for — with the
procedure left in the file that owns it.

**All 38 routed trigger phrases across both skills survive verbatim**
(`node test/advertised_check.js`), and the stage list still matches across the
three surfaces the validator compares mechanically.

### The description rule was wrong, and this repository was already right

The family's shared auditor demands a description **start** with `Use when …`.
This repository's own validator refuses exactly that, and its comment says why:
Anthropic's guidance asks for **both** halves — what the skill does and when to
use it — and their own example leads with the capability (*"Extracts text and
tables from PDF files… Use when working with PDF files."*). Demanding `Use when`
at position 0 enforces the WHEN half and leaves the WHAT half optional.

So the 2026-08-16 audit's finding that this description *"does not open with Use
when, against the house rule its sibling obeys"* is **withdrawn — the house rule
is the one that is wrong**, and this repository had corrected its own copy of it
already. Applying the corrected rule to the family measures **22 of 24 skills**
opening with the trigger, so flipping it rewrites 22 descriptions that carry live
routing phrases. That is a family decision rather than a member's, and it is
filed as umbrella `B-76` rather than taken here.

### Fixed

- A negative self-test was pinned to a literal containing a **line break**, so it
  stopped landing the moment the paragraph reflowed — the guard then read green
  while proving nothing. Matched by regex now. Same class as the two that refused
  `seo-aeo-audit`'s release earlier the same day, and the reason the local gate
  there learned to catch it before the tag.

Guards: 351 → **351**. No guard was added or removed — one plant was repaired, and
the suite that reports `all 351 guards provably reject their planted defect` was
red until it was, which is the whole point of counting them.

Found by the nine-repository audit of 2026-08-16 (umbrella `B-66`;
`F-task-pipeline-01`, and `F-task-pipeline-02` withdrawn).

## v1.67.0 — a ledger records two different things, and most record only one

**A ledger records two different things, and most record only one.** *What confirmed it*
is evidence — a command, a CI run id, a fixture name. *Whether a person looked* is the
`Human` axis, and it is the only one the exposure line is defined over.

Measured across this family: nine repositories, **ten** header shapes, **815** rows.

| what the state column can say | rows | repositories |
|---|---|---|
| whether a **person** looked (`Human`) | **126** | 1 |
| a date and what was watched (`Last verified`) | 180 | 1 |
| `verified` — by a person **or** a command, indistinguishable | 391 | 4 |
| nothing: evidence recorded, no state column at all | 118 | 3 |

So `never` is measurable in **one repository of nine, over 15% of the rows**, and the
number this doctrine is written around is undefined in the rest. That is not a defect in
those ledgers — recording what confirmed something is the Auto job done properly. **The
defect is doctrine that speaks as though the column were there**, so `references/verification.md`
now states the split, and three rules follow from it: where there is no state column the
line says so and prints no number; a `verified` that cannot separate a person from a
command may not be reported as human confirmation; and adding the column later never
reaches backwards, because a back-filled ledger answers the question wrongly instead of not
at all.

`exposure.sh` also stops calling a self-explaining status unreadable. `**observed** — the
row exists because the miss happened in this run` is an ordinary way to write a state, and
four rows in this family were reported unparseable for explaining themselves. The
vocabulary now matches the **leading word**, with the empty cell tested before the word is
taken so a blank still counts as unconfirmed.

Guards: 351 → **351**. Fixtures 20 → **20**; these are behaviours the existing cases
exercise by running the script, and all nine family ledgers were run through it by hand.

## v1.66.0 — the shape is not fixed, so nothing may assume it

**The check-list printed the size of the work labelled as who it hurts, in every seeded
project.** `exposure.sh` read the board's blast radius from column 5. That is `Blast` in the
family umbrella's eight-column board and **`Size`** in the ten-column board this repository
seeds, so a host project got `[blast L]` — a work-size letter presented as a severity.

It shipped for a full release **two lines away from where the same lesson had just been
applied to the ledger's status column**. Fixing one instance of a class and leaving the
other in the same file is the recurrence this repository's retro already names.

Blast is resolved by header now, and two fixtures hold both shapes: the ten-column board
must yield `[blast 3]` and not `[blast L]`, and the eight-column one must not regress. A
third case asserts that a board with **no** blast column prints no blast at all — an
invented weight is worse than a missing one, because it looks like data.

**The rule is written down rather than left as two fixes.** `references/backlog.md` gains
*The shape is not fixed, so nothing may assume it*: resolve every column by header name,
once per section and knowing a file may hold more than one shape; treat an absent column as
absent; and name the column in the output where the reading depends on it. Two board shapes
exist in this family and five ledger shapes, all documented in their own headers, and none
of them is wrong — reading any of them by position is.

Fixtures 18 → **20**. Guards: 351 → **351**; these are behaviours of the seeded script,
which the fixtures exercise by running it.

## v1.65.0 — a decision is not debt

**`open` is work not done, `dropped` is an idea abandoned, and neither fits a deliberate
*no*.** Putting a decision in `open` has a cost that only appears later: **it accrues age
exactly like debt and eventually outranks real work.**

Measured on 2026-08-16. Two rows in the family umbrella recorded decisions on 2026-08-06 —
one waiving a UX chain in favour of fixtures, one keeping a skill an audit because another
router carries the design-time rule. Both sat `open`. The moment the age term started being
computed they reached the **top** of that board at 2.67 each, and the next run spent itself
re-deriving two decisions that were correct when made and are still correct.

So `waived` is a state: not counted open, no priority (`—`), and it must name what would
bring it back. **The `revisit:` clause is mandatory and gated** — a waiver with no trigger
is a row nobody will reconsider, and the trigger has to be something a later run can
measure. *"The command surface grows past what the fixtures describe"* is checkable; *"if
it becomes a problem"* is not.

The doctrine also requires the condition to be **re-derived when the row is touched**, like
any other claim. Both umbrella rows were re-measured before being waived — 8 CLI commands
with 0 uncovered by fixtures, and a router that still states the rule — because a waiver
resting on a condition nobody has checked is the same expired claim in a quieter voice.

Guards: 349 → **351**. Both new plants watched rejecting their defect: a waived row that
keeps its priority, and a waiver that names no trigger.

## v1.64.0 — the exposure line reported a clean bill on ledgers it could not read

**The exposure command reported a clean bill on ledgers it could not read.** Shipped two
releases ago keyed on POSITION — `NF >= 7`, status in field 7. Run against the family
umbrella's four-column ledger it found **four rows out of 298**, because those four happen
to contain a `|` inside inline code and so crossed the field count by accident, and from
them printed:

```
exposure: 0 unverified · never checked · 125 releases carry one
         every shipped row carries a human confirmation
```

The most reassuring sentence available, derived from punctuation, in the one tool whose
stated purpose is to stop silent greens. Its own two halves contradict each other and the
fixtures did not notice.

**The status column is now found by name, per section, and the order matters.**
`sheleg-design` carries both `Last verified` (a date and the thing watched) and `Status`
(which holds `**green**`); preferring `status` read the gate instead of the person and
reported 174 confirmations. Preference is `Human`, then `Last verified`, then
`Status`/`State`. **`Verified by`, `Confirmed` and `How it is checked` are deliberately not
status names** — five members hold shell commands under those headers, and a column of
commands read as a column of statuses is how `python3 test/validate.py` became a status
nobody could parse.

Three further corrections, each of which was hiding a real row:

- **Bold is stripped before matching.** These ledgers write `**never**`, not `never`.
- **A shrug is not a clean bill.** A status that is neither a date nor a known word gets
  its own count and its own list, and no clean bill prints over it.
- **Only a `Human` column licenses the word "human".** The umbrella's ledger defines
  `verified` as *a person **or** a command*, so a confirmation drawn from `Status` now says
  which column it came from.

Measured across the family afterwards: `task-pipeline` **126 unverified**, `sheleg-design`
1, and `seo-aeo-audit`, `super-ux` and `agent-sync` **dormant — no status column at all**,
which is the truth their shapes support and not a zero.

Fixtures 14 → **18**, the four new ones named for the exact silent green.

Guards: 349 → **349**. No new plant: every one of these is a behaviour of the seeded
script, which the fixtures exercise directly by running it.

## v1.63.0 — the row you are about to work is a claim, and it has a date

**A board row states the world at its `Source` date and says nothing about now.** Three
rows expired inside one day on 2026-08-16 — one recorded a script and thirteen green
fixtures as *built and parked* when every artifact had been deleted, one named six files
belonging to another repository where a sweep found eleven, one said the graphs were
frozen at a date nine days old when every one had been rebuilt. None was wrong when
written. Each was caught only because the cycle that picked it up happened to measure
first; nothing required it.

`references/knowledge-sources.md` gains the rule beside *Carried-in claims*, which covers
the sibling case of what a run inherits about itself: **re-derive the row's checkable
claims before acting on them, and correct the row in the same run.** Most name something a
command settles — a file, a count, a commit, a version, a green suite. What no command can
settle is acted on as an assumption, out loud.

It also names the sharper half, which is arithmetic rather than prose: **a row's derived
columns decay and nothing notices, because the number still looks like a number.** A rank
computed from an age term is wrong the moment the age moves. If a board computes a
priority, something must recompute it — a promise in the header that it happens at stage 10
is not a mechanism.

Guards: 349 → **349**. No new plant, and the reason is measured rather than asserted:
across the seven open rows the family carries, the checkable claims total **two file paths
and one count**. A gate over that corpus would pass everything and read like coverage.

## v1.62.0 — a board row that says work exists names where it lives

**`open` claims nothing exists. `parked` claims something does — and now has to say
where.** B-58: a row read as ready-to-merge for two days while its artifacts had already
been deleted. It said *"built and parked … held at `scratchpad/b29-exposure/`"*, a
session-scoped temp directory, and when a run finally went to land it nothing on disk, in
git history, in a stash or in a dangling object held any of it. **A board cannot tell a
claim about a filesystem from a claim about a repository**, and that row was the first
kind while reading like the second.

The status cell of a parked row now carries a branch or a commit, and two rules gate it:
an open row may not home its work in a per-session directory, and a `parked` status
without a ref is refused.

**A prose detector was written first and thrown away.** Matching *"parked"*, *"is built"*,
*"ready to merge"* in the description cell fired on **three rows out of 187 and every one
was false** — two closed rows narrating this incident and the row that asked for the rule.
A check whose every current hit is wrong teaches evasion; what ships reads the status
cell, which is never prose, and both rules measured **zero** across 191 rows including the
templates.

The first draft of the guard read `cells[-2]`, which is the status in an eight-column
board and the *Home* column in the ten-column template — so the parked rule examined the
wrong cell and reported nothing, fifty lines below the comment explaining why positional
reads fail on this corpus. It is position-free now, and the plant that was silently
passing is the one that proved it.

Guards: 347 → **349**. Property checks: 9 → 9.

## v1.61.0 — the command that was built, parked, and lost

**The exposure command lands, two days after it was declared built.** B-43 recorded
`templates/exposure.sh` and its fixtures as finished and parked in a session scratchpad,
blocked only on a concurrent release. The scratchpad was cleaned; nothing on disk, in git
history, in a stash or in a dangling object held any of it. **The row described work that
no longer existed**, and nothing would have said so until someone went to merge it.

So it is rebuilt, and this time the validator asserts it: a seeded shell script must
exist, must carry a shebang, and must still be named by the doctrine that tells a project
to copy it. All three watched failing.

`exposure.sh` turns [`verification.md`](plugins/task-pipeline/skills/task-pipeline/references/verification.md)
into the line and the check-list `references/exposure.md` specifies, so a host project
gets the number without an agent in the room. **It exits 0 whatever the number is** — a
threshold here would be a target on `never`, and the cheapest way to satisfy such a
target is a date nobody earned.

Three of its fourteen fixtures caught real defects in the first draft, all of them lying
in the reassuring direction:

- `$(grep -c "" f || echo 0)` prints **two** zeroes when nothing matches — grep prints its
  own 0 and exits 1, so the fallback runs as well. The variable became `"0\n0"`, every
  numeric test after it died with *integer expression expected*, and the script fell over
  precisely in the case that means "everything is confirmed".
- BSD `sort` exits with *Illegal byte sequence* on the non-ASCII `What` column under a
  UTF-8 locale. The error went to stderr, the check-list came out **empty**, and the
  count above it still said 126 unverified. A list that silently empties is worse than no
  list.
- Byte-wise `substr` cut a Cyrillic letter in half. Truncation is by whole words now, which
  cannot land inside a character.

Guards: 344 → **347**. Property checks: 9 → 9. Three new plants: the seeded script
disappearing, the doctrine that stops naming it, and a percentage reaching the exposure
line — the last because the doctrine says *no percentage, ever*, and a later hand adding
`(N%)` would be adding it to look helpful.

## v1.60.1 — the gate can see an invariant it breaks elsewhere

**This gate can now see an invariant it breaks one repository away.** The family umbrella
routes work by matching a prompt against a table in `lib/triggers.js`, and every trigger
there must be a word this skill's own `description` advertises. Nothing here knew that
table existed. On 2026-08-16 `sheleg-design` 1.37.0 shipped green having dropped a phrase
that was still a live trigger, the umbrella found out minutes after the tag, and it cost a
patch release — because the member releases FIRST and the umbrella re-pins after.

`test/validate.py` now asks the umbrella's own checker (`test/advertised_check.js`), which
reads the module the hook itself calls. **No copy of the table lives here**, so there is
nothing to drift. With no umbrella above this checkout — a standalone clone, and CI — it
discloses rather than passing, because a check that cannot look must never read as one
that looked.

Guards: 344 → **344**, and the reason no plant joins this repository's own suite is the
check's shape. It only sees anything when an umbrella checkout sits above this one, which
is never true in this repository's CI — a negative self-test here would have to assert a
refusal that cannot happen. The plant lives where the submodules exist: `sshlg-skills`
runs one against every member's own gate.

Watched refusing a real drop before shipping: every one of the seven members carrying
routed triggers had one of its own advertised phrases removed and every one of them failed
its own gate.

## v1.60.0 — the gate this skill ships had never run on this skill

Wiring it in was one line. Running it once found five things, and each was silent in a
different way:

- **It was skipping itself in every submodule checkout.** The section asked `[ -d .git ]`,
  and a submodule's `.git` is a *file* holding a `gitdir:` pointer — the same shape that
  disarmed two negative self-tests in v1.58.0, now found a third time in two days, in the
  shipped gate. It asks `git rev-parse --is-inside-work-tree` now, which knows all three
  shapes.
- **Its corpus default still named the artifact root as it was before the 2026-08-13
  rename**, so in every migrated project the SHA and propagation sections found nothing and
  reported **dormant** — which reads exactly like having nothing to check. The root is
  resolved now, new name first.
- **Eleven commit references could not be followed.** Nine are pre-gate history rewritten
  early in this project's life, one is a documentation placeholder that never named a
  commit, and two were branch commits a **squash merge** had replaced — which is the same
  class as the amend above, arriving from a different direction. The two were repointed to
  the commits that carry their work on `main`; the other nine are **enumerated by name**
  in the archive with their date and reason, so the gate passes over exactly those and
  fails on the twelfth. An exception with names, never a floor.
- **Two decisions named documents that never cited them.** `DEC-0001` and `DEC-0004` are
  now cited in `progress.md` and `companion-skills.md` — which is the propagation contract
  working the moment anything checked it.
- **One id was reported undefined because the checker could not tell a plant from a
  claim.** A retro entry recording *planted `DEC-0009` while the highest defined id was
  `DEC-0001`* was read as a citation. A line describing a planted defect is sample content
  by the same argument as a fenced block, and `strip_asides` now treats it as one.

`npm run test:docs` is a script, and `test:all` calls it, and a guard requires both — a
gate nobody's aggregate command runs is a gate that goes quiet the first busy week.

Guards: 344 → **344**. The change is a gate script and its wiring; every finding above
was watched being produced by the gate itself, which is the only plant a script that
reads a project's own git history can have.

## v1.59.0 — never amend a commit a record already names

### Fixed

- **The stamping procedure invited the defect it then had to repair, twice in one
  close-out.** `retrospective.md` says stamp the run with its own commit; the only way to
  know that commit is to make it; so the stamp gets folded in with `--amend` — and the
  amend mints a new SHA, leaving the stamp naming a commit that resolves on the machine
  that wrote it and reaches no clone. It happened here on 2026-08-16 and then again in the
  umbrella twenty minutes later, which is a procedure fault rather than two lapses.

  The doctrine now says it in one line — **once a file names a SHA, that commit is
  frozen** — states the order that removes the temptation (commit the work, *then* stamp in
  a commit of its own), and names the only repair that does not re-enter the loop: a
  follow-up commit, never a second amend.

- **The documentation gate asked the weaker of the two questions.** It required every
  backticked SHA in the retro to *resolve*, and an amended-away commit resolves for as long
  as the object survives locally. It now also requires **reachability from `HEAD`**
  (`git merge-base --is-ancestor`), which is the question a reader two months later is
  actually asking. Watched failing on a purpose-built repository whose stamped commit had
  been amended away: `commit ... resolves but is NOT reachable from HEAD`.

- **Three id registers that could never allocate are removed** (`B-45`). They were declared
  over the `fs` backend, whose `reserve` refuses by design, and `agent_sync.py check` had
  been calling it a problem for as long as they stood. A declaration that cannot be served
  is worse than none: it reads as a capability, so nobody writes the procedure it hides —
  and on 2026-08-15 two sessions filed a different `B-073`. Allocation is manual, documented
  in `CLAUDE.md`, and the guard that requires that documentation now fires on the **backend**
  rather than on the declaration, so removing the registers could not retire it.

Guards: 344 → **344**. Property checks: 9 → 9. No new plant, and that is the honest
number: what changed is a gate script (`templates/docgate.sh`) rather than a validator
guard, and it was watched failing against a purpose-built repository whose stamped commit
had been amended away — the plant lives in that measurement rather than in the workflow,
because a gate that runs over a project's own git history cannot be planted from inside a
copy of this one.

- **The coordination snapshot exists and is linked.** `docs/AGENT_SYNC.md` was missing
  entirely, which `check` had also been reporting. Generated from the live configuration and
  linked from `CLAUDE.md`; `agent_sync.py check` → **exit 0, `setup healthy`**, for the first
  time in this repository.

## v1.58.0 — a fan-out is not finished when its branches are

The graph model this pipeline was audited against in v1.57.0 named one defect and fixed
it in one place. Applying the same model to the rest of the skill found the same defect
in **three more**, and they are the same sentence each time: work fans out, the branches
each go green, and the node that consumes them trusts them because they arrived.

### Added

- **The harvest is a convergence, and now it has a check.** Stage 0 queries the code, the
  graph, `CLAUDE.md`, the ADRs, the docs, past briefs, the wiki, the board — all
  independently — and lands them in one brief the interview then treats as a single
  answer. Phase 2 checks each *answer* against the harvest; **nothing compared the sources
  with each other**, so a doc contradicting the code produced two rows that each looked
  fine and the run followed whichever it read last. The ledger now carries a
  `Contradictions:` line with four things to look for, and the stage-0 gate reads it.
  `Contradictions: none` is the answer most runs write, and writing it is the point.

- **Stage 3's COPY and VISUAL tracks are a parallel layer, and their convergence has a
  check.** Neither consumes the other — copy is written from the scenarios and the brand
  pack, the visual from the frame and the style pack — so the order they were written in
  was a fake edge teaching a run to wait for a result that never arrives. What they do
  share is the screen, which is where the real failure lives: **each track is right alone
  and they disagree together.** A label the layout has no room for, a state one drew and
  the other never wrote, two names for one component, a tone the motion contradicts.

- **Stage 9's three artifacts are named as a convergence**, and the graph↔docs divergence
  check as its gate rather than a nicety — it is the only thing that compares two of the
  three outputs against each other.

Guards: 339 → **344**. Property checks: 9 → 9. Five new plants, one per branch of the
three new checks, each anchored on a heading and each asserting it changed something.
Two of the five were broken on their first run and both failures were mine: a grep
pattern one character short of the message it looked for — **the same class fixed hours
earlier in this programme and not swept into the new plants**, which is R-003 — and an
assertion looking for the doctrine in the file that does not hold it.

### Changed

- **The stage-4 gate reads both halves of what it requires**, and the id/version
  allocation this repository actually uses is written down. `.claude/agent-sync.json`
  declares three id registers over an `fs` backend whose `reserve` refuses by design —
  correctly, since *pretending would hand two agents the same id* — and the declaration
  read as a capability, so nobody wrote the manual procedure it was hiding. On 2026-08-15
  two sessions filed a different `B-073` and two branches claimed one version number.
  `CLAUDE.md` now carries the three-step allocation (lease first, compute from the
  **committed** file, commit before releasing) and the version rule (`git ls-remote --tags`,
  because a local checkout is not where the answer lives), the shipped doctrine in
  `documentation.md` carries the generalisable half, and a guard requires both.

### Fixed

- **Two concurrent runs of `test/negatives.py` no longer corrupt each other** (`B-075`).
  Every step copies the repo to a **fixed** `/tmp` name, which is right in CI — one runner
  per job — and wrong on a machine where a second suite is already running. The runner now
  serialises the runs instead: an exclusive lock for the duration of the suite, so a second
  run **waits** rather than corrupting the first and says so instead of producing a number
  nobody can trust. The 344 workflow steps are untouched — they are the CI contract, one
  runner per job, and they were never the ones colliding.

  **The first fix was wrong and is worth recording.** It rewrote every `/tmp/...` path in a
  step's script to a per-run name, and it broke two plants whose payload **is the workflow
  text** — they search the copied workflow for a literal path in order to duplicate it. A
  mechanical rewrite cannot tell a path being *used* from a path being *discussed*, which is
  the umbrella's standing instruction #7 met for the second time in two days, both times by
  the same author. The suite caught it; reading did not.

  **Watched both ways, under real overlap.** Before, two concurrent runs of one selector
  returned `1 guard did not fire, 7 broken` and `8 guards did not fire` — two different
  wrong answers about a tree that was not changing. After, both return `all 8 guards
  provably reject their planted defect`, exit 0, with the second printing that it waited.

## v1.57.0 — an arrow that carries nothing is not an arrow, and two green diffs can still contradict each other

The pipeline has drawn a dependency graph at stage 4 since it had a stage 4, and grouped
tasks topologically off it. What it never said was how to tell a **real** edge from one
that only records the order somebody typed the tasks in. The self-review asked the right
question in a checklist line — *does this `depends:` point at a task that really produces
what's consumed* — and no gate read the answer, so a plan could serialise itself entirely
and pass every check.

Audited against *Graph Engineering with Claude*
(`https://x.com/Mahaximus_/status/2082442856417956173`), findings and both rejections in
`docs/evidence/specs/2026-08-15-graph-audit.md`. **Nine of the ten macro stage edges carry
data**, which is the audit's first result and the reason nothing was reordered.

### Added

- **The fake-edge test, as a numbered procedure** (`references/planning.md`). Six steps
  over the graph you just drew: for each arrow, does output from A actually enter B, and if
  you cannot name what crosses it, delete it. Expect two or three per plan.

- **A `Carries` column in the *Execution order* table**, and it is the whole mechanisation:
  a cell you cannot fill **is** the finding. The fake-edge test stops being a thing an agent
  remembers to do and becomes a column a reviewer can see is empty.

- **`Edges: <n> declared, <n> carry data, <n> removed`** in the stage-4 self-review, and
  the gate reads it. Computed, like every other line in that block.

- **The group convergence check** (`references/build.md` §4.2a). A per-task review reads
  **one diff**; a fanned-out group produces several, and the defect that exists only
  *between* two of them passes both. One check over the group's reports and diffs together,
  after the last task and **before the first worktree is integrated** — the only moment all
  of them exist and none has landed. Five things it looks for, each a real defect invisible
  in a single diff: an empty deliverable, two outputs that cannot both be true, off-brief
  work, one REQ satisfied twice differently, a Global Constraint only one task applied.
  **A clean group logs a line too**, because a check whose silence is indistinguishable from
  not having run is not evidence.

- **A statement that this pipeline is a static graph, and why** (`references/planning.md`).
  Auditability: a graph that decides its own shape produces a shape nobody drew, and then
  *"here is the pipeline"* and *"here is what this run did"* stop being the same document.
  The two places the run **does** discover structure — the module map and the carry-over
  ledger — are named, and both land in a committed artifact, which is what separates
  discovery from a dynamic graph.

- **A preference for a harness-native fan-out primitive**, on the same reasoning §1 already
  applies to worktrees: the harness owns the concurrency cap, the isolation and the resume.
  Stated **without naming a product** — the keyword for one host's fan-out was renamed six
  weeks after the article documenting it, and doctrine pinned to a vendor's noun rots on
  that schedule.

### Fixed

- **`test/negatives.py` could not restore `.git` in a submodule checkout, so two guards
  silently never fired.** The restore was gated on `os.path.isdir(.git)`. In every checkout
  of this repository **as a submodule** — which is how the `sshlg-skills` umbrella ships it,
  and therefore how most work on it happens — `.git` is a 48-byte file holding a `gitdir:`
  pointer, so the branch was skipped and both git-dependent guards reported `fatal: not a
  git repository` and were counted as *did not fire*. CI clones normally and was green,
  which is why it survived. Measured before: exit `1`, `2 guard(s) did not fire`. After:
  exit `0`, **all 318 guards**, twice consecutively.

  The copy resolves the `gitdir:` pointer and **copies** the directory rather than pointing
  at it, for two reasons that both bite: a plant that commits would otherwise move the real
  branch, and the module's config carries `core.worktree` aimed back at the live checkout,
  which would make every git command inside the snapshot operate on the tree the snapshot
  exists to protect. That one key is stripped from the copy.

- **The fan-out rule was stated with three conditions in `build.md` and one in
  `stages.md`.** The summary kept *own worktree* and dropped *same group* and *exclusive
  file ownership*, so a reader who took the summary as the rule would fan out two tasks that
  share a file, in separate worktrees, and meet the conflict at integration. Both surfaces
  now state all three.

- **A property check's plant had gone narrow one column over, and CI is what found it.**
  *The Human column survives a header reorder* rewrites the ledger's header and then swaps
  each row's two last cells — matching on `| <auto> | <human> | — |`, with the `—` a
  literal. Seven rows added by this run carry a finding id in `Note` instead, went
  unmatched, stayed in the old order under a reordered header, and the check reported the
  **doctrine** broken when the **plant** was what had aged. It had already been widened once
  for exactly this reason one column to the left, which is what makes it a class rather than
  an incident: a plant anchored on the CONTENT of a cell describes the table it was written
  against. It now matches any note.

Guards: 322 → **339**. Property checks: 9 → 9. Seventeen new plants, because a rule a check
can decide is written as the check and not as prose somebody remembers: the fake-edge test
renamed away, the `Carries` column dropped, the stage-4 gate no longer reading it, §4.2a
deleted outright, §4.2a losing its *before integration*, and `stages.md` dropping the
convergence check from its stage-5 summary — which is the exact drift F-5 found, now
guarded in the direction it drifted. The other eleven came from **an independent reviewer
across five rounds on the PR**, which is the mechanism standing instruction R-005 exists to buy: it found four
branches of the new guards with no plant behind them, a `_section()` site with no
`is None` arm (the shape every other site in the file has), a stage-5 guard checking one
of the three preconditions its own message claims, and an uncached read of a memoised
document. It also found the two gaps that were not nits — see below. Every plant is
anchored on a heading or a token, and every one asserts it changed something before the
validator is asked.

**Two of the reviewer's findings were defects, not nits, and both were fixed before
merge.** First: the convergence check was written into narrative prose and into
`SKILL.md`'s stage table, and **into neither GATE bullet** — so a fanned-out group could
reach stage 6 having never run it. `build.md`'s and `stages.md`'s gates now require it,
and a guard requires the gate to require it. Second: the `.git` restore resolved a
`gitdir:` pointer by hand, which is right for a submodule and **wrong for a linked
worktree** — the shape `build.md` itself tells every run to work in, where `objects`,
`refs` and `config` live wherever `commondir` points. It now asks
`git rev-parse --git-common-dir`, which answers correctly for all three shapes. A fix that
covers one of two shapes of the same defect is half a fix.

### Not changed, deliberately

- **Stage 8 → 9.** The audit's F-4 asked whether docs depend on the post-deploy check or
  only on the version stage 7 produced. Rejected with reasoning rather than left open: a
  single agent session runs serially so removing the edge buys no wall-clock, and a
  post-deploy check can change what stage 9 must write. Weak is not the same as fake.
- **The stage list, the stage count and every gate type.** Gate *criteria* moved at stage 4
  and stage 5; nothing was renumbered, reordered or retyped.

**Released as 1.57.0, not 1.56.0.** This work was branched, reviewed over five rounds and tagged in its own tree while a concurrent session merged a different 1.56.0 — the
browser-channel release below. Both branches claimed the number; the id register that would have prevented it is declared in `.claude/agent-sync.json` and cannot allocate
against an `fs` backend, which is the umbrella's open row **B-45**. The same collision took a board id: `B-073` here was renumbered to **B-075**.

## v1.56.0 — the stages demanded a look and named no way to take one

Since v1.36.0 three stages have required the rendered surface to be checked in a
browser, and v1.55.0 gave that requirement a second channel. Neither release said
**how a look is taken**. An agent reading this bundle learned which plugin to install
and nothing about what to do with it — which is precisely how a run reports *checked in
a browser* and means *ran the unit tests*.

`references/browser.md` is that mechanism, and stages 5, 6 and 8, `tdd.md` and both
gate rows in `SKILL.md` now point at it.

### Added

- **The one model both channels share.** A snapshot returns the accessibility tree with
  a **ref** per element, and you act on the ref — not on pixels, not on coordinates. Three
  consequences the doctrine already rested on and had never stated: a look costs a page of
  text and no vision model, a ref is deterministic where a coordinate is not, and **a ref
  that stops resolving is a finding rather than an error to retry past**.
- **The look as four runnable commands** — `open`, `snapshot`, `console`, `requests` —
  with the MCP and `chrome-devtools` names beside them, because the look is the same look
  and that is why the matrix ranks neither.
- **Sessions and the daemon.** The browser lives between commands, which is the whole
  reason the four compose; `-s=<session>` isolates, `list` is the evidence the environment
  is clean, `kill-all` is for the zombie left by a crash.
- **`--json` / `--raw`.** The difference between output a reader reads and output a check
  can gate on. A gate that regexes prose breaks on the release that rewords it.
- **"Tested in a browser" separated into the three claims it conflates** — the look, the
  spec suite (`playwright test`, the runner) and the **library** (`class Playwright`),
  which is an automation API and not a test framework at all. Choosing the library where a
  runner was wanted is how a project grows a half-runner nobody trusts.
- **Auth and mocking as solved steps rather than exemptions.** `state-save` / `state-load`
  (`--storage-state` on the MCP) for a surface behind a login — the state file is a
  credential and goes where credentials go; `route` / `route-list` / `unroute` for the
  failure paths a mocked unit test can never show rendering.
- **The loop that turns a look into a test that keeps it found:** `generate-locator` on
  the element the look caught, then `pause-at` / `step-over` / `resume` to watch the new
  spec see what you saw. A browser finding fixed with no test behind it is a finding
  scheduled to return.
- **What the channel can reach**, because recommending a real browser is the widest
  capability in the matrix: the MCP confines file access to the workspace roots until
  `--allow-unrestricted-file-access` says otherwise, `--isolated` keeps nothing,
  `--secrets` exists so a password reaches the browser and not the transcript — and
  `--allowed-origins` is **not** a security boundary, which is upstream's own wording.

### Measured rather than restated

- **The MCP's tool list is capability-gated: 24 tools by default, 42 with
  `--caps vision,pdf,devtools`** — counted by starting the server and calling `tools/list`,
  not read off a page. `browser_start_tracing`, `browser_start_video` and
  `browser_pdf_save` are **absent** from a default server. A doctrine naming them without
  `--caps` sends an agent to a tool that is not there, and the agent concludes the doctrine
  is stale rather than the server narrow. The page current at the time also listed route,
  cookie and localStorage tools this version does not ship at all — which is why the CLI is
  what this file names for state and mocking.
- Every CLI command and flag in the new file was checked against `playwright-cli --help`
  before it shipped, `--persistent` included, which lives on `open` rather than at the top
  level.

### Corrected before merge, by the reader

- **`npx playwright-cli --help` — this file's own re-derivation command — did not run.**
  Outside a project that has already installed it, npm resolves the bare `playwright-cli`
  to **somebody else's package**: Microsoft's, deprecated in favour of this one, latest
  `0.262.0` against `@playwright/cli`'s `0.1.18`. The line sat inside the sentence that is
  the whole file's evidentiary warrant. It now says `npx @playwright/cli@latest --help`
  and explains the trap.
- **`state-save .auth/state.json` fails on a directory that does not exist** — real exit 1,
  `ENOENT`. The recipe gained the `mkdir -p` it always needed.
- **The prescribed verdict quoted a filtered number as the page's request count.**
  `requests` hides successful static resources by default and says so in its own footer.
  Failures are listed either way, so *no status ≥ 400* survives and *"14 requests"* is
  gone.

### Guards

Guards: 318 → **322**. Property checks: 9 → 9. Two checks: a stage that asks for a browser
channel must **link** the mechanism, and the mechanism must keep the whole look in one
runnable fence inside the section the stages point at.

**Both shipped weaker first, and the independent reader `R-005` requires broke both.**
The pointer check tested the substring `browser.md`, so `<!-- browser.md -->` — invisible
once rendered — satisfied it while the stage named no reachable mechanism. The recipe
check searched the whole file, so the four commands could be parked in a fence captioned
*"the ones this file tells you never to run"*, every needle intact and the recipe deleted;
it also accepted `open` off an incidental mention in the session table. An earlier draft
had already been caught by a `\b` that let `console-messages` satisfy `console`, and
`tdd.md` could drop both its pointers because only `stages.md` was read.

**The scope is now written down rather than implied.** An anti-recipe *inside* the right
section still passes: no text check separates *run these four* from *never run these four*,
because the difference is the prose. Three drafts were spent proving that; the fourth
stopped and filed `B-073`. `B-074` carries the other hole the reader found — a stage can
demand the look while naming no channel, and nothing looks at it.

## v1.55.0 — the browser step gets a second channel, and the table that names it stops truncating itself

The bundle has told every web project to check the rendered surface since v1.36.0, and
it named exactly one way to do it: the `chrome-devtools` MCP, behind a plugin install.
One channel is a single point of failure for a step the pipeline asks for at three
stages, and the operator's report was the ordinary one — it lags.

Playwright now sits beside it, and **neither is ranked**. They do the same look; the
difference is stated as capability rather than quality, so a run picks by need instead of
by taste. `playwright` costs the least per look — its own upstream sells the CLI on not
loading large tool schemas and verbose accessibility trees into the model context, and
both of its channels snapshot the accessibility tree rather than pixels.
`chrome-devtools` is the one that reaches past the page: `lighthouse_audit`, performance
traces and heap snapshots have no Playwright equivalent, and `seo-aeo-audit` builds on
the first of them.

### Added

- **`playwright` as a companion**, with two install paths that need no plugin:
  `npm install -D @playwright/cli@latest` (then `npx playwright-cli`) and
  `claude mcp add playwright npx @playwright/mcp@latest`. Verified against the registry
  at release time: `@playwright/cli` 0.1.18, `@playwright/mcp` 0.0.79.
- **One detection rule for both channels instead of two that drift**, with the
  tie-breaker written down: `playwright` where the project already runs it or context
  budget is tight, `chrome-devtools` where the question is Lighthouse, a trace or a
  heap snapshot. A run that ranks them has invented a fact the matrix does not carry.
- **Stop at the first channel that answers.** Both open the page and read the console
  and the network log; running the look twice is a cost with no second fact.
- **A browser test suite is the other half of the gate, never a substitute for the
  look** (stages 6, `tdd.md`, `SKILL.md`). `playwright test` in CI is a suite whose
  runner happens to be a browser: it proves what someone thought to assert, and cannot
  report the console error nobody asserted on or the element that moved under a header.
  The suite is counted as coverage; the look is still a page opened and read. This
  closes `OQ-0003` as `DEC-0004`.
- **What the look finds is fixed in the stage that found it** (stages 5 and 6). A
  browser finding parked for later is the diff-review verdict wearing a screenshot.

### Fixed

- **Three claims this release shipped as facts, corrected against the tool's own
  `--help`.** The independent reader measured them. *"Costs the least per look"* was
  upstream's CLI-against-MCP comparison restated as this repo's CLI-against-`chrome-devtools`
  fact — now attributed and scoped. *"Both channels snapshot the accessibility tree rather
  than pixels"* was true of the default and denied a `screenshot` both channels ship —
  now says which is the default and what the other costs. *"`chrome-devtools` alone
  reaches performance traces"* was simply false: `playwright-cli tracing-start` records
  one. Only the Lighthouse and heap-snapshot legs are exclusive, and the honest
  difference on traces is that one channel **analyses** what the other only records.
- **The look was called a half of the gate in the same file that calls it never a gate.**
  Stage 6's new paragraph made the browser look sound like gate membership while the
  GATE bullet above it, both matrix rows and `SKILL.md` all keep it recommended and
  degradable. Stage 5 had the mirror defect: *fixed in this task, not filed* against a
  GATE bullet that explicitly permits parking with a ruling. Both now say the thing the
  gate actually enforces.

- **A pipe inside a matrix cell silently disabled the guard that reads it.** Both
  readers of `companion-skills.md`'s table split cells on `|` and do not decode `\|`,
  so an escaped pipe ends its cell early and hands the next check a different column.
  The `graphify` row had carried `graphify query\|affected\|god-nodes` since it was
  added: the matrix→stages check has been reading that row's second cell as `affected`,
  parsing no stage numbers out of it, and passing **without comparing anything** — a
  guard quiet because its input was truncated, which reads exactly like a guard that
  looked and agreed. Found while planting a defect into the new `playwright` row and
  watching the check stay silent. There is now a guard for the class, probed both ways,
  and the `graphify` row is comma-separated. The umbrella hit the same class from the
  other side in `B-40` (an *un*escaped pipe adding a column), which is the second
  sighting that makes it a check rather than a third ledger row.

### Guards

Guards: 315 → **318**. Property checks: 9 → 9. Two new checks over the companion matrix,
each watched failing against a plant: the row's cell count against the header (which
catches a bare pipe and an escaped one alike), and a row that derives no stage at all.
The first draft of the first check tested `\|` only, and the independent reader `R-005`
requires broke it with a bare pipe in one move — with a control proving the hole masked
real matrix→stages drift. The second check exists because the same reader measured every
row and found `agent-sync` deriving nothing from `stage-10`, one row below the `graphify`
row this release set out to fix.

## v1.54.0 — a run cannot reach acceptance with a stage it never stamped

The 2026-08-13 artifact-root run closed at stage 10 with `0,1,2,5,6,7,8,9,10` recorded
and **3 (spec) and 4 (plan) never stamped**. The status line printed `3· 4·` and 73% and
was exactly right; nothing read it. Detection existed — `lib/runledger.js` renders that
rail — and no gate refused on it, which is the difference between a display and a check.

Stage 7's release gate could not have caught it either: it fires before 8, 9 and 10
exist, and it asks only about the tests stage.

### Added

- **`templates/stage-coverage.sh`**, seeded at stage 0 and run at stage 10 before the
  coverage table. It reads the stage ids `pipeline.json` declares and the `stage: <id>
  … verdict` lines the ledger holds, and names every declared stage with no verdict.
  Last verdict per id wins — a stage re-entered after a fix has the outcome of the
  re-entry, not of the failure that caused it.
- **Both remedies are legitimate, and the refusal says so.** Stamp what happened,
  because a merged stage still has an outcome; or stop declaring in `pipeline.json` a
  stage this project folds into another. What is not legitimate is a flow that declares
  eleven stages against a ledger that accounts for nine.
- **Exit 2 when it cannot look** — no config, no ledger — and that is not a pass.
  Standing instruction #1: a component that never received its input refuses rather than
  approves. It has its own negative self-test, because "no input" is the state in which
  a checker most easily agrees with everything.

Guards: 313 → **315**. Property checks: 9 → 9. The first new one plants the incident
itself — a five-stage flow whose ledger stamps four — and requires the refusal to name
stage 3.

## v1.53.0 — the artifact root stops carrying another pack's name

The paperwork directory was called `docs/superpowers/`. The name came from an unrelated
pack — one whose own tests walk the same path — and `references/artifacts.md` had called
it "historical convention" since v0.1.0, promising that a host project *may relocate the
root*. Nothing kept that promise: the path was hardcoded in 24 places in the validator,
in the gate prose of `pipeline.json`, and in 26 CI plants.

### Added

- **`paths.artifacts` in `pipeline.schema.json`.** Any relative path, and it outranks
  both discovered names. This is what turns the v0.1.0 sentence into a mechanism.
- **The artifact-root rule, resolved rather than spelled.** `paths.artifacts` →
  an existing `docs/evidence/` → an existing `docs/superpowers/` → `docs/evidence/` for
  a project that has neither. A directory is adopted only when it **carries a register**
  (`retro.md`, `backlog.md`, `verification.md`, or a `specs/plans/briefs/retro`
  directory): a project may keep an unrelated `docs/evidence/`, and adopting it on a
  name match would write a run's paperwork into somebody else's folder. The answer is a
  record — `{root, reason, legacy, leftover, collision}` — because a bare string cannot
  say *this is the legacy name*, *records also sit over there*, or *the default landed on
  an occupied directory*.
- **Two implementations, one table, compared to each other.**
  `bin/lib/artifact-root.js` ships; `test/artifact_root.py` serves the validator;
  `test/artifact_root_test.py` builds all seven cases as real trees and fails when the
  two disagree. Checking each against the table alone would let them drift into two
  readings that are both "right".
- **`npx task-pipeline migrate-artifacts [--dry-run]`.** Optional, always: the legacy
  name is supported and **no run warns about it**. It moves the directory, refuses when
  `paths.artifacts` is set rather than overriding the operator, never overwrites a
  collision, backs up before writing — and **lists every file elsewhere that names the
  old path without editing one of them.** Rewriting arbitrary documents in somebody's
  repository would mean deciding for them which mentions are a path in use and which are
  a sentence about the old name; this release got that distinction wrong in its own
  sweep before the command was written, which is the argument for not automating it.
- **`/task-pipeline setup` now opens with the resolved root and why**, with all four
  outcomes spelled out — including the one where the default lands on a directory that
  exists and carries no register, which is a stop-and-ask rather than a write.

### Changed

- **The default is `docs/evidence/`**, matching the `evidence-docs` skill this plugin
  already ships. **Nothing migrates on its own.** A project on `docs/superpowers/` keeps
  it, forever, with no warning on any run — an upgrade is a no-op for everyone already
  running.
- 24 sites in `test/validate.py` and 105 occurrences across 34 files now go through the
  rule: doctrine writes `<artifacts>/`, templates and this repository's own statements
  write the resolved name. **Frozen records were not touched** — a brief from March
  describes where things were in March, and rewriting it would falsify the record.

### Fixed

- **A guard that had lost its subject.** The prose sweep rewrote
  `` `docs/superpowers/…` `` to `` `<artifacts>/…` `` — and the guard comparing
  `artifacts.md`'s tables against its layout tree searched for the resolved literal, so
  it found nothing and passed by having nothing to check. Reported by the negative
  self-test as *does not actually fire*, not by the validator, which was green. That is
  standing instruction #6's corollary landing in this repository's own validator one
  release after the instruction was written; the guard is now anchored on the symbol the
  doctrine writes, and it has been watched failing against a planted defect.
- **A plant that no longer landed.** The CI plant removing the layout tree anchored on a
  bare `superpowers/` — a spelling the path sweep never matched — and said so, loudly,
  because it asserts its own effect. Repointing the other 26 plants recovered 24 broken
  negative self-tests.
- **A backup taken when nothing moved.** `migrate-artifacts` copied the legacy tree
  before every run, so a second run against a still-colliding tree changed the tree it
  claimed to leave alone. Found by the three-run fixture rather than by reading: the pure
  planner was right and the command that repeats was not, which is standing instruction
  #2 arriving in the release that cites it.

Guards: 312 → **313**. Property checks: 9 → 9. The new one reverses the precedence in
one of the two resolver implementations: the table still describes the correct order, so
a suite that merely ran both would stay green while they drifted apart on a case the
table never named. Two new suites join CI — the artifact-root rule (7 cases, both
implementations compared) and `migrate-artifacts` (7 cases, three real runs with hashes
compared). 26 CI plants were repointed at the new root and 24 broken negative self-tests
recovered; two remain unable to fire in a submodule checkout for a reason that predates
this release (the harness copies to `/tmp` without a resolving `.git`, and both guards
read git history — CI clones normally and is green).

## v1.52.0 — the three moments the run's own record could not show

### Added

- **`hooks/run-lifecycle.sh`** — one line shape for three events the ledger was
  blind to:

  ```
  event: <compact|session-end|subagent> — <detail> — <ISO-8601>
  ```

  - `compact` marks the boundary **the ledger exists because of** —
    `templates/run.md` says so in its own header, and until now that boundary was
    the one thing the file could not show. A resumed run could not tell "the
    context was compacted here" from "nothing happened".
  - `session-end` marks a run whose session ended without reaching acceptance.
    That is precisely what `/task-pipeline checkup` looks for, and it was
    invisible: the ledger simply stopped, which is indistinguishable from a run
    still in progress. A run that *did* reach acceptance is not filed as
    abandoned, or the report fills with runs that closed exactly as intended.
  - `subagent` records one finishing, so the `hand:` count has something to be
    checked against other than itself.

  **It never writes a `hand:` line, and that is not a shortcut.** That shape
  carries `done`, `surfaced`, `decisions` and `amb` — judgements only the agent
  holds. A hook filling them in would fabricate the evidence the line exists to
  provide. It records what it can see and leaves the accounting to whoever can
  account.

  One shape rather than three: a ledger grammar is read by four documents and
  several hooks, and every shape added is a shape each of them must learn.

- **`hooks/build-gate.sh`** — editing the product before the plan is agreed now
  asks. Stage 5 is where code is written; editing during intake, docs, brainstorm,
  spec or plan is the pipeline's discipline being skipped, and it is the skip
  nobody notices because the work looks like progress.

  `ask`, never `deny`: the routing boundary says a typo, a one-line fix or a
  mechanical rename never went through the pipeline anyway, and no hook can tell a
  typo from a feature. **The build stage is resolved by role, never by number** —
  the same lesson v1.51.0 learned from the release gate, applied before it could
  be repeated. **The pipeline's own artefacts are never gated**: `docs/`,
  `.task-pipeline/`, README and CHANGELOG are what stages 0-4 are *for*.

Guards: 311 → **312**. Property checks: 9 → 9. The release-gate suite is 29 → 43
fixtures, all run as processes.

## v1.51.0 — the gate stopped being keyed to a number, and stopped believing the agent

### Fixed

- **v1.50.0's release gate blocked every release forever in any project whose flow
  has no stage 6.** It matched `stage: 6` literally. A six-stage project with tests
  green at stage 4 could never tag anything again — and this file's own
  `progress.md` says the rail "is computed, never eleven" for exactly this reason:
  a host project replaces the flow. A wrong rail misinforms; a wrong gate stops the
  work. Reproduced against a six-stage project before it was fixed.

  The tests stage is now resolved from `pipeline.json` — a stage whose `state` is
  `tests`, or one declaring `gate.command` — and failing that from the ledger by
  name. When it cannot be resolved the gate still refuses, because a run is in
  flight and nothing in it reports a suite passing, but the reason now says how to
  make the flow readable.

### Added

- **`hooks/gate-observer.sh` — the observation the gate rests on.**
  `stage: … verdict pass` is typed by the agent the release gate constrains, so on
  its own the gate confirmed an assertion with the same assertion. The observer
  records the **observed** exit code of the command the project declared, as a new
  ledger line:

  ```
  gate:  <stage id> — command "<cmd>" — exit <N> — <ISO-8601>
  ```

  and the release gate requires the claim and the observation to agree. It records
  a red run as a red run — a hook that hid one would read as "the suite was never
  run", which is the opposite of what happened. Only the declared command is
  observed, compared on the normalised command line: `echo "npm test"` and
  `npm test --watch` are not the project's gate, and treating them as one puts a
  fabricated observation in the file the gate trusts.

  **No `gate.command` declared → the gate degrades to the claim alone.** Stated
  here rather than discovered.

  **The LAST observation, not any of them.** "Some run of the suite was green" is
  true of almost every repository that has ever been red, and a gate satisfied by
  history rather than by current state is satisfied permanently. Found by running
  the observer against this pipeline's own ledger, where an earlier green sat
  above a later red and the gate waved it through.

Guards: 310 → **311**. Property checks: 9 → 9. The new guard disarms the
corroboration — it makes the gate accept the claim alone — and requires the suite
to notice; `test/negatives.py`'s floor moved with it in the same change. The
release-gate suite is 16 → 29 fixtures, all run as processes.

## v1.50.0 — the stage-7 gate stops being a sentence somebody reads

### Added

- **`plugins/task-pipeline/hooks/release-gate.sh` — the stage-7 rule, enforced at
  agent time.** `stages.md` has always said a release does not leave stage 7 until
  the full suite is green at stage 6. That was a sentence an agent reads and a
  person hopes was obeyed, checked — when it was checked — after the tag was
  already public. A `PreToolUse` hook now refuses `git tag`, a tag push,
  `gh release create` and `npm publish` while the run ledger records no
  `stage: 6 … verdict pass`.

  Three narrownesses are the whole design, and each is the difference between a
  gate people keep and a gate people rip out:

  1. **Only outward acts.** Ordinary commits are how stage 5 works; gating them
     would fight the pipeline's own build loop and be gone within a day.
  2. **Only where a pipeline runs.** No `.task-pipeline/run.md` means exit 0
     before anything else is read, so enabling the plugin changes nothing in any
     other repository on the machine.
  3. **Only what the ledger says.** Nothing reruns a suite or believes a claim —
     `progress.md` already makes the ledger append-only, and this reads it.

  The refusal names the act, the ledger to record the stage in, and the opt-out.
  A refusal with no next step is how an operator learns to remove a gate.

  Fail-closed by construction: an internal failure exits 2 as well, because every
  non-zero code other than 2 is non-blocking in Claude Code, and a crashing gate
  that fails open is worse than no gate — it reads as one.

- **`test/release_gate_test.py`** — 16 fixtures, run as a process with real JSON on
  stdin, wired into `npm run test:all` and CI. Eight of them were watched failing:
  the first implementation fed its own python source to `python3 -` through a
  heredoc **and** tried to read the payload from stdin, so `sys.stdin.read()` came
  back empty, every release was classified as "not a release", and the gate
  allowed everything while looking installed. The payload now travels in the
  environment.

### Notes

- The hook lives in the plugin's `hooks/hooks.json` rather than in `SKILL.md`
  front matter. Front-matter hooks are scoped to a skill's activation; a release
  gate has to hold for the whole run, across turns where the skill is not the
  thing being invoked. `agent-sync` already enforces its leases from the same
  channel, so this is the family's proven path rather than a new one.

Guards: 309 → **310**. Property checks: 9 → 9. The new guard is the negative
self-test that disarms the release gate — it blanks the payload handoff, which is
how the gate was really broken for its first eight fixtures — and requires the
suite to notice. `test/negatives.py`'s floor moved with it in the same change,
because a floor below the count cannot notice losing the difference.

## v1.49.2 — four stray table rows, and a list that promised three and delivered two

### Fixed

- **The body shipped a rendering defect.** Four rows of the built-in-doctrine
  index — `artifacts.md`, `companion-skills.md`, `conventions.md`,
  `model-tiering.md` — sat between the grill's bullet list and `## How to run`
  with no header row above them. GFM needs a delimiter row to open a table, so an
  agent reading `SKILL.md` saw four lines of literal pipes. Moved back into the
  index where their shape says they belong.

- **"Three things the grill does beyond clarifying the request" listed two.** The
  displaced rows had taken the third with them. Restored from
  `references/grill.md`, which still carries it in full: **the design
  destination** — which Figma file, in which team, decided at stage 0 rather than
  at drawing time. Restored rather than renumbered, because the reference proves
  what was lost; renumbering to "two" would have made the body agree with itself
  and disagree with the doctrine.

Guards: 309 → **309**. Property checks: 9 → 9. This release restores content and
adds no enforcement — the defect was structural markdown, which no guard here
reads, and the count is stated because two probes read the newest section.

### Note on the token budget

The body is **5969 tokens against a 5000 cap**, up 108: the restored bullet costs
more than the four moved rows save. Correctness first — a body promising three
items and delivering two, with four lines rendering as garbage, is worse than
being over a soft cap it was already over.

The gap is now measured rather than estimated, so it stops being re-litigated by
prose trims. Three attempts at trimming prose produced 35 tokens between them. The
whole doctrine index is 555 tokens — 320 in the descriptive column, 235 in the
reference names — so compressing every description to nothing closes at most **26%
of the 1219-token gap**, and less than that if the stage numbers stay, which are
the navigational value. The remainder lives in the Stages table's `Gate` column
(`grep -c '^\*\*Gate' references/stages.md` → **0**: the body is its only home)
and in the five-step operating procedure. Closing the gap therefore means moving
content into references — a restructuring of the skill, not a trim.

## v1.49.1 — the entry states the count its own guard reads

### Fixed

- **v1.49.0 tagged but never released.** Its CHANGELOG entry stated no
  `Guards: N → **M**` count, so two of this repo's negative self-tests had
  nothing to patch and reported `PLANT DID NOT LAND` — the release job failed
  after the tag was already public. Same class as v1.45.0, and the guard worked
  exactly as designed: a probe that cannot plant says so instead of passing.

  The count is unchanged because v1.49.0 added a feature, not enforcement.

Guards: 309 → **309**. Property checks: 9 → 9. The installer change is
behavioural and carries no new guard; the count is stated because two probes read
the newest section and a count-shaped sentence with no count is the one case
where silence and agreement look the same.

### Changed

- Everything in v1.49.0, which never shipped: the installer now offers the
  family's routing block via `npx sshlg-skills routers --member task-pipeline`,
  scoped so it repairs only this skill's own section. See that entry below.

## v1.49.0 — the installer stops leaving the skill unrouted

### Changed

- **The installer now offers the family's routing block** (closing B-06 in the
  umbrella). Until now only `super-ux` delegated: install this skill on its own
  and no router was written at all, so an agent had the skill and no rule saying
  when to reach for it. The bundle installer wrote all eight, which is why
  nothing looked broken — the gap only opened for someone installing one member.

  Delegated to `npx sshlg-skills routers --member task-pipeline` rather than
  reimplemented, for three reasons:

  - The block describes what the machine actually has. A lone member rendering
    the whole thing would print a table for routers nobody installed.
  - `--member` scopes the write to this skill's own section. Verified by damaging
    two sections of a real block and running this installer: its own was
    repaired, the other left exactly as it was.
  - The launcher is the only writer that copies the operator's global instruction
    file before touching it. That file has no version control behind it.

  `--no-install` keeps it from silently downloading a package nobody asked for.
  When the launcher is absent the command is printed instead of failing: ending
  an install in an error over an optional follow-up reads as a failed install.
  Both paths were exercised.

## v1.48.0 — a screen is the frame implemented, and four mechanisms this project owed itself

**A screen is the frame, implemented.** Until now Figma was an address and a link: the
brief recorded which file, `screens.md` carried frame URLs, the linter checked they were
not stale. Nothing said the screen is **built from** it. Now the order of authority is
fixed — `super-ux` says what the screen does, the **frame** says what it is made of, and
`sheleg-design` says how it looks and moves **where the frame is silent**, after the file
and never instead of it.

Made concrete rather than aspirational: the composition is compared against the node
tree, not recalled; layout is read from `get_design_context`, because from a screenshot
it is recovered approximately and approximate is indistinguishable from exact in a
report; a node with a Code Connect mapping is used, not reimplemented, since a rewrite
is a silent fork of the design system; and a raw hex where a variable exists is a token
that has quietly split in two.

With the honest boundary that keeps it followable: **a frame is one width.** Behaviour
at other breakpoints, and states the frame never draws — error, empty, loading — are
decisions that get **recorded**, not guessed. Without that line the rule is broken on
day one and then ignored entirely.

**No frame for a screen: build it, name it, offer to draw it, mark what gets drawn.**
Figma stays a recommendation whose absence is named and never blocks. The screen comes
from the style pack, the spec says so screen by screen, and the run offers to draw the
missing frames into the file the brief already named — which screens, where, from what,
so the size is visible before anyone says go. Drawing happens only on an explicit go,
and whatever is drawn is marked as coming from implementation. **A designer must be able
to tell a decision from a generation**; an unmarked generated frame is the same false
confidence as an unproven green.

**Another agent may be in this repository right now.** Isolation used to mean *your*
passes not colliding with each other. It now also means someone else's: a worktree per
agent, always, because sharing a checkout is what turns two independent changes into one
corrupted state — a copy taken mid-write, an edit staged into another commit, a branch
switched under a running test. And a lease before any shared register where the project
carries `.claude/agent-sync.json`, because a worktree separates files and answers nothing
about who may edit the board.

With the asymmetry that keeps the rule from becoming a licence: **on finding the other
agent mid-run, leave their work alone.** Their uncommitted edits are not yours to stage,
revert or stash. Put a ref on your own committed work so a branch reset cannot lose it,
and continue in a worktree of your own — ending someone else's work to unblock yours is
what `residue.md` refuses, one layer up.

This is measured, not feared. One session produced four version collisions, a `files[]`
entry dropped silently by a merge and caught only by the validator, and a test run that
failed because a probe copied the tree while another agent was writing to it. This
repository now carries the coordination config it was telling every other project to keep.

**Four mechanisms this project had decided on and never built.**

`DEC-0001` ruled that `SURFACED: 0` is checked against what the run filed — a run that
opened a board row and reports nothing surfaced contradicts its own artefacts, and the
`Source` column makes that computable. The decision was recorded and nothing implemented
it, which is R-006's own subject applied to a decision instead of a finding. It is a
check now, and it carries its residual in the same breath: it kills the silent zero, not
the blind spot.

`R-006` has been in force for four releases because nothing could read the distinction
it draws. Stage 10 now records, per finding, **one of two words** — `behaviour` or
`reporting`. A row saying `reporting` stays open on the board; only `behaviour` closes it.

**The release path now runs the suite it advertises.** Two releases shipped over a red
suite because the negatives ran on the PR and never on the tag. A tag is not evidence.

**And a version number already spoken for now fails at the commit rather than at the
merge.** Four collisions in one session, each costing a renumber of a whole branch.

Guards: 294 → **309**.

## v1.47.2 — the body stopped retelling its own references

`Prerequisites` was 2585 of the body's 6585 tokens, and most of it was a second
telling: super-ux, the bridge, the grill, the harvest, the documentation gate and the
retrospective each have a reference that carries them in full. The body now keeps what
a reference cannot — the traps, and the one hard requirement — and points at the rest.

What stayed inline, deliberately: **the stage-3 spec gate stops** on a UI task with no
super-ux; the grill's single sanctioned bypass; **the retro is read two ways** and the
difference matters (standing instructions in full because they bind and are bounded,
the recent log queried because nothing caps it); a stale code graph is a false premise
**carrying the authority of a machine**, since a wrong doc gets argued with and a wrong
graph gets believed; and the operator outranks any document **only out loud**.

~6585 → ~6180 tokens against a 5000 budget. **Still over, and the rest is not a trim.**
What remains is `How to run` and `Stages` — the operating instructions themselves —
and moving those out is a decision about what a reader must have in hand before the
first stage, not a compression exercise. It is coupled to the description question the
v1.47.0 entry recorded: both are about what this one file is obliged to carry.

## v1.47.1 — the fixes a reader found, which three releases shipped without

v1.46.0 was tagged and published from a commit that carried this branch's doctrine and
none of the three commits answering the reviewer. The defects below were already found
and already fixed when the release went out; this is them arriving.

**`docs/DOCMAP.md` forbade the register shipping beside it.** It said, in as many words,
that no `docs/DECISIONS.md` is created here deliberately — and the release shipped that
file. The old rule was right about the risk and wrong about the mechanism: `OQ-####`
closes with `Resolved→DEC-####`, and a CHANGELOG version heading cannot be that target,
because two decisions in one release collapse to a single pointer. SSOT is kept by
direction now — the reason lives in `DECISIONS.md`, the CHANGELOG points at the id. The
reversal is `DEC-0003`, because a register that appears without a decision is exactly
the fork the old rule feared.

**`HOW-IT-WORKS.md` called itself the version it was written under.** Its first line
promises a rewrite every release and names the banner as the freshness signal; the
banner read 1.45.0 while every other surface read 1.46.0. Corrected, and the two
releases that landed from another session are named for what they were, so the gap in
the version history is explained rather than silent.

**An absolute rule keeps every keyword while an appended clause reverses it.** This
release found that class, guarded it on stage 10's criterion 13, and left `residue.md`'s
two absolute rules on plain substring presence — *"never released by this run, unless it
has clearly expired"* passed. Sweeping the fix to its siblings then produced the reason
to sweep it structurally: the second copy of the carve-out pattern had its escaping
doubled, so it matched a literal backslash and walked past every inversion while looking
correct. One home now — `_EXCEPTION_MARKER` and the `_carve_out` helper that reads it —
with two call sites.

**A probe demanded a dependency the harness disclaims.** `res8` required PyYAML to be
installed; the guard it tests degrades honestly without it. `test:all` was red on any
machine lacking it. Three branches now: the guard fired, the guard said it could not
look, or neither — and only the third is an error.

Also: the owner-row check went through `_row_cells` instead of a hand-rolled regex, as
that helper's own docstring asks; and a reflow that fixed a 157-character line had
orphaned two words onto a five-character one.

Guards: 291 → **294**.

## v1.47.0 — a green suite that cannot speak for an agent

The suite gate at stage 6 assumes the thing under test is deterministic: run it twice,
get the same answer, and a pass means something. An agent breaks that assumption, and
until now this pipeline had nothing to say about it — a grep across the plugin for
`llm-as-judge`, `eval suite`, `regression fixture` and `trace id` returned nothing.

**`tdd.md` gains *When the thing under test is an agent*.** The artifact under test is
the execution record, not the source: the code says what the agent is allowed to do,
only a run says what it did. Three tiers with unequal authority at the gate — step and
turn **block**, thread **reports** — plus the two rules an ordinary suite never needs.
**Assert the side effect, not the sentence**, because an agent that says it saved the
preference and did not passes trajectory and response and is broken. And **a model
judging a model is not a check until it has been calibrated** against human labels on
cases known to be bad. The suite is grown from production failures, minimised, and kept
permanently — a fixed defect that silently returns is the whole reason.

The gate states what it does **not** cover, as canon 6 requires: an offline suite speaks
for the cases already known and for nothing else, which is why production observation
stays a stage-8 concern.

**Three canons extended rather than an eleventh added.** Canon 3 says every fact has one
home, so the agent case belongs inside the canons it is an instance of, not beside them:

- **Canon 1** — where the subject is non-deterministic, the address is a **trace id and
  the assertion that ran against it**; a rerun is not the same run.
- **Canon 5** — a model used as a judge is the same object as a check: until it has been
  seen disagreeing with a human on a known-bad case, its pass is an opinion with a
  number attached.
- **Canon 8** — a score produced by a model is an estimate in every report that quotes
  it, however many decimal places it carries.

**`evidence-docs` gains one routing row** and no doctrine — it is a navigator. The row
names its target instead of linking it: this navigator already carries eleven
out-of-directory links that break wherever a packager ships the skill alone, and a
twelfth would widen a known defect. Stated rather than fixed, and the count is unchanged
at eleven — measured before and after, not assumed.

`Guards: 291 → 291`. This release adds doctrine, not enforcement: nothing here is
machine-checkable yet, and the count says so rather than leaving a reader to infer it.
The gate written into `tdd.md` is a specification a host project runs against its own
agent — this repository has no agent to run it against, so arming it here would be a
check with nothing to look at, which `gates.md` calls dormant and forbids passing.

## v1.46.0 — what a run leaves running, what "done" costs to say, and what a check is for

Three rules this pipeline had been following by disposition rather than by doctrine,
and one it had not been following at all.

**`evidence-docs` can now be reached in Russian.** It shipped without Russian triggers
while `task-pipeline`, beside it in the same plugin, had carried them since v0.14.0 — a
navigator nobody can summon is a navigator nobody reads. Its description now opens with
`Use when …`, names twelve triggers on both sides, and keeps the `без доков` opt-out the
body always documented. `task-pipeline`'s own description is deliberately unchanged: the
house auditor requires every description to open with `Use when …`, this repository's
validator requires the opposite — capability first, trigger second — and fails the build
on anything else. Measured in both directions; which of the two rules is wrong is a
decision, not a fix to slip into a release.

**A run is not only a diff — it is also everything it left running.** A background
shell, a monitor polling an API, a scheduled loop, a coordination lease, a worktree,
a container, scratch files, a draft PR. `references/residue.md` names eight classes
and requires each to be enumerated **by class, never by one tool** — because the
measured case that produced this file was a task inventory reporting *"No tasks
found"* while `ps` showed the monitor alive and polling every thirty seconds. An
inventory that does not contain the thing that leaks is a green light with no lamp
behind it.

Every gate now prints `holds: N` beside its verdict, the run ledger gains a fifth
declared line shape, and stage 10 gains criterion 13: give the environment back.
The asymmetry is the point — **end what this run started, report what it did not**.
The inventory is machine-wide and the authority is not, so a stale-looking lease
belonging to another agent is named, never released.

The field is `holds:` rather than `residue:` because `gates.md` already prints
`unmarked residue: 0` for documentation items, and `residue: 0` is a substring of
it. A check written for the new field would have been answered by the old line — the
class this repository has now met nine times, caught here before it shipped.

**"Done" is a claim, and it names what makes it true.** Every disclosure in this
bundle asks *what does it print when it did not look?* — of checks. `progress.md`
now asks it of the run's own sentences, which reach the operator where the check
does not. Three shapes, each requiring no intent to mislead: the plan reported as
the outcome, the reply reported as the result, the part reported as the whole. And
the honest negative is a result: *"not done, the fixture needs a credential I do not
have"* is a complete report where *"done, with a small caveat"* is not.

**The result is the goal; the check is how you know.** Every other line in
`gates.md` pushes one way — prove more, assume less — and read alone it produces a
run that spends an afternoon proving a one-character change. Verification now scales
to what breaking costs, using the `sev × blast` the board already computes, with
four named signals that you have crossed over. This never licenses skipping a gate:
the floor is not proportionate to anything, and cutting it to go faster is the
failure the file exists to prevent, arriving on schedule.

**Publishing was half a loop.** `retrospective.md` closes it: an issue resolves when
the **behaviour** changed and its closing comment names the file, the line and the
guard; an issue nobody worked stays open rather than being triaged into silence;
nothing is deleted, because the number is what the CHANGELOG points at. The queue a
run pulls from when it finishes early is that pile, then the board, then the open
questions.

Guards: 275 → **291**, each still proven against a planted defect — including a
neighbour probe that caught a defect in one of this release's own guards on its
first use: the criterion-13 check scoped *to the next heading* rather than *to the
item*, so a needle parked in between answered for the rule.

## v1.45.1

### Fixed

- **The v1.45.0 entry had no `Guards: N → **M**` line**, so the negative
  self-test that plants a stale count had nothing to plant into and failed with
  `PLANT DID NOT LAND`. The count is a claim about *now* and every release
  section is required to restate it — a release that omits it silently disarms
  the check that keeps the number honest.

### Counts

- Guards: 275 → **275**.

## v1.45.0

### Changed

- **The body went 367 lines / 7514 tokens to 338 / 6088** — measured with
  `cl100k`. The reference routing existed **three times**: a 36-row "Built-in
  doctrine" table, a flat `## References` catalogue below it, and again in the
  stage table's `Invoke` column. One home now — the routing table, keyed by the
  stage that sends you there — and the four files that lived only in the flat
  list gained rows so nothing lost its trigger.

- **The description is 970 chars**, exactly the 5% headroom the canon asks for,
  down from 1010. Getting there took three attempts: the validator locks the
  `Not for:` exclusions and the verbs `adopt`/`harden` against the NOTRIG evals
  from the 2026-08-03 design, and refused two rewordings before accepting one
  in text nothing had locked.

### Counts

- Guards: 275 → **275** — this release adds none; it removes duplication from
  the body and touches no check.

### Known gap

- **The body is still 6088 tokens against a 5000 cap.** What remains is a
  36-entry routing table and a five-step operating procedure, and both are what
  the skill *is* — a body that indexes 32 references cannot be smaller than its
  index. Cutting further would mean removing the routing this skill exists to
  do. Recorded rather than papered over: the number is real and the canon's cap
  does not have a clause for a skill whose body is a router.

## v1.44.0 — six lessons other projects paid for, carried home by the mechanism that exists for it

`retro.publish` sends a skill-level lesson upstream as an issue. Six arrived in one day
from projects that are not this one, and every one is a diagnosis: the class, why the
existing doctrine did not catch it, and the fix by grade. This release is those six.

| Issue | What it bought |
|---|---|
| #30 | a name in `verified by` **resolves**, or the row is `unknown` — never `verified` |
| #31 | a probe that mutates a file asserts its plant landed **— now a guard** |
| #32 | a seam is not a deliverable: an explicit REQ for the boundary, phrased as a journey |
| #33 | the tests gate names **what each case consumes**; a timeout is unclassified, not slow |
| #34 | stage 10 carries a `publish:` line — an unarmed path stops looking like silence |
| #35 | a ratchet's matcher is itself a check: feed it a **near-miss it must reject** |

### Two of them had already been found here, independently

**#35 is the neighbour probe**, shipped in v1.42.0 after a reader defeated six guards whose
evidence sat next to their subject. The reporting project reached it from a ratchet whose
matcher credited every parent with its child's coverage. Same class, two routes, no
contact — which is the strongest evidence either had.

**#31 is R-001**, born here on 2026-08-03 and **retired in v1.38.0** on its own trigger:
*"a probe harness exists that asserts the plant changed the parsed text"*. The harness does
exist. The retirement was still premature, because the condition was *"a harness exists"*
and the thing that mattered was *"the harness is used everywhere"*. It cost the reporting
project three incidents in one day and this repository six in this session's own releases.
**A retirement trigger phrased as the existence of a mechanism, rather than its reach, is
a trigger that fires early.**

### The number that took four attempts

Enforcing #31 meant counting probes that mutate a file without asserting the plant landed:

```
hand-written classifier   206 of 206 already carry it   (wrong)
the guard, first version   22 do not                    (wrong — one spelling)
the sweep that followed    "fixed" 6 sound probes, corrupted 5
the truth                  16
```

The guard corrected the hand count that motivated it. Then the guard was itself the class
two sections above — keyed to one spelling, it reported as defective six probes that
obeyed the rule in different words, and a sweep written from that verdict split five live
statements. Found by `compile()` and a restore from git.

**Every** mutating probe carries the assertion, and **no figure is written here** — the
third attempt to put one beside it was wrong too. The count is a `grep` away and the
guard computes it on every run; a number in prose next to a check that can count is
restating instead of computing, which is the rule this very release imports and which
this paragraph broke three times before it stopped trying.

- Guards: 261 → **275**.

## v1.43.0 — the rail said where, and nothing said what happened

A fourteen-iteration session on this repository ended each return with the same question
from the operator: *what did you actually do?* The rail answered **where** the run was —
one line, computed, correct — and nothing answered the rest. Everything else was
recoverable from artefacts; what a run learned by accident was recoverable from nothing.

### The hand-back

At both boundaries — an iteration's close and stage 10's — the run now writes four
sections and two lists:

```
TASK        the request as it was GIVEN, quoted from the brief
PROGRESS    where the run stands against that request
DONE        what was solved, each with its evidence
SURFACED    what came up that nobody asked for

DECISIONS WAITING  <n>   each as a question with options, asked HERE
AMBIGUITIES        <n>   computed from four registers, with ids
```

**TASK is quoted, never paraphrased** — a run that restates the request in its own words
after eight iterations has rewritten it, and the operator cannot see that happen.
**DECISIONS WAITING are asked, not parked**: a question in a report is answered days
later, if at all. And **AMBIGUITIES are computed**, from four registers an earlier stage
already wrote — open `OQ-####` rows, carry-over rows with no home, REQ rows whose check is
`review` rather than a command, and source-ledger rows reading *none found*. An unbounded
*"is anything unclear?"* becomes a ritual sentence within three runs.

**It is a gate criterion, not a good intention.** `progress.md` already carried one
instruction with no gate behind it — *"copy it, tick it"* — and the v1.37.0 audit found
that no run had ever obeyed it.

### The reader found that this release built what it had just condemned

A gate criterion with **no artefact**. Every guard read the doctrine files, so all any of
them could establish was that the instruction was still written down — none could
establish that a run obeyed it. The reader then constructed a conforming hand-back
concealing a weakened test and showed that **nothing in the repository would notice**,
and that an audit a year later could reach no verdict either way, because there would be
no run records to check. This file's own diagnosis of *"copy it, tick it"* — a rung-1
rule read as rung 3 — reproduced one level up.

**The hand-back now has an address:** a `hand:` line in the run ledger, declared as its
fourth shape. `grep -c '^hand:'` against `grep -c '^iter:'` is what makes a missing one
readable.

Six more, all verified by planting and watching `PASS`:

- **`"hand-back"` as a bare substring could not tell a requirement from a mention** — a
  gate reading *"the hand-back is OPTIONAL and may be skipped"* passed, in the release
  whose entire argument is that it must be a criterion. Both gate guards now require the
  normative phrase;
- **the gate span was unbounded below** — the GATE is the last bullet, so a paragraph
  after it answered for it;
- **the template was every fence joined**, so a worked example — the likeliest next edit
  to that section — would have answered for the template;
- **the two lists were left to prose** while the four sections were read from the fence,
  which is the split this release wrote a guard to forbid;
- **the AMBIGUITIES subsection could be replaced by explicit judgement** and pass, keeping
  the four words as *examples*;
- and a relocated section was reported as a deletion.

**Four doctrinal defects, not guard defects:**

- *"at both boundaries"* named a pair this file defines as something else three sections
  above — a reader resolving it there writes a hand-back at task start, where TASK is the
  only field with content;
- **the four ambiguity sources had no commands**, though the section claimed *"each read
  by a command"* — and one of them would have grepped for a string the source ledger's own
  doctrine never writes, returning a false zero;
- **one register is structurally zero at the gated boundary**: stage 10's own gate already
  forbids an unresolved carry-over row, so that count is zero because a sibling clause
  compelled it. The section now says to print *why*;
- and **`acceptance.md` — the file stage 10 actually opens — never mentioned the
  hand-back**, while carrying every other criterion. Two surfaces were updated where four
  state this gate.

**Still true and stated rather than fixed:** `SURFACED` has no register behind it, and the
doctrine calls it the section that earns the hand-back. *"Nothing surfaced"* remains a
quiet decision. The `hand:` line records that a hand-back happened, never that it was
complete.

### Six predicates answered by their neighbours, all caught by their own probes

- the four section names were read from the whole section, and `SURFACED` appears in the
  sentence explaining why SURFACED matters — so renaming the template row left the guard
  green. It now reads the **fenced template**;
- `asked` appears in `SURFACED`'s own description (*"nobody **asked** for"*), so the
  decisions check was answered by a neighbour;
- and the section span was narrowed to `#{2,3}` by reflex, which cut the guard off from
  the `###` subsection holding four of the things it checks. **The span follows the
  subject, not a house style** — v1.42.0 narrowed a different span for the opposite
  reason.

Not one of these needed a reader. The neighbour-probe habit shipped one release earlier
caught all three, which is the first evidence it does what it was written for.

- Guards: 253 → **261**.

## v1.42.0 — a probe proves the phrasing its author had in mind

Six times in one session a guard was defeated by **text that was not its subject**, and
every one of those guards had a probe, and every probe fired. The probes and the guards
were written in the same hour from the same reading of the same file, so they shared the
blind spot rather than covering it.

| The check's subject | What answered it instead |
|---|---|
| stage 2 names the loop's arming | *"it **arms** the UX track"*, present since v1.7.0 |
| the section states the authorization floor | the same phrase in a Rationalizations row, and in a section from v1.11.0 |
| the run stamps have a cap | the **standing instructions'** `max 10` in the same cell — and, once narrowed past it, the same cap on the other side of the `·` |
| a section read in full stays capped | rows under one heading, while a second heading held forty more |

### The doctrine failed its own first use, and a reader caught that too

R-005's fourth consecutive reader read the three new probes against the section that
defines them. **`nb03` was not a neighbour probe.** It planted the needles of two
*retired* predicates — proving the guards that used to exist were neighbour-answerable
and saying nothing about the one that does. The instruction *"plant the guard's own
evidence"* reads as *"plant something that used to satisfy it"* unless it says **which
literal**, and now it does: the one the predicate matches today, read out of the guard.

Seven more, each planted and watched passing, each now replayed and failing:

- **Part 1a's precondition could be replaced by its opposite** and a housekeeping aside in
  a `###` subsection answered for it — the reading `Default off` exists to forbid, shipping
  behind a parenthesis;
- **the stage-2 guard's declared span was false.** Its comment said *"the GATE bullet and
  nothing else"*; the GATE is the last bullet, so the split handed it everything to the
  section end and a trailing note satisfied it;
- `- **GATEways to stage 3:**` was taken as the gate — no word boundary;
- **a decoy row about the archive answered for the live file**, because the retrospective
  check scanned every `|` line rather than the row it names;
- **the scope depended on a `·`** no doctrine requires: replacing it with `, and` restored
  the v1.41.0 defeat by punctuation;
- **one disjunct was dead and the live one was a literal** — the source line-wraps, so the
  check was a false positive on any reword and a false negative on inversion;
- and **rekeying the stage-2 guard silently lost coverage**: deleting the whole queue
  bullet began to pass, while its probe kept firing only because it *also* deleted the
  gate clause. A probe whose stated claim has quietly become another probe's claim.

**A probe that only deletes is not a neighbour probe** — it may be correct, but if it
leans on copies already next door it must assert they are there, or a later edit demotes
it to a delete-only test that still passes.

### The neighbour probe

`gates.md` now asks a guard that reads a scoped span for a **second** probe, planting in
two places at once: break the subject, plant the guard's own evidence **next door**, and
require it to still fail. A guard that goes green is reading the neighbourhood, and the
ordinary probe cannot tell the difference — which is why it is a separate probe rather
than a stricter one.

Three shipped with it, one per guard that fell this way. **The third failed on its first
run and was right to:** a planted sentence saying *"after-decomposition remains a word in
the schema"* satisfied the stage-2 guard, proving it neighbour-answerable. The guard is
now keyed on the stage's **gate** — what it must DO — rather than on prose around it,
because prose above a gate can say anything.

**Positional narrowing is not scoping**, and three of the six were "fixed" that way
before falling again to text still inside the cut.

### Half of B-057 was already mechanised, and the row overstated it

`test/negatives.py` runs `differs_from_repo` on every planted copy, so a probe whose
needle no longer matches fails **loudly** rather than silently — which is what every
stale literal in this session actually did. The remaining half is the silent one, and it
is what the neighbour probe is for.

- Guards: 250 → **253**.

## v1.41.0 — one line per run is a slope, not a bound

`retro.md` is read **in full** at stage 0, and its own doctrine called both read sections
*bounded by construction*. Measured 2026-08-10:

```
standing instructions   ~1 234 tok   capped at ten
run stamps              ~2 099 tok   27 rows, capped by nothing
recent log             ~12 441 tok   queried, not read
```

The v1.38.0 audit found exactly this shape in the narrative log and moved it out of the
floor. It left the neighbour in the same file, with the same property, because the
neighbour's growth is **tidy** — one line per run. A tidy slope is still a slope: at a
hundred runs the stamp table alone is ~7 800 tokens of a floor the doctrine believes is
bounded.

**The cap is ten, and the cold trigger is why.** It reads *the last five run stamps*, so
ten is that with a margin and a rotated row can never be one the trigger needed. Eighteen
stamps rotated into `docs/superpowers/retro/2026-Q3.md`, whole, append-only. The stamp
section went **2 099 → 1 088 tok**, the read portion **3 333 → 2 335**, and the stage-0
floor to roughly **35 300**.

### The reader found six ways past the cap, and one of them was the doctrine's own command

R-005's reader defeated the first cap guard six ways, each planted and watched passing:

- **a second `## Run stamps — …` heading in the same file** held forty more rows and
  passed. The guard read a *section*; stage 0 reads the **file**;
- **one leading space** on a row — still a valid table row — hid it from `startswith("|")`;
- **the stamp command this doctrine ships** (`printf '%s · %s\n' …`) appends prose, not a
  table row. An agent obeying the shipped instruction literally produced forty stamps the
  guard could not see, with `unlooked: 0`;
- **`templates/retro.md`** ships the same table to every host project and was outside the
  corpus — the fourth hand-written list this repository has caught, against an invariant
  that says corpora are discovered;
- **rotation by deletion** passed: a stamp removed from `retro.md` and absent from the
  archive is history destroyed, and the guard could not tell moving from deleting;
- and the row check — already narrowed twice — was defeated by **swapping the two items
  around the `·`**, which is the standing instructions' `max 10` answering for the stamps
  again, on the other side of the separator.

Both guards are rewritten to count by **predicate over a discovered corpus**: three stamp
shapes (table row, list item, and the `<date> · <sha>` line the doctrine writes), every
file carrying a `## Run stamps` section, and the doctrine's cap read from the segment that
names the stamps rather than from anywhere in the row.

**Four surfaces had never learned the rule** — the live section's own intro, stage 10's
prune, `templates/retro.md`, and `templates/retro-archive.md`, which had no destination
section for a rotation the doctrine names. And stage 0 still called *one line per run* a
bound. All five now say the same thing.

**A hand-written count in this release was wrong.** It said twenty-one stamps rotated;
computed, it is **eighteen** (28 → 10). In a repository whose loudest canon is *compute,
never restate*.

### Two predicates that were answered by their neighbours

Both found by their own probes, both the same shape as the defects the last release's
reader named:

- the first version asked whether the file contained *"one line each"* and *"bounded by
  construction"*. After the fix both survived **only inside the sentences criticising
  them**, and the guard fired on its own correction. A predicate that cannot tell a claim
  from its refutation has a false-positive budget above zero, which `gates.md` sets at
  zero;
- scoped to the table row, it was then answered by the **standing instructions' own
  `max 10`** in the same cell. It now reads only the part of the row after `Run stamps`.

- Guards: 248 → **250**.

## v1.40.0 — the loop had a cadence and no queue

`run.loop` said how **often** to continue. It never said **what the next item is**, so an
armed mode still left the run choosing its next move by recollection — `learned.md` rule
16, once per fire. And nothing scheduled the next turn at all: on 2026-08-10 a run of
this pipeline wrote *«продолжаю без остановки»* and the turn ended, because a sentence
about future behaviour is not a wakeup. That run is this release's occasion and its
evidence.

### The queue is stage 2's

The **module map** when the brief was a platform, the plan's task list otherwise. Both
already existed, both were already ordered, and neither had ever been named as the thing
the loop walks. `run.loop.queue` names it; `run.loop.arm` says where the mode is armed,
and the default for a queue-bearing run is **after decomposition** — arming at preflight
arms a loop with nothing to walk.

Arming is a consequence, not a request, for the same reason the mode is recorded rather
than asked for: a capability the operator must remember to switch on is one they forget
on exactly the run that needed it.

**What arming does not change is stated where it could be missed.** The four stops are
the four stops; a `manual` gate still waits; an outward act still needs its own specific
authorization. *A generic flag is not a specific authorization*, and arming a queue is
the most generic flag there is — guarded, because that sentence is what the deploy floor
rests on.

### `mode: dynamic`

`interval` was the only mode while a fixed tick was the only primitive. A harness that
can schedule its own next turn picks each delay from what it is waiting for, and **prints
the delay it chose** — the disclosure that replaces an interval run's job id. A run
silent about its pacing cannot be told apart from one that quietly stopped, which is the
claim this file already forbade for harnesses with no primitive at all.

### The goal is re-read between items, not only the board

Each iteration already re-measured the work-list, which answers *what is open*. It did
not answer *whether the open thing still serves what this run was for*. A queue built at
stage 2 outlives the reason it was built, because the operator learns things between
items and says so. So the bottom of an iteration now quotes the goal, states whether the
next item still serves it, and re-orders or re-scopes when it does not — a row that stops
serving the goal leaves for the board with its reason.

A queue re-derived only by `age` and `sev` is honest about priority and silent about
purpose. Both numbers can be right while the run finishes something the operator stopped
wanting two items ago.

### The reader found the contradiction, not the bug

R-005's reader defeated all five guards and then read the doctrine as a reader rather
than its author. Part 1a said *"arming is a consequence, not a request"* and stated its
trigger as a fact about the **work** — a queue with more than one item — with no
antecedent about configuration. Two sections above, the same file says **Default off.
Silence arms nothing, exactly as silence authorizes no deploy**, and `grill.md`'s deploy
floor is explicitly said to rest on that distinction. Read cold, Part 1a arms a loop in a
project with no `pipeline.json` at all.

The contradiction was in the phrasing, not the intent — `stages.md` had already restated
the rule with the antecedent intact. **Part 1a gave way**, and a guard now requires it to
state its precondition, because five guards checked for the presence of strings and not
one would have noticed either reading.

What the reader took apart in the guards, all verified by planting the defect and
watching `PASS`:

- **a deleted contract was a skip, not a failure.** Removing the whole `run.loop` block
  left CI green with two tidy `unlooked` lines — and `run` allows additional properties,
  so the example still conformed while meaning nothing;
- **`_loop_block` searched instead of addressing.** A deprecated top-level `loop` earlier
  in file order answered for the real contract;
- **presence tests let the release's own thesis be reverted.** `arm` existed, so setting
  the example back to `preflight` passed;
- **`if _qv and …` short-circuited itself** — an open string in place of the queue enum
  passed, which is precisely the failure the guard was written for;
- **the floor guard had never tested its own rule.** Its phrase entered the file in
  v1.11.0, twenty-nine releases earlier; both doctrinal statements could be deleted and a
  Rationalizations row kept it green;
- **the dynamic-disclosure regex was content-blind** — a sentence keeping the words and
  inverting the obligation passed — and it triggered off the prose word, so renaming the
  mode switched the guard off;
- **`arm the mode` matched a bullet forbidding arming**, and `"loop"` matched any
  sentence about any loop. Both now key on the schema's own tokens.

Guards 233 → **248**: seven more probes than the first pass shipped with, six of them for
fail sites that did not exist until the reader's findings were fixed.

### Also

- **A guard was listing the legal modes instead of reading them.** Adding `dynamic`
  failed the guard on a correct example — a check enforcing its own staleness. It now
  reads the enum out of the schema.
- Guards: 233 → **248**, one per new fail site, each with its planted defect.

## v1.39.0 — the skill could not be reached by the word "audit"

`references/audit.md` has said since v0.1.0 that an audit may be **the whole task** —
stages 3–5 producing findings and fixes instead of a feature. No routing surface named
it. Every trigger noun was build-shaped, and the exclusion clause read *"Not for:
answering a question, explaining or reading code"* — which is the opening move of an
audit, a bug hunt, a production check and a PR review alike.

### Measured, not supposed

Ten routing queries, one fresh agent each, holding nothing but the competing skill
descriptions and one user sentence (`evals/routing/render.py`, results in
`evals/routing/RESULTS.md`). **7 / 10 before.** The three misses were the three the board
row predicted, and none of them was a failure to find a match — each agent **quoted this
skill's own exclusion clause back as the reason it refused**:

- «проверь, нет ли ошибок в обработчике вебхуков» → `none`
- «проверь, всё ли живо в проде после вчерашнего релиза» → `none`
- «посмотри PR #24 и скажи, что там не так» → `none`

A fourth result only the reasoning shows: «сделай аудит модуля оплат» *did* route, and
justified it by stretching the build verb `hardening`. A right answer resting on a
stretch is one rewording from a miss.

### The boundary is what a request ends in

Not whether it reads. An answer stops in the conversation; a change **or a finding**
lands in the tree, and the pipeline is what carries REQ rows, board rows and fixes
there. The description, the portable routing rule and the Cursor rule now all say so,
and `reading` is gone from the exclusions — guarded, so it cannot come back quietly.

### Two things the harvest found before the first grill question

- **`перевести` was locked into the verb list by the v1.9.0 design and never shipped.**
  It existed in exactly one place in this repository: the design that locked it.
- **`REQ-003` was accepted `verified` anyway.** The evidence recorded was the clause's
  *shape* and its character count — neither of which can see a missing member of the
  list the REQ locked. An L1→L2 absence that passed an L5 check. A guard now reads the
  locked list out of that design and compares it to the shipped surface, so the next
  dropped verb is a failure rather than a week.

### The reader earned its standing instruction

R-005 exists because an author's probes only exercise the shapes the author already
thought of. Dispatched on the nine new guards, an independent reader defeated them
**fifteen ways**, each verified by planting the text and watching the validator still
print `PASS`. The three worth naming:

- **A presence test over a whole file proves a word exists, not that the rule says it.**
  The reader deleted the entire boundary clause from the Cursor rule, put the old
  exclusion back, added one unrelated sentence elsewhere containing the same four class
  names — and the guard passed. Both cross-surface checks are now scoped to the
  `## Routing` section.
- **A `should_not_trigger` control counted as coverage.** The eval-coverage guard joined
  every query regardless of category, so deleting all four findings evals and mentioning
  the words in one negative control certified *named and untested* — the exact state it
  cites `B-046` for — as green. It now reads `should_trigger` queries only.
- **The anti-dormancy sentinel was itself one synonym from dormant**, and the
  locked-verb guard read a regex out of a document this repo forbids maintaining, so
  relabelling one heading in a superseded design would have silenced the check that
  exists because a verb was silently dropped. Both now fail loudly instead.

Nine of the fifteen were in checks written that same hour. The tenth fail site had no
probe at all — ten branches, nine tests — which is the invariant the repository states
about itself and did not keep.

### Also

- **False-positive controls, because widening a vocabulary can steal work.** Three
  competitors already claim the word *audit* — `seo-aeo-audit`, `ux-audit`,
  `make-skill`. All three are eval cases now, and all three still won their query.
- **R-003 sweep** turned up the same word-map ceiling that produced R-006, in the
  redaction-rule count: past ten it compared against the digit alone. It now accepts
  either form and names both when it fails.
- Guards: 218 → **233**; eval cases 21 → **28**; description 956 → 1004 of 1024, paid for
  by cutting mechanism prose that could not affect routing.

## v1.38.0 — the wall came down, and a green started meaning something

An audit of this skill measured nineteen problems and asked one question of all of them:
*why can an agent that follows every rule here still report work it did not do?* The
answers were not in the doctrine. They were in how much of it there is, how it is
delivered, and what nobody checks.

### The wall

`commands/task-pipeline.md` — the first text an agent reads when the skill fires — was
**one paragraph of 1281 words carrying 25 obligations, with a 4115-character line**.
Twenty-five duties in one breath: which of them an agent obeys is a function of position,
not importance.

Same doctrine, eight headed sections, nothing removed:

```
paragraphs        5  ->  34
longest paragraph 1281 words  ->  295
longest line      4115 chars  ->  261
```

### The trigger surface said nothing about two of the three modes

`setup` and `checkup` appeared in **no browsable surface** — not the skill description,
not the command description, neither manifest. `checkup` exists specifically to be run
when nothing else is; the only way to learn it existed was to open the file you open by
running the thing it replaces.

The description was also at **1015 of its 1024-character ceiling**, with ~40% spent on
mechanism prose that cannot affect routing. Cut, both modes named, and it now sits at
956 with room to grow. Both manifests described the product as it stood at v1.30 — seven
releases of capability absent from the only text a marketplace shows.

**The plan proposed separate command files for the two modes and the doctrine refused
it.** `exposure.md` says *a mode of the command, not a new command, because a second
command costs every surface a command touches*. The doctrine is older than the plan and
it won.

### `test/probe.py` — R-001's retirement condition, three years of releases late

The standing instruction R-001 has said since 2026-08-03: *prove the plant landed in the
text the check actually parses.* Its retirement condition, written at birth, was **"a
probe harness exists that asserts the plant changed the parsed text"**. It was never
built, and three probes failed in a single day for want of it.

Three assertions per plant, and the third is the one hand-rolled probes keep missing:

1. the substitution **landed** — `replace` matching nothing raises nothing;
2. the exit code is **non-zero** — never a `FAIL` line on stdout;
3. **the guard that fired is the guard under test**, named up front rather than
   recognised afterwards. A plant that trips some *other* check has proved that other
   check works.

The harness self-tests its own failure branches (`npm run test:probe`), because a
harness whose failure path has never executed is exactly what it exists to stop. **On its
first use it caught two of this release's own guards being too loose** — one accepted any
three reader states rather than requiring the load-bearing one, and one matched
`none found` against a coincidental sentence in another paragraph.

### The independent reader is now dispatched by a stage, and read by its output

R-005 requires an independent reader on any change that adds or widens a check. Four pull
requests of almost nothing but check work were opened in one day; the review app reported
**`skipping`** on every one, and twenty-two guards merged on author probes alone. Nothing
was violated. Nothing read the reviewer's output either.

Stage 7 now dispatches the reader — a subagent it can watch, a bot whose **verdict** it
then reads, or a person — and records exactly one of three states beside the gate:

```
reader: 6 findings, 4 confirmed
reader: none found
reader: NO READER — <why>
```

The third is printed, never omitted. *A reader was requested* and *a reader reported* are
different facts that look identical in a transcript.

### `learned.md` rule 22 — an operation that changed nothing reports like one that changed everything

Four incidents in two programmes, each invisible until something downstream failed: an
import that never landed, a doctrine phrase worded differently, a `gh` call refused behind
`>/dev/null`, and a test piped to `head` so `$?` belonged to `head`. **Assert the effect,
not the call.**

### The retro's uncapped narrative stopped being read in full

The doctrine said stage 0 reads three sections of `docs/superpowers/retro.md` in full
because *"all three are bounded by construction, which is why the cap is not
negotiable."* Measured, that claim was false:

```
Standing instructions   ~ 1 394 tok   capped at ten rows
Run stamps              ~ 1 842 tok   one line per run
Recent log              ~10 937 tok   narrative — capped by nothing   ← 74% of the file
```

An uncapped section inside a source that **binds** the run is precisely what makes the
capped part get skimmed. The log is now **queried by the task's nouns**, like the
archive; the instructions and the stamps are still read in full, because they are the
part that is actually bounded.

**Stage-0 reading floor: ~47 750 → ~36 950 tokens** from that one change.

**And the audit that found this over-claimed in the same paragraph.** Its own table said
`stages.md` was *"read in full at stage 0"*; grepping the obligation returns only the
retro. The report now says *the gates a run must satisfy*, which is weaker and true.

### The preflight now says what has not been measured

It reported companion availability in careful detail and this skill's own evidence not at
all — while `evals/RESULTS.md` recorded **one self-observed run by the author and zero
blind runs on zero models**. A skill silent about its own evidence is read as tested, by
the bundle that demands evidence of everyone else. The line prints while no blind run is
recorded and disappears when one is; it is a state of the evidence, not a warning.

The suite itself was frozen at the v1.9 feature set — **zero cases** touching the board,
the verification ledger, the exposure line, the progress rail, `checkup`, `setup`,
`copywriting` or `sheleg-design`. Now **21 cases**, including the two no-task modes,
the three stage-3 tracks, the progress rail and run ledger, the dispatched reader, and a
question that must **not** trigger the pipeline at all.

Guards: 210 → **218**, property checks 8.

## v1.37.0 — the audit, and the four things it found the pipeline could not say

One release, four modules, and an audit that put four questions to this pipeline and
answered them with measurements rather than opinion:

- **99 shipped REQ, 99 of them at `Human: never`** — nothing has ever been confirmed by
  a person, and the exposure line has been saying so on every run.
- **`copywriting` appeared 0 times in the bundle and `sheleg-design` once**, as a name in
  a README list.
- **The review loop ran ten rounds, ten, eight, four, three** against a stated ceiling of
  two stage re-entries — because a review round was named in no cap at all.
- **Nothing ever printed which pipeline, which module, or which iteration was running.**
  The run checklist existed and was marked *"copy it, tick it"*.

Guards: 188 → **210**, property checks 8. Every one watched failing against a planted
defect, and three of the probes were wrong before their guards were.

### The lesson that stopped dying in the repository that learned it

`retrospective.md` has said *"open an issue upstream"* since v1.9.0 and named no
repository, no trigger and no authorization — an instruction on rung 1 that every reader
took for done. So a defect in **the skill** — a gate that loops, a doctrine promising
what nothing enforces, a rule firing on the wrong shape — was rediscovered independently
in every project that ran the pipeline and fixed in none of them.

**Opt-in, per project, off by default**, `pipeline.json` → `retro.publish`:

```json
"retro": { "publish": { "repo": "…", "label": "retro-insight", "redact": "strict" } }
```

Absent, nothing is published and nothing is asked. Opening an issue in another
repository is an **outward act**, and an outward act taken from a generic flag is one
nobody authorized — the same floor deploy authorization uses.

**The body is printed in full before it is sent, and the printed string and the sent
string are one string.** Redacting after the print, or printing a tidier version of what
actually goes out, is the false-success shape this bundle names outright: a mechanism
reporting on itself instead of on what it did.

**Five numbered redaction rules**, because *insight only* is not a specification. No host
paths — only paths inside task-pipeline itself. No host identifiers: repository,
organisation, branch, commit, tag, issue. No code, no config values, no data, not even
redacted. No names of any kind. And the title states the **class**, not the incident.
When in doubt the rule is subtraction: an insight that survives losing a detail is still
an insight, and a detail that leaks cannot be recalled from an index.

**Seven guards, and one of them was broken by the fence above.** The check that makes the
doctrine's own worked issue obey its own rules was silent against three separate plants —
an absolute path, a commit id, a foreign repository slug — because the fence scan matched
` ``` ` followed by a newline, and the ```json block one paragraph up made every
subsequent fence pair with the wrong delimiter. Five fence scans across four modules had
the same bug; all are language-tolerant now, and the earlier modules' probes were re-run
to prove the change broke nothing (R-003: sweep the detector's siblings).

### What it does, how it sounds, how it looks

The audit measured this one rather than argued it: **`copywriting` appeared zero times
in the whole bundle, and `sheleg-design` once — as a name in a list in the README.**
Meanwhile the companion matrix named six super-ux surfaces while super-ux shipped eight
skills and fifteen commands. So a run designed a flow, then wrote its interface strings
by taste and picked its visual values at the keyboard, and every gate in the pipeline
reported green over both.

**Stage 3 now runs three tracks, and none substitutes for another:**

| Track | Answers | Owner |
|---|---|---|
| UX | what the interface must **do** | super-ux — the WHY→UI→scenario chain |
| COPY | how it **sounds** | `copywriting`, against the brand pack |
| VISUAL | how it **looks** | `sheleg-design` — tokens, themes, rhythm, motion |

Each carries its boundary in both directions, because a track that over-reaches is
routed around. The copy track takes interface strings, errors, empty states, the
landing, the user-facing changelog — and explicitly **not** commit messages, PR text,
code comments or a developer README. The visual track takes the visual layer and
explicitly **not** a purely structural change, which is the UX track's.

**A refusal is a sentence, never a silence.** *"as is"* ends the visual track and
*"draft"* ends the copy track; either is the operator's call and costs nothing. But it
is recorded in the brief and said in the close-out, because a track skipped in silence
and a track that ran are identical afterwards — the `⊘` rule one layer up.

**`sheleg-design` joins the matrix and the preflight**, and super-ux's row finally names
its copy half.

**The new guard found a live defect on the clean tree before it found anything else.**
It compares the matrix's *"needed for stage N"* cell against what that stage actually
says, and reported that `chrome-devtools` had been pointed at **stages 5–6 since the day
it was added, with stage 5 never naming it**. Fixed here: stage 5 now checks a rendered
surface per task, while the implementer that wrote it is still dispatched.

**And a probe found a hole in its own guard.** Removing `copywriting` from stage 3 left
the check silent, because it reads matrix **row names** and the copy half lives inside
super-ux's own cell — precisely where it had been invisible all along. A second, narrow
check now covers the three tracks by name. It is narrow on purpose: generalising the
sub-skill mapping would demand stage 3 name `/brand-lint` and `ux-audit` too, and a
check that over-reaches is switched off by the third person who hits it.

### The loop that had no ceiling, the exemption nobody measured

Three findings from the same audit, all of them gates behaving as prose.

**The review loop was capped by nothing.** `build.md` caps the stage-5 fix loop at five
rounds per task and `loop-guard.md` caps stage re-entries at two — and a review round is
neither, so nothing counted them. The run stamps say what that cost: **ten rounds, ten,
eight, four, three**, in one programme.

**A flat cap would have been the wrong fix**, and this is the part worth keeping. Every
one of those runs recorded *"none from my probes"* beside its count — the reader was
still finding real defects on round nine. Stopping at two would have shipped them. So
the cap is a **decision point**: default 3 rounds per artifact (`pipeline.json` →
`run.review.maxRounds`), and at the cap the run stops reviewing and prints the pair
`audit.md` already defines, per round:

```
review cap reached — 3 rounds — artifact: test/validate.py
  round 1: 12 new · 0 self-inflicted
  round 2:  5 new · 1 self-inflicted
  round 3:  1 new · 3 self-inflicted
```

Self-inflicted ≥ new and the axis is exhausted; new still ahead and continuing is the
operator's call, made with numbers rather than fatigue. Rounds are counted from the run
ledger's `touch:` pass numbers, never from memory. Every finding left open at the cap
leaves as a board row with its evidence, never as a shrug.

**The pipeline ran eleven stages over a typo because nothing measured the exemption.**
The boundary — a one-line fix, a mechanical rename — existed in prose and depended on an
agent remembering it. Stage 0 now runs a three-question triage with something behind each
question, and **proposes** the short path: stages 1–4 marked `⊘` with the triage answer
as the reason. Propose, never take: the answer goes in the brief and silence takes the
full flow, the same floor deploy authorization uses. The glyph is what makes it safe —
a skipped stage is printed on the rail *with its reason*, and a skip nobody can see is
indistinguishable from a stage never entered.

**`exposure.md`'s worked example disagreed with its own output, in both directions at
once.** It taught `31 releases since the last human confirmation` while the code printed
`releases carry one`, and it hardcoded `99` — a live count that drifts. The example now
carries no digits at all, and a guard computes the format's vocabulary **from the print
statement** and requires the doctrine to show it.

**Six new guards, each watched failing.** Two of them found their own author first: the
short-path check was scoped to a paragraph while the bullet it reads carries a fenced
block, so it stopped three lines short of the glyph and passed in silence — and its
replacement matched the fence's own backtick and accused the clean tree. A detector that
finds itself before it finds anything else is checking the wrong thing, twice in one
module.

### A run that says which pipeline it is on, and where in it

An audit of this pipeline asked four questions of it. The first was *does the agent
understand the plan it is executing?* — and the honest answer was that nothing in eleven
stages ever printed which pipeline, which module, or which iteration was running. The
run checklist existed and was marked *"copy it, tick it"*: an instruction with no gate
behind it, which is the same failure it was written to prevent, one level up.

**The run prints where it is, at two boundaries and only two** — task start and
iteration close ([`references/progress.md`](plugins/task-pipeline/skills/task-pipeline/references/progress.md)):

```
task-pipeline v1.34.0 · pipeline-audit · module P1 «the progress print» (1 of 4)
  0 ✓  1 ✓  2 ✓  3 ▶  4 ·  5 ·  6 ·  7 ·  8 ·  9 · 10 ·
  ███████░░░░░░░░░░░░░░░░░░░  gates 3/11 · now 3 Spec · manual
  board B-028 · carry-over 0 rows · exposure 99 never · unlooked 0
```

An iteration is already defined as *one item taken to its gate*, not one agent turn.
Printing per turn would put a bar above every tool call and teach the operator to skip
the block that matters.

**The rail is computed from the project's own `pipeline.json` and carries no stage count
of its own.** The eleven above are this plugin's *example* flow; a host replaces them. A
bar reading `gates 5/11` in a project with six stages is a summary confidently wrong
about the thing it summarises, printed in the one place a run is trusted at a glance.

**Every number on the block is borrowed, and the block computes nothing.** `board` comes
from the backlog, `carry-over` from the ledger, `exposure` from the verification file,
`unlooked` from the gate's own disclosure. If the block disagrees with a gate verdict,
the block is wrong — that direction, always, because the gate looked and the block
quoted. A progress line that computed its own counts would be the fourth copy of the
truth, and this repository already knows what happens to those.

**A glyph is read from the verdict its gate wrote, never from memory.** `✓` means the
gate passed, not that the stage was walked — a rail is a summary, and a summary is the
easiest artefact in a run to write from recollection. `⊘` may never be silent: a skipped
stage with no recorded reason is indistinguishable from a stage never entered, and the
two mean opposite things.

**`.task-pipeline/run.md` is finally written.** `loop-guard.md` has named it since the
day it shipped, calls its own churn detection *mechanical*, and reads `touch:` lines from
it — and **no run had ever created it**. The detector had no input; the guard sat on
rung 1 while every reader took it for rung 3. It is now seeded at stage 0 from
[`templates/run.md`](plugins/task-pipeline/skills/task-pipeline/templates/run.md), named
in that stage's gate, and serves two readers: the guard reads the touches, the progress
block reads the stage verdicts and counts the `iter:` lines. The counter is a `grep -c`,
not a number the agent is carrying — after a compaction the agent's count is gone and
the file's is not.

**Five new guards, each watched failing against a planted defect.** The header block's
field set compared **both ways** between its two copies; every glyph a rail prints
present in the legend; the computed-rail promise stated where a reader meets it; and the
ledger's line shapes compared declared-vs-shown **and** against the files that read them.
The first version of the fourth probe removed one of three `touch:` lines from the worked
log, left the shape shown, and read the guard's correct silence as a broken guard — R-001
again, and the reason it is a standing instruction.

## v1.33.0 — the number, the list, and the command that shows them with no task running

Three modules shipped as one, because they are one capability: the index, the list it
produces, and the command that prints them when nothing else is running.

**Exposure is a vector with its components named, never a probability.** The request that
started this asked for *"the probability of an error"*. It is not computable from these
inputs, and a number dressed as one is the class this repository has spent its history
removing — so the guard rejects a `%` on that line outright:

```
exposure: 99 unverified · never checked · 10 releases carry one
    REQ-001  references/setup.md — the entry audit: when it runs …   v1.10.0
    …
    and 91 more — the full list is `/task-pipeline checkup`
```

**`never checked`, not `0 days`.** When no row has ever been confirmed — this repo's
exact state — a zero would read as *checked today*, the precise inversion this pipeline
exists to prevent. The literal is required by its own guard.

**A single score was refused on purpose.** One number invites a threshold, and a
threshold here is a target on `never`, which `verification.md` says may never have one.
The components are one line; a reader can hold three.

**`/task-pipeline checkup` runs with no task in flight**, which is the whole point:
accumulated unconfirmed work is invisible precisely because nobody is running a pipeline,
so a check living only inside a run can never say *stop, fourteen things are
unconfirmed*. It reads four files this pipeline already keeps and writes nothing unless
asked — and then only board rows whose `Source` names the checkup, printed before they
are added.

**And `continuity.md` finally names the file it always demanded.** It has required each
iteration to re-measure the work-list since the beginning, and said *"next up is X"* is
a claim no gate reads. The board is that list; the claim now cites a `B-NNN`, which can
be checked, rather than a description, which cannot.

**Two defects in the new guard, both self-inflicted and both instructive.** Its needle
looked for *"never a percentage"* while the doctrine it guards says *"no percentage,
ever"* — guard and prose written an hour apart, already disagreeing. And the `%` check
searched for a literal that its own line necessarily contains, so it matched **itself**
and passed a planted percentage. A detector that matches itself first is checking the
wrong thing.

Guards: 185 → **188**, property checks 8.

## v1.32.0 — the column a machine may not fill

Stage 8 already performs the verification trio, reads the CI verdict and opens the
rendered page. All of it **per run**, none of it accumulating — so *"which features has
nobody confirmed since they shipped?"* had no artifact to be asked of.

`docs/superpowers/verification.md` is one row per shipped REQ, and its point is a single
column: **`Human` — a date, or the literal `never`.** Nothing else. *"soon"*, *"mostly"*
and *"looks fine"* are how a column stops being answerable, and this is the one thing in
the pipeline a machine may not write on your behalf.

**`never` is a fact, not a failure.** The count has no floor, no direction, and may
never be given a target — the moment `never` becomes something to avoid writing, the
column starts lying and the pipeline loses its only signal about the world outside its
own checks. One of the new checks is a **property check** proving that filling the
column does not fail the build: a gate that punishes an honest answer guarantees there
will not be one.

**It keys to the brief, not to the coverage table**, and that was a measurement rather
than a preference. Ten acceptance files here carry their first REQ-bearing table in
nearly as many shapes, because `acceptance.md` fixes it in prose — the same drift the
carry-over ledger reached with six header shapes. Eight of nine briefs carry
machine-readable `| REQ-NNN |` rows; the ninth was this programme's own brief, fixed the
day it was measured. That the coverage table has no template is a real finding with a
real cost, and it is on the board rather than fixed here.

Both directions, because they are different failures: a shipped REQ that entered no
ledger, and a ledger row about a requirement no brief carries.

**Seeded truthfully: 103 rows, every one `never`.** Thirty-one versions shipped, and not
one recorded instance of a person confirming a shipped requirement afterwards. That is
not a new problem — it is the first time it can be stated.

**Review round: N1's lesson carried forward by its wrong half.** The Human check
scanned *every* cell for a date or `never`, so a bare date sitting in the Note column
satisfied a row whose Human read *"soon"* — precisely the prose the guard exists to
reject. N1 concluded *"the header names the candidate columns and the match happens
inside them"*, not *"never look at columns"*; this file is templated and has exactly one
shape, so the column is located by name and read alone.

**A file that states one truth twice, and drifted for two modules.** `artifacts.md`
carries an ASCII layout tree *and* the tables that name the same files — and the tree
never gained `backlog.md` (shipped in v1.31.0) or `verification.md` (this release), both
named in tables a hundred lines above it. A reader found it; nothing compared them. The
tree is now computed against those tables.

The seeded ledger also truncated its `What` column at 72 characters, leaving unterminated
code spans, while the template it follows says *"copied from the brief, not re-worded"* —
sixty-seven of a hundred and three rows landing at exactly 72 is a script's fingerprint,
not an editor's. Reseeded in full: 26 to 246 characters, none at 72.

**The ledger recorded unbuilt features as shipped and verified.** The seed took every
REQ from every brief — including this programme's own, whose REQ-004/008/009/010 belong
to modules that do not exist yet, and whose N2 rows were stamped with N1's version. In
the file whose entire purpose is *what actually shipped*. Reseeded: **99 rows**, four
omitted as not yet built, each module stamped with its own release.

**And the count is printed.** It was computed and dropped on the floor for a release — a
measurement nobody surfaces is the same silence as no measurement:

```
verification: 99 shipped REQ · 99 never confirmed by a person  (disclosure — no floor, no target)
```

Ninety-nine shipped requirements, not one confirmed by a person. That is the answer to a
question this repository could not previously ask.

Guards: 175 → **185**, property checks 4 → 8.

## v1.31.0 — the board, and the pointer that was never the one dangling

The carry-over ledger has always offered `backlog` as a home for a deferred row — a
place the pipeline **named and did not own**. The obvious fix was to build that
backlog. Measuring first changed the target: across ten ledgers in this repository,
**not one row has ever used that value.** The dangling pointer was never `backlog`. It
was `open` — **sixteen rows across six ledgers** (later re-measured: **24 rows across eight**), deferred out loud and filed nowhere.

`docs/superpowers/backlog.md` is the board: one per project, **mutable** where the
ledger is append-only, because a queue is re-ranked and a history is not. Rows leave
only into a *Closed* list, with the commit.

**Priority is computed, never assigned:** `prio = sev × blast + age_bonus`, inputs in
the row and the formula in the doctrine, so a ranking can be **checked** rather than
trusted. Two consequences are the point rather than side effects: an old small thing
eventually outranks a new medium one, and a row's priority moves without anyone
touching it — which is what makes the re-derivation at the end of an iteration real
work instead of ceremony.

**Ten ledgers, six different column shapes.** `#` or `id`; the status column named
*Home*, *Where it lives now*, *Resolution*, *Status* or *State*. So the guard finds
columns **by name** — a positional read would have silently checked the wrong cell in
five files out of six, and passed.

Both directions, because they are different failures: a ledger row pointing at an id
nobody issued, and a board row traceable to nothing. Neither is visible from the other
side.

The seam was closed rather than deferred: all sixteen rows carry a board id, so the
floor is **zero** and the next unhomed row fails the build instead of joining a debt.
This repo's own board opens seeded from those ledgers, with several rows that were the
same finding written separately by different runs — collapsed into one each, which is the
job the board exists for. The count is deliberately not restated here: it moved twice
while this entry was being written, which is exactly why this repository deletes
restated numbers rather than chasing them.

**The review found the guard reading the wrong cell in half the corpus.** The status
column was taken by position — and five of ten ledgers here carry *two* status-ish
columns (`status`+`home`, `resolution`+`state`), so "take the last one" read a different
cell per file and passed genuinely open rows in silence. Three more rows carry more
cells than their header and were skipped outright.

The test is now **position-free**: a row is open if any of its cells says so, and homed
if a board id appears anywhere in it. Neither question asks which column it came from,
so neither can be defeated by a shape nobody anticipated. It immediately found **eight
more open rows** — the true count was 24, not 16, and my own measurement was a third
low. Three of the eight were the same *"evals never run"* finding written by three
different runs; the board collapses them into one, which is the job it exists for.

Two more from the same round: the new stage-0 bullet was spliced into the middle of the
word *"the"* and `npm test` did not see it, and `templates/backlog.md` — the file seeded
verbatim into every host project — shipped a worked example that **contradicted the
formula printed two lines below it**. The arithmetic is now a guard, over both boards.

**The class the board logs hit the board itself.** A blank line inside its table split
three rows off into prose — and row **B-004** on that same board reads *"a blank line
silently splits a markdown table, and the documentation gate does not catch it."* Second
instance of a class this repository already had written down, so it became a script
rather than a third ledger row, swept across the whole corpus. B-004 is closed by the
check it asked for.

**A promise is not a check.** Three doctrine passages described stage-10 resolution as
keyed on a ledger row homed `backlog`, and the seeded template said outright that *the
gate refuses it* — while the shipped guard only ever looked for `open`. A reader seeded
a scratch ledger with exactly that row and watched it pass. Both triggers are enforced
now, and the doctrine describes what runs.

The split-table guard, one round old, could not tell *"table split"* from *"table ends,
table begins"* — it never checked whether the line after the blank opens its own table,
which its own comment claimed it did. A **property check** now proves it stays quiet on
the valid pattern, because a checker with false positives is worse than none.

**A tightening that turned the guard off.** Fixing the false positive above, the
separators were hand-listed — and the list omitted the arrow this repo's own annotations
use (`open → B-001`), so **all twenty-four resolved rows became invisible** and the
check passed by seeing nothing at all rather than by finding everything homed. The one
negative test covering that path caught it, which is the entire argument for the suite
in a sentence. The separator is now *"not a word character"* and the predicate is proven
against eight concrete cases instead of one.

**The detector reversed three times, and the third answer was in between.** Positional
read the wrong cell wherever a ledger carried two status columns. Pure-text then broke in
both directions with one regex — too strict for a live row worded *"open as a printed
exclusion"*, too loose for a description reading *"Open-source …"*, because a hyphen is
punctuation exactly like the arrow. What ships reads the header for **candidate columns**
— all of them, never just the last — and matches a status on a word boundary **inside**
them. A description cannot masquerade as a status because it is never looked at.

Every reversal was found by a reader. None by a probe.

**Two surfaces did not know the board exists.** `cursor/rules/task-pipeline.mdc` and
the command restate stage 0 and stage 10 in detail, and neither mentioned it — the same
one-rule-in-one-file-of-nine class this repository has a guard for on the rotation axes
and none for a new mechanism. Both carry it now, the Cursor rule by restatement because
it is self-contained by contract.

**The class that ran through six rounds is closed by computation, not by a sixth fix.**
Every one of those rounds found the same shape: the doctrine promised a resolution
trigger the check did not enforce — `open` alone while the prose said `backlog`,
`backlog` added while `unresolved` was still only promised, *"two triggers"* written in
a file whose code checked three. `audit.md` says a class seen twice becomes a script, so
the enumeration is now **extracted from the regex** and required to appear wherever the
doctrine lists it, in both directions. A guard that loses its own source fails rather
than passing.

**And the seam's origin was the template nobody opened.**
`templates/carryover.md` — the first ledger every host project ever sees — showed a bare
`backlog` home as a *settled* outcome, with a worked example carrying no board id. Six
rounds went into the doctrine, the guard, the board and three consuming surfaces before
anyone read the file the value came from. It names three unsettled values now, its
example carries a real id, and the guard checks the template beside the live ledgers.

**The guard written to close a false-success class had the class.** It verified that a
trigger word appeared *somewhere on the page* rather than that it was presented as an
enabled trigger — so prose reading *"those are the only two triggers"* would pass on the
strength of the third word appearing in a later paragraph. Scoped to the enumerating
paragraph now, and what it still cannot decide is written into the code rather than
implied by its silence.

Guards: 156 → **175**, property checks 1 → 4.

## v1.30.0 — the cap that would have measured the wrong axis

The audit's last finding was that `references/learned.md` has no retirement rule while
`retro.md` caps its standing instructions at ten. Four measurements, each with a
differently-shaped command — the rotation axis shipped one release ago, turned on the
backlog that proposed it:

| The belief | The command | Result |
|---|---|---|
| rules accumulate | table rows per tag: 15 → 18 → 21 → 21 | **flat for four releases** |
| growth *is* rules | words per section, v1.23.0 → HEAD | **+223, every word in the binding map** |
| the long incidents duplicate the retro | each incident's distinctive tokens against the whole retro corpus | **zero hits** — they are other projects' events, held nowhere else here |

A cap of N would have squeezed the axis that had not moved in four releases. A word
budget would have cut the incidents, which are the only record of those events anywhere
in this repository. **The finding was right that something was missing and wrong about
what.**

**Why the retro is capped and this file is not**, now written down where the proposal
keeps arriving: a cap belongs to a file you must *finish reading*. The retro's standing
instructions are read in full at stage 0 — bounded by construction, or the last one is
never reached. `learned.md` is entered by citation from twenty-three surfaces and its
binding map is that entrance. **A file you enter through an index needs its index to be
right, not its length to be short.**

**Two triggers retire a rule, and neither is a count:** the conditions can no longer
occur in any project the skill runs on, or the rule is **subsumed** — a merge, where the
absorbing rule names the absorbed one and every binding-map row is repointed in the same
change. Explicitly *not* "it became a check": that trigger is right for a standing
instruction, whose job is to be read until the machine takes over, but here the rule is
the **reason** the check exists, and a check whose reason was deleted is the next thing
somebody removes as noise.

Numbers are never reused and never closed up, so a departure shows as a **gap**, and a
gap the `### Retired` log does not name now fails the build. The log exists while empty
and says so — an absent log and an empty one are indistinguishable from outside, and
only one of them means nothing has been retired.

And the file's **shape** is now printed beside the validator's verdict — rules,
incidents, incident words, binding rows — as a disclosure: computed, no floor, no
direction, **never a target**. Growth becomes visible without becoming a lever.

**The review found a guard that could not catch the thing it was built for.** Deleting
the **highest-numbered** rule shrinks `max()` with it, so no gap ever opens — reproduced
by deleting rule 21 and getting a clean pass. My own probe had planted in the middle of
the list, which is the shape the author imagines. The mark now comes from the file
(`Numbers issued so far: N`, the one number this file states about itself), and the log
match is anchored to each line's leading number, because a bare digit anywhere in the
body — *"subsumed by 9"* — masked a genuine deletion of rule 9.

The disclosure was also wrong before it was right: one write-up covers two rules
(*"4 and 5 · Probes"*), so it printed 18 where the file has 19 write-ups covering 20
rules. It now says **rules with an incident**, because a label that does not say what
it counts is a number nobody can check.

**Swept the same class one level out.** The cold-retirement guard's corpus was a
hand-written list of seven files. Made **discovered** instead — any shipped surface that
states the condition must state both units — and it immediately found **thirteen**,
including `README.md`, the Cursor rule, `gates.md` and `learned.md` itself. A narration
of the old wording is exempt by the repository's existing convention: a double-quoted
span is a citation, and rule 21's incident is left as it happened.

**The class turned out to be the module.** Three guards in this file held
hand-written corpora; all three had missed a shipped surface, and each miss was found
by a reader or by a sweep rather than by the guard. All three are now **discovered**:
the cold trigger (7 listed → 13 found), the disclosure verdicts (5 listed → README's
worked `GATE 10` block found), and the claim registry (widened in v1.29.0 after the
same shape). *Nobody notices a corpus that is too small, because everything inside it
passes.*

**A high-water mark the same change can lower is not one.** A reader found the residual
hole and named why a file-only validator cannot see it: the evidence is in the previous
commit. Deleting rule 21 *and* editing the mark to 20 makes both numbers agree and no
gap opens. The check now reads the mark at `HEAD` through git — and where git cannot
answer, it **prints** the skip as an `unlooked` disclosure rather than going quiet,
because a check that falls silent outside a checkout reads exactly like a check that
passed. That assertion is a property, not a rejection, so it lives outside the negative
suite: the suite requires each of its tests to watch a guard *reject* something, and it
reported the mismatch itself.

**A citation naming two guards was checked as zero.** The extractor matched a single
backtick span followed by `)*`, so invariant 43 — the one this release added, naming
two — contributed nothing to the checked set and sat silently exempt from the invariant
that every citation must resolve. Found by a reader, on the invariant whose subject is
exactly that. Every literal inside a `*(guard: …)*` parenthetical is now checked, and
one branch that had shipped unprobed (a rule numbered above the mark) now has its plant.

The two discovered corpora also collapsed into one `_discover_md(skip, predicate)` —
second occurrence of the walk, and this file's own rule promotes a class at the second,
not the third.

**A check that only worked in the window its own test used.** The cross-commit
comparison read the mark at `HEAD` — identical to the working tree on a *committed*
checkout, which is what CI runs. It fired only in the local pre-commit window, and the
self-test exercised exactly that window. A reader committed the coordinated edit and
watched it pass. The mark is now compared against **every value this file's history has
held**, and the test commits its plant.

Two more from the same round: emptying the rules table wholesale made the list falsy and
skipped the entire check (`rules 0`, PASS), and `docs/superpowers/plans/` was missing
from the frozen-record exclusions its two siblings carry.

**CI caught what the local gate could not see.** Renaming the skip's message left the
property check grepping for the old string — and that step lives only in the workflow,
because it asserts something *is printed* rather than watching a guard reject. The local
runner had no way to run it, so `npm run test:all` was green while CI failed on a string
this same change had renamed. `test/negatives.py` now runs property checks too: a step
that exists only in CI is a step the author's gate is blind to.

**Both directions, on the guard about both directions.** The check found gaps the log
did not name, and never the reverse: a number *listed as retired* whose row is still in
the table — the log naming the wrong rule, or a retired rule quietly back. A gap has one
side and so does a resurrection; only the second pass sees it. This is `learned.md`'s own
rule 2 applied to the guard that guards `learned.md`.

**And the number the exclusion moved.** Adding `docs/superpowers/plans/` to the frozen
records took the discovered corpus from fourteen to thirteen, and two documents kept the
old number — so the corpus's own size is now a claim-registry class, computed from the
walk. The registry's evaluation moved below the walks that feed it: declared early,
computed late.

The local runner also learned to treat property checks as their own category — selected
by `-k`, shown by `--list`, and reported under their own heading rather than as *"the
validator accepted a planted defect"*, which is false for a check that plants nothing.
Its verdict now names what ran: `PASS: all 0 guards` over an empty selection is the
refused measurement this repository has a rule about.

**A probe that could no longer fail for its own reason.** The anchor test planted a log
line whose *body* held the digit it was about — and the high-water mark lives in that
same section, so a bare-digit scan picked up `21`, tripped a different check, and the
test failed either way. It could not tell a working anchor from a regressed one, which a
reader demonstrated by reverting the anchor. The mark is now stripped before the log is
parsed (it was never a log entry), the plant uses a number that is not a live row, and
reverting the anchor makes the test pass again — which is what "this test measures that"
means.

Two more of the same family: the rule-row regex existed twice, byte-identical, one for
the registry and one for the disclosure — rule 8's class inside the file that enforces
it, now one pattern with two readers. And property checks got the floor the negative
suite has had for releases: rename the only one and the category empties in silence,
which is the failure property checks were added to close, one level up.

Guards: 144 → **156**, plus 1 property check now covered locally.

## v1.29.0 — a sixth axis, and three summaries that each read as complete

**Re-derivation** joins the rotation axes in `references/audit.md`: take a number the
audit already produced and produce it again with a command of a **different shape**,
then print both. Not a second opinion — a second route. Re-running the same command is
a spell-check of the first run; only a differently-shaped question can come back
disagreeing. The exit criterion is **the pair printed**, never "verified", never
"matches": a re-derivation reported as agreement is a claim about a measurement nobody
can see.

It earns its place from this repository's own record. Four applications, two of which
refuted something already written down as fact: the version invariant called *four-way*
over five surfaces (`CONTRIBUTING.md:74`), and a graph shrink read as legitimate
tightening at 864→839 and as erosion at 839→798 — **same procedure, opposite answers**,
which is the whole argument for the axis in one line.

**The enumeration had already drifted, and nothing could see it.** Measured before
writing a word of doctrine: `audit.md` defined five axes, the Cursor rule summarised
four, `README.md` three. Each reads as complete on its own, because a list of three
orthogonal things is a convincing list of three orthogonal things. The Cursor rule now
carries all six (it is self-contained by contract and cannot point anywhere); README
stops enumerating and names the file that defines them — deleting a restatement is how
every count this repository got wrong has been fixed.

A guard now derives the axis keys from `audit.md` **at check time** and requires any
paragraph naming three or more of them to name all of them. Its first run accused
`stages.md` of enumerating three axes whose three hits were 595 lines apart and meant
different things; scoped to the file, the predicate was measuring vocabulary rather
than enumeration. The unit is the paragraph, and the guard says so in its own comment.

**Found by the false positive:** `gates.md` was titled *the two axes* over a file with
Axis A, B and C, and four surfaces repeated the two. README's prose named two and never
mentioned degrees of freedom at all — the axis about how much latitude an instruction
leaves, which is the one that gets skipped. All five sites corrected, and the count is
now computed from the `## Axis` headings by a claim-registry class, alongside a second
class for the rotation axes. The two are separated by the qualifier, because *axes* is
polysemous in this corpus and a guard that conflates them reports drift that is not
there.

**Review round.** Four findings, none from the probes. The guard re-read thirty
surfaces already cached; the flattening idiom had been hand-rolled three times, each
commenting on the earlier ones, and is now `_flatten()`; the spec claimed a guard that
did not exist. And the Cursor rule's **own** Gates section still said *"two axes"* with
no Axis C — introduced by this PR, fifty lines below an edit it made. Nothing could see
it: the claim registry's corpus held neither the Cursor rule nor the command file.
Both are in it now, and the count moved 6 → 7 the moment they were.

A second round found the same I/O class at two more call sites. Re-deriving its size
with a differently-shaped command — an instrumented run rather than a grep of the
source — put it at **25 reads of `audit.md` and 668 `.md` opens per run**, against an
estimate of "3+". The two named sites are fixed; the rest is carry-over row 12 with the
number attached, because a class measured and then left unmentioned is the TODO this
repository refuses to keep.

A third round found the sibling of the idiom the second round found — the
paragraph-split, hand-rolled at four sites — now `_paragraphs()`, whose docstring says
what the unit costs. And it found that the new **rotation axes** claim class was
permanently dormant and had **never been watched failing**: dormant is green by design
here, which is exactly why a dormant class still needs its plant. It has one now.

Guards: 136 → **144**.

## v1.28.0

### Eight ways to say "I don't know", and no way to count them

This bundle has eight vocabularies for declining to claim — `partial`, `unknown`,
`cannot verify from diff`, `review`, `dormant`, `skip`, `recalled`, `ungated` — spread
across sixteen reference files. Only one of them, `unknown`, blocks anything. **None of
them appeared beside a verdict**, and `grep` for a counter returned zero.

So `PASS` read as *verified*. It never read as *"green, and here is what nobody claimed
and what nothing looked at"*, which is the only thing a gate can honestly mean.

**The obvious fix is a ratchet, and it is wrong.** A ratchet may only shrink. A count of
abstentions under that rule puts pressure on exactly one thing: **claiming more**. A run
that reaches `abstained: 0` is not more careful — it has stopped saying *I don't know*,
which is the cheapest way to make the number fall. Refusals and wrong answers are
communicating vessels; squeeze one column and it reappears in the other, silently, because
a wrong claim looks like a claim.

`gates.md` therefore gains a second kind of counted set — a **disclosure**. Printed beside
the verdict exactly like a ratchet, and carrying the opposite rule: **no floor, no
direction, and never a target.** A target on an abstention count is an instruction to guess.

Two of them, kept apart because they are different facts:

| | Counts | How to read it |
|---|---|---|
| `abstained` | claims the run **declined to make** — `partial`, `unknown`, `cannot verify from diff` | a **choice**. Rising can mean the work got harder or the run got honest |
| `unlooked` | checks that **did not look** — `dormant`, `skip` | a **state of the corpus**, not a decision; it falls as the project grows the inputs |

`recalled` and `ungated` are deliberately not counted: the first is a property of one claim
and already lives in the ledger, the second a property of the whole run and said once in
words. Collapsing all eight into one number would be the false precision this change exists
to avoid — a figure nobody can act on.

Both print beside every worked verdict in the doctrine, both are required by the stage-6 and
stage-10 gates, and a guard holds the four verdict formats together — one statement on four
surfaces is this repository's most recurrent defect.

**Where this came from.** The programme that produced it started from a review of the
hallucination-mitigation literature, whose one directly importable idea was that
*uncertain refusals* belong in the results table **next to** factual errors, because the two
trade off. Everything else in that literature the doctrine already had. This is the import.

## v1.27.0

### A retirement trigger whose counter only some work moves

A standing instruction retires when it has not fired **in the last five run stamps**. A run
stamp is written by a run *of this pipeline*. Those two facts are fine apart and defective
together: where a project ships some of its work another way, the counter stops while the
work does not, so "the last five stamps" spans an arbitrary amount of change.

Measured on this repository: **ten consecutive releases, `v1.16.0` through `v1.23.0`, carry
no stamp at all** — four of the last fourteen tags moved the counter. Across that stretch the
trigger was not strict and not lenient. It was **unreadable**, and a list capped at ten whose
retirement condition cannot be read fills up and stops being pruned. That is the whole failure
mode: not a wrong answer, an absent one.

**The condition now carries a second unit — sixty days — and it is not belt-and-braces.** The
stamp count is the better signal while the pipeline is in use; the calendar is the one that
still works when it is not, which is precisely the state in which a stale rule does the most
damage. Both units are stated on every surface that states the condition, and a guard holds
them together: correcting the rule where somebody was looking and leaving it everywhere else
is the class `v1.24.0` shipped a guard for.

Entry **rotation** — *entries older than five stamps move to the archive* — is a different
mechanism and is deliberately out of scope, said in the guard's own comment so the exclusion
is a decision rather than an oversight.

### The ten releases are recorded, not stamped

`docs/superpowers/retro.md` now carries the gap as a section, with the command that produces
it. **No stamps were written for those ten releases.** A stamp asserts that a run happened and
that its gates were walked; writing ten to make the table continuous would be the exact defect
this file exists to catch, committed in the file that catches it.

Two consequences are stated there rather than left to be rediscovered: the cold trigger was
unreadable across that stretch, and the lessons of those releases live in `CHANGELOG.md` and
nowhere the next run's stage 0 looks — which is why rules 17–21 of `learned.md` sat outside
the *Where these bind* map until `v1.23.1` found them.

**A correction to this program's own ledger, made at the moment of use.** Its first row said
*"seven releases (v1.17.0–v1.23.0)"*. Re-measured before being acted on: **ten**, reaching
back to `v1.16.0`. The original was a filtered subset that had lost its filter — `learned.md`
rule 16, in the ledger of the run that ships rule 16's neighbours.

## v1.26.0

### A green suite is not a rendered page

Stages 5–6 verified a web front end by **reading the diff**. Nothing in the flow ever
opened it. That is not a gap in the tests — a suite proves the code does what its
assertions say, and it cannot see a component that renders correctly and lands under a
fixed header, a request that 404s while every unit test mocks it, or a console error that
costs nothing at test time. Stage 8 had the same shape one level out: a health check
proves the server answered, and a `200` says nothing about a bundle that never loaded.

`audit.md` already names this seam — `L6→L7`, *is there an executed observable a user
reaches* — and no stage owned it. A grep over `stages.md` and `tdd.md` for *rendered*,
*browser*, *screenshot* returned nothing at all before this change.

**`chrome-devtools` is now a recommended companion**, wired where it pays:

- **stages 5–6** — load the surface, snapshot it, and read the console and the network log
  before calling it green;
- **stage 8** — open the deployed page rather than curling it.

**Absent, the run says so in those words.** *"Verified by reading the diff"* is a weaker
claim than *"the page rendered"*, and the close-out records it as the weaker one instead of
letting a passing suite stand in for a surface nobody looked at. It is never a gate.

**The boundary is load-bearing and is written down.** A CLI, a library or a backend
service is never offered a browser. Offering one to a project with no browser is the
fastest way to teach an agent that the recommendation is noise — the same reasoning the
false-positive budget applies to gates.

### The list that existed twice and was never compared

Adding the companion surfaced something older: `companion-skills.md` states the
optional-companion list **twice** — as a table a reader consults, and as the block the
agent prints before stage 0 — and nothing compared them. A companion in the table and
missing from the block is a recommendation the operator is never offered; the reverse is
an install line for something the table does not explain. **Both copies are used**, which
is what makes it `learned.md` rule 20 rather than a style preference.

`chrome-devtools` would have been the first to drift. There is now a guard, probed both
ways, and invariant 36.

**One thing this release did not need, against expectation.** The reconnaissance said the
skill's `description` had nine free characters of 1024 and that adding a companion would
force a displacement — a real cost, since the description is the only thing a router reads.
Checking the analogy first showed the premise was wrong: `graphify`, `wiki-update`,
`context7` and `agent-sync` are **not** in the description either. Only `super-ux` is, and
only because it is a conditional *requirement* that blocks a gate. A companion is declared
in `companion-skills.md` and the stage gates. No displacement, because the change never
belonged to that surface.

## v1.25.0

### One check over one number, made into a registry over the class

The "compute, never restate" guard has existed since v1.5.0 and covered exactly one
number: the count of negative self-tests, added because two living documents claimed 46
after the suite reached 50. It stayed one check while the same class went stale in five
more places, each fixed as an instance and none of them gating the shape:

- `README.md` and `SKILL.md` described `learned.md` as *"fifteen rules"* against a table
  of twenty-one;
- `evals/RESULTS.md` ratcheted zero dated runs directly above a dated run, and directly
  on top of `evals/run.py`, which computes one and had been printing it for five releases;
- `docs/DOCMAP.md` claimed two standing instructions against the retro's four;
- the version invariant was **named** *four-way* on four surfaces while `test/validate.py`
  enforced five;
- `SKILL-CARD.md` counted "the 26 files under `references/`" against a directory of 28.

`audit.md` says a class seen twice belongs in a script. Six instances later, the file that
enforces that rule had not applied it to itself.

**The check is now a registry.** One row per claim class, each naming the pattern that
recognises the claim in prose, the command that computes the truth, and the incident that
earned the row. Adding a class costs one line instead of one more bespoke block nobody
generalises.

Two limits are stated rather than implied, because both were learned the hard way this
release:

- **A quoted number is a citation, not a claim.** `evals/RESULTS.md` narrates its own
  stale `"Dated runs recorded 0"` while explaining the incident, and the first version of
  the registry rejected it. The exemption is a quoted span — deterministic, with no marker
  vocabulary to grow per incident, which is the same drift this release is about.
- **A count of an enumeration inside one sentence is not computable from outside it.**
  `CLAUDE.md` said *"the stage list lives on nine surfaces"* above a list of ten. There is
  no command that can check that, so it is **deleted** rather than gated, and the line now
  says why.

**Numbers are read as digits and as words.** The incident that named the second row was a
word — `README.md` said *"fifteen rules"*, not *"15 rules"* — so a digit-only registry could
not have caught the defect it is named after. Adding word forms immediately found **four
live claims** the patterns had been skipping in silence: *"the ten canons"*, on four
surfaces. All four are correct, and none of them was being checked.

That correction matters more than the fix, because the first draft of this entry claimed
every dormant class was dormant *because the number had been deleted*. For the canons class
that was simply untrue: it was dormant because the check could not see the form the claim
was written in. **A dormant state is a claim about the corpus, and it needs the same
evidence as any other** — this one was plausible, unverified, and wrong.

**Every class reports `ok` or `dormant` beside the verdict.** Four of six are dormant now,
and that is measured rather than assumed: v1.23.1 and v1.24.0 deleted those numbers rather
than correcting them, which git history confirms. A registry reporting green over classes
it never looked at would be precisely the false success it exists to catch. It is a ratchet
against re-introduction more than a finder of present drift, and the verdict line says so
every run.

One false positive was measured and removed before shipping: `CONTRIBUTING.md` narrates
that its invariant list *"was eight guards behind"*, which is a **lag**, not a count of the
suite. The pattern excludes it explicitly rather than tolerating a noisy check — a gate that
cries wolf is switched off by the third person who hits it.

## v1.24.0

### A rule that reached one file, and the guard shape that let it

`v1.23.0` added rule 21 — *a step that consumes what a later step produces is a deadlock*
— and reordered the retrospective's three acts to **stamp → prune → entry**. It changed
`references/retrospective.md`. It changed nothing else.

Every other surface still taught the deadlocked *prune first* — the list is the count,
and it was written down rather than tallied, because a tally of this fix would be the
defect the fix is about: `SKILL.md` twice (including
the stage-10 gate row), `references/acceptance.md` three times, `references/stages.md`
three times, `references/companion-skills.md`, `references/knowledge-sources.md`,
`templates/retro.md`, `templates/README.md`, `commands/task-pipeline.md`,
`cursor/rules/task-pipeline.mdc`, `docs/DOCMAP.md`, `README.md` and this repository's own
`CLAUDE.md`. **`SKILL.md` is what an agent loads first**, so the most-read surface of the
shipped skill instructed the exact failure its newest rule defines.

**Why every existing guard was green.** Rules 16–21 each have a bespoke check that names
its consumer files and asserts a needle is present. That answers *"did a consumer drop its
citation?"* — a real failure, and it catches it. It cannot answer *"does a consumer
contradict what it cites?"*, because a contradicting consumer **keeps** its citation: the
link resolves, the section exists, the needle is there. A pointer's validity says nothing
about whether the two texts agree.

**The new guard compares order, not presence** — and derives the expected order from
`retrospective.md`'s own heading **at check time**, so it cannot drift from the doctrine it
guards the way a hardcoded literal would.

Four deterministic shapes, each arrived at by probing rather than by trusting a green:

- an adjacent enumeration (`prune, stamp` / `prune → stamp`);
- the `first … then` construction, with an aside allowed between;
- a bare `… then …` sequence with no "first" at all (`prune before you add … then stamp`);
- an **ordered list** whose items open with the acts — which needs no connector word, and
  which the first two shapes both missed.

Each of the four was found by running the check and reading the result, not by writing it
and shipping. Two of them were blind spots in the guard's *own* first version, and one of
those was blind to the exact wording this release introduced.

**Measured before shipping** (rule 10). The obvious predicate — *both act words in one
paragraph* — returns 32 hits on this corpus, of which 22 are false, including
`retrospective.md`'s own correct prose. The shipped predicate returns 8, all true. A
paragraph narrating the old order as a defect is exempt through an explicit marker list;
`learned.md`'s rule-21 incident and `retrospective.md`'s own rationale both need it.

Swept in the same change, because the class is *a claim that stopped being true*:
`SKILL-CARD.md` still said the eval suite was **"Never executed"** and counted "the 26
files under `references/`" against a directory holding 28.

## v1.23.1

### Four documents that had gone false, and the config this repository never wrote

A review of the hallucination-mitigation literature against this skill produced an
uncomfortable result: the doctrine already covers almost every applicable mitigation the
field names — grounding, constrained generation, post-processing that blocks unproven
assertions, self-contradiction detection. What it does not cover is **this repository
applying that doctrine to itself.** Everything below is a class the skill documents,
found in the skill.

**Four surfaces were stating numbers that had stopped being true.**

- `README.md` and `SKILL.md` said `learned.md` carries *"fifteen rules"*. The table has
  twenty-one. Both now describe the file without counting it — the table is the count,
  the same fix `CLAUDE.md` already applies to the invariant list, and the reason is that
  a hand-written count goes stale on the next rule rather than on the next audit.
- `evals/RESULTS.md` opened with *"the suite is authored and has not been executed"* and
  ratcheted *"Dated runs recorded 0"* — directly above a dated run, and directly on top
  of `evals/run.py`, which computes `recorded runs: 1` and had been printing it for five
  releases. The document and the tool beneath it disagreed, and nothing compared them.
  The ratchet now carries what actually matters: one run, **self-observed**, and **zero
  blind** — because collapsing those into a single total is how a self-check gets quoted
  as a result.
- `docs/DOCMAP.md` claimed two standing instructions against the retro's four, and
  duplicated both eval numbers. Its ratchet table now names **homes and commands, never
  values**. A ratchet copied into a second document is two ratchets, and the copy nobody
  runs is the one people read.

**`learned.md`'s own routing table stopped at rule 16.** Rules 17–21 were in the rule
table, each guarded in its consumer files, and absent from *Where these bind in the
pipeline* — the section an agent reads to learn *when* a rule applies. The rule's own
failure mode, applied to the map of the rules. All twenty-one now name their stage, and
the two mis-aimed citations that first attempt introduced were caught by the citation
guard rather than by a reader, which is the guard doing exactly its job.

**This repository had no `pipeline.json`.** The project that ships the config contract
had never written its own, so `run.loop` was unrecorded, the mode defaulted to off, and
every loop it ran was authorised in a chat message. There is now a real one: this repo's
eleven stages with its real host commands, its release block, and the loop mode recorded
as a file rather than remembered — including the note that the mode collapses
discretionary check-ins only, and is never the authorization for the tag push.

**Not fixed here, and named rather than quietly carried:** rule 21 changed the retro's
order to *stamp first* in `references/retrospective.md` and in no other file. Eight
sibling surfaces — `SKILL.md` included, which is what an agent loads first — still teach
the deadlocked *prune first*. That is a gate contract, so it ships on its own branch with
a guard that compares the class rather than one literal.

## v1.23.0

### A step that consumes what a later step produces is a deadlock — `learned.md` rule 21

The retrospective stage said **prune first, then stamp**. One of the prune's three retirement
triggers is *it has not fired in the last five run stamps* — so the trigger read a counter the same
stage wrote afterwards. On any list it had never run on real data, and it stays unreadable for
exactly as long as nobody stamps.

Measured on a real project: last entry five days old; stamps per day 33, 20, 26, **3, 0** — the zero
on a day with 107 commits — and the list sitting at **10 of 10**. Every run arrived at a stage that
opened with a full list, an unusable trigger and a mandatory deletion. It was not skipped out of
laziness: its first step could not be performed, and the cheap step that would have made it
performable was queued behind it.

Two changes, and the second only works because of the first:

- **Stamp first, then prune, then write.** The stamp is one line and costs nothing; it is also the
  only thing that makes the cold trigger computable.
- **Each trigger is a command, not a judgement.** All three are now runnable — grep for the rule's
  words in anything that executes, resolve every path and tool it names, count its firings across
  the last five stamps. A retirement condition nobody can run is one nobody applies, which is how a
  list reaches ten and stops being read.

`test/validate.py` guards all three: the new ordering, the absence of the old "runs BEFORE" wording,
and the triggers being expressed as commands. Watched failing against two planted defects.

## v1.22.0

### When a thing exists twice, ask which one is used — `learned.md` rule 20

A service had **two Dockerfiles**. One was added at the repository root by a run that checked for a
Dockerfile by looking where it expected one; `docker/Dockerfile` had been there all along, and
`.github/workflows/ci.yml` says `file: docker/Dockerfile`. They disagreed about the port — 8080 at
the root, 8000 in `docker/` — and the disagreement surfaced two days later as a **deployed service
that answered nothing**, while `docker ps` said `Up` and `systemctl` said `active`. The built one
also ran as root and copied the whole context including `.git`; the hardened one was the one nobody
built.

Diffing the two files finds the difference and not the **direction**, and the direction is the whole
finding. Only the consumer says which one ships, and it is one grep.

Its second shape: **a rule written in two documents is two rules.** This skill's own autonomy sweep
lives in `grill.md` (what the grill ASKS) and `templates/brief.md` (what the brief RECORDS), and in
the two releases before this one a row was added to one and not the other — twice — each time caught
by a validator that knew to look at both.

- `references/learned.md` — rule 20 and incident 20.
- `references/audit.md` — "Two copies, and which one wins", including why the copy that ships is
  usually the one nobody hardened.
- `references/grill.md` + `templates/brief.md` — sweep row `0 Duplicates`: the consumer line, quoted.
- `test/validate.py` — a guard, watched failing against three planted defects, the third being the
  sweep row present in one file and not the other.

## v1.21.0

### An empty measurement is a refused measurement — `learned.md` rule 19

Rule 11 says a gate's exit code is part of its output. This is the other half, and in practice the
louder one: **a command that never ran exits `0` and prints nothing**, and satisfies a run that
checks neither.

Three sightings in one session, one shape. A `docker run` without `-i` does not attach stdin, so a
heredoc carrying `ALTER ROLE` stopped at the docker CLI — `psql` read an empty script, did nothing,
exited `0`, and the step printed "password set". A `grep` pattern written against the wrong output
format matched nothing, so three consecutive planted-defect runs printed empty strings that read as
passes. A migration step printed no lines, which looked like a step that had not run and was in fact
a step that had. Every time, the instrument failed and the failure was indistinguishable from
success, because both produce nothing.

- `references/learned.md` — rule 19 and incident 19.
- `references/audit.md` — "Silence is not a reading": non-empty, shaped as expected, and quote the
  output rather than the conclusion drawn from it.
- `references/review.md` — the same bar before a finding is closed.
- `test/validate.py` — a guard, watched failing against two planted defects, asserted on both the
  exit code and the presence of the expected line.

## v1.20.0

### State that accumulates locally is created from nothing everywhere else — `learned.md` rule 18

The retro says this class has recurred longer than any other: three sightings across forty entries
before 2026-08-07, and four more that day alone. Its worst instance: a CI job that started an empty
database, created the runtime role, and ran the suite — with nothing between those steps applying
the schema. **1039 failed, 1339 errors, 4704 × `UndefinedTable`**, every suite touching a table, for
as long as the repository had real tests. Invisible locally by construction: the compose database is
migrated once by hand and stays migrated, so every author has a schema and the runner has none.

Local state is *cumulative*; CI state is *constructed*. A green obtained on the cumulative one
carries an unstated premise, false in the only environment that matters.

- `references/learned.md` — rule 18 and incident 18.
- `references/tdd.md` — "The green from residue": run the suite once against a freshly created
  instance, and name it in the report. "Green" and "green against a database created ten seconds
  ago" are different claims; only the second predicts CI.
- `references/grill.md` + `templates/brief.md` — sweep row `0 Fixtures`: what persists between runs
  here, and the command that recreates it from nothing.
- `test/validate.py` — a guard, watched failing against two planted defects.

## v1.19.0

### The copy you are about to edit may not be the copy that ships — `learned.md` rule 17

A machine keeps a skill twice: the working copy it publishes from and the installed plugin it runs.
On 2026-08-07 the working copy was **two commits behind its own origin** — `v1.16.2` against
`v1.18.0` — and the newer commits carried rule 16 itself. The tree was clean and nothing had
diverged; the copy had simply never been pulled. An edit there would have landed on 1.16.2 and the
release would have **deleted rule 16 and two versions of work by fast-forward** — not as a conflict
git would show, but silently. The project's own instruction names that directory as the source, so
whoever did it would have been following the documentation.

The check is one command and it runs **before the first edit**:

```bash
git fetch -q && git rev-list --count HEAD..@{u}     # 0, or stop and pull
```

- `references/learned.md` — rule 17 and incident 17.
- `references/knowledge-sources.md` — a harvest section, because this is a property of the sources
  that reading them cannot reveal.
- `references/grill.md` + `templates/brief.md` — autonomy-sweep row `0 Source`, in both files: the
  grill asks it, the brief records it, and a topic in only one is a question with nowhere to land.
- `test/validate.py` — a guard in the shape of rule 16's, so dropping a citation fails the build
  rather than quietly ending the coverage. Both halves were watched failing against planted defects.

## v1.18.0 — 2026-08-06

### Added
- **`references/deploy-targets.md`** — stages 7 and 8 knew what a deploy must
  satisfy and never said what to run. This carries the runbook template, the
  per-platform verbs (Heroku, DO App Platform, droplet over SSH, CI-as-deploy,
  and the quick table for Fly/Vercel/Cloudflare), and the verification trio.

### Changed
- **Stage 7: a missing runbook is now the stage's first deliverable**, not a
  reason to improvise. A deploy performed from an agent's inference about the
  project is one nobody can repeat or roll back, and the operator is already
  standing at that manual gate — the questions cost two minutes there and cannot
  be reconstructed during an incident.
- **Stage 8 names all three verifications, and says to check the deploy job**,
  not only the build. A green build beside a skipped or failed deploy is the
  commonest way a run reports success while nothing shipped — previously the
  stage said "confirm clean boot" and left the shape of the confirmation open.

### Notes
- Ported from a standalone `deploy` skill that lived only in a Cursor skills
  directory. The pipeline already owned the gates; what it lacked was the
  concrete verbs behind them, so the skill folded in rather than shipping beside.

## v1.17.0 — 2026-08-06

**A carried-in claim is a recollection — `learned.md` rule 16, and the four places
it binds.**

A long autonomous run advanced one roadmap row per iteration and was correct every
time: gates green, defects planted and watched to fail, docs closed in the same
change. What was wrong was the sentence between the iterations — *"the remaining
rows are these"* — taken from a list that had reached the context through a
compaction, had once been a filtered subset, and had lost its provenance on the
way. Eleven iterations later one command over the register printed **36 open rows
out of 99**. Nothing had failed, because nothing compares a run's belief about the
work-list against the register: the claim only ever existed in prose.

The same class had already bitten that project twice from the other side, and its
own roadmap names the property — seven rows reading `blocked` on producers the
dependency board recorded as delivered, *"no gate can catch it because it breaks
nothing, it only removes work from consideration"*. **Stale state does not throw.**
It narrows what gets considered, and every downstream gate then passes honestly on
the smaller world.

Rule 8 was the neighbour and not the same rule: it governs a number *inside a
document*, checked when that document is. Rule 16 governs a fact that crossed a
**session boundary** and is being reported as current — where there is no document
to check, only a memory that reads like one.

What changed:

- **`references/learned.md`** — rule 16 with its incident, and two binding rows:
  stage 0 harvest, and stage 10 plus every loop iteration.
- **`references/knowledge-sources.md`** — a new source (the task register, read for
  its *state*, with a command) and a new section, *Carried-in claims — measured or
  recalled*. Every inherited claim starts `recalled`; before it is acted on **or
  reported to the operator** it is re-derived and marked `measured`, or it is not
  stated. Three claims go stale most reliably and all three are cheap: the
  work-list, `green`, and a blocker or premise.
- **`references/continuity.md`** — in loop mode the harvest's documents may be
  carried between iterations; the work-list line may not, because the previous
  iteration is what invalidated it. And *"next up is X"* in a closing report is a
  claim about the board — the one sentence in the cycle no gate reads.
- **`references/audit.md`** — a third exit criterion at stage 10: the work-list is
  re-measured and **printed beside the count the run opened with**. A pair of
  numbers that has to agree cannot be filled in without looking, which is what
  keeps the measurement load-bearing instead of ceremonial.
- **`references/grill.md`** + **`templates/brief.md`** — one autonomy-sweep row:
  which register holds task state, and the command that reads it. Settled once; a
  project without one records it empty and the rule costs nothing.
- **Guard + negative self-test** — the rule's own failure mode applied to itself:
  doctrine carried in one file reads like doctrine in force. The validator names
  each consumer, so a file that drops its citation fails rather than silently
  ending the coverage. Guard count 119 → 120.


## v1.16.2 — 2026-08-06

### Added — a CI run is checked by reading it, not by assuming it

The bundle offered a place (`conventions.md`: *"CI: the workflow run."*) and a claim
(`release.verify`: *"CI green on the tagged commit"*) with no method between them.
Both are satisfiable by believing them, which is the class `gates.md` named in
v1.14.0: **an actor's own reply is not evidence about the world**, and the test —
*what does it print when it did not look?*

The occasion was v1.15.0's own release. `validate` was `completed/failure` on a push
to `main` and on the release tag. The failure was **correct**: the repository's own
*Every v\* tag must be contained in main* guard, firing on a tag that was not yet an
ancestor — precisely the defect v1.6.1 built it for. The guard worked, and **nothing
obliged anyone to read it**. A guard nobody reads is a fail-open hook with extra
steps; it surfaced only because the run happened to poll the API.

- **`conventions.md` gains *The CI verdict***: the commands (`gh run list … --json
  databaseId,name,status,conclusion,headSha`, then `gh run view … --log-failed`), an
  **unauthenticated fallback** on the `check-runs` API, and **three states** —
  concluded, in progress (*"it was still running when I looked"* is a report, not a
  verdict), and **no run found**, said out loud, because a project without CI is a
  legitimate state and not a green one.
- **Read the log, not just the verdict.** A conclusion says *that* it failed; only the
  log said *what* — the guard's name, the orphan tag and the one-line fix. A bare "CI
  failed" hands the next reader a search the log had already finished.
- **Two paths because one credential died.** `gh`'s token expired mid-run that night,
  and `gh auth status` reported it invalid from a **cached** verdict while `gh api
  user` succeeded. The doctrine names the live call, never the status command.
- **Bound at stages 7, 8 and 9** — every stage of this flow that pushes. The incident
  hit at the merge and again at the docs push; binding stage 8 alone would have caught
  neither. The gates cite `conventions.md`; a guard rejects a second copy of the
  commands.
- **It reports, it does not block** — the shape stage 8 already used for deploy logs.
  Blocking would make a project *without* CI cheaper to ship from than one with it.

### Fixed — the negatives floor may no longer lag its own workflow

`MIN_EXPECTED` is a number in a living document, so rule 8 binds it: it must **equal**
the workflow's count, not merely sit below it. Its own comment records the first lag
(20 while the workflow carried 34); v1.15.0 was the second — four canon self-tests
landed and the floor stayed at 104 while the file carried 108. A floor below the count
cannot notice losing the difference, which is the entire job. Now guarded, and the
guard was watched rejecting a lowered floor.


## v1.16.1 — 2026-08-06

### Fixed — frontmatter that a regex called valid and a YAML parser silently dropped

`evidence-docs`'s description contained *"read as true: a decision record"*. A
colon-space inside a plain YAML scalar makes the value a nested mapping, so the official
plugin validator reported the skill **loads with empty metadata — every frontmatter field
silently dropped**, which for a skill means it never triggers. v1.16.0 published in that
state.

The guard that was supposed to catch it checked the frontmatter with a regular
expression and passed: a check proving less than it claims, shipped in the release that
publishes canon 6. It now rejects a plain scalar carrying a colon-space, across **every**
`SKILL.md` in the plugin rather than only the new one — the class, not the instance.
Guards 112 → 113.

## v1.16.0 — 2026-08-06

### Added — `evidence-docs`: a second skill in this plugin, and the router row it fills

The canons landed in v1.15.0 with no way to reach them except through the pipeline. The
global router already reserved a name for the question *"what is this proved by?"* —
`evidence-docs` — and nothing resolved it. A routed name that resolves to nothing is the
shape `learned.md` rule 14 forbids, in the routing table itself.

`skills/evidence-docs/SKILL.md` is a **navigator, not a second copy**: the ten canons as
a one-line index, a pointer to their one home in `documentation.md` → *The canons*, and a
table of where to go next — set docs up from nothing, record a decision, avoid orphaning
docs on a change, build a check that cannot lie, trust a mechanism that reports success,
audit docs a project already has, seed a gate. It states its own boundary ("it will be
read as true"), what is explicitly out (drafts, chat, commit messages, code comments) and
its refusal phrase.

Shipping it as a second skill **in the same plugin** rather than a separate repository is
what keeps SSOT: one set of files, one release, and no copy to drift. `super-ux` already
ships six skills from one plugin, so the shape is the family's own.

### Guards — 108 → 112

The index is held to the doctrine's own canon list, the pointer to the one home is
required, the frontmatter is checked against the Agent Skills spec, and every relative
link is resolved **from the navigator's own directory** — it sits one level over from
everything it names, which is canon 4 enforced in the file that publishes canon 4.

## v1.15.0 — 2026-08-06

### Added — the ten canons: what makes a document evidence

The doctrine carried the mechanisms and never stated the standard they serve.
`references/documentation.md` now opens with ten laws — a claim carries its address,
numbers are computed rather than restated, one home per fact, a reference resolves from
where the document is *read*, green nobody watched turn red is not evidence, a check
proves its scope and nothing beyond it, silence is not a pass, an estimate is never
announced as a measurement, what was not checked is printed beside what was, and the
document ships in the change that made it true.

Each canon **names where it is enforced** instead of restating the mechanism, and the
boundary against `learned.md` is written down: the canons are epistemic (what makes a
claim documentation), `learned.md` is operational (what to do at a trigger). Two
undifferentiated rule lists would be the duplication canon 3 forbids.

Guarded four ways: the list exists, all ten laws are present, every canon names an
enforcement, and the boundary is stated. The enforcement check counts **per canon**
rather than in total — a total threshold only fires once most of them are gone, which
is a check proving less than it claims, canon 6 applied to itself.

**Found while writing them, by this repository's own guard:** canon 9 cited
`audit.md → Ratchets`, a section that lives in `gates.md`. The file resolved and the
section did not — the shape a link checker cannot catch and a reader believes.

### Added — a build date is the graph's reply about itself, not a measurement of it

Stage 0 reads the code graph before it reads anything else, and until now it recorded
that graph's freshness as `built YYYY-MM-DD`. That is true, self-reported, and silent
about the only thing the harvest needs to know: whether the graph describes the tree
this run is about to change. Twelve commits later the row still reads `built
2026-08-05` — and still reads *fresh*, because a date with nothing subtracted from it
is a fact with no scale. It is the class `references/gates.md` named one release ago:
an actor's own reply, standing in for evidence about the world.

The occasion was this repository's own. `docs/superpowers/specs/` holds a brief, a
carry-over ledger and an acceptance document for v1.11.0, v1.12.0 and v1.13.0 — and
none for v1.14.0 or v1.14.1. Those two releases never opened stage 9, so nothing
refreshed the graph, and the next harvest would have read a two-release-old index
behind a date that looked current.

- **`references/knowledge-graph.md` gains *Measure the lag***: three commands
  (`git rev-parse --verify`, `git rev-list --count`, `git log -1 --format=%ct`) so
  the number comes from git rather than from judgement, and **three states** —
  `built_at_commit` exact, file `mtime` approximate, and `unresolvable` — because
  `graph.json` carries the commit stamp **only when the caller passed it** and
  `graphify update` from the CLI does not. With one state, "could not measure" would
  print like "fresh", which is the failure the section cites `gates.md` for. Zero is
  stated out loud for the same reason.
- **No threshold, deliberately.** `continuity.md` refused a context-budget number on
  the same grounds: an unmeasurable threshold becomes unconditional doctrine, not
  config. One commit that moved the function this task is about outweighs fifty that
  touched a README, so anything but `current` carries `⚠ not trusted for reach until
  refreshed` — a marker, not a block. The graph is recommended everywhere else in this
  bundle; a blocking staleness check would make *no graph* cheaper than a week-old one.
- **The cadence is untouched.** Stage 9 already required the refresh unconditionally,
  and an `always | major | manual` mode was rejected rather than deferred: `major`
  schedules exactly the state the doctrine warns about — a graph confidently wrong
  between releases, read first by the next run.

### Added — hygiene check 7: a blank line inside a table

A GFM table ends at the first blank line, so a blank line left mid-table silently
demotes every row below it to pipe-delimited prose. The file stays well-formed, every
row is still present, and a diff showing only added lines shows nothing wrong. It
happened **twice inside this run** — a carry-over ledger and the brief's decision
table — which is `audit.md`'s threshold for a mechanism rather than a third ledger
row. On its first armed pass the check found **three more** in the carry-over ledgers
of v1.12.0 and v1.13.0, which had been rendering broken since the day they were
written. All three are fixed rather than baselined behind a floor.

The check shipped with `HYGIENE_FLOOR_7` undeclared, so `judge()` compared against an
empty string and printed `ok: check 7 … 3 (floor )` over three real hits — the gate
reporting a pass it never computed, on the release about exactly that. An undeclared
floor is now a failure, not a zero, and the reason is written beside it.

### Guards — 95 → 104, by extending a sibling rather than copying it

`test/validate.py` already enforced that the code-graph doctrine be named in **both**
halves of stage 9 — the config gate the orchestrator verifies and the section an agent
reads — because a file that "reads as law while the run never does it" is an inert
gate. Standing instruction R-003 requires running a fixed defect's definition against
its siblings, and stage 0 is the sibling: same doctrine file, one duty reading the
graph where the other refreshes it. So the existing guard was **extended**, not
duplicated.

At stage 0 the word *graph* is not the test — it was already there. The guard requires
the **measured lag**, and three more checks keep the cited section honest: the commands
must survive, all three states must survive, and `templates/brief.md` may not ship the
superseded bare-date row to every project scaffolded from it.

The repository's own drift guard caught the release mid-flight **three times**:
`SKILL-CARD.md` and `evals/RESULTS.md` said *95*, then *100*, then *102*. Its message
has always offered two fixes — *derive the number or delete it* — and three
hand-corrections in one run is the answer to which one was right. **The prose no
longer states a count at all**; it names the command that prints one. The guard's own
negative self-test was rewritten in the same move: its plant used to edit the
restated number in place, so it broke the moment the number went away — a test
coupled to the defect it was written against rather than to the rule. It now
*introduces* a count into a document that has none, which is what the guard actually
forbids.

### Fixed — one marker, one spelling

The distrust marker this release introduces was written **four different ways inside
the release that introduced it**: the doctrine's own three-state table omitted it
entirely, its `unresolvable` row invented *"treat as stale until refreshed"*, and the
Cursor rule and the config both dropped the sigil. Review caught the first; standing
instruction R-003 — run a fixed defect's definition against its siblings — found the
other three. `audit.md` says a class seen twice becomes a mechanism rather than a
third ledger row, so a guard now requires the canonical string and rejects the second
spelling. Greppability is the marker's only property: a ledger row is prose, and the
marker is the one string a later reader can search for.

That guard shipped green for the wrong reason and was caught by probing it rather
than by reading it. It compared **per line**, and this doctrine wraps at ~80 columns —
so in `README.md` and `stages.md`, where the marker is split across two lines, it
matched nothing and reported a pass. It now normalises whitespace before counting.
Two releases running, the defect found inside the release was an instance of the
class the release was about.

## v1.14.1 — 2026-08-05

### Fixed — a guard below the verdict block is dead code shaped like a guard

The fourteen guards v1.14.0 added were first appended to the *end* of
`test/validate.py`, below `if errors: … sys.exit(1)`. On a clean run they executed
after `PASS` was printed; on a corrupted one `sys.exit()` fired first and they never
executed at all. Every one was green for the single reason that cannot be argued
with: it never ran. The negatives runner caught it because it requires positive
evidence (`OK:` in stdout) rather than a non-zero exit — this release's own subject,
committed by the release that names it.

A guard now reads the validator's own source and rejects any `fail(` after the
verdict. It shipped with the same defect it checks for — `find()` matched the literal
inside the guard's own body — and its negative self-test caught that within one run;
`rfind`, with the reason written beside it. Guards 94 → 95.

## v1.14.0 — 2026-08-05

### Added — false success: the failure mode that removes the reason to look

Every incident this repository has recorded of a mechanism reporting a win it never
checked was fixed as its own instance, because the class had no name to be swept by:
the hook that fails open (any exit code but `2` is non-blocking, so a **crashed**
guard *allows* the action), the cancel that accepted an id that was never scheduled
and returned success, the counter that asserted the new number was present instead of
the old one being gone — green for three releases while four surfaces printed the old
one — and R-002's batch of edits reporting done while one edit never applied.

- **`references/gates.md` gains the class**: the law (*an actor's own reply is not
  evidence about the world*), the five known shapes, the test that separates a checked
  pass from a silent one — *what does it print when it did not look?* — and two rules:
  verify by re-reading rather than by the reply, and assert the **absence of the old**
  rather than the presence of the new.
- **`references/audit.md` gains a fifth axis.** The four existing axes read for
  wrongness, which is exactly what a false success is not. The new axis asks where a
  mechanism can report a win it never checked.
- **The other files cite the class, never restate it.** `continuity.md`'s cancel rule
  became one named instance instead of a second definition.

### Added — effect verification: the diff cannot show what the task did

`v1.12.0` added a hygiene gate over what a task **wrote**. It is blind to what a task
**did** — a file moved, a job cancelled, a service restarted, a record migrated — and
the implementer's report is not evidence about any of it.

- **`references/build.md`**: the implementer contract now requires a `verified-by:`
  line for every step whose effect lives outside its own diff, carrying the command
  that *confirmed* the state rather than the one that caused it. The hygiene-gate
  section names its own blind side and tells the controller to read those lines back.
- **`references/review.md`**: a new rubric item — **Effect verification** — rated
  **Important**, not Minor. A finding that never blocks is a finding the fix loop
  never sees.

### Guards — 80 → 94

Fourteen new checks, each with a negative self-test whose plant asserts it landed
before the edit. Two invariants added to `CONTRIBUTING.md`, both citing a literal the
validator actually prints. The negatives floor moved 80 → 94.

**One defect found by this run's own discipline:** the first draft of these guards was
appended *below* the validator's verdict block, so on a clean run they executed after
`PASS` was printed and on a corrupted one they never executed at all — fourteen guards
that could not fail. The negatives runner caught it because it requires positive
evidence (`OK:` in stdout), not merely a non-zero exit. A runner that accepted silence
would have shipped the exact defect this release is about.

## v1.13.0 — 2026-08-05

### Added — the read-back: four rules that existed and were never handed over

Stages 3 and 4 produced documents stating things nobody verified: that a named
check exists, that the spec agrees with decisions already made, that the
self-review happened at all, and that the change still costs what it was worth.

Five defects, and **four of them are one shape.** The rule already lived in this
bundle, in a stage that never handed it to the stage which had to obey it. The
evidence-for-checks rule sits at stages 6 and 10; the rejected-alternatives rule
sits at stage 2; `learned.md` rule 14 has sat at stage 9 since v1.4.0. Stage 3
names checks, contradicts decisions and writes DoDs — and read none of them back.

So the fix is one mechanism applied four times. `spec.md`'s self-review now asks
whether every check it names is real, reads back the brief's `Decisions locked`
table **and** the alternatives stage 2 rejected, and prints the cost.
`planning.md` asks whether every command, path and file a DoD names resolves.
`learned.md`'s stage map binds rule 14 at 3 and 4, not only at 9.

**The fifth is a genuine absence, and it prints rather than decides.** Nothing
anywhere asked whether a change had outgrown its worth. The new checkpoint counts
surfaces, guards and REQ rows now versus at stage 2 and prints all three — the
stage-3 gate is the operator's, and an agent that narrows the task on its own
judgement breaks *never narrow the task silently*.

**Both self-reviews now leave a committed trace.** A `## Self-review` section,
identical in shape across the two files, every line a **computed number rather
than a tick** — because a number nobody computed is visible as such and a
checkbox never is. `planning.md` already demanded the REQ set difference be
*printed*; this extends that principle to the rest of the checklist.

Three guards prove the files carry the items, with four probes. What they cannot
prove is that a run in someone else's repository performed a self-review — and
that boundary is stated in the spec, in the guard's own comment and here, because
a guard claiming otherwise would be the exact defect this release fixes.

Negative self-tests: 76 → 80.

## v1.12.0 — 2026-08-05

### Added — a gate for the defects an agent leaves behind

Every other check in this repository asks whether the work is *right*. None of
them asked whether the text is *intact* — whether a merge was left half-resolved,
a stub outlived its task, a generation stopped mid-fence, a file was "shortened"
while being rewritten, a retried edit duplicated a block instead of replacing it,
or a section was opened and abandoned. That class has an author, and the author is
an agent.

`templates/hygiene.sh` is the answer: a seeded, executable gate, sibling of
`docgate.sh`, carrying the same contracts — a `SCOPE:` header that names its own
false-positive surfaces, a VERDICT block that must be last, portability to macOS
bash 3.2, progressive arming, and a final line of computed numbers. It runs in two
modes: the run's diff at **zero tolerance**, and the whole tree behind per-check
**ratchet floors**, so an existing repository can adopt it without starting red
while nothing new is forgiven.

**It never edits.** None of the six defects is safely machine-fixable — deleting a
"duplicated block" sometimes deletes a legitimate repetition, and deleting a `TODO`
erases a reminder instead of discharging it. `references/build.md` makes fixing the
agent's obligation, at the point it is cheapest: after each task reports `DONE`,
before the reviewer sees it. Found one task later, a defect costs a re-dispatch;
found eight tasks later it is fixed by an agent that no longer remembers the code.

**Two of the six definitions were wrong until they were measured**, which is the
point of the rule that says measure a detector before shipping it. Matching the
word `TODO` anywhere found 33 hits here, 28 of them ordinary English — this is a
repository whose own doctrine is *"a ratchet, never a TODO"*. Anchored as a
line-leading marker: 0. Flagging a heading followed by any heading found 62
legitimate nestings; restricted to same-or-higher level it found 4, and the
detector still had a bug — fenced lines were skipped entirely, so a section whose
body is one code block looked empty. Counting fenced content as body: 2, both real.
Check 4 then repeated check 2's mistake in its sibling and was caught the same way.

Those last 2 were fixed rather than absorbed into a floor, so all six ship at 0.
One of them was a shape mistake in the retro template every project copies: a
one-line retirement record written as a heading, when a heading promises a section.

### Fixed — a guard that had been decorative since it shipped

Writing the first probe for the VERDICT-last contract revealed that the guard split
each gate script on the *word* `VERDICT`, which also appears in the header sentence
forbidding anything after it. Its "tail after the verdict" was therefore most of the
script, exit lines included, and it passed on anything. It now splits on the
`# ---------- VERDICT` marker and requires that marker to exist. A green from a
check nobody has watched fail is not evidence; this one was green for nine releases.

The template contract guards now iterate a `GATE_SCRIPTS` list instead of naming one
file, so a third gate costs one line rather than a copied block that drifts.

Negative self-tests: 68 → 75.

## v1.11.0 — 2026-08-04

### Added — run continuity: the pacing rules the operator was repeating by hand

Two rules that had to be said out loud at the start of every run. One of them was
already written down, which is the interesting half.

**The loop mode is now config, not a request.** `references/build.md` has carried
*"Continuous execution: don't check in between tasks"* since early on, and it did
not work — for two compounding reasons. It lived inside stage 5, so an agent
running any other stage never saw it; and on a harness where a turn ends, prose
cannot carry a run across the boundary at all. Only a scheduled re-invocation
can. So the decision moved to `pipeline.json` → `run.loop`, read at preflight in
the same block as the model: recorded means armed and never re-asked, absent means
**off**. `build.md`'s rule keeps its full force and gains one sentence naming its
scope, because the two govern different things and a reader was going to take one
for the other.

**The context rule fires on evidence or not at all.** The opposite failure was
live: runs announcing that context was nearly exhausted against a mostly-empty
window, because an estimate from transcript length was being presented as a
measurement. Nothing returns the remaining percentage, so the rule now admits
exactly two signals — the harness saying so, or the operator saying so — and
forbids the announcement without one. When it does fire: finish the item in
flight, start no new one, make the ledgers true, continue. Not stop.

There is deliberately **no config field** for the context half. The one number
anyone would put in it is the one that can never be honoured, and the schema's own
`description` says so — a blank space in a contract gets filled back in by the
next contributor as an oversight.

Both halves live in one new file, `references/continuity.md`, because they are one
mechanism: the loop is what makes the context rule necessary. Without a loop a run
stops at the turn boundary anyway; with one, it will start an item it cannot
finish.

### Fixed — three templates whose links were broken everywhere they are read

`templates/adr.md`, `carryover.md` and `routing-rule.md` carried relative links
that resolved from `templates/` — where the files are stored — and from nowhere
they are ever actually seeded. `carryover.md` had shipped one since v1.1.0 and the
link checker was green the whole time, because it resolves from the file's home.
No run had seeded the template verbatim, so nobody hit it until one did.

The rule is now the one the Cursor rule already follows: a document that travels
is self-contained, and names files in code spans rather than linking to them.

### Guards — 63 → 68

`run.loop.mode` must be set explicitly in the shipped example; five surfaces must
name `continuity.md`; the two load-bearing clauses in `continuity.md` must survive
an edit (matched after whitespace normalisation, since both wrap at 80 columns and
a line-oriented search would reject correct prose); and no seeded template may
carry a relative link. Four invariants added to `CONTRIBUTING.md`, each citing the
guard that enforces it.

`CLAUDE.md`'s claim of *sixteen* invariants — the list held twenty-four — was
deleted rather than corrected. A hand-written count drifts; that is what the rule
about computing numbers is for, and this file was breaking it.

## v1.10.3 — 2026-08-03

### Fixed — the cause behind five audits, rather than a sixth symptom

Five audit passes produced roughly thirty findings. Grouped by shape, **nine of them
were one missing row**: this repository ships a propagation matrix to every project it
touches and its own had no row for *adding a document*.

`adoption.md`, `setup.md`, `portability.md` and `learned.md` never reached the README
map · the manifest covered 14 of 26 references · the Cursor rule ran two releases
stale · `CONTRIBUTING.md` ran eight guards behind · `agent-sync` was doctrine in four
files and absent from the companion matrix · `templates/README.md` went stale. One
cause, nine symptoms, five audits — and **every check was green throughout**, because
a check can only walk the list it was given.

**The meta-row.** The most frequent change in any documented project is adding a
document, and it is the row nobody writes — so the matrix ends up unable to catch the
class it will meet most often. It is now:

- **step 0** of the matrix-building procedure in `references/documentation.md`, with
  the measurement attached;
- a row in this repository's own `docs/DOCMAP.md`, first;
- a row in the seeded `templates/docmap.md`, guarded — a seeded matrix without it
  fails the build;
- pass 4 of the entry audit in `references/setup.md`;
- a named step before the tag in `CONTRIBUTING.md` → *Releasing*, where the one cell
  that is `review` — the Cursor rule — is called out, because no check can decide
  whether a change alters how an agent behaves in a **foreign** project. That cell was
  skipped twice, and the rule shipped two versions stale.

### The two causes no row can fix, stated rather than left implied

**Guards are written after a finding.** The doctrine's own rule — a class seen twice
becomes a script — is by construction one instance late, and twice a fix was scoped to
its instance rather than its class.

**Author and reviewer are the same person**, which `SKILL-CARD.md` already discloses.
Five audits are what a review would have been.

## v1.10.2 — 2026-08-03

### Fixed — the list of invariants was eight guards behind, and now checks itself

A fifth audit pass, on two axes never used before: **the consumer's view** (unpack the
published package and run its installer in an isolated HOME — clean install works, the
refuse-on-plugin path fires, all 58 files present) and **one class swept end to end**:
every claim of enforcement against the guard that supposedly makes it true.

The doc map's six *Checked by* cells all resolved. `CONTRIBUTING.md` did not.
It states plainly that its invariants are *"what the validator enforces"*, and it had
sixteen while the validator enforced eight more concepts it had never heard of —
adoption, the exclusion clause, the opt-out, the input map, portability, the routing
template, the README-reach rule and the seeded-template Contents rule.

**The previous round fixed this class in one instance and not as a class.** The reach
guard shipped last release covers *references → README and manifest*; nothing covered
*guard → CONTRIBUTING*. `references/learned.md` rule 6 — sweep the class, not the
finding — applied to the sweep itself.

So the list is now **self-verifying**: invariants 17–24 name the new guards, and every
invariant that cites a guard cites a **literal this validator actually prints**. A
claim of enforcement is checked like any other claim. One discovered constraint is
stated with it: a cited literal must lie inside a *single* string in `test/validate.py`,
because the check reads that file as text — a quote straddling a line-continuation is
a citation nothing can find, which is how the first three citations failed.

## v1.10.1 — 2026-08-03

### Fixed — four surfaces that never heard about the last two releases

A fourth audit pass, on a fourth axis: **the claims of the last three releases,
checked against the tree.** All four findings are the same shape — a file shipped and
the surfaces that tell a reader it exists were never walked. Reachability from
`SKILL.md` was green throughout, because that check proves an agent can *find* a file,
not that anybody was *told* about it.

- **The Cursor rule was two releases behind** — and it is the surface that travels,
  copied into foreign projects and required to be self-contained. It knew the
  documentation track and nothing about adoption, the entry audit, portability, the
  routing boundary or the opt-out phrase: an agent reading it in another repository
  had no idea when the pipeline applies. Measured `0` for each. Now current.
- **The README's documentation map** listed `adoption.md` and named neither
  `setup.md` nor `portability.md` — and had never named `learned.md` at all.
- **The portability manifest covered 14 of 26 references.** It claims *every workflow
  decision*, and the twelve stage doctrines — spec, build, planning, review,
  acceptance, brainstorm, decomposition, tdd, conventions, companion-skills,
  knowledge-graph, model-tiering — had no row. The guard could not see it: it checked
  that every listed path resolves, which is the direction that cannot find an absence.
- **Two seeded templates over 100 lines had no `## Contents`** — the doc map (eight
  sections) and the brief (nine). The rule was scoped to `references/` while the files
  a host project actually reads were outside it.

**Two new guards, and they are the point.** Every reference must appear in the README
map *and* in the manifest; every seeded template over 100 lines carries its own
Contents. Both check the direction that finds absences, and both were watched failing.

## v1.10.0 — 2026-08-03

### Added — the entry audit, and a boundary that keeps the workflow portable

**`references/setup.md` — the audit that runs *before* the feature.** The ladder in
`audit.md` runs at the end of a run, over the change; nothing ran at the start, over
the documentation a project already has. Seven passes, cheapest first — one decision
home, register integrity, propagation (ratcheted), the matrix's *Checked by* column,
declared terms, the UX chain, and the gate itself proven against a planted defect.
Findings carry `file:line`, the minimal fix and **the seam they belong to**, ordered
by seam rather than by file, because a file-ordered list reads as noise and a
seam-ordered one names the layer of the project's own process that is leaking. It
ends in a fix plan, not a lecture, and it **fixes nothing while reading** — that is
how a pass starts finding its own edits.

**Offered once, never imposed.** Stage 0 asks when the doc map is absent or stale;
the answer, including a refusal, is recorded in the brief and never asked again. A
check that runs before every feature is a check people learn to dismiss.

**`references/portability.md` — the boundary the whole bundle rests on.** A decision
about *how the pipeline behaves* belongs in the bundle; a decision about *what this
project decided* belongs in the project. Get it backwards and one of two quiet
failures follows: an optimisation stranded in one repository, or a skill that has
learned one project's answers and stopped being project-agnostic.

It ships a **manifest** — every workflow decision with its home inside the bundle —
and a guard that resolves every path. And it names both directions, because a
comparison needs two sides: *outward*, does every workflow decision have a home here;
*inward*, is this project holding a rule that would be true in a repository nobody
has seen. The inward test is one line — **does the rule name a path, a command or a
person?** If not, it is the bundle's, and keeping it local costs every future project.

**The routing rule now travels.** It was hand-installed into an operator's config
last release, which made it the one workflow decision living outside the bundle —
neither installer touches any `CLAUDE.md`. It ships as `templates/routing-rule.md`,
and `setup` **offers** to append it. Offers, never writes: it is the operator's
configuration.

### Added — three smaller things the same run asked for

- **Self-currency.** Preflight compares the installed version with the released one
  and recommends the **launcher** (`npx sshlg-skills update`), never the bare
  per-skill form that re-creates the plain copy which shadows a plugin. Plus three
  staleness signals that are not version numbers: a standing instruction that has not
  fired in five stamps, a doc map older than the last release, a ratchet whose count
  has not moved.
- **The escalation boundary.** The autonomy sweep gains the rule that lets a run go
  further without stopping: decide alone while the cost of being wrong stays inside
  the repository and is reversible; escalate a price, a legal posture, a promise, money,
  reputation, and any irreversible outward act. **The tell is the cost of being wrong,
  not the size of the change.**
- **User paths become a stage-2 output.** The contract layer was never the thin one —
  the spec already locks error handling and a module dossier already has edge cases.
  The thin layer was the *conversation*: `brainstorm.md` mentioned edge cases once and
  scenarios not at all. Paths, states and error paths are now named where the design
  is approved, and the gate says so. Scenario IDs stay the chain's job — two sources
  for one scenario is worse than one.
- **Declared terms.** The seeded doc map gains a *Terms* table, and only terms it
  declares are checked. A heuristic over every capitalised word cries wolf, and a gate
  that cries wolf is removed by the third person who hits it.

Three new guards, each with a negative self-test watched failing.

## v1.9.1 — 2026-08-03

### Added — the direction of the artifact map that was missing

`references/artifacts.md` mapped **stage → what it writes → who consumes it** and
nothing the other way. What an agent actually needs at runtime is **what each stage
reads, and from where** — and that direction had been absent since the file was
written. It is `references/learned.md` rule 2 (*compute the mapping in both
directions*) left unapplied to this file itself: the direction that feels redundant
is the one that finds things.

Two tables now sit above the old one:

- **Stage → input map** — per stage, the exact inputs and their origin. Stage 9's row
  is the one worth reading twice: it takes **two different lists**, the stage-0 source
  ledger (what the run *read*) and the doc map's propagation matrix (what the run
  *owes*), and the gap between them is where documentation rots.
- **Project-saved rules, and where each one binds** — the eight files a host project
  owns that change how a run behaves, each with where it is read and where it is
  enforced: `CLAUDE.md`/`AGENTS.md`, `docs/DOCMAP.md`, the retro's standing
  instructions, the brief's autonomy section, the carry-over ledger,
  `docs/ux/scenarios.md`, `.claude/agent-sync.json`, and the operator's global config
  that decides whether a task routes here at all. Plus the precedence rule: for *what
  is*, code wins; for *what should be*, the register wins, and the gap is a finding
  rather than a tie-break.

A guard holds all three maps present, with a negative self-test watched failing.

## v1.9.0 — 2026-08-03

### Added — the adoption track, and default-on inside a stated boundary

Built by running this skill through itself: brief, spec, plan, gated stages,
acceptance. The stage-0 harvest found two things that changed the shape of the work,
and one of them is why this release exists at all.

**`references/adoption.md` — the first run in a project.** The pipeline assumed a
documentation system either exists or gets seeded, and said almost nothing about the
repository you actually have. Greenfield is mechanical: stage 0 seeds the map, the
registers and the gate, and the gate is green on day one because unarmed sections
print `dormant`. Brownfield is a different problem and now has seven steps, of which
**step 3 decides whether adoption survives**: baseline the ratchets at today —
`PROP_FLOOR` to the next free id, `RESIDUE_FLOOR` to the measured count — so the gate
is green on the history it inherited and red only on what happens next. On the
project this practice comes from, the first run of that check reported **162 missing
propagations across 73 decisions**; that is a printed number, not a to-do list, and a
gate that is red on adoption day is switched off on day two.

It also states the rule that keeps a register honest: **history is not back-filled.**
An old decision enters the register the day somebody is about to contradict it —
when the reason is being discussed anyway and the person holding the context is in
the room. A reconstructed rationale is indistinguishable from a real one forever.

**Default-on routing, inside a boundary.** The description now widens to work that
**changes the repository** — feature, fix, refactor, migration, integration, rewrite,
adoption, hardening, with Russian verbs beside the English — and carries an explicit
`Not for:` clause for questions, explanations, typos and one-line edits, plus the
opt-out phrases *"без пайплайна"* / *"quick"*. Two evals follow it: a plain Russian
refactor that must trigger, and the same request with the opt-out that must not. A
guard ties the two together, because an escape hatch nobody tests is a trap rather
than a default.

**The lever that actually binds is not in this repository**, and the brief says so:
a `description` raises the odds a skill is selected and cannot make selection
mandatory. Default-on is enforced by an instruction in the operator's `CLAUDE.md`;
the description makes it reachable.

### Fixed

- **The ratchet floors were documented as the same kind and are not.** `PROP_FLOOR`
  is an **id threshold**, `RESIDUE_FLOOR` is a **count**; the comment called both
  counts. Adoption turns on that distinction, so it is now spelled out where the
  floors are declared.
- **The frontmatter guard wore the platform's number.** It capped the whole block at
  1024 — the limit Anthropic puts on `description` alone — silently making the
  usable description ~975 and reading as if it were the real rule. The platform's
  limit stays on `description`; ours becomes a stated budget of 1200.
- **agent-sync's binding to this skill** (patched in that repository): its
  `pipeline.json` example claimed this schema permitted it while carrying a string
  `id`, a `title` where the schema says `name`, and no `state` at all — required. Its
  gate texts stated only agent-sync's half, so a host that copied them silently
  dropped the stage's real gate. Stage 9 pointed at the artifact-layout reference
  instead of that stage's doctrine. And `guardedFiles` did not cover `docs/DOCMAP.md`
  or `docs/superpowers/retro.md`, both of which this pipeline now creates and both of
  which lose data under a concurrent write. `companion-skills.md` states the
  **≥ 1.3.0** floor `finish` needs.

### Dogfooded

This repository ran its own brownfield walkthrough and wrote `docs/DOCMAP.md`. Step 1
— *inventory what is already there* — changed the plan: `npm test` already resolves
links, checks citations and computes counts over the same markdown, so **no second
gate was seeded**. The map records the gate that exists and why no other is created,
which is the walkthrough's step 2 read correctly: seed what is *missing*, and here
that was the map. The changed check went to the carry-over ledger for the operator's
agreement rather than being swapped silently.

Two new guards, each with a negative self-test watched failing.

## v1.8.1 — 2026-08-03

### Fixed — eight findings from a code-and-contradiction audit of 1.8.0

A third pass, on a third axis: the first read for contradictions, the second measured
against Anthropic's guidance, this one went after the **code** and the **invariants
between files**. Everything below was proven before the fix and again after.

**Fifteen broken cross-references, eleven of them pointing at a section about
something else.** Every per-stage freedom label cited `gates.md → Axis B` — which is
the *enforcement ladder* and contains no mention of degrees of freedom. Two more
cited sections that do not exist at all (`gates.md → progressive arming`,
`review.md → Final review`). This is the failure `references/learned.md` keeps as a
review question rather than a rule: *"a stale reference was replaced with a FALSE
one — the new target existed and said nothing about the subject."* The link checker
proved every file resolved and could not see it.

It is a rule now. `gates.md` gained the two sections the citations were reaching for
— **Axis C — degrees of freedom** and **Progressive arming** — and a guard checks
every ``file.md → *Section*`` pointer against the target's actual headings. Measured
before shipping: whitespace is normalised first, because a citation wrapped across
two lines is not a defect and six were reported as such.

**Both installers created the shadow copy this family exists to prune.**
`install.sh` and `bin/task-pipeline.js` write a plain copy to
`~/.claude/skills/task-pipeline`; the launcher (`sshlg-skills`) deletes exactly those
because while the plugin channel is active a plain copy **shadows it and keeps
serving the version it was copied from**. `CLAUDE.md` documented the shadow-creating
form (`--force`) as the local install path. Both installers now **refuse when a
plugin install is detected**, name the plugin commands instead, and take `--force`
only as a deliberate override.

**The npm package did not contain what the README points at.** `SKILL-CARD.md` and
the whole `evals/` directory were outside `files[]` while the shipped README linked
both — and `CONTRIBUTING.md`, `SECURITY.md` and `CODE_OF_CONDUCT.md` had been
dangling for npm consumers far longer. Rule 14 — *a document may not send a reader
to something absent* — applied to the artefact that is actually published. All are
packaged now, and a guard holds every relative README link to `files[]`.

**Living documents restated a guard count that had moved.** `SKILL-CARD.md` and
`evals/RESULTS.md` claimed 46 after the suite reached 50. Rule 8 — *compute, never
restate* — had never been applied to this repository's own prose. It is now: the
count is compared against the negative self-tests the workflow defines, and the
guard caught its own author within the minute, when adding three tests made the
freshly-corrected numbers stale again. CHANGELOG entries are exempt; they record
what a past release shipped.

**The contributor invariants were numbered 1,2,3,4,5,6,10,7,8,9 — and number 8
documented the opposite of what is enforced**, still requiring the description to
*open* with `Use when` after v1.8.0 made that a failure. Rewritten: sixteen
invariants, in order, each matching a guard that exists.

**Smaller:** the seeded gate's empty-project failure named only `docs/` while it also
scans the repository root, and offered no remedy — it now names both and says what to
do; `CLAUDE.md` gained the `evals/run.py` row it never had.

Three new guards, each with a negative self-test watched failing.

## v1.8.0 — 2026-08-03

### Added — the skill now meets Anthropic's own authoring guidance, measurably

Audited against the four Agent Skills pages (overview, best practices, enterprise,
API guide). Most of the spec already held — `name` 13/64 chars, `description` inside
1024, `SKILL.md` 334/500 lines, all 23 references linked **directly** from SKILL.md,
forward slashes only, 436 KB against a 30 MB ceiling, and the plan-validate-execute
pattern the guidance describes is exactly the stage 3→4 set-equality check. Five
things did not.

**Every reference over 100 lines now carries a `## Contents` list — 21 files, from
zero.** The guidance is explicit about why: *"This ensures Claude can see the full
scope of available information even when previewing with partial reads."* That
preview is real, and `references/stages.md` is 500 lines — an agent that previewed
it saw stages 0 and 1 and could not learn stage 9 existed. The list is **compared
against the file's own headings**, not merely required to be present, because a
hand-maintained contents list is a second source that goes stale on the next
heading.

**A behavioural evaluation suite, where there was none.** 46 structural guards prove
the skill is well-*formed*; nothing proved it *behaves*. `evals/` now carries 13
evaluations across the five dimensions the enterprise page names — should-trigger,
should-not-trigger, ambiguous, coexistence with super-ux, and instruction-following
(does phase 1 really run before the first question; does stage 9 walk the matrix and
print ratchets; does a stage-5 subagent refuse to write the register; does stage 10
run the ladder walk before the table).

`evals/run.py` validates the suite and prints the protocol. **It never reports a
pass**, because Anthropic ships no runner and a script claiming to have executed a
model would be the exact failure this repository is written against.
`evals/RESULTS.md` records the honest state — *authored, zero models exercised, zero
runs* — as a ratchet, so "46 of 46 green" is never read as "the skill is known to
work".

**A copyable run checklist and a stated degree of freedom per stage.** The guidance
recommends a checklist Claude copies into its response for complex workflows, and
matching specificity to fragility — high freedom in the open field, low on the
narrow bridge. Every stage now declares which it is and why: stage 2 is high (many
designs are valid), stages 5, 7 and 9 are low (TDD order, an irreversible deploy, a
mechanical matrix walk).

**`SKILL-CARD.md`** — the registry entry the enterprise guidance asks for (purpose,
owner, version, dependencies, evaluation status) plus an honest pass over its
risk-tier table. This skill scores **three High indicators** — shipped scripts, MCP
references, tool invocations — and says so, along with the three things a consumer
should know rather than discover: author and reviewer are the same person, commits
are unsigned, and behavioural evidence is missing rather than thin.

### Changed

- **The description leads with what the skill does, then the trigger** — the shape
  Anthropic's own examples use. The validator used to *require* the string start with
  "Use when", which enforced the WHEN half and left the WHAT half optional; it now
  checks for both, plus the third-person voice the guidance requires.
- MCP tools are named fully qualified (`context7:resolve-library-id`), because
  without the server prefix Claude may fail to locate the tool.

Four new guards, each with a negative self-test watched failing.

## v1.7.2 — 2026-08-03

### Fixed — nine findings from a post-release investigation of v1.7.1

The release was audited against the skill's own ladder, bottom-up, findings ordered
by seam. Every one below was proven before it was fixed and again after.

**The gate enforced one of the two register shapes it promises.** `documentation.md`
permits two decision homes — `docs/DECISIONS.md` or `docs/adr/` — and says they owe
the same six things; `docgate.sh` parsed only the first. Measured on a real ADR
project: **eight of ten sections went `dormant`**, dormant is green by design, and a
planted propagation violation was not caught. The gate now builds a **normalised
entry index** from whichever home exists, so no section knows which shape it is
reading, and holding both at once is itself an error. Seven planted defects on the
ADR shape, all firing.

Two of those probes exposed bugs in the checks rather than in the fixtures — the
fixture is derived from `templates/adr.md`'s own fenced example, so it cannot drift
from the documented format. HTML comments were not stripped, so a status line
carrying `<!-- or: Superseded by ADR-0012 -->` made an entry read as retired *and*
invented an undefined id; and the first fix dropped the line that **opened** the
comment, throwing away the `Status:` before it. Duplicate ADR numbers were counted
from the entry index, whose one-row-per-id dedupe swallowed exactly the second file
this check exists to find — it counts filenames now, because the filename is the
allocator.

**Exit 0 was not proof that the gate had looked.** Every section can go `dormant`,
so a gate blind to a shape passes identically to one that reads it. The validator
now asserts the seeded run **reports which shape it found** and **ran at least N
live checks** — the difference between "it did not fail" and "it looked".

**The Doc Loop was declared cross-cutting and appeared in no stage doctrine.**
`brainstorm.md`, `spec.md`, `build.md`, `review.md` and `acceptance.md` had zero
mentions of it — so the flow as an agent *executes* it never ran the loop, because
an agent opens the stage file, not the orchestrator's summary. All five now say
where a settled decision goes, and it is a guard.

Most of that gap was at stage 5, which settles more decisions than any other stage
and runs in an isolated worktree with parallel implementers. The rule is now
explicit and argued from the same physics as the existing parallel-fan-out rule:
**a subagent never writes the register** — append-only shared state cannot be
hand-merged across worktrees, and an id cannot be *reserved* from a branch that
cannot see the other writers. Decisions ride the implementer report and the ledger;
the orchestrator runs the loop after integration, as a single writer.

**`hooks.md` stated an external contract from memory.** Re-fetched from the Claude
Code hooks reference and corrected: `permissionDecision` has **four** values, not
one; there are **35** events, not the four listed; `effort`, `agent_id` and
`agent_type` were missing from the stdin fields; `if` is evaluated on five tool
events and its Bash matching is best-effort. The reference also says outright that
**exit 1 is non-blocking "even though 1 is the conventional Unix failure code"** —
which is the sharpest possible argument for the `|| exit 2` this file already
required. Provenance and fetch date are now in the file, because stage 1 of this
pipeline exists for exactly this.

**Smaller, and all real:** a "we don't document" escape hatch in `documentation.md`
contradicted the seeding rule four lines above it and the stage-0 gate; the stage-9
config gate carried both the retired criterion *"docs in sync with code"* and the
sentence declaring it retired; a lost edit meant the grill never asked the
documentation-regime question the brief had a field for — and the sweep-drift guard
missed it because it compared **stage numbers**, which both files still matched, so
it now compares topics per stage (measured: zero false positives, including the
legitimate case where the brief splits one grill row into two); `acceptance.md`
never mentioned the documentation gate it is supposed to prove; and nested bold in
the stage-10 gate criterion inverted the emphasis of everything after "every
deletion logged".

Three new guards, each with a negative self-test watched failing.
**46 of 46 guards provably reject their planted defect.**

## v1.7.1 — 2026-08-03

### Fixed — the tag-ancestry gate had been failing on every release since v1.6.1

The step that exists so *"a release does not live only on a tag"* — added after the
v1.4.4 incident — **failed on every tag from v1.6.1 onward**, and nobody saw it,
because `release` ran green beside it and the failing log showed only the echoed
script with no output of its own.

`git fetch --tags` without `--force` aborts with *"would clobber existing tag"* when
the checkout has already created `refs/tags/<tag>` locally and the tag is
**annotated**. `set -eu` then killed the step before its first `echo` — which is why
the log was blank and read as though the ancestry check itself had found something.
v1.6.1 was the first tag cut with `git tag -a`; every one since inherited it.

Two changes, and the second matters more than the first:

- `--force` on the tag fetch, with a printed note if it still degrades.
- **The step now says which failure it is.** If `refs/remotes/origin/main` cannot be
  resolved, every tag looks like an orphan and the old wording reported a
  catastrophe that was really a missing ref. It now fails with that sentence
  instead, and on success prints the tag count and the `main` it checked against.

This is the shape the repo's own doctrine names: a gate whose exit code nobody reads
is a gate that has stopped guarding — `references/gates.md` → *A gate's exit code is
part of its output*, and `references/learned.md` rule 11. It was found by watching
the release this release shipped, which is the only reason it was found at all.

## v1.7.0 — 2026-08-03

### Added — documentation is a deliverable, and it has a gate

Stage 9's gate read *"docs in sync with code"*. That sentence names no artefact and
no command, so nothing in the run could make it false — and the pipeline had no
concept of a decision outliving the spec that recorded it. Three built-in doctrines
close that, ported from a 260-decision, 72-document specification built across four
repositories with several agents editing at once.

**`references/documentation.md`** — the inventory (four questions, answered before
the first interview question and written to `docs/DOCMAP.md`), registers and stable
ids, single source of truth including its cross-repository form, **the Doc Loop as a
cross-cutting protocol** that fires whenever anything is settled rather than only at
stage 9, append-only history with three distinct edge markers, the propagation
matrix and its ratchet, navigation, intent vs as-built, and registers as shared
state.

Two measurements decide two of those rules rather than taste. **204 of 275**
refine/supersede edges pointed at an unannotated target — which was not 204
violations, because most were additive; *that ambiguity was the defect*, and it is
why `Refines:` / `Contradicts:` / `Supersedes:` are three markers with different
obligations. And turning the propagation check on found **162** missing citations
across **73** decisions, not the four an audit had reported — so it ships ratcheted,
because failing on all of them makes a gate people switch off.

**`references/gates.md`** — the two axes (a stage's `auto`/`manual` type versus the
enforcement mechanism) and the promotion ladder: doctrine line → review question →
script check → CI step → hook, with the trigger for each promotion. It owns
*procedure* only; `audit.md` and `learned.md` already own probes, ratchets, exit
codes and false positives as *law*, and a second statement of one law is the exact
defect this release ports a rule against.

**`references/hooks.md`** — the `PreToolUse` contract, led by the limit rather than
the capability: hooks exist only in Claude Code, and **any exit code other than 2 is
non-blocking, so a crashing guard fails open** and stops guarding without announcing
it. Elsewhere the run is `ungated` and must say so.

### Added — a documentation gate that travels, and seeds green

**`templates/docgate.sh`** is a portable gate (bash 3.2; no `grep -P`, no in-place
stream edits, no bash-4 builtins) with ten sections, ratchet floors as variables,
printed register sizes, and **progressive arming**: a section whose input does not
exist yet prints `dormant` and does not fail. That is what makes always-governed
survivable on a three-file repository — the alternative was regime tiers, and a tier
is a switch that gets set to "minimal" by whoever is in a hurry.

Probe log — every section planted, run, restored, asserted on `$?`:

```
1 links · 2 ids · 3 next-free · 4 counts · 5 propagation · 6 supersede
7 residue · 8 vocabulary · 9 commit SHAs (armed tree) · 10 doc map    10/10 fire
```

Two probes came back silent and they landed on opposite sides of the doctrine. One
was a bad probe: section 9 correctly *skips* outside a git tree, so expecting a
failure there was wrong. The other was a real bug in the gate — `$((0009))` is
octal, `9` is not an octal digit, the expansion errored, the `if` took its else
branch, and section 3 printed `ok` for **every id ending in 8 or 9**.

Also seeded: `docmap.md`, `decisions.md`, `open-questions.md`, `retro-archive.md`
and one worked `hooks.example.json`. Lease arbitration is **not** reimplemented —
`agent-sync` owns it and is now in the companion matrix and the preflight, where it
had been missing while four other files leaned on it.

### Changed — the retrospective is traceable, and bounded

Standing instructions carry `Born`/`Commit` and `Last fired`/`Fired at`; every log
entry, retirement and run stamp carries a commit; and every SHA must resolve, which
the seeded gate checks with `git rev-parse --verify` — rule 14 applied to history. A
`file:line` rots at the next edit, while `git show <sha>` reconstructs the whole
incident months later, which is exactly when a class returns.

Entries older than the last five run stamps now **rotate** into
`docs/superpowers/retro/YYYY-QN.md` — append-only, queried by the task's nouns,
never read end to end. This also closes a contradiction the file had carried from
the start: it was described as *read in full* while containing an unbounded log, so
the cap that justified reading it protected one section while the rest grew.

### Fixed — defects found while porting, in the files the port touched

- **`SKILL.md` promised what it contradicted 42 lines later**: "no stage that can
  fail because a dependency is missing", then "for UI tasks the spec gate
  **requires** super-ux". `companion-skills.md` had the true rule all along.
- **Source precedence was stated once for two different questions.** `code`, then
  docs, then the wiki, then memory is right for what *is* and wrong for what
  *should be*: a decision accepted and not yet built is still the decision.
- **`learned.md` narrated its most expensive incident and never gave it a row** —
  a full day of work performed under another session's identity. Now rule 15, with
  its check, cross-referencing the narration rather than repeating it.
- `conventions.md` never asked where decisions live; `audit.md`'s "put it in a
  script" had nowhere to point; the carry-over ratchet was required by one gate and
  specified for all of them; `templates/README.md` had no guard and would have gone
  stale on the first new template.
- `test/negatives.py`'s floor sat at **20** while the workflow carried **34** — it
  would have caught a total collapse and not the loss of a third of the suite.

Eleven new validator guards, each with a negative self-test watched failing. One of
them **executes** the seeded gate over a scratch project and requires exit `0`.
**43 of 43 guards provably reject their planted defect.**

## v1.6.1 — 2026-08-01

### Fixed — v1.6.0 shipped without `displayName`, because a release lived only on a tag

**`v1.4.4` was tagged, released and published to npm, and its commit was never in
`main`.** It added `displayName` ("Task Pipeline") to both manifests — the label the
plugin picker shows. Every branch cut from `main` afterwards therefore started from a
tree that had never seen it, and v1.6.0 published a manifest without the field,
quietly returning the picker to the kebab-case `name`.

Nothing inside either record looked wrong: `main` was consistent with itself, the tag
was consistent with itself, CI was green on both, and the registry served a 1.4.4 no
branch contained. That is the same shape as the parent/submodule pointer this
project's own stage-10 doctrine already guards against — **a disagreement that lives
between two records and survives every check that runs inside one.**

- `displayName` restored, and the v1.4.4 section restored to this file. The fix is a
  **merge of the tag**, not a re-typed field: copying the content back would have
  left the tag still outside `main`, which is the condition that caused this.
- **CI now refuses an orphaned release:** every `v*` tag must be an ancestor of
  `main`, checked on every push. The next tag that lands outside the branch is a red
  build, not a feature that disappears three releases later.
- **The validator now rejects unresolved merge conflict markers.** Resolving the
  merge above surfaced it: a `CHANGELOG.md` carrying three `<<<<<<<` markers passed
  every existing check, because they all look at structure and none at the text. In a
  repo that is almost entirely prose, a half-resolved merge ships as doctrine an
  agent reads and obeys. (34 guards now, each with its negative self-test; the
  tag-ancestry check is a CI step rather than a validator guard, since it needs git
  history the offline validator does not have.)

## v1.6.0 — 2026-08-01

### `references/retrospective.md` — the run teaches the next run, and the list stays short

Every gate in this flow is good at *this* run and blind across runs. So a class of
failure gets caught, fixed and forgotten five times, and nothing in the pipeline
notices it is the same one. The ladder walk finds what was never written **inside** a
run; nothing was looking across them.

Stage 10 now ends with a **retrospective** written to `docs/superpowers/retro.md` —
**one file per project, not per run**, seeded from the new `templates/retro.md`.
Every run prunes and stamps; only a run that *diverged* writes an entry, and the
entry names the stage that **owned** the failure rather than the stage that tripped
over it — recording it against the latter is how the same defect comes back.

**Fixes have three grades, and the highest one that works is the one you take:** a
mechanical check (a test, a lint rule, a gate criterion — the check *is* the memory,
so nothing has to be remembered or pruned later), a **standing instruction** for
what no check can decide, or a note that expires in two runs.

**The part that makes it survive: the prune is mandatory and runs before anything is
added.** Every standing instruction is checked against three retirement triggers —
it became a check · every path or command it names is gone · it has not fired in the
last five run stamps — and the list is held to a **hard cap of ten**. At eleven, the
oldest never-fired rule goes. "But they all matter" is precisely the state in which
the list stopped being read, and the ninth stale rule is what discredits the two that
are load-bearing.

Nothing leaves silently: **every retirement writes one line in the log**, so the
incident survives and only the instruction goes. The counts print beside the gate
verdict like the carry-over ledger's, so a list that quietly grew back is visible
where it happened.

Stage 0 reads the standing instructions **in full** (they are capped, so it is
cheap) and stamps each one as it fires — which is the only evidence behind the
cold-retirement rule. Without that stamp the prune is a mood.

Three new guards, each with its negative self-test: the retro must reach the
surfaces that *enforce* stage 10 — not just `SKILL.md`; the template must ship; and
its standing-instruction table must carry a **Retire when** column and the run
stamps. A retirement trigger written at birth is what makes the prune mechanical
instead of an argument every time.

### Also in this release — what an audit of the two features found

Both features were then walked against the tools they name, which is the only way
this class of defect surfaces:

- **The refresh command was wrong, in thirteen files.** `graphify . --update` was
  documented as a shell command. Run, it does not do what the text claims: the CLI's
  incremental form is `graphify update <path>` and it re-extracts **code only**,
  while `/graphify . --update` is the *agent* form that also re-reads the documents.
  Stage 9 is the stage that just changed the documents, so the shortcut would have
  produced the most expensive kind of stale graph — one that was refreshed. Both
  forms are now documented with the distinction spelled out, and the doctrine says
  which is the default and why.
- **Three stages pointed at doctrine that does not exist.** In the example config a
  `task-pipeline:<name>` entry *is* the built-in doctrine file `references/<name>.md`
  — and `knowledge-harvest`, `decompose` and `plan` resolved to nothing. It read as
  covered on every review. Fixed, and now a **guard** resolves every such entry
  (33 guards total, all provable locally).
- **The retro is a seeded file, and the templates README said only the brief was.**
  The seeding rule matters most there: overwriting `retro.md` with the skeleton
  destroys every lesson the project has bought. Stated explicitly.
- **The harvest source list is renumbered** (the retro's standing instructions are
  source 7, read *in full* rather than queried) and the graph doctrine now says
  plainly that `affected`/`path` are sharp on a code repo and near-useless on a prose
  one — an empty traversal there is not evidence of no coupling.

## v1.5.0 — 2026-08-01

> **Never released on its own.** There is no `v1.5.0` tag and no `1.5.0` on npm,
> so `npm install task-pipeline-skill@1.5.0` and `git checkout v1.5.0` both fail. This section
> describes work that shipped inside a later version. The note is here because
> the section reads as a release (2026-08-17, umbrella `B-71`).

### `references/knowledge-graph.md` — the code graph as a source, and as a second opinion

A grep finds a **name**. The questions that actually stop a run are *what calls this*
and *what breaks if it moves* — **reach** — and reach is exactly what a document
records least reliably, because it records the reach its author remembered. The
harvest had no way to ask that question, so it asked the operator, whose answer
nobody could check.

So the pipeline now uses a code graph where one exists
([graphify](https://github.com/Graphify-Labs/graphify) — detected via
`graphify-out/graph.json`; recommended, never a gate, exactly like the wiki, with its
install line printed once in the preflight block).

**Stage 0** queries it before the interview (`graphify query` / `affected` /
`god-nodes`) and records it in the source ledger **with its build date** — a graph
goes stale like any other source, and it points while the code decides.

**Stage 9 now closes three artifacts, not two:** docs, wiki, **and the graph**
(`/graphify . --update`). The reason it is a peer rather than an afterthought is
asymmetric: the next run's harvest queries the graph *first*, so a stale graph is a
false premise delivered with the authority of a machine. A wrong doc gets argued
with; a wrong graph gets believed.

**And then the part that finds things: the graph↔docs divergence check.** Two
independent statements of the same system, so a disagreement is mechanical instead of
remembered — a hub `god-nodes` reports that no document names is an undocumented
seam; an edge the docs deny is either a leak in the code or a lie in the docs; a doc
naming a module the graph has no node for describes something that no longer exists.
Doc-side findings are fixed at stage 9; **absences become REQ rows at stage 10**,
because this is a fourth audit axis (`references/audit.md`) and the only one that
finds an absence without reading for it. The graph is derived, so it is never
hand-edited: fix the code or the doc and re-extract.

Two new guards, both with negative self-tests: a
shipped graph doctrine must reach the **stage-9 gate** in `pipeline.example.json`
*and* the stage-9 section of `references/stages.md`. That is the third time this repo
has shipped a rule to `SKILL.md` and not to the surface that enforces it — a gate
declared where it is not enforced is inert.
## v1.4.4 — 2026-07-30

### Added
- **`displayName`** ("Task Pipeline") in both manifests — `name` stays kebab-case
  because it namespaces components; the picker shows this instead.

## v1.4.3 — 2026-07-30

### Fixed
- **`argument-hint` in the slash command was unquoted.** In YAML a bare
  `[a | b]` is a flow sequence, not a string, so the hint parsed as a *list*.
  Found by `claude plugin validate --strict`, the upstream schema checker, which
  now runs in CI on both this plugin and its marketplace manifest.
- **`homepage` and `repository` sat at the top level of `marketplace.json`,
  where Claude Code does not recognize them.** They are plugin-entry fields;
  moved there, so the values reach the plugin listing instead of being ignored.

## v1.4.2 — 2026-07-30

### Fixed
- **`pipeline.schema.json` identified itself with a URL that 404s.** The `$id`
  read `https://github.com/ssheleg/task-pipeline/pipeline.schema.json` — a path
  that has never existed (no `blob/main`, wrong depth). This file is installed
  into `~/.claude/skills/task-pipeline/`, so every install carried a schema
  whose declared identity could not be fetched by anything resolving it. Now the
  raw URL that actually serves the file, matching `agent-sync`'s convention.

### Changed
- `license: MIT` declared in the `marketplace.json` plugin entry and in the
  skill's front matter — the `LICENSE` file was invisible to both surfaces.

## v1.4.1 — 2026-07-30

### Changed
- `agent-sync` moved to **`ssheleg/agent-sync`**. The three places this skill
  links to it — `SKILL.md`, `references/stages.md`, `references/acceptance.md` —
  now point at the new owner rather than relying on GitHub's redirect.

## v1.4.0 — 2026-07-29

### `references/learned.md` — fourteen rules earned by failure, each with its incident

Taught to the pipeline by a real build: a 229-decision specification across four repositories with
several agents working at once. Every rule names the failure that produced it, because a rule with
no incident behind it is somebody's preference and gets argued with at the worst moment.

The ones that cost the most, now gate criteria rather than advice:

- **A gate's exit code is part of its output.** One printed `FAIL` and returned `0`; CI had been
  green over it for an unknown period.
- **Doubt the probe first.** Five probes failed before any check did — four times out of five the
  planted defect was never planted, and the silence read as a passing check.
- **Absence needs its own check.** Comparing documents finds contradictions, and a contradiction
  needs two sides; a whole missing subsystem has one. Only the reverse direction of a computed
  mapping found it.
- **Tests create what they assert on.** A test read another test file's leftovers, so it passed on a
  warm database and failed on the cold one every new developer has.
- **A generator seeds green** · **local infrastructure does not publish the host's default ports** ·
  **compute rather than restate** · **sweep the class, not the finding** · **ratchet, never TODO**.

Wired into stages 5, 6, 9 and 10 as gate criteria, not as reading. Two lessons are deliberately kept
OUT of the table, as review questions — *is this the right citation* and *did this number come from
the contract or from prose about it* — because a rule that pretends to be enforced and is not is the
same failure as the gate that printed `FAIL` and exited `0`.

## v1.3.2 — 2026-07-29

**The 26 negative self-tests could not be run anywhere except CI** — which meant
that on the maintainer's own machine, a new guard could never be watched rejecting
its planted defect. The project's own `references/audit.md` demands exactly that
(*plant the defect, watch the check fail, then trust the green*), and the tooling
made it impossible at the one moment it is worth most: while the guard is being
written.

Found by running the full CI suite locally during a validity re-check. Nine of the
26 failed — every one on BSD sed, none on a repo defect.

### Added
- **`test/negatives.py`** — runs every negative self-test locally, zero
  dependencies, same as the validator. `npm run test:negatives`, or
  `npm run test:all` for validator-then-guards. The corruptions are **read from
  `.github/workflows/validate.yml`, never duplicated** — a second copy of a
  corruption is a second thing to drift.
- **It tells a broken test from a guard that didn't fire.** If a planted defect
  changed nothing, the validator passing means the *test* proved nothing, not that
  the guard is dead. That case now reports `BROKEN`, with the fix pointed at the
  workflow. This is the failure mode that hid the sed problem in the first place: a
  no-op corruption reads exactly like a broken guard.
- It also refuses to run if it finds fewer than 20 tests — a parser or format change
  that silently matched nothing would otherwise report zero failures and look like
  success.

### Fixed
- **Every `sed -i` corruption in the workflow is now python.** BSD sed needs an
  argument GNU sed refuses, and `0,/re/` does not exist on BSD at all — there it
  edits nothing *silently*, and the test reads as a guard that failed to fire.
  Nine steps converted; CI and a laptop now run the identical script.

### Validator
- **`sed -i` in `.github/workflows/validate.yml` is now a failure**, and
  `test/negatives.py` must exist. Without both, the guards drift back to
  CI-only and stop being provable where they are written.
- The new self-test builds the forbidden token at runtime, because spelling it
  literally would make the workflow trip the guard it is testing. Verified the
  honest way: a clean copy passes, and the injected copy is the *only* reason the
  corrupted one fails — a self-test that passes because the base is already red
  proves nothing.

## v1.3.1 — 2026-07-29

### Stage 10 closes on the parent repository, not only on the one you edited

A submodule is finished when its parent says so. A parent records each submodule as a pointer to
one commit, and moving the submodule does not move the pointer — so work can be committed, pushed,
green in CI and marked done in its own roadmap while a clone of the parent still gets the commit
before it. Neither repository looks wrong alone; the disagreement lives between them, which is why
it survives every check that runs inside one.

Stage 10's gate now requires every repository — parent included — to be clean, pushed and pointed
at, with the plain-git commands given and `/agent-sync finish` named for projects that have it.

The rule reaches all seven surfaces that carry the stage-10 close-out: `SKILL.md`, the gate in
`references/stages.md`, the doctrine in `references/acceptance.md`, the machine-readable check in
`pipeline.example.json`, `build.md`, `conventions.md`, the slash command and the Cursor rule.

### Validator — the class that caused this is now a check

This close-out has failed to reach every surface **twice**: v0.17.1 fixed it for the third review
verdict, and this release's own first pass declared the parent-repository rule in `SKILL.md`,
`build.md` and `conventions.md` while `acceptance.md`, `stages.md` and the config — *the three
places that actually define the gate* — never heard of it. A gate that says "now requires X" only
where X is not enforced is inert, and no existing check saw it: the validator compared stage ids,
names and gate types, never gate content.

Twice is a category, so it is a check now. Whatever close-out concept `SKILL.md` names, the
surfaces that enforce stage 10 must name it too. Proven against a planted defect, with a CI
negative self-test.

## v1.3.0 — 2026-07-29

**One design file, in a named team, decided before anything is drawn.** Left to
drawing time, "where do I put this?" is answered by whichever agent is holding the
brush, and the answer is usually *create a new file* — which is how a project
acquires three files called some variation of "Design", each with real work in it
and no way to tell which one the team actually opens.

The duplicate is **silent by construction**: the second file is internally
consistent, its frames are named correctly, and the UX linter is green. Nothing
downstream notices that half the design now lives where nobody looks.

### Added — the design destination is a stage-0 decision
- **New sweep row `3 Design file`** (in both homes — `grill.md`'s table, which the
  grill reads, and `templates/brief.md`, which records the answer): **which
  team/org, by name, and which file.** Three legal answers: the file already
  recorded, a URL the operator supplies, or **creation in that named team,
  explicitly authorized**.
- **Creation follows the deploy-authorization floor.** *"Create the design file in
  team `Acme Product`"* authorizes one creation in one place; a vague "set up Figma
  for me" authorizes nothing, because deciding *where* on its own is the entire
  failure. `grill.md` → **The design destination** is the new doctrine section.
- **The team is recorded, not just the file.** A file URL identifies a file; it does
  not say whose workspace it lives in. super-ux runs `whoami` and asks which team
  when there are several — but nothing wrote the answer down, and a design that
  lands in someone's personal drafts is invisible to everyone who needs it.
- **Two rules that make it stick:** never create while a recorded file resolves;
  and **if the recorded file does not resolve, stop and ask — never create a
  replacement.** "I couldn't open it so I made a new one" is simultaneously the
  duplicate and a hidden permissions problem that a new file does not fix.
- **Written before the first frame, not after.** A file created and then lost to a
  crashed context is worse than none: it exists, it is empty, nobody knows it is
  there.

### Added — the check that catches it mechanically
- Deep links are `figma.com/design/:fileKey/…`, so **comparing every `screens.md`
  frame link's key against the canonical record is a string match**, not a
  judgement. A differing key *is* a second file. This is now the stage-3 gate and
  the audit ladder's **`→F`** seam; if it ever fires twice, it belongs in the host's
  lint, per the repeats-twice rule.

### Changed
- **Canonical record: `docs/ux/foundation.md` → *Design tooling*** — super-ux owns
  that section, it is per-project and it survives every run, which is exactly what
  "the agents always know which file" requires. The brief holds the **decision and
  the authorization** and points at it; it is a record, **not a second registry**,
  and if the two disagree `foundation.md` wins. On a project with no `docs/ux/` the
  brief is canonical instead, and **stage 9 writes the destination into the host's
  own docs** (`conventions.md`) so the next run finds it without asking.
- **Creating** a shared design file joins the outward list beside *editing* one —
  it is the stronger of the two, and it is the one that duplicates.

### Validator
- The shipped intake gate must settle the design destination; a config where stage 0
  never names the team or the file now fails. Proven against a planted defect and
  shipped with a CI negative self-test.

## v1.2.0 — 2026-07-29

The pipeline already knew about Figma — but only second-hand, through super-ux, and
**every one of its own promises had a Figma-shaped hole**. None of these required it
to learn Figma; super-ux owns that completely and keeps owning it.

### Fixed — four holes in the pipeline's own promises
- **The sweep never asked about the design surface.** super-ux asks "Figma or
  text-only" once per project and stores the answer — but that first ask lands
  *mid-run*, in the very run the sweep exists to make uninterrupted. Worse: when the
  Figma MCP is absent, super-ux correctly recommends it and then **continues
  text-only on its own, never blocking**. That is a scope change nobody agreed to —
  a UI feature ships "described" instead of "designed" and no gate says so. New sweep
  row **`3 Design surface`**: Figma on or text-only, is the MCP connected, and *if it
  isn't, ship text-only or stop and connect it?*
- **The single-preflight promise was broken for UI tasks.** `companion-skills.md`
  guarantees ONE block — companions plus the model — so the operator arms the whole
  run in one exchange. The Figma MCP is a companion stage 3 needs, and its check
  happened later, inside the stage. It is now in the matrix and in the preflight
  block, flagged only when the task is user-facing *and* the project designs
  visually (read `docs/ux/foundation.md` → Design tooling first; no record means the
  choice itself is a stage-0 question).
- **The audit ladder had no rung for the frame.** Added as **`F`** — deliberately
  *conditional and parallel*, not a step in the sequence, so `L0→L7` keeps its
  numbering. A frame is **a second statement of the same surface, made in pictures.**
  super-ux's linter proves a frame link exists, is named `SCR-NN/<Screen>/<state>`
  and isn't stale; **it cannot read the picture.** A frame can pass every lint there
  is while promising a retention window, a credit meter or a pricing tier the spec
  never described and the code never built — a rendered claim about the product,
  seen by more people than the spec, and often the version stakeholders believe.
  Compare frames to frames and they agree; compare specs to specs and they agree;
  the defect lives in the seam. Two new seam questions: **`L2→F`** does the frame
  render what the spec says, and **`F→L7`** did what shipped stay matched to it. The
  spec is the contract — name the document you propose to move instead of quietly
  redrawing.
- **Editing a shared design file was missing from the outward list.** Frames are
  read by designers and stakeholders; drawing in one is publishing, not local work.
  It now sits beside deploy, publish, repo-create and opening a PR — the list an
  agent actually reads.

### Added — validator
- **Autonomy-sweep drift guard.** The sweep lives twice: `grill.md`'s table is what
  the agent *reads* while interviewing, `templates/brief.md`'s is what it *writes*.
  A row added to one and not the other is a question never asked, or an answer with
  nowhere to land. The validator now compares the stage numbers the two tables cover
  and fails on a difference. Proven against two planted defects (a stage present
  only in the grill; a stage dropped only from the brief) plus an unmodified control,
  and shipped with a CI negative self-test. **Scope, stated honestly: it catches
  stage-level drift, not row-level** — a row added under a stage number both tables
  already mention passes.

### Changed
- The boundary is now written down in both directions: super-ux owns *how* to design
  (the choice, the MCP preflight, frame naming, the drift linter); task-pipeline owns
  *when to ask, what counts as degradation, and how to check afterwards that the
  picture and the product still say the same thing*.

## v1.1.1 — 2026-07-29

Version bump only — a fresh npm artifact for the v1.1.0 content. **No changes to
the skill, the doctrine, the gates or the installers**; the tree is identical to
v1.1.0. Nothing to re-read, nothing to re-learn.

(npm versions are immutable, so re-publishing the same content needs a new number.)

## v1.1.0 — 2026-07-29

**The pipeline could find a requirement that was named and lost. It could not find
one that was never named.** Every gate compares two things — and a contradiction has
two sides while **an absence has one**. Nothing in a diff between spec and plan
reveals the error path nobody specified, the entity nobody gave an owner, the
failure mode nobody thought of. This release adds the pass that can.

### Added
- **`references/audit.md` — the audit ladder, cross-cutting.** Eight rungs of one
  deliverable (requirement → decision → spec section → contract **and its failure
  behavior** → plan task → change → **executed** test → surface/docs) and, more
  importantly, the **seam between each pair**, each with its own question: did the
  decision reach the spec; does the section say what happens when the contract
  fails; does every contract have a task (stage 4's set-equality covers REQ→task and
  nothing covers contract→task); did the DoD land in the diff; would this test still
  pass with the production code deleted; can a user reach it and does a doc say so;
  and finally — does what shipped satisfy the requirement's own *statement* rather
  than the task's instructions.
- **Stage 10 now opens with the ladder walk, before the coverage table.** An absence
  found there becomes a **new REQ row with its check**, and *then* the table is
  written. Appending after the table is exactly how acceptance goes green over a
  gap. Findings that belong to a lower layer go back to that layer (spec → stage 3,
  plan → stage 4) instead of being patched in place at the last stage.
- **Findings are ordered by seam, never by file.** A file-ordered list reads as
  noise; a seam-ordered one names *which layer of your own process is leaking*,
  which is the part worth knowing.
- **Bottom-up, and that is not taste.** A missing artefact low on the ladder makes
  everything above it meaningless — top-down you spend the pass polishing a surface
  for a contract that does not exist. Bottom-up, the absence is finding #1 and the
  six findings above it collapse into it.

### Added — three rules that stop the audit becoming another loop
- **Every pass changes the axis, not the effort.** A searching loop does not
  oscillate the way an editing loop does — it **converges**, because each pass edits
  the corpus the next pass reads, so the newest edits are always the
  least-reviewed text present and are what the next pass finds. Measured over seven
  passes on a production repository: by pass six, ten of thirteen findings were
  caused by pass five's own fixes, while the raw count still looked healthy. So the
  doctrine requires **two counts per pass** — new findings, and self-inflicted ones —
  and names the crossover as the signal to **rotate the axis**: seams down one
  deliverable, then invariants across deliverables, then one class swept end to end.
- **A class that repeats twice becomes a gate, not a note.** Once is an incident;
  twice is a category, and a category belongs in the host's lint or CI where nobody
  has to remember it. Writing the third instance into the ledger is how a
  mechanical defect class becomes permanent. Wired into the stage-5 fix loop too.
- **What can't be fixed now becomes a ratchet, never a TODO.** The carry-over ledger
  is now defined as a *named, counted set that may only shrink, printed beside every
  gate verdict* — `carry-over: 4 open (was 6) · unresolved: 0`. A TODO is invisible
  until somebody opens the file; a ratchet sits next to the word `PASS` on every
  run, so **"green" never reads as "verified"** — it reads as *"green, and here is
  exactly what was not looked at"*. A ratchet that grew needs one sentence saying
  why.

### Added — the exit criterion that is usually skipped
- **A green result from an unproven check is worth nothing.** A deliverable is not
  audited when somebody has read it; it is audited when every rung has its artefact
  **and every check being relied on has fired at least once against a planted
  defect.** This is `tdd.md`'s iron law — *if you didn't watch it fail, you don't
  know it tests the right thing* — raised from one test to every gate, linter and
  script in the run, and it is now part of the stage-10 gate. Checks written under
  pressure lie in ways that read as success: a predicate that inspects the wrong
  shape, a probe that reads its own over-deletion as a pass, a regex that misses the
  word it searches for. All three pass loudly.

### Changed
- `loop-guard.md` and `audit.md` now state their seam explicitly in both files: the
  loop guard governs loops that **change** things and trips on oscillation; the
  audit governs loops that **look** for things and trips on convergence. Different
  failure, different exit, and an agent reading either one now learns when the other
  applies.
- `tdd.md` names the generalisation of its own iron law; `build.md`'s fix loop gains
  the repeats-twice rule; `templates/carryover.md` documents the ratchet contract.

### Validator
- `references/audit.md` joins the built-in-doctrine set (must exist, must not be a
  stub, must be reachable from `SKILL.md`).
- The shipped acceptance gate must require the ladder walk **and** say that an
  absence becomes a new REQ row — a config where stage 10 only compares the REQ list
  now fails.
- Both guards ship with CI negative self-tests, and both were proven the way this
  release demands: defect planted, check watched failing, defect removed.

## v1.0.0 — 2026-07-28

**1.0.** Eighteen releases in ten days added a stage, a requirement spine, a
decomposition pass and a loop guard; this one adds nothing and instead makes the
whole thing coherent enough to depend on. Every file was read against every other
file, the contradictions between them are fixed, and the repo now carries the
surface a stranger needs before they trust it.

What 1.0 promises: the stage flow (0 intake + 1→10), `pipeline.schema.json`, the
artifact layout in `references/artifacts.md`, and the two install paths are stable.
Breaking any of them means a 2.0.

### Fixed — contradictions between doctrine files
- **Two names for one idea.** `brainstorm.md` told the agent to split an oversized
  task into "sub-projects", each with its own spec→plan→build cycle;
  `decomposition.md` — the file that actually owns the procedure — calls them
  **modules**, cuts them at the end of stage 2, and runs stages 3→10 per module
  against a committed module map. An agent that read the first file ran a
  decomposition the second file's gate could not check. Brainstorm now hands off to
  `decomposition.md` by name.
- **The same split, invented twice.** `planning.md` independently told stage 4 to
  "split the spec into one plan per subsystem" — a second, unrecorded decomposition
  two stages after the one with the gate and the map. A plan now covers exactly one
  spec; a multi-subsystem spec arriving at stage 4 is a missed stage-2
  decomposition and goes back there.
- **A hardcoded `main`.** `build.md` and `review.md` both built the final
  whole-branch review package with `git merge-base main HEAD`, in a pipeline whose
  stage-0 brief records the base branch precisely because it is not always `main`.
  On any repo with a `master`, a `develop` or a stacked base, the final review saw
  the wrong diff. Both now read the brief's base.
- **A five-status set that claimed to have four.** `acceptance.md` listed four
  statuses, declared "there is no fifth status", then named `unknown` in the next
  clause. Reworded so the mechanism is legible: four ways to close, and anything
  that fits none of them is `unknown`, which fails the gate.
- **A version pin on someone else's contract.** The README and `stages.md` both
  pinned super-ux's scenario format at "ux-contract v4" — the exact cross-repo
  version skew this project ported its own doctrine in-house to avoid. Both now
  point at the contract super-ux itself ships, with no version named here.
- **A blockquote where a sentence should be.** In `knowledge-sources.md` the
  precedence chain `code > host docs and ADRs > the wiki > memory` wrapped so the
  second line *began* with `>`, which Markdown renders as a block quote —
  the rule about which source wins was visually broken in the file that defines it.
- **`skills[]` entries that resolve to nothing.** `pipeline.example.json` names
  `task-pipeline:grill` and `host:lint` beside real skills, with no key anywhere for
  the two prefixes. A host copying the example had no way to tell a notional label
  from an installable skill. The convention is now stated in the config and in
  `SKILL.md`: `task-pipeline:<name>` is this skill's own `references/<name>.md`,
  `host:<name>` is the host project's command per `conventions.md`, everything else
  is a real skill. Stage 3 also gained the `/ux` entry point and `/ux-lint`, which
  the doctrine mandates and the config had omitted.
- **A repo tree that had drifted.** `references/artifacts.md`'s map of this
  repository listed `templates/` outside the tree and missed several files.
- A broken ordered list in the Cursor rule (`3a.` is not a list marker) and a
  `references/` index in `SKILL.md` that never mentioned `templates/`.

### Added — the open-source surface
- `CONTRIBUTING.md` — dev setup, the repository layout, and **the nine invariants**
  written out with the failure each one prevents: four-way version sync, the stage
  list living on three machine-checked surfaces, every human-facing description
  having to name the flow's final stage last, no hardcoded vendor model ids, no
  unreachable reference file, no external provider in the default flow, stage 0 and
  stage 10 staying manual, the frontmatter budget, and resolving links.
- `SECURITY.md` — what the executable surface actually is (two installers, a
  validator, two workflows), private reporting with a 72-hour acknowledgement, and
  an explicit scope: doctrine that would lead an agent to exfiltrate secrets, push
  to an unnamed repo or deploy without a go **is** a security bug here.
- `CODE_OF_CONDUCT.md`, GitHub issue forms (bug / doctrine change, with routing to
  super-ux and obsidian-wiki), and a pull-request template whose checklist is the
  list of surfaces that drift.
- `CLAUDE.md` — house rules for any agent working in this repo, which is also what
  this pipeline's own stage-0 harvest reads first: the commands, the branch and
  commit policy, the invariants, and the docs that must be updated in the same
  change. The project now dogfoods the convention it asks of every host.
- **Two validator guards, each with a CI negative self-test:** the open-source root
  files must exist, and `npm test` must actually run the validator. A documented
  check nobody can run is a check nobody runs.

### Changed
- **README rewritten.** Same substance, ordered so it can be read: a one-paragraph
  statement of the problem, a Mermaid diagram of the flow with gate types coloured,
  the gate table, *what you get*, then a quickstart — before the deep sections.
  Configuration, install/update and a documentation map now live in their own
  places instead of interleaved with doctrine.
- Package, marketplace and plugin descriptions rewritten — shorter, and all three
  now say the same thing about the same ten stages.
- npm metadata: a `test` script (`npm test`), a `bugs` URL, `homepage` at the README.
- `.worktrees/` is git-ignored — stage 5 creates them.

> The open-source surface above shipped in v0.18.1, hours earlier the same day;
> it is restated here because it is part of what 1.0 means.

## v0.18.1 — 2026-07-28

Open-source hygiene pass — the repo is public, so the files a first-time
contributor looks for now exist, and the validator keeps them there.

### Added
- `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue forms and a
  pull-request template.
- `CLAUDE.md` — house rules for any agent working in this repo: the commands, the
  branch and commit policy, and the invariants that drift most often.
- The validator now requires the open-source root files, with a CI negative
  self-test that deletes `CONTRIBUTING.md` and proves the check fails.

### Changed
- npm metadata: a `test` script, a `bugs` URL, and `homepage` pointing at the
  README. Package, marketplace and plugin descriptions rewritten so all three say
  the same thing about the ten stages.
- `.worktrees/` is ignored — the pipeline creates them during stage 5.

## v0.18.0 — 2026-07-28

The grill stops opening cold. Stage 0 now reads what the project already knows
about the task **before** the first question, checks every answer against it, and
stage 9 updates the same list at the end — the loop the pipeline was missing.

### Added
- **Stage 0 phase 1: the knowledge harvest** (`references/knowledge-sources.md`).
  Before question one, query what the project already knows about *this* task —
  the code, `CLAUDE.md`/`AGENTS.md`, `CONTEXT.md` + `docs/adr/`, `docs/` and
  `docs/ux/`, previous pipeline briefs and their carry-over ledgers, **the
  knowledge wiki when one is installed**, and **any other repository or hosted doc
  system the project names as its docs**. It is retrieval scoped by the task's own
  nouns, not a read of everything: query, follow one hop, stop when the terms
  return nothing new. Nothing is ever fetched on a guess — a doc repo is in scope
  because the project names it.
- **The source ledger** — a required `## Knowledge sources` section in the brief
  (source, what it says about this task, freshness, authority, "stale after this
  run?"). `none found` is a valid, useful row: it tells the next run the search
  happened and came back empty. Silence doesn't.
- **Answers are validated against the harvest** (`grill.md` → *Domain awareness*).
  The cheap win is not re-asking what an ADR already answers. The one that matters:
  **an answer nobody can check is a recollection** — people answer from memory
  about systems they wrote a year ago, and a false premise adopted at stage 0 makes
  every later gate pass honestly on it. So the grill quotes the source instead:
  *"the March ADR says X, you just described Y — has it changed?"* The operator
  **outranks every document, but only out loud** — an override quoted against its
  source is a recorded decision, an unquoted one is an undetected divergence.
  Precedence when sources disagree: **code > host docs/ADRs > wiki > memory.**
- **obsidian-wiki is the recommended knowledge base**
  (https://github.com/ar9av/obsidian-wiki — Karpathy's LLM-wiki pattern), detected
  via `~/.obsidian-wiki/config` or a resolving `wiki-query`/`wiki-update`.
  Installed → queried in the harvest, synced with `wiki-update` at stage 9. Absent
  → the preflight prints `pip install obsidian-wiki` / `obsidian-wiki setup --vault
  <path>` **once** and the run continues. A recommendation, never a gate; a project
  whose `CLAUDE.md` names a different knowledge base wins.
- **Stage 9 closes the loop:** the stage-0 ledger *is* its work list. Every source
  the harvest read gets updated if this run changed or disproved it — including the
  docs the grill already proved stale, which is why those conflicts are logged in
  phase 2 instead of only being settled out loud. Docs living in **another
  repository** are outward: propose the edit and get an explicit go, or carry it
  over with the exact change written down. Never a direct push to a repo the task
  didn't name.
- **Autonomy-sweep row** for doc sources beyond this repo, and whether stage 9 may
  write to them — decided at intake, like every other outward action.
- **Three validator guards, each with a CI negative self-test:** the brief template
  must keep its `## Knowledge sources` section; the stage-0 gate must require the
  harvest *and* its ledger before the interview; the stage-9 gate must name that
  ledger as its work list. A harvest with nowhere to land degrades silently back
  into asking from memory, which is precisely the failure it exists to stop.

## v0.17.1 — 2026-07-28

A full-repo consistency audit. v0.16.0 added a third review verdict and a tenth
stage; several surfaces never heard about either. An agent reads one surface, not
all of them, so a stage that is `three verdicts` in the config and `both verdicts`
in the prompt that actually runs simply produces two.

### Fixed
- **The third review verdict now exists where reviews are actually dispatched.**
  `references/review.md`'s task-review prompt asked for *"two verdicts"* — so the
  REQ-satisfaction verdict the stage-5 gate requires was never returned. It now asks
  for three (spec compliance → **REQ satisfied** → code quality), with the REQ one
  judged against the requirement's quoted statement rather than the task's
  instructions. Same correction in `build.md` (§4.4 and its gate), `planning.md`'s
  plan header, `stages.md` and the Cursor rule.
- **Stage-5's gate now names the ledger harvest.** `build.md`'s gate omitted
  "every parked finding and implementer concern harvested into the carry-over
  ledger" — the one thing that must happen before the scratch workspace is deleted.
- **Three gates in the doctrine files were weaker than the same gates in
  `stages.md`:** `planning.md` didn't state the REQ **set-equality** check (the
  brief→plan seam), `spec.md` didn't require `covers: REQ-…` per section, and
  `brainstorm.md` didn't require every REQ answered by the design or the module map
  approved for a platform. All three now match.
- **Descriptions listed the flow wrong.** npm, the marketplace entry, the plugin
  manifest: `…post-deploy, acceptance, docs/wiki` — eleven items for ten stages,
  with the final stage listed second-to-last. The `/task-pipeline` command's
  description and `SKILL.md`'s frontmatter stopped at docs/wiki and never named
  acceptance at all.
- **Built-in doctrine tables were missing rows** for stage 10 acceptance
  (`SKILL.md`, `README.md`, `companion-skills.md`), stage-2 decomposition and the
  loop guard (`README.md`, `companion-skills.md`) — files that ship, are reachable,
  and were absent from the very tables that say what ships.
- Smaller drift: the Cursor rule's stage 9 dropped the wiki sync; four gate checks
  in `pipeline.example.json` had v0.16.0 sentences concatenated without punctuation;
  `stages.md` wrote `implements:` where the plan format writes `Implements:`;
  `artifacts.md` had the acceptance artifact listed before the spec and the ledger
  attributed to stages `0→9`; the v0.1.0 design snapshot's disclaimer still
  described the live shape as nine stages.

### Added
- **Three validator guards, each with a CI negative self-test**, so this class of
  drift fails instead of shipping:
  1. every human-facing description (npm, marketplace, plugin, `SKILL.md`, the
     command, the Cursor rule, `README.md`) must name the flow's **final stage**,
     and must not list it before the stage it runs after — derived from
     `pipeline.example.json`, not hardcoded;
  2. no shipped surface may say *two/both verdicts* while the dev gate declares
     three;
  3. each stage doctrine file's own `GATE (auto|manual)` must match that stage's
     gate type in the config.

## v0.17.0 — 2026-07-28

Two mechanisms stop being files nobody walks and become operational doctrine: a
platform is cut into bricks before it is specced, and a loop that starts undoing
itself is broken instead of endured.

### Added
- **Decomposition is stage 2's second half**, wired end to end —
  `references/decomposition.md` now reached from `SKILL.md`'s doctrine table, the
  stage-2 gate in `stages.md`, the example config, the Cursor rule, the command and
  the README. A brief that describes a *platform* — several independent
  capabilities, several separately shippable surfaces, REQs no single deliverable
  satisfies — is cut into **modules** before any spec exists: by capability, never
  by layer, and a candidate is a brick only when it is independently specifiable,
  buildable and testable, owns its entities, talks through declared contracts only,
  and can land while leaving the system working. The module map carries build order
  — **walking skeleton first**, then topological, no cycles — with every REQ mapped
  to exactly one module. Single-module work records `single module: <name>`: a
  skipped decomposition is a decision, never an omission.
- **The module dossier** (`spec.md`): for a decomposed platform the spec has nine
  required sections — purpose and boundary, architecture, entities and ownership,
  contracts in and out **with their behavior when the other side is down**,
  business rules in the domain's language, edge and failure cases, UI/Figma chain,
  non-functional limits, and open questions with a decide-by moment. A skipped
  section says why in one line; silence is not a skip.
- **The loop guard binds every repeating loop** — `references/loop-guard.md` is now
  referenced from `SKILL.md`'s cross-cutting rules, a `stages.md` section, the
  stage-5 fix loop, the Cursor rule and the command. Every repeating pass logs one
  line per touched file with the reason that forced it ("cleanup" is not a reason).
  It trips on revert-oscillation, a file edited twice for the same reason, a
  resurrected finding, a third entry into one stage, or two loops editing one file,
  plus hard caps (5 fix rounds per task, 2 re-entries per stage, 3 passes per
  module). On a trip: stop editing, name shape A and shape B with their evidence,
  escalate to the layer that owns the conflict, re-plan the check as an ordered
  checklist with one verification command per item, then go through it one at a
  time. **A higher-layer conflict is never settled inside a lower loop.**
- **Two autonomy-sweep rows** (grill + brief template): platform-or-single-module
  with the deploy cadence it implies, and who signs off acceptance plus where
  deferred REQs are tracked.
- **`conventions.md` gains the issue tracker** stage 10 needs — read the host's
  convention, never invent a tracker, never close a run on "we'll remember it".
- `artifacts.md` gains the module map and the run-level ledger
  (`.task-pipeline/run.md`) the loop guard writes to.

### Tests
- **The stage list is cross-checked across all three surfaces it is published on** —
  `SKILL.md`'s table, `references/stages.md` and `pipeline.example.json`: identical
  ids in identical order, matching names, matching gate types, and every stage in
  `stages.md` carrying a `**GATE (auto|manual)**` line. Drift between surfaces is
  invisible in review and lethal at runtime — a stage manual on one surface and auto
  on another.
- `decomposition.md` and `loop-guard.md` join the stub-rejected doctrine set.
- Three negative self-tests against a mutated copy: a flipped gate type, a removed
  GATE line and a deleted doctrine file each fail the validator.

## v0.16.1 — 2026-07-28

### Fixed
- **v0.16.0 added a tenth stage and left "1→9" in fifteen places** — the skill
  description, the command, the Cursor rule, `stages.md`, `grill.md`, the brief
  template, the example config and the README all still promised nine. The
  package, marketplace and plugin descriptions said "9 gated stages" too, which
  is what npm and the marketplace show. All re-synced to ten, and the plan
  filename now uses the same slug as the brief and the spec.

## v0.16.0 — 2026-07-28

Scope stops leaking. The request becomes an addressable list of requirements, the
ids are traced through every stage, and a new final stage accounts for all of them.

The failure this fixes: every gate up to now asked *"is this artifact good?"* and
none asked *"does this still contain everything that was asked for?"* Scope doesn't
leak inside a stage — it leaks on the **seams**, because brief → spec → plan → task
briefs is four rewrites by a model and nothing compared the lists.

### Added
- **The REQ spine.** The grill's second hard output is a requirement table in the
  brief — one row per *independently verifiable* deliverable, each naming **how it
  is verified** (test name, `file:line`, command + expected output, scenario id). A
  requirement you can't say how to verify is a badly-stated requirement, and gets
  split during the grill rather than discovered at the end. One REQ = one
  deliverable, not one per sentence: an inflated table is ignored, and an ignored
  table protects nothing.
- **Traceability through the run.** Spec sections carry `covers: REQ-…`; plan tasks
  carry `Implements: REQ-…`; the implementer's task brief quotes the requirement
  statement **verbatim**, so it optimises the requirement and not just the
  instruction; the review rubric gains a verdict beside spec-compliance and
  code-quality — **does this satisfy its REQ?**
- **Stage 10 — Acceptance** (`references/acceptance.md`, manual gate). Closes the
  circle: every REQ gets `verified` / `partial` / `deferred` / `dropped`, written to
  `specs/<topic>-acceptance.md`. `verified` **requires evidence** — a passing test
  name, a `file:line`, a command and its output. "Done" without evidence is
  downgraded to `partial`, never upgraded. Then the operator is asked the closing
  question out loud, list in hand: *here's what you asked for, here's what shipped,
  here's what's deferred and where it lives — what's missing?* Asked even when the
  table is green. Manual by design: an automated check can prove the table is
  well-formed; only the person who asked can confirm it is what they asked for.
- **The carry-over ledger** (`templates/carryover.md`) — append-only, seeded at
  stage 0, written by every stage, read in full at stage 10. Implementer concerns
  and parked review findings are harvested into it before the scratch workspace is
  deleted. The rule: **deferred out loud is forgotten** — a row with no home
  (issue, backlog, or an agreed `dropped`) blocks the acceptance gate.

### Changed
- **The brief→plan seam is now mechanical.** Stage 4's gate is **set equality**
  between the brief's REQ ids and the union of `Implements:` across plan tasks. A
  non-empty difference fails the gate and is reported as the explicit list of
  dropped requirements — a comparison, not a judgement call.
- **No silent narrowing.** The REQ list is frozen once confirmed: adding mid-run is
  free, **removing or narrowing needs the operator's explicit agreement**, recorded
  in the ledger. Quietly restating the task smaller is the subtlest loss, because
  every later gate then passes honestly on a task that shrank without anyone
  deciding it should.
- **Gates tightened** — stage 0 requires the REQ table and a seeded ledger; stage 2
  requires the design to answer every REQ (or an operator-agreed drop); stage 3
  requires `covers:` on every section; stage 5 harvests concerns into the ledger;
  **stage 7 refuses to deploy while any REQ is still `open`** (a `partial` ships only
  with explicit acceptance — a gap is cheapest to close before it ships).

### Fixed
- **`decomposition.md` and `loop-guard.md` shipped unreachable.** Both linked only
  to each other; nothing in `SKILL.md` pointed at either, so under progressive
  disclosure an agent would never load them — two contracts that existed, passed
  every check, and were dead context. Wired into the doctrine table (stage 2 for
  decomposition, cross-cutting for the loop guard), and the validator now walks the
  link graph from `SKILL.md` and fails on any reference nothing reaches.

### Tests
- `references/acceptance.md` joins the built-in doctrine set (stub-rejected);
  `templates/carryover.md` required; the brief template must carry
  `## Requirements`, a `REQ-NNN` row and the verification column; the shipped flow's
  last stage must be `acceptance` with a **manual** gate whose check demands
  evidence; the plan gate must state the set comparison.
- Nine new invariants, each verified to fail on a broken copy; four added to CI as
  negative self-tests.

## v0.15.0 — 2026-07-28

Coherence pass over the v0.13.0 port: three contradictions resolved, three gaps
closed, and the config's gate text re-synced with the doctrine.

### Fixed
- **Model policy contradicted itself.** `build.md` and `review.md` told the final
  whole-branch review to run "on the most capable model available" while
  `model-tiering.md` promises **one** model per run. Both now default to the run's
  confirmed model; when the run sits below the top tier, escalation for that single
  review (and for fix-loop rounds 4–5) is **offered out loud**, never switched
  silently, and only the operator's recorded override map authorizes a cheaper tier.
- **Parallel groups were planned and then forbidden.** `planning.md` mandates
  dependency-ordered parallel groups with exclusive file ownership; `build.md` said
  "never dispatch implementers in parallel". New §4.2 states the real rule: default
  sequential, fan out only when the tasks share a group, own disjoint files **and**
  each implementer gets its own worktree; integrate the worktrees one at a time; any
  merge conflict means the plan's ownership was wrong — fall back to sequential and
  record it. The fix loop never fans out.
- **Scratch dirs could land in a task's diff.** The isolation snippet now ignores
  **and commits** both `.worktrees/` and `.task-pipeline/` before anything is
  created.

### Added
- **Stage 5 now ends with integration.** Sync with the base branch, re-run the full
  suite on the merged result (green-in-isolation is not green), land it the
  project's way — merge, or a PR, which is outward and needs a go — never
  force-push a shared branch, never land on `main` when the brief forbids it, then
  remove the worktree. Stages 7–9 lint, deploy and document the integrated result,
  so "leave it unmerged" is allowed but must be recorded. The stage-5 gate, the
  stage table, the Cursor rule and the example config carry the new condition.
- **Inline execution mode.** A harness without subagents (or a plan too small to be
  worth dispatching) runs the same loop inline: same isolation, ledger, TDD and
  review rubric applied to your own diff — declared out loud, since a self-review is
  weaker evidence than a fresh reviewer's. Replaces the capability that
  `superpowers:executing-plans` used to cover.
- **Grill + brief sweep row for integration** — how the branch lands (merge / PR +
  approver / "leave it") and whether parallel fan-out is wanted, so stage 5 never
  stops to ask.

### Changed
- The implementer contract spells the TDD loop out inline instead of pointing a
  zero-context subagent at a file it can't resolve, and the plan header no longer
  cites a skill-internal path.
- `pipeline.example.json` gate text for stages 4, 5 and 6 re-synced with
  `references/stages.md`; stage 4's gate now also names type/name consistency and
  the per-task DoD.
- `review.md` defines `$WORKSPACE` where it first uses it; `build.md` §4 subsections
  renumbered after the insert.

## v0.14.0 — 2026-07-28

### Fixed
- Skill front-matter was **1039 characters**, over the 1024 canon limit, and the
  validator did not check it. Description tightened to 996 and the limit is now
  enforced.

### Changed
- Triggers restructured English-first — `'run this through the pipeline' /
  'прогони по конвейеру'` — in both the skill and the Cursor rule.
- README is English-only, with a plain statement of what the pipeline gives you
  and an author/links block.

### Added
- Validator enforces the description canon: `Use when` opening, Russian trigger
  aliases present, front-matter under 1024 characters.

## v0.13.0 — 2026-07-28

The last external dependency is gone. Every stage now runs on doctrine that ships
inside the skill — the pipeline installs and runs with nothing else present.

- **superpowers is no longer a prerequisite.** The preflight no longer resolves
  `superpowers:*`, the "install this or stop" branch is deleted, and no stage can
  fail because a companion plugin is missing. `Prerequisites` in SKILL.md and the
  README now read "none required".
- **Six new built-in references carry stages 2→6:**
  - `references/brainstorm.md` — stage 2: read the brief first, explore, scope-check
    for decomposition, one question at a time, 2–3 approaches with a recommendation,
    YAGNI, design approved section by section. The **hard gate** (no code, no
    scaffolding before approval, including on "obviously simple" tasks) is explicit.
  - `references/spec.md` — stage 3: UX-track order, what the spec must lock (types,
    schemas, signatures, file layout) plus the **Global Constraints** block stages
    4–5 consume verbatim, the self-review pass, the operator-review gate.
  - `references/planning.md` — stage 4: zero-context task format, dependency graph,
    parallel groups with exclusive file ownership, required plan header and task
    structure, the no-placeholders list, the self-review checklist.
  - `references/build.md` — stage 5: worktree detection (submodule guard, native
    tool first, ignored-directory check, baseline tests), a git-ignored ledger at
    `.task-pipeline/build/<plan>/progress.md` that survives compaction, the
    file-based dispatch contract, the four implementer statuses, the five-round fix
    loop with its breaker and adjudication rules, and the single final fix wave.
  - `references/review.md` — the review rubric (spec compliance, correctness,
    constraints, test honesty, degradation, boundaries, security, docs-same-change),
    severity ladder, controller rules ("never pre-judge a reviewer"), and the three
    reviewer prompts. External helper scripts are replaced by plain git commands, so
    the doctrine works on any agent.
  - `references/tdd.md` — stages 5–6: the iron law, red/green/refactor with both
    mandatory verifications, honest-test rules, the stage-6 full-suite gate, and the
    rationalization table.
- **Ported, not depended on.** Stages 2–6 are adapted from `brainstorming`,
  `writing-plans`, `using-git-worktrees`, `subagent-driven-development`,
  `test-driven-development` and `requesting-code-review` in
  [obra/superpowers](https://github.com/obra/superpowers) (MIT) and rewritten for
  this pipeline's stages, gates, artifacts and single-model policy. `LICENSE` gains
  a second *Third-party* section with Jesse Vincent's copyright notice covering the
  six files.
- **Optional bridge, not a dependency.** An operator who already runs an equivalent
  skill set can substitute it on stages 2/4/5/6 via `pipeline.json` → `skills[]`.
  Nothing detects, recommends or waits for it; the gates still govern; providers are
  never mixed inside one stage.
- **Config:** `pipeline.example.json` stages now name `task-pipeline:brainstorm`,
  `task-pipeline:spec`, `task-pipeline:plan`, `task-pipeline:build` +
  `task-pipeline:review`, and `host:test-runner` + `task-pipeline:tdd`.
- **Every channel updated** — SKILL.md (built-in doctrine table, stage table,
  references list), `references/stages.md`, `references/companion-skills.md` (matrix
  split into built-in vs optional, superpowers moved to a struck-through
  "not a dependency" row), `references/artifacts.md` (new files in the repo map, the
  `.task-pipeline/` scratch workspace, and a note that `docs/superpowers/` is a
  retained directory *name*, not a dependency), the `/task-pipeline` command, the
  Cursor rule (now carrying the design gate, plan format, build loop and TDD rules
  inline) and the README in both languages.
- **Validator:** requires all six doctrine files and rejects stubs (<1.5 KB), and
  fails the build if the shipped default flow names an external provider
  (`superpowers:*`, `grill-me`, `grilling`) in any stage's `skills[]`.
- **Artifact paths unchanged** — briefs, specs and plans still live under
  `docs/superpowers/{specs,plans}` so existing projects need no migration; the name
  is now documented as historical convention only.

## v0.12.0 — 2026-07-27

The grill stops being someone else's skill. It is ported in, in full, and gains
the domain-awareness half it was missing.

- **The intake grill is now BUILT IN — zero external dependency.** New
  `references/grill.md` carries the whole doctrine: the interview loop, domain
  awareness, the autonomy sweep and the output contract. No companion skill to
  install, no provider to resolve, no fallback path, no version skew with someone
  else's repo. `grill-me` / `grilling` are gone from the companion matrix,
  the preflight block and every channel's docs.
- **Ported from [mattpocock/skills](https://github.com/mattpocock/skills)** — the
  `grilling` / `grill-with-docs` interview loop and its domain discipline, MIT,
  adapted to this pipeline's flow. `LICENSE` gains a *Third-party* section with
  Matt Pocock's copyright notice covering the three affected files.
- **New: domain awareness during the grill.** The grill now reads the project's
  own `CONTEXT.md` / `CONTEXT-MAP.md` / `docs/adr/` and holds the operator to
  them — challenging terms that conflict with the glossary, sharpening vague or
  overloaded words into canonical ones, stress-testing relationships with concrete
  edge-case scenarios, and surfacing contradictions between the code and what was
  just said. Resolved terms are written to `CONTEXT.md` inline as they land, never
  batched.
- **New: ADR discipline.** An ADR is offered only when a decision is hard to
  reverse **and** surprising without context **and** the result of a real
  trade-off; any one missing, skip it. Files are created lazily, numbered
  sequentially in `docs/adr/`.
- **New templates** `templates/context.md` and `templates/adr.md` — the formats
  those two artifacts follow, shipped on every install channel alongside
  `brief.md`. `references/artifacts.md` now maps `CONTEXT.md` and `docs/adr/` into
  the canonical layout.
- **Validator:** requires `references/grill.md` and all three templates; the
  broken-relative-link check now strips fenced code blocks first, so illustrative
  paths inside examples stop being false failures (verified it still catches real
  broken links outside fences).

## v0.11.0 — 2026-07-27

The intake grill becomes mandatory, autonomy becomes something the grill actively
buys, and the model stops being a hardcoded per-stage tier list.

- **Stage 0 is now MANDATORY — the stage, not a particular skill.** No "clear
  enough task" exemption, no starting stage 1 without a committed,
  operator-confirmed brief (the entry-from-super-ux short-circuit remains the one
  sanctioned bypass, and still demands a scope confirmation). The **provider** is
  what's swappable: `grill-me`/`grilling` when that chain resolves, otherwise the
  orchestrator's own grill loop — both implement the same **grill contract**, and
  the loop is explicitly no longer described as a "fallback".
- **Grill-provider reality documented.** `grill-me` typically ships
  `disable-model-invocation: true` (so the orchestrator can't call it — the
  operator runs `/grill-me`) and is usually a thin wrapper delegating to
  `/grilling`; if that delegate doesn't resolve the chain is dangling and the
  built-in loop runs. The install line was also wrong — corrected to
  `/plugin marketplace add alirezarezvani/claude-skills` →
  `/plugin install engineering-advanced-skills@claude-code-skills`, with
  `npx skills add mattpocock/skills` noted as the upstream origin.
- **New: the autonomy sweep.** The grill no longer only resolves the *task*; a
  mandatory pass walks stages 1→9 and pre-resolves everything that would otherwise
  interrupt the run — docs sources, branch/tracker policy, the test command and
  what "green" means, the lint command, deploy target + release toggle + deploy
  authorization, log/health locations, docs and wiki targets, the model. Each row
  gets an answer or an explicit "stop and ask here"; an unasked question is a
  scheduled interruption. Stages 5–9 read the brief instead of asking.
  `templates/brief.md` gains the matching `## Autonomy` table.
- **Deploy authorization has a hard floor.** The brief can carry a standing
  authorization for the manual stage-7 gate **only if it is specific** (named
  target + named preconditions). A vague "just do everything" does not authorize an
  outward, irreversible action.
- **Model policy replaces model tiering.** One model for the whole run, confirmed
  **once at preflight** instead of a reminder at every stage boundary. Default
  recommendation: *the most capable reasoning model the environment offers* — a
  **tier, not a string**. Vendor ids are gone from everything shipped: they go
  stale as generations ship and the operator may be on another provider entirely.
  Stage configs use provider-agnostic tokens (`default` / `inherit`), resolved at
  runtime; stage-5 subagents are pinned to the confirmed model; an unavailable tier
  degrades honestly instead of blocking.
- **Validator gains four enforced invariants** (each with a CI negative self-test
  proving it can fail): no hardcoded vendor model id anywhere shipped (skill,
  references, cursor rule, command, README); stage `model` must be a
  provider-agnostic token; the intake-grill gate must stay `manual` and declare
  itself mandatory; `templates/brief.md` must keep its autonomy sweep.
- Docs realigned across every channel — SKILL.md, `references/stages.md`,
  `references/model-tiering.md`, `references/companion-skills.md`,
  `pipeline.schema.json`, `pipeline.example.json`, the `/task-pipeline` command,
  the Cursor rule, and the README in both languages.

## v0.10.0 — 2026-07-25

Review pass — doc drift and a distribution defect found by an adversarial audit.

- **FIX: the stage-0 brief template never reached 3 of 4 install channels.**
  `templates/brief.md` sat at the repo root, outside the plugin source, so the
  skills CLI / npx / install.sh installs had no such file while `stages.md` told
  the agent to seed from it. Moved to
  `plugins/task-pipeline/skills/task-pipeline/templates/brief.md` — inside the
  skill dir, so every channel ships it.
- **FIX: stale super-ux chain in `pipeline.example.json`.** Stage 3 still listed
  only `ux-foundation` + `ux-scenarios`; it now runs the current chain
  (`/ux` → `ux-foundation` → **`ux-flows`** → `ux-scenarios` → **`/ux-lint`**),
  matching SKILL.md and `stages.md`. Stage-4 gate now also names `SCR-` screens.
- **FIX: README documented the old chain** in both languages, and recommended the
  skills CLI for Claude Code (which shadows the plugin). Both corrected; multiple
  agents now shown as repeated `--agent` flags.
- Description now opens with "Use when …" per canon. `ux-contract` stamp updated
  v2 → v4. Model tiering moved to the current Opus generation (`claude-opus-5`).
- README gains npm / CI / license badges.

## v0.9.0 — 2026-07-23

Full structural parity with the sibling `super-ux` per the ssheleg skill canon
(make-skill): the Cursor channel and a templates dir were the last gaps.

- **Cursor channel.** New `cursor/rules/task-pipeline.mdc` — a self-contained,
  agent-requested rule (`alwaysApply: false` + a trigger `description`, no external
  links so it survives being copied into any project) that carries the full
  intake-grill + 9-stage discipline and the super-ux recommendation. Install
  globally via `npx skills add ssheleg/task-pipeline --agent cursor --global`, or
  copy per project into `.cursor/rules/`.
- **Templates dir.** New `templates/brief.md` — the stage-0 intake-brief skeleton
  this plugin seeds into `docs/superpowers/specs/…-brief.md` (create-if-absent,
  never overwrite), plus `templates/README.md` mapping template → destination →
  stage. Spec/plan and `docs/ux/*` skeletons remain owned by superpowers / super-ux.
- **Validator + packaging.** The validator now checks every `cursor/rules/*.mdc`
  has `description` + `alwaysApply` frontmatter and that `templates/brief.md`
  exists; `package.json` `files` ships `cursor` and `templates`. All prior gates
  (four-way version sync, config conformance, gate types, release shape, links)
  retained.
- **Docs.** README gains a Cursor install block and an "Updating everywhere" table
  (one channel per agent — the plugin+plain duplicate caveat spelled out);
  `references/artifacts.md` and stage 0 reference the brief template.

## v0.8.1 — 2026-07-23

- Docs consistency: the SKILL.md super-ux intro now lists the full current chain
  (`/ux`, `ux-foundation`, `ux-flows`, `ux-scenarios`, `/ux-lint`) instead of the
  pre-flows subset, matching the stage-3 table and `companion-skills.md`. Wiki
  synced to the current architecture.

## v0.8.0 — 2026-07-23

Project-configurable release automation, super-ux embedding refreshed to its
current chain, a locked artifact structure, a companion-skills preflight, and a
full contradiction sweep.

- **Release automation — project-configurable & individually toggleable.** New
  optional `release` block in `pipeline.schema.json` (master `enabled` toggle,
  `trigger`, project-defined `steps`, `verify` smoke-checks) with the repo's own
  config in `pipeline.example.json`. Reference implementation
  `.github/workflows/release.yml` is **off unless armed** per repo via the
  `RELEASE_ENABLED` variable; when on it validates the tag ↔ manifest version,
  cuts a GitHub release from the CHANGELOG, and smoke-tests `npx` from a clean
  checkout — closing the previously-manual post-deploy gap. Validator shape-checks
  the block and enforces that `enabled:true` ships the workflow.
- **super-ux embedding updated to super-ux's current chain.** The stage-3 UX
  track now walks `/ux` → `ux-foundation` (WHY) → `ux-flows` (flows + `screens.md`,
  Figma frames) → `ux-scenarios` (WHAT) → **`/ux-lint`** (`docs/ux/lint.py`, must
  pass), reflecting super-ux ≥0.17 (flows/screens layers, linter, Figma). The
  linter is wired into stage 7 (lint) and stage 9 (same-change), and stage-4 DoD
  now carries `SCR-` screens alongside scenario IDs.
- **Entry-from-super-ux short-circuit.** When launched *from* super-ux (its `/ux`
  hand-off, UX chain already built), stage 0 detects the existing validated
  chain/plan and **skips the grill + UX rebuild** — it verifies (`/ux-lint`
  green), confirms scope in one line, and resumes at the first stage with real
  work. super-ux skills are treated as idempotent (reuse, never rebuild).
- **Companion-skills preflight.** New `references/companion-skills.md`: a matrix
  of what powers each stage (superpowers, super-ux, grill-me, context7,
  wiki-update) with install lines and a preflight recommendation block emitted
  before stage 0, so the operator can arm the full flow up front. super-ux install
  lines are surfaced the moment a UI task is detected.
- **Locked artifact structure.** New `references/artifacts.md` fixes the canonical
  `docs/superpowers/{specs,plans}` + `docs/ux/*` layout, the stage→artifact map,
  and this repo's own structure — so every stage writes to the same place.
- **Contradiction sweep.** Manifest descriptions (marketplace/plugin/package) and
  the "9 stages" wording in README + SKILL.md now account for stage 0; the v0.1.0
  spec/plan carry *historical snapshot* banners; model tiering marks 0–4 Fable;
  `conventions.md` covers the super-ux linter and the release block.

## v0.7.0 — 2026-07-23

Front-loaded **intake grill** (stage 0) + super-ux promoted to a recommended,
auto-detected workflow for any user-facing task.

- **New stage 0 — Intake grill (Fable, manual gate).** Before any technical work,
  the pipeline interviews the operator relentlessly — one question per turn, a
  recommended answer with each, exploring the codebase/docs before asking — until
  every decision branch is resolved and locked into a committed **task brief**
  (`docs/superpowers/specs/…-brief.md`). This expands a one-line request into a
  complete input so stages 1→9 run autonomously (only the built-in gates pause).
  Inspired by [Matt Pocock's grill-me](https://github.com/mattpocock/skills);
  uses the `grill-me` / `grilling` skill if it resolves, else a built-in grill
  loop (no hard dependency). The 5 grill rules + stopping condition are embedded
  in `references/stages.md`.
- **super-ux recommended for ANY user-facing task.** The stage-0 grill detects a
  UI surface (web/mobile/CLI/TUI) early and surfaces super-ux immediately: **use
  it if installed**, otherwise print the install line on the spot
  (`/plugin marketplace add ssheleg/super-ux` → `/plugin install super-ux@super-ux`,
  or `npx skills add ssheleg/super-ux`). The stage-3 UX track (`/ux` →
  `ux-foundation` CJM → `ux-scenarios`) is unchanged; the spec gate still requires
  it for UI tasks.
- **Docs synced:** SKILL.md gains the intake overview, a strengthened super-ux
  block (recommended / use-if-installed / install-now) and an optional grill-me
  note; stages table + `pipeline.example.json` gain stage 0; model tiering marks
  0–4 as Fable; the `/task-pipeline` command and README (EN + RU) describe the
  grill-first flow.

## v0.6.0 — 2026-07-23

Typed gates + generic pipeline contract (merged the good ideas from the `os`
branch onto main, **keeping** the v0.5.0 UX track, the npm installer, and CI).

- **Typed gates:** every gate is now tagged `auto` (the orchestrator verifies the
  check itself, pass/fail) or `manual` (wait for the operator's explicit go).
  SKILL.md gained a **Type** column; `stages.md` tags each gate; SKILL.md's
  *How to run* spells out honoring the type (an auto gate never substitutes for a
  required manual approval). Default assignment: 2/3/7 manual, the rest auto.
- **Generic config contract:** new **`pipeline.schema.json`** (universal contract —
  ordered `stages[]`, each with `skills[]` + `gate{type,check}`; no fixed stage
  count, no baked-in skills) and **`pipeline.example.json`** (this plugin's own
  9-stage flow as config, UX track included). New *Bring your own skills* section:
  a host project copies the example to `pipeline.json` and rewrites it with its
  own stages/agents/gate-types.
- **Validator:** checks the schema is well-formed and the example conforms — a
  dependency-free shape check (states unique, `skills[]` non-empty, `gate.type` in
  {auto,manual}, `gate.check` present) plus a full `jsonschema` pass when the
  library is available. All prior checks (four-way version sync, command
  frontmatter, relative links, npm bin) retained.
- **Retained from main (not regressed by the merge):** the super-ux UX track
  (stage-2 UI detection, stage-3 `/ux`→`ux-foundation` CJM→`ux-scenarios`,
  scenario IDs in stage-4 DoD), `bin/task-pipeline.js` + `package.json`, and the
  CI workflow with its negative self-test.

## v0.5.0 — 2026-07-20

UX track: scenario-first design for user-facing tasks, built on
[super-ux](https://github.com/ssheleg/super-ux).

- **Stage 2 (Brainstorm)** now includes a mandatory **UI detection** check —
  records whether the task touches a user-facing surface (web/mobile/CLI/TUI);
  the verdict arms the UX track and is part of the stage gate.
- **Stage 3 (Spec)** gains a conditional **UX track that runs before the spec**
  (and therefore before any plan): `/ux` setup check → `ux-foundation`
  (personas, JTBD, **customer journey maps**, user stories) → `ux-scenarios`
  (usage scenarios drafted + validated per ux-contract v2, traced to
  foundation). Spec must embed the UX layer: scenario IDs, CJM stages served,
  applicable UX patterns/quality bars. Gate extended accordingly; super-ux
  missing on a UI task → install instructions + stop.
- **Stage 4 (Plan)** gate extended: UI tasks name the scenario ID(s) they
  implement; DoD includes satisfying them.
- README (EN + RU): UX track section; super-ux added to prerequisites.

## v0.4.0 — 2026-07-19

npm installer.

- **`bin/task-pipeline.js`** — zero-dependency Node installer CLI (mirrors
  `install.sh`: skill → `~/.claude/skills/task-pipeline`, command →
  `~/.claude/commands/`; idempotent, overwrite only behind `--force`).
- **`package.json`** — package name **`task-pipeline-skill`** (unscoped
  `task-pipeline` is taken on npm); bin command stays `task-pipeline`;
  `files` whitelist ships `bin` + `plugins`. Works without npm publish via
  `npx github:ssheleg/task-pipeline`; after publish also `npx task-pipeline-skill`.
- **Version sync is now four-way** (marketplace.json, plugin.json,
  package.json, CHANGELOG top entry) — validator enforces, plus checks the
  bin entry resolves and the files whitelist ships the skill sources.
- **CI:** `node --check` + a functional install run (fresh → rerun-skip →
  `--force`) against a fake `$HOME`.

## v0.3.0 — 2026-07-19

Packaging/tooling alignment with the ssheleg skill-repo canon (make-skill).

- **CI:** `.github/workflows/validate.yml` runs the structural validator on every
  push/PR, plus a **negative self-test** — corrupts a copy of the repo and expects
  the validator to FAIL (a validator that can't fail is decoration) — and a
  `bash -n` syntax check of `install.sh`.
- **Validator hardened:** now also enforces command frontmatter
  (`description` + `argument-hint`), **CHANGELOG top-entry version sync** with the
  manifests, and resolution of every relative markdown link in the repo.
- **`install.sh` is idempotent:** reruns skip already-installed skill/command;
  destructive overwrite only behind `--force` (never silently `rm -rf`s an
  existing install).
- **`/task-pipeline` is an idempotent entry point:** detects an existing pipeline
  TaskList and resumes from the first incomplete stage instead of restarting.
- **README:** added the `npx skills add ssheleg/task-pipeline` install path
  (vercel-labs skills CLI, 70+ agents) and a closing Russian section.

## v0.2.0 — 2026-07-18

- Added a dedicated **Tests** stage (new stage 6, model Opus) between Dev and
  Lint/deploy: writes tests for new functionality, updates/repairs existing tests
  touched by the change, and adds edge-case + failure-path coverage.
- Hard **full-suite-green gate before deploy** — the deploy stage now requires both
  lint clean and the whole suite green; never advances on a red or partial run.
- Pipeline grew 8 → 9 stages; deploy/post-deploy/docs renumbered 7/8/9. Model
  tiering: Fable 1–4, Opus 5–6, inherit 7–9. Docs/tables/references synced.
- Added a real `/task-pipeline` slash command (`commands/task-pipeline.md`);
  `install.sh` now installs it to `~/.claude/commands/` alongside the skill so the
  command works for the plain-skill path too.
- Validator hardened: enforces marketplace↔plugin.json **version sync** and the
  presence of the command file.

## v0.1.0 — 2026-07-18

Initial release.

- Thin orchestrator skill that runs a task through 8 gated stages (docs study →
  brainstorm → spec → plan → subagent build → lint/deploy → post-deploy log check
  → docs/wiki sync), built on the [superpowers](https://github.com/obra/superpowers) skills.
- Hybrid distribution: Claude Code plugin/marketplace + plain `~/.claude/skills` copy.
- Soft per-stage model tiering (Fable stages 1–4, Opus stage 5, inherit 6–8) — reminder only.
- Generic-portable: stages 6–8 read the host project's `CLAUDE.md` conventions with detection fallbacks.
- Structural validator (`test/validate.py`); spec + plan under `docs/superpowers/`.
