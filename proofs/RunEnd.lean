import Init

namespace RunEnd

structure Argument (s : Nat → Nat) (n : Nat) : Prop where
  cap : n ≤ 256
  nonzero : ∀ j, j < n → s j ≠ 0
  last : s n = 0

variable {s : Nat → Nat} {n : Nat}

theorem outer (a : Argument s n) (i : Nat) (hi : i ≤ n) :
    i < 257 ∧ (s i ≠ 0 ↔ i < n) := by
  have := a.cap
  refine ⟨by omega, ?_, a.nonzero i⟩
  intro h
  have : i ≠ n := by intro e; exact h (e ▸ a.last)
  omega

theorem run (a : Argument s n) (l i c : Nat) (hl : l < n)
    (hi : i ≤ n) (cached : c = s l) :
    i < 257 ∧ (c = s i ↔ i < n ∧ s l = s i) := by
  have h := outer a i hi
  subst c
  refine ⟨h.1, ?_, And.right⟩
  intro eq
  exact ⟨h.2.mp (eq ▸ a.nonzero l hl), eq⟩

theorem outward (a : Argument s n) (l r : Nat) (hl : l ≤ n) (hr : r ≤ n) :
    r < 257 ∧ (0 < l → l - 1 < 257) ∧
    ((0 < l ∧ s (l-1) = s r) ↔ (r < n ∧ l > 0 ∧ s (l-1) = s r)) := by
  have := a.cap
  refine ⟨by omega, by omega, ?_, And.right⟩
  intro h
  have nz := a.nonzero (l-1) (by omega)
  exact ⟨(outer a r hr).2.mp (h.2 ▸ nz), h⟩

end RunEnd
