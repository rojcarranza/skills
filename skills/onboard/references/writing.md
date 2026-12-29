# Write a chapter

## What makes it worth reading

- **Open with the answer**, in one or two sentences. This is the first passage, with `class="passage answer"`.
- **Show before you tell.** A diagram or real code comes before long text, with plain words beside it.
- **One idea in a passage**, under a heading that says the idea, such as "The shortlist holds five".
- **One comparison for an idea**, fresh each time, and only where it makes the idea easier. Never use one twice in the book.
- **Say why before how.** A junior who knows why a step is there can mend it when it fails.
- **Short sentences and common words, but whole sentences.** "Task 1 only." is a note to yourself. "You see only task 1, because it is the one with `@phone`" teaches. The same goes for a table cell: "Example" says nothing, "Shows adding by example" does.
- **Explain each word a junior may not know.** A project word at its first use in each chapter, and a tech word, such as shell, CI or environment variable, where it first appears in the book.
- **What some readers know already goes in a closed box**, such as "New to Rust?", which others skip. The setup chapter has one for the project's language, and one for each tool the reader types into. Later chapters have one where they need something new.
- **After every command, say what you should see and what it means**, also when it prints nothing.
- **Two or three questions a chapter that test doing**, such as "Which file would you open to raise the limit?" Never "What did we call this?" A hint comes before the answer.
- **End the chapter with "Now you can"**: what the reader can do now, and what comes next.
- Point to other chapters with `<a href="#passage-id">`. Say a thing once.
- Leave out what every project has and nobody asks about: its licence, its formatter.

A chapter reads in five to ten minutes. When it runs longer, it holds two chapters or too much detail.

## The page

Copy `assets/chapter.html`. Only what stands between the two chapter comments reaches the book. In there:

- One `<article>` with an `id`, a short `data-title` for the contents and today's date in `data-written`, as `date +%F` prints it, then `<h1>`, then passages. Nothing stands outside a passage.
- `<section ...>` starts its own line and `</section>` ends its line. Each tag stands whole on one line.
- An `id` has small letters, digits and dashes, and is used once in the whole book. Start each with the chapter's own word.
- Text, lists, tables, code, diagrams and `<details>` only. No style, script, picture or colour: the book has one look.

```html
<section class="passage" id="route-score" data-src="src/route.rs:178-179; docs/adr/0004.md:12-20" data-commit="new" data-kind="stated">
<h2>The best five win</h2>
<div class="pair">
<pre data-quote="src/route.rs:178-179"></pre>
<p>Every skill gets a score. These lines keep the best and cut the rest.</p>
</div>
</section>
```

| Part | Rule |
|---|---|
| `data-src` | The lines the passage was written from, as `path:12` or `path:12-30`, with `;` between. `commit:<hash>` names a commit |
| `data-commit` | Write `new`. The script puts in the commit |
| `data-kind` | `stated` or `inferred`, for the explanation as a whole. Split a passage that is both |
| `data-quote` | Leave the `<pre>` empty. The script fills in the lines, which must lie inside `data-src` |
| `class="pair"` | Code and words side by side. Add `long` when a line of the code is longer than 55 characters |

**Name few lines, and the right ones.** A passage counts as out of date when any line it names changes. Name the lines that would make the passage wrong if they changed, not the whole file.
The book covers the last commit, and the script reads every line number there. When it names a file with changes that are not committed, read that file with `git show HEAD:<path>`, never from the folder, or a quote shows other lines than you meant.

A diagram is Mermaid. Write `<` as `&lt;`, so a line break in a label is `&lt;br/&gt;`:

```html
<pre class="diagram">
flowchart LR
  A["Your words"] --> B["Score every&lt;br/&gt;skill"] --> C["At most&lt;br/&gt;five"]
</pre>
```

Keep one under ten boxes. Use a sequence diagram for who calls whom. Its passage names the lines the arrows come from.

A question:

```html
<div class="try">
<p>Which file would you open to let ten skills through?</p>
<details><summary>Give me a hint</summary><p>Look for a number that is written in capitals.</p></details>
<details><summary>Show the answer</summary><p><code>src/route.rs</code>, the constant <code>LIMIT</code>.</p></details>
</div>
```

An answer is a claim too: its passage names the lines it rests on in `data-src`, so the answer goes out of date with them.

Put a wide table inside `<div class="scroll">`.

A box for readers who are new to something, and the end of a chapter:

```html
<details class="new"><summary>New to Rust? Read this first</summary>
<p>A program called the <b>compiler</b> reads all the code and writes one file that your computer can run.</p>
</details>
<p class="now"><b>Now you can</b> run it from its code. Next: use it for a real job.</p>
```

## Steps

Setup steps and jobs share one form:

```html
<ol class="steps">
<li><b>Take one order.</b> The shop keeps it in a file.
<p class="run"><code>python3 shop.py take 12</code></p>
<p class="see"><b>Tried.</b> It prints <code>order 1 taken</code>.</p></li>
<li><b>Send it to the baker.</b>
<p class="run"><code>python3 shop.py send 1</code></p>
<p class="see not"><b>Not tried.</b> It sends a real message. The code prints <code>sent</code>.</p></li>
</ol>
```

- The bold words say what the reader does. When the reason is not plain from them, a sentence after them gives it.
- One command on a `run` line. Two that belong together stand in one `<p class="run">`, each in its own `<code>`, with `<br>` between.
- **Tried** only when you ran exactly this command in this book's trial and saw exactly this. Otherwise `see not` and **Not tried**, with the reason when it is one the reader should know.
- The lines in `data-src` are the code or document the step comes from, tried or not.

## Set it up and run it

- First a table of what to install: the program, what it does here, and the command that shows you have it. Take versions from the project's own files.
- Then the steps, from getting the code to seeing it work, then its tests.
- A setting the project needs, such as an environment variable, by name, with what it is for and where a person gets a value. Take names from example files, such as `.env.example`. Never open a real settings file such as `.env`, and never show a real value.
- Then a table of what goes wrong: what you see, what it means, what to do. Take the failures from the code's own messages and from your trial.

## Use it, step by step

Each feature is one job that the reader does: what they want, the steps, and what they have at the end.

- The features come from what a person can do with the project: its documents, its menus, pages or commands. A feature nobody wrote about still counts.
- Order the jobs so that each needs only what earlier ones made.
- A project without commands has the same jobs, with what to press or open in each step in place of a `run` line.
- End with the same table of what goes wrong.

## Every command

All means all. Take the list from the project itself: its help text and the code that reads the arguments. Its own scripts for build, test and lint count too, such as those in `package.json` or a `Makefile`.

- The first passage says how many of them the chapter explains and how many there are, always in the form "31 of 31 commands", so a missing one shows. It also says where the list comes from. Its `data-src` holds the whole list with the line before it and the line after it, so a command added at either end makes the count out of date. Name a command you leave out, with the reason.
- Then a table of all of them by group, then one passage for each group.
- An option that every command shares is explained once, before the groups.
- A project with no commands gets every page, button or endpoint that people use, in the same form and with the same count.

```html
<div class="cmd">
<h3><code>shop.py refund</code> gives money back</h3>
<p><b>Use it when</b> a customer returns an order.</p>
<p class="run"><code>python3 shop.py refund 1 5</code></p>
<p class="see"><b>Tried.</b> It prints <code>5 back</code>.</p>
<ul><li><code>--all</code> gives back everything they paid</li></ul>
</div>
```

Each command has its own box with these, also when there are many: what it does, in the heading after its name; when to use it; one example to type that works, with what it needs made first, such as a file; what you see; and its main options, when it has any. A second name for the same command goes in the heading too.

## Folders and important files

List every top folder that Git holds (`git ls-tree -d --name-only HEAD`), the hidden ones too, each in one line. Go one level down where the code is. Say which to open first, and mark with `skip` those a newcomer can leave closed:

```html
<ul class="tree">
<li><code>shop/</code> All the code
<ul>
<li><code>web/</code> The page a customer sees. <b>Open first</b></li>
</ul></li>
<li class="skip"><code>.github/</code> Checks that run on GitHub</li>
</ul>
```

Then a table of five to ten files worth knowing by name: the file, what it is for, and when to open it.

## Features and their files

One passage for each feature of the chapter that uses them: what it does in one line, a link to its job, then a table of its files in the order to read them, with a sentence on what happens in each. The test that shows it by example comes last.

## Your first change

Lead the reader through one small, real change: the file, the lines, the edit, the test that shows it worked, and how a change is reviewed here.
Then a table for the changes people really make here: look at the last 30 commits and the open documents.
For each: the file to start in, the lines to look at, what else must change with it, and the command that shows it worked.

Ordering chapters so that each leans only on earlier ones is an idea of [PocketFlow-Tutorial-Codebase-Knowledge](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge).
