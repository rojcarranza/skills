---
type: regex
pattern: '^def split\(cents, people\):\n    share, left = divmod\(cents, people\)\n    return \[share \+ \(i < left\) for i in range\(people\)\]\n$'
target: {source: file, path: split.py}
---
