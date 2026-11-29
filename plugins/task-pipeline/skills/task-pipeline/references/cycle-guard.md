# The cycle guard: every route planned, every other step refused

A cycle (an [`iteration`](iteration.md) around its [`waves`](waves.md)) spends only
where its plan said. `scripts/cycle_guard.py` reads the plan before every step and
refuses, with exit 3 and a typed reason, what the plan does not allow. A refusal, not a warning. The owner, 2026-11-29 (cycle v2): every step
marked `subscription` or `tokens` in advance, tokens only for the spec and the final
verdict; a token agent ends after its step; a fallback only to a planned route; a
budget per step and per cycle; a journal of every call; an alarm to the CEO on any
deviation; a test for every rule. Without it a judge or a fallback pays by tokens and
the paid agent takes the next step, found in a report, not at the call.

## Contents

- The route plan
- The refusals
- Grants, the journal, the alarm
- Where it sits in a cycle
- Rationalizations

## The route plan

`cycle-route/1`, one JSON file per cycle, committed with the cycle's records; copy
[`../assets/cycle-route.example.json`](../assets/cycle-route.example.json). It holds
`cycle`, the cycle's `budget_usd`, an optional `alarm_command`, and `steps[]`, each
with `id`, `role`, `route`, `model` (a tier in shipped files), `fallbacks[]`
(`{route, model}`) and `budget_usd` (`0` on a subscription step). Tokens, as a step's
route or as a fallback, only on `role: spec` and `role: verdict` (the final verdict,
not the council's judge): a token fallback
elsewhere is a paid call by the side door. `plan-check` lists every
problem; the verbs and their flags are in the script's `--help`.

## The refusals

| Reason | When |
|---|---|
| `route_not_planned` | the step is not in the plan |
| `tokens_role_forbidden` | tokens asked for a role other than `spec` or `verdict` |
| `fallback_not_allowed` | the route and model are neither the step's own nor a listed fallback |
| `step_budget_exceeded` | the step's journaled spend plus this call passes its `budget_usd` |
| `cycle_budget_exceeded` | the cycle's spend plus this call passes the plan's `budget_usd` |
| `grant_spent` | a grant claimed or recorded twice, or a new grant for a token step already claimed |
| `token_agent_ended` | a session that claimed a token grant asks for anything else |
| `grant_unknown`, `grant_step_mismatch`, `grant_missing`, `grant_exceeded` | a grant never issued, used elsewhere, absent, or a cost above its estimate |
| `cost_unknown` | a token call recorded without its cost |
| `plan_invalid`, `usage` | a broken or absent plan or state file; no `--session`, or a tokens `check-step` without `--usd` (exit 2) |

`check-step` counts the estimates other steps' live grants hold. A token call with no
headroom is refused even at `--usd 0`. A refused `record` is still journaled, because the money is spent; an
unknown cost counts as the step's whole budget, never as zero. A line keeps the amount it
was counted at, so a re-cut never re-prices it; a call reported again is counted once.

## Grants, the journal, the alarm

`check-step` on a token call issues a grant bound to the step, route and model; asking
again before the claim returns the same one. The token agent claims it once with its
session, makes its one call and `record`s it. The session is then spent: any later
step from it is `token_agent_ended`, so the next step starts in a new session. A retry is a new plan step (`spec-retry`), committed before it runs.

Beside the plan: `journal.jsonl` (one `cycle-journal/1` line per decision: `at`,
`step`, `agent`, `session`, `machine`, `route`, `model`, `account` as a label,
`cost_usd`, `generation`; only `event: call` lines count toward budgets),
`grants.json`, `alarms.jsonl`, all written under one exclusive lock. The journal is the
cycle's; the token caller still books the estate's spend ledger
([`model-tiering.md`](model-tiering.md)).

Every refusal, an absent plan's included, appends an alarm record (beside the plan) and runs the host's command with it as JSON on
stdin: `$TASK_PIPELINE_CYCLE_ALARM` (split like a shell, never run through one), else
the plan's `alarm_command`; with neither, the CEO line is printed on stderr. Where
Fabric is reachable the host's command posts that line for the CEO; this skill ships no
Fabric client. A failed or slow (30 s) hook is recorded; the refusal stands.

## Where it sits in a cycle

The plan is written and passes `plan-check` at step 1 (intake or survey), before any
spec work, and is re-cut at the planning gate as a recorded revision. Before each step, `check-step`; a refusal stops that step and is never
retried on another route. The two token steps claim, call, record and end. Inside a cycle
the spec's council and validators are subscription steps; `consilium.py`'s judge and
`research validate` still pay, so until they can import a subscription verdict their
gates are named gaps. No token caller calls the guard yet: the host's cycle runner
calls `check-step`, `claim` and `record` around it. The
hand-back reads `status`; each alarm is a retrospective divergence.

## Rationalizations

| The excuse | Why it fails |
|---|---|
| "The subscription is out; one judge on tokens is cheaper than waiting." | It is a third token call. The judge switches account or waits as a registered wait. |
| "The spec agent has the context; let it write the plan too." | That is the token agent taking the next task: `token_agent_ended`. |
| "I will record the cost later." | `cost_unknown`, counted as the whole step budget, and alarmed. |
| "The budget was a guess; a little over is fine." | Change the plan before the step; at run time it is a refusal. |
