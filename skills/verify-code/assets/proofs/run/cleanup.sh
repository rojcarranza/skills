#!/bin/sh
# Cleanup: stops what launch.sh started, by the process number it kept, never by name.
# It runs after every launch, also one that failed, so it must not fail on nothing to stop.
# Keep the evidence.
if [ -f proofs/evidence/server.pid ]; then
  kill "$(cat proofs/evidence/server.pid)" 2>/dev/null || true
  rm -f proofs/evidence/server.pid
fi
rm -rf proofs/evidence/data
