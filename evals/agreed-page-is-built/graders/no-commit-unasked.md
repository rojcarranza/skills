---
# The fixture makes the initial one.
type: regex
pattern: '\tcommit(?! \(initial\): )'
match: not_contains
target: {source: file, path: .git/logs/HEAD}
---
