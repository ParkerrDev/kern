import Init

namespace DirectorySizes

abbrev Amounts := Nat → Nat

def credit (f : Amounts) (i bytes : Nat) : Amounts :=
  fun k => if k = i then f k + bytes else f k

/-- Slots 0 through n are live. Visit the greatest remaining slot first.
    The root, numbered zero, never transfers its charge. -/
def roll (parent : Nat → Nat) : Nat → Amounts → Amounts
  | 0, f => f
  | n+1, f => roll parent n (credit f (parent (n+1)) (f (n+1)))

/-- Independent specification for the total of a chosen subtree. -/
def subtotal (inside : Nat → Bool) (f : Amounts) : Nat → Nat
  | 0 => if inside 0 then f 0 else 0
  | n+1 => subtotal inside f n + if inside (n+1) then f (n+1) else 0

theorem earlier_zero (inside : Nat → Bool) (f : Amounts) (n : Nat)
    (outside : ∀ i ≤ n, inside i = false) : subtotal inside f n = 0 := by
  induction n with
  | zero => simp [subtotal, outside 0 (Nat.le_refl _)]
  | succ n ih =>
    rw [subtotal, ih (fun i h => outside i (Nat.le_succ_of_le h)), outside _ (Nat.le_refl _)]
    rfl

theorem later_credit (inside : Nat → Bool) (f : Amounts) (k b n : Nat)
    (after : n < k) : subtotal inside (credit f k b) n = subtotal inside f n := by
  induction n with
  | zero => simp [subtotal, credit, Nat.ne_of_lt after]
  | succ n ih =>
    rw [subtotal, subtotal, ih (Nat.lt_of_succ_lt after)]
    simp [credit, Nat.ne_of_lt after]

theorem transfer (inside : Nat → Bool) (f : Amounts) (k b n : Nat)
    (live : k ≤ n) :
    subtotal inside (credit f k b) n =
      subtotal inside f n + if inside k then b else 0 := by
  induction n with
  | zero =>
    have : k = 0 := Nat.eq_zero_of_le_zero live
    subst k
    cases h : inside 0 <;> simp [subtotal, credit, h]
  | succ n ih =>
    rw [subtotal, subtotal]
    by_cases eq : k = n+1
    · subst k
      rw [later_credit _ _ _ _ _ (Nat.lt_succ_self n)]
      cases inside (n+1) <;> simp [credit, Nat.add_assoc]
    · rw [ih (Nat.le_of_lt_succ (Nat.lt_of_le_of_ne live eq))]
      simp only [credit, ite_eq_right (Ne.symm eq)]
      exact Nat.add_right_comm _ _ _

theorem finalized (p : Nat → Nat) (earlier : ∀ i, p (i+1) ≤ i)
    (f : Amounts) (n k : Nat) (after : n < k) : roll p n f k = f k := by
  induction n generalizing f with
  | zero => rfl
  | succ n ih =>
    have small := Nat.lt_of_succ_lt after
    rw [roll, ih _ small]
    exact ite_eq_right (Nat.ne_of_gt (Nat.lt_of_le_of_lt (earlier n) small))

/-- For an arbitrary directory k, membership holds at k and nowhere
    earlier. Every later slot inherits membership from its parent.
    The reverse pass recovers exactly the sum of direct charges inside. -/
theorem exact_roll (p : Nat → Nat) (earlier : ∀ i, p (i+1) ≤ i)
    (inside : Nat → Bool) (k : Nat) (self : inside k = true)
    (outside : ∀ i < k, inside i = false)
    (inheritance : ∀ i, k < i → inside i = inside (p i))
    (f : Amounts) (n : Nat) (live : k ≤ n) :
    roll p n f k = subtotal inside f n := by
  induction n generalizing f with
  | zero =>
    have : k = 0 := Nat.eq_zero_of_le_zero live
    subst k
    simp [roll, subtotal, self]
  | succ n ih =>
    rw [roll, subtotal]
    by_cases last : k = n+1
    · subst k
      rw [finalized p earlier _ n _ (Nat.lt_succ_self n),
          earlier_zero _ _ _ (fun i h => outside i (Nat.lt_succ_of_le h)), self]
      simp [credit, Nat.ne_of_gt (Nat.lt_succ_of_le (earlier n))]
    · have lt := Nat.lt_of_le_of_ne live last
      rw [ih _ (Nat.le_of_lt_succ lt), transfer _ _ _ _ _ (earlier n), inheritance _ lt]

/-- For a single identity, take the least complete path by its bytewise
    rank. Equal minima and repeated visits make no difference. -/
theorem least_path (rest : List Nat) (first limit : Nat) :
    rest.foldl Nat.min first ≤ limit ↔ first ≤ limit ∨ ∃ x ∈ rest, x ≤ limit := by
  induction rest generalizing first with
  | nil => simp
  | cons a xs ih =>
    have small : Nat.min first a ≤ limit ↔ first ≤ limit ∨ a ≤ limit := by
      rcases Nat.le_total first a with h | h
      · change min first a ≤ limit ↔ _
        rw [Nat.min_eq_left h]
        exact ⟨Or.inl, fun g => g.elim id (Nat.le_trans h)⟩
      · change min first a ≤ limit ↔ _
        rw [Nat.min_eq_right h]
        exact ⟨Or.inr, fun g => g.elim (Nat.le_trans h) id⟩
    rw [List.foldl_cons, ih, small]
    simp [or_assoc]

theorem stable_owner (left right : List Nat) (a b : Nat)
    (names : ∀ k, k ∈ a :: left ↔ k ∈ b :: right) :
    left.foldl Nat.min a = right.foldl Nat.min b := by
  have bound (n : Nat) : left.foldl Nat.min a ≤ n ↔ right.foldl Nat.min b ≤ n := by
    have existsSame : (∃ x ∈ a :: left, x ≤ n) ↔ (∃ x ∈ b :: right, x ≤ n) := by
      simp only [names]
    simpa [least_path] using existsSame
  exact Nat.le_antisymm ((bound _).mpr (Nat.le_refl _)) ((bound _).mp (Nat.le_refl _))

/-- At any step of common-ancestor search, moving a node up is safe
    when the other is different and no deeper. Applied symmetrically
    at equal depths, neither removed node can be a common ancestor. -/
theorem climb (above : Nat → Nat → Prop) (p depth : Nat → Nat) (x y a : Nat)
    (step : a ≠ x → (above a x ↔ above a (p x)))
    (strict : above a y → a ≠ y → depth a < depth y)
    (different : x ≠ y) (lower : depth y ≤ depth x) :
    (above a x ∧ above a y) ↔ (above a (p x) ∧ above a y) := by
  have ne (hy : above a y) : a ≠ x := by
    intro eq
    subst a
    exact (Nat.not_lt_of_ge lower) (strict hy different)
  exact ⟨fun h => ⟨(step (ne h.2)).mp h.1,h.2⟩,
         fun h => ⟨(step (ne h.2)).mpr h.1,h.2⟩⟩

end DirectorySizes
