# The doctrine map — which reference owns which stage

The table says where each stage's built-in doctrine lives, so an agent loads the one
file the stage needs instead of carrying the whole index in every turn.

The rule the table serves stays in `SKILL.md`: every stage's doctrine ships inside this
skill and no stage blocks on an install. The stage-3 UX gate on a user-facing task
requires a valid scenario artifact; [the provider rule](companion-skills.md) governs
the preferred provider, equivalent providers and inline fallback.

## Contents

- [Which reference owns which stage](#which-reference-owns-which-stage)

## Which reference owns which stage

For the default profile, `references/stages.md` owns the full gates and exact
on-entry/resume route to each `references/stage-*.md` detail. Read the selected
stage detail before its work; this table routes additional subject doctrine.
Custom profiles use their own declared stages and doctrine, with the kernel intact.

| Stage | Built-in doctrine |
|---|---|
| 0 · Stage procedure | `references/stage-00-intake.md` |
| 1 · Stage procedure | `references/stage-01-docs-study.md` |
| 2 · Stage procedure | `references/stage-02-brainstorm.md` |
| 3 · Stage procedure | `references/stage-03-spec.md` |
| 4 · Stage procedure | `references/stage-04-plan.md` |
| 5 · Stage procedure | `references/stage-05-dev.md` |
| 6 · Stage procedure | `references/stage-06-tests.md` |
| 7 · Stage procedure | `references/stage-07-lint-deploy.md` |
| 8 · Stage procedure | `references/stage-08-post-deploy.md` |
| 9 · Stage procedure | `references/stage-09-docs-wiki.md` |
| 10 · Stage procedure | `references/stage-10-acceptance.md` |
| 0, 9 · The documentation system | `references/documentation.md` |
| any stage · The canons, and where each is enforced | [`evidence-docs`](../../evidence-docs/SKILL.md) — the sibling skill in this plugin |
| 6–10 · Gates | `references/gates.md` |
| 7–8 · Deploy targets | `references/deploy-targets.md` |
| 7–8 · Release impact: who a release with users touches, its tracking, alerting and way back, the card owed before the outward act and the watch after it | `references/release-impact.md` |
| any stage · Hooks | `references/hooks.md` |
| a cycle · The cycle guard: planned routes, refusals in code | `references/cycle-guard.md` |
| 0 Knowledge harvest (pre-grill) | `references/knowledge-sources.md` |
| 0, 9 The code graph (graphify — recommended, never required) | `references/knowledge-graph.md` |
| 0 Intake grill | `references/grill.md` |
| 2 Brainstorm | `references/brainstorm.md` |
| 2 Decompose (platforms only) | `references/decomposition.md` |
| 0–10 · **wave mode** — the whole board: 0–4 once, 5–8 per wave, 9–10 to close | `references/waves.md` |
| 0–10 · **release iteration** — the loop around the waves: dossiers, integration, question rounds, checks as nodes land, release, post-release check, next pool, the shared lesson store | `references/iteration.md` |
| 3 Spec | `references/spec.md` |
| 4 Plan | `references/planning.md` |
| the queue the loop walks | `references/work-graph.md` |
| 5–8 · how a **work-graph node** is CLOSED — three blind readings at three distances, all three required, plus a fourth `visual` reading on a flagship or product surface (ceiling 3); a **prose-plan task** closes through `review.md` instead — one reviewer, three-round cap | `references/certification.md` |
| 5 Build (worktree, subagents, fix loop) | `references/build.md` + `references/review.md` |
| 5–6 TDD + suite gate | `references/tdd.md` |
| 5, 6, 8 The browser — the look, the spec suite, and the difference | `references/browser.md` |
| 10 Acceptance (REQ close-out) | `references/acceptance.md` |
| 10 Retrospective (the run's last act) | `references/retrospective.md` |
| 10 + any audit (what's *missing*) | `references/audit.md` |
| **first run in a project** (new or existing) | `references/adoption.md` |
| **first run · the entry audit** (offered once) | `references/setup.md` |
| **what travels with the bundle vs stays in a project** | `references/portability.md` |
| 0–10 · when an iteration stops — the contract fixed at intake, triage at discovery, the round budget | `references/finish-line.md` |
| 3, 6 · the design review: the test panel walked over the design, then the build, in the recorded browser, bounded and closed | `references/design-review.md` |
| 3, 10 · the art director: the one-prompt brief, three blind judges of other families, the verdict, at most five iterations | `references/art-director.md` |
| 0–10 · the agent surface, when stage 0's actor branch forecasts a capability or contract change: the capability map first (2), the contract before the screens (3, 4, 5), the proving call and the agent tester (6), the snapshot diff (7), called not curled (8), `AGENTS.md` generated (9), the `C→B` row and the parity matrix (10), and the `agent` tier | `references/agent-surface.md` |
| any repeating loop | `references/loop-guard.md` |
| run-wide · what the run **leaves running and leaves behind** — every gate, and stage 10 | `references/residue.md` |
| run-wide · what the run **prints about itself** — the rail, the iteration line | `references/progress.md` |
| run-wide · how a run keeps going (the loop mode + the context budget) | `references/continuity.md` |
| run-wide · the work-list **between** runs, and the order it comes off | `references/backlog.md` + `references/prioritisation.md` |
| run-wide · whether a **human** ever confirmed what shipped, and when | `references/verification.md` |
| run-wide · how much unconfirmed work has piled up, and what to look at first | `references/exposure.md` |
| any stage · Where each artifact belongs | `references/artifacts.md` |
| preflight · Companion skills and their fallbacks | `references/companion-skills.md` |
| 6–10 · How the host project's CLAUDE.md is read | `references/conventions.md` |
| preflight · Model map, ids and the override | `references/model-tiering.md` |
