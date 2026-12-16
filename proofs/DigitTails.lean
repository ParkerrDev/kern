import Init

namespace DigitTails

-- Scan from the proposed digit to the first occupied position.
def first (m p : Nat) : Nat → Nat
  | 0 => 0
  | fuel + 1 => if m / p % 2 = 1 then p else first m (2*p) fuel

def update (m p : Nat) : Nat :=
  (m &&& ((m + 2^64 - p) % 2^64)) + p

def count (m : Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => m % 2 + count (m / 2) n

def valid (m d : Nat) : Bool :=
  let p := 2^d
  let removed := first m p (10-d)
  let next := update m p
  next == m - removed + p && next < 1024 &&
    ((removed == 0) == decide (m < p)) &&
    (count next 10 == count m 10 + (if m < p then 1 else 0))

set_option maxRecDepth 8192 in
set_option maxHeartbeats 8000000 in
theorem transition : ∀ m : Fin 1024, ∀ d : Fin 10, valid m.val d.val = true := by
  decide +kernel

end DigitTails
