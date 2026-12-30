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
mkdir .sb
echo '*' > .sb/.gitignore
cat > .sb/sb-PROJ-4321.md <<'S'
# PROJ-4321 / Remind people of a parcel they forgot

> **Goal:** Customers hear about a parcel they forgot, so that the shelves do not fill up.

## Questions for the team

- **Q1 How many mails does the mail server take in one hour?** Today the job sends none, and about 40 parcels wait on a busy morning. We suggest sending them all at once, because 40 is few. Decides: whoever runs the mail server.
- **Q2 Who looks at a reminder that could not be sent, and where do they see it?** Today nobody would know, so the parcel stays on the shelf. We suggest a list on the counter's computer each morning, because the shop opens it anyway. Decides: the owner of the shop.

## Acceptance Criteria

- [ ] **AC1** A customer whose parcel waits too long gets a reminder. *(settled: a mail, on the first morning after five days)*
- [ ] **AC2** Nobody gets a reminder for the same parcel twice.
- [ ] **AC3** The shop can see which customers could not be reached.

## Design

```mermaid
flowchart LR
  A[08:00 morning job] --> B{Waits five days or more?}
  B -->|yes, and not reminded yet| C[Mail the customer]
  C --> D[Remember the parcel]
  B -->|no| E[Nothing]
  C -->|cannot be sent| F[Tell the shop]
```

The morning job mails each customer once, five days after the parcel arrived, and tells the shop which mails could not be sent. Today it only makes a list.

## Core tasks

Test command: `python3 -m unittest`.

- [ ] **T1** Pick the parcels that wait five days or more and were not reminded yet, in a new file `pickup/reminders.py`, with `tests/test_reminders.py`. For AC1, AC2. Done when: TC-1 passes.
- [ ] **T2** In the morning job, mail each of those customers and remember the parcel's number in `reminded.json`, in `pickup/__main__.py`, with `tests/test_job.py`. For AC1, AC2, after T1 and Q1. Done when: TC-2 and TC-3 pass.
- [ ] **T3** Tell the shop which mails could not be sent, in `pickup/__main__.py`, with `tests/test_job.py`. For AC3, after T2 and Q2. Done when: TC-5 passes.

## Testing

| Test Case ID | Situation | Expected result | Shows | Result |
|---|---|---|---|---|
| TC-1 | Parcels of four, five and six days, one of six days already reminded, one collected | Those of five and six days that were not reminded or collected | AC1, AC2 | |
| TC-2 | The job runs with one parcel of six days | One mail to its customer, its number in `reminded.json` | AC1 | |
| TC-3 | The job runs again the next morning | No second mail | AC2 | |
| TC-4 | Real mail server, by the owner of the shop: put a parcel of six days with your own address in the list and run the job | The mail is in your mailbox | AC1 | |
| TC-5 | The mail server refuses one address | The other mails go out, and the shop is told of the one | AC3 | |

## Notes

- Risk: a customer with an old address is never reached.
- Not in this ticket: reminders by phone.
- Not checked: the real mail server.

---

## For the agent

- **Status:** waiting for Q1, Q2
- **Agreed:** not yet
- **Today:** `pickup/__main__.py:11` writes the parcels that wait to `out/waiting.csv`. `pickup/parcels.py:22` leaves out those that were collected. `pickup/mail.py` sends one mail, and nothing calls it.
- **Keep working:** `out/waiting.csv` and its two columns.

**Decisions**

- **D1 Five days, counted from the day the parcel arrived.** The person who brought the ticket, 2026-12-28: most people come within four. For T1.
- **D2 `reminded.json` beside `parcels.json`, a list of numbers.** Not chosen: a field in `parcels.json`, which the counter writes too. For T2.

**Rules**

- Build only when Status says agreed, or building. Do the tasks in order.
- After each task, before the next, write on this page what is done, met and found.
- Never change what was agreed: an answer, a criterion, a task, a decision or an expected result. If what you find is against one, or a task needs a fact only a person has, stop that task, ask it under **Questions for the team**, and tell the person.
- Build nothing that Notes put outside this ticket.
- This page is private. Unless you know that only the team can read the repository, keep the ticket's text, its key and customers' names out of code, test data, branch names, commits, pull requests and issues.
S
