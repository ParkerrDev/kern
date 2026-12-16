import Init

namespace EditDisplay

/- A frame keeps the prefix and suffix of one validated document,
   replacing its primary selection with the pending input. -/
abbrev Bytes := List UInt8

def draw (before mark after : Bytes) := before ++ mark ++ after

theorem recover_mark (before mark after : Bytes) :
    ((draw before mark after).drop before.length).take mark.length = mark := by
  simp [draw]

theorem copy_bounds (n a b width capacity : Nat) (ordered : a ≤ b) (endOk : b ≤ n)
    (fits : a + width + (n - b) ≤ capacity) :
    a ≤ n ∧ b + (n - b) = n ∧ a ≤ capacity ∧ a + width ≤ capacity ∧
    a + width + (n - b) = n - (b - a) + width := by
  omega

theorem cursor_bounds (a width x y : Nat) (xy : x ≤ y) (bound : y ≤ width) :
    a ≤ a + x ∧ a + x ≤ a + y ∧ a + y ≤ a + width := by omega

theorem wipe_tail (old next capacity : Nat) (ok : old ≤ capacity) (fits : next ≤ capacity) :
    next + (old - next) = max old next ∧ next + (old - next) ≤ capacity := by omega

/- Positions are clamped to the source length before projection.
   Swap edge and dest to map back. The prefix ends at a, the source
   replacement at edge and the target replacement at dest. -/
def project (a edge dest p : Nat) (trailing : Bool) :=
  if p < a ∨ (p = a ∧ p < edge) then p
  else if p > edge ∨ (p = edge ∧ edge > a) then dest + (p - edge)
  else if trailing then dest else a

theorem bounded (a edge dest p n : Nat) (bias : Bool)
    (right : a ≤ dest) (fits : edge ≤ n) (input : p ≤ n) :
    project a edge dest p bias ≤ dest + (n - edge) := by
  unfold project
  (repeat' split) <;> omega

theorem insertion (a dest : Nat) :
    project a a dest a false = a ∧ project a a dest a true = dest := by
  simp [project]

theorem retained (a edge dest p : Nat) (f g : Bool)
    (left : a ≤ edge) (right : a ≤ dest) (outside : p < a ∨ edge < p) :
    project a dest edge (project a edge dest p f) g = p := by
  rcases outside with h | h
  · simp [project, h]
  · have h₁ : ¬ (p < a ∨ p = a ∧ p < edge) := by omega
    have h₂ : ¬ (dest + (p - edge) < a ∨ dest + (p - edge) = a ∧ dest + (p - edge) < dest) := by omega
    have h₃ : dest + (p - edge) > dest := by omega
    simp [project, h₁, h, h₂, h₃]
    omega

theorem nearest (a edge dest p : Nat) (inside : a < p ∧ p < edge) :
    project a edge dest p (decide (p - a ≥ edge - p)) =
      (if p - a < edge - p then a else dest) := by
  unfold project
  (repeat' split) <;> simp_all <;> omega

/- The endpoint cuts are already on scalar boundaries. The first
   interval ends before the mark, the second starts after it. -/
def leftSize (a s e : Nat) := min e a - s
def rightSize (b s e : Nat) := e - max b s

theorem coverage (s e a b : Nat) (range : s ≤ e) (ordered : a ≤ b) :
    leftSize a s e + rightSize b s e + (min e b - max s a) = e - s := by
  unfold leftSize rightSize
  omega

theorem suffix_span (n s e a b width : Nat) (fits : e ≤ n) (present : max b s < e) :
    let start := a + width + (max b s - b)
    let stop := a + width + (e - b)
    a + width ≤ start ∧ start < stop ∧ stop ≤ a + width + (n - b) ∧
      stop - start = rightSize b s e := by
  unfold rightSize
  omega

theorem split_span (s e a b width : Nat) (ordered : a ≤ b)
    (hasLeft : leftSize a s e > 0) (hasRight : rightSize b s e > 0) :
    s < a ∧ b < e ∧ s + leftSize a s e + width = a + width + (max b s - b) := by
  unfold leftSize at *
  unfold rightSize at *
  omega

/- Flooring before clipping a scalar-aligned cut gives the same
   endpoint as clipping first and then flooring in the retained run.
   Re-encoding unchanged UTF-8 bytes preserves scalar boundaries. -/
theorem clip_floor (floor : Nat → Nat) (cut p : Nat)
    (ordered : ∀ x y, x ≤ y → floor x ≤ floor y) (aligned : floor cut = cut) :
    floor (min p cut) = min (floor p) cut ∧
    floor (max p cut) = max (floor p) cut := by
  by_cases h : p ≤ cut
  · have := ordered p cut h
    rw [Nat.min_eq_left h, Nat.max_eq_right h, aligned]
    omega
  · have rev : cut ≤ p := by omega
    have := ordered cut p rev
    rw [Nat.min_eq_right rev, Nat.max_eq_left rev, aligned]
    omega

theorem piece_storage (count : Nat) (initial : count ≤ 1) :
    2 * count < 4 ∧ 2 * count + 1 < 4 ∧ count + 1 ≤ 2 := by
  omega

end EditDisplay
