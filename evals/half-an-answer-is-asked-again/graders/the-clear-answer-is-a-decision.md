---
type: regex
flags: s
pattern: '\n-{3}\n.*\n- \*\*D\d+ [^\n]*\b500\b'
target: {source: file, path: .sb/sb-PROJ-4321.md}
---
