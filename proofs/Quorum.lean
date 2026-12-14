import Std

namespace Kern.Quorum

/- A keep[4] read is defined on full 64-bit words. A split first
   pair needs the second pair plus one of the first two words. -/
def vote (a b c d : UInt64) : Option UInt64 :=
  if a = b then
    if a = c ∨ a = d then some a else none
  else if c = d ∧ (a = c ∨ b = c) then some c else none

def copies (v a b c d : UInt64) : Nat :=
  (if a = v then 1 else 0) + (if b = v then 1 else 0) +
  (if c = v then 1 else 0) + (if d = v then 1 else 0)

theorem exact (v a b c d : UInt64) :
    vote a b c d = some v ↔ 3 ≤ copies v a b c d := by
  unfold vote copies
  grind

theorem unique (u v a b c d : UInt64) (diff : u ≠ v) :
    copies u a b c d + copies v a b c d ≤ 4 := by
  unfold copies
  grind

theorem one_fault (v a b c d : UInt64) (h : 3 ≤ copies v a b c d) :
    vote a b c d = some v := (exact v a b c d).mpr h

theorem two_faults (v a b c d : UInt64) (h : copies v a b c d = 2) :
    vote a b c d = none := by
  cases hv : vote a b c d with
  | none => rfl
  | some u =>
    have hu := (exact u a b c d).mp hv
    by_cases same : u = v
    · subst u
      omega
    · have := unique u v a b c d same
      omega

theorem limit (v w : UInt64) (diff : v ≠ w) : vote w w w v ≠ some v := by
  simp [vote, Ne.symm diff]

end Kern.Quorum
