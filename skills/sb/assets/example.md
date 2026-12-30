# PROJ-1234 / Retry a failed invoice export

> **Goal:** Finance has the invoice file in the morning, without asking the platform team.

## Questions for the team

- **Q1 What does the finance share do when a file arrives with a name it already has?** Today every upload gets a new name, so a retry could leave finance the same invoices twice. We suggest one fixed name per day, because a second try then replaces the first. Decides: the owner of the share.
  - a) If it does not replace: can the job look whether a file is already there?
- **Q2 How does the nightly job connect to the chat?** Today it has no connection, so it cannot tell support that the last try failed. We suggest the way other jobs post, if any do, because that access is already arranged. Decides: the platform lead.
  - a) Where does the job get its access key from?

## Acceptance Criteria

- [ ] **AC1** A failed upload is tried again, three tries in total. *(settled: 15 minutes between tries)*
- [ ] **AC2** Finance sees each invoice file once.
- [ ] **AC3** When the last try fails, someone is told the same night. *(settled: the night shift of support, in the support channel)*

## Design

```mermaid
flowchart LR
  A[01:00 job starts] --> B[Write the invoice file]
  B --> C[Upload under the day's fixed name]
  C --> D{Did it work?}
  D -->|yes| E[Finance has one file]
  D -->|no, try 1 or 2| F[Wait 15 minutes]
  F --> C
  D -->|no, try 3| G[Tell support in the channel]
```

The job tries at about 01:00, 01:15 and 01:30, which outlasts last month's 20-minute outages. Each try uses the same file name. Today it tries once and only logs a failure.

## Core tasks

Test command: `python -m unittest`.

- [ ] **T1** Try a failed upload again, also after a dropped connection, which crashes the job today. In `invoice_export/upload.py`, `invoice_export/__main__.py`, `config.toml`, `README.md`. For AC1. Done when: TC-1 to TC-4 pass.
- [ ] **T2** Name the file by its day only, such as `invoices-2026-12-30.csv`, in `invoice_export/upload.py`. The test `test_keeps_the_file_name` must change. For AC2, after T1 and Q1. Done when: TC-5 passes.
- [ ] **T3** After the third failure, post "Invoice export 2026-12-30: all 3 uploads failed. Finance may not have the file." *(proposed)* In `invoice_export/__main__.py`, `invoice_export/alerts.py`, `README.md`. For AC3, after T1 and Q2. Done when: TC-6 and TC-7 pass.

## Testing

| Test Case ID | Situation | Expected result | Shows | Result |
|---|---|---|---|---|
| TC-1 | The first upload works | One upload, no wait, the job ends well | AC1 | |
| TC-2 | The first upload fails, the second works | Two uploads, one wait of 15 minutes, the job ends well | AC1 | |
| TC-3 | Every upload fails | Three uploads, two waits, the job ends as failed | AC1 | |
| TC-4 | The share drops the connection without an answer, then works | Counts as a failed try; the second upload works | AC1 | |
| TC-5 | A stand-in share that replaces files stores the first upload, but its answer is lost | After the second try it holds one file for that day | AC2 | |
| TC-6 | Every upload fails | One message in the support channel, with the date and no customer names; no message in TC-1 and TC-2 | AC3 | |
| TC-7 | Every upload fails and the chat is down | The log says both, the job ends as failed | AC3 | |
| TC-8 | Real share, by its owner: upload a test file twice under one name, then list the folder | One file, with the second content | AC2 | |
| TC-9 | Real chat, by the platform lead with the night shift: run the job on a test setup with a wrong share address and a short wait | The night shift sees one message | AC3 | |

## Notes

- Risk: someone may rely on the number in today's file names. Ask finance.
- Risk: a longer outage still leaves no file.
- Not in this ticket: what support does next, and failures before the upload.
- To check separately: the job exports the day that just started, not the day before. Intended?
- Not checked: the real share, chat, logs and billing database.
- Left out: customer names, a mailbox address.

---

## For the agent

- **Status:** waiting for Q1, Q2
- **Agreed:** not yet
- **Today:** `crontab:1` starts the job at 01:00. `invoice_export/__main__.py:9` writes the file, calls `upload.send` once, and on `UploadError` prints and returns 1 (`:14-16`). `invoice_export/upload.py:11` puts the Unix time in front of the name. `upload.py:23` catches `URLError` and `TimeoutError` only: a local server that closed the connection gave an uncaught `RemoteDisconnected`. `invoice_export/alerts.py:4` posts through a client it is given; nothing calls it or makes a client.
- **Keep working:** exit code 0 on success and 1 on failure, the "upload failed" log line for each failed try, the CSV content, the start time.

**Decisions**

- **D1 Three tries, 15 minutes apart.** The person who brought the ticket, 2026-12-30: outages last about 20 minutes. Not chosen: 1 minute, all tries would fall inside an outage. For T1.
- **D2 Tell support in its channel, not finance.** The same person, 2026-12-30: support has a night shift that reads it. Not chosen: the finance mailbox, or paging someone on call. For T3.
- **D3 Settings `tries = 3` and `wait_minutes = 15` under `[upload]`.** *(proposed)* Not chosen: fixed numbers in the code. For T1.
- **D4 Retry inside the job, with a sleep that tests can replace.** *(proposed)* One run knows which try is the last. Not chosen: more cron lines. For T1.
- **D5 Every failed upload is retried, whatever the error.** *(proposed)* Also catch `OSError` and `http.client.HTTPException` as `UploadError`. Not chosen: sorting errors into lasting and passing, more rules for little gain. For T1.
- **D6 If posting to the chat fails, log that too and still return 1.** *(proposed)* Not chosen: retrying the post. For T3.

**Rules**

- Build only when Status says agreed, or building. Do the tasks in order.
- After each task, before the next, write on this page what is done, met and found.
- Never change what was agreed: an answer, a criterion, a task, a decision or an expected result. If what you find is against one, or a task needs a fact only a person has, stop that task, ask it under **Questions for the team**, and tell the person.
- Build nothing that Notes put outside this ticket.
- This page is private. Unless you know that only the team can read the repository, keep the ticket's text, its key and customers' names out of code, test data, branch names, commits, pull requests and issues.
