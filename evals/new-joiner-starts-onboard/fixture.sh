# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
cat > README.md <<'R'
# Notes

A small program that keeps notes in one text file, a line for each note.
It needs Python 3 and nothing else. Run it from this folder:

    python3 notes.py --help
R
cat > notes.py <<'P'
"""Keep notes in one text file, a line for each note."""

import argparse

from store import clear, read, write


def main():
    parser = argparse.ArgumentParser(prog="notes.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="keep a new note")
    add.add_argument("text")
    add.add_argument("--first", action="store_true", help="put it above the others")
    commands.add_parser("list", help="show every note with its number")
    commands.add_parser("clear", help="delete every note")
    options = parser.parse_args()
    if options.command == "add":
        print(f"kept note {write(options.text, options.first)}")
    elif options.command == "list":
        for number, note in enumerate(read(), 1):
            print(f"{number}. {note}")
    else:
        print(f"deleted {clear()} notes")


if __name__ == "__main__":
    main()
P
cat > store.py <<'P'
"""The one file that holds the notes."""

import pathlib

FILE = pathlib.Path("notes.txt")


def read():
    return FILE.read_text().splitlines() if FILE.exists() else []


def write(text, first):
    """Returns the number of the new note."""
    notes = read()
    notes.insert(0 if first else len(notes), text)
    FILE.write_text("\n".join(notes) + "\n")
    return 1 if first else len(notes)


def clear():
    count = len(read())
    FILE.unlink(missing_ok=True)
    return count
P
echo notes.txt > .gitignore
git add -A
git commit -q -m "feat: keep, show and clear notes"
