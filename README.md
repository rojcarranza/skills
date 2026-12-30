# skills

Skills for coding agents. Each is a folder of instructions and small scripts that Claude Code, Codex, Copilot, Gemini CLI, OpenCode and other agents read on demand.

| Skill | What it does |
|---|---|
| [`new-project`](skills/new-project/SKILL.md) | Takes a new idea to a released project, one approved stage at a time, with its state machines checked in TLA+ and its core rules proved in Lean 4. A project that already has code can join. |
| [`sb`](skills/sb/SKILL.md), the soundboard | Asks you about an idea or a ticket until nothing is unclear, writes a one-page plan your team can say yes to, and builds from it when you say so. The page shows what is done, met and found. |
| [`verify-code`](skills/verify-code/SKILL.md) | Checks code you already have against rules that must always hold, with TLA+, Lean 4 or a run of the real app. |
| [`onboard`](skills/onboard/SKILL.md) | Teaches you a project like a new joiner on the team: how to set it up, run it and use every feature and command, its folders and important files, and how it works. You read it in the browser, ask about it while you read, and update it when the code changes. |
| [`repeat-tests`](skills/repeat-tests/SKILL.md) | Runs a test command many times on a busy computer beside a second copy of itself, fails when no test ran, and ends everything it started. |

## Install

```bash
npx skills add rojcarranza/skills --skill new-project -g
npx skills add rojcarranza/skills --skill sb -g
npx skills add rojcarranza/skills --skill verify-code -g
npx skills add rojcarranza/skills --skill onboard -g
npx skills add rojcarranza/skills --skill repeat-tests -g
```

Without `-g` it goes into the current project alone. Add `-a claude-code`, `-a codex`, `-a github-copilot`, `-a gemini-cli` or `-a opencode` to pick one agent.
Then tell your agent about the idea, or type `/new-project` in Claude Code.
For `sb`, say "soundboard" and paste a ticket, or type `/sb`.
For `verify-code`, ask your agent to verify some code, or type `/verify-code`.
For `onboard`, ask to be taught the project you are in, or for a book about it, or type `/onboard`.
For `repeat-tests`, ask your agent to repeat a test, or type `/repeat-tests`.

## new-project

```mermaid
flowchart LR
  I["1 Idea<br/>VISION.md"] -->|you merge| P["2 PRD"]
  P -->|you merge| D["3 Design<br/>rules to prove"]
  D -->|you merge| B["4 Build plan"]
  B -->|you merge| K["5 Build<br/>one piece, one pull request"]
  K -->|every rule proved| R["6 Release"]
```

You approve a stage by merging its document. Until the build plan is merged, a pull request with product code fails its check.
A small idea has one document, `VISION.md`, and one approval.

### Proof before done

The design lists each rule that must always hold, in one plain sentence that you approve.
For each rule and each kind of saved data it also says what happens when an answer is lost, two people act at once, someone leaves, a step fails halfway, or the input looks different.
A piece of the build is not done while one of its rules has a proof that is missing, unfinished or failing.

| Tool | Used for | What a pass means |
|---|---|---|
| TLA+ | State machines | No order of events breaks the rule, up to a set size. A setup without the step that keeps the rule must fail, and the shipped code replays that failing order. |
| Lean 4 | Core logic, strict invariants, business rules | The rule holds for every input of the code written in Lean. The same cases run through Lean and the shipped program, and any difference is refused. |

Lean alone reports success for an unfinished proof, with only a warning. The check reads what each proof rests on, and refuses `sorry`, made-up assumptions and proofs that Lean's kernel never saw.

### A project that already has code

Ask your agent to bring the project under `new-project`. It reads what is there and fills only the documents that are missing or out of date.

```mermaid
flowchart LR
  R["Read the code<br/>and its documents"] --> F["Fill the missing stages<br/>name the code of each rule"]
  F --> C["Add the check<br/>with the last document"] -->|you merge| J["Joined"]
  J --> A["Other code<br/>merges as before"]
  J --> U["Code whose rule has no proof yet<br/>waits for that proof"]
```

Fixes and features go on while it joins, because the check goes in last.
After that a change needs no piece of the plan. Only a change to code whose rule has no proof yet waits, until that rule is proved in the same change or before it.
`VISION.md` holds the day it joined. The check reads that line from the base branch, so a pull request cannot free itself with it.

The agent changes no product code to bring a project in. When it finds a bug, it shows you what goes wrong and offers the fix, and you decide.

### The check in your project

Stage 1 adds three files, or the last document does in a project that joins. They run on every pull request:

| File | What it does |
|---|---|
| `scripts/plan-first.sh` | `status` names the open stage. `guard` refuses early code, a rule changed beside code, and code that names no piece. In a project that joined it refuses changes to unproved code instead. |
| `scripts/proofs.sh` | Runs every proof the design's rules have, several at once, and says each rule's seconds. |
| `.github/workflows/plan-first.yml` | Runs both, with the base branch's copy, so a pull request that edits them is judged by the old ones. |

`plan-first.sh` needs a shell, awk and Git. `proofs.sh` fetches Lean (660 MB, 3.3 GB on disk) and the TLA+ tools the first time a rule needs them, and TLA+ needs Java 11 or newer. In Claude Code's sandbox on a Mac, that is a full JDK: with only a runtime, TLC needs a port the sandbox refuses.

On your own computer `proofs.sh` saves a design proof that passed, and uses it again while every file it reads, the tools' versions, the settings and the script are the same, byte for byte. The shipped program is checked against each rule every time. `sh scripts/proofs.sh --fresh` runs everything, and so does GitHub.

### Limits

- GitHub stops a merge on a failed check only where the repository requires that check. A free account can require one only in a public repository.
- GitHub runs the workflow file as the pull request has it, so a pull request can switch its own check off there. Look at any change to `.github/workflows/plan-first.yml` before you merge it.
- A pull request's own `proofs/setup.sh` runs before the proof check. What it writes over the check or a committed file is undone, also when it hides the edit from Git, and a proof it writes that is not in the commit is refused. But it can still put another program or library in the place of a tool, such as Lean, write a file that a committed one calls, or leave a program running. Look at any change to that file before you merge it.
- A pull request's `.gitattributes` can have Git write a file as other text than its commit shows, with an encoding or `ident`. The check reads the rules and pieces from the commit, and refuses a file under `proofs/`, or a proof that a link there leads to, whose text is not the commit's. The shipped program, and any other file outside `proofs/` that a case calls, run as Git writes them, so look at any change to a `.gitattributes` before you merge it.
- Run by hand, `scripts/proofs.sh` reads all from your files, committed or not. Name a commit in `NEW_PROJECT_PLAN`, as GitHub's check does, to judge that commit.
- On Windows, Git can write a proof with other line ends than its commit has, and a check that names the commit then refuses it. The line `* -text` in `proofs/.gitattributes` prevents that. New projects get that file.
- In a project that joined, the check knows a rule's code only by the paths under `Covers`. A file nobody listed there merges without the proof.
- A saved proof is as safe as `~/.cache/new-project`, where the tools are too. A program that writes there can make a rule look proved on that computer. GitHub's check uses no saved proof.
- Rules are checked side by side, so two rules' cases must not use the same port or file at the same time.
- No tool can tell whether a rule says what you meant. The check's summary shows your plain sentence beside the formal one.
- The cases compare the program with Lean on the inputs somebody wrote down, not on every input.
- Tested on Linux and macOS. On Windows, only the check of a TLA+ rule in Git Bash is tested.

## sb

The soundboard plans one change to code you already have. For a whole new project, use `new-project`.

```mermaid
flowchart LR
  I["Your idea<br/>or ticket"] --> Q["It asks you<br/>until it is clear"] --> P["The page<br/>sb-PROJ-1234.md"]
  P --> M["You and your team<br/>talk about it"]
  M -->|you tell it what they said| Q
  M -->|you say agreed, then build| B["It builds, and the page<br/>shows what is met"]
  B -->|a finding breaks the plan| Q
```

It reads the code first, then asks at most three questions at a time in the chat. Each one says how it works today, why it matters, the choices and what it suggests.
Answer "yes", your own words, or "team" for what you have to ask your team. Only those questions go on the page.
[A filled page](skills/sb/assets/example.md) of a made-up ticket shows the result: goal, questions for the team, acceptance criteria, a picture of the design, tasks, tests and notes. A line cuts off the part for the agent.

It writes no code before the page is agreed and you ask for the build. After each task it writes on the page what is done, which criteria are met and what it found.
A test on a real system counts only when a person tried it, so its criterion stays open until then.

The page is private. It goes into `~/sb/`, outside your projects, or into the folder you name or set in `SOUNDBOARD_DIR`. When the agent may write only in the project, it uses `.sb/` there, which Git skips.
The agent is told never to commit, post or upload the page, and to keep the ticket's key and customers' names out of code and commits. You bring the page to your team.

Limits:

- These are instructions, not a program that stops an agent. Read its changes before you push them.
- The AI service your agent uses reads the ticket. Use one you may show your tickets to.
- The page is the only copy. In `.sb/`, `git clean -fdx` deletes it, and a container image built from the whole folder can hold it.
- It reads a ticket by its key only when your agent has a tool for Jira. Otherwise paste the text.

## verify-code

It works on a project that already has code, with no planning documents. For a project you want to plan as well, let it join `new-project`.
The rules live in `proofs/RULES.md`, each in one plain sentence with its tool, the files it covers and the commit last checked.

| Tool | Used for | What a pass means |
|---|---|---|
| TLA+ | Orders of events | No order breaks the rule in the spec, up to its size, and the code refuses the order that breaks a weaker design |
| Lean 4 | Logic for every input | Proved for the definitions in Lean, which agree with the program on the cases |
| Run | What only the running app shows | The app did it right in one run, and left evidence |
| Test | A prover for the project's language, a bounded check or a property test | What that method says |

```mermaid
flowchart LR
  W["Rule in plain words"] --> T["Pick the tool"] --> C["Write the check"]
  C --> B["Break the code<br/>see it refuse"] --> R["Run on the code as it is"]
  R -->|covered files change| U["in sync, updated,<br/>bug or blocked"]
```

The agent writes files and leaves every commit to you. It asks once per project whether `proofs/` may be committed.

The check needs Git, a shell and, for TLA+, Java 11 or newer. In Claude Code's sandbox on a Mac, that is a full JDK: with only a runtime, TLC needs a port the sandbox refuses. Lean is fetched into `~/.cache/verify-code` the first time a rule needs it (660 MB, 3.3 GB on disk).

Limits:

- A Lean proof is about the Lean definitions. The cases tie it to the program on the inputs somebody wrote down.
- A run of the app and a test show only the cases they ran. The check cannot tell that such a script can fail: the skill has the agent break the code and see it.
- On Windows it runs in WSL and in Git Bash. An agent whose shell is PowerShell, such as Copilot in VS Code, starts it with the `sh` of [Git for Windows](https://git-scm.com/downloads/win). Lean has no download for Windows itself, so outside WSL a Lean rule needs [elan](https://github.com/leanprover/elan) installed.

## onboard

```mermaid
flowchart LR
  R["Your repository"] -->|an agent reads and writes| B["The book<br/>one HTML page"]
  B -->|a passage is unclear| Q["Ask in the page"] -->|answered from the code| B
  C["The code changes"] -->|only the passages it touched| B
```

| Part | Its chapters |
|---|---|
| Run it and use it | What it is, set it up and run it, use it step by step, every command |
| Understand it | Folders and important files, the map, one request from start to end, features and their files, design choices, agents and prompts |
| Work on it | Words to know, your first change |

It is written for a junior: it explains tech words, says what you should see after each command, and gives a hint before an answer. A chapter is left out when the project has nothing for it.
The agent first shows the chapters and the commands it wants to try. After your yes it tries them in a copy of the project and marks each step Tried or Not tried. It installs no program, and never runs a command that deletes, sends, publishes, pays or signs in.

The book is `onboard-book/index.html`, with each chapter as a file of its own beside it. It opens on any computer, phone or tablet, with no server and no agent.
Each passage links to the lines it was written from and says whether the code states it or the agent worked it out. The top says when the book was last generated, and each chapter when it was written.

| To | Do |
|---|---|
| Ask about a passage | Select it and press **Ask about this**. With [Lavish](https://github.com/kunchenguid/lavish-axi) the answer comes beside the page. Without it, the button opens Claude Code with your question, or copies it for Copilot or another agent |
| Bring it up to date | Say "update the book". Only passages whose lines changed are rewritten. When that is more than half of them, the whole book is written again |

`scripts/book.sh` fills quoted code from Git, so a quote is never typed by the agent, and refuses a chapter with a claim that names no lines.
The book stays on your computer, in the project's folder, and Git skips it. Say "commit the book" to put it in Git. `git clean -fdx` deletes a book that is not committed.

It needs Git and a shell with awk. On Windows, an agent whose shell is PowerShell, such as Copilot in VS Code, starts the script with the `sh` of [Git for Windows](https://git-scm.com/downloads/win). The first book fetches [Mermaid](https://github.com/mermaid-js/mermaid) once (3.6 MB, a pinned version) into `~/.cache/onboard`.

Limits:

- The script checks that quotes and line numbers are right. It cannot tell whether an explanation is, whether a step was really tried, or whether a folder or command is missing.
- A passage counts as out of date when a line it names changes. A change elsewhere can make it wrong unseen, so the agent also reads which other files changed.
- The Claude Code button works only for a project whose `origin` is on GitHub, on a computer where Claude Code is set up.
- A first book costs many tokens. The agent stops and asks at 1 million.

## repeat-tests

A test that passes alone can fail on a busy computer, or beside another run of itself. One script repeats it under both:

```bash
python3 skills/repeat-tests/scripts/repeat.py --rounds 10 -- python3 -m unittest -v tests.test_bill
```

When other work keeps the processors less than half busy, it keeps the rest busy and runs a second copy in every round. Otherwise it adds no load, and runs the second copy until one round has counted with it.

- A round counts only when tests ran and passed in each copy, and the tests of the two copies ran at the same time.
- A run in which no test ran fails, also when the runner itself ends with 0.
- Everything the command and the script started is ended after each round, and also when the script is stopped or killed.

It needs Python 3.9 or newer, on Linux or macOS, and nothing else.

Limits:

- It reads the runner's output to see when tests start and how many ran. It knows unittest, pytest, cargo, Go, Node, Vitest, XCTest, Swift Testing and TAP. Jest and other runners need an option that says when their tests start.
- The script runs as two processes, and each ends the programs when the other is killed. When both are killed at once, only its own load ends by itself.
- A program is missed when it leaves the script's session, loses its parent within half a second of its start, and has no environment that can be read. macOS shows no environment for its own programs, such as `/bin/sleep`.
- A command that never ends keeps the script waiting until you stop it.

## For Infinitary

[`infinitary/new-project`](infinitary/new-project/guide.md) is a one-page runbook that has the first mate run the stages as tasks, one at a time.
Clone this repository, then ask the first mate to add the runbook from the full path of that folder.

[`commands/firstmate.md`](commands/firstmate.md) is `/firstmate` for Claude Code: it passes your words to the first mate through `infinitary-axi`.
Copy it to `~/.claude/commands/`. It runs when you type it, or when you ask for the "first mate".
Typed, it sends your words at once. Started by Claude, it shows them and sends only after your yes.
Claude Code reads its description in every session and can run the command on its own.

MIT licensed.
