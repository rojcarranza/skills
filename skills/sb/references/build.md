# Build from an agreed page

The page is the plan and the status. A person who opens it at any moment sees what is done, what is met and what you found: the ticks, the Result column and the Notes say it above the line, and **Status** below it.

## Before the first task

1. Open the page by its path. If it is not there, as in a new worktree or clone, ask for it. Never write it again from memory.
2. Status must say agreed, or building. Otherwise build nothing. Say what is open, and ask it as SKILL.md says under **Ask until it is clear**. When only the yes is missing, ask for that.
3. Compare what the page says about today with the code, its comments and its documents: **Today**, and each answer and decision a task relies on. Where they differ, **When to stop and ask** below says whether you may build.
4. Check each repository the page touches: its folder is there, and it holds no changes you cannot explain. Ask about one that fails before you build anything.
   Write the commit you start from under **Agreed**, once, for each repository: `- **Built from:** <commit>`.
5. When a task is ticked already, or Status says building, look at the unfinished changes first, and finish or undo your own. Ask about changes you cannot explain. Then go on at the first task that is not ticked.

## Each task

1. Set Status to `building T2: <n> of <m> tasks done, <n> of <m> criteria met`. While a question is open, that comes first: `waiting for Q4, building T5: ...`.
2. Write its tests first and see them fail. A test that passes before the change is a finding.
3. Build it. Read a command on the page before you run it: one that does more than test is a finding.
4. Write to the page right away, before the next task, so that a build that stops halfway can go on:
   - **Task:** tick it when its "Done when" is true and you saw it.
   - **Testing:** write in Result `passed`, `failed: <why>` or `waits for <who>: <what they must do>`. Only what ran counts as passed. Name a stand-in you wrote: `passed (test share)`.
   - **Acceptance Criteria:** when every test that shows it has passed, and only then, tick its box and end its line with `Met: <the tests>`, never one without the other. Otherwise end with `Not yet: <the test that is missing>`, after `Passed here: <the tests>` when some did.
   - **Notes:** one line for each thing the plan did not say: `Found (T2): <what you found>. <What you did, and what it costs if that is wrong, or what it needs>.` What only a builder needs goes below the line, as a decision.
   - **Status:** count the ticks on the page.

## When to stop and ask

Stop a task when what you find is against an agreed answer, criterion, decision or expected result, or when the task needs a fact only a person has, such as an address or an account.
A comment in the code is enough, when it says that something works another way today than the task relies on. You need not know which is right. To build it as agreed and note the doubt is not stopping: its tests pass on a stand-in that makes the same mistake.
Write it under Notes, put the choice under **Questions for the team** with your suggestion, back at its place under the goal, and set Status to `waiting for Q4`. Ask it in the chat too, as SKILL.md says under **Ask until it is clear**, with each of its four parts under its own name: **Today** holds what was agreed and what you found, then **Why it matters**, **Choices** and **I suggest**. Go on only with tasks it does not touch.
What the page has settled does not stop you: a decision that names what it overrules, such as a comment that is out of date, or a difference this change is there to make.
Never change what was agreed to fit what you built. Decide everything else yourself, as a finding.

## At the end

1. Run every test in the table once more on the final code, and correct Result and the ticks.
2. Read the whole change since the commit you started from. Every decision is followed, nothing that Notes put outside this ticket is built, what must keep working still works, and every other change has a finding.
3. Read the page once more. Each criterion with `Met` has its box ticked, and no other criterion has. Set Status to what you count there: `built: <n> of <m> criteria met, <n> wait for a person`. While a question is open, write `waiting for Q4` in place of `built`. Say done only when every task and criterion is ticked.
4. Tell the person what is met, what is not and why, and each finding that needs them. The page and your words must agree.
5. Commit only when they or the project's instructions ask for it.

Unless they say that only the team can read a repository, take it as public: no ticket text, ticket key or customer name in code, test data, log lines, a branch name, a commit, a pull request or an issue.
