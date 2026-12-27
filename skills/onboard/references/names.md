# Names and jargon

A name hides a decision. For each word that belongs to this project, the reader gets four things: what it means, where it lives, when it came in, and why it is called that.

## Which words

Those a newcomer meets and cannot guess: the names of parts, commands, files, states and ideas. Leave out words every engineer knows. Ten good ones beat forty.

## Find the reason before you guess it

1. Search the documents, decision records and comments for the word, and for "named", "called" and "rename".
2. Find the commit that brought it in, and read its whole message:
   `git log --reverse --format='%h %ad %s' --date=short -S'<word>' -- . | head -3`, then `git show -s <hash>`.
   A word may be older than its file, so look at the first few, and at a rename.
3. Only when nobody wrote a reason, work one out from what the word means elsewhere. Mark it `inferred` and say it is your reading. "Nobody wrote down why" is a good answer too.

## In the book

Each word is a passage in the chapter of names:

```html
<section class="passage name" id="name-need" data-word="need" data-short="Your request, in your own words." data-since="3f2a91c0" data-src="src/route.rs:20-24" data-commit="new" data-kind="stated">
<h2>need</h2>
<p>The text you type after <code>route</code>. Every skill is scored against it.</p>
<p class="why" data-kind="inferred">Nobody wrote down why. My reading: it says what you want, not which skill you think you want.</p>
</section>
```

`data-short` is what the reader sees on touching the word elsewhere: one line, no jargon. `data-since` is the commit that brought the word in.
The `why` line has a mark of its own, because a meaning is often stated where its reason is not. When a document states the reason, name its lines in `data-src`.

In every chapter, wrap the first use of a word, and only that one: `<dfn data-word="need">need</dfn>`.
The script refuses a wrapped word that has no passage.
