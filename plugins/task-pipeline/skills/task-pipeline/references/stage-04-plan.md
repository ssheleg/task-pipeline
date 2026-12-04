# Stage 4 detail

The full gate and freedom level remain in [stages.md](stages.md).

## 4 — Plan
- Model: the main tier; `plan_audit.py --models` refuses a stage map on the spec-only tier.
- **How it runs: [`planning.md`](planning.md)** — built into this skill →
  `<artifacts>/plans/YYYY-MM-DD-<topic>.md` (same slug as the brief and the
  spec). Zero-context tasks, exact
  paths, complete code in every step, TDD steps with expected output, DoD each,
  dependency graph + parallel groups, non-overlapping file ownership, and the
  Global Constraints block copied verbatim from the spec.
- `gate` ends the spec loop's verification ([`spec-protocol.md`](spec-protocol.md) →
  *The loop*).
- **Spec, then board, then build:** the plan's rows reach the board first, and
  `spec_protocol.py gate <spec> --board <backlog> --plan <plan>` passes before stage 5.
- Task cycle (owner order 2026-12-04, fabric-workspace `knowledge/authority.md`, task cycle section): the strategist, product and
  analyst roles decide whether an A/B test is needed, naming the traffic read; no
  traffic, no test. The release is planned whole, post-release support included,
  even without a rollout.
- A spec's `## Exceeded` block opens the plan too (order 807); `gate --plan` checks it.
