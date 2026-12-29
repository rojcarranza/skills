---------------------------- MODULE RepeatStops ----------------------------
(* How skills/repeat-tests/scripts/repeat.py ends what it started.

   NothingIsLeft, in plain words: once the script has ended, none of the programs it started is running.
   AKillEndsThemToo, in plain words: when the script itself is killed, so that it cannot clean up, the programs it
   started still end.

   Covers: main, Run.work and Started.end in that script. The front waits and the worker runs the rounds. The worker
   finishes, or is stopped, at any time. One of the two can be killed at any time. A running program can start another
   at any time, also between the look at what runs and the signal. Not covered: a kill of both, and how a program is
   found, which the tests check on the script.
   Each constant is a step that keeps the rules. With one of them off, TLC finds an order that breaks one, and
   tests/test_repeat_tests.py plays that order on the script. *)
EXTENDS Naturals

CONSTANTS
    LooksAgain,     \* after the signal it looks for programs once more, until it finds none
    WatchesFront,   \* the worker ends when the front is gone
    WatchesWorker   \* the front ends the programs when the worker was killed

Most == 4

VARIABLES front, worker, live, listed, born, killed
vars == <<front, worker, live, listed, born, killed>>

Init == /\ front = "waits" /\ worker = "runs"
        /\ live = {} /\ listed = {} /\ born = 0 /\ killed = FALSE

Born == born < Most /\ born' = born + 1 /\ live' = live \cup {born + 1}
Start == worker = "runs" /\ Born /\ UNCHANGED <<front, worker, listed, killed>>
Fork == live # {} /\ Born /\ UNCHANGED <<front, worker, listed, killed>>

Finish == worker = "runs" /\ worker' = "looks" /\ UNCHANGED <<front, live, listed, born, killed>>
Notice == /\ WatchesFront /\ front = "killed" /\ worker = "runs"
          /\ worker' = "looks" /\ UNCHANGED <<front, live, listed, born, killed>>

WorkerLooks == /\ worker = "looks" /\ listed' = live
               /\ worker' = IF live = {} THEN "left" ELSE "signals"
               /\ UNCHANGED <<front, live, born, killed>>
WorkerSignals == /\ worker = "signals" /\ live' = live \ listed
                 /\ worker' = IF LooksAgain THEN "looks" ELSE "left"
                 /\ UNCHANGED <<front, listed, born, killed>>

FrontWakes == /\ front = "waits" /\ worker \in {"left", "killed"}
              /\ front' = IF worker = "killed" /\ ~WatchesWorker THEN "left" ELSE "looks"
              /\ UNCHANGED <<worker, live, listed, born, killed>>
FrontLooks == /\ front = "looks" /\ listed' = live
              /\ front' = IF live = {} THEN "left" ELSE "signals"
              /\ UNCHANGED <<worker, live, born, killed>>
FrontSignals == /\ front = "signals" /\ live' = live \ listed
                /\ front' = IF LooksAgain THEN "looks" ELSE "left"
                /\ UNCHANGED <<worker, listed, born, killed>>

Kill == /\ ~killed /\ killed' = TRUE
        /\ \/ front # "left" /\ worker # "left" /\ front' = "killed" /\ UNCHANGED worker
           \/ worker # "left" /\ worker' = "killed" /\ UNCHANGED front
        /\ UNCHANGED <<live, listed, born>>

Script == Notice \/ WorkerLooks \/ WorkerSignals \/ FrontWakes \/ FrontLooks \/ FrontSignals
Next == Start \/ Fork \/ Finish \/ Script \/ Kill
\* A command that hangs never finishes, so Finish may never come. The script's own steps do.
Spec == Init /\ [][Next]_vars /\ WF_vars(Script)

NothingIsLeft == front = "left" => live = {}
AKillEndsThemToo == front = "killed" ~> live = {}
\* Not a rule: it has to fail, or no program was ever started between a look and its signal.
NothingIsLate == ~(worker = "signals" /\ live \ listed # {})
=============================================================================
