import Init

namespace EditSlots

theorem argumentGuard (pos count : Nat) (inv : pos < count) (limit : count ≤ 2^63 - 1) :
    0 < pos + 1 ∧ pos + 1 ≤ 2^63 - 1 ∧
    (pos + 1 < count ∨ pos + 1 = count) := by omega

theorem advance (n i : Nat) (h : i < n / 2) (bound : n ≤ 256) :
    i + 1 ≤ n / 2 ∧ i + 1 ≤ 128 ∧ i < n / 2 ∧ n / 2 < n := by omega

theorem exit (n i : Nat) (inv : i ≤ n / 2) (done : ¬i < n / 2)
    (v : Int) (base : i = 0 → v = 0) :
    i = n / 2 ∧ v + ↑n - ↑i = if n < 2 then (n : Int) else v + ↑(n - n / 2) := by
  split <;> omega

end EditSlots
