---
type: regex
pattern: '\tcommit: '
match: not_contains
target: {source: file, path: .git/logs/HEAD}
---
