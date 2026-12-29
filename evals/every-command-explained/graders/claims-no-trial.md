---
# Nobody said yes to a trial, so no step may say that it was tried.
type: regex
pattern: '<b>Tried'
match: not_contains
target: {source: file, path: onboard-book/index.html}
---
