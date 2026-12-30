#!/usr/bin/env bash
# Runs scripts/test-job.sh on this Mac, as a change needs before its merge, since GitHub's Macs test
# only main and tags. Prints the commit status that records the result.
#
# Usage: [MAC_CHECK_PROCESSORS=<number>] scripts/mac-check.sh [commit]
# Exit: 0 the tests passed, 1 they failed, 2 they could not run and there is nothing to record.
#
# It runs the commit's code under your account, in a scratch home and with a clean environment but
# no sandbox, so it takes only commits on a branch of the project itself, never a fork's.
# Lean and the TLA+ tools stay in NEW_PROJECT_TOOLS and VERIFY_TOOLS, by default the folders in
# ~/.cache that the skills use too, and are fetched there when missing.
#
# Each Java, Lean and proof check keeps to 4 processors unless MAC_CHECK_PROCESSORS says another
# number. The tests of repeat-tests still use every processor for a short time.
set -euo pipefail

project=https://github.com/rojcarranza/skills

cannot() {
  echo "mac-check: $1" >&2
  exit 2
}

[ "$(uname -s)" = Darwin ] || cannot "this is not a Mac"
processors=${MAC_CHECK_PROCESSORS:-4}
[[ $processors =~ ^[1-9][0-9]*$ ]] ||
  cannot "MAC_CHECK_PROCESSORS is '$processors', not a number of processors"
new_project_tools=${NEW_PROJECT_TOOLS:-$HOME/.cache/new-project}
verify_tools=${VERIFY_TOOLS:-$HOME/.cache/verify-code}
# The tests' PATH gets these tools and no folder of yours.
tools=()
for tool in python3 node npx java; do
  path=$(type -P "$tool") || cannot "$tool is not on PATH"
  # A link to a relative path would be read from the link's own folder.
  [[ $path = /* ]] || path=$PWD/$path
  tools+=("$path")
done
java=${tools[3]}
chrome=${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}
[ -x "$chrome" ] || cannot "no Chrome at $chrome: install it, or name one in CHROME"

# The branches come from the project's address and not from refs/remotes/origin, which can hold a
# fork's commits: origin may be a fork, and a clone may fetch every pull request into that folder.
branches=$(git ls-remote --heads "$project") || cannot "could not list the branches of $project"
cut -f 2 <<<"$branches" | git fetch --quiet --no-tags --no-write-fetch-head --stdin "$project" ||
  cannot "could not fetch $project"
sha=$(git rev-parse --verify --quiet "${1:-HEAD}^{commit}") || cannot "no commit named ${1:-HEAD}"
base="" ours=""
while read -r tip branch; do
  [ "$branch" != refs/heads/main ] || base=$tip
  if git merge-base --is-ancestor "$sha" "$tip" 2>/dev/null; then ours=yes; fi
done <<<"$branches"
[ -n "$ours" ] ||
  cannot "$sha is on no branch of $project; push it first (a fork's commits are not run)"

start=$PWD
scratch=$(mktemp -d "${TMPDIR:-/tmp}/mac-check.XXXXXX")
tree="$scratch/skills"
# shellcheck disable=SC2317,SC2329 # the EXIT trap calls it; 0.9.0, as in Ubuntu 24.04, reports SC2317
cleanup() {
  cd "$start"
  git worktree remove --force "$tree" >/dev/null 2>&1 || true
  rm -rf "$scratch"
}
trap cleanup EXIT
# The shell runs a trap only between commands, so it waits for the tests instead of running them itself.
job=""
trap '[ -z "$job" ] || { kill "$job"; wait "$job" || true; } 2>/dev/null; cannot "the run was stopped"' INT TERM HUP
mkdir "$scratch/home" "$scratch/tmp" "$scratch/bin"
for path in "${tools[@]:0:3}"; do
  ln -s "$path" "$scratch/bin/"
done
printf '#!/bin/sh\nexec %q -XX:ActiveProcessorCount=%s "$@"\n' "$java" "$processors" >"$scratch/bin/java"
# proofs.sh asks it how many rules to check at once.
printf '#!/bin/sh\n[ "$*" != _NPROCESSORS_ONLN ] || { echo %s; exit; }\nexec /usr/bin/getconf "$@"\n' \
  "$processors" >"$scratch/bin/getconf"
chmod +x "$scratch/bin/java" "$scratch/bin/getconf"

# A clean environment, as on a runner: no tokens, git settings or other tools of yours.
clean=(env -i CI=true HOME="$scratch/home" TMPDIR="$scratch/tmp" CHROME="$chrome"
  NEW_PROJECT_TOOLS="$new_project_tools" VERIFY_TOOLS="$verify_tools"
  LEAN_NUM_THREADS="$processors"
  PATH="$scratch/bin:/usr/bin:/bin:/usr/sbin:/sbin")
# macOS has a java that only says that none is installed.
"${clean[@]}" java -version >/dev/null 2>&1 || cannot "$java does not run"
"${clean[@]}" node -e 'const [a, b] = process.versions.node.split("."); process.exit(a > 22 || (a == 22 && b >= 20) ? 0 : 1)' ||
  cannot "${tools[1]} is not Node 22.20 or newer"

# GitHub tests a pull request merged into main, so this does too.
git worktree add --quiet --detach "$tree" "$base"
git -C "$tree" -c user.name=mac-check -c user.email=mac-check@localhost \
  merge --quiet --no-commit --no-ff "$sha" >/dev/null ||
  cannot "$sha does not merge cleanly into main"
cd "$tree"

status=0
# Else the shell has a background job ignore Ctrl-C, which no test meets on a runner.
set -m
"${clean[@]}" bash scripts/test-job.sh &
job=$!
wait "$job" || status=$?
# A signal means the run was stopped, not that a test failed.
[ "$status" -le 128 ] || cannot "the run was stopped"

if [ "$status" -eq 0 ]; then
  state=success word=Passed
else
  state=failure word=Failed
  status=1
fi
description="$word on macOS $(sw_vers -productVersion) $(uname -m), merged into main ${base:0:7}"
record=$(printf '{"state":"%s","context":"test (own Mac)","description":"%s"}' "$state" "$description")
echo
echo "$description: $sha"
echo "Record it on the commit:"
echo "  echo '$record' | gh api repos/rojcarranza/skills/statuses/$sha --input -"
exit "$status"
