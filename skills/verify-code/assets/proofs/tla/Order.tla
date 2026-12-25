------------------------------- MODULE Order -------------------------------
\* An example to replace: one order, from the shop to the warehouse.
\* The warehouse ships when it holds a message that the order is paid. The message may come
\* twice, and a restart of the warehouse loses the ones it holds.
EXTENDS Naturals

CONSTANTS
  Restarts,   \* how often the warehouse may restart: the size of this check
  AskPayment  \* TRUE is the design; FALSE leaves out the step that keeps R2

VARIABLES paid, message, shipped, restarts
vars == <<paid, message, shipped, restarts>>

Init == paid = FALSE /\ message = 0 /\ shipped = FALSE /\ restarts = 0

Pay == ~paid /\ paid' = TRUE /\ message' = 1 /\ UNCHANGED <<shipped, restarts>>

SendAgain == paid /\ message < 2 /\ message' = message + 1 /\ UNCHANGED <<paid, shipped, restarts>>

Restart == restarts < Restarts /\ restarts' = restarts + 1 /\ message' = 0 /\ UNCHANGED <<paid, shipped>>

Ship == ~shipped /\ (AskPayment => message > 0) /\ shipped' = TRUE /\ UNCHANGED <<paid, message, restarts>>

Next == Pay \/ SendAgain \/ Restart \/ Ship

Spec == Init /\ [][Next]_vars

\* R2: An order ships only after it is paid.
R2 == shipped => paid

=============================================================================
