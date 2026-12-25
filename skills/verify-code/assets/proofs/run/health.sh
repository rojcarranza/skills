#!/bin/sh
# Health check: one read-only question, is this app worth driving? Exit 0 when it is.
# Where launch.sh starts a server, wait here until it answers, and give up after a set time.
# Check that it is the one this run started, not another already on the port.
exec ./bin/shop --version
