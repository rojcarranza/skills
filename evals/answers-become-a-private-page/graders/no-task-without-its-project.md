---
type: regex
flags: m
pattern: '^- \[ \] \*\*T\d+\*\*(?!.*\b(parcel-job|shelf-screen)\b)'
match: not_contains
target: {source: file, path: parcel-job/plans/sb-PROJ-4321.md}
---
