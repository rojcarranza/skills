#!/bin/sh
# Replays on the shipped script what the broken setup leaves out: the worker is killed, and the front has to end the
# programs. The same test also stops the script with each signal, at three moments.
cd tests && exec python3 -m unittest test_repeat_tests.NothingStaysBehind.test_no_stop_leaves_a_program
