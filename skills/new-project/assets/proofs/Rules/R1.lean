/-!
R1: A customer never gets back more than they paid.

An example to replace. The definitions say what the program must work out, in the words of the
design. The theorem has the rule's own number as its name. All amounts are in cents.
-/

/-- What one request pays back, when `refunded` of `paid` already went back. -/
def refund (paid refunded asked : Nat) : Nat :=
  min asked (paid - refunded)

theorem R1 (paid refunded asked : Nat) (soFar : refunded ≤ paid) :
    refunded + refund paid refunded asked ≤ paid := by
  unfold refund
  omega
