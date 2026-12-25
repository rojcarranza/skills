# Rules

The rules this project's code must always hold. `verify-code` checks each one.
The three below are examples: replace them.

Commit proofs/: not asked yet

| Rule | In plain words | Tool | Covers | Checked |
|---|---|---|---|---|
| R1 | A customer never gets back more than they paid. | Lean | src/refund.py | - |
| R2 | An order ships only after it is paid. | TLA+ | src/warehouse.py | - |
| R3 | The app never accepts a refund larger than the payment. | Run | src/*.py | - |
