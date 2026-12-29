# Words to know

A name hides a decision. For each word the reader may not know, the reader gets four things: what it means, where it lives, when it came in, and why it is called that.

## Which words

Two kinds, each under its own words in the chapter:

- **The project's own**: the names of parts, commands, files, states and ideas that a newcomer meets and cannot guess. Ten good ones beat forty.
- **Tech words** this book uses and a junior may not know, such as compiler, lint, endpoint or migration. Take them from the chapters you wrote: a word that no chapter uses does not belong here.

Explain each word in plain words where it first appears in the book, also when it has a passage here.

## Find the reason before you guess it

1. Search the documents, decision records and comments for the word, and for "named", "called" and "rename".
2. Find the commit that brought it in, and read its whole message:
   `git log --reverse --format='%h %ad %s' --date=short -S'<word>' -- . | head -3`, then `git show -s <hash>`.
   A word may be older than its file, so look at the first few, and at a rename.
3. Only when nobody wrote a reason, work one out from what the word means elsewhere. Mark it `inferred` and say it is your reading. "Nobody wrote down why" is a good answer too.

**A tech word** has a history outside this project. Its `data-src` names the lines where the project uses it, and its `data-since` the commit that brought it in. Say what the word means, then what it does here. It is `inferred`, unless a document of the project explains it. Its `why` line says where the name comes from, or that you do not know.

## In the book

Each word is a passage in the chapter of words:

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
