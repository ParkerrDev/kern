import Init

namespace TextCaret

/- Offsets are relative to a validated UTF-8 run. A scalar occupies one
   leading byte followed by zero to three continuation bytes. The caller
   checks the actual code points and the allocation containing the run. -/
def scalar (c n : Nat) : Prop :=
  (c < 128 ∧ n = 1) ∨ (194 ≤ c ∧ c ≤ 223 ∧ n = 2) ∨
  (224 ≤ c ∧ c ≤ 239 ∧ n = 3) ∨ (240 ≤ c ∧ c ≤ 244 ∧ n = 4)

def width (c : Nat) : Nat :=
  1 + (if c ≥ 192 then 1 else 0) + (if c ≥ 224 then 1 else 0) +
    (if c ≥ 240 then 1 else 0)

def streamWidth (c : Nat) : Nat :=
  if c < 192 then 1 else if c < 224 then 2 else if c < 240 then 3 else 4

theorem sameWidth (c : Nat) : streamWidth c = width c := by
  unfold streamWidth width
  repeat' first | omega | split

theorem size (c n : Nat) (h : scalar c n) : width c = n ∧ 0 < n := by
  unfold scalar at h
  rw [← sameWidth]
  unfold streamWidth
  repeat' first | omega | split

structure Run where
  byte : Nat → Nat
  pos : Nat → Nat
  count : Nat
  first : pos 0 = 0
  lead : ∀ i, i < count → scalar (byte (pos i)) (pos (i+1) - pos i)
  interior : ∀ i p, i < count → pos i < p → p < pos (i+1) →
    128 ≤ byte p ∧ byte p < 192

theorem step (r : Run) (i : Nat) (h : i < r.count) :
    r.pos i < r.pos (i+1) ∧ r.pos i + width (r.byte (r.pos i)) = r.pos (i+1) := by
  obtain ⟨w, positive⟩ := size _ _ (r.lead i h)
  omega

theorem ordered (r : Run) (i j : Nat) (lt : i < j) (hi : j ≤ r.count) :
    r.pos i < r.pos j := by
  induction j with
  | zero => omega
  | succ j ih =>
    have grow := (step r j (by omega)).1
    by_cases eq : i = j
    · subst i
      exact grow
    exact Nat.lt_trans (ih (by omega) (by omega)) grow

def edge (r : Run) (p : Nat) : Prop :=
  p ≤ r.pos r.count ∧ ¬ (p < r.pos r.count ∧ 128 ≤ r.byte p ∧ r.byte p < 192)

theorem boundary (r : Run) (p : Nat) :
    edge r p ↔ ∃ i, i ≤ r.count ∧ r.pos i = p := by
  constructor
  · rintro ⟨bound, valid⟩
    suffices ∀ j, j ≤ r.count → p ≤ r.pos j → ∃ i, i ≤ j ∧ r.pos i = p from
      this _ (Nat.le_refl _) bound
    intro j
    induction j with
    | zero =>
      intro _ h
      have := r.first
      exact ⟨0, by omega, by omega⟩
    | succ j ih =>
      intro hi h
      by_cases eq : r.pos (j+1) = p
      · exact ⟨j+1, by omega, eq⟩
      by_cases before : p ≤ r.pos j
      · obtain ⟨i, le, e⟩ := ih (by omega) before
        exact ⟨i, by omega, e⟩
      have last : r.pos (j+1) ≤ r.pos r.count := by
        by_cases endPos : j+1 = r.count
        · simp [endPos]
        exact Nat.le_of_lt (ordered r _ _ (by omega) (by omega))
      exact False.elim (valid ⟨by omega, r.interior j p (by omega) (by omega) (by omega)⟩)
  · rintro ⟨i, hi, rfl⟩
    by_cases eq : i = r.count
    · subst i
      simp [edge]
    have := r.lead i (by omega)
    unfold scalar at this
    exact ⟨Nat.le_of_lt (ordered r i r.count (by omega) (by omega)), by omega⟩

def advance (r : Run) (p : Nat) : Nat → Nat
  | 0 => p
  | n+1 => if p < r.pos r.count then advance r (p + width (r.byte p)) n else p

theorem clamped (r : Run) (i n : Nat) (valid : i ≤ r.count) :
    advance r (r.pos i) n = r.pos (min (i+n) r.count) := by
  induction n generalizing i with
  | zero => simp [advance, Nat.min_eq_left valid]
  | succ n ih =>
    rw [advance]
    by_cases eq : i = r.count
    · subst i
      rw [ite_eq_right (by omega), Nat.min_eq_right (by omega)]
    have lt : i < r.count := by omega
    rw [ite_eq_left (ordered r _ _ lt (by omega)), (step r i lt).2, ih (i+1) (by omega)]
    congr 2
    omega

def caret (r : Run) (p n : Nat) : Nat :=
  if p > r.pos r.count then 0
  else if p < r.pos r.count ∧ 128 ≤ r.byte p ∧ r.byte p < 192 then 0
  else advance r p n + 1

theorem rejected (r : Run) (p n : Nat) :
    caret r p n = 0 ↔ ¬ ∃ i, i ≤ r.count ∧ r.pos i = p := by
  rw [← boundary]
  unfold caret edge
  split
  · omega
  split <;> omega

theorem accepted (r : Run) (i n : Nat) (valid : i ≤ r.count) :
    caret r (r.pos i) n = r.pos (min (i+n) r.count) + 1 := by
  obtain ⟨bound, lead⟩ := (boundary r _).mpr ⟨i, valid, rfl⟩
  unfold caret
  rw [ite_eq_right (by omega), ite_eq_right lead, clamped r i n valid]

end TextCaret
