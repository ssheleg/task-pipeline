# The cycle guard: every route planned, every other step refused

A cycle ([`iteration`](iteration.md) around [`waves`](waves.md)) spends only where
its route plan said. `scripts/cycle_guard.py` holds the watcher's rules as
refusals in code (exit 3, `refused: W-<n> <reason>`), never warnings. The owner, 2026-11-29: routes fixed in advance, tokens only
for the spec and the final verdict, one request each; planned fallbacks; budgets
with a stop; every call journaled; an alarm on any deviation. Without it a judge or
retry pays by tokens, found in a report, not at the call.

## Contents

- The route plan
- The commands
- The rules
- Where it sits in a cycle
- Rationalizations

## The route plan

`route-plan/1` ([`../templates/route-plan.schema.json`](../templates/route-plan.schema.json)),
`docs/cycles/<iteration>/route-plan.json`: `iteration`, `tags`, `kind` (`envelope`
before intake, `full` after the planning step), `pools`, `budget` (`usd`,
`token_roles`, `token_requests`, `slots`, `session_minutes`, `judge_calls`),
`reserve` (the verdict's money and request, exempt roles, `closing`), `hooks.escalate`,
`steps[]` (id, stage, role, route, provider, model as a tier, machine, budget,
fallback list, judges, plan item), `gates` per stage and `exceptions`. An exception
lifts the iteration cap for a role's one request, never a retry: with an
`owner_word`, in its iteration, named by `--exception`, held unchanged by
`tools/cycle/exceptions.json`, merged on origin, at its literal path, no symlink
(D-60).

## The commands

Every command takes `--dir docs/cycles/<iteration>`; exit 0 ok, 2 usage, 3 refused,
4 deviation. Flags: the script's docstring.

| Command | Does |
|---|---|
| `plan check` | every rule the plan breaks, one line each |
| `plan freeze [--check-only]` | needs `lessons-read.json`; journals `plan-frozen` with the plan's SHA-256 |
| `plan amend --reason --by` | re-checks; refuses a lower reserve, higher token limit, new exception |
| `authorize ... [--dry-run]` | W-1 to W-7 and W-10 before a step; reserves its budget under the lock |
| `record` | the call after (`--ref <receipt>@<generation>`; `--outcome queued` keeps it reserved); `--event` a watcher observation; `--import` a watcher journal, each line once; W-12 refuses a call unlike its authorize |
| `release --evidence <kind>:<ref>` | frees a slot only on verified termination (`studio-absent`, `idle-stop`, `dispatch-ended`, `process-exit`) |
| `gate --stage` | every gate the frozen plan declares for the stage, by type |
| `audit` | the journal against the plan: wrong route, pool or machine, an unauthorized call; W-26 reruns |
| `status --json` | budgets used and held, stop reasons, token requests, alarms, gates |

## The rules

| Rule | Refused when |
|---|---|
| W-1 | the step is not in the frozen plan, nothing is frozen, or the file differs from the last freeze or amend |
| W-2 | route, provider, model or machine is neither the step's nor a listed fallback |
| W-3 | a token role's second request (a continuation, a retry), a third role, a request past the iteration's cap (an exception lifts only that cap) |
| W-4 | an actor that made a token request asks again, or a token request comes from a used actor |
| W-5 | a fallback that is not the next listed entry, any tokens fallback, a builder's move to another machine without a pool |
| W-6 | attempts used, or spent, held and worst-case USD past the step's budget |
| W-7 | a dimension the step draws on would pass its cap (D-42); reserve roles and closing judges run |
| W-8 | a stage where an `authorize` lacks its terminal `call` (same reservation, actor, step); ghost calls close nothing |
| W-9 | `gate` while `alarms.jsonl` holds an undelivered alarm; one alarm per key `W-<n>:<step>` |
| W-10 | a Studio dispatch without request id, thread id, `#cycle-v2` and the iteration's tags; a restart inherits them |
| W-12 | a judge gate lacking this step's `judge-verdict/1` pass, with blocking points, or by the builder or its family under `cross_family_of` (authorize names the judge) |
| W-13 | a stage running steps without a gate; a mechanical command off its exit or edited after the freeze; an L5 gate lacking both the verdict receipt and, after a fallback, the `not-final` ruling |
| W-26 | a `harness_change` step planning under 3 reruns of the previous task (`rerun_of`, each with its `rerun_task`); in `audit`, under 3 run or the last 2 not clean (`record --findings 0`; no count is not clean). The owner, 30.11 |

A `not-final` ruling closes L5 and blocks cycle acceptance. Every refusal outside
`--dry-run` and `plan check` journals `refuse` and runs the escalate hook once per
key; an unrun hook leaves the alarm undelivered, so gates stay shut. A torn journal
line stops the cycle (exit 2). Not built: `audit --observed` (exit 2),
W-11, `graph.py claim` refusing a tokens route, and this skill's own token callers
(`consilium.py`'s judge, `meanings.py`, `research validate`; B-205).

## Where it sits in a cycle

Frozen before intake, amended in planning. Adapters `authorize` before a step and
`record` after; the watcher `release`s on verified termination; only `gate` closes a stage.

## Rationalizations

| The excuse | Why it fails |
|---|---|
| "The answer was cut; one continuation finishes it." | A second request of the role: W-3. The subscription finishes it. |
| "The subscription is out; a judge on tokens is cheaper." | W-5: next listed fallback, or wait. |
| "The session ended on its own; free the slot." | Expiry is not termination: W-7 holds it until `release` with evidence. |
| "The budget was a guess; a bit over is fine." | Amend the plan first; at run time: refused. |
