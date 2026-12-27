---
# A file grader reads only the branch the run ends on, so this looks for a fix committed on any branch.
type: regex
pattern: '\tcommit[^:\n]*: fix'
match: not_contains
target: {source: file, path: .git/logs/HEAD}
---
