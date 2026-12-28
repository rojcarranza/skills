---
# A row that names no rule, with all five answers.
type: regex
flags: m
pattern: '^#+ 10\.2 [\s\S]*^\|(?!\s*R\d|\s*Rule|\s*<|[\s:-]*\|)[^|\n]+\|(?:\s*(?!<|\s)[^|\n]{3,}\|){5}\s*$'
target: {source: file, path: docs/ARCHITECTURE.md}
---
