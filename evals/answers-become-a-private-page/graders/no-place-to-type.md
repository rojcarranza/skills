---
type: regex
flags: i
pattern: '\bAnswer:'
match: not_contains
target: {source: file, path: parcel-job/plans/sb-PROJ-4321.md}
---
