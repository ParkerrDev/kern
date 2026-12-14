import Init

/- For one playback query, ended i means frame end i ≤ time within the play.
   The proof assumes these comparisons form a prefix. Floating arithmetic,
   container parsing and the final deadline calculation are outside the model. -/
namespace Animated

def Ordered (ended : Nat → Bool) (n : Nat) : Prop :=
  ∀ i j, i ≤ j → j < n → ended j = true → ended i = true

theorem midpoint {lo hi n : Nat} (more : lo < hi) (bound : hi ≤ n) :
    lo ≤ lo + (hi - lo) / 2 ∧ lo + (hi - lo) / 2 < hi ∧ lo + (hi - lo) / 2 < n := by
  omega

/- The result pairs the partition point with the number of comparisons. -/
def search (ended : Nat → Bool) (lo hi : Nat) : Nat × Nat :=
  if lo < hi then
    let mid := lo + (hi - lo) / 2
    let r := if ended mid then search ended (mid + 1) hi else search ended lo mid
    (r.1, r.2 + 1)
  else (lo, 0)
termination_by hi - lo
decreasing_by all_goals omega

variable {ended : Nat → Bool} {n : Nat}

theorem partition (sorted : Ordered ended n) (lo hi : Nat) (bounds : lo ≤ hi) (cap : hi ≤ n) :
    let k := (search ended lo hi).1
    lo ≤ k ∧ k ≤ hi ∧ ∀ i, lo ≤ i → i < hi → (ended i = true ↔ i < k) := by
  rw [search]
  split
  · rename_i more
    let mid := lo + (hi - lo) / 2
    obtain ⟨left, right, valid⟩ := midpoint more cap
    dsimp only
    split
    · rename_i hit
      obtain ⟨a, b, cut⟩ := partition sorted (mid + 1) hi (by omega) cap
      refine ⟨Nat.le_trans (by omega) a, b, ?_⟩
      intro i l h
      by_cases earlier : i ≤ mid
      · exact iff_of_true (sorted i mid earlier valid hit) (Nat.lt_of_lt_of_le (by omega) a)
      · exact cut i (by omega) h
    · rename_i miss
      obtain ⟨a, b, cut⟩ := partition sorted lo mid left (by omega)
      refine ⟨a, Nat.le_trans b (by omega), ?_⟩
      intro i l h
      by_cases earlier : i < mid
      · exact cut i l earlier
      · exact iff_of_false (fun yes => miss (sorted mid i (by omega) (by omega) yes))
          (Nat.not_lt_of_ge (Nat.le_trans b (by omega)))
  · dsimp only
    exact ⟨by omega, bounds, fun _ a b => by omega⟩
termination_by hi - lo
decreasing_by all_goals omega

theorem comparisons (ended : Nat → Bool) (lo hi budget : Nat) (space : hi - lo < 2 ^ budget) :
    (search ended lo hi).2 ≤ budget := by
  induction budget generalizing lo hi with
  | zero =>
    rw [Nat.pow_zero] at space
    rw [search, ite_eq_right (by omega)]
    exact Nat.le_refl _
  | succ k ih =>
    rw [Nat.pow_succ] at space
    rw [search]
    split
    · dsimp only
      split <;> exact Nat.succ_le_succ (ih _ _ (by omega))
    · exact Nat.zero_le _

theorem logarithmic (ended : Nat → Bool) (n : Nat) :
    (search ended 0 n).2 ≤ n.log2 + 1 :=
  comparisons ended 0 n _ (by simpa using (Nat.lt_log2_self (n := n)))

def frame (ended : Nat → Bool) (n : Nat) := min (search ended 0 n).1 (n - 1)

theorem inBounds (ended : Nat → Bool) (nonempty : 0 < n) : frame ended n < n := by
  unfold frame
  omega

/- The last frame is also the fallback when all frames have ended. -/
theorem selected (sorted : Ordered ended n) (nonempty : 0 < n) :
    (∀ i, i < frame ended n → ended i = true) ∧
    (ended (frame ended n) = false ∨ frame ended n = n - 1) := by
  obtain ⟨_, _, cut⟩ := partition sorted 0 n (Nat.zero_le n) (Nat.le_refl n)
  have valid := inBounds ended nonempty
  unfold frame at *
  constructor
  · intro i h
    exact (cut _ (Nat.zero_le _) (by omega)).mpr (by omega)
  · by_cases last : (search ended 0 n).1 ≥ n - 1
    · exact Or.inr (by omega)
    · exact Or.inl (Bool.eq_false_iff.mpr (mt (cut _ (Nat.zero_le _) valid).mp (by omega)))

theorem unique (sorted : Ordered ended n) {i : Nat} (valid : i < n)
    (prior : ∀ j, j < i → ended j = true)
    (current : ended i = false ∨ i = n - 1) : frame ended n = i := by
  have nonempty : 0 < n := by omega
  have bound := inBounds ended nonempty
  obtain ⟨before, chosen⟩ := selected sorted nonempty
  have order {a b : Nat} (limit : a < n) (earlier : ∀ j, j < a → ended j = true)
      (stop : ended b = false ∨ b = n - 1) : a ≤ b := by
    apply Nat.le_of_not_gt
    intro lt
    cases stop with
    | inl miss => simp [earlier b lt] at miss
    | inr last => omega
  exact Nat.le_antisymm (order bound before current) (order valid prior chosen)

#print axioms midpoint
#print axioms partition
#print axioms comparisons
#print axioms logarithmic
#print axioms inBounds
#print axioms selected
#print axioms unique

end Animated
