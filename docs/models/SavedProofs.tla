---------------------------- MODULE SavedProofs ----------------------------
(* The saved proofs of skills/new-project/scripts/proofs.sh, for one rule in two clones on one computer.

   SavedAreTrue, in plain words: a check uses a saved proof only when a proof of the same files, with the same tools
   and in the same clone, ran to its end and passed.

   Covers: inputs, reuse, save and part in that script. A person edits the proof at any time, the tools are updated
   once, two checks run at once, and either can be stopped at any step and started again.
   Each constant is a step that keeps the rule. With one of them off, TLC finds an order that breaks it, and
   tests/test_saved_proofs.py plays that order on the script. *)
EXTENDS Naturals

CONSTANTS
    CopiesFiles,   \* the proof runs on the copy its inputs were listed from, not on the project's files
    AsksTools,     \* the tools' versions are read again before a proof is saved
    NamesClone,    \* the clone is part of the inputs
    MovesWhole     \* a saved proof is written aside and moved into place

Checks == {"one", "two"}
Clones == {"a", "b"}
Texts == {"right", "wrong"}
Tools == {1, 2}
\* Only this text holds, and only with the newer tools: a new version can also refuse what the old one took.
Passes(text, tool) == text = "right" /\ tool = 2

VARIABLES
    file,      \* each clone's proof as it is on the disk
    tool,      \* the version of the tools
    saved,     \* the saved proofs: what each is found by, what really ran, and whether it is whole
    check      \* each check: its step, its clone, what it listed, and what its proof ran on

vars == <<file, tool, saved, check>>
None == [text |-> "none", tool |-> 0, clone |-> "none"]
Idle == [step |-> "idle", clone |-> "a", listed |-> None, ran |-> None]

Init ==
    /\ file \in [Clones -> Texts]
    /\ tool = 1
    /\ saved = {}
    /\ check = [c \in Checks |-> Idle]

Edit(clone) == /\ \E text \in Texts : file' = [file EXCEPT ![clone] = text]
               /\ UNCHANGED <<tool, saved, check>>
Update == tool = 1 /\ tool' = 2 /\ UNCHANGED <<file, saved, check>>

Key(inputs) == IF NamesClone THEN inputs ELSE [inputs EXCEPT !.clone = "any"]
Found(c) == {entry \in saved : entry.key = Key(check[c].listed)}

List(c) == /\ check[c].step = "idle"
           /\ \E clone \in Clones :
                check' = [check EXCEPT ![c] = [step |-> "listed", clone |-> clone, ran |-> None,
                    listed |-> [text |-> file[clone], tool |-> tool, clone |-> clone]]]
           /\ UNCHANGED <<file, tool, saved>>
Reuse(c) == /\ check[c].step = "listed"
            /\ Found(c) # {}
            /\ check' = [check EXCEPT ![c].step = "reused"]
            /\ UNCHANGED <<file, tool, saved>>
Run(c) == /\ check[c].step = "listed"
          /\ Found(c) = {}
          /\ LET text == IF CopiesFiles THEN check[c].listed.text ELSE file[check[c].clone]
             IN check' = [check EXCEPT ![c].step = IF Passes(text, tool) THEN "passed" ELSE "idle",
                                       ![c].ran = [text |-> text, tool |-> tool, clone |-> check[c].clone]]
          /\ UNCHANGED <<file, tool, saved>>
Entry(c, whole) == [key |-> Key(check[c].listed), ran |-> check[c].ran, whole |-> whole]
Save(c) == /\ check[c].step = "passed"
           /\ IF AsksTools /\ tool # check[c].listed.tool
              THEN saved' = saved /\ check' = [check EXCEPT ![c] = Idle]
              ELSE IF MovesWhole
              THEN saved' = saved \union {Entry(c, TRUE)} /\ check' = [check EXCEPT ![c] = Idle]
              ELSE saved' = saved \union {Entry(c, FALSE)} /\ check' = [check EXCEPT ![c].step = "saving"]
           /\ UNCHANGED <<file, tool>>
Finish(c) == /\ check[c].step = "saving"
             /\ saved' = (saved \ {Entry(c, FALSE)}) \union {Entry(c, TRUE)}
             /\ check' = [check EXCEPT ![c] = Idle]
             /\ UNCHANGED <<file, tool>>
Stop(c) == check[c].step # "idle" /\ check' = [check EXCEPT ![c] = Idle] /\ UNCHANGED <<file, tool, saved>>

Next == \/ Update
        \/ \E clone \in Clones : Edit(clone)
        \/ \E c \in Checks : List(c) \/ Reuse(c) \/ Run(c) \/ Save(c) \/ Finish(c) \/ Stop(c)
Spec == Init /\ [][Next]_vars

SavedAreTrue ==
    \A c \in Checks : check[c].step = "reused" =>
        \A entry \in Found(c) : entry.whole /\ entry.ran = check[c].listed /\ Passes(entry.ran.text, entry.ran.tool)

\* Not a rule: TLC has to find an order that ends in a reuse, or the rule above says nothing.
NothingIsReused == \A c \in Checks : check[c].step # "reused"
=============================================================================
