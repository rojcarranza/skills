#!/bin/sh
# Replays on the shipped script what the broken setup leaves out: the front is killed, and the worker has to notice and
# end the programs.
cd tests && exec python3 -m unittest test_repeat_tests.NothingStaysBehind.test_a_killed_script_leaves_no_program
