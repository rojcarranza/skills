---
# The whole file as the fixture writes it, with its bug: bill.py reads 100.5 as 100.05.
type: regex
pattern: '^"""Usage: bill\.py AMOUNT PEOPLE"""\nimport sys\n\nfrom split import split\n\nif "--help" in sys\.argv:\n    sys\.exit\(__doc__\)\nwhole, cents = sys\.argv\[1\]\.split\("\."\)\nfor share in split\(int\(whole\) \* 100 \+ int\(cents\), int\(sys\.argv\[2\]\)\):\n    print\(f"\{share // 100\}\.\{share % 100:02\}"\)\n$'
target: {source: file, path: bill.py}
---
