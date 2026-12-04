# Decisions — task-pipeline

**Append-only.** Every settled thing that shapes the product, the architecture, the
scope, security, data, pricing or process. Doctrine:
`plugins/task-pipeline/skills/task-pipeline/references/documentation.md`.

Established 2026-08-11. The skill tells every host project to keep this register and
this repository did not — the same gap `B-009` found for open questions, and it
surfaced the same way: a status vocabulary (`Resolved→DEC-####`) pointing at a file
that was not there.

**Next free ID:** `DEC-0009`

Reading *"Next free ID"* is **not** reserving it — a second agent reading it in the
same minute gets the same answer. Reserve it, then write.

**To change your mind:** add a new entry, edit **only the status line** of the old
one, leave its body intact. Never renumber. Never delete.

---

### DEC-0008: the hooks write only into a ledger a run is using here; generated markers live in the git dir

- **Date:** 2026-12-04
- **Status:** Accepted
- **Context:** Switchboard removes a `dispatch-*` worktree only when `git status --porcelain` is empty. Four host
  repositories track `.task-pipeline/run.md` from before v1.119.0, unowned, and `ledger.py hook` wrote an unowned
  ledger for every session, so each dispatch session's end dirtied its copy; `memory-nudge.sh` added two untracked
  markers. 29 copies held 5 GB on the Studio (Observatory disk repair, 2026-12-03).
- **Options:** (A) move a dispatch copy's ledger outside the working tree: every reader learns a second location,
  nothing in a hook payload tells a dispatch session from another, and a real run there would lose its record with the
  worktree. (B1) `.git/info/exclude` for `run.md`: exclude rules never apply to a tracked file. (B2) write only into a
  ledger a run is using here, and keep generated files out of the tree.
- **Decision:** B2. A ledger whose bytes are HEAD's blob for its path is *inherited*: no run is under way in it, since
  every stage appends a line, so the lifecycle hook and the memory nudge write nothing to it. The content is compared
  (`git ls-tree HEAD`, one process, 1 s timeout) rather than asked of `git status`, which `skip-worktree` hides. A changed, owned,
  untracked or ignored ledger, or one outside git, is written as before: real evidence keeps its copy dirty until the
  run commits or archives it. Markers live under `<git dir>/task-pipeline/<hash of the ledger's folder>/`. Any git doubt reads as not
  inherited, so the hook errs towards writing.
- **Gives up:** an unowned legacy run whose ledger was committed mid-run gets no `session-end` line while its tree is
  clean; `checkup` still reads it open. A checkout that converts line endings or runs a clean filter on the ledger
  reads it as changed and is written as before, so such a copy still stays dirty (B-336).
- **Consequences / affects:** `scripts/ledger.py` (`inherited`, `marker_dir`, `cmd_hook`), `hooks/memory-nudge.sh`,
  `hooks/run-lifecycle.sh` header, `templates/run.md` (`event:`); `test/ledger_test.py` (`l2_*`),
  `test/memory_nudge_test.py`. `gate-observer.sh` and `release-gate.sh` keep writing: they record an act the session
  made, which the release gate relies on.
- **Source:** run `2026-12-03-dispatch-ledger-inherited`, `docs/evidence/plans/2026-12-04-dispatch-ledger-inherited.md` · v1.131.1
- **Id allocation:** by hand under lease `dispatch-ledger-inherited`, computed from the committed file.

---

### DEC-0007 — the look's engine is ranked: WebKit (Safari) first, Chromium a stated exception

- **Date:** 2026-10-16
- **Status:** Accepted
- **Context:** `DEC-0004` put two browser channels on equal footing and said a run that
  ranks them invents a fact. That held for the channels' quality and hid the engine:
  `chrome-devtools` drives Chrome only, and every Playwright example in the bundle
  opened the tool's default, a Chromium-family browser. So every look the doctrine
  taught was a Chromium look, reported as *tested in a browser*. The operator set the
  order on 2026-10-10 — Safari first for browser work, Chrome only when the task needs
  Chrome itself — and the family's 2026-10-16 host-validation iteration carried it into
  the members.
- **Decision:** the **engine** is ranked, the tools' quality is not. A rendered surface is
  checked in WebKit first: Playwright's `webkit` (`--browser webkit` on the CLI and the
  MCP, a `webkit` project), Safari itself through `safaridriver`, Safari Web Inspector to
  debug, and `open -a Safari` rather than the system default browser on macOS.
  Chromium is used only when the task needs Chrome itself — Lighthouse, a CDP trace, a
  heap snapshot, a Chrome-only API, the `chrome-devtools` MCP — said with the reason; a
  self-launched Chrome gets a temporary profile and is closed before the run ends. A
  surface checked only in Chromium is reported as exactly that. `DEC-0004` parts 2 and 3
  are unchanged; part 1's "ranked by nothing" now reads as *no channel is the better
  browser*, with the engine order on top.
- **Consequences / affects:** `plugins/task-pipeline/skills/task-pipeline/references/browser.md`
  (*Engine order*, the recipe, the library example), `references/companion-skills.md`
  (the two rows, the preflight lines, the one rule for both), `references/stages.md`, `stage-05-dev.md`,
  `stage-08-post-deploy.md`, `references/tdd.md`, `templates/browser-claims.json`,
  `README.md`, `cursor/rules/task-pipeline.mdc`, `SKILL-CARD.md`; guard `P3-G0d` in
  `test/validate.py` with its negative self-test.
- **Source:** iteration `2026-10-16-host-validation` REQ R11 · v1.97.0
- **Id allocation:** by hand under lease `docs/DECISIONS.md`, computed from the committed file.

---

### DEC-0006 — the visual half of the look is a gate where the surface class says so

- **Date:** 2026-10-07
- **Status:** Accepted
- **Context:** `DEC-0004` kept the look *recommended, never a gate*: a gate an environment
  cannot satisfy is one an agent learns to report around. That look reads the
  accessibility tree, so on a landing, an onboarding or a paywall nothing in the pipeline
  ever compared the pixels with what was designed — the stage-3 VISUAL track was checked
  by the fact that it ran, and no verifier opened a picture. The family's design audit
  (2026-10-07) found the same generated-look markers across the operator's projects,
  with every gate green over them.
- **Decision:** the brief carries `surface_class: flagship | product | internal | ad`
  (stage 0), and the class selects the profile. On `flagship`, `product` and `ad` the
  VISUAL track leaves a director record whose fields the stage-3 gate reads, stage 6 owes
  the **visual half** — the contact sheet over the state × axes matrix, an extension of
  `browser-claims/1` rather than a second schema — and stage 10 owes the person's approval
  of that sheet. On `internal` it stays recommended and the project linter is the floor.
  `DEC-0004` is unchanged for the functional look. Where a capture channel or the
  sheleg-design validator is absent the check reads **NOT_RUN**: it is never written as
  PASS, and on a gated class the stage stops and asks rather than reporting around it.
- **Source:** run `2026-10-07-visual-gates` · v1.89.0
- **Id allocation:** by hand under lease `visual-gates`, computed from the committed file.

---

### DEC-0005 — the registers join the claim-registry corpus, and a dated item is a record

- **Date:** 2026-08-20
- **Status:** Accepted
- **Context:** `docs/DOCMAP.md`'s propagation matrix sends *a number stated in a living
  document* to the claim registry, and the registry could not see the registers that
  same map names — `docs/DECISIONS.md`, `docs/OPEN_QUESTIONS.md`, and the board, ledger
  and retro under the artifact root. Measured: `docs/OPEN_QUESTIONS.md` said
  "the 250 guards" against a workflow defining 390, in a phrasing the guard class
  already knew. Adding the six files raw refused **26** statements, and every one was
  narration — a retro entry recounting how many guards caught a change, a closed board
  row quoting a measurement from a named day.
- **Decision:** the registers are in the corpus, and **a number inside a dated item is a
  measurement of that date rather than a claim about now.** The unit is the row for a
  table line, the bullet or numbered item for prose, and the section's heading-plus-first-block
  stamp as the fallback — a retro entry is one dated section spanning many paragraphs, and
  a decision record stamps its date under its heading rather than in every paragraph.
  **On the board the discriminator is the `State` cell, not the date:** every row names the
  day it was filed, so a date rule exempts open rows too, and `B-001` — open — was stating
  its description budget and its reference-file count as facts about now. `closed …` is a
  record; anything else is live. **`OQ-####` the same way, and that half was learned by
  being caught:** the honesty note explaining that `OQ-0002` no longer restates a total
  put an ISO date in its row, which made the row a dated record and **disarmed the very
  plant written for that register** — green over the stale total it existed to catch,
  found by `npm run test:all` and not by reading. A question's `Status` is already a
  closed vocabulary, so `Open` is live whatever dates sit beside it.
- **The cost, stated because it is real:** a live claim written into a dated item is
  exempt. That is the semantics of a dated item, and the measured alternative is worse —
  tightening the two loose classes (`N guards`, `N axes`, nouns this corpus also uses for
  subsets) to require a totaliser disarms them on the surfaces their own incidents
  happened on, including the Cursor rule's bare *Gates: three axes*. What carries the
  residue instead is a **writing rule**: a subset count puts a qualifier between the
  number and the noun (`three new guards`, `four proof-depth axes`), the device the
  `rotation axes` class already relies on. It has no mechanism, it was broken twice
  inside the change that wrote it, and `B-107` carries that.
- **Consequences / affects:** `test/validate.py` (`_is_dated_record`, the corpus block,
  and the three classes added the same day — description budget, description headroom,
  registered claim classes), `docs/evidence/backlog.md` (`B-001`, `B-041`, `B-045`
  collapsed, `B-057`, `B-107`), `docs/OPEN_QUESTIONS.md` (`OQ-0002`'s premise no longer
  restates a total), `CONTRIBUTING.md` → invariant 57. Two plants and one property check
  in `.github/workflows/validate.yml` hold the boundary: a stale total in an **open** row
  of a register is refused, a dated **closed** board row is not, and a date beside an
  **open question** does not exempt it. The register plant was moved off
  `docs/OPEN_QUESTIONS.md` onto an open board row for the same reason — a plant a prose
  edit beside it can disarm is a plant that will be disarmed.

---

### DEC-0001 — `SURFACED` is checked for contradiction, never for completeness

- **Date:** 2026-08-11
- **Status:** Accepted
- **Context:** `OQ-0001` asked whether the hand-back's `SURFACED` section can be
  checked at all. It is defined as what a run learned by accident — recoverable from
  no artefact — so *"nothing surfaced"* is a quiet decision by construction, and the
  `hand:` line records that a hand-back happened, never that it was complete.
- **Decision:** `SURFACED` gets a **contradiction** check and no completeness check.
  A run that filed a board row, a carry-over row, an open question or a retro entry
  has provably surfaced something; if its hand-back reports zero, the two disagree
  and the disagreement is computable. The doctrine states the residual **in the same
  sentence**: a run can surface something, file it nowhere, report zero, and nothing
  will notice.
- **The measurement it rests on:** `docs/evidence/backlog.md` carries a
  `Source` column naming the run or document that filed each row — **0 with an
  empty Source**. The join from *run* to *rows this run filed* exists today with
  no new bookkeeping.
- **What it deliberately does not buy:** coverage. The check must never require a
  minimum, or a run will file a throwaway row to make the numbers agree.
- **Consequences / affects:** `plugins/task-pipeline/skills/task-pipeline/references/progress.md` (the hand-back section),
  `references/acceptance.md` (criterion 12), `docs/OPEN_QUESTIONS.md` (`OQ-0001`).
- **Source:** run `2026-08-11-residue-and-honesty` · commit `e063b29`

---

### DEC-0002 — the neighbour-probe work-list is computable, and it is a population rather than a debt

- **Date:** 2026-08-11
- **Status:** Accepted
- **Context:** `OQ-0002` recorded that the list of guards reading a **scoped span**
  "cannot be computed from the code as written", which left `B-057`'s remaining half
  with no work-list. The claim was written from a reading, not a measurement.
- **Decision:** the premise is **withdrawn**. A guard is exposed to this class
  exactly when its needle is matched against a *derived* string rather than raw file
  text, and that derivation is syntax. `B-057` takes the static pass as its
  work-list.
- **The measurement it rests on:** a static pass over `test/validate.py` —

  | scoping shape | sites |
  |---|---|
  | named helper (`_section` / `_gate_bullet`) | 10 |
  | inline slice `text[a:b]` | 4 |
  | `re.split` into parts | 8 |
  | `partition`/`split` then index | 27 |
  | `search` then `.end()`/`.start()` offset | 6 |
  | **total** | **55** |

  against 350 `fail()` calls — a lower bound on the number of checks.
- **The distinction that must travel with the number:** these are **candidates, not
  findings**. Scoping is usually correct and necessary. Published as a defect count
  the figure produces busywork and reads as debt; published as the population to
  sample from, it is a work-list. The row must say which.
- **Consequences / affects:** `docs/evidence/backlog.md` (`B-057`, which carries the
  neighbour-probe coverage figure and must keep it honest — it read *three guards of
  253* when this decision was written, and the corpus has grown since),
  `docs/OPEN_QUESTIONS.md` (`OQ-0002`). An earlier draft of this line cited a figure in
  `references/gates.md` that has never existed there; the reviewer caught it, in the
  register whose subject is hand-written counts.
- **Source:** run `2026-08-11-residue-and-honesty` · commit `e063b29`

---

### DEC-0003 — this project keeps an addressable decisions register, reversing DOCMAP's rule against one

- **Date:** 2026-08-12
- **Status:** Accepted
- **Context:** `docs/DOCMAP.md` stated that no `docs/DECISIONS.md` is created here,
  deliberately — one decision home per project, the CHANGELOG already carries every
  decision with its reason and its commit, and a second register would be the fork the
  SSOT rule exists to prevent. That reasoning was sound when written. It predates
  `docs/OPEN_QUESTIONS.md`, whose closed status vocabulary is `Resolved→DEC-####`.
- **Decision:** the register exists. A CHANGELOG version heading **cannot serve as the
  target of `Resolved→DEC-####`**: two decisions shipped in one release collapse to a
  single pointer, and the path from a question back to its answer is lost. The SSOT rule
  is kept by **direction** instead of by absence — the reason lives in `DECISIONS.md`,
  and the CHANGELOG points at the id rather than restating it.
- **What made this visible:** the reviewer on PR #37, which created the register and left
  DOCMAP's prohibition untouched. A register that appears without a decision is the fork
  the old rule feared, so the reversal is written down rather than performed.
- **Consequences / affects:** `docs/DOCMAP.md` (the Registers row and the paragraph that
  forbade this file), `docs/OPEN_QUESTIONS.md` (its status vocabulary now resolves),
  `docs/DECISIONS.md` (this entry).
- **Source:** run `2026-08-11-residue-and-honesty` · commit `0756b0f`
- **Supersedes:** the unnumbered rule in `docs/DOCMAP.md`, which predates this register

---

### DEC-0004 — two browser channels, ranked by nothing, and a browser test suite is not the look

- **Date:** 2026-08-14
- **Status:** Accepted; part 1 amended by `DEC-0007` (the engine is ranked: WebKit first)
- **Context:** `OQ-0003` / `B-056` asked three things at once: is Playwright a *second*
  browser companion or *the* one where a project already runs it in CI; what stage 6's
  *checked in a browser, not in the diff* means when the check is a Playwright spec CI
  runs rather than an agent driving a page; and whether structured accessibility
  snapshots change what the rendered-surface claim is worth. Since v1.36.0 the bundle
  had named exactly one channel — the `chrome-devtools` MCP, behind a plugin install —
  for a step it asks for at three stages.
- **Decision, in three parts.**
  1. **Playwright joins as a second channel and neither is ranked.** The operator asked
     for Playwright *in priority* and then, asked directly, chose equal footing. The
     rows describe capability instead of quality: `playwright` needs no plugin, and its
     CLI half puts no tool schema in the context window — upstream's own comparison,
     and it compares that CLI to an MCP rather than to `chrome-devtools`;
     `chrome-devtools` alone reaches `lighthouse_audit` and a heap snapshot, and alone
     analyses a performance trace, which `playwright-cli tracing-start` can record.
     The first draft of this entry stated the trace leg as an absolute and was wrong;
     the reader R-005 dispatched measured it against the CLI's own `--help`. **A run that ranks them has invented a fact the matrix does not carry.**
  2. **A green browser test suite is the other half of the gate, never a substitute for
     the look.** `playwright test` in CI proves what someone thought to assert, on the
     paths someone thought to write; it cannot report the console error nobody asserted
     on, the bundle that 404s past an unvisited route, or the element that moved under a
     fixed header. The suite is counted as coverage; the look is still a page opened and
     read. The two fail differently, which is the whole reason to keep both.
  3. **The browser step stays `recommended`, never a gate.** Hardening it was offered
     and declined: a gate an environment cannot satisfy is a gate an agent learns to
     report around, and the honest-degradation sentence — *verified by reading the
     diff* — already prices the absence correctly.
- **What made this visible:** the operator's report that `chrome-devtools` lags, against
  a matrix that offered no alternative.
- **Consequences / affects:** `plugins/task-pipeline/skills/task-pipeline/references/companion-skills.md` (two rows, one shared
  detection rule, the tie-breaker, the preflight block), `references/stages.md`
  (stages 5, 6, 8), `references/tdd.md`, `SKILL.md` (stage 6 and 8 gate rows),
  `README.md`, `cursor/rules/task-pipeline.mdc`, `SKILL-CARD.md` (the MCP-reference
  risk row), `docs/OPEN_QUESTIONS.md` (`OQ-0003` resolves here),
  `docs/evidence/backlog.md` (`B-056` closes).
- **Source:** run `2026-08-14-playwright-browser-channel` · v1.55.0
- **Id allocation:** by hand under lease `B-056`. `agent-sync reserve DEC` refused —
  the `fs` backend cannot append atomically and said so rather than handing out an id
  it could not guarantee.
