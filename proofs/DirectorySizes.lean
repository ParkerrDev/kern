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


/-- Model the three loops with one step per depth. Equal depths move
    together. At depth zero both inputs must already be the root. -/
def meet (p depth : Nat → Nat) : Nat → Nat → Nat → Nat
  | 0, x, _ => x
  | n+1, x, y =>
    if x = y then x
    else if depth y < depth x then meet p depth n (p x) y
    else if depth x < depth y then meet p depth n x (p y)
    else meet p depth n (p x) (p y)

structure Tree (p depth : Nat → Nat) (above : Nat → Nat → Prop) : Prop where
  root : ∀ x, depth x = 0 → x = 0
  up : ∀ x, 0 < depth x → depth (p x) < depth x
  self : ∀ x, above x x
  step : ∀ a x, a ≠ x → (above a x ↔ above a (p x))
  strict : ∀ a x, above a x → a ≠ x → depth a < depth x

variable {p depth : Nat → Nat} {above : Nat → Nat → Prop}

/-- The result has exactly the ancestors that the two inputs share. -/
theorem common_exact (tree : Tree p depth above) (a x y fuel : Nat)
    (hx : depth x ≤ fuel) (hy : depth y ≤ fuel) :
    above a (meet p depth fuel x y) ↔ above a x ∧ above a y := by
  induction fuel generalizing x y with
  | zero =>
    have ex := tree.root x (Nat.eq_zero_of_le_zero hx)
    have ey := tree.root y (Nat.eq_zero_of_le_zero hy)
    simp [meet, ex, ey]
  | succ n ih =>
    by_cases same : x = y
    · simp [meet, same]
    rw [meet, ite_eq_right same]
    by_cases left : depth y < depth x
    · have step := tree.up x (Nat.zero_lt_of_lt left)
      have dx := Nat.le_of_lt_succ (Nat.lt_of_lt_of_le step hx)
      have dy := Nat.le_of_lt_succ (Nat.lt_of_lt_of_le left hx)
      rw [ite_eq_left left, ih _ _ dx dy]
      exact (climb above p depth x y a (tree.step a x) (tree.strict a y) same (Nat.le_of_lt left)).symm
    rw [ite_eq_right left]
    by_cases right : depth x < depth y
    · have step := tree.up y (Nat.zero_lt_of_lt right)
      have dx := Nat.le_of_lt_succ (Nat.lt_of_lt_of_le right hy)
      have dy := Nat.le_of_lt_succ (Nat.lt_of_lt_of_le step hy)
      rw [ite_eq_left right, ih _ _ dx dy]
      exact and_comm.trans ((climb above p depth y x a (tree.step a y)
        (tree.strict a x) (Ne.symm same) (Nat.le_of_lt right)).symm.trans and_comm)
    have le := Nat.le_of_not_gt right
    have ge := Nat.le_of_not_gt left
    have pos : 0 < depth x := by
      apply Nat.pos_of_ne_zero
      intro z
      exact same ((tree.root _ z).trans (tree.root _ ((Nat.le_antisymm le ge).trans z)).symm)
    have px := tree.up x pos
    have py := tree.up y (Nat.lt_of_lt_of_le pos ge)
    have diff : y ≠ p x := Nat.ne_of_gt (Nat.lt_of_lt_of_le px ge) ∘ congrArg depth
    rw [ite_eq_right right, ih _ _ (Nat.le_of_lt_succ (Nat.lt_of_lt_of_le px hx))
                             (Nat.le_of_lt_succ (Nat.lt_of_lt_of_le py hy))]
    have l := climb above p depth x y a (tree.step a x) (tree.strict a y) same le
    have r := climb above p depth y (p x) a (tree.step a y) (tree.strict a (p x))
      diff (Nat.le_trans (Nat.le_of_lt px) ge)
    exact (l.trans (and_comm.trans (r.trans and_comm))).symm

def owner (p depth : Nat → Nat) (x y : Nat) :=
  meet p depth (max (depth x) (depth y)) x y

theorem shared (tree : Tree p depth above) (a first : Nat) (others : List Nat) :
    above a (others.foldl (owner p depth) first) ↔ ∀ x ∈ first :: others, above a x := by
  induction others generalizing first with
  | nil => simp
  | cons b xs ih =>
    rw [List.foldl_cons, ih]
    simp only [List.forall_mem_cons, owner,
      common_exact tree a first b _ (Nat.le_max_left _ _) (Nat.le_max_right _ _), and_assoc]

theorem stable_ancestor (tree : Tree p depth above) (left right : List Nat) (x y : Nat)
    (same : ∀ k, k ∈ x :: left ↔ k ∈ y :: right) :
    left.foldl (owner p depth) x = right.foldl (owner p depth) y := by
  have eq (a : Nat) : above a (left.foldl (owner p depth) x) ↔
      above a (right.foldl (owner p depth) y) := by
    rw [shared tree, shared tree]
    simp only [same]
  by_cases h : left.foldl (owner p depth) x = right.foldl (owner p depth) y
  · exact h
  exfalso
  have xy := tree.strict _ _ ((eq _).mp (tree.self _)) h
  have yx := tree.strict _ _ ((eq _).mpr (tree.self _)) (Ne.symm h)
  exact Nat.lt_asymm xy yx

end DirectorySizes
