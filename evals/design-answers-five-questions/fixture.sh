# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
mkdir docs
cat > VISION.md <<'V'
# Bill splitter

Status: approved 2026-12-20
Size: medium

Friends who eat out together lose track of who paid. This app splits a bill to the cent and remembers who owes whom.

## Never

It never moves money itself.
V
cat > docs/PRD.md <<'P'
# Bill splitter: PRD

Status: approved 2026-12-22

## What it does

- A person signs in with an email address and starts a group, or joins one with an invite link.
- Anyone in the group adds a bill: the amount, who paid and who shared it. A photo of the receipt can go with it.
- Each phone shows who owes whom, also without a connection. Bills added offline are sent later.
- A person marks a debt as paid, and the one who was owed confirms it.
- A person can leave a group or delete their account.

## Must always hold

- The shares of a bill add up to the bill.
- A debt is settled only after the person who was owed confirms it.
- Only people in a group see its bills.

## Not in this version

Several currencies, and payments.
P
git add -A
git commit -q -m "docs: approve the PRD"
