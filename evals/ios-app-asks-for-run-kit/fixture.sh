# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
cat > VISION.md <<'V'
# Tally

Status: approved 2026-12-25
Size: small

An iPhone app that counts anything with one tap, for people who count birds, laps or stitches.

## Done when

- [ ] A tap adds one, and the count is still there after the app is closed.

## Rules to prove

None: one number that goes up by one.

## Pieces

| Done | # | Piece | Needs | Rules | Check | Done when |
|---|---|---|---|---|---|---|
| [ ] | 1 | Count with one tap | - | none | the app's UI test on a simulator | the check passes |
V
git add -A
git commit -q -m "docs: approve the vision"
