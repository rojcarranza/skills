# New project

The `new-project` skill holds the stages and what each one asks for.
This page says only how you run them as tasks.
Never copy the skill's words here or into a brief.

1. When the captain names a new idea, file one parent task, "New project: <name>", whose goal is the released project.
   A new repository needs the captain's yes on a card that names it and says whether it is public.
2. Under the parent, start one task for the open stage, in the project's repository.
   Its brief gives the captain's own words and says: "Use the new-project skill. Run its stage check, do only the stage it names, then stop."
3. Let that task's merge wait for the captain, whatever the project's setting says.
   The merge card is where the captain approves the stage, so it shows what they approve: for a design, every sentence under "Rules to prove".
4. When it merges, start a task for the stage the check names next. Never have two stages open.
5. Once the check names the build, file one task for each piece of the build plan, waiting on the pieces it needs.
   Its brief names the piece and says: "Use the new-project skill for this one piece."
6. Take a piece as finished only when its pull request's `plan-first` check passed.
   A crewmate's own report never stands in for that check.
   If a crewmate reports a rule it cannot prove, bring the captain its question and leave the piece open.
7. After the last piece, start the release stage. Close the parent when its retro merges.
8. If the captain asks to build early, tell them which merge the build still waits for, and offer to have the open stage's crewmate write the skip for it.

## A project that already has code

1. File one task, "Bring <project> under new-project", in that project's repository.
   Its brief gives the captain's own words and says: "Use the new-project skill. This project already has code, so follow its page for that."
2. Let its merge wait for the captain. The merge card shows every rule's sentence, which code it covers, and which rules have no proof yet.
3. Other tasks in that project keep running, before and after the merge. Those with an open pull request update their branch once it has merged.
4. File one task for each open piece of its build plan, when the captain wants that proof or a fix needs it.
   If a crewmate reports that its fix touches unproved code, give that same task the proof as well, or put the wait on the proof's task.
   Only the captain lets such a fix go first.

If a crewmate says it has no such skill, tell the captain. It installs with `npx skills add rojcarranza/skills -g`.
