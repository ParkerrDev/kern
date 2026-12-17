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

/-- Evaluate a predicate at the two outside positions of each equal
    pair. A rejected width can have shorter borders that still pass. -/
def retry (accept : Nat → Bool) (t : Table) : Nat → Nat → Bool
  | 0, _ => false
  | _+1, 0 => false
  | fuel+1, k+1 => accept (k+1) || retry accept t fuel (t (k+1))

theorem retry_ok (accept : Nat → Bool) (p seen : Codes) (t : Table)
    (valid : Ready p t p.length) (fuel k cap : Nat) (fit : cap ≤ p.length)
    (enough : k ≤ fuel) (h : Best p seen cap k) :
    retry accept t fuel k = true ↔
      ∃ j, 0 < j ∧ j ≤ cap ∧ p.take j <:+ seen ∧ accept j = true := by
  induction fuel generalizing k cap with
  | zero =>
    have z := Nat.eq_zero_of_le_zero enough
    simp only [retry, Bool.false_eq_true, false_iff]
    rintro ⟨j, pos, le, s, _⟩
    have := h.max j le s
    omega
  | succ fuel ih =>
    cases k with
    | zero =>
      simp only [retry, Bool.false_eq_true, false_iff]
      rintro ⟨j, pos, le, s, _⟩
      exact Nat.not_lt_of_ge (h.max j le s) pos
    | succ k =>
      have size := Nat.le_trans h.fits fit
      have link := valid (k+1) (by omega) size
      have next : Best p seen k (t (k+1)) := by
        refine ⟨link.fits, link.matched.trans h.matched, ?_⟩
        intro j le s
        exact link.max j le (List.suffix_of_suffix_length_le s h.matched (by
          rw [List.length_take_of_le (by omega : j ≤ p.length), List.length_take_of_le size]
          omega))
      rw [retry, Bool.or_eq_true, ih _ k (by omega) (by have := next.fits; omega) next]
      have := h.fits
      constructor
      · rintro (hit | ⟨j, pos, le, s, hit⟩)
        · exact ⟨k+1, by omega, h.fits, h.matched, hit⟩
        · exact ⟨j, pos, by omega, s, hit⟩
      · rintro ⟨j, pos, le, s, hit⟩
        have bound := h.max j le s
        by_cases same : j = k+1
        · exact .inl (same ▸ hit)
        · exact .inr ⟨j, pos, by omega, s, hit⟩

/-- At a candidate separator both inner edges have two in-record
    neighbors, even when the capture or its copy has width one. -/
theorem inner_bounds {lo left right stop : Nat}
    (first : lo < left) (sep : left < right) (last : right < stop) :
    ∀ i, i = left ∨ i = right → lo ≤ i - 1 ∧ i - 1 < i ∧ i < stop := by
  intro i edge
  have bounds : lo < i ∧ i < stop := by
    rcases edge with rfl | rfl
    · exact ⟨first, Nat.lt_trans sep last⟩
    · exact ⟨Nat.lt_trans first sep, last⟩
  exact ⟨Nat.le_sub_one_of_lt bounds.1,
    Nat.sub_lt (Nat.lt_of_le_of_lt (Nat.zero_le _) bounds.1) (Nat.zero_lt_succ 0), bounds.2⟩

/-- Moving to a shorter border changes the two outside positions only.
    Both tests beside the separator may run once before the retry loop. -/
theorem separator_ok (before after : Nat → Bool) (outer : Nat → Nat → Bool)
    (left right : Nat) (p seen : Codes) (t : Table)
    (valid : Ready p t p.length) (fuel k cap : Nat) (fit : cap ≤ p.length)
    (enough : k ≤ fuel) (h : Best p seen cap k) :
    (before left && after right &&
      retry (fun j => outer (left-j) (right+j)) t fuel k) = true ↔
      ∃ j, 0 < j ∧ j ≤ cap ∧ p.take j <:+ seen ∧
        before left = true ∧ after right = true ∧ outer (left-j) (right+j) = true := by
  rw [Bool.and_eq_true, Bool.and_eq_true, retry_ok _ _ _ _ valid _ _ _ fit enough h]
  constructor
  · rintro ⟨⟨l, r⟩, j, pos, le, s, pass⟩
    exact ⟨j, pos, le, s, l, r, pass⟩
  · rintro ⟨j, pos, le, s, l, r, pass⟩
    exact ⟨⟨l, r⟩, j, pos, le, s, pass⟩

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
