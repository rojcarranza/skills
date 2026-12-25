# A run of the real app

For what only the running app shows: that the pieces are wired together, what an endpoint answers, what a screen or a command does, what ends up in a file or a database.
It runs the app the way a user does. It checks one run, so it proves nothing about other inputs or orders.

Ask the repository before the person: how it starts (its README, its scripts, its Makefile), what a user touches, and what harness it already has, such as browser tests, a debug port or an HTTP interface.
Never point a run at production, at real data or at the person's own accounts. Use a data folder, a database and a port of its own.

## Five parts

| Part | File | What it does |
|---|---|---|
| Launch | `proofs/run/launch.sh` | Starts the app on empty data of its own, then returns while the app runs. Leave it out for a command-line tool |
| Health check | `proofs/run/health.sh` | One read-only question, is this instance worth driving? It waits until the app is usable, and checks that the instance is the one just started |
| Use | `proofs/cases/R3.sh` | Drives the app through the path a user takes, and checks the rule |
| Evidence | `$VERIFY_EVIDENCE` | What `R3.sh` saw: responses, screenshots, rows, files. A run that leaves none is refused |
| Cleanup | `proofs/run/cleanup.sh` | Stops what `launch.sh` started, by the process number it kept, never by name. Keeps the evidence |

`launch.sh` and `cleanup.sh` run once for each rule, and the cleanup runs even when the launch or the run failed.

## What counts

- A refusal counts only beside a permitted action that succeeded in the same run, or as the app's own refusal. An app that crashes refuses nothing.
- The real user path. Not an internal setter or an endpoint that exists for tests.
- The action and the state it left, not the last screen alone.
- The side effects too: files written, rows added, messages sent.
- A stand-in only where the app already has a boundary to an outside system. Name it in your report.
- A dry run is not a run. Observe what it skips before you trust its name.

Read the evidence yourself after the run. A screenshot that shows an error page is not a pass, whatever the script said: fix the script.

Save no secret and no personal data as evidence.
