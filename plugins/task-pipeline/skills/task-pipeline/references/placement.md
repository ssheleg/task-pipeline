# The placement re-read at every stage entry

An improvement order's run re-reads its `placement/1` before each post-intake stage;
drift returns to the designer. `scripts/placement_reread.py` (docstring: the contract)
feeds the placement tool's `stage-check`. Intake:
`declare --order <id> --class improvement`. Each later entry, first:
`enter --stage <state>` with `TASK_PIPELINE_PLACEMENT_CHECKER` set.

| Verdict | Next act |
|---|---|
| `fits` | enter; `handoffTier` adds a cross-family reading |
| `placement-missing` | a wait, not a return |
| `placement-drift`, `structure-break` | `return` to the designer; hold |
| `checker-unavailable` | install it; not a return |
| errand on `system-paths.txt` | returned |

The third return signals the CEO once, never the person.

## Rationalizations

| Excuse | Why it fails |
|---|---|
| "The drift is trivial" | the next stage builds on it |
| "No checker, no check" | no reader is no pass |
