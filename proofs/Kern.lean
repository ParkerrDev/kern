import Std

namespace Kern

def fits (n : Int) : Prop := -9223372036854775808 ≤ n ∧ n ≤ 9223372036854775807

structure Interval (x : Int) where
  lo : Int
  hi : Int
  left : lo ≤ x
  right : x ≤ hi

theorem addRange {x y : Int} (a : Interval x) (b : Interval y)
    (lo : fits (a.lo + b.lo)) (hi : fits (a.hi + b.hi)) : fits (x + y) := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  unfold fits at *
  omega

theorem subRange {x y : Int} (a : Interval x) (b : Interval y)
    (lo : fits (a.lo - b.hi)) (hi : fits (a.hi - b.lo)) : fits (x - y) := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  unfold fits at *
  omega

theorem mulRange {x y : Int} (a : Interval x) (b : Interval y)
    (ax : 0 ≤ a.lo) (by' : 0 ≤ b.lo) (hi : fits (a.hi * b.hi)) : fits (x * y) := by
  have hx := Int.le_trans ax a.left
  have hy := Int.le_trans by' b.left
  have h₁ := Int.mul_nonneg hx hy
  have h₂ := Int.mul_le_mul_of_nonneg_right a.right hy
  have h₃ := Int.mul_le_mul_of_nonneg_left b.right (Int.le_trans hx a.right)
  unfold fits at *
  omega

/- Fix one factor. Multiplication preserves or reverses the other
   factor's interval according to the sign of the fixed value. -/
private theorem fixedProduct {x lo hi : Int} (a : Interval x) (c : Int)
    (l : lo ≤ a.lo * c ∧ a.lo * c ≤ hi)
    (h : lo ≤ a.hi * c ∧ a.hi * c ≤ hi) : lo ≤ x * c ∧ x * c ≤ hi := by
  by_cases hc : 0 ≤ c
  · exact ⟨Int.le_trans l.1 (Int.mul_le_mul_of_nonneg_right a.left hc),
           Int.le_trans (Int.mul_le_mul_of_nonneg_right a.right hc) h.2⟩
  · have hn : c ≤ 0 := by omega
    exact ⟨Int.le_trans h.1 (Int.mul_le_mul_of_nonpos_right a.right hn),
           Int.le_trans (Int.mul_le_mul_of_nonpos_right a.left hn) l.2⟩

/- The result applies both to the machine limits and to the tighter
   minimum and maximum carried into subsequent arithmetic. -/
theorem signedProduct {x y lo hi : Int} (a : Interval x) (b : Interval y)
    (ll : lo ≤ a.lo * b.lo ∧ a.lo * b.lo ≤ hi)
    (hh : lo ≤ a.hi * b.hi ∧ a.hi * b.hi ≤ hi)
    (lh : lo ≤ a.lo * b.hi ∧ a.lo * b.hi ≤ hi)
    (hl : lo ≤ a.hi * b.lo ∧ a.hi * b.lo ≤ hi) : lo ≤ x * y ∧ x * y ≤ hi := by
  rw [Int.mul_comm x y]
  apply fixedProduct b x
  · rw [Int.mul_comm b.lo x]
    exact fixedProduct a b.lo ll hl
  · rw [Int.mul_comm b.hi x]
    exact fixedProduct a b.hi lh hh

private theorem quotientNonneg {x d : Int} (hx : 0 ≤ x) (pos : 0 < d) :
    0 ≤ x.tdiv d ∧ x.tdiv d ≤ x :=
  ⟨Int.tdiv_nonneg hx (Int.le_of_lt pos), Int.tdiv_le_self d hx⟩

/- Each signed endpoint division performed by the checker fits, even
   at the minimum word where taking the absolute value would overflow. -/
theorem quotientFits {x d : Int} (hx : fits x) (pos : 0 < d) : fits (x.tdiv d) := by
  unfold fits at *
  by_cases h : 0 ≤ x
  · have := quotientNonneg h pos
    omega
  · have hn := quotientNonneg (x := -x) (by omega) pos
    rw [Int.neg_tdiv] at hn
    omega

theorem quotientRange {x d : Int} (a : Interval x) (pos : 0 < d) :
    a.lo.tdiv d ≤ x.tdiv d ∧ x.tdiv d ≤ a.hi.tdiv d :=
  ⟨Int.tdiv_le_tdiv pos a.left, Int.tdiv_le_tdiv pos a.right⟩

theorem sameQuotientRange {x d : Int} (a : Interval x) (pos : 0 < d)
    (same : a.lo.tdiv d = a.hi.tdiv d) :
    a.lo.tmod d ≤ x.tmod d ∧ x.tmod d ≤ a.hi.tmod d := by
  have h := quotientRange a pos
  have fixed : x.tdiv d = a.hi.tdiv d := by omega
  have := a.left
  have := a.right
  simp only [Int.tmod_def, same, fixed]
  omega

private theorem remainderNonneg {x d : Int} (hx : 0 ≤ x) (pos : 0 < d) :
    0 ≤ x.tmod d ∧ x.tmod d ≤ x := by
  have := Int.mul_nonneg (Int.le_of_lt pos) (Int.tdiv_nonneg hx (Int.le_of_lt pos))
  exact ⟨Int.tmod_nonneg d hx, by rw [Int.tmod_def]; omega⟩

theorem remainderRange {x d : Int} (a : Interval x) (pos : 0 < d) :
    min 0 (max (1-d) a.lo) ≤ x.tmod d ∧ x.tmod d ≤ max 0 (min (d-1) a.hi) := by
  have := a.left
  have := a.right
  have := Int.lt_tmod_of_pos x pos
  have := Int.tmod_lt_of_pos x pos
  by_cases hx : 0 ≤ x
  · have := remainderNonneg hx pos
    omega
  · have h := remainderNonneg (x := -x) (by omega) pos
    rw [Int.neg_tmod] at h
    omega

private theorem quotientAntitone {x u v : Int} (hx : 0 ≤ x) (hu : 0 < u) (uv : u ≤ v) :
    x.tdiv v ≤ x.tdiv u := by
  have hv : 0 < v := by omega
  have h : (x.tdiv v).natAbs ≤ (x.tdiv u).natAbs := by
    rw [Int.natAbs_tdiv, Int.natAbs_tdiv]
    exact Nat.div_le_div_left (by omega) (by omega)
  have := Int.tdiv_nonneg hx (Int.le_of_lt hu)
  have := Int.tdiv_nonneg hx (Int.le_of_lt hv)
  omega

private theorem quotientMonotone {x u v : Int} (hx : x < 0) (hu : 0 < u) (uv : u ≤ v) :
    x.tdiv u ≤ x.tdiv v := by
  have h := quotientAntitone (x := -x) (by omega) hu uv
  rw [Int.neg_tdiv, Int.neg_tdiv] at h
  omega

/- The two IDIV operands selected for a positive divisor interval. -/
theorem positiveQuotients {x d : Int} (a : Interval x) (b : Interval d) (hb : 0 < b.lo) :
    a.lo.tdiv (if a.lo < 0 then b.lo else b.hi) ≤ x.tdiv d ∧
    x.tdiv d ≤ a.hi.tdiv (if a.hi < 0 then b.hi else b.lo) := by
  have hd := Int.lt_of_lt_of_le hb b.left
  have h := quotientRange a hd
  constructor
  · apply Int.le_trans _ h.1
    split
    · exact quotientMonotone (by assumption) hb b.left
    · exact quotientAntitone (by omega) hd b.right
  · apply Int.le_trans h.2
    split
    · exact quotientMonotone (by assumption) hd b.right
    · exact quotientAntitone (by omega) hb b.left

private theorem flipNeg (p : Prop) [Decidable p] (u v : Int) :
      (if p then -u else -v) = -(if p then u else v) := by split <;> rfl

/- Negate in the mathematical model only. On the machine swap the
   endpoints and divide by the original negative words. -/
theorem negativeQuotients {x d : Int} (a : Interval x) (b : Interval d) (hb : b.hi < 0) :
    a.hi.tdiv (if a.hi < 0 then b.lo else b.hi) ≤ x.tdiv d ∧
    x.tdiv d ≤ a.lo.tdiv (if a.lo < 0 then b.hi else b.lo) := by
  let c : Interval (-d) := ⟨-b.hi, -b.lo, Int.neg_le_neg b.right, Int.neg_le_neg b.left⟩
  have h := positiveQuotients a c (by dsimp [c]; omega)
  dsimp [c] at h
  simp only [flipNeg, Int.tdiv_neg] at h
  omega

theorem negativeQuotientFits {x d : Int} (hx : fits x) (neg : d < 0)
    (guard : d ≠ -1 ∨ x ≠ -9223372036854775808) : fits (x.tdiv d) := by
  have hd : 0 < -d := by omega
  have fit := quotientFits hx hd
  rw [Int.tdiv_neg] at fit
  unfold fits at *
  by_cases hn : x < 0
  · by_cases h : d = -1
    · subst d
      simp only [Int.tdiv_neg, Int.tdiv_one]
      omega
    · have h₁ := quotientMonotone hn (u := 2) (v := -d) (by decide) (by omega)
      rw [Int.tdiv_neg] at h₁
      have h₂ := Int.tdiv_le_tdiv (c := 2) (by decide) hx.1
      have h₃ : Int.tdiv (-9223372036854775808) 2 = -4611686018427387904 := by decide
      omega
  · have := Int.tdiv_nonpos_of_nonneg_of_nonpos (by omega : 0 ≤ x) (Int.le_of_lt neg)
    omega

theorem divisorRemainders {x d m : Int} (a : Interval x)
    (pos : 0 < d) (upper : d ≤ m) :
    min 0 (max (1-m) a.lo) ≤ x.tmod d ∧ x.tmod d ≤ max 0 (min (m-1) a.hi) := by
  have := remainderRange a pos
  omega

theorem negativeRemainders {x d m : Int} (a : Interval x)
    (neg : d < 0) (lower : m ≤ d) :
    min 0 (max (1+m) a.lo) ≤ x.tmod d ∧ x.tmod d ≤ max 0 (min (-m-1) a.hi) := by
  have h := divisorRemainders a (d := -d) (by omega) (Int.neg_le_neg lower)
  rw [Int.tmod_neg] at h
  omega

private theorem quotientNonpos {x d : Int} (hx : x < 0) (hd : 0 < d) : x.tdiv d ≤ 0 := by
  have h := Int.tdiv_le_tdiv hd (Int.le_of_lt hx)
  simpa using h

/- When every pair has the same quotient q, x - d*q is increasing
   in x. Its extrema use opposite divisor endpoints according to q. -/
theorem positiveSameQuotient {x d : Int} (a : Interval x) (b : Interval d) (hb : 0 < b.lo)
    (same : a.lo.tdiv (if a.lo < 0 then b.lo else b.hi) =
            a.hi.tdiv (if a.hi < 0 then b.hi else b.lo)) :
    a.lo.tmod (if a.lo < 0 then b.lo else b.hi) ≤ x.tmod d ∧
    x.tmod d ≤ a.hi.tmod (if a.hi < 0 then b.hi else b.lo) := by
  have h := positiveQuotients a b hb
  have upper := Int.lt_of_lt_of_le (Int.lt_of_lt_of_le hb b.left) b.right
  have l := Int.le_antisymm h.1 (same.symm ▸ h.2)
  have r := same.symm.trans l
  constructor
  · rw [Int.tmod_def, Int.tmod_def, ← l]
    apply Int.sub_le_sub a.left
    split
    · exact Int.mul_le_mul_of_nonpos_right b.left (quotientNonpos (by assumption) hb)
    · exact Int.mul_le_mul_of_nonneg_right b.right (Int.tdiv_nonneg (by omega) (Int.le_of_lt upper))
  · rw [Int.tmod_def, Int.tmod_def, ← r]
    apply Int.sub_le_sub a.right
    split
    · exact Int.mul_le_mul_of_nonpos_right b.right (quotientNonpos (by assumption) upper)
    · exact Int.mul_le_mul_of_nonneg_right b.left (Int.tdiv_nonneg (by omega) (Int.le_of_lt hb))

theorem negativeSameQuotient {x d : Int} (a : Interval x) (b : Interval d) (hb : b.hi < 0)
    (same : a.lo.tdiv (if a.lo < 0 then b.hi else b.lo) =
            a.hi.tdiv (if a.hi < 0 then b.lo else b.hi)) :
    a.lo.tmod (if a.lo < 0 then b.hi else b.lo) ≤ x.tmod d ∧
    x.tmod d ≤ a.hi.tmod (if a.hi < 0 then b.lo else b.hi) := by
  let c : Interval (-d) := ⟨-b.hi, -b.lo, Int.neg_le_neg b.right, Int.neg_le_neg b.left⟩
  have h := positiveSameQuotient a c (by dsimp [c]; omega)
  dsimp [c] at h
  simp only [flipNeg, Int.tdiv_neg, Int.tmod_neg, same] at h
  exact h trivial

/- For dividend magnitudes in [h-w,h] each candidate divisor needs
   just one remainder. A wrap within that span restores the full bound. -/
private def residueBound (h w d : Nat) : Nat :=
  if h % d < w then d-1 else h % d

private theorem residueSafe {x h w d : Nat} (lo : h ≤ x+w) (hi : x ≤ h) (pos : 0 < d) :
    x % d ≤ residueBound h w d := by
  unfold residueBound
  have lt := Nat.mod_lt h pos
  split
  · have := Nat.mod_lt x pos
    omega
  · have := Nat.mod_add_div h d
    have eq : x = h % d - (h-x) + d * (h / d) := by omega
    have small : h % d - (h-x) < d := by omega
    rw [eq, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt small]
    omega

private def scanResidues (h w : Nat) : Nat → Nat → Nat → Nat
  | 0, _, best => best
  | n+1, top, best =>
    if top ≤ best then best
    else scanResidues h w n (top-1) (max best (residueBound h w top))

private theorem scanKeeps (h w n top best : Nat) :
    best ≤ scanResidues h w n top best := by
  induction n generalizing top best with
  | zero => exact Nat.le_refl _
  | succ n ih =>
    rw [scanResidues]
    split
    · exact Nat.le_refl _
    · exact Nat.le_trans (Nat.le_max_left _ _) (ih _ _)

private theorem scanSafe {x h w d : Nat} (lo : h ≤ x+w) (hi : x ≤ h) (pos : 0 < d)
    (n top best : Nat) (within : d ≤ top) (fuel : top < d+n) :
    x % d ≤ scanResidues h w n top best := by
  induction n generalizing top best with
  | zero => omega
  | succ n ih =>
    rw [scanResidues]
    split
    · have := Nat.mod_lt x pos
      omega
    · by_cases eq : d = top
      · subst top
        exact Nat.le_trans (residueSafe lo hi pos)
          (Nat.le_trans (Nat.le_max_right _ _) (scanKeeps ..))
      · exact ih _ _ (by omega) (by omega)

/- Unsigned magnitudes include 2^63. Taking them never requires
   representing the absolute value of the minimum word as a signed i64. -/
theorem boundedRemainderScan {x d : Int} {near far high width : Nat}
    (lo : high ≤ x.natAbs + width) (hi : x.natAbs ≤ high)
    (pos : 0 < near) (left : near ≤ d.natAbs) (right : d.natAbs ≤ far) :
    (x.tmod d).natAbs ≤ scanResidues high width (far-near+1) far 0 := by
  rw [Int.natAbs_tmod]
  exact scanSafe lo hi (by omega) _ _ _ right (by omega)

inductive Op where | add | sub | mul
def applyOp : Op → Int → Int → Int
  | .add => Int.add
  | .sub => Int.sub
  | .mul => Int.mul

inductive Expr where
  | lit (n : Int)
  | arg
  | bin (op : Op) (l r : Expr)

def eval (x : Int) : Expr → Int
  | .lit n => n
  | .arg => x
  | .bin op l r => applyOp op (eval x l) (eval x r)

def safe (x : Int) : Expr → Prop
  | .lit n => fits n
  | .arg => fits x
  | .bin op l r => safe x l ∧ safe x r ∧ fits (applyOp op (eval x l) (eval x r))

inductive Ins where
  | load (n : Int)
  | arg
  | push
  | combine (op : Op)

def emit : Expr → List Ins
  | .lit n => [.load n]
  | .arg => [.arg]
  | .bin op l r => emit l ++ [.push] ++ emit r ++ [.combine op]

/- Registers and the temporary stack are abstract. A failed arithmetic
check or a pop of the empty stack halts this model with none. -/
def run (x : Int) : List Ins → Int → List Int → Option (Int × List Int)
  | [], a, s => some (a, s)
  | .load n :: k, _, s => run x k n s
  | .arg :: k, _, s => run x k x s
  | .push :: k, a, s => run x k a (a :: s)
  | .combine _ :: _, _, [] => none
  | .combine op :: k, a, b :: s =>
    let n := applyOp op b a
    if -9223372036854775808 ≤ n ∧ n ≤ 9223372036854775807 then run x k n s else none

theorem lower (x : Int) (e : Expr) (ok : safe x e)
    (k : List Ins) (a : Int) (s : List Int) :
    run x (emit e ++ k) a s = run x k (eval x e) s := by
  induction e generalizing k a s with
  | lit => simp [run, emit, eval]
  | arg => simp [run, emit, eval]
  | bin op l r ihl ihr =>
    simp only [safe] at ok
    have h := ok.2.2
    unfold fits at h
    simp only [emit, List.append_assoc, List.cons_append, List.nil_append]
    rw [ihl ok.1, run, ihr ok.2.1, run]
    simp [eval, h]

def fold (step : Nat → Int → Option Int) (init : Int) : Nat → Option Int
  | 0 => some init
  | n + 1 => (fold step init n).bind (step n)

theorem foldSound (n : Nat) (init : Int) (step : Nat → Int → Option Int)
    (inv : Nat → Int → Prop) (post : Int → Prop)
    (start : fits init ∧ inv 0 init)
    (preserve : ∀ i a, i < n → fits a → inv i a →
      ∃ b, step i a = some b ∧ fits b ∧ inv (i + 1) b)
    (exit : ∀ a, fits a → inv n a → post a) :
    ∃ result, fold step init n = some result ∧ fits result ∧ post result := by
  have partialFold (k : Nat) (limit : k ≤ n) :
      ∃ a, fold step init k = some a ∧ fits a ∧ inv k a := by
    induction k with
    | zero => exact ⟨init, rfl, start⟩
    | succ i ih =>
      obtain ⟨a, ha, fa, ia⟩ := ih (by omega)
      obtain ⟨b, hb, fb, ib⟩ := preserve i a limit fa ia
      exact ⟨b, by simp [fold, ha, hb], fb, ib⟩
  obtain ⟨a, ha, fa, ia⟩ := partialFold n (by omega)
  exact ⟨a, ha, fa, exit a fa ia⟩

end Kern

namespace Kern

/- A fixed array occupies [base, base + 8*size) in its frame. -/
theorem slotBounds (base size i : Int)
    (inFrame : -65536 ≤ base ∧ base + 8*size ≤ 0)
    (valid : 0 ≤ i ∧ i < size) :
    -65536 ≤ base + 8*i ∧ base ≤ base + 8*i ∧
    base + 8*i + 7 < base + 8*size ∧ base + 8*i + 7 < 0 := by
  omega

/- cmp rax, size followed by unsigned jb. The length is at most 256. -/
theorem indexGuard (i size : Int) (input : fits i) (length : 1 ≤ size ∧ size ≤ 256) :
    (if i < 0 then i + 18446744073709551616 else i) < size ↔ 0 ≤ i ∧ i < size := by
  unfold fits at input
  split <;> omega

end Kern
