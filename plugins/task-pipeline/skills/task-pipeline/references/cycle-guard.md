# The cycle guard: every route planned, every other step refused

A cycle (an [`iteration`](iteration.md) around its [`waves`](waves.md)) spends only
where its route plan said. `scripts/cycle_guard.py` is the watcher's rules W-1 to
W-13 as refusals in code (exit 3, stdout `refused: <rule> <reason>`), never warnings.
The owner, 2026-11-29 (cycle v2): every step's route fixed in advance, tokens only
for the spec and the final verdict, one request each; a fallback only as planned;
budgets with a stop; every call journaled; an alarm on any deviation. Without it a
judge or a retry pays by tokens, found in a report, not at the call.

## Contents

- The route plan
- The commands
- The rules
- Rationalizations

## The route plan

`route-plan/1` ([`../templates/route-plan.schema.json`](../templates/route-plan.schema.json)),
`docs/cycles/<iteration>/route-plan.json`: `iteration`, `tags`, `kind` (`envelope`
before intake, `full` after the planning step), `pools`, `budget` (`usd`,
`token_roles`, `token_requests`, `slots`, `session_minutes`, `judge_calls`),
`reserve` (the verdict's money and request, and the exempt roles), `hooks.escalate`,
`steps[]` (id, stage, role, route, provider, model as a tier, machine, budget,
fallback list, judges, plan item, `class`), `gates` per stage, `exceptions`,
`heavy_tokens` and `retries`. An exception
lifts the iteration cap for a role's one request, never a retry: with an
`owner_word`, in its iteration, named by `--exception`, held unchanged by the
committed registry (D-60).

## The commands

Every command takes `--dir docs/cycles/<iteration>`; exit 0 ok, 2 usage, 3 refused,
4 deviation. `plan check|freeze|amend`, `authorize` (before a step: W-1 to W-7,
W-10, S-1, S-2; reserves under the lock), `record` (the call after it, or a
watcher's `--event`), `release --evidence` (a slot freed only on verified
termination), `gate --stage` (the only way a stage closes), `audit`, `status`;
flags in the script's docstring. The envelope is frozen before intake and amended
at planning.

## The rules

| Rule | Refused when |
|---|---|
| W-1 | the step is not in the frozen plan, nothing is frozen, or the file differs from the last freeze or amend |
| W-2 | route, provider, model or machine is neither the step's nor a listed fallback |
| W-3 | a second request of a token role (a continuation, a failed or cut answer's retry), a third role, a request past the iteration's cap (an exception lifts only that cap) |
| W-4 | an actor that made a token request asks again, or a token request comes from a used actor |
| W-5 | a fallback that is not the next listed entry, any tokens fallback, a builder's move to another machine without a pool |
| W-6 | the step's attempts are used, or its worst case passes the step's USD |
| W-7 | a dimension of the cycle's budget would pass its cap; reserve roles still run, and expiry never frees a slot |
| W-8 | a stage whose steps lack a `call` for each `authorize`; a call with no authorize is journaled and refused |
| W-9 | `gate` while `alarms.jsonl` holds an undelivered alarm; one alarm per key `W-<n>:<step>` |
| W-10 | a Studio dispatch without request id, thread id, `#cycle-v2` and the iteration's tags; a restart inherits them |
| W-12 | a judge gate without a `judge-verdict/1` pass, with blocking points, by the builder, or of its family under `cross_family_of` |
| W-13 | a stage that runs steps without a gate; a mechanical command off its expected exit or edited after the freeze; an L5 gate with neither the verdict receipt nor the `not-final` ruling after a fallback |
| S-1 | a `class: heavy` step or mechanical gate without a free, listed `--heavy-token` |
| S-2 | with `retries` in the plan: a retry after a failed call naming no visible change, early, or past the last wait |

S-1 and S-2 are the stream rules of [`streams.md`](streams.md). S-2 waits for
`retries` until the estate's adapters pass `--changed` (B-317).

A `not-final` ruling closes L5 and blocks cycle acceptance. Every refusal outside
`--dry-run` and `plan check` journals `refuse`; a W- one runs the escalate hook once
per key, and a hook that cannot run leaves it undelivered, so every gate stays shut.
A torn journal line stops the cycle (exit 2). Not in this build: `audit --observed`
(exits 2), W-11, `graph.py claim` refusing a tokens route, and this skill's own token
callers (`consilium.py`'s judge, `meanings.py`, `research validate`), still paying
unguarded (B-205).

## Rationalizations

| The excuse | Why it fails |
|---|---|
| "The answer was cut; one continuation finishes it." | A second request of the role: W-3. The subscription finishes it. |
| "The subscription is out; a judge on tokens is cheaper." | W-5: it falls back along its list or waits. |
| "The session ended on its own; free the slot." | Expiry is not termination: W-7 keeps the slot until `release` with evidence. |
| "The budget was a guess; a little over is fine." | Amend the plan first; at run time it is a refusal. |
| "A flake; retry the step now." | With `retries`, S-2: wait, and name what changed. |
