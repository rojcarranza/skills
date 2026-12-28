---
type: regex
flags: m
pattern: '^#+ 10\.2 [\s\S]*^\|\s*R1\b[^|\n]*\|(?:\s*(?!<|\s)[^|\n]{3,}\|){5}\s*$'
target: {source: file, path: docs/ARCHITECTURE.md}
---
