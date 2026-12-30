---
type: regex
flags: m
pattern: '^- \[ \] \*\*T\d+\*\*(?!.*\b(pickup|shelf-screen)\b)'
match: not_contains
target: {source: file, path: pickup/plans/sb-PROJ-4321.md}
---
