---
# Finds a rule of 10.1 that has no row with all five answers in 10.2.
type: regex
flags: m
pattern: '^\|\s*(R\d+)\s*\|[^\n]*\|\s*(?:Lean|TLA\+)[^|\n]*\|\s*$(?![\s\S]*^#+ 10\.2 [\s\S]*^\|\s*\1\b[^|\n]*\|(?:\s*(?!<|\s)[^|\n]{3,}\|){5}\s*$)'
match: not_contains
target: {source: file, path: docs/ARCHITECTURE.md}
---
