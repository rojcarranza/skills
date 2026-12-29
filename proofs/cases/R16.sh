#!/bin/sh
# The verdict of the shipped script on the same cases, one a line. -B leaves no __pycache__ in the skill's folder.
exec python3 -B -c '
import importlib.util, sys
spec = importlib.util.spec_from_file_location("repeat", "skills/repeat-tests/scripts/repeat.py")
repeat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repeat)
for line in sys.stdin:
    busy, overlapped, *copies = [None if word == "-" else int(word) for word in line.split()]
    copies = [tuple(copies[i:i + 4]) for i in range(0, len(copies), 4)]
    counted = repeat.judge(copies, bool(busy), bool(overlapped))[0] == "counts"
    print("counts" if counted else "does not count")
'
