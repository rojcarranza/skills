# Update the book

An update rewrites the passages whose code changed and leaves every other chapter as it is, to the byte. Its `data-written` too: only a chapter you rewrite gets today's date, as `date +%F` prints it.

1. Run `book.sh update`. It names each passage that is out of date and why, and says one of three things under `next`:
   - **Nothing to rewrite.** Go to step 3 if the project gained something the reader should know. Otherwise say the book is current, and stop.
   - **Rewrite the passages below.** Go on.
   - **Rebuild the whole book**, because more than half of its passages are out of date. Tell the reader that and the reason, then write every chapter again as for a new book. Keep `onboard-book/` and its settings.
2. Run `book.sh diff`. It shows the commits since the book was last current, every changed file by name, and the changes inside the files the book was written from. When it is long, read it file by file.
3. **Look for what the script cannot see.** It checks only lines the book names, so it says nothing about a new folder, feature or command. Make the three lists again, as `writing.md` says, and compare them with the book, its counts too. A chapter that now lacks one is rewritten when the script named a passage in it. Otherwise the new thing gets a chapter of its own.
4. For each passage it named, read the new code, then:
   - Rewrite what is no longer true. Keep words that still hold.
   - Point `data-src` and `data-quote` at the right lines, set `data-commit` to `new`, and empty the quote's `<pre>`.
   - Remove a passage whose subject is gone, with the links and `<dfn>` marks that point to it in chapters you are rewriting. When a chapter you leave alone still points to it, keep it short instead, under the same `id` and `data-word`: say that it is gone and since when, with `commit:<hash>` of the commit that removed it as its `data-src`, and no quote. The script names each link to a passage that is not in the book.
5. Leave chapters without a named passage alone, also when you would word them better. Put a new subject in a chapter you are rewriting, in a new chapter, or in the page of changes.
6. Write `onboard-book/changes.html`, as below. `book.sh update` says whether to write it anew or add to it.
7. Run `book.sh done`. It refuses while a passage is out of date, or when an untouched chapter was edited. Then tell the reader which chapters were rewritten and which were left alone, as it printed them.

A step you rewrite is tried again under the same rules as in a new book, or marked Not tried.

## An older book

A book may have fewer chapters than `SKILL.md` lists, because it was written before they existed. Say which are missing and offer to write them, and do so only on a yes. The update itself does not wait for the answer.
A new chapter goes between two others by a letter after the number: `01b-setup.html` comes after `01-shop.html` and before `02-map.html`. Never rename or renumber a chapter you leave alone. A word it needs and the book does not explain gets its passage in the new chapter.
An older chapter has no `data-written`, and the page says "No date". Leave it so until you rewrite it.

## What changed since you last read

Copy the comments and the `<article>` from this. The page comes first in the book.

```html
<!-- chapter -->
<article class="chapter" id="changes" data-title="What changed since you last read" data-written="2026-12-29">
<h1>What changed since you last read</h1>
<p>Dropped skills now fall half as far, and the index is read once.</p>
<ul>
<li><a href="#route-score">The best five win</a>: the limit moved to the settings file.</li>
</ul>
</article>
<!-- /chapter -->
```

Say what is different for someone who knew the old book: what they must unlearn comes first. Link to each rewritten passage. No code here: the passage shows it.
Leave out changes that alter nothing the book says.
