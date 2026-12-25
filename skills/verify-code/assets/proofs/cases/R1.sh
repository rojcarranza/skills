#!/bin/sh
# Runs the shipped program on the same cases: one case a line in, one answer a line out.
# Replace the command with one that calls your program's own refund code, never a copy of it.
exec ./bin/shop refund --cases -
