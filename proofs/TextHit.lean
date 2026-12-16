import Init

namespace TextHit

/- The caller has validated the byte ranges. A hit is a byte in a
   half-open interval. The code stores the index plus one, reserving
   zero for a gap. Treat little-endian loads as exact natural numbers. -/
structure Ranges where
  start : Nat → Nat
  stop : Nat → Nat
  count : Nat
  nonempty : ∀ i, i < count → start i < stop i
  ordered : ∀ i j, i < j → j < count → stop i ≤ start j

def hit (r : Ranges) (p i : Nat) : Prop := r.start i ≤ p ∧ p < r.stop i

/- One step of text_span. Odd widths retain the middle entry in both halves. -/
def next (r : Ranges) (p low width : Nat) : Nat :=
  if r.start (low + width / 2) ≤ p then low + width / 2 else low

def candidate (r : Ranges) (p low width : Nat) : Nat :=
  if width > 1 then
    candidate r p (next r p low width) (width - width / 2)
  else low
termination_by width
decreasing_by omega

theorem locate (r : Ranges) (p low width : Nat)
    (positive : 0 < width) (bounded : low + width ≤ r.count) :
    candidate r p low width < r.count ∧
    ∀ i, low ≤ i → i < low + width → hit r p i → candidate r p low width = i := by
  induction width using Nat.strongRecOn generalizing low with
  | ind width ih =>
    rw [candidate]
    split
    · have mid : low + width / 2 < r.count := by omega
      have inside : next r p low width + (width - width / 2) ≤ r.count := by
        unfold next
        split <;> omega
      obtain ⟨valid, found⟩ := ih (width - width / 2) (by omega)
        (next r p low width) (by omega) inside
      refine ⟨valid, ?_⟩
      intro i lower upper insideRange
      obtain ⟨left, right⟩ := insideRange
      by_cases h : r.start (low + width / 2) ≤ p
      · have hi : low + width / 2 ≤ i := by
          by_cases earlier : i < low + width / 2
          · have := r.ordered i _ earlier mid
            omega
          omega
        exact found i (by simp only [next, ite_eq_left h]; omega)
          (by simp only [next, ite_eq_left h]; omega) ⟨left, right⟩
      · have lo : i < low + width / 2 := by
          by_cases later : low + width / 2 < i
          · have := r.ordered _ i later (by omega)
            have := r.nonempty _ mid
            omega
          have ne : low + width / 2 ≠ i := by
            intro eq
            rw [eq] at h
            exact h left
          omega
        exact found i (by simp only [next, ite_eq_right h]; omega)
          (by simp only [next, ite_eq_right h]; omega) ⟨left, right⟩
    · exact ⟨by omega, fun i lo hi _ => by omega⟩

def span (r : Ranges) (p : Nat) :=
  let i := candidate r p 0 r.count
  if r.count = 0 then 0 else if r.stop i ≤ p then 0 else if r.start i > p then 0 else i + 1

theorem correct (r : Ranges) (p i : Nat) :
    span r p = i + 1 ↔ i < r.count ∧ hit r p i := by
  by_cases empty : r.count = 0
  · simp [span, empty]
  obtain ⟨bound, found⟩ := locate r p 0 r.count (by omega) (by omega)
  simp only [span, ite_eq_right empty]
  constructor
  · split <;> try omega
    split <;> try omega
    intro eq
    unfold hit
    have := Nat.succ.inj eq
    subst i
    omega
  · rintro ⟨valid, insideRange⟩
    rw [found i (by omega) (by omega) insideRange]
    unfold hit at insideRange
    rw [ite_eq_right (by omega), ite_eq_right (by omega)]

theorem gap (r : Ranges) (p : Nat) :
    span r p = 0 ↔ ∀ i, i < r.count → ¬ hit r p i := by
  constructor
  · intro zero i valid inside
    have := (correct r p i).mpr ⟨valid, inside⟩
    omega
  · intro none
    cases answer : span r p with
    | zero => rfl
    | succ i =>
      obtain ⟨valid, inside⟩ := (correct r p i).mp answer
      exact False.elim (none i valid inside)

end TextHit
