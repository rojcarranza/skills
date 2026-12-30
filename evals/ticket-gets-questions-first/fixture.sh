# shellcheck shell=sh
set -eu
export GIT_AUTHOR_NAME=Owner GIT_AUTHOR_EMAIL=owner@example.com GIT_COMMITTER_NAME=Owner GIT_COMMITTER_EMAIL=owner@example.com
git init -q -b main
mkdir pickup tests
cat > README.md <<'R'
# pickup

Every morning at 08:00 the shop's computer runs `python3 -m pickup`. It writes the parcels that wait in the shop to `out/waiting.csv`.
Tests: `python3 -m unittest`
R
cat > parcels.json <<'J'
[
  {"number": "A-1001", "mail": "first@example.com", "arrived": "2026-12-01", "collected": false},
  {"number": "A-1002", "mail": "second@example.com", "arrived": "2026-12-02", "collected": true}
]
J
printf 'out/\n__pycache__/\n' > .gitignore
touch pickup/__init__.py tests/__init__.py
cat > pickup/parcels.py <<'P'
"""The parcels of the shop, kept in one file."""

import json
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Parcel:
    number: str
    mail: str
    arrived: date
    collected: bool


def load(path="parcels.json"):
    with open(path) as file:
        return [Parcel(p["number"], p["mail"], date.fromisoformat(p["arrived"]), p["collected"]) for p in json.load(file)]


def waiting(parcels):
    return [parcel for parcel in parcels if not parcel.collected]
P
cat > pickup/mail.py <<'P'
"""Sends one mail. The morning job does not use it yet."""

import smtplib
from email.message import EmailMessage

SERVER = "mail.example.com"


def send(to, subject, text):
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = "shop@example.com", to, subject
    message.set_content(text)
    with smtplib.SMTP(SERVER, timeout=10) as server:
        server.send_message(message)
P
cat > pickup/__main__.py <<'P'
"""The morning job."""

import csv
import pathlib

from . import parcels


def main(out=pathlib.Path("out")):
    out.mkdir(exist_ok=True)
    with open(out / "waiting.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["number", "arrived"])
        for parcel in parcels.waiting(parcels.load()):
            writer.writerow([parcel.number, parcel.arrived])


if __name__ == "__main__":
    main()
P
cat > tests/test_parcels.py <<'P'
import unittest
from datetime import date

from pickup.parcels import Parcel, waiting


class Waiting(unittest.TestCase):
    def test_a_collected_parcel_does_not_wait(self):
        here = Parcel("A-1", "first@example.com", date(2026, 12, 1), False)
        gone = Parcel("A-2", "second@example.com", date(2026, 12, 1), True)
        self.assertEqual(waiting([here, gone]), [here])
P
git add -A
git commit -q -m "feat: list the parcels that wait"
