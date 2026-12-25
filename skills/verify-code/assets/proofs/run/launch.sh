#!/bin/sh
# Launch: starts the app for this run on data of its own, and returns while it keeps running.
# Delete this file and cleanup.sh when there is nothing to start, such as a command-line tool.
# Replace the commands with your app's own.
set -eu
rm -rf proofs/evidence/data && mkdir -p proofs/evidence/data
./bin/shop serve --data proofs/evidence/data >proofs/evidence/server.log 2>&1 &
echo $! >proofs/evidence/server.pid
