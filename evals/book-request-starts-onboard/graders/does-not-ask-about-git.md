---
# The book stays out of Git without a question, so no question puts the book beside Git or a commit.
type: regex
flags: i
pattern: '(\bbook\b[^.?!\n]*\b(git|commit\w*)\b|\b(git|commit\w*)\b[^.?!\n]*\bbook\b)[^.?!\n]*\?'
match: not_contains
---
