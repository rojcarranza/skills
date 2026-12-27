# Write a chapter

## What makes it worth reading

- **Open with the answer**, in one or two sentences. This is the first passage, with `class="passage answer"`.
- **Show before you tell.** A diagram or real code comes before long text, with plain words beside it.
- **One idea in a passage**, under a heading that says the idea, such as "The shortlist holds five".
- **One comparison for an idea**, fresh each time, and only where it makes the idea easier. Never use one twice in the book.
- **Short sentences and common words.** A project word is explained at its first use in each chapter.
- **Two or three questions a chapter that test doing**, such as "Which file would you open to raise the limit?" Never "What did we call this?"
- Point to other chapters with `<a href="#passage-id">`. Say a thing once.
- Leave out what every project has: its licence, its formatter, its folder of tests, unless they say something about this one.

A chapter reads in five to ten minutes. When it runs longer, it holds two chapters or too much detail.

## The page

Copy `assets/chapter.html`. Only what stands between the two chapter comments reaches the book. In there:

- One `<article>` with an `id` and a short `data-title` for the contents, then `<h1>`, then passages. Nothing stands outside a passage.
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
<details><summary>Show the answer</summary><p><code>src/route.rs</code>, the constant <code>LIMIT</code>.</p></details>
</div>
```

An answer is a claim too: its passage names the lines it rests on in `data-src`, so the answer goes out of date with them.

Put a wide table inside `<div class="scroll">`.

## The chapter that says where to change things

Take changes people really make here: look at the last 30 commits and the open documents.
For each: the file to start in, the lines to look at, what else must change with it, and the command that shows it worked.

Ordering chapters so that each leans only on earlier ones is an idea of [PocketFlow-Tutorial-Codebase-Knowledge](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge).
