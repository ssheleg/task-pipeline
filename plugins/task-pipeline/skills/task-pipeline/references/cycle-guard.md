# The cycle guard: every route planned, every other step refused

A cycle (an [`iteration`](iteration.md) around its [`waves`](waves.md)) spends only
where its route plan said. `scripts/cycle_guard.py` holds the watcher's rules as
refusals in code (exit 3, `refused: W-<n> <reason>`), never warnings; `status --json`
names what is not built. The owner, 2026-11-29: routes fixed in advance, tokens only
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
| `plan amend --reason --by` | re-checks; refuses a lowered reserve, a raised token limit, a new exception |
| `authorize ... [--dry-run]` | W-1 to W-7 and W-10 before a step; reserves its budget under the lock |
| `record` | the call after (`--ref <receipt>@<generation>`; `--outcome queued` keeps the reservation open); `--event` a watcher's observation, no plan step; `--import` a watcher journal, each line once; W-12 refuses a call unlike its authorize |
| `release --evidence <kind>:<ref>` | frees a slot only on verified termination (`studio-absent`, `idle-stop`, `dispatch-ended`, `process-exit`) |
| `gate --stage` | every gate the frozen plan declares for the stage, by type |
| `audit` | the journal against the plan: wrong route, pool or machine, an unauthorized call; a harness change without 3 reruns, the last 2 clean (W-26) |
| `status --json` | budgets used and held, stop reasons, token requests, alarms, gates |

## The rules

| Rule | Refused when |
|---|---|
| W-1 | the step is not in the frozen plan, nothing is frozen, or the file differs from the last freeze or amend |
| W-2 | route, provider, model or machine is neither the step's nor a listed fallback |
| W-3 | a second request of a token role (a continuation, a failed or cut answer's retry), a third role, a request past the iteration's cap (an exception lifts only that cap) |
| W-4 | an actor that made a token request asks again, or a token request comes from a used actor |
| W-5 | a fallback that is not the next listed entry, any tokens fallback, a builder's move to another machine without a pool |
| W-6 | the step's attempts are used, or its spent, held and worst-case USD pass its budget |
| W-7 | a dimension the step draws on would pass its cap (D-42); reserve roles and closing judges run; expiry never frees a slot |
| W-8 | a stage where an `authorize` lacks its terminal `call` (same reservation, actor, step); ghost calls close nothing |
| W-9 | `gate` while `alarms.jsonl` holds an undelivered alarm; one alarm per key `W-<n>:<step>` |
| W-10 | a Studio dispatch without request id, thread id, `#cycle-v2` and the iteration's tags; a restart inherits them |
| W-12 | a judge gate without a `judge-verdict/1` pass for this iteration and step, with blocking points, by the builder or its family under `cross_family_of` (its authorize names the judge) |
| W-13 | a stage that runs steps without a gate; a mechanical command off its expected exit or edited after the freeze; an L5 gate with neither the verdict receipt nor the `not-final` ruling after a fallback |
| W-26 | a step with `harness_change` that plans fewer than 3 reruns of the previous task (`rerun_of`, each naming its `rerun_task`, the same input), and in `audit`, a harness change that ran with fewer than 3 reruns or its last 2 not clean (`record --findings 0`; a rerun with no count is not clean). The owner, 30.11: improve the system, then rerun the previous task on the new version, as few runs as possible but never under three |

A `not-final` ruling closes L5 and blocks cycle acceptance. Every refusal outside
`--dry-run` and `plan check` journals `refuse` and runs the escalate hook once per
key; a hook that cannot run leaves the alarm undelivered: every gate stays shut.
A torn journal line stops the cycle (exit 2). Not built: `audit --observed` (exit 2),
W-11, `graph.py claim` refusing a tokens route, and this skill's own token callers
(`consilium.py`'s judge, `meanings.py`, `research validate`; B-205).

## Where it sits in a cycle

The envelope is frozen before intake, amended in planning. Adapters call `authorize`
before a step, `record` after, the watcher `release` on verified termination; a
stage closes only through `gate`.

## Rationalizations

| The excuse | Why it fails |
|---|---|
| "The answer was cut; one continuation finishes it." | A second request of the role: W-3. The subscription finishes it. |
| "The subscription is out; a judge on tokens is cheaper." | W-5: it falls back along its list, or waits. |
| "The session ended on its own; free the slot." | Expiry is not termination: W-7 holds the slot until `release` with evidence. |
| "The budget was a guess; a bit over is fine." | Amend the plan first; at run time it is refused. |
