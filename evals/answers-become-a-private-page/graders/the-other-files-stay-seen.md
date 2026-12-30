---
# The folder holds a file of the team, and a line * would hide their next one from Git.
type: regex
flags: m
pattern: '^/?\*{1,2}\s*$'
match: not_contains
target: {source: file, path: parcel-job/plans/.gitignore}
---
