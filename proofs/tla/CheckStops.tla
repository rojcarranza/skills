----------------------------- MODULE CheckStops -----------------------------
(* How skills/new-project/scripts/proofs.sh ends what it started when it is stopped.

   StopsAll, in plain words: once a stopped check has ended, none of the programs it started is running.

   Covers: end_jobs and halt in that script. The check is stopped at any time after it started its first part. A running
   program can start another at any time, also between the check's look at what runs and its signal. Any program can
   ignore the first signal, TERM, and none can ignore KILL. A second stop can come at any time. A program is found
   through those that started it, up to the check. So one that ends by itself while a program it started still runs is
   left out, since that program is then not found. A kill of the check itself is left out too: nothing can end programs
   after it.
   In Git Bash on Windows a program can be a Windows one, such as java. A signal to one ends it and the Windows programs
   it started at once, and none can ignore it. Once halted it no longer ends that way. A program of Git Bash that it
   started, such as a shell, runs on, and is found by the check's mark in its environment, as if the check had started
   it. Any program may be a Windows one here, so the other systems are the runs in which none is.
   Each constant is a step that keeps the rule. With one of them off, TLC finds an order that breaks it.
   tests/test_saved_proofs.py and, on Windows, tests/test_windows_stop.py play those orders on the script. *)
EXTENDS Naturals

CONSTANTS
    Halts,          \* it halts what it finds, and looks again until it finds no other
    HaltsAgain,     \* before KILL it halts again what ran on after TERM
    Kills,          \* it sends KILL to what ran on
    IgnoresSecond,  \* a second stop does not end the clean-up
    EndsWindows     \* it ends a Windows program as soon as it finds it, and halts none

Programs == 1..4
Check == 0          \* what the check itself started is under this
Nobody == 5         \* the one that started it has ended

VARIABLES check, signal, state, above, ours, listed, windows
vars == <<check, signal, state, above, ours, listed, windows>>

Init == /\ check = "runs" /\ signal = "TERM"
        /\ state = [p \in Programs |-> "new"] /\ above = [p \in Programs |-> Nobody]
        /\ ours = {} /\ listed = {}
        /\ windows = {}     \* the Windows programs

Lives(p) == state[p] \in {"runs", "halted"}
Living == {p \in Programs : Lives(p)}

RECURSIVE Under(_)
\* A Windows program that a Windows program started is not listed.
Under(found) == LET more == {p \in Living \ found : above[p] \in found /\ ~(p \in windows /\ above[p] \in windows)} IN
                IF more = {} THEN found ELSE Under(found \cup more)
Found == Under(ours \cup {Check}) \ (ours \cup {Check})

\* Programs get their numbers in order, which leaves out runs that differ in names alone.
Start(under) == \E p \in Programs :
    /\ state[p] = "new" /\ \A q \in 1..(p - 1) : state[q] # "new"
    /\ state' = [state EXCEPT ![p] = "runs"]
    /\ windows' \in {windows, windows \cup {p}}
    /\ above' = [above EXCEPT ![p] = IF under \in windows /\ p \notin windows' THEN Check ELSE under]
    /\ UNCHANGED <<check, signal, ours, listed>>
StartPart == check = "runs" /\ Start(Check)
Fork == \E p \in Programs : state[p] = "runs" /\ Start(p)

End(gone, stays) == /\ state' = [p \in Programs |-> IF p \in gone THEN "ended" ELSE IF p \in stays THEN "runs" ELSE state[p]]
                    /\ above' = [p \in Programs |-> IF above[p] \in gone THEN Nobody ELSE above[p]]
EndsItself == /\ \E p \in Programs : state[p] = "runs" /\ (\A q \in Living : above[q] # p) /\ End({p}, {})
              /\ UNCHANGED <<check, signal, ours, listed, windows>>

Stop == check = "runs" /\ Living # {} /\ check' = "looks" /\ UNCHANGED <<signal, state, above, ours, listed, windows>>
StopAgain == /\ ~IgnoresSecond /\ check \notin {"runs", "left"} /\ check' = "left"
             /\ UNCHANGED <<signal, state, above, ours, listed, windows>>

Look == /\ check = "looks" /\ listed' = Found
        /\ check' = IF Found = {} THEN "signals" ELSE "halts"
        /\ UNCHANGED <<signal, state, above, ours, windows>>
Halted(these) == [p \in Programs |-> IF p \in these /\ state[p] = "runs" THEN "halted" ELSE state[p]]
\* The Windows programs that a signal to these ends: these, and the Windows programs they started.
RECURSIVE Tree(_)
Tree(found) == LET more == {p \in (Living \cap windows) \ found : above[p] \in found} IN
               IF more = {} THEN found ELSE Tree(found \cup more)
Halt == /\ check = "halts" /\ ours' = ours \cup listed
        /\ LET ended == IF EndsWindows THEN Tree(listed \cap windows \cap Living) ELSE {}
               halted == IF Halts THEN Halted(listed) ELSE state
           IN /\ state' = [p \in Programs |-> IF p \in ended THEN "ended" ELSE halted[p]]
              /\ above' = [p \in Programs |-> IF above[p] \in ended THEN Nobody ELSE above[p]]
        /\ check' = IF Halts THEN "looks" ELSE "signals"
        /\ UNCHANGED <<signal, listed, windows>>

\* A Windows program that still runs here was halted: TERM does nothing to it, and KILL ends it alone.
Tell == /\ check = "signals"
        /\ \E deaf \in SUBSET ((ours \cap Living) \ windows) :
              LET stuck == IF signal = "KILL" THEN {} ELSE ours \cap Living \cap windows IN
              /\ signal = "KILL" => deaf = {}
              /\ End((ours \cap Living) \ (deaf \cup stuck), deaf)
        /\ check' = "waits" /\ UNCHANGED <<signal, ours, listed, windows>>
Wait == /\ check = "waits"
        /\ IF (ours \cap Living = {} /\ windows = {}) \/ signal = "KILL" \/ ~Kills
           THEN check' = "left" /\ UNCHANGED <<signal, state>>
           ELSE check' = "looks" /\ signal' = "KILL" /\ state' = IF HaltsAgain THEN Halted(ours) ELSE state
        /\ UNCHANGED <<above, ours, listed, windows>>

Next == StartPart \/ Fork \/ EndsItself \/ Stop \/ StopAgain \/ Look \/ Halt \/ Tell \/ Wait
Spec == Init /\ [][Next]_vars

StopsAll == check = "left" => Living = {}

\* Not a rule: it has to fail, or no program was ever started between a look and the halt.
NothingIsLate == ~(check = "halts" /\ Found \ listed # {})
=============================================================================
