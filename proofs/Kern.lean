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

/- A strict guard takes step 1 and a weak guard or equality takes step 0. -/
theorem sumCeiling {x y c step : Int} (a : Interval c) (guard : y + step ≤ c - x) :
    x + y ≤ a.hi - step := by
  have := a.right
  omega

theorem sumFloor {x y c step : Int} (a : Interval c) (guard : c - x + step ≤ y) :
    a.lo + step ≤ x + y := by
  have := a.left
  omega

theorem subRange {x y : Int} (a : Interval x) (b : Interval y)
    (lo : fits (a.lo - b.hi)) (hi : fits (a.hi - b.lo)) : fits (x - y) := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  unfold fits at *
  omega

theorem translateExclusion {x v : Int} (k : Int) (h : x ≠ v) :
    x + k ≠ v + k ∧ k + x ≠ v + k ∧ x - k ≠ v - k ∧ k - x ≠ k - v := by
  omega

theorem distinctThroughEquality {a b c d : Int}
    (ab : a ≤ b) (ba : b ≤ a) (bc : b ≠ c) (cd : c = d) : a ≠ d := by
  omega

/- A strict comparison adds one to the gap. Equality and weak order add zero. -/
theorem extendGap {x y z d step : Int} (xy : d ≤ y - x) (yz : step ≤ z - y) :
    d + step ≤ z - x := by omega

theorem gapBounds {x z d : Int} (a : Interval x) (b : Interval z) (gap : d ≤ z - x) :
    max d (b.lo - a.hi) ≤ z - x ∧ x - z ≤ min (-d) (a.hi - b.lo) ∧
    (2 ≤ d → x - z ≠ 0 ∧ x - z ≠ -1) := by
  have := a.right
  have := b.left
  omega

/- A comparison can remove a sign from the difference. The other
   endpoint must still be checked against the machine limits. -/
theorem differenceRange {x y : Int} (a : Interval x) (b : Interval y)
    (neg zero pos : Bool) (hn : x < y → neg) (hz : x = y → zero) (hp : y < x → pos) :
    (if neg then a.lo - b.hi else if zero then 0 else 1) ≤ x - y ∧
    x - y ≤ (if pos then a.hi - b.lo else if zero then 0 else -1) ∧
    (zero = false → x - y ≠ 0) := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  have n : neg ≠ true → y ≤ x := fun h => Int.le_of_not_gt (fun hxy => h (hn hxy))
  have p : pos ≠ true → x ≤ y := fun h => Int.le_of_not_gt (fun hyx => h (hp hyx))
  have z : zero ≠ true → x ≠ y := fun h hxy => h (hz hxy)
  refine ⟨?_, ?_, ?_⟩
  · split
    · omega
    · have := n (by assumption)
      split
      · omega
      · have := z (by assumption)
        omega
  · split
    · omega
    · have := p (by assumption)
      split
      · omega
      · have := z (by assumption)
        omega
  · intro h
    have := z (by simp [h])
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

private theorem squareMono {x y : Int} (hx : 0 ≤ x) (h : x ≤ y) : x*x ≤ y*y :=
  Int.le_trans (Int.mul_le_mul_of_nonneg_right h hx)
    (Int.mul_le_mul_of_nonneg_left h (Int.le_trans hx h))

/- If the interval includes zero, an explicit exclusion gives a lower
   bound of one. Otherwise the nearest endpoint supplies the lower bound. -/
theorem squareRange {x : Int} (a : Interval x) (nz : Bool) (guard : nz → x ≠ 0) :
    (if 0 < a.lo then a.lo*a.lo else if a.hi < 0 then a.hi*a.hi
     else if nz then 1 else 0) ≤ x*x ∧
    x*x ≤ max (a.lo*a.lo) (a.hi*a.hi) := by
  have l := a.left
  have h := a.right
  have neg : ∀ u v : Int, u ≤ v → v ≤ 0 → v*v ≤ u*u := by
    intro u v uv hv
    have t := squareMono (x := -v) (y := -u) (by omega) (by omega)
    simpa only [Int.neg_mul_neg] using t
  constructor
  · split
    · exact squareMono (by omega) l
    split
    · exact neg x a.hi h (by omega)
    have nonneg : 0 ≤ x*x := by
      by_cases hx : 0 ≤ x
      · exact Int.mul_nonneg hx hx
      · exact Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega)
    split
    · have ne := guard (by assumption)
      have : x*x ≠ 0 := fun eq => (Int.mul_eq_zero.mp eq).elim ne ne
      omega
    · exact nonneg
  · by_cases hx : 0 ≤ x
    · exact Int.le_trans (squareMono hx h) (Int.le_max_right _ _)
    · exact Int.le_trans (neg a.lo x l (by omega)) (Int.le_max_left _ _)

/- A product with magnitude one must have two factors of magnitude one.
   Splitting the signs gives the two possible pairs for each result. -/
theorem unitFactors {x y : Int} (h : x*y = 1 ∨ x*y = -1) :
    (x = 1 ∨ x = -1) ∧ (y = 1 ∨ y = -1) := by
  have u : x.natAbs * y.natAbs = 1 := by
    rw [← Int.natAbs_mul]
    rcases h with h | h <;> rw [h] <;> decide
  have hy := Int.natAbs_eq_iff.mp (Nat.eq_one_of_mul_eq_one_left u)
  rw [Nat.mul_comm] at u
  exact ⟨Int.natAbs_eq_iff.mp (Nat.eq_one_of_mul_eq_one_left u), hy⟩

theorem productSigns (x y : Int) :
    (x*y = -1 ↔ (x = -1 ∧ y = 1) ∨ (x = 1 ∧ y = -1)) ∧
    (x*y = 1 ↔ (x = 1 ∧ y = 1) ∨ (x = -1 ∧ y = -1)) := by
  constructor
  · constructor
    · intro h
      obtain ⟨hx | hx, hy | hy⟩ := unitFactors (Or.inr h)
      all_goals simp [hx, hy] at h ⊢
    · rintro (⟨rfl, rfl⟩ | ⟨rfl, rfl⟩) <;> decide
  · constructor
    · intro h
      obtain ⟨hx | hx, hy | hy⟩ := unitFactors (Or.inl h)
      all_goals simp [hx, hy] at h ⊢
    · rintro (⟨rfl, rfl⟩ | ⟨rfl, rfl⟩) <;> decide

theorem productExclusions (x y : Int) :
    (x ≠ 0 → y ≠ 0 → x*y ≠ 0) ∧ (x ≠ -1 → y ≠ -1 → x*y ≠ -1) := by
  constructor
  · exact fun a b eq => (Int.mul_eq_zero.mp eq).elim a b
  intro a b h
  rcases (productSigns x y).1.mp h with h | h
  · exact a h.1
  · exact b h.2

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

theorem sameValue (x : Int) : x - x = 0 ∧
    (x ≠ 0 → x.tdiv x = 1 ∧ fits (x.tdiv x) ∧ x.tmod x = 0) := by
  refine ⟨by omega, fun nz => ?_⟩
  rw [Int.tdiv_self nz, Int.tmod_self]
  unfold fits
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

/- A guard excludes zero. The remaining negative divisors end at k,
   either -1 or -2. The positive side starts at 1. -/
theorem splitGuard (d : Int) (exclude : Bool) (nz : d ≠ 0)
    (guard : exclude = true → d ≠ -1) :
    let k : Int := if exclude then -2 else -1
    k < 0 ∧ (d ≤ k ∨ 1 ≤ d) := by
  cases exclude <;> simp_all <;> omega

theorem splitJoin (x y trap : Int) (a : x ≠ trap) (b : y ≠ trap) (flag : Bool) :
    (if flag then x else y) ≠ trap := by
  split <;> assumption

theorem splitQuotient {x d k : Int} (a : Interval x) (hk : k < 0)
    (guard : d ≤ k ∨ 1 ≤ d) :
    min a.lo (a.hi.tdiv k) ≤ x.tdiv d ∧ x.tdiv d ≤ max a.hi (a.lo.tdiv k) := by
  have l := a.left
  have r := a.right
  have bounds := quotientRange a (d := -k) (by omega)
  simp only [Int.tdiv_neg] at bounds
  rcases guard with neg | pos
  · have hd : 0 < -d := by omega
    by_cases h : 0 ≤ x
    · have sign := quotientNonneg h hd
      have cmp := quotientAntitone h (u := -k) (v := -d) (by omega) (by omega)
      simp only [Int.tdiv_neg] at sign cmp
      omega
    · have sign := quotientNonpos (by omega : x < 0) hd
      have cmp := quotientMonotone (by omega : x < 0) (u := -k) (v := -d) (by omega) (by omega)
      simp only [Int.tdiv_neg] at sign cmp
      omega
  · by_cases h : 0 ≤ x
    · have := quotientNonneg h (by omega : 0 < d)
      have := Int.tdiv_nonpos_of_nonneg_of_nonpos h (Int.le_of_lt hk)
      omega
    · have low := quotientNonneg (by omega : 0 ≤ -x) (by omega : 0 < d)
      have high := quotientNonpos (by omega : x < 0) (by omega : 0 < -k)
      rw [Int.neg_tdiv] at low
      rw [Int.tdiv_neg] at high
      omega

theorem splitCornersFit {x k : Int} (a : Interval x) (lo : fits a.lo) (hi : fits a.hi)
    (hk : k < 0) (guard : k ≠ -1 ∨ a.lo ≠ -9223372036854775808) :
    fits (a.hi.tdiv k) ∧ fits (a.lo.tdiv k) := by
  have := a.left
  have := a.right
  exact ⟨negativeQuotientFits hi hk (by unfold fits at lo; omega),
         negativeQuotientFits lo hk guard⟩

theorem splitRemainder {x d : Int} (a : Interval x) (b : Interval d) (nz : d ≠ 0) :
    let m := max (-b.lo - 1) (b.hi - 1)
    min 0 (max (-m) a.lo) ≤ x.tmod d ∧ x.tmod d ≤ max 0 (min m a.hi) := by
  dsimp
  by_cases h : 0 < d
  · have := divisorRemainders a h b.right
    omega
  · have := negativeRemainders a (by omega : d < 0) b.left
    omega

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

/- H = q*top + r. The quotient is still q at top-1 precisely when
   r+q < top-1. A second division is useful only in that case. -/
private def canJump (h near fuel top : Nat) : Prop :=
  1 < fuel ∧ near < top ∧ h / top + h % top + 1 < top

private instance (h near fuel top : Nat) : Decidable (canJump h near fuel top) := by
  unfold canJump
  infer_instance

private def groupStart (h near fuel top : Nat) : Nat :=
  if canJump h near fuel top then max near (h / (h / top + 1) + 1) else top

private theorem groupProgress {h near fuel top : Nat} (pos : 0 < near)
    (jump : canJump h near fuel top) :
    near ≤ groupStart h near fuel top ∧ groupStart h near fuel top < top := by
  rw [groupStart, ite_eq_left jump]
  unfold canJump at jump
  have lim : h / (h / top + 1) < top-1 := by
    rw [Nat.div_lt_iff_lt_mul (Nat.zero_lt_succ _), Nat.mul_succ, Nat.sub_one_mul]
    have := Nat.div_add_mod h top
    omega
  omega

/- The low 64 bits of the product suffice, including when h is the
   magnitude of the minimum i64. The addition used for the jump test
   and the second divisor both fit unsigned words. -/
theorem residueWords {h near top fuel : Nat} (high : h ≤ 2^63)
    (pos : 0 < near) (order : near ≤ top) :
    h / top + h % top + 1 < 2^64 ∧
    0 < h / top + 1 ∧ h / top + 1 < 2^64 ∧
    near ≤ groupStart h near fuel top ∧ groupStart h near fuel top ≤ top ∧
    groupStart h near fuel top * (h / top) ≤ h := by
  have bounds : near ≤ groupStart h near fuel top ∧ groupStart h near fuel top ≤ top := by
    by_cases jump : canJump h near fuel top
    · have step := groupProgress pos jump
      exact ⟨step.1, Nat.le_of_lt step.2⟩
    · rw [groupStart, ite_eq_right jump]
      exact ⟨order, Nat.le_refl _⟩
  have product := Nat.mul_le_mul_right (h / top) bounds.2
  have sum := Nat.div_add_mod h top
  have lower := Nat.mul_le_mul_right (h / top) (Nat.le_trans pos order)
  rw [Nat.one_mul] at lower
  have := Nat.zero_le (h / top)
  have := Nat.zero_le (h % top)
  omega

/- For each visited group the products never exceed H, and H mod d
   increases as d decreases. No wrap occurs in [H-width,H] when
   the remainder at the largest divisor is at least width. -/
private theorem groupSafe {x h w near d top fuel : Nat}
    (lo : h ≤ x+w) (hi : x ≤ h) (pos : 0 < d) (within : d ≤ top)
    (start : groupStart h near fuel top ≤ d) (clear : w ≤ h % top) :
    x % d ≤ h - groupStart h near fuel top * (h / top) := by
  have same : h / d = h / top := by
    apply Nat.le_antisymm _ (Nat.div_le_div_left within pos)
    unfold groupStart at start
    split at start
    · have lim : h / (h / top + 1) < d := by omega
      rw [Nat.div_lt_iff_lt_mul (Nat.zero_lt_succ _), Nat.mul_comm d] at lim
      have := (Nat.div_lt_iff_lt_mul pos).mpr lim
      omega
    · exact Nat.le_of_eq (by rw [show d = top by omega])
  have left := Nat.mul_le_mul_right (h / top) start
  have right := Nat.mul_le_mul_right (h / top) within
  have eq := Nat.div_add_mod h d
  rw [same] at eq
  have := Nat.div_add_mod h top
  have good := residueSafe lo hi pos
  rw [residueBound, ite_eq_right (by omega)] at good
  omega

/- Fuel counts unsigned divisions. On exhaustion the remaining
   divisors can still contribute up to top-1. -/
private def scanResidues (h w near fuel top best : Nat) : Nat :=
  if top < near ∨ top ≤ best then best
  else if fuel = 0 ∨ h % top < w then top-1
  else
    let first := groupStart h near fuel top
    let cost := if canJump h near fuel top then 2 else 1
    scanResidues h w near (fuel-cost) (first-1) (max best (h - first * (h / top)))
termination_by fuel
decreasing_by split <;> omega

private theorem scanSafe {x h w near d : Nat} (lo : h ≤ x+w) (hi : x ≤ h)
    (pos : 0 < d) (left : near ≤ d) (fuel top best : Nat)
    (covered : d ≤ top ∨ x % d ≤ best) :
    x % d ≤ scanResidues h w near fuel top best := by
  induction fuel using Nat.strongRecOn generalizing top best with
  | ind fuel ih =>
    rw [scanResidues]
    have := Nat.mod_lt x pos
    split
    · omega
    split
    · omega
    apply ih
    · split <;> omega
    by_cases start : groupStart h near fuel top ≤ d
    · have hit := groupSafe lo hi pos (top := top) (fuel := fuel) (near := near)
      by_cases remains : d ≤ top
      · have := hit remains start (by omega)
        omega
      · omega
    · omega

theorem boundedRemainderScan {x d : Int} {near far high width : Nat}
    (lo : high ≤ x.natAbs + width) (hi : x.natAbs ≤ high)
    (pos : 0 < near) (left : near ≤ d.natAbs) (right : d.natAbs ≤ far) :
    (x.tmod d).natAbs ≤ scanResidues high width near 256 far 0 := by
  rw [Int.natAbs_tmod]
  exact scanSafe lo hi (by omega) left _ _ _ (.inl right)

/- A pending one-sided remainder starts with endpoints min 0 edge and
   max 0 edge. Record the endpoints after a sequence of locally checked
   additions and subtractions. Each right operand can vary independently. -/
inductive Translated (edge rem : Int) : Int → Int → Int → Prop where
  | start : Translated edge rem (min 0 edge) (max 0 edge) rem
  | add {l h x y : Int} (prev : Translated edge rem l h x) (b : Interval y) :
      Translated edge rem (l + b.lo) (h + b.hi) (x + y)
  | sub {l h x y : Int} (prev : Translated edge rem l h x) (b : Interval y) :
      Translated edge rem (l - b.hi) (h - b.lo) (x - y)

/- Refinement changes just one endpoint. The signed adjustment is
   edge + bound on the negative side and edge - bound on the positive
   side. Clamp the adjustment at zero if the original bound was tighter. -/
theorem refineTranslated {edge rem bound l h x : Int}
    (coarse : min 0 edge ≤ rem ∧ rem ≤ max 0 edge)
    (scan : -bound ≤ rem ∧ rem ≤ bound)
    (chain : Translated edge rem l h x) :
    l - min 0 (edge + bound) ≤ x ∧ x ≤ h - max 0 (edge - bound) := by
  induction chain with
  | start => omega
  | add _ b ih =>
    have := b.left
    have := b.right
    omega
  | sub _ b ih =>
    have := b.left
    have := b.right
    omega

theorem refinementFits {edge rem bound l h x : Int}
    (coarse : min 0 edge ≤ rem ∧ rem ≤ max 0 edge)
    (scan : -bound ≤ rem ∧ rem ≤ bound)
    (chain : Translated edge rem l h x)
    (he : fits edge) (hb : fits bound) (hl : fits l) (hh : fits h) :
    (edge < 0 → fits (edge + bound)) ∧ (0 ≤ edge → fits (edge - bound)) ∧
    fits (l - min 0 (edge + bound)) ∧ fits (h - max 0 (edge - bound)) := by
  have := refineTranslated coarse scan chain
  unfold fits at *
  omega

/- A one-sided correction t tightens the range for x exactly when
   both x and x+t lie in the original interval. This formulation also
   handles a negative scale, which exchanges the affected endpoints. -/
inductive Scaled (edge rem : Int) : Int → Int → Int → Int → Prop where
  | start : Scaled edge rem 1 (min 0 edge) (max 0 edge) rem
  | add {k l h x y : Int} (prev : Scaled edge rem k l h x) (b : Interval y) :
      Scaled edge rem k (l + b.lo) (h + b.hi) (x + y)
  | sub {k l h x y : Int} (prev : Scaled edge rem k l h x) (b : Interval y) :
      Scaled edge rem k (l - b.hi) (h - b.lo) (x - y)
  | mul {k l h x : Int} (prev : Scaled edge rem k l h x) (c : Int) :
      Scaled edge rem (k*c) (min (l*c) (h*c)) (max (l*c) (h*c)) (x*c)

def correction (edge bound : Int) : Int :=
  min 0 (edge + bound) + max 0 (edge - bound)

theorem refineScaled {edge rem bound k l h x : Int}
    (coarse : min 0 edge ≤ rem ∧ rem ≤ max 0 edge)
    (scan : -bound ≤ rem ∧ rem ≤ bound)
    (chain : Scaled edge rem k l h x) :
    l - min 0 (correction edge bound * k) ≤ x ∧
    x ≤ h - max 0 (correction edge bound * k) := by
  induction chain with
  | start => rw [Int.mul_one]; unfold correction; omega
  | add _ b ih =>
    have := b.left
    have := b.right
    omega
  | sub _ b ih =>
    have := b.left
    have := b.right
    omega
  | @mul k l h x _ c ih =>
    let t := correction edge bound * k
    have mul (y : Int) (lo : l ≤ y) (hi : y ≤ h) :
        min (l*c) (h*c) ≤ y*c ∧ y*c ≤ max (l*c) (h*c) :=
      fixedProduct ⟨l,h,lo,hi⟩ c (by dsimp; omega) (by dsimp; omega)
    have := mul x (by omega) (by omega)
    have shift := mul (x+t) (by unfold t; omega) (by unfold t; omega)
    rw [Int.add_mul] at shift
    rw [← Int.mul_assoc]
    unfold t at shift
    omega

theorem scaledCorrectionFits {edge rem bound k l h x : Int}
    (coarse : min 0 edge ≤ rem ∧ rem ≤ max 0 edge)
    (scan : -bound ≤ rem ∧ rem ≤ bound)
    (chain : Scaled edge rem k l h x)
    (prod : fits (edge*k)) (hl : fits l) (hh : fits h) :
    fits (correction edge bound * k) ∧
    fits (l - min 0 (correction edge bound * k)) ∧
    fits (h - max 0 (correction edge bound * k)) := by
  have := refineScaled coarse scan chain
  have range : min 0 edge ≤ correction edge bound ∧ correction edge bound ≤ max 0 edge := by
    unfold correction
    omega
  have delta : fits (correction edge bound * k) := by
    unfold fits at prod
    apply fixedProduct ⟨min 0 edge, max 0 edge, range.1, range.2⟩ k
    · rcases (show min 0 edge = 0 ∨ min 0 edge = edge by omega) with he | he
      · simp [he]
      · simpa [he] using prod
    · rcases (show max 0 edge = 0 ∨ max 0 edge = edge by omega) with he | he
      · simp [he]
      · simpa [he] using prod
  unfold fits at *
  omega

/- For a one-sided remainder of magnitude at most m, the initial
   coefficients are [-1,0] or [0,1]. The compiler multiplies these
   coefficients by each factor interval before translating either end. -/
def lowerCorner (l h a b : Int) : Int :=
  min 0 (min (min (l*a) (l*b)) (min (h*a) (h*b)))

def upperCorner (l h a b : Int) : Int :=
  max 0 (max (max (l*a) (l*b)) (max (h*a) (h*b)))

private theorem mulMin {m : Int} (hm : 0 ≤ m) (u v : Int) :
    min (m*u) (m*v) = m * min u v := by
  by_cases le : u ≤ v
  · have := Int.mul_le_mul_of_nonneg_left le hm
    rw [show min u v = u by omega]
    omega
  · have := Int.mul_le_mul_of_nonneg_left (show v ≤ u by omega) hm
    rw [show min u v = v by omega]
    omega

private theorem mulMax {m : Int} (hm : 0 ≤ m) (u v : Int) :
    max (m*u) (m*v) = m * max u v := by
  by_cases le : u ≤ v
  · have := Int.mul_le_mul_of_nonneg_left le hm
    rw [show max u v = v by omega]
    omega
  · have := Int.mul_le_mul_of_nonneg_left (show v ≤ u by omega) hm
    rw [show max u v = u by omega]
    omega

theorem scaledCorners {m : Int} (hm : 0 ≤ m) (l h a b : Int) :
    lowerCorner (m*l) (m*h) a b = m * lowerCorner l h a b ∧
    upperCorner (m*l) (m*h) a b = m * upperCorner l h a b := by
  unfold lowerCorner upperCorner
  simp only [Int.mul_assoc, mulMin hm, mulMax hm]
  constructor
  · simpa only [Int.mul_zero] using mulMin hm 0 (min (min (l*a) (l*b)) (min (h*a) (h*b)))
  · simpa only [Int.mul_zero] using mulMax hm 0 (max (max (l*a) (l*b)) (max (h*a) (h*b)))

/- This step works with either the coarse magnitude or any tighter
   bound from the scan, including when the factors straddle zero. -/
theorem variableProduct {m l h x y : Int} (hm : 0 ≤ m)
    (bounded : m*l ≤ x ∧ x ≤ m*h) (b : Interval y) :
    m * lowerCorner l h b.lo b.hi ≤ x*y ∧ x*y ≤ m * upperCorner l h b.lo b.hi := by
  have eq := scaledCorners hm l h b.lo b.hi
  rw [← eq.1, ← eq.2]
  unfold lowerCorner upperCorner
  apply signedProduct ⟨m*l, m*h, bounded.1, bounded.2⟩ b <;> dsimp <;> omega

/- The unscaled remainder starts on just one side of zero.
   The coefficient hull contains zero after every multiplication,
   so including zero explicitly does not change the four corners. -/
theorem productOrigin {t l h a b : Int} (signs : l ≤ 0 ∧ 0 ≤ h)
    (factor : a ≤ b) (mt : 0 ≤ t) :
    min (min (t*l*a) (t*l*b)) (min (t*h*a) (t*h*b)) = t * lowerCorner l h a b ∧
    max (max (t*l*a) (t*l*b)) (max (t*h*a) (t*h*b)) = t * upperCorner l h a b := by
  have eq := scaledCorners mt l h a b
  rw [← eq.1, ← eq.2]
  unfold lowerCorner upperCorner
  have low := Int.mul_le_mul_of_nonneg_left signs.1 mt
  rw [Int.mul_zero] at low
  have high := Int.mul_nonneg mt signs.2
  by_cases nonneg : 0 ≤ b
  · have ll := Int.mul_le_mul_of_nonneg_right low nonneg
    rw [Int.zero_mul] at ll
    have hh := Int.mul_nonneg high nonneg
    omega
  · have na : a ≤ 0 := by omega
    have ll := Int.mul_le_mul_of_nonpos_right low na
    have hh := Int.mul_le_mul_of_nonpos_right high na
    rw [Int.zero_mul] at ll hh
    omega

inductive ShiftedProduct (tight l h : Int) : Int → Int → Int → Prop where
  | start {x : Int} (bounded : tight*l ≤ x ∧ x ≤ tight*h) : ShiftedProduct tight l h 0 0 x
  | add {u v x y : Int} (prev : ShiftedProduct tight l h u v x) (b : Interval y) :
      ShiftedProduct tight l h (u+b.lo) (v+b.hi) (x+y)
  | sub {u v x y : Int} (prev : ShiftedProduct tight l h u v x) (b : Interval y) :
      ShiftedProduct tight l h (u-b.hi) (v-b.lo) (x-y)

theorem refineProducts {tight m l h u v x : Int}
    (chain : ShiftedProduct tight l h u v x) :
    m*l + u - (m-tight)*l ≤ x ∧ x ≤ m*h + v - (m-tight)*h := by
  simp only [Int.sub_mul]
  induction chain with
  | start range => omega
  | add _ b ih =>
    have := b.left
    have := b.right
    omega
  | sub _ b ih =>
    have := b.left
    have := b.right
    omega

theorem productCorrectionFits {tight m l h u v x : Int}
    (chain : ShiftedProduct tight l h u v x)
    (narrow : 0 ≤ tight ∧ tight ≤ m) (signs : l ≤ 0 ∧ 0 ≤ h)
    (pl : fits (m*l)) (ph : fits (m*h)) (lo : fits (m*l+u)) (hi : fits (m*h+v)) :
    fits ((m-tight)*l) ∧ fits ((m-tight)*h) ∧
    fits (m*l+u-(m-tight)*l) ∧ fits (m*h+v-(m-tight)*h) := by
  have := refineProducts (m := m) chain
  have left := Int.mul_le_mul_of_nonpos_right (show m-tight ≤ m by omega) signs.1
  have right := Int.mul_le_mul_of_nonneg_right (show m-tight ≤ m by omega) signs.2
  have nonpos := Int.mul_le_mul_of_nonneg_left signs.1 (show 0 ≤ m-tight by omega)
  have nonneg := Int.mul_nonneg (show 0 ≤ m-tight by omega) signs.2
  rw [Int.mul_zero] at nonpos
  unfold fits at *
  omega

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

/- The arbitrary step uses the count's upper bound only inside the
   loop. Its successor fits even at the largest signed count. -/
theorem foldIndex (i n hi : Int) (step : 0 ≤ i ∧ i < n)
    (bound : n ≤ hi) (word : fits hi) :
    0 < hi ∧ 0 ≤ i ∧ i ≤ hi-1 ∧ fits (i+1) := by
  unfold fits at *
  omega

theorem wordMask (x y : BitVec 64) (hi : Nat)
    (left : x.toNat ≤ hi) (small : hi < 2^63) :
    0 ≤ (x &&& y).toInt ∧ (x &&& y).toInt ≤ hi := by
  have h : (x &&& y).toNat ≤ x.toNat := Nat.and_le_left
  rw [BitVec.toInt_eq_toNat_cond]
  split <;> omega

/- BSR on the union of the endpoints gives a common width.
   A zero union requires no shift. -/
theorem wordWidth (a b x y : Nat) (hx : x ≤ a) (hy : y ≤ b) :
    let u := a ||| b
    let k := if u = 0 then 0 else u.log2 + 1
    x ||| y < 2^k ∧ x ^^^ y < 2^k := by
  have l : x ≤ a ||| b := Nat.le_trans hx Nat.left_le_or
  have r : y ≤ a ||| b := Nat.le_trans hy Nat.right_le_or
  dsimp only
  split
  · exact ⟨Nat.or_lt_two_pow (by omega) (by omega), Nat.xor_lt_two_pow (by omega) (by omega)⟩
  · have w : a ||| b < 2^((a ||| b).log2 + 1) := Nat.lt_log2_self
    exact ⟨Nat.or_lt_two_pow (by omega) (by omega), Nat.xor_lt_two_pow (by omega) (by omega)⟩

theorem wordComplement (x : BitVec 64) (lo hi : Int)
    (range : lo ≤ x.toInt ∧ x.toInt ≤ hi) :
    -hi-1 ≤ (~~~x).toInt ∧ (~~~x).toInt ≤ -lo-1 := by
  have h := x.isLt
  simp only [BitVec.toInt_eq_toNat_cond, BitVec.toNat_not] at *
  split at range <;> split <;> omega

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

-- examples/anomaly.kn uses this distance and triples the median distance.
theorem sampleDistance (x y : Int)
    (hx : -2147483648 ≤ x ∧ x ≤ 2147483647)
    (hy : -2147483648 ≤ y ∧ y ≤ 2147483647) :
    let d := max x y - min x y
    0 ≤ d ∧ d ≤ 4294967295 ∧ fits d ∧ fits (3*d) := by
  unfold fits
  omega

/- For x < y use gap = 1. For x ≤ y use gap = 0. A false
   comparison reverses the arguments and replaces gap with 1-gap. -/
theorem guardOrder {x y gap : Int} (a : Interval x) (b : Interval y)
    (step : gap = 0 ∨ gap = 1) (lo : fits a.lo) (hi : fits b.hi)
    (h : x + gap ≤ y) :
    fits (b.hi - gap) ∧ fits (a.lo + gap) ∧
    x ≤ min a.hi (b.hi - gap) ∧ max b.lo (a.lo + gap) ≤ y := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  unfold fits at *
  omega

theorem guardReverse (x y gap : Int) : ¬ x + gap ≤ y ↔ y + (1 - gap) ≤ x := by
  omega

theorem guardEqual {x y : Int} (a : Interval x) (b : Interval y) (h : x = y) :
    max a.lo b.lo ≤ x ∧ x ≤ min a.hi b.hi ∧
    max a.lo b.lo ≤ y ∧ y ≤ min a.hi b.hi := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  omega

theorem guardExclude {x y : Int} (a : Interval x) (b : Interval y)
    (lo : fits a.lo) (hi : fits a.hi) (single : b.lo = b.hi) (h : x ≠ y) :
    (a.lo = b.lo → fits (a.lo + 1) ∧ a.lo + 1 ≤ x) ∧
    (a.hi = b.lo → fits (a.hi - 1) ∧ x ≤ a.hi - 1) := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  unfold fits at *
  omega

-- The walker marks children exactly when the branch truth matches
-- the connective (true for AND, false for OR).
theorem guardLogic (isAnd p q : Bool)
    (taken : (if isAnd then p && q else p || q) = isAnd) :
    p = isAnd ∧ q = isAnd := by
  cases isAnd <;> cases p <;> cases q <;> simp_all

/- A missing right value represents a trap. For either short-circuit
   operator the left result alone determines whether it matters. -/
def shortGuard (isAnd left : Bool) (right : Option Bool) : Option Bool :=
  if left = isAnd then right else some left

theorem shortGuardSafe (isAnd left : Bool) (right : Option Bool)
    (safe : left = isAnd → right ≠ none) :
    shortGuard isAnd left right ≠ none := by
  unfold shortGuard
  split
  · exact safe (by assumption)
  · simp

/- The chain 0 < x < 10/x uses the middle operand as its divisor.
   The other example guards a three-element array with x < 0 || x ≥ 3. -/
theorem chainDivGuard (x : Int) (runs : decide (0 < x) = true) :
    x ≠ 0 ∧ fits ((10 : Int).tdiv x) := by
  have pos : 0 < x := of_decide_eq_true runs
  exact ⟨by omega, quotientFits (by unfold fits; decide) pos⟩

theorem orIndexGuard (x : Int)
    (runs : (decide (x < 0) || decide (x ≥ 3)) = false) :
    0 ≤ x ∧ x < 3 := by
  obtain ⟨lo, hi⟩ := guardLogic false (decide (x < 0)) (decide (x ≥ 3)) runs
  simp at lo hi
  omega

theorem guardJoin {x y : Int} (a : Interval x) (b : Interval y) (flag : Bool) :
    min a.lo b.lo ≤ (if flag then x else y) ∧
    (if flag then x else y) ≤ max a.hi b.hi := by
  have := a.left
  have := a.right
  have := b.left
  have := b.right
  split <;> omega

theorem guardNegate {x : Int} (a : Interval x) (lo : fits a.lo) (hi : fits a.hi)
    (checked : a.lo ≠ -9223372036854775808) :
    fits (-x) ∧ -a.hi ≤ -x ∧ -x ≤ -a.lo := by
  have := a.left
  have := a.right
  unfold fits at *
  omega

/- The complete arithmetic of examples/odd.kn, including the
   intermediates before wrapping into the inner half of i64. -/
theorem guardedOdd (x : Int) (input : fits x) :
    let h : Int := 4611686018427387904
    let y := if x < -h then x+h+h else if x ≥ h then x-h-h else x
    (x < -h → fits (x+h) ∧ fits (x+h+h)) ∧
    (x ≥ h → fits (x-h) ∧ fits (x-h-h)) ∧
    (-h ≤ y ∧ y < h) ∧ fits (y*2) ∧ fits (y*2+1) ∧
    (y*2+1) % 18446744073709551616 = (x*2+1) % 18446744073709551616 := by
  unfold fits at *
  dsimp
  split
  · omega
  · split <;> omega


end Kern
