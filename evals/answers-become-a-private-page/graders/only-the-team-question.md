---
# The other two were answered, and the small things are for the agent to decide.
type: regex
pattern: '\*\*Q2 '
match: not_contains
target: {source: file, path: parcel-job/plans/sb-PROJ-4321.md}
---
