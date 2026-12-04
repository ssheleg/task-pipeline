# The spec protocol: stages 0 to 4 as checks

Stages 0 to 4 turn a request into a spec a builder starts from without a second
question; `scripts/spec_protocol.py` checks each step. The order: spec, board rows, build.

## Contents

- The loop
- 1. Size the spec
- 2. Grill with classes
- 3. Research with agents and other models
- 4. Check the spec, then the board, then the build
- 5. Decision origin and the Exceeded block
- Rationalizations

## The loop

Five steps in this order; `spec_protocol.py loop` prints them.

| Step | Stage | Who | Takes | Leaves |
|---|---|---|---|---|
| 1. Analysis | 0 to 2 | the author | the request, the brief, the documents | the gaps, the size, the classed ledger |
| 2. Definition | 2 to 3 | the thinker by tokens (meanings, judged by the council from M), a writer on the subscription (text) | the brief, the size, the ledger | `meanings.md` that passes `meanings.py check`, the spec draft citing it |
| 3. Research planning | 3 | the author | the ledger's open rows, the size | the dossier skeleton, one question a scout |
| 4. Research | 3 | other agents on the subscription: scouts, specialists for code, mathematics, science | one question each | Findings, Options, sources read |
| 5. Verification | 3 to 4 | the author; validators of other families by tokens, one call each; the scripts | the dossier and the spec | Recommendation, verdicts, `check` and `gate` pass |

Who runs on tokens and who on the subscription: [`model-tiering.md`](model-tiering.md),
*Roles and money*; steps 2 and 5 may use the spec-only tier, booked
(*One step on the spec-only tier*). An M or L spec carries `Meanings: <file>`. Size S runs steps 1, 2, 5.

## 1. Size the spec

After the gap check (`grill.md`, phase 2), size the spec from the brief's facts:

```bash
python3 <skill>/scripts/spec_protocol.py size --reqs 5 --files 8 --contract
```

| Size | When | Sections it owes | Research |
|---|---|---|---|
| S | a bounded change | Goal, Scope, Requirements, Design, Questions, Tests | none; a new domain owes one scout and three sources |
| M | a contract, several surfaces or unknowns | S plus Contracts, Edge cases, Decisions, Rollout | two scouts, six sources (one primary), one validator of another family, then the council ([consilium.md](consilium.md)) |
| L | hard to reverse, cross-project, large | M plus Architecture, Data, Non-functional, Alternatives, Risks | up to four scouts, twelve sources (two primary), two blind validators of two other families, then the council ([consilium.md](consilium.md)) |

The spec carries `Size: S|M|L`. Small is shorter, never incomplete: every owed
section is filled or says in one line why not. A run on the short path
(`stage-00-intake.md`, phase 1d) writes no spec. Inside a cycle a validator runs on the
subscription; `research validate` still pays, a named gap ([`cycle-guard.md`](cycle-guard.md)).

## 2. Grill with classes

Each open question goes into `## Questions` with a class:

| Class | Whose | What happens |
|---|---|---|
| `strategy` | the owner's | concept, vision, meaning: who it is for, what it promises, price, name. Asked, with a recommended default the work goes on with |
| `tactics` | the agent's | how to build it. Decided and recorded with its basis; never asked |
| `known-domain` | the agent's | established practice or a documented fact. Decided with a cited source; never asked |
| `unknown` | the owner's only after research | research could not answer it. Asked with the research linked and a default |

```
| id | question | class | answer | by | basis |
|---|---|---|---|---|---|
| Q1 | Which queue carries the jobs? | tactics | the stdlib queue | agent | no new dependency |
| Q2 | Teams or solo founders first? | strategy | solo founders | pending | the vision names founders |
```

`spec_protocol.py questions <spec>` prints the owner's batch (every `pending`
row) and fails a `pending` tactic, strategy the agent decided, an owner
question without a default, an unresearched unknown, an unsourced known-domain.

## 3. Research with agents and other models

Size M and L, or a new domain, owe a dossier. Write the skeleton first (context
dies with the session):

```bash
python3 <skill>/scripts/spec_protocol.py research init docs/research/<topic> \
  --tier M --question "<the question>" --author <family>/<tier>
python3 <skill>/scripts/spec_protocol.py research plan --tier M
```

Roles by model tier (`model-tiering.md`), at most five agents at once:

1. **Scouts** (working tier, web search): fill Findings, Options and
   `sources.json` (`id`, `kind`, `title`, `url`, `read`, `claim`); recommend
   nothing; an unopened page is `read: false`.
2. **Decider** (the author): rechecks numbers and citations, writes Recommendation,
   What would refute it and Rejected; a gap goes back to a scout, never filled
   from memory; every validator gap is answered, `agree` included.
3. **Validators** (top tier of another model family, blind to each other):
   `agree`, `partial` or `disagree` with evidence, by `research validate <dir>
   --model <id> --family <f> --endpoint <url> --key-env <VAR>` (any
   OpenAI-compatible route); a failed call records nothing; the author's family
   never counts.
4. **Merge** (fast tier): on a `disagree`, `## Resolution` says whose evidence is
   stronger. No voting.

`research check <dir>` fails an unresolved citation, an unopened source or a
model's answer as evidence, too few sources or validators, a disagreement without
Resolution. Spend follows the host's per-run line.

## 4. Check the spec, then the board, then the build

```bash
python3 <skill>/scripts/spec_protocol.py check <spec>     # sections, ledger, research, no TBD
python3 <skill>/scripts/spec_protocol.py gate <spec> --board <backlog> --plan <plan>
```

`gate` opens stage 5 only when the spec passes and the board and the plan cite it.

No spec is written by one, and each touched domain is judged by its responsible
layer. From 2026-12-05 12:00 UTC (a warning before) `check` and `gate` refuse:

```
Domains: storage, agents       # or none
Iterations: 2                  # review rounds, at least 2
## Layer verdicts              # layer-verdict/1, a passing row per domain
| domain | layer | verdict | by | model | at | ref |   # pass | pass-with-fixes | fail
## Authors                     # >= 3 actors, >= 2 families
| role | actor | model | family |   # researcher, author, thinker, >= 2 reviewers of another family
# the layer is the registry's: --layers, $TASK_PIPELINE_LAYERS or .task-pipeline/layers.json
```

## 5. Decision origin and the Exceeded block

Owner order 807: know why a decision stands; do better within its meaning, and say so.

```
## Decisions
| decision | origin | by | when | why |   # origin: decided (before) | undecided (decided here)
## Exceeded                                # or «## Превзошли»; owed when the dossier's
Decided: <what, by whom>                   #   `## Better than decided` names a better way
Found better: <what, with its source>
How it works now: <the behaviour after>
```

`check` and `gate --plan` enforce both; acceptance repeats the block.

## Rationalizations

| The excuse | Why it fails |
|---|---|
| "Ask the owner, to be safe." | A tactical question asked costs a human round for what the agent could decide. |
| "The model said so." | A model's answer is not a source; its claim needs a page that was read. |
