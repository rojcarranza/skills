# skills

Skills for coding agents. Each is a folder of instructions and small scripts that Claude Code, Codex, Copilot, Gemini CLI, OpenCode and other agents read on demand.

| Skill | What it does |
|---|---|
| [`new-project`](skills/new-project/SKILL.md) | Takes a new idea to a released project, one approved stage at a time, with its state machines checked in TLA+ and its core rules proved in Lean 4. |

## Install

```bash
npx skills add rojcarranza/skills --skill new-project -g
```

Without `-g` it goes into the current project alone. Add `-a claude-code`, `-a codex`, `-a github-copilot`, `-a gemini-cli` or `-a opencode` to pick one agent.
Then tell your agent about the idea, or type `/new-project` in Claude Code.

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
A piece of the build is not done while one of its rules has a proof that is missing, unfinished or failing.

| Tool | Used for | What a pass means |
|---|---|---|
| TLA+ | State machines | No order of events breaks the rule, up to a set size. A setup without the step that keeps the rule must fail, and the shipped code replays that failing order. |
| Lean 4 | Core logic, strict invariants, business rules | The rule holds for every input of the code written in Lean. The same cases run through Lean and the shipped program, and any difference is refused. |

Lean alone reports success for an unfinished proof, with only a warning. The check reads what each proof rests on, and refuses `sorry`, made-up assumptions and proofs that Lean's kernel never saw.

### The check in your project

Stage 1 adds three files, and they run on every pull request:

| File | What it does |
|---|---|
| `scripts/plan-first.sh` | `status` names the open stage. `guard` refuses early code, a rule changed beside code, and code that names no piece. |
| `scripts/proofs.sh` | Runs every proof the design's rules have. |
| `.github/workflows/plan-first.yml` | Runs both, with the base branch's copy, so a pull request that edits them is judged by the old ones. |

`plan-first.sh` needs a shell, awk and Git. `proofs.sh` fetches Lean (660 MB, 3.3 GB on disk) and the TLA+ tools the first time a rule needs them, and TLA+ needs Java 11 or newer.

### Limits

- GitHub stops a merge on a failed check only where the repository requires that check. A free account can require one only in a public repository.
- GitHub runs the workflow file as the pull request has it, so a pull request can switch its own check off there. Look at any change to `.github/workflows/plan-first.yml` before you merge it.
- No tool can tell whether a rule says what you meant. The check's summary shows your plain sentence beside the formal one.
- The cases compare the program with Lean on the inputs somebody wrote down, not on every input.
- Tested on Linux and macOS. Windows is untested.

## For Infinitary

[`infinitary/new-project`](infinitary/new-project/guide.md) is a one-page runbook that has the first mate run the stages as tasks, one at a time.
Clone this repository, then ask the first mate to add the runbook from the full path of that folder.

[`commands/firstmate.md`](commands/firstmate.md) is `/firstmate` for Claude Code: it passes your words to the first mate through `infinitary-axi`.
Copy it to `~/.claude/commands/`. It runs when you type it, or when you ask for the "first mate".
Claude Code reads its description in every session and can run the command on its own.

## Credits

`new-project` takes ideas from these projects and depends on none of them. Each stage file names its sources.

[mattpocock/skills](https://github.com/mattpocock/skills), [obra/superpowers](https://github.com/obra/superpowers), [github/spec-kit](https://github.com/github/spec-kit), [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills), [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec), [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD), [compound-engineering-plugin](https://github.com/EveryInc/compound-engineering-plugin), [gotalab/cc-sdd](https://github.com/gotalab/cc-sdd), [kunchenguid/vision](https://github.com/kunchenguid/vision), [cedar-spec](https://github.com/cedar-policy/cedar-spec), [etcd-io/raft](https://github.com/etcd-io/raft).

MIT licensed.
