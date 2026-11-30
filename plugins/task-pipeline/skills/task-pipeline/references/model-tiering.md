# Model policy

## Contents

- The default
- Never hardcode a model id
- The operator's explicit choice is inherited, verbatim
- Roles and money
- One step on the spec-only tier
- Mechanic — confirm at preflight, then stop asking
- The plan-then-execute profile
- Subagents
- Degradation
- A harness clause encodes a model's weakness — stress-test it per generation

**One model for the session, recorded once, before the run starts.** Not a per-stage
tier list, not a hardcoded vendor id.

## The default

> The main tier: the latest Opus generation at the time of writing, read as
> *"the top working tier of whatever you're on"*, never a specific string. The
> spec-only tier is never the session's model.

*Roles and money* says which calls go to tokens.

## Never hardcode a model id

Ids go stale and providers differ: resolve the tier at runtime (`/model`, the
harness's list); any id in this repo is an example. Stage configs use `default`
(the model confirmed for this run) or `inherit` (whatever the operator is on).
Another provider is fine: its best tier, named.

## The operator's explicit choice is inherited, verbatim

**Advice and choice are different things, and the second wins.** A model or effort
the operator set (`/model`, `/fast`, a config entry, an answer at preflight) is the
choice; the plan, every stage and every subagent inherit it unchanged. **Task size is
not a basis for switching**: a large task does not upgrade the model, a mechanical stage
does not downgrade it; only an override the operator RECORDED, with its basis, changes
it mid-run. A switch nobody recorded is a defect, whatever it saved.

**An unsupported capability is its own line, never a silent swap.** The run states that
limitation by NAME, records it in the brief, and asks or proceeds with the gap named; a
substitute without the operator's say-so is the same defect as the silent downgrade.

## Roles and money

The owner, 2026-11-23: tokens buy only the thinking that decides.

| Role | Route |
|---|---|
| Thinker: decisions, a spec's meanings (`meanings.py write`) | tokens, the strongest model |
| Writer of the spec's text (`meanings.py writer-task`); main work; specialists; scouts | subscription |
| Validators | tokens, one call each, never retried |
| The council's verdict ([`consilium.md`](consilium.md)) | tokens, the strongest model |

`scripts/spend.py` books every token call (route, model, cost, task; an unknown
cost is never zero) and sums the day and month beside the estate's month from
Observatory; at 80 % of USD 5,000 `spend.py ceiling` exits 3 with the owner's
question. A cycle's route plan narrows this table to the spec and the verdict
([`cycle-guard.md`](cycle-guard.md)).

## One step on the spec-only tier

The owner, 2026-11-28: every session runs on the main tier (Opus now);
the spec-only tier (Fable) is for four roles and nothing else:

| Role | The step |
|---|---|
| `spec` | a spec's meanings, its text when the owner names that tier for it |
| `spec-review` | analysing and checking a final spec (stage 3's verification) |
| `adjudicate` | ruling on judges who disagree (the council's judge) |
| `audit` | an audit the owner ordered on that tier |

"Do this with Fable" means that step alone: an `Agent` subagent with the model
override, or one API call (`meanings.py write`). The session never runs `/model`.

- Book what ran: `model_policy.py record --step S --role R --from-transcript
  <subagent .jsonl>` (under the session's `subagents/` folder) or `--from-response
  <answer or .meta.json>`; `meanings.py write` books itself; `--model` is a declaration.
- `model_policy.py stage-entry --stage N` books the session at each boundary and warns
  from stage 5 when it sits on that tier.
- `model_policy.py check`, and `graph.py certify` before writing anything, fail when a
  step's last record puts that tier on another role or on the session; a re-run under
  the same step name replaces it. `plan_audit.py --models` refuses a stage map naming it.
  A host renames the tier in `~/.config/task-pipeline/models.json`.

## Mechanic — confirm at preflight, then stop asking

Once, as one line of the preflight notice (before stage 0, on the full flow):

> 🧠 **Model:** `<current>`, kept. Recommended: **`<the main tier>`**. A switch is
> the operator's `/model`; the brief records it.

A **notice, not a question**, recorded in the stage-0 brief (`Model` row), with a
per-stage map only when the operator states one. No prompt at a boundary; the line
prints again only where that map's next entry differs. A skill **cannot change the
main-loop model**; only the operator can (`/model`, `/fast`).

## The plan-then-execute profile

> **plan-then-execute** — the main tier for stages 0–4 and 10, a working tier for
> stages 5–9. Its basis: judgment the later stages consume is not recovered by a
> strong build.

An override the operator states and the brief records; never the spec-only tier.
Task size still switches nothing.

`scripts/plan_audit.py --models <map.json>` checks it at stage 4: an unknown stage or an
empty entry fails.

## Subagents

Stage 5 subagents are pinned to the **run's confirmed model** (the `Agent` / `Workflow`
model override); no silent downgrade.

## Degradation

A **reminder, not a block**: an unavailable tier leaves the current model, named.

## A harness clause encodes a model's weakness — stress-test it per generation

A cap, checkpoint or fix-loop ceiling encodes what the model cannot yet do; re-test
it when the tier moves a generation (*Harness design for long-running agents*,
anthropic.com/engineering, read 2026-08-30).
