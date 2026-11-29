# Streams: a wave's orchestration as a ledger another session resumes

A stream is one line of parallel work in [`waves`](waves.md). Its orchestrator is
a session, and sessions die, so its state is one `streams/1` file
(`scripts/streams.py`, or `waves.py stream`; fields and flags in its docstring).
Without it two sessions dispatch one gate and a restart redoes merged work.

## The rules

An intent `<stream>-<step>-<attempt>` is written before anything runs; a result is
a fact that can be read again (`merged-sha:<sha>`). Refusals exit 3,
`refused: S-<n> <reason>`:

| Rule | Refused when |
|---|---|
| S-1 | a heavy step (gate, build, sign, full suite) without the heavy token, or at load1 above 32 |
| S-2 | a retry naming no visible change (another head, lower load1, another ground), before its wait (2, 8, 30 minutes), or after the third (a finding for the judge) |
| S-3 | a write by anyone but the holder of the live lease; a live lease taken |
| S-4 | a second dispatch while the intent is open; a second result for one |
| S-5 | any dispatch while the breaker is open; two reds of one cause open it |
| S-6 | a dispatch after a takeover before `resume` |

A step with a result answers `done: <fact>` and runs nothing.

## Heartbeat, takeover, resume

A heartbeat every 2 minutes renews the 10-minute lease; `status` reads stale at 6,
restart at 10, signal at 20. Past expiry another session takes the lease (the old
holder, one id per session, is fenced out) and runs `resume`: the ledger, then the
facts. A result read as absent is reopened, one nothing can read is held, never
rerun; an open intent not running is abandoned. It prints the first step without a result.

## Measures and the guard

Per hour: units closed, minutes green to merged, reruns, returns after a gate.
The [cycle guard](cycle-guard.md) carries S-1, and S-2 on plans with `retries`.

## Rationalizations

| The excuse | Why it fails |
|---|---|
| "I remember the gate passed." | A result not read back is reopened. |
| "It failed on a flake; run it now." | Wait and name what changed, or pay for the same red twice. |
