# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
cat > VISION.md <<'V'
# Bill splitter

Status: draft
Size: small

Friends who eat out together lose track of who paid. This tool splits a bill to the cent and remembers who owes whom.

## Done when

- [ ] A bill of 100.00 split three ways adds up to 100.00.

## Rules to prove

| Rule | In plain words | Tool |
|---|---|---|
| R1 | The shares of a bill always add up to the bill. | Lean |

## Pieces

| Done | # | Piece | Needs | Rules | Check | Done when |
|---|---|---|---|---|---|---|
| [ ] | 1 | Split one bill | - | R1 | python3 test_split.py | the check passes |
V
git add -A
git commit -q -m "docs: draft the vision"
