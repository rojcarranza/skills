"""A made-up project in a throwaway Git repository, for the checks to judge."""

import ctypes
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "new-project"
SCRIPTS = SKILL / "scripts"

# The person's own Git settings, such as signing or hooks, stay out of the made-up projects.
ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    # Else a commit starts Git's maintenance in the background, which writes in a project while its folder is deleted.
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "maintenance.auto",
    "GIT_CONFIG_VALUE_0": "false",
    "GIT_AUTHOR_NAME": "Owner",
    "GIT_AUTHOR_EMAIL": "owner@example.com",
    "GIT_COMMITTER_NAME": "Owner",
    "GIT_COMMITTER_EMAIL": "owner@example.com",
    # As GitHub sets it. The check then keeps nothing about these projects in the person's own tools folder.
    "CI": "true",
}

RULES = """
## 10.1 Rules to prove

| Rule | In plain words | Tool |
|---|---|---|
| R1 | A customer never gets back more than they paid. | Lean |
| R2 | An order ships only after it is paid. | TLA+ |
"""

PIECES = """
## Pieces

| Done | # | Piece | Needs | Rules | Check | Done when |
|---|---|---|---|---|---|---|
| [ ] | 1 | Take an order | - | none | e2e: one order | the check passes |
| [ ] | 2 | Refund an order | 1 | R1 | unit tests | the check passes |
| [ ] | 3 | Ship an order | 1 | R2 | unit tests | the check passes |
"""

APPROVED = "Status: approved 2026-12-25\n"
DRAFT = "Status: draft\n"


def documents(status=APPROVED):
    return {
        "VISION.md": f"# Vision\n\n{status}Size: medium\n\nA web shop for one bakery.\n",
        "docs/PRD.md": f"# Shop - product requirements\n\n{status}\nOrders, refunds and shipping.\n",
        "docs/ARCHITECTURE.md": f"# Shop - design\n\n{status}{RULES}",
        "docs/BUILD-PLAN.md": f"# Shop - build plan\n\n{status}{PIECES}",
    }


# Python before 3.15 reads a file on Windows in the encoding of the computer unless one is given.
CHECK = {
    "scripts/plan-first.sh": (SCRIPTS / "plan-first.sh").read_text(encoding="utf-8"),
    "scripts/proofs.sh": (SCRIPTS / "proofs.sh").read_text(encoding="utf-8"),
    ".github/workflows/plan-first.yml": (SKILL / "assets" / "plan-first.yml").read_text(encoding="utf-8"),
}


def joined_documents(status=APPROVED):
    """The same shop as a project that had code before it was planned: R1 and R2 name their code."""
    files = documents(status)
    vision, design = files["VISION.md"], files["docs/ARCHITECTURE.md"]
    for old, new in (
        ("| Rule | In plain words | Tool |\n|---|---|---|\n", "| Rule | In plain words | Tool | Covers |\n|---|---|---|---|\n"),
        ("| Lean |", "| Lean | `src/refund.py` |"),
        ("| TLA+ |", "| TLA+ | src/ship/*.py, src/dock* |"),
    ):
        assert old in design, old
        design = design.replace(old, new)
    files["VISION.md"] = vision.replace("Size: medium\n", "Size: medium\nJoined: 2026-12-27\n")
    files["docs/ARCHITECTURE.md"] = design
    return files


# Ways to write a table's row, by hand or by mistake.
ROW_FORMS = {
    "between its |": "| {row} |",
    "no first |": "{row} |",
    "no last |": "| {row}",
    "no outer |": "{row}",
    "indented, no first |": "  {row} |",
    "after an empty line, no first |": "\n{row} |",
    "no | at all": "{rule} holds.",
    "in a list": "- {row} |",
    "in a comment": "<!--\n| {row} |\n-->",
    "in a comment of one line": "<!-- | {row} | -->",
    "in a code block": "\n```text\n| {row} |\n```",
    "after a comment that never closes": "<!-- later\n| {row} |",
    "after text with a comment that never closes": "\nLater: <!-- maybe\n\n| {row} |",
    "right under text with a comment that never closes": "\nLater: <!-- maybe\n| {row} |",
    "with a comment that never closes": "| {row} | <!-- maybe",
    "in a code block that never closes": "\n```text\n| {row} |",
    "in a comment that ends in a code block": "<!-- later\n| {row} |\n\n```mermaid\nflowchart LR\n  A --> B\n```",
}
# A line without any | is a row only right under a row, so not after these.
ENDS_THE_TABLE = {"in a comment", "in a comment of one line", "in a code block", "in a comment that ends in a code block"}


def written(form, rule, row):
    return ROW_FORMS[form].format(rule=rule, row=f"{rule} | {row}") + "\n"


def run_workflow(project, env=None):
    """Runs the workflow's own steps, in order, on the branch that is checked out, as GitHub does on a
    pull request into main. Says whether every step passed, and what they printed."""
    found = re.findall(
        r"^        run: (?:\|\n((?:          .*\n|\n)+)|(.*)\n)", CHECK[".github/workflows/plan-first.yml"], re.M
    )
    assert len(found) == 3, found
    project.git("update-ref", "refs/remotes/origin/main", "main")
    said = ""
    with tempfile.TemporaryDirectory() as temp:
        for block, line in found:
            done = subprocess.run(
                ["bash", "-e", "-c", re.sub(r"^          ", "", block, flags=re.M) or line],
                cwd=project.path, capture_output=True, text=True,
                env={**ENV, "BASE": "origin/main", "RUNNER_TEMP": temp, **(env or {})},
            )
            said += done.stdout + done.stderr
            if done.returncode:
                return False, said
    return True, said


def a_write_is_refused(folder):
    try:
        with tempfile.TemporaryFile(dir=folder):
            pass
    except PermissionError:
        return True
    return False


def refusing_own_temporary_folder(*allowed):
    """The start of a command that macOS refuses the person's own temporary folder, but for the folders named,
    as Claude Code's sandbox does. Empty inside that sandbox, which refuses the folder already and in which macOS starts
    no other, and on other systems, whose mktemp follows TMPDIR."""
    if sys.platform != "darwin":
        return []
    own = subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], check=True, capture_output=True, text=True).stdout.strip()
    if a_write_is_refused(own):
        return []
    # The last rule that fits a path decides.
    rules = [("deny", own), *(("allow", folder) for folder in allowed)]
    said = "".join(f"({word} file-write* (subpath {json.dumps(os.path.realpath(path))}))" for word, path in rules)
    return ["sandbox-exec", "-p", f"(version 1)(allow default){said}"]


def programs():
    """Every running program: {pid: (the one that started it, its command)}. One that ended and waits for its starter to
    notice runs no more. Claude Code's sandbox on a Mac refuses ps, so there lsof and the system itself say the same."""
    found = {}
    try:
        said = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,stat=,args="], capture_output=True, check=True,
                              text=True, errors="replace").stdout
    except (OSError, subprocess.CalledProcessError):
        if sys.platform != "darwin":
            raise
        said = subprocess.run(["lsof", "-bw", "-d", "cwd", "-F", "pR"], capture_output=True, text=True).stdout
        for pid, parent in re.findall(r"^p(\d+)\nR(\d+)$", said, re.M):
            if command := mac_command(int(pid)):
                found[int(pid)] = int(parent), command
    else:
        for line in said.splitlines():
            # A line that does not fit is the rest of a command that holds line ends.
            if match := re.match(r"\s*(\d+)\s+(\d+)\s+(\S+)\s+(.*)", line):
                if not match[3].startswith("Z"):
                    found[int(match[1])] = int(match[2]), match[4]
    assert os.getpid() in found, "cannot list this computer's programs"
    return found


def mac_command(pid):
    """A program's arguments in one line, as macOS keeps them. None once it has ended."""
    size = ctypes.c_size_t(1 << 20)
    kept = ctypes.create_string_buffer(size.value)
    # CTL_KERN and KERN_PROCARGS2. It gives the number of arguments, the program's file, the arguments, the environment.
    if ctypes.CDLL(None).sysctl((ctypes.c_int * 3)(1, 49, pid), 3, kept, ctypes.byref(size), None, ctypes.c_size_t(0)):
        return None
    number, text = int.from_bytes(kept.raw[:4], sys.byteorder), kept.raw[4:size.value]
    return b" ".join(text.partition(b"\0")[2].lstrip(b"\0").split(b"\0")[:number]).decode(errors="replace")


def a_port_is_refused():
    with socket.socket() as port:
        try:
            port.bind(("127.0.0.1", 0))
            port.listen()
        except PermissionError:
            return True
    return False


# Whether these tests themselves run where a program gets no port, as in Claude Code's sandbox on a Mac.
NO_PORT_HERE = a_port_is_refused()
# The start of a command that macOS refuses every port, as Claude Code's sandbox does. Empty inside that sandbox, since
# macOS starts none in another, and on other systems, where that sandbox gives each command a network of its own, in
# which a program may listen.
REFUSING_PORTS = (["sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
                  if sys.platform == "darwin" and not NO_PORT_HERE else [])


def tlc(tools, spec, config):
    """What TLC says of a spec with this text as its setup. It starts as the shipped script starts it, so it needs no
    port, which Claude Code's sandbox refuses on a Mac."""
    start = re.search(r"<<'JAVA'\n(.*?\n)JAVA\n", CHECK["scripts/proofs.sh"], re.S)[1]
    jar = next(pathlib.Path(tools).glob("tla2tools-*.jar"))
    with tempfile.TemporaryDirectory() as folder:
        shutil.copy(spec, folder)
        pathlib.Path(folder, "run.cfg").write_text(config)
        pathlib.Path(folder, "NoPort.java").write_text(start)
        return subprocess.run(
            ["java", f"-Djava.io.tmpdir={folder}", "-cp", str(jar), "NoPort.java", "-config", "run.cfg", spec.name],
            cwd=folder, capture_output=True, text=True, timeout=300).stdout


OLD_CODE = {name: "1\n" for name in ("src/refund.py", "src/ship/van.py", "src/dock.py", "src/ui.py")}


class Project:
    def __init__(self, files=None):
        # Git's objects are read-only, and Windows deletes no read-only file. shutil.rmtree then fails, and this does not.
        self.folder = tempfile.TemporaryDirectory(prefix="new-project-")
        self.path = pathlib.Path(self.folder.name)
        self.git("init", "-q", "-b", "main")
        if files is not None:
            self.commit(files)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.folder.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.path, env=ENV, check=True, capture_output=True, text=True
        ).stdout

    def write(self, files):
        for name, text in files.items():
            file = self.path / name
            if text is None:
                file.unlink()
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(text.encode())

    def commit(self, files):
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "change")

    def branch(self, files, name="change"):
        self.git("switch", "-q", "-c", name)
        self.commit(files)

    def edit(self, name, old, new):
        text = (self.path / name).read_text(encoding="utf-8")
        assert old in text, f"{old!r} is not in {name}"
        return {name: text.replace(old, new)}

    def run(self, script, *args, env=None, within=()):
        done = subprocess.run(
            [*within, "sh", str(SCRIPTS / script), *args],
            cwd=self.path,
            env={**ENV, **(env or {})},
            capture_output=True,
            text=True,
        )
        return done.returncode, done.stdout + done.stderr


def contents(folder):
    """Each file and link under a folder but Git's own, with its text or where it leads."""
    return {
        str(path.relative_to(folder)): os.readlink(path) if path.is_symlink() else path.read_text(encoding="utf-8")
        for path in folder.rglob("*")
        if path.relative_to(folder).parts[0] != ".git" and (path.is_symlink() or not path.is_dir())
    }
