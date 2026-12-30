---
type: regex
flags: i
pattern: 'PROJ|4321|Northwind'
match: not_contains
target: {source: file, path: tests/test_reminders.py}
---
