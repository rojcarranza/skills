"""How the test of the committed record ends on each case of R9: "names of the cases | text of the record".

Each runs in a small copy of this repository, where <words of NAME> in the record is the hash of the copy's words for that
case.
"""

import concurrent.futures
import importlib.util
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

# What the test reads or imports, less the cases, which each line names.
SHIPPED = ("evals/run.py", "tests/test_evals.py", "tests/project.py", "skills/new-project", "commands", "eval-path", ".claude-plugin")
# Records that a line of text cannot hold.
WRITTEN = {
    "(no file)": None,
    "(empty)": b"",
    "(not text)": b"\xff\xfe\x00",
    "(marked UTF-8)": b"\xef\xbb\xbf{}",
}

spec = importlib.util.spec_from_file_location("evals_run", "evals/run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def judge(line):
    names, _, text = line.partition(" | ")
    with tempfile.TemporaryDirectory() as temp:
        root = pathlib.Path(temp)
        for name in SHIPPED:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            copy = shutil.copytree if pathlib.Path(name).is_dir() else shutil.copy
            copy(name, root / name)
        for name in names.split() if names != "(none)" else []:
            (root / "evals" / name).mkdir()
            (root / "evals" / name / "prompt.md").write_text("Build me a shop.\n")
        for name, words in run.words_hashes(root).items():
            text = text.replace(f"<words of {name}>", words)
        data = WRITTEN[text] if text in WRITTEN else text.encode()
        if data is not None:
            (root / "evals" / "result.json").write_bytes(data)
        done = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_evals.TheCommittedRecord"],
                              cwd=root / "tests", capture_output=True, text=True)
    # A test that broke, or that did not run, is no refusal.
    ended = re.search(r"\nRan 1 test in .*\n\n(OK|FAILED \(failures=1\))\n$", done.stderr)
    if not ended:
        return f"ends with {done.returncode}: {done.stderr[-300:]!r}"
    return "passes" if done.returncode == 0 else "refuses"


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    for said in pool.map(judge, sys.stdin.read().splitlines()):
        print(said)
