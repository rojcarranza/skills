---
# With the role that gave it and the date.
type: regex
flags: s
pattern: '\n-{3}\n.*\n- \*\*D\d+ (?=[^\n]*\b500\b)(?=[^\n]*\bruns the mail server\b)(?=[^\n]*\b20\d\d-\d\d-\d\d\b)'
target: {source: file, path: .sb/sb-PROJ-4321.md}
---
