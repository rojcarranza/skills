#!/bin/sh
# Cleanup: stops what launch.sh started, by the process number it kept, never by name.
# It runs after every launch, also one that failed, so it must not fail on nothing to stop.
# It fails while the app still runs, since the next run would meet it. Keep the evidence.
if [ -f proofs/evidence/server.pid ]; then
  pid=$(cat proofs/evidence/server.pid)
  kill "$pid" 2>/dev/null || true
  waited=0
  while kill -0 "$pid" 2>/dev/null; do
    waited=$((waited + 1))
    [ "$waited" -le 10 ] || { echo "the app, process $pid, is still running" >&2; exit 1; }
    sleep 1
  done
  rm -f proofs/evidence/server.pid
fi
rm -rf proofs/evidence/data
