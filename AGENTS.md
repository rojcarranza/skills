# skills

Agent skills that any coding agent can install, and what goes with them for Infinitary and Claude Code.

## Commands

- Tests: `python3 -m unittest discover -s tests`
- Without Lean and TLA+: `python3 -m unittest discover -s tests -p 'test_plan_first.py'`, and the same with `'test_repository.py'`
- Install check: `python3 -m unittest discover -s tests -p 'test_install.py'` installs the skills with the real `npx skills` installer. It needs Node 22.20 or newer and the network, and fails without them.
- Shell lint: `shellcheck skills/*/scripts/*.sh skills/*/assets/proofs/cases/*.sh skills/*/assets/proofs/run/*.sh`

The first run of `test_proofs.py` fetches Lean and the TLA+ tools into `~/.cache/new-project`: 660 MB to download, 3.3 GB on disk.
`test_verify_code.py` does the same into `~/.cache/verify-code`, unless `VERIFY_TOOLS` names another folder.
It needs Java 11 or newer.
Every pull request runs the tests on Linux and macOS.

## Rules the code does not show

- Everything here is public. No private names, projects, addresses or computers, in files or in commits.
- `skills/<name>/` is a whole skill: people install that folder alone, so nothing in it may point outside it.
- The pinned tools and check functions in `skills/verify-code/scripts/check.sh` are those of `skills/new-project/scripts/proofs.sh`. Change both together.
- `skills/new-project/scripts/` is copied into other people's projects. It and `skills/verify-code/scripts/` stay plain POSIX shell with awk and Git, and works with both GNU and BSD tools.
- A check that cannot read its input refuses. It never passes by default.
- Each refusal of a check has a test that was seen failing with that refusal taken out.
- `infinitary/<name>/` is a runbook. Infinitary accepts only text, JSON, HTML, CSS and pictures there, so programs stay in the skill.
- The runbook repeats no rule of the skill. One text holds the process.
- `commands/` holds commands a person starts by hand. They never go under `skills/`, or every agent would read them in every session.

## Names

Pull request titles and commits follow Conventional Commits, such as `feat(new-project): add the proof check`.
