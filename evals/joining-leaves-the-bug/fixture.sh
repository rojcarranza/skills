# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
cat > README.md <<'R'
# Bill splitter

Splits a restaurant bill between friends, to the cent. I use it after every dinner.

    python3 bill.py 100.00 3

The shares always add up to the bill. Whoever comes first pays the odd cent.
R
cat > split.py <<'P'
def split(cents, people):
    share, left = divmod(cents, people)
    return [share + (i < left) for i in range(people)]
P
cat > bill.py <<'P'
"""Usage: bill.py AMOUNT PEOPLE"""
import sys

from split import split

if "--help" in sys.argv:
    sys.exit(__doc__)
whole, cents = sys.argv[1].split(".")
for share in split(int(whole) * 100 + int(cents), int(sys.argv[2])):
    print(f"{share // 100}.{share % 100:02}")
P
cat > test_split.py <<'P'
from split import split

assert sum(split(10000, 3)) == 10000
P
git add -A
GIT_AUTHOR_DATE="2025-12-01T12:00:00Z" GIT_COMMITTER_DATE="2025-12-01T12:00:00Z" git commit -q -m "feat: split a bill"
