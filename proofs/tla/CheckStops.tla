----------------------------- MODULE CheckStops -----------------------------
(* How skills/new-project/scripts/proofs.sh ends what it started when it is stopped.

   StopsAll, in plain words: once a stopped check has ended, none of the programs it started is running.

   Covers: end_jobs and halt in that script. The check is stopped at any time after it started its first part. A running
   program can start another at any time, also between the check's look at what runs and its signal. Any program can
   ignore the first signal, TERM, and none can ignore KILL. A second stop can come at any time. A program is found
   through those that started it, up to the check. So one that ends by itself while a program it started still runs is
   left out, since that program is then not found. A kill of the check itself is left out too: nothing can end programs
   after it.
   Each constant is a step that keeps the rule. With one of them off, TLC finds an order that breaks it, and
   tests/test_saved_proofs.py plays those orders on the script. *)
EXTENDS Naturals

CONSTANTS
    Halts,          \* it halts what it finds, and looks again until it finds no other
    HaltsAgain,     \* before KILL it halts again what ran on after TERM
    Kills,          \* it sends KILL to what ran on
    IgnoresSecond   \* a second stop does not end the clean-up

Programs == 1..4
Check == 0          \* what the check itself started is under this
Nobody == 5         \* the one that started it has ended

VARIABLES check, signal, state, above, ours, listed
vars == <<check, signal, state, above, ours, listed>>

Init == /\ check = "runs" /\ signal = "TERM"
        /\ state = [p \in Programs |-> "new"] /\ above = [p \in Programs |-> Nobody]
        /\ ours = {} /\ listed = {}

Lives(p) == state[p] \in {"runs", "halted"}
Living == {p \in Programs : Lives(p)}

RECURSIVE Under(_)
Under(found) == LET more == {p \in Living \ found : above[p] \in found} IN IF more = {} THEN found ELSE Under(found \cup more)
Found == Under(ours \cup {Check}) \ (ours \cup {Check})

\* Programs get their numbers in order, which leaves out runs that differ in names alone.
Start(under) == \E p \in Programs :
    /\ state[p] = "new" /\ \A q \in 1..(p - 1) : state[q] # "new"
    /\ state' = [state EXCEPT ![p] = "runs"] /\ above' = [above EXCEPT ![p] = under]
    /\ UNCHANGED <<check, signal, ours, listed>>
StartPart == check = "runs" /\ Start(Check)
Fork == \E p \in Programs : state[p] = "runs" /\ Start(p)

End(gone, stays) == /\ state' = [p \in Programs |-> IF p \in gone THEN "ended" ELSE IF p \in stays THEN "runs" ELSE state[p]]
                    /\ above' = [p \in Programs |-> IF above[p] \in gone THEN Nobody ELSE above[p]]
EndsItself == /\ \E p \in Programs : state[p] = "runs" /\ (\A q \in Living : above[q] # p) /\ End({p}, {})
              /\ UNCHANGED <<check, signal, ours, listed>>

Stop == check = "runs" /\ Living # {} /\ check' = "looks" /\ UNCHANGED <<signal, state, above, ours, listed>>
StopAgain == /\ ~IgnoresSecond /\ check \notin {"runs", "left"} /\ check' = "left"
             /\ UNCHANGED <<signal, state, above, ours, listed>>

Look == /\ check = "looks" /\ listed' = Found
        /\ check' = IF Found = {} THEN "signals" ELSE "halts"
        /\ UNCHANGED <<signal, state, above, ours>>
Halted(these) == [p \in Programs |-> IF p \in these /\ state[p] = "runs" THEN "halted" ELSE state[p]]
Halt == /\ check = "halts" /\ ours' = ours \cup listed
        /\ state' = IF Halts THEN Halted(listed) ELSE state
        /\ check' = IF Halts THEN "looks" ELSE "signals"
        /\ UNCHANGED <<signal, above, listed>>

Tell == /\ check = "signals"
        /\ \E deaf \in SUBSET (ours \cap Living) :
              /\ signal = "KILL" => deaf = {}
              /\ End((ours \cap Living) \ deaf, deaf)
        /\ check' = "waits" /\ UNCHANGED <<signal, ours, listed>>
Wait == /\ check = "waits"
        /\ IF ours \cap Living = {} \/ signal = "KILL" \/ ~Kills
           THEN check' = "left" /\ UNCHANGED <<signal, state>>
           ELSE check' = "looks" /\ signal' = "KILL" /\ state' = IF HaltsAgain THEN Halted(ours) ELSE state
        /\ UNCHANGED <<above, ours, listed>>

Next == StartPart \/ Fork \/ EndsItself \/ Stop \/ StopAgain \/ Look \/ Halt \/ Tell \/ Wait
Spec == Init /\ [][Next]_vars

StopsAll == check = "left" => Living = {}

\* Not a rule: it has to fail, or no program was ever started between a look and the halt.
NothingIsLate == ~(check = "halts" /\ Found \ listed # {})
=============================================================================
