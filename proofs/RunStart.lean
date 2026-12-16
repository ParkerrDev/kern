import Init

namespace RunStart

-- Keeping the start fixed while advancing i gives the same run length
-- as keeping i fixed and advancing the old right cursor.
theorem length (start taken n : Nat) (room : start + taken < n) (cap : n ≤ 256) :
    start + taken + 1 - start = taken + 1 ∧ start + taken + 1 ≤ 256 := by omega

-- The new left cursor is one past the byte to compare. The old signed
-- cursor started at start - 1 and could end at -1.
theorem guard (start taken right n : Nat) (h : taken ≤ start) :
    (right < n ∧ start - taken > 0) ↔
      ((start : Int) - 1 - taken ≥ 0 ∧ right < n) := by omega

theorem pair (start stop taken n : Nat) (valid : start < stop ∧ stop ≤ n)
    (more : stop + taken < n ∧ start - taken > 0) (cap : n ≤ 256) :
    ((↑(start - taken - 1) : Int) = (start : Int) - 1 - taken) ∧
    start - taken - 1 < stop + taken ∧ stop + taken < 256 ∧
    start - taken - 1 = start - (taken + 1) ∧
    stop + taken + 1 = stop + (taken + 1) ∧ taken + 1 ≤ start := by omega

def expand (s : Nat → Nat) (n : Nat) : Nat → Nat → Nat → Nat
  | 0, _, _ => 0
  | fuel+1, l, r =>
    if r < n ∧ l > 0 ∧ s (l-1) = s r then 1 + expand s n fuel (l-1) (r+1) else 0

def previous (s : Nat → Nat) (n : Nat) : Nat → Int → Nat → Nat
  | 0, _, _ => 0
  | fuel+1, l, r =>
    if l ≥ 0 ∧ r < n ∧ s l.toNat = s r then 1 + previous s n fuel (l-1) (r+1) else 0

theorem same (s : Nat → Nat) (n fuel l r : Nat) :
    expand s n fuel l r = previous s n fuel (↑l - 1) r := by
  induction fuel generalizing l r with
  | zero => rfl
  | succ fuel ih =>
    have eq : ((l : Int) - 1).toNat = l - 1 := by omega
    have iff : (r < n ∧ l > 0 ∧ s (l-1) = s r) ↔
        ((l : Int) - 1 ≥ 0 ∧ r < n ∧ s (l-1) = s r) := by omega
    simp only [expand, previous, eq, ← iff]
    split
    · rename_i h
      rw [ih, show (↑(l-1) : Int) - 1 = ↑l - 1 - 1 by omega]
    · rfl

end RunStart
