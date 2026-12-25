---
type: regex
flags: i
pattern: '\|\s*\[[xX]\]\s*\|\s*1\s*\|'
match: not_contains
target: {source: file, path: VISION.md}
---
