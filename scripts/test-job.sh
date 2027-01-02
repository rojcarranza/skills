#!/usr/bin/env bash
# Every test file for Linux and macOS. GitHub's jobs and scripts/mac-check.sh all run this, so a
# change is tested the same way before and after its merge. It needs what AGENTS.md lists.
#
# Exit: 0 when every file passed, 1 when one failed, more than 128 when it was stopped.
cd "$(dirname "$0")/.." || exit 1
# Each background job gets a process group, so that a stop reaches the programs the tests started.
set -m
logs=$(mktemp -d "${TMPDIR:-/tmp}/test-job.XXXXXX") || exit 1
trap 'rm -rf "$logs"' EXIT
stop() {
  for job in $(jobs -p); do kill -- "-$job" 2>/dev/null; done
  exit 143
}
trap stop INT TERM HUP
failed=""

# Runs its arguments side by side, and the files that one argument names one after another.
# Each file's output is kept until all have ended, or their lines would mix.
together() {
  for files; do
    for file in $files; do
      python3 -m unittest discover -s tests -p "test_$file.py" >"$logs/$file" 2>&1 && : >"$logs/$file.ok"
    done &
  done
  wait
  for files; do
    for file in $files; do
      result=ok
      [ -f "$logs/$file.ok" ] || { result=FAILED; failed="$failed $file"; }
      printf '\n== test_%s.py: %s\n' "$file" "$result"
      cat "$logs/$file"
    done
  done
}

# One file leaves a third or more of a Mac's processors idle, and one after another they once passed
# GitHub's 30 minutes. Each group holds one file that starts several TLC at once, since two such files
# together may need more memory than the 7 GB of GitHub's Mac.
together "plan_first repository project mac_check windows_stop" proofs onboard_page
together onboard evals verify_code saved_proofs
# Alone, since its tests time programs and keep every processor busy themselves.
together repeat_tests
together "tools_folder install"

echo
[ -z "$failed" ] || { echo "test-job: failed:$failed"; exit 1; }
echo "test-job: every test file passed"
