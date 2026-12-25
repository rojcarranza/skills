# Orders of events: TLA+

For rules about what may happen in which order: two users at once, a message that comes late or twice, a retry, a restart in the middle.
The check fetches the TLA+ tools itself and needs Java 11 or newer.

## Files

| File | Holds |
|---|---|
| `proofs/tla/Order.tla` | The spec. One spec can serve several rules |
| `proofs/tla/R2.cfg` | `\* Spec: Order.tla`, the sizes, and `INVARIANT R2` or `PROPERTY R2` |
| `proofs/tla/R2.broken.cfg` | The same with the step that keeps the rule left out, so TLC must refuse it |
| `proofs/cases/R2.sh` | Replays the order the broken setup prints on the shipped code. Exits 0 only when the code refuses it |

## Write it

1. **Say what should happen**, from the rule and the project's documents: the actors, their steps, and what each may do. Name them as the code does.
2. **Be true to the code.** Every action points to code a reviewer can open. One indivisible step in the spec is one indivisible step in the code. A read followed by a write is two steps unless a lock or a transaction holds both.
3. Include what goes wrong: late, twice, lost, restarted. Include every path in the code that writes the state the rule is about.
4. Define the rule under its own number: `R2 == shipped => paid`.
5. Give the smallest sizes that can show the rule, such as two actors and one restart.
6. Put the step that keeps the rule behind a constant. `R2.cfg` turns it on and `R2.broken.cfg` turns it off.
7. A spec that ends on purpose needs `CHECK_DEADLOCK FALSE` in both configs.

## Tie it to the code

A spec says nothing about the program until the program replays it.
A refusal counts only as the code's own refusal, or beside the same steps in a permitted order that succeed: a crash refuses nothing.
Read the order TLC prints for the broken setup, and write `cases/R2.sh` to drive the real code through those steps, in that order, with its own functions or its own requests. Never copy its logic into the script.
For a race, force the order with a hook, a barrier or a held lock. Do not hope for it with sleeps.

The break check of this tool is done on the code: remove the step that keeps the rule, and see the replay fail.

## When the code is wrong

Where the code lacks the step the rule needs, the spec that is true to the code breaks the rule, and `R2.cfg` is refused.
That is the finding. Report the order TLC prints as steps in the code's words. Do not add the missing step to the spec to get a pass.
