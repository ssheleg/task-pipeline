# Verification — task-pipeline

## Shipped state — v1.134.0 (2026-12-05: a later rotation archives only its own stamps and links the earlier block; B-316)

`scripts/retro_budget.py migrate --write` no longer copies already archived stamps again: a later rotation's block holds
its own stamps and a `Continues:` link per earlier block, and `verify` follows every link. Evidence:
`test/audit_regressions/diet_retro_budget.py`, case `B-316: a later rotation archives only its own stamps and links the
earlier block`, red on `main` `c33d946` (`an already archived stamp was archived again`) and green on this tree with
the whole suite (`all green`), its negative control included. `npm test` runs on the Mac Studio in its build slot; the
command, exit code and SHA are recorded in the release PR.

## Shipped state — v1.133.0 (2026-12-04: the owner's task cycle in the stages)

Doctrine only, no new guard: the entry check (stage 0), *Mockups live in Figma* (design review), A/B by traffic and the
release planned whole (stage 4), production by the direction lead's recorded decision (stage 7), the PDF report at the
end (stage 10). Source: owner order 2026-12-04, fabric-workspace `knowledge/authority.md`, task cycle section. Evidence:
the five reference files in the release PR; `test/validate.py` PASS on its head; the suite's command, exit code and SHA
are recorded in the release PR.

## Shipped state — v1.132.0 (2026-12-03: a long test run asks for the build slot itself, stops when its session is gone, and clones its copies; B-332, B-334)

`test/negatives.py` and `test/certify_mutations.py` call `resource_guard.heavy()` through `test/run_lifeline.py` before they
lock or copy anything, and watch their lineage while they run. `test/lifeline_test.py` holds both halves (22 cases,
in `npm test` and `npm run test:all`): admission on the simulated shared host inside and outside the slot and on
another host, the lineage reading as pure cases, and real processes for a dead parent, a dead session above a live
wrapper and a live-session control. `test/negatives.py` makes every case's copy a clone through
`test/cheap_copy.py` (B-334, first half); `test/cheap_copy_test.py` holds it (17 cases), and the write volume
before and after is measured in the release PR. `npm test` runs on the Mac Studio in its build slot; the command, exit code and
SHA are recorded in the release PR.

## Shipped state — v1.131.2 (2026-12-04: the last four living Russian lines leave the system text (order 72185b98))

Comment and test-source text only; no behaviour changes. Evidence: `python3 tools/lang/cyrillic_scan.py check .` printed
4 lines on `main` at `5f7b450` (`cycle_guard.py:549-551`, `test/spec_protocol_test.py:649`) and exits 0 on this tree;
`python3 test/spec_protocol_test.py` PASS, 37 cases, including `the_plan_announces_what_the_spec_exceeded`, which
builds the Russian heading from the escaped string.

## Shipped state — v1.131.1 (2026-12-04: a copy that only inherited a committed run ledger stays clean, so Switchboard can remove it)

`ledger.py hook` and `memory-nudge.sh` write nothing into a `.task-pipeline/run.md` that git tracks and the working
tree has not changed, and the nudge's markers live in the git dir (DEC-0008). Evidence: `test/ledger_test.py` cases
`l2_an_inherited_ledger_takes_no_event`, `l2_a_changed_tracked_ledger_still_takes_events`,
`l2_an_owned_tracked_ledger_still_takes_events`, `l2_an_ignored_ledger_is_written_as_before`,
`l2_a_hidden_change_is_still_a_change`, `l2_a_slow_git_never_costs_the_line`, `l2_a_dispatch_worktree_stays_clean`; `test/memory_nudge_test.py` (inherited, marker, two-ledger and linked-hook cases).
Each new case ran red before its fix.

Tagged: annotated `v1.131.1` (object `ad145cb`) on merge commit `a014673` of Forgejo PR #211; `git ls-remote origin`
resolves `v1.131.1^{}` to `a014673` (read 2026-12-04). `git diff bd8a97f a014673` is empty, so the PR head's chain
(exit 0 on `ba09f95`, docs-only `bd8a97f` on top, `validate.py` PASS) covers the tree. Forgejo release 4240. Checked on
real data: a sparse clone of `kira-agent`'s committed unowned ledger, SessionEnd with the v1.131.0 hook gives
` M .task-pipeline/run.md`; with v1.131.1, `git status --porcelain` is empty. The suite ran on the Mac Studio as the `npm test` chain without the build-slot wrapper, because the
Studio's stop crane refuses the slot under 25 GB free; the command, exit code and SHA are in the release PR.

## Shipped state — v1.131.0 (2026-12-03: decision origin and the Exceeded block, order 807; tagged from the maintainers' machine while hosted CI is under the account's billing lock)

`spec_protocol.py check` refuses Decisions rows without origin, by, when and why, and a better option found by research
without `## Exceeded`; `gate --plan` refuses a plan that does not repeat the block. Evidence: `test/spec_protocol_test.py`
cases `a_decision_names_its_origin`, `a_better_option_found_by_research_owes_the_exceeded_block`,
`nothing_better_found_owes_no_exceeded_block`, `the_plan_announces_what_the_spec_exceeded`. The full suite runs on the
Mac Studio; the command, exit code and SHA are recorded in the release PR.

## Shipped state — v1.130.0 (2026-12-03: the spec-only tier, re-cut onto main 1.129.0 from GitHub PR #197 where it was v1.117.0, then main 1.129.1 merged in)

Tagged: annotated `v1.130.0` (object `5e3417f`) on merge commit `e97074e` of Forgejo PR #206, on Forgejo and GitHub
(`git ls-remote origin` and `git ls-remote github` both resolve `v1.130.0^{}` to `e97074e`, read 2026-12-03 18:50Z).
Run: the hosted release workflow is off since the move to Forgejo (order 722), so there is no release run; the
PR head's `npm test` EXIT 0 covers the tree (`git diff 7f11988 e97074e` is empty). npm: `npm view
task-pipeline-skill version` reads `1.114.0`, so this version is not on npm. The family pin is the hub's
(branch `pin/task-pipeline-1.130.0-r2`, `ebcc66d`, board thread 7571fe93).

`scripts/model_policy.py` (record, stage-entry, check) with `test/model_policy_test.py` (19 cases over fixture
transcripts and API answers); `graph.py certify` refuses an off-policy ledger before writing (three new cases in
`test/graph_test.py`); `plan_audit.py --models` refuses a stage map on the spec-only tier (its self-test); `meanings.py
write` books the served model (`test/spend_test.py`). The gate command, machine, exit code and SHA are recorded in the PR.

## Shipped state — v1.129.1 (2026-12-03: 1.129.0's code and doctrine carried to GitHub; B-330 and B-331 reworded; not on npm while its publish waits on the owner's one-time code)

No skill text, guard, script or test changes from 1.129.0. The 1.129.0 tag stayed on Forgejo because the mirror's IP
gate held the diff to the public repository: rows next to the new backlog rows matched its private store. The two new
rows are rewritten in plain words and moved to the top of the open table, so the published hunk no longer borders
them. Checks: `ip_gate.py scan --destination public:github.com/ssheleg/task-pipeline` over the diff from GitHub's `main`
to the release head passes on the Studio's gate; `npm test` runs on the Mac Studio in its build slot, and the command,
exit code and SHA are recorded in the release PR. The full suite of the same code passed for 1.129.0.

## Shipped state — v1.129.0 (2026-12-03: the task's watcher, order 687, and the Studio slot guard, order 705; tagged on Forgejo only, at `6206a2a`; never reached GitHub or npm, superseded by v1.129.1)

`references/continuity.md` *The task's watcher* and the stage 0 binding in `references/stages.md` are held by `test/validate.py` G3 and negative 564 (`test/negatives/564-the-task-watcher-binding-may-not-be-dropped.sh`). The Studio slot guard (order 705), `resource_guard.py heavy`, is held by 8 cases in `test/design_gate_test.py`, the `package.json` check in `test/validate.py` and negatives 565 and 566. The checks run on the PR head (`npm test`, `npm run test:all`) are recorded with their exit codes and SHA in the PR.

## Shipped state — v1.121.2 (2026-12-02: README's X link is the profile; tagged from the maintainers' machine while hosted CI is under the account's billing lock)

README's link to @sshlg93 points at `https://x.com/sshlg93` instead of `x.com/intent/follow` (owner order of
2026-12-02, relayed by the Fabric CEO); no link to the intent remains (`git grep -n 'https://x\.com/intent'` prints nothing). No skill text,
guard or script changes. The full suite (`npm run -s test:all`) runs on the Mac Studio through its build queue; the
command, exit code and SHA are recorded in the release PR.

## Shipped state — v1.121.1 (2026-12-02: the installer's routing step runs the installed launcher with node, never npm; order 698; tagged from the maintainers' machine while hosted CI is under the account's billing lock)

W-26 (#212): `cycle_guard.py plan check` refuses a step marked `harness_change` that plans fewer than 3 reruns, and
`audit` finds a harness change whose reruns were fewer than 3 or whose last 2 were not clean; the W-26 cases live in
`test/cycle_guard_test.py`. The cycle guard's Codex round 1 fixes (#207) and the no-CI merge rule (#204) ride along.
B-375 (#206, first tagged in `v1.120.0`): `git grep -F` finds "no docs", "on my word", «без доков», «на словах» at
`plugins/task-pipeline/skills/evidence-docs/SKILL.md:76` and "no diagnosis", «без диагностики» at
`plugins/task-pipeline/skills/project-audit/SKILL.md:58`; the descriptions are unchanged. The `v1.120.0` tag's own
tree fails `test/validate.py` (its retro declaration landed after the tag, #210), which is why this version, not
that tag, goes to npm. The checks run on the tagged tree (`npm test`, `npm run test:all`) are recorded with their
exit codes and SHA in the release PR.

## Shipped state — v1.120.0 (candidate 2026-11-29: the cycle guard, #cycle-v2, lane L2; not tagged, not on npm; v1.115.0 to v1.119.0 are claimed by open PRs #192 to #199, so the release order is the train's; tag, run and npm version are added once shipped)

`scripts/cycle_guard.py` aligned to the cycle v2 spec, revision 3 (sections 3 and 7, WP-1): `plan check|freeze|amend`,
`authorize`, `record` (`--event`, `--import`), `release`, `gate`, `audit`, `status --json`, with
`test/cycle_guard_test.py` (99 cases over `test/fixtures/cycle_guard/`). `python3 -m unittest test/cycle_guard_test.py`
prints `OK` (99 tests); the WP-13 acceptance command, `cycle_guard.py authorize --dir test/fixtures/cycle_guard/min --step
X ... --dry-run`, prints `refused: W-1 step X is not in the frozen plan` with exit 3 and writes nothing (a test
compares the fixture's bytes before and after). The first draft of this PR (163 cases, three blind rounds: 10, 5 and 5
blocking items) had another CLI and was replaced; its findings (NaN amounts, abbreviated flags, torn or non-UTF-8
state files, a refused record still counted) are kept as cases of the new suite. `npm test` green on the Mac Studio.

## Shipped state — v1.119.0 (candidate 2026-11-29: one run ledger per run, owned by one session, #cycle-v2 lane L1; not tagged; merged and released by the release train after v1.115.0 to v1.118.0, which adds tag, run and npm version once shipped)

- Branch `fix/ledger-per-run-cycle-v2`, built and tested on the Mac Studio. The checks run on it are listed in its PR
  and in `docs/HANDOFF.md`. Plan and spec: `docs/evidence/plans/2026-11-29-cycle-v2-l1-ledger.md`.

## Shipped state — v1.114.0 (shipped 2026-11-23: tag v1.114.0 on 14a6cf0, release run 45276162070 release and publish success, npm task-pipeline-skill 1.114.0)

- PR #188 squash-merged as `14a6cf0` (tree equal to the checked branch head); its PR checks were green, and `test:all` ran
  green on the Mac Studio (539 negative guards, with jsonschema and pyyaml in a scratch venv). The A/B record is
  `docs/research/2026-11-23-model-budget-ab/`. The family pin moves in sshlg-skills 1.92.3 (ssheleg/sshlg-skills#358).

## Shipped state — v1.113.1 (shipped 2026-11-23: tag v1.113.1 on 0cbced0, release run 45252420742 success, npm task-pipeline-skill 1.113.1; v1.113.0 tagged on 26bb446 was refused by release run 45238108083 over a squashed branch commit cited here and never reached npm; the consilium; carries v1.112.0 and v1.112.1, refused by their release runs and never on npm)

`scripts/consilium.py` (panel, review, decide, check, `--judge-only`) with `test/consilium_test.py` (21 cases against a
local fake endpoint); `references/consilium.md`; the council named in `spec-protocol.md` (M and L) and `gates.md` (the
default judge); `assets/consilium.example.json` names roles, never models. `npm test` all green on the branch before the
release edits (its commits were squashed into `26bb446`); the documentation gate's foreign-commit citation fixed (`docs/evidence/backlog.md:142`).

## Shipped state — v1.112.1 (candidate 2026-11-23: the v1.112.0 change plus its retro declaration; v1.112.0 tagged on ec4bd15, release run 45116896034 refused it, not on npm; tag, run and npm version of v1.112.1 are added once shipped)

`scripts/design_gate.py panel` reads the experience level that opens each needs line; `test/design_gate_test.py` five new
cases (levels pass, one novice fails, a portrait without its level fails, no levels warns, the unfilled template line is not a
level); `agents/design-tester.md` question block within the prompt-lint word baseline. Thirteen blind review rounds over the
three sibling changes; rounds 12 and 13 found no blocker.

## Shipped state — v1.111.0 (shipped 2026-11-22: tag v1.111.0 on 2882775, release run 45029538413 release and publish success, npm task-pipeline-skill 1.111.0)

`scripts/task_prompt.py` and `hooks/task-prompt-nudge.sh`; `test/task_prompt_test.py` 13 cases,
`test/task_prompt_nudge_test.py` 11 cases; the corpus run is `docs/reports/2026-11-22-task-prompts/`.

## Shipped state — v1.110.0 (shipped 2026-11-22: tag v1.110.0 on 478dce5, release run 44985031524 release and publish success, npm task-pipeline-skill 1.110.0)

The spec's author is the session's own model (`references/model-tiering.md`,
`references/spec-protocol.md` → *The loop*); `scripts/spec_protocol.py loop`.
`test/spec_protocol_test.py` 24 cases, the two new ones red on 1.109.0's code.

## Shipped state — v1.109.0 (shipped 2026-11-21: tag v1.109.0 on bd3f50f, release run 44912854373 release and publish success, npm task-pipeline-skill 1.109.0)

`research validate` records the author's family with a warning (`scripts/spec_protocol.py`);
`test/spec_protocol_test.py` 22 cases, the family case red on 1.108.0's code; `test/validate.py`
and `test/prompt_lint.py` PASS. The dossiers' pre-registration commits (31cb01a, f17d94a) are kept
at `refs/archive/2026-11-21/feat-b175-refutation` because the squash merge orphaned them.

## Shipped state — v1.108.0 (shipped 2026-11-21: tag v1.108.0 on b707dde, release run 44880693811 release and publish success, npm task-pipeline-skill 1.108.0)

`research validate` in `scripts/spec_protocol.py`. `test/spec_protocol_test.py` 22 cases in
`npm test` (three against a local fake endpoint), each new rule watched red under a planted
mutation; `test/validate.py` and `test/prompt_lint.py` PASS. The dossiers' pre-registration commits (31cb01a, f17d94a) are kept
at `refs/archive/2026-11-21/feat-b175-refutation` because the squash merge orphaned them.

## Shipped state — v1.107.0 (shipped 2026-11-21: tag v1.107.0 on 631b541, release run 44873711880 release and publish success, npm task-pipeline-skill 1.107.0)

The spec protocol (`scripts/spec_protocol.py`, `references/spec-protocol.md`).
`test/spec_protocol_test.py` 19 cases in `npm test`, each rule watched red under a planted
mutation; `test/validate.py` and `test/prompt_lint.py` PASS. The tag, release jobs and the npm
readback remain pending; this header declares the version, not a shipped state.

## Shipped state — v1.106.0 (shipped 2026-11-21: tag v1.106.0 on efde6c6, release run 44869482142 release and publish success, npm task-pipeline-skill 1.106.0)

The documentation graph's starter pack (`scripts/docgraph.py`, `references/doc-graph.md`) and the
hidden refactoring. `test/docgraph_test.py` 18 cases in `npm test`. `npm test` on 2026-11-21 ran in
three parts on this branch: the full chain failed once on `test/backlog_sources_test.py`'s 10-second
bound (10.1 s at load average 165), which passed alone (330 cases); the rest of the chain passed
(lessons 431, waves 143, docgraph 18, `install_test.sh`, audit regressions) after `SKILL.md` was
restored under `diet_proportional.py`'s 16 650-byte bound; `test/validate.py` and
`test/prompt_lint.py` PASS on the final tree. The tag, release jobs and the npm readback remain
pending; this header declares the version, not a shipped state. This version also carries the 1.105.2 change
(PR #172): `hooks/run-lifecycle.sh` separates the fields of its `event:` lines with ` - ` instead
of an em dash (board request 9d0eeb27).

## Shipped state — v1.105.1

evidence-docs and project-audit descriptions restored to their 1.104.3 text so the family's
description total stays under the hub's ceiling. Published: `npm view task-pipeline-skill version`
answered 1.105.1 on 2026-11-20.

## Shipped state — v1.105.0

The pipeline's prompts rewritten to Anthropic's current prompting practices: PR #170 squash-merged
as `a4eaee0`, tag `v1.105.0`, release run 44021491647 success (release and publish jobs), `npm view
task-pipeline-skill version` read 1.105.0 on 2026-11-17. The practices, specs and baseline are in
`docs/reports/2026-11-16-anthropic-prompting/`.

## Shipped state — v1.104.3

v1.104.2's payload, released again because the tag `v1.104.2` was never published: its
release run 43537193623 failed only at `npm run test:docs`, which read the board finding id
6580c2ff, then written in backticks in the v1.104.2 section below, as a commit a clone
could not follow. The id is now plain text, as CHANGELOG writes it. The tag, release jobs
and the npm readback remain pending; this header declares the version, not a shipped state.

## Shipped state — v1.104.2 (tag pushed; NEVER PUBLISHED, superseded by v1.104.3)

Two board findings of 2026-11-11: `retro_budget.py migrate` crashing on a Run stamps table
when loose prose also moves (6580c2ff), and `hooks/run-lifecycle.sh` appending to a ledger
after acceptance (a6a2f281). On branch `fix/board-findings-2026-11-11`; each fix has a case
that fails on v1.104.1 (`diet_retro_budget.py`, the case for board finding 6580c2ff;
`release_gate_test.py`, "a run closed at acceptance takes no subagent or compaction
line"). The tag was pushed and both release runs failed (43528514399 hung and closed
`failure`; 43537193623 failed at `test:docs`); nothing reached npm.
The payload ships as v1.104.3.

## Shipped state — v1.104.1 (source candidate; NOT SHIPPED yet)

The 2026-11-11 audit fixes (preflight as a notice, triage first, the gap check, the closing
statement, the host's finish line and standing grants, companion install lines, the audit-fix
description, `audit.py --prior`, no em dash in templates and printed strings) are on branch
`fix/audit-1111` with the local gate run on the candidate source. Merge, tag, release jobs and
the npm readback remain pending; this header declares the version, not a shipped state.

## Shipped state — v1.104.0 (source candidate; NOT SHIPPED yet)

The AI-native change (`references/agent-surface.md`, the actor branch at stage 0, the `agent`
tier in `scripts/graph.py`, `agents/agent-tester.md` and `agents/verifier-agent.md`,
`short_path.py --agent-facing`) is on branch `feat/ai-native-1109` with the local suite run on
the candidate source. Review, merge, tag, release jobs, npm payload and installed readback
remain pending; this header declares the version, not a shipped state.

## Shipped state — v1.103.1

v1.103.1 was read shipped on 2026-11-07: release run 42366771853 success (the publish job passed on its
re-run at 15:19 UTC, after the operator set the npm trusted publisher with the permission `npm publish`;
hub board row B-325), GitHub release `v1.103.1`, `npm view task-pipeline-skill version` 1.103.1.

v1.103.1 ships the intake split: `references/intake-split.md`, stage 0 phase 1a, and
`scripts/backlog_sources.py --discover` (`test/backlog_sources_test.py` 40 → 330 cases; read back
over 156 git repositories under the operator's `~/DATA`). Its card:
`docs/evidence/specs/2026-11-06-v11031-release-impact.md`.

v1.102.4 was read shipped on 2026-11-06: release run 40666772831 success (2026-10-28), GitHub
release `v1.102.4`, `npm view task-pipeline-skill version` 1.102.4.


v1.102.4 ships hub board row B-310 in `hooks/release-gate.sh`, `hooks/gate-observer.sh` and
`hooks/memory-nudge.sh`: 3 processes per Bash call in a project with no run (was 18), 11 with one
(was 23), verdicts unchanged (`test/release_gate_test.py` 74, `test/memory_nudge_test.py` 43). Its
card passes the checker: `docs/evidence/specs/2026-10-28-v11024-release-impact.md`.

v1.102.3 was read shipped on 2026-10-28: release run 40528794932 success, GitHub release
`v1.102.3`, `npm view task-pipeline-skill version` 1.102.3.

v1.102.3 ships B-258 and B-246 in `retro_budget.py migrate` (`test/audit_regressions/diet_retro_budget.py`,
seven new cases, six red on 1.102.2) and B-211's task-pipeline part in `hooks/build-gate.sh` and
`hooks/hooks.json` (`test/release_gate_test.py`, four new checks, two red on 1.102.2), and B-84's three
trigger phrases (`evals/task-pipeline.evals.json` TRIG-13 to 15). Its card
passes the checker: `docs/evidence/specs/2026-10-27-v11023-release-impact.md`.

v1.102.2 was read shipped on 2026-10-27: release run 40245813429 success, GitHub release
`v1.102.2`, `npm view task-pipeline-skill version` 1.102.2.

v1.102.2 republishes v1.102.1, whose release run refused the tag for a missing retro
declaration. Its card passes the checker: `docs/evidence/specs/2026-10-25-v11022-release-impact.md`.

v1.102.1 trims the three skill descriptions to the family's 300-character budget (hub board row
B-255 (a)): task-pipeline 388 to 294, project-audit 401 to 295, evidence-docs 397 to 283, hub
measure. No doctrine or script changes. Its card passes the checker:
`docs/evidence/specs/2026-10-25-v11021-release-impact.md`.


v1.102.0 adds the release impact card (`scripts/release_impact.py`, `test/release_impact_test.py`
47 cases) and B-155 (negative 550). Its own card passes the checker:
`docs/evidence/specs/2026-10-24-v1102-release-impact.md`.


v1.101.2 added the family member gate (`test/audit_regressions/family_gate_member.py`) and
B-156's cleanup fix in `test/lessons_test.py` (431 cases).


v1.101.1 added B-153: the release gate's python3-failure fallback matches command shapes, not
words (`test/release_gate_test.py`, 67 checks).


v1.101.0 added cancel parity on subscription surfaces (`design_gate.py report --subscription`)
and the locals/tourists panel rule (`test/design_gate_test.py`, 91 cases), and B-151, one
rotation line per archive (`test/audit_regressions/diet_retro_budget.py`, two new cases).


v1.100.0 added the design-review gate: `agents/design-tester.md`, `scripts/design_gate.py` and
`scripts/resource_guard.py` (`test/design_gate_test.py`, 75 cases), the tester's browser block,
and `run.finish.maxAgents` read by `waves.py finish` (`test/waves_test.py`, 143 cases).

v1.99.1 adds B-149: `retro_budget.py` measures and migrates a retro whose floor is a numbered
list and list stamps (`test/audit_regressions/diet_retro_budget.py`, seventeen new cases).
v1.99.0 added PR #125 (`056f9db`): the lesson index fixes of release iteration 1, fix cycles 6 to 18.
The rows below still describe v1.98.0 and earlier; none is re-verified by this release.

The WebKit-first engine order (`DEC-0007`; `references/browser.md` → *Engine order*,
`companion-skills.md`, stages 5/6/8, `tdd.md`, guard `P3-G0d` with negative 463) is on
a draft PR. `--browser webkit` was read from `npx @playwright/cli@latest open --help`
(0.1.22) and `npx @playwright/mcp@latest --help` (0.0.83) on 2026-10-16; no WebKit
page was opened for this change. Review, integration, tag, release jobs, npm payload
and installed readback remain pending.

## Shipped state — v1.96.0 (source candidate; NOT SHIPPED yet)

The finish-line change (`references/finish-line.md`, `waves.py finish`, guards
FL-G1..FL-G7) is on a draft PR with focused suites and the complete local suite run
on the candidate source. Review, integration, tag, release jobs, npm payload and
installed readback remain pending. Historical confirmation cells are unchanged; the
version declaration is not a shipped-state assertion.

## Shipped state — v1.95.0 (source candidate; NOT SHIPPED yet)

The [FW07 composition receipt](runs/2026-10-13-fw07-composition/README.md)
binds reviewed stage/checkpoint/helper slices, shared scratch coordination and
focused checks. Complete candidate validation, accepted tagged-source validation,
release jobs, npm payload and installed readback remain pending. Native host/model
quality and billed-token savings are NOT_RUN. Historical confirmation cells are
unchanged; the future version declaration is not a shipped-state assertion.

## Shipped state — v1.94.1 (release target; NOT SHIPPED yet)

The [repair packet](runs/2026-10-13-release-1941/README.md) records the failed
v1.94.0 release and bounded local candidate validation. Publication, final accepted
source full validation and installation remain pending. The historical candidate
header below does not override this state; no completed run stamp is added.

## Shipped state — v1.94.0 (release target; NOT SHIPPED yet)

This version header binds the candidate artifact for the release validator. It does
not certify publication: the latest published release remains v1.93.3. Current
source evidence is linked below; exact final-head, release and installed receipts
are still pending. Earlier verification rows are preserved without new stamps.

## Current evidence boundary — 2026-10-13

Published v1.93.3 and the accepted release-iteration feature are separate states.
The current entry is [HANDOFF](../HANDOFF.md); [feature integration evidence](runs/2026-10-13-feature-integration.json) binds the latest accepted PR119 candidate, its real hosted jobs and feature merge.
The [R07–R16 map](runs/2026-10-13-r07-r16-acceptance.md) separates source checks from missing live-service acceptance. A new release remains pending.

The historical rows below retain their original confirmation fields. A `never`
cell means that row was not stamped by its original recording run; the adjacent
reported test narrative is not independent confirmation and does not certify a
newer source. Current receipts above take precedence for their named source and
scope. No blanket re-certification or installed/model-quality claim is made.

## Shipped state — v1.93.3 (2026-10-12; a patch to wave 2 from a re-certification reading and an independent observer)

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| FIX-evidence | the seven wave-2 commit references are backticked again and declared in a `docgate:known-dead` marker in `retro.md`, with the reason and `git fetch origin pull/109/head`; the deleted branch name is gone | `npm run test:docs` refused all seven with the backticks restored and no marker (twelve lines: "resolves but is NOT reachable from HEAD", "does not resolve"); with the marker it printed `ok: every commit reference in docs/evidence resolves AND is reachable from HEAD`; `git merge-base --is-ancestor <sha> 7357522` held for all six PR #109 SHAs | **never** |
| FIX-R11-retry | a retried handoff keeps its idempotency key across `gate:`, `stage:` and `unavailable` lines; a recorded offer moves it | `test/stage_checkpoint_test.py` `case_handoff_retry_ignores_unrelated_appends`, watched failing on the old key (`FAIL: a gate line appended between retries does not make the retry a new offer`) before the fix; 58 cases pass after | **never** |
| FIX-R13 | `scripts/backlog_sources.py` reads `docs/backlog-sources.json`: the harvest list, refusals with reasons (exit 1), undeclared sources as findings (exit 3), discovery when absent | `test/backlog_sources_test.py`, 31 cases on fixture repositories; four mutations of the script (symlink check, finding exit code, status-column rule, duplicate rule) each failed it; the script exited 0 on all 22 manifests in the operator's checkouts | **never** |
| FIX-R16 | the release approval mode is tested: schema enum, example, doctrine | `test/release_approval_test.py`, 20 cases under `jsonschema` 4.26.0; a schema enum widened with `auto` and a doctrine line that assumes `checks` each failed it. No script reads the mode, so no reader is tested | **never** |
| Gate | the suite a release runs, minus the negatives CI shards | with a local tag `v1.93.3` on the release commit (deleted afterwards), `npm run test:all` without `python3 test/negatives.py` exited 0 in 380 s: `PASS: task-pipeline structure valid` (3 unlooked, none about release stamps), `graph.py` 166 cases, `stage_checkpoint.py` 58, `backlog_sources.py` 31, release approval 20, `memory-nudge.sh` 14, `OK: documentation gate`, `all green`. A fresh fetch of the branch alone resolves none of the seven declared SHAs, and with the marker removed the gate fails. The 438 negatives run in CI's eight shards | **never** |

## Shipped state — v1.93.2 (2026-10-12; released, npm 1.93.2; v1.93.0's payload — the v1.93.0 and v1.93.1 tags published nothing)

Integration wave 2: the negative self-tests leave the workflow and run in eight shards;
temp state leaves with the run; budget, packet id, task sources, approval mode, the
Fabric contract fixture and Observatory continuity.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| R08-move | the 433 negative self-tests and 15 property checks as `test/negatives/NNN-<slug>.sh`, the workflow's `run` values byte for byte; `validate.yml` 507,836 → 12,181 bytes | a script compared every file with `#!/usr/bin/env bash` + `# name:` + the YAML-parsed `run` of the step it came from on `ffa42ab` (pre-squash, PR #109) — 448 of 448 equal; `wc -c` before and after; the move printed `moved 448 steps (433 negative, 15 property)`, the old runner's `--list` 433 and the new one's 438 + 15 with the five new plants | **never** |
| R08-shard | the `negatives` job: `--shard N/8` on an eight-value matrix, fail-fast off | `test/runner_test.py` (eight slices cover every check once, balanced, deterministic; seven malformed specs refused); the eight `--list --shard i/8` counts sum to 438 + 15; CI per-shard wall clock — see the R08-ci row | **never** |
| R08-ci | per-shard wall clock on GitHub against the single job before | PR #109, run 38242485458 on `933cf63` (pre-squash, PR #109), conclusion success: shards 1–8 took 6m45s · 4m39s · 5m36s · 3m29s · 3m55s · 6m27s · 4m54s · 6m00s, each log ending `PASS: all N guards provably reject their planted defect` (53/56/57/55/54/56/52/55 = 438, 15 property checks, none DORMANT); the `validate` job 1m48s; the whole run 6m50s. Before, the `validate` job carrying every plant took 90m34s, 111m04s and 111m11s (runs 38127381666, 38112068258 and 38104711459) | **never** |
| R08-repoint | every validator check that read negatives from the workflow reads `test/negatives/` through the runner's loader; ten plants re-pointed; `test/anchors.py` and `test/anchors_test.py` read check directories | `npm test`; the full local suite in eight shards, every guard rejecting its plant (counts in the Gate row) | **never** |
| R08-guards | refusals for an inline check in the workflow, a shard matrix missing a slice, an unreadable check file; a plant for the workflow-size guard | plants 449–452, each run in the full local suite | **never** |
| R07 | test temp trees removed with the run; a validator check refusing a test file that makes temp state with no cleanup; the two leaks it surfaced in `test/validate.py` fixed | plant 453; two validator runs left no `graph.json` tree and no fake HOME in TMPDIR (`find -newer`), where the baseline suite had left 933 | **never** |
| R09 | description 890/1024 chars, body 4646/4750 tokens | `audit_skill.py --house` (make-skill `60ca8e2`, tiktoken cl100k): `DESC_HEADROOM 890/970`, `BODY_HEADROOM 4646/4750`, 0 GAP | **never** |
| R11 R13 R14 R15 R16 | Observatory handoff/accept and the memory nudge; declared task sources; the namespaced packet id; the Fabric contract fixture; the release approval mode | `npm test` runs `stage_checkpoint_test.py`, `memory_nudge_test.py`, `packet_schema_test.py` and `fix-pf-06.01`; R13/R16 were doctrine, read after the edit (tested from v1.93.3: rows FIX-R13, FIX-R16) | **never** |
| Gate | the full suite | `npm test` exited 0 on `941bed8` (pre-squash, PR #109); `python3 test/negatives.py --shard i/8` for i = 1…8 run in sequence on `941bed8` (pre-squash, PR #109), every shard `PASS`: 53 + 56 + 57 + 55 + 54 + 56 + 52 + 55 = 438 plants rejected, 15 property checks printed, none DORMANT; 127–162 s a shard, 1,158 s in all (the same suite before the move, one process: 433 + 15, all PASS, 25 min 22 s, under a load average of 45–84). Each of the fifteen touched or new plants was also run by hand and named the guard it targets | **never** |

## Shipped state — v1.92.0 (2026-10-11; released, npm 1.92.0)

Wave mode, and the grill asks one batch instead of one question per turn.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| FR-waves | `references/waves.md` and `/task-pipeline waves`, reachable from `SKILL.md`, the doctrine map, the command, the Cursor rule, the README and the portability manifest | `npm test` (reachability, the README map and the manifest are validator checks) | **observed** |
| FR-grill-batch | the grill, brainstorm and every mirror state close-from-sources-then-one-batch, one at a time only for dependent answers or on request | the mirrors re-read after the edit; eval TRIG-01's expected behaviour rewritten | **observed** in the text; the behaviour is unscored until an eval run |
| FR-wave-graph | `nodes[].wave`, the order check, `next --wave N`, the `wave` verb | `test/graph_test.py` 166 cases; three plants in `test/plant_wave.py`, each watched failing the suite | **observed** |
| Gate | the full suite | `npm run test:all` locally exited 0 on 2026-10-11 (433 guards, 15 property checks); a first run died of a full disk and is not counted; the PR `validate` job | **observed** locally; CI on the PR |

## Shipped state — v1.91.2 (2026-10-11; released, npm 1.91.2 — v1.91.1's payload, which its release check refused for a missing no-stamp declaration)

The gates read the current run only; a broken python3 stops only releases.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| FIX-B151 | release and build gates read only the ledger after the last `Run:` header | `test/release_gate_test.py`: "a previous run's pass does not admit this run's tag", "a previous run's dev stage does not silence a new run" — both failed before the fix | **observed** |
| FIX-B152 | with python3 failing, only tag/push/release/publish commands are refused | `test/release_gate_test.py`: "with python3 broken, …" (two cases) — failed before the fix | **observed** |

## Shipped state — v1.91.0 (2026-10-10; released, npm 1.91.0)

The description says «баг»; a lightweight tag is refused before release.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| FR-route-ru | «баг» beside «фикс» in the description; 'the full cycle' no longer doubled; 901/1024, 69 under the 970 working limit | the description re-measured after the edit; `npm test` (the validator measures the description) | **observed** |
| FR-tag-annotated | `release.yml` stops on a tag that is not a tag object, before anything publishes | the step's script run in a scratch repository: a lightweight tag exits 1, an annotated one exits 0; the workflow parsed as YAML | **observed**; the step on a real tag is pending the release run |
| FR-handles | `test/project_audit_test.py` leaves no file handle open | `python3 -W always test/project_audit_test.py`: 6 `ResourceWarning` lines before, 0 after, 45 tests OK | **observed** |
| Gate | `npm test` locally; the full suite where the disk allows it | `npm test` locally; `npm run test:all` in the PR `validate` job and in `release.yml` (local disk about 6 GB free) | **observed** for `npm test`; the full suite by CI |

## Shipped state — v1.90.2 (2026-10-10; candidate, release pending)

Citation-only recovery: the v1.90.1 skill/runtime payload is unchanged. Historical
source-branch receipts use immutable remote commit links instead of claiming
local ancestry after squash integration. The tagged v1.90.1 documentation gate
failed with four unreachable citations; local reproduction also exited 1.
Focused repaired docgate and `npm test` passed; required source CI and tagged
release gates are pending.
See [the publication recovery record](host-portability.md#v1902-publication-recovery).

## Shipped state — v1.90.1 (2026-10-09; candidate, release pending)

Portable verifier procedures, standalone project-audit method, and scoped adapter
guidance. `python3 test/audit_regressions/host-portability.py` initially failed
when the portable verifier was absent; candidate passes copied-skill closure,
missing-procedure refusal and offline JSON/HTML generation without a companion.
This is filesystem/collector acceptance; agent judgment and native hook operation
are NOT_RUN. `npm test` on [a121c38c69db8a4d998a4af9202141fc97ad65c8](https://github.com/ssheleg/task-pipeline/commit/a121c38c69db8a4d998a4af9202141fc97ad65c8) exited 0;
see `host-portability-checks.json`. Independent review and release remain separate.

## Shipped state — v1.90.0 (2026-10-08)

Code Connect is kept, and token names are measured against the file.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| FC-maintain | a component whose API changes updates its Code Connect mapping in the same change, citing Figma's guidance (accessed 2026-10-08) | `references/build.md` → *Code Connect, kept*, first bullet; the quoted line re-read at the source on 2026-10-08 | **observed** |
| FC-offer | a core component with no mapping gets an offer of `/figma-code-connect`, run only on a go; named in the close-out when absent | `build.md` → *Code Connect, kept*, second bullet; `companion-skills.md` → *Visual lanes* row | **observed** |
| FC-keep | never rewrite a mapped component instead of using it | `build.md` §4a rule 3, unchanged, and the third bullet restates it | **observed** |
| FC-number | Figma's measured benefit is labelled as Figma's unaudited number | `build.md` → *Code Connect, kept*, closing paragraph; the figures re-read at the source on 2026-10-08 | **observed** |
| FC-tokens | `visual_gate.py tokens` reports figma-only, css-only, code-syntax mismatches and collisions; exits 0 · 1 · 2 · 3; no export is NOT_RUN, never PASS | `test/visual_gate_test.py` — 16 `tokens:` cases, all red before the verb existed; 15 hand mutations of the new code, every one killed | **observed** |
| FC-wire | the probe is named in *The visual half*'s deterministic floor and in stages 5 and 6 | `references/browser.md` step 1; `references/stages.md` stage 5 bullet and stage 6 visual-half bullet | **observed** |
| FC-route | the description carries `fix` and `bug` as words, inside 1024 and the 970 working limit; the body stays within 4750 tokens | `audit_skill.py --house`: description 908/1024, 908/970; body 4748/4750; the umbrella's `advertised_check.js`: all 52 routed triggers advertised | **observed** |
| Gate | The whole suite on this tree, with the local `v1.90.0` tag cut first | `npm test`, then `npm run test:all` | **observed** |

## Shipped state — v1.89.1 (2026-10-07)

The visual layer is checked by its trace, and a fourth reading opens the picture (`DEC-0006`).

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| VG-class | stage 0 records `surface_class`; the class selects the gate profile | `stages.md` → *The surface class*; `templates/brief.md`; `graph_test.py` "validate: a node's surface_class outside the four classes is refused" | **observed** |
| VG-record | stage 3 reads the director record's fields by class; the validator is NOT_RUN where absent; a reasoned refusal passes | `test/visual_gate_test.py` — "a flagship record without Rubric fails the gate", the class-profile, NOT_RUN and declined cases | **observed** |
| VG-filekeys | frame links stay inside the recorded set, one file per surface | `test/visual_gate_test.py` filekeys cases | **observed** |
| VG-sheet | the contact sheet extends `browser-claims/1`; `visual_gate.py sheet` refuses each planted lie and exits 0 · 1 · 2 · 3 | `test/browser_claims_test.py` (27 contact-sheet cases); 34 hand mutations of `visual_gate.py`, every one killed | **observed** |
| VG-tier | `certify` requires a `visual` report on a flagship or product node | `test/graph_test.py` visual-tier cases; `test/certify_mutations.py` "the visual tier on a flagship or product surface" | **observed** |
| VG-rounds | `review:` lines reach the stage checkpoint | `test/stage_checkpoint_test.py` "review rounds travel …" | **observed** |
| Gate | The whole suite on this tree | `npm run test:all` | **observed** |

## Shipped state — v1.88.1 (2026-10-05)

The `v1.88.0` payload, released with its no-stamp declaration. The rows below `v1.88.0` are
its evidence. This release adds one row.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| Gate | The whole suite on this tree, with the local `v1.88.1` tag cut first | `npm run test:all` EXIT=0 ("all green"); after recording this row, `npm test` (which holds the stamp check) on the final tree with the tag moved to it | **observed** |

## Shipped state — v1.88.0 (2026-10-05)

A stage boundary leaves a workflow checkpoint the next executor can continue from (PB-137 N-024).

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| CK-emit | `stage_checkpoint.py emit` builds the checkpoint from the ledger alone; constraints and key names carry to every later boundary | `test/stage_checkpoint_test.py` (39 cases); the carry-over case was added after the live receipt found constraints lost after the first boundary | **observed** |
| CK-key | a retry replays, a repeated stage is a new checkpoint | the same suite; live: Observatory answered `replayed` to the retry | **observed** |
| CK-lease | the lease token stays in `.task-pipeline/memory.json` (0600, git-ignored), out of the ledger and every output; a stale writer stops after one `LeaseLost` | the same suite; live: the old writer was refused after a handoff and dropped its token | **observed** |
| CK-degrade | without memory tools the run continues with one `event: memory — unavailable` line | the same suite | **observed** |
| CK-live | the arguments are accepted by Observatory's `observatory_checkpoint_write` and `memory.checkpoint.write` | a live receipt against the engine at main after PR #159: 7 of 7 | **observed** |
| Gate | The whole suite on this tree | `npm run test:all` EXIT=0 ("all green") | **observed** |

## Shipped state — v1.87.1 (2026-09-27)

SessionEnd declares what every host gives.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| SE-cap | Every SessionEnd handler in `hooks/hooks.json` and `templates/hooks.example.json` declares `timeout` ≤ 3 s | `test/validate.py` refuses the shipped 10 (watched failing on the pre-fix tree); negative step *a SessionEnd timeout a host clamps must fail* via `test/plant_sessionend_timeout.py` | **planted** |
| SE-fits | `run-lifecycle.sh` fits the 3 s | one appended line and exit, as its header states; `codex exec` on this machine printed the clamp warning for 10 and nothing else from this plugin | **observed** |
| WF-room | `validate.yml` is under GitHub's 512 000-byte limit | `wc -c` → 506 050; the moved plant passes `test/negatives.py -k MENTIONED` | **observed** |
| Gate | The whole suite on this tree | `npm run test:all` EXIT=0 | **observed** |

## Shipped state — v1.87.0 (2026-09-14)

Stage 4 gains the gate that reads the plan as the next agent will.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| PA-gate | A plan whose context lives in the conversation does not reach stage 5 | `scripts/plan_audit.py --self-test` → 11 cases; `fix-hk-20.py` runs the CLI end to end on a node with no packet: exit 1, *no execution packet*, *stage 5 does not open* | **planted** |
| PA-collision | Two nodes the GRAPH leaves unordered cannot both edit one file | self-test: the unordered pair is refused, the ordered pair is not — the parallel-group rule reads declared groups and never looked outside one | **planted** |
| PA-priority | Priority is computed from what each node unblocks, transitively, and terminates on a cycle | self-test: a 3-chain gives 2/1/0; a 2-cycle returns both ids instead of hanging (the cycle itself is `graph.py validate`'s finding) | **planted** |
| PA-one-home | The cold-reader contract has one home | the gate imports `COLD_READER_QUESTIONS` from `context_packets.py`; `fix-hk-20.py` refuses a copy that restates the list | **planted** |
| PA-model | The plan-then-execute profile is named, and a recorded map is checked | `model-tiering.md` carries the profile with its basis and keeps *task size still switches nothing*; a map naming stage 11 is refused | **planted** |
| PA-budget | SKILL.md stayed inside the house limit by displacement | the References paragraph the first draft added was removed and the gate is named in the stage row instead: 4765 → **4721**/4750 (`audit_skill.py --house`, tiktoken) | **observed** — the auditor refused the tree at 4765 and 4753 first |
| Gate | The whole suite on this tree | `npm test` EXIT=0 | **observed** |

## Shipped state — v1.86.3 (2026-09-14)

The one hook this skill ships, with its filter where Claude Code reads it. `v1.86.2` carried
the same payload, was tagged and refused by `release.yml` for lacking its stamp declaration
(the eighth instance, `retro.md`); v1.86.3 adds the declaration.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| HK-shape | `templates/hooks.example.json` carries only keys Claude Code's hook schema knows — a group is `{matcher, hooks}`, the commit filter `if` sits on the handler | `test/validate.py` refuses a stray group key and requires exactly one handler-level `Bash(git commit *)`; keys read out of the 2.1.270 binary's zod schema (`Td()` handler, `Rt()` group) | **planted** — `test/audit_regressions/fix-hk-02.py` writes the pre-v1.86.2 shape (`if` beside `matcher`) into a copy and requires the validator to refuse it by name; a workflow step was impossible at 511,941 of 512,000 bytes (#91) |
| HK-doctrine | `references/hooks.md` tells a reader to put `if` inside the handler, and the evidence-docs mirror says the same | `python3 test/audit_regressions/fix-ed-01.01.py` — every generated copy byte-equal to its source | **observed** |
| Gate | The whole suite on this tree | `npm test` EXIT=0 | **observed** |

## Shipped state — v1.86.1 (2026-09-10)

Sherlock external-v3 (37 findings) and the context-ready handoff. The rows worth
reading are the three guards that were passing without running.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| SH-regressions | Every sherlock finding assigned here closes with an executable regression | `test/audit_regressions/` holds 34 suites; `npm test` runs all of them and exits 0 | **observed** |
| SH-cold-guard | The cold-retirement guard runs again, at any wording | it was keyed to *five run stamps*; the retrospective's rule classes made the trigger *five exposure opportunities*, its corpus predicate matched nothing, every surface dropped out of scope, and it passed everything. Discovery and assertion are now built from one `_COLD_UNITS` pattern; the message says "in one unit only" rather than naming a unit | **planted** — verified in both polarities: the clean tree passes and a copy with the sixty-days clause removed is refused |
| SH-count-derived | The conditionals property check derives its count | `len(refs) == 3` went red on a fourth conditional, all four correctly behind a `$ref`. It compares the ref count against the entry count now — inlining one still fails at any number of rules | **planted** — a copy with one conditional inlined is refused |
| SH-workflow-size | The workflow stays under GitHub's limit | explaining the previous fix inline pushed `.github/workflows/validate.yml` to 512,511 bytes, past the 512,000 above which it stays `active` and creates no runs. The size guard names its own remedy; the check moved to `test/property_graph_conditionals.py` and the file is 509,298 bytes | **planted** — the guard refused the tree at 512,511 |
| SH-reachability | The doctrine map is a reference, and GENERATED.md is reachable | the body breached the 5000-token budget, so the forty-row map moved to `references/doctrine-map.md`; the reachability walker is transitive, so every reference it names is still reached. `evidence-docs/references/GENERATED.md` — the note saying those copies are generated — was reachable from nothing | **observed** |
| SH-citation | B-088's citation is current, not merely resolvable | the handoff's 154 new lines in planning.md moved the passage; the guard reported "the citation resolves and is no longer current, which is the failure a resolving address cannot report on its own". Recomputed 83-100 → 101-105 | **planted** |
| Gate | The whole suite on this tree | `npm test` EXIT=0; CI's 462-step validate job green | **observed** |

## Shipped state — v1.85.2 (2026-09-06)

Family-audit wave `AUDIT-WAVE-0906`: five shipped surfaces aligned with the tree. No
behaviour change; every row is a reader-facing claim brought back to what is true.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| AW-1 | The marketplace plugin description is byte-equal to `plugin.json`'s | `python3 -c` comparing `json.load` of both → `equal: True`; before the fix the sole difference was `judgment/` at character 298 | yes |
| AW-2 | `project-audit`'s §6 references resolve from the file that carries them | both now use the `../task-pipeline/references/…` link form the same file's routing table already used; `references/backlog.md` and `references/prioritisation.md` exist at that target | yes |
| AW-3 | `certification.md` carries no bare path into another member | the `references/statistics.md` pointer names its owner (`agent-stack`'s `agent-evals`) in prose; no path in that sentence resolves in-repo, and none reads as if it should | yes |
| AW-4 | All three skills in the pack carry `license: MIT`; all three carry `compatibility:` | make-skill's `audit_skill.py --house` over each skill dir: `FM_UNKNOWN_KEY` green on all three; `evidence-docs`' compatibility line states it ships no scripts, which `find` confirms (one file, `SKILL.md`) | yes |
| AW-5 | The opt-out pair is *'no pipeline' / 'без пайплайна'* and the guard demands it | `test/validate.py`'s opt-out loop iterates exactly that pair; description measured 903/1024 by the auditor after the change, all description checks green; the eval exercising *'без пайплайна'* is untouched | yes |
| AW-6 | The gate is green on the release-candidate tree | `npm run test:all` rc=0, no `FAIL` lines — output quoted in the release PR | yes |

## Shipped state — v1.85.0 (2026-09-05)

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| CS-1 | The README's four exact conformance figures are derived and compared each run | `check_the_conformance_sentence_is_computed`; planting `999/500 lines` gives *states lines = 999 and the tree gives 262* | yes |
| CS-2 | A reworded sentence fails loudly rather than passing quietly | deleting the `all N references` clause gives *no longer states references in a shape this check can read* — the shape that twice made a healthy guard report itself broken | yes |
| CS-3 | The size figure is a bound, not a value | it moved on four of the eight preceding commits (950 → 970 → 980 → 1128 KB); an exact figure would fire the check on nearly every edit | yes |
| CS-4 | The line figure was wrong at birth, not merely stale | `git show 297a0cb:…/SKILL.md \| wc -l` → 339 against a stated 334 | yes |
| CS-5 | The gate is green | `python3 test/validate.py` → `PASS: task-pipeline structure valid`; `npm test` rc=0, 0 `FAIL` lines | yes |

## Shipped state — v1.84.0 (2026-09-05)

**`project-audit`: the page is asked for, and four filed findings close.** The run writes
the JSON sidecar unconditionally — `carry_forward` reads the previous one, so skipping it
would turn every future run into a first run — and writes `docs/audit/<date>-audit.html`
only with `--report`.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| PA-1 | A plain run writes the sidecar and no page, and says the page was skipped | `test_a_plain_run_writes_the_sidecar_and_no_page` asserts no `.html`, a `.json`, and `no page written` on stdout — absence that does not announce itself reads as a failure to write | yes |
| PA-2 | `--report` still writes both, byte-stable across three runs | `test_report_writes_both_artefacts`; the idempotence test passes `--report` and still finds one hash from three runs | yes |
| PA-3 | A home-grown error channel is no longer reported as absent (#83) | `test_a_homegrown_error_channel_is_not_reported_as_absent` builds a tree with `src/error-reporter.js` and no SDK dependency; verdict `clean`, reason names the module. **Watched failing** with the widening removed | yes |
| PA-4 | Documentary evidence yields `blind`, not `finding` | the probe returns `blind` when only a doc mentions an error channel — it establishes neither that the channel works nor that it is absent | yes |
| PA-5 | The exclusion filter is real, not a permanently-false branch | the first draft guarded on `hasattr(ctx, "excluded")` against a method that does not exist; it reads `ctx.out_rel`, the field `Ctx` actually carries | yes |
| PA-7 | The release gate refused a tag whose tree had an unstamped run, and the repair was a version rather than a moved tag | `release.yml` on `v1.83.0`: *1 release(s) after the newest run stamp are named nowhere* — the branch was green because `validate.yml` ignores tag pushes. `git push --delete origin v1.83.0` → `push declined due to repository rule violations`, so `v1.83.1` is cut at the fixed tree | yes |
| PA-6 | The consequence, already-decided and datastore rules are in the skill (#77, #78, #84) | three new `SKILL.md` sections, each carrying the measurement it came from — eight rows rewritten by production, five of eight already decided, and the connect-helper disagreement | yes |

## Shipped state — v1.82.4 (2026-09-01)

Measured on the release-candidate tree before the tag exists. Queue positions 9–10 of the
2026-08-31 harvest, both ARCH — each argues against a rule this repository ships.

| REQ | What ships | How it was confirmed | Confirmed |
|---|---|---|---|
| VB-1 | Blindness gains its vertical axis: whoever produced the fix never grades it | `certification.md` → *Blind, and it is the whole design* now carries the dispatch rule beside the horizontal one, with the reason it is stated rather than checked — `certify` cannot detect the collapse from a report, because a self-grading optimiser's reports stay sincere | **observed** |
| VB-2 | The two-severity rule carries its scope instead of reading as universal | the same file distinguishes the **severity of a finding** (blocks or does not) from the **verdict of a check**, with the measurement that forces it: binary pass/fail at **0%** detection against **86%** for trace fingerprinting on a non-deterministic subject, and SPRT cutting trials **78%** | **observed** |
| VB-3 | The third verdict is pointed at the instrument that owns it, not adopted here | the scope note routes a stochastic gate to `agent-stack`'s `agent-evals` (`references/statistics.md`) and to this skill's `references/gates.md` → *Axis A*; no third severity was added to `certify` | **observed** |
| VB-4 | A fourth invisible class joins the three, with its number | *Why one verifier is not enough* gains **internal state right, message about it stale** — passing on state and failing on truth, so a blended score calls it mostly fine; caught by categorical outcomes rather than a score, violation rate **21% → 4%** | **observed** |
| VB-5 | The gate is green and the ledger header moved with the version | `npm test` → rc=0; this header reads v1.81.0 against `package.json` 1.81.0, which the validator compares — it refused the pair once during this change | **observed** |

---

## Shipped state — v1.80.0
## Shipped state — v1.81.0
## Shipped state — v1.81.1

The version above is the release this ledger's rows are read against, and since
2026-08-31 it is **gated, not remembered**: `test/validate.py` compares it to
`package.json` on every run, because it had silently sat six releases stale
(v1.72.0 under a tree at v1.79.1) — a ledger claiming a shipped state nobody
could navigate to.

This file recorded no version at all until 2026-08-17, so nothing said which artifact its rows were confirmed against — a ledger whose
own rule is that a row sits at `never` until somebody watched its check pass on **what shipped**.
The umbrella's disclosure now reports that gap for every member on each `npm test`.

> **Append-only.** One row per shipped REQ, written by stage 8. Nobody edits a row
> except to fill `Human`, and filling it is the one thing here a machine may not do.
>
> Seeded 2026-08-09 from the REQ tables of every brief this repository has, with
> `Shipped in` resolved from git — the tag containing the commit that added the brief.
> **Every row reads `never`, and that is not a failure.** It is what is true: the
> project had shipped thirty-one versions at the seeding and nobody had ever recorded looking at a
> shipped requirement afterwards. Printing it is the first time that could be asked.
>
> The count has no floor, no direction, and may never be given a target. Doctrine:
> the skill's `references/verification.md`.
>
> **2026-08-20 — a truth-fix session that is deliberately NOT in the table below.** Sixteen
> measured defects were worked across the claim registry, the retro, the board and the shipped
> doctrine. Counted at the close: **7** board rows closed outright — `B-045`, `B-060`, `B-069`,
> `B-079`, `B-082`, `B-101`, `B-104` — **4** closed in half with the remaining half named in the
> row (`B-068` item 3, `B-091`'s doctrine half, `B-099`'s environment half, and the citation
> halves of `B-094`/`B-095`/`B-098`), and **5** new rows filed for what was found and not
> closed (`B-106`–`B-110`). The suite grew by 22 negative self-tests and 5 property checks;
> the totals are not restated here because they moved once more after this note was first
> written — `CHANGELOG.md`'s `Guards: N → M` line is the one the gate reads and compares
> against the workflow on every run.
> None of it appears as a REQ row, because there was no brief: this ledger's own rule is that a
> row whose id is in no brief is a row about nothing, and `test/validate.py` enforces it in both
> directions. Writing rows for a run that did not happen is the same substitution as writing a
> stamp for a release that was never run — `docs/evidence/retro.md` → *Releases that carry no
> stamp* records that gap and `B-106` carries it. The evidence for this session lives in
> `docs/evidence/backlog.md`, per row, each naming the plants that were watched refusing it.
>
> **`v1.76.0` (2026-08-23, the project-audit skill) likewise wrote no rows here** — noted
> 2026-08-31 beside the note above so the absence is a statement rather than an oversight:
> that release shipped a third skill through guard work with no brief and no REQ table, and
> this ledger's own rule is that a row whose id is in no brief is a row about nothing. Its
> evidence lives in the run stamp and `CHANGELOG.md` → *v1.76.0*.
>
> **`Environment` arrived on 2026-08-20, and every row that predates it reads `—`.** B-099's
> other half: the ledger recorded *which tree* a check saw and never *where it ran*, so a smoke
> test against a preview URL entered the record in a shape indistinguishable from one against
> production, and a suite green on a laptop with accumulated state indistinguishable from one
> green on a clean runner. This pack owns the incident the column exists for —
> `references/learned.md` records a suite green on every author's machine and 1039 failures on a
> runner that started clean — and the field was never added. The vocabulary is the project's own:
> here `ci` · `local` · `production` · `preview` · `—` for a row written before the column, and
> `—` is a **recorded absence**, not a value. A row that omits the cell entirely is refused;
> `test/validate.py` compares the cell against the vocabulary the template declares.
>
> **`Observed at` arrived on 2026-08-19, and every row that predates it reads `—`.** That is
> not an omission to be backfilled: the column records the commit a check actually ran
> against, and for a row written before the column existed nobody recorded one — the
> `unanchored` state `templates/exposure.sh` names, printed rather than guessed. B-081 gave
> the template this column on 2026-08-17 and this project's own ledger did not have it, so
> the pack shipped a freshness contract it did not keep. Re-observing a row appends a new
> row; it never edits an old one.

| REQ | What | Run | Shipped in | Observed at | Environment | Auto | Human | Note |
|---|---|---|---|---|---|---|---|---|
| REQ-001 | `references/adoption.md` — doctrine + greenfield walkthrough + brownfield walkthrough | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-002 | The docgate floor comments state each floor's **kind** — `PROP_FLOOR` an id threshold, `RESIDUE_FLOOR` a count | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-003 | Trigger vocabulary widened (RU+EN work verbs) **and** an explicit *when not to use* clause | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-004 | Evals match the intended behaviour: exclusions kept, a new `should_trigger` row for repo-changing work with no magic words | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-005 | Global `CLAUDE.md` carries the routing rule with D2's boundary and the escape phrase | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-006 | agent-sync binding patched: config example **valid against `pipeline.schema.json`**, stage-9 doctrine corrected, `guardedFiles` gains `docs/DOCMAP.md` + `docs/superpowers/retro.md`, gates extend rather than replace | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-007 | `companion-skills.md` states the **agent-sync ≥ 1.3.0** floor for `finish` | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-008 | This repo adopts its own doc track: `docs/DOCMAP.md` recording D5, `scripts/check-docs.sh` seeded, floors set to today | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-009 | This run recorded in `evals/RESULTS.md` as the first observed instruction-following run | `2026-08-03-default-routing-adoption` | v1.9.0 | — | — | pass | never | — |
| REQ-001 | `references/setup.md` — the entry audit: when it runs, what it inspects, the finding shape (`file:line` + minimal fix), and that its output is a fix plan the pipeline can run | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-002 | Stage 0 offers it **once** when the doc map is absent or stale; the answer is recorded in the brief's sweep and never re-asked | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-003 | `/task-pipeline setup` is a documented branch of the command | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-004 | Self-currency: preflight compares the installed version against the released one and recommends `npx sshlg-skills update`; staleness signals named (never-fired standing instructions, a stale doc map, a frozen ratchet) | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-005 | The escalation boundary: cost-of-being-wrong as the default rule, plus a sweep row for exceptions | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-006 | Term index: every domain term used in the docs resolves to one definition; the doc map gains a *Terms* row; the seeded gate gains the section | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-007 | Stage 2 produces user paths, states and error paths as **design outputs**, feeding the stage-3 chain | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-008 | Every new invariant has a guard **and** a negative self-test watched failing | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-009 | Released, catalogue pinned, local installs refreshed through the launcher, this run recorded | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-010 | `references/portability.md` — the manifest: every **workflow decision** with its home **inside the bundle**, plus the boundary rule (workflow decisions travel, project answers stay) | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-011 | The routing rule travels with the bundle: `templates/routing-rule.md`, and `setup` **offers** to append it to the operator's config rather than writing silently | `2026-08-03-setup-and-autonomy` | v1.10.0 | — | — | pass | never | — |
| REQ-001 | `pipeline.schema.json` gains a `run` block with `loop` and `contextBudget`; both optional, **absent ⇒ off** | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-002 | `references/continuity.md` exists and carries both halves | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-003 | The loop decision is **surfaced at launch**: preflight block in `SKILL.md`, a row in the grill's autonomy sweep, a row in `templates/brief.md`'s autonomy table | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-004 | `build.md`'s unconditional *"Continuous execution"* is reconciled with a default-off recorded mode — no two surfaces disagree | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-005 | The context rule states its **evidence condition** and forbids announcing exhaustion without a signal | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-006 | `/loop` is documented with its **real** semantics — fixed short interval, Claude-Code-only, and why a mid-task fire is safe — following `hooks.md`'s harness-limit precedent | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-007 | Every new guard has a negative self-test in `.github/workflows/validate.yml`, and `test/negatives.py`'s floor is raised | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-008 | The propagation matrix is walked: README map, portability manifest, Cursor rule, `CONTRIBUTING.md` invariants, `SKILL-CARD.md`, `CHANGELOG.md`, four-way version sync at **v1.11.0** | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-009 | The context rule also lands in `~/.claude/CLAUDE.md`, **with the diff shown before it is written** | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-010 | `pipeline.example.json` ships `run` **explicitly off**, so the example demonstrates the default instead of relying on its absence | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-011 | `docs/DOCMAP.md` gains a propagation row for **a change to the config contract** | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-012 | Every relative link in a seeded template resolves **from the destination the doctrine seeds it to**, not only from `templates/` | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-013 | The doctrine states what a loop fire does when the run is **parked at a `manual` gate**: the run quiesces its own loop and prints the re-arm command beside the gate | `2026-08-04-run-continuity` | v1.11.0 | — | — | pass | never | — |
| REQ-001 | `templates/hygiene.sh` exists and carries the full `docgate.sh` contract: `SCOPE:` header, VERDICT last, bash-3.2 portability, progressive arming, computed final line | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-002 | Check 1 — conflict markers | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-003 | Check 2 — placeholders, **with the false-positive surface solved** (A1) and the solution stated in `SCOPE` | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-004 | Check 3 — unterminated fence | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-005 | Check 4 — truncation stubs | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-006 | Check 5 — duplicated adjacent block, the R-002 mechanisation | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-007 | Check 6 — heading with no body | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-008 | Two modes: diff at zero tolerance, tree behind a floor set to today's measured count | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-009 | Doctrine: `build.md` runs it after each task; `stages.md` §5, §6 and §9 name it in their gate criteria; `gates.md` gains it as a worked example | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-010 | The **fix obligation** is doctrine: a finding is fixed or explicitly carried over; the script never edits | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | none | never | — |
| REQ-011 | `npm test` executes the gate over a seeded scratch project and requires exit 0 | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-012 | A negative self-test per check in `.github/workflows/validate.yml`; `MIN_EXPECTED` recomputed from the workflow | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-013 | Propagation: `CHANGELOG.md`, `README.md`, `CONTRIBUTING.md` invariants, `templates/README.md`, `references/artifacts.md`, `references/portability.md`, `cursor/rules/task-pipeline.mdc` (`review`) | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-014 | Four-way version sync at **1.12.0** | `2026-08-05-artifact-hygiene` | v1.12.0^0 | — | — | pass | never | — |
| REQ-001 | `spec.md` self-review gains **"every check this spec names resolves"** — a check that does not exist is either built or marked `review`, never asserted (D1) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-002 | `spec.md` requires a committed **`## Self-review`** section with computed values — REQ counts and the difference, checks named vs resolving, decisions reconciled, cost delta, placeholder and ambiguity counts (D2) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | none | never | — |
| REQ-003 | `spec.md` self-review gains the **decision read-back**: the brief's `## Decisions locked` table *and* the register entries stage 2 recorded for rejected alternatives (`brainstorm.md:105`). A contradiction is resolved out loud, never silently (D3) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | none | never | — |
| REQ-004 | `spec.md` self-review gains the **cost checkpoint**: print surfaces / guards / REQ count as of stage 2 and as of now. **Prints; never narrows.** The stage-3 gate is manual, so the operator decides (D4) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-005 | `planning.md` self-review gains **"every command, path and file a DoD names resolves"** (D1/D5 at stage 4) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-006 | `planning.md` requires the same committed **`## Self-review`** section (D2) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-007 | `learned.md`'s stage map lists rule 14 at **stages 3 and 4**, not only 9 — the read-back made structural (D5) | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-008 | `references/stages.md` §3 and §4 gate criteria demand the `## Self-review` section and name what it must contain | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | none | never | — |
| REQ-009 | Every new guard has a negative self-test in `.github/workflows/validate.yml`; `test/negatives.py`'s `MIN_EXPECTED` recomputed from the workflow | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-010 | Propagation walked: `CHANGELOG.md`, `CONTRIBUTING.md` → *The invariants* for each new guard, `cursor/rules/task-pipeline.mdc` (**this changes how an agent behaves elsewhere** → `review`), `templates/` if a template gains the section | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-011 | Four-way version sync at **1.12.0** | `2026-08-05-spec-plan-quality` | v1.13.0^0 | — | — | pass | never | — |
| REQ-001 | `conventions.md` states the method: the commands for conclusion and failing log, both the `gh` and the unauthenticated path | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-002 | Three states named — concluded / in progress / no run found — so silence never reads as green | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-003 | `stages.md` § 7, § 8 and § 9 gates require the run's verdict to be **read and quoted**, citing `conventions.md` rather than restating it | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-004 | `pipeline.example.json`'s stage-8 gate check and `release.verify` require it | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-005 | Every new guard has a negative self-test, each proved plant-first (R-001); the floor rises | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-006 | `README.md` and the Cursor rule state it; the rule stays self-contained | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-007 | `CHANGELOG.md` v1.16.0 + four-way version sync + `SKILL-CARD.md` | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-008 | `CONTRIBUTING.md` invariant citing a literal the validator prints; `portability.md` homes the decision | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-009 | Released: tag `v1.16.0`, `release.yml` green, registry serves it, **and this run's own pushes verified by the new method** | `2026-08-06-ci-run-verified` | v1.16.2 | — | — | pass | never | — |
| REQ-001 | `knowledge-graph.md` states the measured-lag rule: the two exact git commands, and the row format that carries commits + days + the signal | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-002 | Three distinct signal states are named — `built_at_commit` (exact), `mtime` (approximate, stamp absent), and stamp-present-but-unresolvable — so silence is never indistinguishable from a fresh graph | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-003 | `knowledge-sources.md` says the graph row carries the measured lag, **citing** `knowledge-graph.md` rather than restating the commands | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-004 | `templates/brief.md`'s seeded ledger row shows the measured form, not a bare `built YYYY-MM-DD` | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-005 | `stages.md` stage-0 harvest line **and** its `GATE (manual)` criteria require the measured row | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-006 | `pipeline.example.json` stage-0 `gate.check` requires the measured row | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-007 | The existing code-graph guard at `test/validate.py:1405` is **extended** to stage 0 in both halves — R-003's sibling sweep, not a parallel copy | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-008 | Every new guard has a negative self-test in `.github/workflows/validate.yml`, each **proved plant-first** per R-001, and the negatives floor is raised | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-009 | `README.md` and `cursor/rules/task-pipeline.mdc` state the measured form; the Cursor rule stays self-contained (zero relative links) | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-010 | `CHANGELOG.md` gains a v1.15.0 section written as *what changed and why*; version synced across `package.json`, `marketplace.json`, `plugin.json` and the CHANGELOG heading | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-011 | `references/portability.md`'s manifest homes this workflow decision | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-012 | `CONTRIBUTING.md` gains the invariant, citing a literal the validator actually prints | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-013 | Released: tag `v1.15.0`, `release.yml` green, the registry serves it, local installs updated | `2026-08-06-graph-staleness` | v1.15.0 | — | — | pass | never | — |
| REQ-001 | `README.md` and `SKILL.md` no longer state a stale count of `learned.md` rules | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-002 | `references/learned.md` → *Where these bind in the pipeline* names rules 17–21 | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-003 | `evals/RESULTS.md` stops contradicting `evals/run.py` about dated runs and models exercised | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-004 | `docs/DOCMAP.md` ratchets match the artefacts they describe | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-011 | `pipeline.json` exists, records `run.loop` and this program's stages, and validates against `pipeline.schema.json` | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-006 | The code graph is rebuilt at HEAD and the graph↔docs divergence check is run, its findings recorded | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-005 | The "computed, never restated" guard is a **registry** of (claim pattern → computing command) covering ≥ 5 claim classes, each with its own negative self-test | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-012 | `chrome-devtools-mcp` is recommended for any project with a web frontend, with detection, install line and the stages it binds to; the boundary against super-ux is stated | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-007 | An honest retrospective entry records that v1.17.0–v1.23.0 shipped without a pipeline run or a stamp, and the stalled cold-retirement trigger has a stated fix | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-008 | Abstention is one named, counted set printed beside every gate verdict | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-009 | `references/audit.md` carries a sixth rotation axis — *re-derive, don't re-read* — with its exit criterion | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-010 | `references/learned.md` has a retirement rule and a cap, analogous to the retro's | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-013 | Every surface that states the retro's three acts states them **stamp → prune → entry**, and the rule-21 guard compares the class rather than one file | `2026-08-08-audit-followup` | v1.23.1^0 | — | — | pass | never | — |
| REQ-001 | `artifacts.md` names both new files in **both** maps and in the single-home table | `2026-08-09-planning-system` | v1.32.0 | — | — | pass | never | — |
| REQ-002 | `docs/superpowers/backlog.md` — seeded at stage 0 when absent, picked up when present | `2026-08-09-planning-system` | v1.31.0 | — | — | pass | never | — |
| REQ-003 | Any stage may append a row mid-run, same rule as the ledger: *deferred out loud or lost* | `2026-08-09-planning-system` | v1.31.0 | — | — | pass | never | — |
| REQ-005 | Every carry-over row homed `backlog` resolves to a real board id — **both directions** | `2026-08-09-planning-system` | v1.31.0 | — | — | pass | never | — |
| REQ-006 | `docs/superpowers/verification.md` — one row per REQ: shipped-in, auto verdict, human-confirmed date or `never` | `2026-08-09-planning-system` | v1.32.0 | — | — | pass | never | — |
| REQ-007 | Stage 8 writes the row; stage 10 refuses a REQ with no row | `2026-08-09-planning-system` | v1.32.0 | — | — | pass | never | — |
| REQ-015 | `playwright` is a companion with two no-plugin install paths, and neither channel is ranked above the other | `2026-08-14-playwright-browser-channel` | v1.55.0 | — | — | pass | never | — |
| REQ-016 | One detection rule covers both browser channels, with the tie-breaker written down and 'stop at the first that answers' | `2026-08-14-playwright-browser-channel` | v1.55.0 | — | — | pass | never | — |
| REQ-017 | A browser test suite is the coverage half of stage 6 and never the look — stated in stages.md, tdd.md and SKILL.md | `2026-08-14-playwright-browser-channel` | v1.55.0 | — | — | pass | never | — |
| REQ-018 | A browser finding is fixed in the stage that found it, not filed — stages 5 and 6 | `2026-08-14-playwright-browser-channel` | v1.55.0 | — | — | pass | never | — |
| REQ-019 | A pipe inside a companion-skills.md matrix row is refused; the graphify row that carried one since it was added is fixed | `2026-08-14-playwright-browser-channel` | v1.55.0 | — | — | pass | never | — |
| REQ-001 | The fake-edge test is a numbered procedure in `planning.md`, not a checklist line — guarded by a plant that renames it away | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-1 |
| REQ-002 | The plan's *Execution order* table has a `Carries` column and an empty cell is stated to be the finding — guarded both ways: the column dropped, and the gate no longer reading it | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-7 |
| REQ-003 | The stage-4 self-review states `Edges: <n> declared, <n> carry data, <n> removed`, and the gate reads it | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-1 |
| REQ-004 | `build.md` §4.2a — one convergence check over a fanned-out group's diffs together, **before** the first worktree is integrated, five catches, and a clean group logs a line too | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-2 |
| REQ-005 | This pipeline is stated to be a static graph by choice, with auditability as the reason and both bounded dynamic elements named | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-3 |
| REQ-006 | `stages.md` stage 5 states all three fan-out preconditions and names the convergence check — the drift that had it at one condition is guarded in the direction it drifted | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-5 · F-6 |
| REQ-007 | `test/negatives.py` restores `.git` from a submodule checkout's `gitdir:` pointer, stripping `core.worktree` from the copy; measured exit 1 with 2 guards down before, exit 0 with all 318 twice after | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | F-8 |
| REQ-008 | Both GATE bullets require the convergence check, not only the prose and the stage table — and a guard requires the gate to require it | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | PR #47 review; F-2's second half |
| REQ-009 | The `.git` restore resolves `git rev-parse --git-common-dir`, so it is correct for a clone, a submodule **and** a linked worktree — the shape `build.md` itself tells runs to use | `2026-08-15-graph-audit` | v1.56.0 | — | — | pass | never | PR #47 review; F-8's second shape |
| REQ-001 | Stage 0's harvest carries a `Contradictions:` line and the gate reads it — the fan-out that converges on one brief now compares its sources with each other | `2026-08-16-graph-backlog` | v1.58.0 | — | — | pass | never | G-6 |
| REQ-002 | Stage 3's COPY and VISUAL are a parallel layer after UX, and their convergence has a check with four named catches | `2026-08-16-graph-backlog` | v1.58.0 | — | — | pass | never | G-2 |
| REQ-003 | Stage 9's three artifacts are named as a convergence and the graph↔docs check as its gate | `2026-08-16-graph-backlog` | v1.58.0 | — | — | pass | never | G-3 |
| REQ-004 | Two concurrent runs of `negatives.py` serialise instead of corrupting each other; the second waits and says so | `2026-08-16-graph-backlog` | v1.58.0 | — | — | pass | never | B-075 |
| REQ-005 | Manual id and version allocation is written where an agent reads it, and a guard requires it wherever a register is declared over a backend that cannot reserve | `2026-08-16-graph-backlog` | v1.58.0 | — | — | pass | never | B-45 |
| REQ-001 | Never amend a commit a record already names — stated in `retrospective.md` with the order that removes the temptation | `2026-08-16-stamp-order` | v1.59.0 | — | — | pass | never | B-52 |
| REQ-002 | The documentation gate requires reachability from HEAD, not only resolution | `2026-08-16-stamp-order` | v1.59.0 | — | — | pass | never | B-52 · watched failing on an amended-away commit |
| REQ-003 | The three unservable id registers are removed and the guard that requires the manual procedure fires on the backend instead | `2026-08-16-stamp-order` | v1.59.0 | — | — | pass | never | B-45's remaining half |
| REQ-004 | `agent_sync.py check` exits 0 here for the first time — snapshot generated and linked | `2026-08-16-stamp-order` | v1.59.0 | — | — | pass | never | B-46 |
| REQ-005 | The shipped documentation gate runs on this repository, wired into `test:all`, and a guard requires the wiring | `2026-08-16-docgate-self` | v1.60.0 | — | — | pass | never | first execution here, ever |
| REQ-006 | Its two structural silences are gone — `[ -d .git ]` → `git rev-parse --is-inside-work-tree`, and the corpus root is resolved rather than assumed | `2026-08-16-docgate-self` | v1.60.0 | — | — | pass | never | both watched: the section printed `skip`, then ran |
| REQ-007 | Eleven unfollowable commit references resolved: two repointed to the squash commits carrying their work, nine enumerated by name with date and reason | `2026-08-16-docgate-self` | v1.60.0 | — | — | pass | never | gate now prints `every commit reference … resolves AND is reachable from HEAD` |
| REQ-008 | Two decisions that had propagated nowhere now cited by the documents they affect | `2026-08-16-docgate-self` | v1.60.0 | — | — | pass | never | DEC-0001, DEC-0004 |
| REQ-001 | The work graph's node contract gains `check` — how this node will be closed, required on every node except a `parked` one; `agents/verifier.md` runs it and its output is the evidence row | `2026-08-17-role-agent-graph` | unreleased | `8b7de18` | — | pass | never | B-080 · `npm test` exit 0, `graph_test.py` 129 cases, 8 plants watched refused through `test/negatives.py`; the four invalidators that would overtake this row are a change to `graph.schema.json`, to `violations()`, to `agents/verifier.md`, or to the eight plants |
| REQ-001 | The record behind the manifesto's opening story reads as one event — both observation moments stated (the inventory one minute after the monitor was armed, `ps` at the elapsed time its own receipt quotes), the interval named, and the wall-clock times it never carried named as absent | `2026-08-19-residue-record` | unreleased | `f0402c2` | — | pass | never | TP-02 · M-40 · `npm test` exit 0 (`graph.py — 129 cases`); five new plants watched refused via `test/negatives.py` filtered on receipt, record and containers, and 40 further count- and residue-adjacent plants re-run green. A sixth plant was found already broken and repaired: `cl1` reads `Guards: N → **M**` out of the newest CHANGELOG section, and the post-tag note introduced with B-080 bolded the whole phrase, so the check had been proving nothing since that commit |
| REQ-045 | A node is closed by three independent readings — `unit`, `seam`, `product` — and `certify` refuses the close until all three pass | `2026-08-20-three-tier-certification` | v1.74.0 | — | — | pass | never | 20 `certify:` fixtures in `test/graph_test.py`; the assembled verdict is round-tripped through `close`, which accepts it |
| REQ-045 | A tier cannot pass on an empty `scope` or while carrying a `breaks` finding, and a report citing another tier's verdict is refused as not written blind | `2026-08-20-three-tier-certification` | v1.74.0 | — | — | pass | never | three fixtures, one per rule; each watched failing by `npm run test:certify` |
| REQ-045 | A failing round records itself and leaves the node open, and at the ceiling the output names the tier that failed every round | `2026-08-20-three-tier-certification` | v1.74.0 | — | — | pass | never | rounds accumulate across two `certify` calls on one graph; the ceiling fixture asserts the tier name and the loop-guard pointer |
| REQ-045 | Every rule of the gate is watched failing — 16 mutations, 16 noticed by a `certify:` fixture | `2026-08-20-three-tier-certification` | v1.74.0 | — | — | pass | never | `npm run test:certify`, wired into `test:all`; it asserts its own control (20 fixtures ran, 0 red) first, because the first two attempts at this pass were both wrong for exactly that reason |
| REQ-045 | The three agent definitions produce a report `certify` accepts | `2026-08-20-three-tier-certification` | v1.74.0 | 2026-08-21 | local | pass | never | **Observed** — three live agents against `sheleg-design@f88c14b`. All three returned an eight-key report of the specified shape. The unit tier ran the node's check in an isolated worktree at the certified commit and its own negative control; both outer tiers returned `fail` with `breaks` findings carrying a `check` each. Every tier kept to its level: the unit tier put a cross-level observation in `not_examined` rather than claiming it |
| REQ-046 | The three run blind, and the independence is what produces findings a single reading does not | `2026-08-20-three-tier-certification` | v1.74.0 | 2026-08-21 | local | pass | never | **The strongest evidence this run produced**, same dispatch. The two outer tiers found `docs/DOCMAP.md`'s stale propagation row **independently of each other**, and their other findings did not overlap at all — the seam tier measured a ratchet that prices exceptions, the product tier planted a proof that the walk matched durations by name. Five `breaks` against work that had shipped green through a single verdict. Fixed in `sheleg-design@874ba17` |
| REQ-001 | An empty, unparseable or non-object hook payload with a run in flight blocks (exit 2), names the payload failure with a next step, and appends `event: gate-blind` to the ledger; with no ledger the gate stays silent | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP3-01 · 5 fixtures in `test/release_gate_test.py`; watched failing pre-fix at `d13613d^` (7 red); CI plant `gate-blind` watched red locally (4 fixtures) |
| REQ-002 | A stage declared `state: "tests"` outranks a merely command-bearing stage in the release gate, and the observer records every declared gate command under its own stage id | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP3-03 · lint-before-tests fixtures: green lint alone blocks the tag, green tests releases past it; plant `gate-twopass` watched red locally (2 fixtures) |
| REQ-003 | A project's own `publish` script invoked through npm's `run` is no longer classified as `npm publish` — the subcommand must be npm's first non-flag token; the real spellings (`npm publish`, flags, `--registry=…`) still block | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP3-10 · both directions fixtured; plant `gate-npmrun` watched red locally (1 fixture); known narrowness (separate-value flag) stated in the hook |
| REQ-004 | The build gate fires on the flow this plugin ships — build stage matched by `state in ("build", "dev")`, fixtured against the UNMODIFIED `pipeline.example.json` | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP3-02 · plant `build-dev` watched red locally (1 fixture); the fixture re-reads the shipped example so the two cannot drift silently |
| REQ-005 | The shipped example demonstrates the default it claims: `run.loop.mode` is `off` under the note saying so, and stage 10 orders stamp → prune → entry with the sixty-day cold clause | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP1-01 · TP1-02 · `npm test` validates the example against `pipeline.schema.json`; the prune-first order was the deadlock `docs/evidence/retro.md` header names |
| REQ-006 | Three stage-0 surfaces (`templates/retro.md`, `references/knowledge-sources.md`, `templates/brief.md`) instruct reading standing instructions + run stamps in full and QUERYING the Recent log, matching `references/retrospective.md` and the command surface | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP1-03 · each contradicted its own file (retro.md:34, knowledge-sources.md:69-71); swept for siblings — the command surface already carried the correct wording |
| REQ-007 | `CHANGELOG.md` leads with its H1, v1.78.0's split entry is whole again, and the two commits that sat unreleased (`a34ebf6` prioritisation, `2a40ef0` stages) share the v1.79.0 heading with a stated guard count | `2026-08-29-wave1-gate-fixes` | v1.79.0 | — | — | pass | never | TP2-81 · TP2-82 · the topmost-section guard reads `Guards: 413 → 417` and compares it to the workflow on every `npm test` |
| REQ-001 | Supersedes the `2026-08-17-role-agent-graph` row above (frozen at `Shipped in: unreleased`): the work shipped in **v1.72.0** — `git tag --contains 8b7de18` resolves it — and the cell was never revisited after the tag was cut | `2026-08-17-role-agent-graph` | v1.72.0 | `8b7de18` | — | pass | never | TP2-74 · appended 2026-08-31; the original row is a record and stays, this row is where the shipping tag lives |
| REQ-001 | Supersedes the `2026-08-19-residue-record` row above (frozen at `Shipped in: unreleased`): the work shipped in **v1.72.0** — `git tag --contains f0402c2` resolves it | `2026-08-19-residue-record` | v1.72.0 | `f0402c2` | — | pass | never | TP2-74 · appended 2026-08-31; same supersession shape as the row above |
| REQ-054 | Every negative self-test is classified from the AST by whether it READS a value a release can move — provenance followed from `open().read()`, a `with`-handle, `pathlib.Path`, `json.load`/`yaml.safe_load` and a compiled pattern, through derived names, slices, comprehensions and builtin wrappers; read-backs keyed per path by its own source text; regex shape stripped; a grep over the validator's own output excluded as assertion 3; and a name rebound to something off no disk LOSES its provenance, which is what a `for` target needed rather than a scope Python does not give it | `2026-08-31-b113-derived-anchors` | v1.81.1 | — | local | pass | never | B-113 · `PASS: anchors.py — 47 cases, 27 of them watched firing`; 18 of the 45 cases assert silence and 16 of those 18 are retractions of this detector's own drafts, the other two being positive controls. Census at the branch point: **26 of 419 plants** pinned a moving value |
| REQ-055 | The census prints as a measurement beside the verdict, and every part of the line is COMPUTED — including why a plant yields no needle | `2026-08-31-b113-derived-anchors` | v1.81.1 | — | local | pass | never | B-113 · `negative-test anchors: 423 plants · 832 needles read off disk · 1 pinned to a value a release can move · 1 declared undrivable · 4 can decline to run · 41 yield no text needle (13 shell only, no python body, 11 a python body that reads no file, 10 a whole-file byte comparison, 6 provenance stopped at a helper function, 1 a JSON or dict key, which raises when it goes stale)  (disclosure — no floor, no target)`. The five reasons are derived, not glossed: the first draft explained all of them as *a JSON key, which raises rather than passing* and named the cause of exactly one plant of the 39 it counted. Property check `the anchor census prints its disclosure beside the verdict` requires the line |
| REQ-056 | An undeclared anchor is refused by the cheap gate; a declaration that resolves to nothing the plant reads is refused; and so is a reason padded to length with filler | `2026-08-31-b113-derived-anchors` | v1.81.1 | — | local | pass | never | B-113 · watched red before shipping: plants `anc1` (a derived `\d+` re-pinned to `22`, and it asks the census itself whether a new refusal appeared rather than trusting the first candidate) and `anc3` (an `# anchor:` target rewritten to a value no needle carries). 25 of 26 pinned plants derived; one declared — `res15`'s `^13\.`, because the criterion number is the GUARD's contract and deriving it would prove another criterion's guard fired. A reason is judged on characters AND distinct words, because 60 dots satisfy a length floor — the R-005 reader passed one |
| REQ-057 | A dormant check is never counted as a passing one — named in the runner's own summary, subtracted from its claim, and required to declare the state it cannot construct | `2026-08-31-b113-derived-anchors` | v1.81.1 | — | local | pass | never | B-113 · `test/negatives.py` gained a `dormant` bucket for plants AND for property checks (the second found by the R-005 reader: a property check printing `SKIP:` still counted as one that printed what it asserts), and the arithmetic lives in two pure functions because **the dormant branch cannot be reached on a healthy machine** — all four skip-capable plants ran and fired when the reader drove them end to end. `test/runner_test.py` calls those functions directly: 15 cases, three of them the empty-set branch that used to print `PASS: K DORMANT` over nothing. Plant `anc2` watches the declaration half red |
| REQ-058 | The three v1.80.0 instances and the live-board plants beside them stay covered | `2026-08-31-b113-derived-anchors` | v1.81.1 | — | local | pass | never | B-113 · `bd5` was already derived and is untouched by this change; `bd6` (its template sibling) now derives the same way; `pf1` still constructs its own no-blind-run precondition and is untouched — an earlier draft of this row claimed it gained a dormancy declaration, which was false and the R-005 reader measured it. `gap1` and `gapmention` keep their constructed preconditions and gained `# dormant-when:` declarations, whose stated cause was corrected after measurement: the local runner rebuilds `.git` and CI fetches tags, so neither path reaches the skip. `bd10` (the `B-008` row) and `tbl`/`tbl2` (the `B-015` row) were pinned to LIVE board rows and are derived — all three would have stopped landing the day those rows closed |
| REQ-059 | The R-005 independent reader was dispatched on the widened check and every blocking finding was closed before merge, over four rounds | `2026-08-31-b113-derived-anchors` | v1.81.1 | — | local | pass | never | B-113 · **round 1, five blocking defects the author's own 18 fixtures did not find** — provenance lost through `enumerate()`, with two live plants (`wv1`, `wv2`) still pinned to `B-005` and invisible; `pathlib.Path(...).read_text()` and `re.compile` unread; `bd2` and `bd13` collapsed onto one row; three documents restating a count of 21 the detector put at 24. **Round 2, four more** — `json.dump(d, open(p, "w"))` unrecognised as a write (39 plants write that way, none flagged yet: latent, and said as latent); a loop or comprehension variable whose provenance never died; a no-needle disclosure that named the cause of 1 of the 39 plants it counted; a fixture count written 18/8 in one sentence and 35/20 in the next. **Round 3, four numbers and one false negative** — the closure line still said 18/8; the silence/retraction figure was 44−25 rather than counted; the `json.dump` claim had been upgraded from latent to live; and scoping a `for` target killed provenance Python itself keeps. **Round 4, three numbers carried across a commit that moved the counter.** **DEVIATION, stated:** `build.md` calls for a FRESH reader at rounds 4–5 and this was the same reader resumed — its three prior reports are in its context, which is the independence R-005 exists to protect. Its round-4 findings were confirmed by re-running the commands here rather than accepted. The census figure moved 27 → 21 → 24 → **26** and the fixture count 18/8 → 44/25 → **47/27**; both are registered claim classes now, so the fifth occurrence is a failing gate |
