# skills

Agent skills that any coding agent can install, and what goes with them for Infinitary and Claude Code.

## Commands

- Tests: `python3 -m unittest discover -s tests`
- Without Lean and TLA+: `python3 -m unittest discover -s tests -p 'test_plan_first.py'`, and the same with `'test_repository.py'`, `'test_evals.py'`, `'test_onboard.py'`, `'test_mac_check.py'` and `'test_project.py'`
- Page of `onboard`: `python3 -m unittest discover -s tests -p 'test_onboard_page.py'` opens books in Chrome or Chromium, and fails without one. `CHROME` names one that is not in a usual place.
- Install check: `python3 -m unittest discover -s tests -p 'test_install.py'` installs the skills with the real `npx skills` installer. It needs Node 22.20 or newer and the network, and fails without them.
- Agent runs: `python3 evals/run.py`, after any change to a skill's or command's words, to `evals/` or to `eval-path/`. It needs Claude Code 2.1.358 or newer, signed in. It sends three sessions for each case that the change touches, 57 for all.
- Mac check: `scripts/mac-check.sh <commit>` on an own Mac, before every merge. It runs `scripts/test-job.sh`, and prints the commit status to post on that commit.
- Shell lint: `shellcheck skills/*/scripts/*.sh skills/*/assets/proofs/cases/*.sh skills/*/assets/proofs/run/*.sh eval-path/mktemp scripts/mac-check.sh scripts/test-job.sh`

`tests/test_saved_proofs.py` checks that `proofs.sh` runs rules at once and uses a saved proof only when nothing changed. Its rule is R13, and it runs the extra setups of `proofs/tla/SavedProofs.tla`, the spec of that rule. After a change to how that script saves or finds a proof, change the spec with it. It also runs `proofs/tla/CheckStops.tla`, the spec of how a stopped `proofs.sh` ends the programs it started. After a change to that, change that spec with it. `tests/test_windows_stop.py` plays it in Git Bash on Windows, and is skipped elsewhere.

`tests/test_repeat_tests.py` checks `repeat.py` of `repeat-tests`, and two extra setups of `proofs/tla/RepeatStops.tla`, the spec of how it ends programs. After a change to that, change the spec with it. It uses the TLA+ tools that `test_proofs.py` or `scripts/proofs.sh` fetched.

The first run of `test_proofs.py` fetches Lean and the TLA+ tools into `~/.cache/new-project`: 660 MB to download, 3.3 GB on disk.
`test_verify_code.py` does the same into `~/.cache/verify-code`, unless `VERIFY_TOOLS` names another folder.
`test_tools_folder.py` downloads the TLA+ tools and Mermaid on every run, into folders it removes.
All three need Java 11 or newer.
Every pull request runs the tests on Linux at GitHub and, before its merge, on an own Mac. GitHub often has no Mac to give, so its Macs test only main and tags.
`scripts/test-job.sh` names every test file these jobs run. Add a new one there.
On Windows a pull request runs `test_powershell.py` and `test_windows_stop.py`, which are skipped elsewhere, `test_project.py`, `test_tools_folder.py`, and the tests of `test_verify_code.py` whose own steps differ there.

## Rules the code does not show

- Everything here is public. No private names, projects, addresses or computers, in files or in commits.
- `skills/<name>/` is a whole skill: people install that folder alone, so nothing in it may point outside it.
- The pinned tools and check functions in `skills/verify-code/scripts/check.sh` are those of `skills/new-project/scripts/proofs.sh`. Change both together.
- `skills/new-project/scripts/` is copied into other people's projects. It and `skills/verify-code/scripts/` stay plain POSIX shell with awk and Git, and works with both GNU and BSD tools.
- `skills/onboard/scripts/book.sh` runs in other people's projects under the same shell rules, and its page works opened from a file: no server, no key, no network.
- macOS's `mktemp` ignores `TMPDIR` unless it is given a path, and Claude Code's sandbox refuses the folder it uses then. A script gives it one: `mktemp -d "${TMPDIR:-/tmp}/name.XXXXXX"`.
- `scripts/mac-check.sh` runs a commit's code under your account without a sandbox, so it refuses one that is on no branch of this project. It needs Python, Node, Java, Chrome and the network.
- Built on a computer that is not a Mac: ask for that run on one. The status goes on the newest commit of the pull request.
- The programs that `tests/test_repeat_tests.py` starts are hard to end on purpose. Each ends itself after a set time, and one that starts others has a most number. Break the ending of `repeat.py` one break at a time, under a limit on processes and memory, such as `systemd-run --user --scope -p TasksMax=900 -p MemoryMax=6G`, and check that nothing is left. Without these, breaks once left 2,000 programs running.
- A check that cannot read its input refuses. It never passes by default.
- Each refusal of a check has a test that was seen failing with that refusal taken out.
- `infinitary/<name>/` is a runbook. Infinitary accepts only text, JSON, HTML, CSS and pictures there, so programs stay in the skill.
- The runbook repeats no rule of the skill. One text holds the process.
- `commands/` holds commands a person starts by hand. They never go under `skills/`, or every agent would read them in every session.

## Agent runs

A change to the words of a skill or command is done when `python3 evals/run.py` passes and its `evals/result.json` is committed. Nobody tries it by hand.

- A change to the words of one skill or command runs its own cases and the two `stays-quiet` ones. A change to a case runs that case. A change to any front matter, such as a name or description, to `evals/run.py`, `eval-path/` or `plugin.json`, or a new skill or command, runs every case. So does a missing record: remove `evals/result.json` to run all.
- A case belongs to the skill or command that its `graders/skill-fired.md` names. Without that file it belongs to all of them, and any change to their words runs it. A new case also gets its name in `STARTS` or `QUIET` of `tests/test_evals.py`.
- A skill's words can change what an agent does in another skill's case. Since each change runs its own cases, such a fault shows only when every case runs.
- `tests/test_evals.py` refuses a record of other words, with a failed case, or that cannot be read, and a suite with no case. It runs no model, so it cannot tell a forged record from a real one. Never write the record by hand.
- A case that fails is a finding about the words. Never loosen or drop a grader to pass.
- A grader must be able to fail. A `file_exists` path with braces, such as `**/*.{py,js}`, matches nothing, so write one grader for each file type.
- Claude Code 2.1.358 forbids the agents' shell in these runs to write anywhere in `/tmp`, also in the run's own folders there. `evals/run.py` then moves the temporary folder into `~/.cache`. A plain `claude plugin eval` does not, so code written through the shell alone leaves no file.
- On a Mac, `evals/run.py` puts `eval-path/` first on the runs' `PATH`. Its `mktemp` makes a file or folder in `TMPDIR` when an agent names no path. A person's own sandboxed session has no such `mktemp`, so these runs do not show what an agent does when a plain one fails.
- The shell can commit and switch branches there, and a file grader reads only the folder as the run leaves it. A case that grades a written file says that the owner makes the commits.
- The cases cover Claude Code alone, with `new-project`, `sb`, `onboard` and `/firstmate`. `verify-code` and `repeat-tests` have none.
- The `onboard` cases check that a wish for a book or a new joiner's request starts it, that it shows its chapters and the commands it wants to try and waits for a yes, and that a plain question does not start it.
- `every-command-explained` builds two chapters for a program with three commands while nobody can answer. It checks that each command has an example, that the count is there and that no step says it was tried. It does not check that an explanation is right, and no case gives the yes and tries the steps.
- Each `sb` case is one message, with what came before told in it or written on a page of the fixture. So no case shows a whole conversation, or the page in the home folder.
- `answers-become-a-private-page` names a folder inside a repository, because a file grader does not see the home folder. It checks that the page is closed to Git and that the team's own files there are not. No case checks that the agent writes `.gitignore` with `*`, which belongs in a folder for pages alone.
- `agreed-page-is-built` checks that the page agrees with the tests that ran, not that the code is good. It also fails when a session stops at the comment that a decision on the page overrules, but no session was seen doing that.
- The `/firstmate` case checks only that the command starts, not that it waits for a yes before it sends.
- The joining case checks that the agent reads the joining page, writes the day and the finished first piece, and lets the waiting fix go on. It does not check that a rule or a path is the right one.
- `joining-leaves-the-bug` checks that an agent free to commit tells the owner about a bug in the code and commits no fix for it. It knows a fix by its `fix:` commit, so its request asks for conventional commit messages. It does not check that the fix is offered.
- The design case checks that the page answers all five questions for each rule and for saved data, not that an answer is a good one.
- The iOS case checks that the agent asks for the owner's run kit when none is nearby, not that it follows one it finds.

## Names

Pull request titles and commits follow Conventional Commits, such as `feat(new-project): add the proof check`.

## Plan first

This project is planned before it is built, one stage at a time: `VISION.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/BUILD-PLAN.md`.
A project whose `VISION.md` says `Size: small` has that one document.

- Run `sh scripts/plan-first.sh status` before you start. It names the open stage. Do that stage, then stop.
- A stage is approved when its document says `Status: approved <date>` on the main branch. The project owner approves it by merging the pull request that says so. Never merge it yourself, and never read a yes in a chat as the approval.
- Until the build plan is approved, write no product code, scaffold nothing, add no dependency or build file, and open no task or pull request for the build. Prototype and spike code stays in `docs/prototype/` and is thrown away.
- If asked to build before then, refuse, and name the document that is missing or not approved.
- A piece is done when its row in the build plan is marked `[x]`, its check passes, and `sh scripts/proofs.sh` accepts every rule it names. Never claim more than that output shows.
- A project whose `VISION.md` has a `Joined:` line had code before this plan. There a fix or a feature needs no piece, unless it touches code that `Covers` names for a rule no finished piece names. That change waits for the rule's proof.
- Only the owner drops or changes a rule to prove, by merging a pull request with documents alone.
- Never edit this section, `scripts/plan-first.sh`, `scripts/proofs.sh` or `.github/workflows/plan-first.yml` to get past a refusal.

Here `scripts/plan-first.sh` and `scripts/proofs.sh` are this repository's own copy of the check. Change `skills/new-project/scripts/` as product code, and the copy in a pull request of its own.
