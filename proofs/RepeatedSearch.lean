import SearchBridge

namespace RepeatedSearch
open SearchBridge

/-- The runs beside a delimiter have already been case-normalized.
    Only a suffix touching its left edge and a prefix touching its right
    edge can participate. Both must have the same positive width. -/
def Repeats (left right : Codes) : Prop :=
  ∃ word : Codes, 0 < word.length ∧ word <:+ left ∧ word <+: right

theorem trim_ok {left right a b : Codes} (l : a <:+ left) (r : b <+: right)
    (wa : a.length = min left.length right.length) (wb : b.length = a.length) :
    Repeats left right ↔ Repeats a b := by
  constructor
  · rintro ⟨x, pos, s, p⟩
    have le : x.length ≤ a.length := by rw [wa]; exact Nat.le_min.mpr ⟨s.length_le, p.length_le⟩
    exact ⟨x, pos, List.suffix_of_suffix_length_le s l le,
      List.prefix_of_prefix_length_le p r (wb.symm ▸ le)⟩
  · rintro ⟨x, pos, s, p⟩
    exact ⟨x, pos, s.trans l, p.trans r⟩

/-- Consume the whole left window, retaining the final prefix length.
    A match partway through the window is insufficient. -/
def finish (p : Codes) (t : Table) (k : Nat) : Codes → Nat
  | [] => k
  | x :: xs => finish p t (advance p t x k k) xs

theorem finish_best (p seen rest : Codes) (t : Table) (k : Nat)
    (valid : Ready p t p.length) (h : Best p seen seen.length k)
    (fits : seen.length + rest.length ≤ p.length) :
    Best p (seen ++ rest) (seen ++ rest).length (finish p t k rest) := by
  induction rest generalizing seen k with
  | nil => simpa [finish] using h
  | cons c cs ih =>
    have small : seen.length < p.length := by simp at fits; omega
    have le := Nat.le_trans h.fits (Nat.le_of_lt small)
    have next := advance_best p seen t c p.length k seen.length k h small valid
      (Nat.le_refl _) (.inl le)
    have ok := ih (seen ++ [c]) _ (by simpa using next) (by simp at fits ⊢; omega)
    simpa [finish] using ok

theorem positive_iff {a b : Codes} {k : Nat} (same : a.length = b.length)
    (best : Best b a a.length k) : 0 < k ↔ Repeats a b := by
  constructor
  · intro pos
    have fits : k ≤ b.length := same ▸ best.fits
    exact ⟨b.take k, by rwa [List.length_take_of_le fits], best.matched, List.take_prefix _ _⟩
  · rintro ⟨x, pos, s, ⟨rest, eq⟩⟩
    have pre : b.take x.length = x := by rw [← eq]; simp
    exact Nat.lt_of_lt_of_le pos (best.max x.length s.length_le (pre.symm ▸ s))

theorem overlap_ok (a b : Codes) (same : a.length = b.length) :
    0 < finish b (prepare b empty b.length).table 0 a ↔ Repeats a b := by
  obtain ⟨ok, size⟩ := prepare_ok b empty b.length (cold b) (Nat.le_refl _)
  have ready := ok.entries
  rw [size] at ready
  simp [empty] at ready
  have best := finish_best b [] a _ 0 ready (zero_best _ _) (by simp [same])
  exact positive_iff same (by simpa [empty] using best)

/-- Orient the run outwards from the delimiter. If its bytes are word
    characters, no cut strictly inside the run can be a word boundary.
    The outer neighbor still needs a separate check. -/
theorem boundary_ok (word : Nat → Prop) (taken rest : Codes)
    (inside : ∀ c ∈ taken ++ rest, word c)
    (cut : ∀ c tail, rest = c :: tail → ¬ word c) : rest = [] := by
  cases rest with
  | nil => rfl
  | cons c tail => exact False.elim (cut c tail rfl (inside c (by simp)))

end RepeatedSearch
