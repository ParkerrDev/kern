import Std

namespace LiteralRemainder

def scale (b : Int) := 2^64 * b
def magic (b d : Int) := scale b / d + 1

-- b is the leading power of two of the positive non-power divisor d.
theorem multiplier {b d : Int} (_pos : 0 < b) (lo : b < d) (hi : d < 2*b)
    (small : d < 2^31) : 2^63 ≤ magic b d ∧ magic b d < 2^64 := by
  have hd : 0 < d := by omega
  unfold magic
  have h₁ : 2^63 ≤ scale b / d := by
    rw [Int.le_ediv_iff_mul_le hd]
    unfold scale
    omega
  have h₂ : scale b / d < 2^64 - 1 := by
    rw [Int.ediv_lt_iff_lt_mul hd]
    unfold scale
    omega
  omega

theorem bracket {b d x : Int} (pos : 0 < b) (lo : b < d) (hi : d < 2*b)
    (hx : 0 < x) (bound : x ≤ 2^63) :
    x / d * scale b < x * magic b d ∧ x * magic b d < x / d * scale b + scale b := by
  have hd : 0 < d := by omega
  have hs : 0 < scale b := by unfold scale; omega
  have hq := (Int.ediv_eq_iff_of_pos hd).mp (show x / d = x / d from rfl)
  have hr := (Int.ediv_eq_iff_of_pos hd).mp (show scale b / d = scale b / d from rfl)
  have hm : scale b < magic b d * d ∧ magic b d * d ≤ scale b + d := by
    unfold magic
    rw [Int.add_mul, Int.one_mul]
    omega
  have small : x * d < scale b := by
    have := Int.mul_le_mul_of_nonneg_right bound (Int.le_of_lt hd)
    unfold scale
    omega
  constructor
  · apply Int.lt_of_mul_lt_mul_right (a := d) _ (Int.le_of_lt hd)
    calc
      x / d * scale b * d = x / d * d * scale b := by ac_rfl
      _ ≤ x * scale b := Int.mul_le_mul_of_nonneg_right hq.1 (Int.le_of_lt hs)
      _ < x * (magic b d * d) := Int.mul_lt_mul_of_pos_left hm.1 hx
      _ = x * magic b d * d := by ac_rfl
  · apply Int.lt_of_mul_lt_mul_right (a := d) _ (Int.le_of_lt hd)
    calc
      x * magic b d * d = x * (magic b d * d) := by ac_rfl
      _ ≤ x * (scale b + d) := Int.mul_le_mul_of_nonneg_left hm.2 (Int.le_of_lt hx)
      _ < (x+1) * scale b := by rw [Int.mul_add, Int.add_mul, Int.one_mul]; omega
      _ ≤ (x / d * d + d) * scale b :=
        Int.mul_le_mul_of_nonneg_right (by omega) (Int.le_of_lt hs)
      _ = (x / d * scale b + scale b) * d := by rw [Int.add_mul, Int.add_mul]; ac_rfl

-- IMUL takes the signed high half. The ADD repairs the sign of m,
-- and the arithmetic right shift divides by b, rounding down.
def quotient (x b d : Int) :=
  (x * (magic b d - 2^64) / 2^64 + x) / b + (if x < 0 then 1 else 0)

theorem quotient_eq {b d x : Int} (pos : 0 < b) (lo : b < d) (hi : d < 2*b)
    (bound : -(2^63) ≤ x ∧ x < 2^63) : quotient x b d = x.tdiv d := by
  have hs : 0 < scale b := by unfold scale; omega
  unfold quotient
  rw [Int.mul_sub, Int.sub_mul_ediv_right _ _ (by decide : (2:Int)^64 ≠ 0),
      Int.sub_add_cancel, Int.ediv_ediv_of_nonneg (by decide : (0:Int) ≤ 2^64)]
  change x * magic b d / scale b + _ = _
  by_cases h : x < 0
  · have hp := bracket pos lo hi (show 0 < -x by omega) (by omega)
    have he : x * magic b d / scale b = -((-x) / d) - 1 := by
      rw [Int.ediv_eq_iff_of_pos hs, Int.sub_mul, Int.one_mul, Int.neg_mul]
      rw [Int.neg_mul] at hp
      omega
    have ht := Int.neg_tdiv x d
    rw [Int.tdiv_eq_ediv, ite_eq_left (by left; omega)] at ht
    rw [he, ite_eq_left h]
    omega
  · rw [ite_eq_right h, Int.add_zero, Int.tdiv_eq_ediv, ite_eq_left (by left; omega), Int.add_zero]
    by_cases z : x = 0
    · simp [z]
    have hp := bracket pos lo hi (show 0 < x by omega) (by omega)
    exact (Int.ediv_eq_iff_of_pos hs).mpr ⟨(Int.le_of_lt hp.1), hp.2⟩

theorem remainder {b d x : Int} (pos : 0 < b) (lo : b < d) (hi : d < 2*b)
    (bound : -(2^63) ≤ x ∧ x < 2^63) :
    x - d * quotient x b d = x.tmod d := by
  rw [quotient_eq pos lo hi bound, Int.tmod_def]

-- Unsigned borrow restores x. A second unsigned comparison selects
-- the candidate only when it is already the signed remainder.
def attempt (x d : Int) :=
  let u := if x < 0 then x + 2^64 else x
  let r := if u < d then u else u - d
  if r < d then r else x.tmod d

theorem attempt_eq {x d : Int} (hd : 0 < d) (small : d < 2^31)
    (bound : -(2^63) ≤ x ∧ x < 2^63) : attempt x d = x.tmod d := by
  unfold attempt
  by_cases h : x < 0
  · simp only [ite_eq_left h]
    split <;> first | omega | split <;> omega
  simp only [ite_eq_right h]
  rw [Int.tmod_def, Int.tdiv_eq_ediv, ite_eq_left (show 0 ≤ x ∨ d ∣ x by left; omega), Int.add_zero]
  by_cases lt : x < d
  · have z : x / d = 0 := (Int.ediv_eq_iff_of_pos hd).mpr (by simp; omega)
    simp [lt, z]
  rw [ite_eq_right lt]
  split
  · have one : x / d = 1 := (Int.ediv_eq_iff_of_pos hd).mpr (by simp; omega)
    simp [one]
  · rfl

-- The corrected high half fits before the arithmetic shift.
theorem corrected {m x : Int} (hm : 2^63 ≤ m ∧ m < 2^64)
    (bound : -(2^63) ≤ x ∧ x < 2^63) :
    let high := x * (m - 2^64) / 2^64 + x
    (-(2^63)) ≤ high ∧ high < 2^63 := by
  dsimp only
  rw [Int.mul_sub, Int.sub_mul_ediv_right _ _ (by decide : (2:Int)^64 ≠ 0),
      Int.sub_add_cancel]
  rw [Int.le_ediv_iff_mul_le (by decide : (0:Int) < 2^64),
      Int.ediv_lt_iff_lt_mul (by decide : (0:Int) < 2^64)]
  have low := Int.mul_le_mul_of_nonneg_right bound.1 (show 0 ≤ m by omega)
  have high := Int.mul_lt_mul_of_pos_right bound.2 (show 0 < m by omega)
  omega

theorem product {x d : Int} (hd : 0 < d)
    (bound : -(2^63) ≤ x ∧ x < 2^63) :
    -(2^63) ≤ d * x.tdiv d ∧ d * x.tdiv d < 2^63 := by
  have part : ∀ a : Int, 0 ≤ a → 0 ≤ d * a.tdiv d ∧ d * a.tdiv d ≤ a := by
    intro a ha
    have h := Int.tdiv_mul_le a (show d ≠ 0 by omega)
    rw [ite_eq_left ha, Int.mul_comm] at h
    exact ⟨Int.mul_nonneg (by omega) (Int.tdiv_nonneg ha (by omega)), by simpa using h⟩
  by_cases h : 0 ≤ x
  · have := part x h
    omega
  have := part (-x) (by omega)
  rw [Int.neg_tdiv, Int.mul_neg] at this
  omega

-- Equality with zero only needs the low k bits, even for negative
-- dividends or divisors. TEST reads the low 32 bits of the dividend.
theorem zeroMask (x d : Int) (k : Nat) (small : k ≤ 31)
    (power : d = 2^k ∨ d = -(2^k)) :
    x.tmod d = 0 ↔ ((x % 2^32).toNat &&& (2^k-1)) = 0 := by
  have divides : (2:Int)^k ∣ 2^32 := by
    refine ⟨2^(32-k), ?_⟩
    rw [← Int.pow_add, show k + (32-k) = 32 by omega]
  have masked : ((x % 2^32).toNat % 2^k : Nat) = 0 ↔ x % 2^k = 0 := by
    rw [← Int.ofNat_inj, Int.natCast_emod,
        Int.toNat_of_nonneg (Int.emod_nonneg x (by decide : (2:Int)^32 ≠ 0)),
        Int.natCast_pow]
    exact (congrArg (· = (0:Int)) (Int.emod_emod_of_dvd x divides)).to_iff
  rw [Nat.and_two_pow_sub_one_eq_mod, masked, ← Int.dvd_iff_tmod_eq_zero,
      ← Int.dvd_iff_emod_eq_zero]
  rcases power with rfl | rfl
  · rfl
  · exact Int.neg_dvd

/- After a successful first read at j the index is small and nonnegative.
   Negative wrap and positive overflow of j - i cannot give an admissible
   unsigned index. The right table may have an unrelated capacity. -/
theorem difference_guard {j i cap : Int} (left : 0 ≤ j ∧ j < 2^29)
    (step : -(2^63) ≤ i ∧ i < 2^63) (right : 0 ≤ cap ∧ cap ≤ 2^29) :
    (j - i) % 2^64 < cap ↔
      (-(2^63) ≤ j - i ∧ j - i < 2^63 ∧ 0 ≤ j - i ∧ j - i < cap) := by
  by_cases neg : j - i < 0
  · have h := Int.emod_add_mul_ediv (j - i) (2^64)
    have m := Int.emod_nonneg (j - i) (by decide : (2:Int)^64 ≠ 0)
    have b := Int.emod_lt_of_pos (j - i) (by decide : (0:Int) < 2^64)
    omega
  · rw [Int.emod_eq_of_lt (by omega) (by omega)]
    omega

theorem difference_value {j i cap : Int} (left : 0 ≤ j ∧ j < 2^29)
    (step : -(2^63) ≤ i ∧ i < 2^63) (right : 0 ≤ cap ∧ cap ≤ 2^29)
    (passed : (j - i) % 2^64 < cap) : (j - i) % 2^64 = j - i := by
  have h := (difference_guard left step right).mp passed
  exact Int.emod_eq_of_lt h.2.2.1 (by omega)

/-- Compose the index guard, second load, checked sum and correction. -/
def checkedSum (a b : Int) (finish : Int → Int) : Option Int :=
  if -(2^63) ≤ a + b ∧ a + b < 2^63 then some (finish (a + b)) else none

theorem indexed_remainder {j i cap d : Int} (left : 0 ≤ j ∧ j < 2^29)
    (step : -(2^63) ≤ i ∧ i < 2^63) (right : 0 ≤ cap ∧ cap ≤ 2^29)
    (hd : 0 < d) (small : d < 2^31) (a : Int) (table : Int → Int) :
    (if (j - i) % 2^64 < cap then
       checkedSum a (table ((j - i) % 2^64)) (fun x => attempt x d)
     else none) =
    (if -(2^63) ≤ j - i ∧ j - i < 2^63 ∧ 0 ≤ j - i ∧ j - i < cap then
       checkedSum a (table (j - i)) (fun x => x.tmod d)
     else none) := by
  simp only [← difference_guard left step right]
  split
  · rename_i h
    rw [difference_value left step right h]
    unfold checkedSum
    split
    · rename_i inRange
      exact congrArg some (attempt_eq hd small inRange)
    · rfl
  · rfl

end LiteralRemainder
