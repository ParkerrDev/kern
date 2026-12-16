import Init

namespace SliceSearch

-- hits i is the longest substring beginning at i that occurs in the
-- right half. A width best+1 succeeds precisely when best < hits i.
def walk (hits : Nat → Nat) (i best : Nat) : Nat → Nat
  | 0 => best
  | steps + 1 =>
    if best < hits i then walk hits i (best+1) steps
    else walk hits (i+1) best steps

def Maximal (hits : Nat → Nat) (n value : Nat) : Prop :=
  (∀ j, j < n → hits j ≤ value) ∧ (value = 0 ∨ ∃ j, j < n ∧ value ≤ hits j)

theorem invariant (hits : Nat → Nat) (n : Nat)
    (fits : ∀ j, j < n → hits j + j ≤ n) (steps i best : Nat)
    (budget : i + best + steps = n)
    (prior : ∀ j, j < i → hits j ≤ best)
    (seen : best = 0 ∨ ∃ j, j < n ∧ best ≤ hits j) :
    Maximal hits n (walk hits i best steps) := by
  induction steps generalizing i best with
  | zero =>
    refine ⟨?_, seen⟩
    intro j hj
    rw [walk]
    by_cases prev : j < i
    · exact prior j prev
    · have := fits j hj
      omega
  | succ steps ih =>
    rw [walk]
    split
    · exact ih i (best+1) (by omega) (fun j h => Nat.le_succ_of_le (prior j h))
        (Or.inr ⟨i, by omega, by omega⟩)
    · refine ih (i+1) best (by omega) ?_ seen
      intro j hj
      by_cases eq : j = i
      · subst j
        omega
      · exact prior j (by omega)

theorem longest (hits : Nat → Nat) (n : Nat) (fits : ∀ j, j < n → hits j + j ≤ n) :
    Maximal hits n (walk hits 0 0 n) :=
  invariant hits n fits n 0 0 (by omega) (by intros; omega) (Or.inl rfl)

-- A missed four-byte prefix cannot exclude the final three starts.
theorem skip (n i j : Nat) (room : i + 4 ≤ n) (candidate : i ≤ j ∧ j < n)
    (short : ¬ j + 4 ≤ n) : i < n - 3 ∧ n - 3 ≤ j := by omega

theorem earlierPair (j i : Nat) : j + 2 ≤ i ↔ j + 1 < i := by omega

end SliceSearch
