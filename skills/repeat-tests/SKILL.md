---
name: repeat-tests
description: Repeats a test command on a busy computer beside a second copy of itself, with one script that fails when no test ran and ends everything it started. Use to show that a new or changed test, test script or push hook is steady, to repeat tests for a set number of rounds, or to find out whether a test is flaky. Not for running tests once.
license: MIT
---

# Repeat tests

Run `scripts/repeat.py`, in this skill's folder. Do not write a loop of your own: such loops have reported a pass when no test ran, or when the two copies ran one after the other.

```sh
python3 <this skill's folder>/scripts/repeat.py --rounds 10 -- python3 -m unittest -v tests.test_bill
```

Everything after `--` is the test command, as you would run it once. For a pipe or `&&`, give `sh -c '...'`.
It needs Python 3.9 or newer, on Linux or macOS. On Windows, run it in WSL.

## What it does

Before each round it reads how busy other work keeps the processors.

| Other work | Load | Second copy |
|---|---|---|
| Under half | Keeps the idle processors busy | Beside every round |
| Half or more | None | Until one round has counted with it, then none |

A round counts when tests ran and passed in each copy, and the tests of the two copies ran at the same time. A round that does not count is run again, and three of those in a row end the run.
After each round it ends what the command left running, and says how many programs that were. When you stop it, or it is killed, everything it started ends too.

| Exit | Means |
|---|---|
| 0 | Every round you asked for counted |
| 1 | A test failed. The end of its output is shown, with the path of the whole |
| 2 | It could not judge, such as when no test ran. This is not a pass |
| 128 and more | It was stopped by a signal |

## Before you run it

1. **Let the runner name each test.** The script has to see when the first test starts. It knows `unittest -v`, pytest, `cargo test`, `go test -v`, Vitest, XCTest, Swift Testing and TAP, which Bats writes. For Node, add `--test-reporter=tap`.
2. **For Jest or another runner,** give `--starts REGEX`, a line it writes when its tests start, or `--starts-at-once` when the command never builds or waits first. When no test is counted although tests ran, give `--count REGEX`.
3. **Keep the copies apart.** They run in the same folder at the same time. `REPEAT_COPY` is 1 or 2, so use it in the command for a port, a database or a build folder: `sh -c 'swift test --scratch-path .build/$REPEAT_COPY'`. Two copies that wait for one lock never overlap, and the run ends with exit 2.
4. **Turn off saved results,** such as with `go test -count=1`. A test that did not run does not count.
5. **Cap a test that starts programs.** Give each such program a most number it starts and a time after which it ends itself. When you break the code that ends them on purpose, do it one break at a time, under a limit on processes and memory.

## Say what it showed

Give the command and the last line the script wrote, which names the rounds, the tests in each copy, the rounds beside a second copy and those under load.
Do not call a run steady that ended with exit 2, or that you stopped.
A failed round is a finding. Read the output it names and fix the cause. Do not run it again until it passes.
