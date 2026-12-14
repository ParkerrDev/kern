import Std

/- The bounded reciprocal rule used by w_reciprocal in src/wasm.s.
   Inputs are nonnegative and the divisor is a positive literal.
   The guards below correspond to the two full-width products checked
   before code generation. The conclusion models i64.mul and i64.shr_u
   with a 64-bit word and a shift count reduced modulo 64. -/
namespace WasmDivision

def multiplier (d s : Nat) := 2 ^ s / d + 1
def excess (d s : Nat) := d - 2 ^ s % d

theorem scale {d s : Nat} (positive : 0 < d) :
    multiplier d s * d = 2 ^ s + excess d s := by
  unfold multiplier excess
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm (2 ^ s / d)]
  have := Nat.div_add_mod (2 ^ s) d
  have := Nat.mod_lt (2 ^ s) positive
  omega

theorem quotient {d s hi x : Nat}
    (positive : 0 < d) (shift : s < 64) (bounded : x ≤ hi)
    (rounding : hi * excess d s < 2 ^ s)
    (fits : hi * multiplier d s < 2 ^ 64) :
    (x * multiplier d s % 2 ^ 64) >>> (s % 64) = x / d := by
  have small := Nat.lt_of_le_of_lt (Nat.mul_le_mul_right _ bounded) rounding
  have word := Nat.lt_of_le_of_lt (Nat.mul_le_mul_right _ bounded) fits
  rw [Nat.mod_eq_of_lt word, Nat.mod_eq_of_lt shift, Nat.shiftRight_eq_div_pow]
  apply Nat.div_eq_of_lt_le
  · apply Nat.le_of_mul_le_mul_right _ positive
    calc
      x / d * 2 ^ s * d = x / d * d * 2 ^ s := by ac_rfl
      _ ≤ x * 2 ^ s := Nat.mul_le_mul_right _ (Nat.div_mul_le_self x d)
      _ ≤ x * (2 ^ s + excess d s) := Nat.mul_le_mul_left _ (Nat.le_add_right _ _)
      _ = x * multiplier d s * d := by rw [Nat.mul_assoc, scale positive]
  · apply Nat.lt_of_mul_lt_mul_right (a := d)
    calc
      x * multiplier d s * d = x * 2 ^ s + x * excess d s := by
        rw [Nat.mul_assoc, scale positive, Nat.mul_add]
      _ < x * 2 ^ s + 2 ^ s := Nat.add_lt_add_left small _
      _ = (x + 1) * 2 ^ s := by rw [Nat.add_mul, Nat.one_mul]
      _ ≤ d * (x / d + 1) * 2 ^ s := Nat.mul_le_mul_right _ (Nat.lt_mul_div_succ x positive)
      _ = (x / d + 1) * 2 ^ s * d := by ac_rfl

-- The demo's second squared distance is at most 763² + 848².
example (x : Nat) (h : x ≤ 763^2 + 848^2) :
    (x * 699051 % 2^64) >>> 29 = x / 768 := by
  have proof := quotient (d := 768) (s := 29) (by decide) (by decide) h (by decide) (by decide)
  rw [show multiplier 768 29 = 699051 from by decide, show 29 % 64 = 29 from by decide] at proof
  exact proof

/- Factor out a power of two before the bounded reciprocal. The
   compiler checks the two products using the reduced upper bound. -/
theorem splitQuotient {d s hi x k : Nat}
    (positive : 0 < d) (shift : s < 64) (prefixShift : k < 64) (bounded : x ≤ hi)
    (rounding : (hi >>> k) * excess d s < 2 ^ s)
    (fits : (hi >>> k) * multiplier d s < 2 ^ 64) :
    ((x >>> (k % 64)) * multiplier d s % 2 ^ 64) >>> (s % 64) = x / (2^k * d) := by
  have reduced : x >>> k ≤ hi >>> k := by
    simp only [Nat.shiftRight_eq_div_pow]
    exact Nat.div_le_div_right bounded
  rw [Nat.mod_eq_of_lt prefixShift, quotient positive shift reduced rounding fits,
      Nat.shiftRight_eq_div_pow, Nat.div_div_eq_div_mul]

example (x : Nat) (h : x ≤ 763^2 + 848^2) :
    ((x >>> 8) * 2731 % 2^64) >>> 13 = x / 768 := by
  exact splitQuotient (d := 3) (k := 8) (s := 13)
    (by decide) (by decide) (by decide) h (by decide) (by decide)

/- The cached renderer decodes a candidate d from a multiplier. Check
   the scale identity and both strict bounds again before using it. -/
theorem recover {d s m e : Nat} (scaleEq : m*d = 2^s + e)
    (positive : 0 < e) (small : e < d) :
    multiplier d s = m ∧ excess d s = e := by
  have power := Nat.two_pow_pos s
  have product : (m-1)*d = m*d - d := by rw [Nat.sub_mul, Nat.one_mul]
  have nonzero : m ≠ 0 := by
    intro h
    rw [h, Nat.zero_mul] at scaleEq
    omega
  have div : 2^s / d = m-1 := by
    apply Nat.div_eq_of_lt_le
    · omega
    · rw [Nat.sub_add_cancel (by omega : 1 ≤ m)]
      omega
  have mult : multiplier d s = m := by
    unfold multiplier
    omega
  have exactScale := scale (s := s) (by omega : 0 < d)
  rw [mult] at exactScale
  exact ⟨mult, by omega⟩

def pack (t d b : Nat) := t + (t / d) * (b - d)

theorem carry (x y d b : Nat) (pos : 0 < d) (wide : d ≤ b) :
    (x%d + y%d + (b-d)) / b = (x%d + y%d) / d := by
  have := Nat.mod_lt x pos
  have := Nat.mod_lt y pos
  by_cases h : x%d + y%d < d
  · rw [Nat.div_eq_of_lt h, Nat.div_eq_of_lt (by omega : x%d + y%d + (b-d) < b)]
  · have one : (x%d + y%d) / d = 1 := Nat.div_eq_of_lt_le (by omega) (by omega)
    rw [one]
    exact Nat.div_eq_of_lt_le (by omega) (by omega)

theorem packedSum (x y d b : Nat) (pos : 0 < d) (wide : d ≤ b) :
    (pack x d b + pack y d b + (b-d)) / b = (x+y) / d := by
  have encode (t : Nat) : pack t d b = t%d + (t/d)*b := by
    unfold pack
    rw [Nat.mul_sub]
    have := Nat.div_add_mod t d
    rw [Nat.mul_comm d] at this
    have := Nat.mul_le_mul_left (t/d) wide
    omega
  have raw : x+y = x%d + y%d + (x/d + y/d)*d := by
    rw [Nat.add_mul]
    have hx := Nat.div_add_mod x d
    have hy := Nat.div_add_mod y d
    rw [Nat.mul_comm d] at hx hy
    omega
  rw [encode, encode, show x%d + x/d*b + (y%d + y/d*b) + (b-d) =
      x%d + y%d + (b-d) + (x/d + y/d)*b by
        rw [Nat.add_mul]
        omega,
      raw, Nat.add_mul_div_right _ _ (by omega : 0 < b),
      Nat.add_mul_div_right _ _ pos, carry x y d b pos wide]

/- wr_shift established that each original reciprocal fits a word.
   Before moving a phase, the quotient fits the remaining 32-k bits.
   The separate maskedOffset lemma covers the optional modular offset. -/
theorem cachedQuotient (x y d k : Nat) (pos : 0 < d) (wide : d ≤ 2^k)
    (shift : k < 32) (fits : (x+y)/d < 2^(32-k)) :
    (((pack x d (2^k) % 2^32 + (pack y d (2^k) + (2^k-d)) % 2^32) % 2^32) >>> k)
      = (x+y)/d := by
  have factor : 2^32 = 2^k * 2^(32-k) := by
    rw [← Nat.pow_add, Nat.add_sub_of_le (by omega : k ≤ 32)]
  rw [← Nat.add_mod, ← Nat.add_assoc, Nat.shiftRight_eq_div_pow, factor,
      Nat.mod_mul_right_div_self, packedSum x y d _ pos wide, Nat.mod_eq_of_lt fits]

example (x y : Nat) (h : x+y ≤ 763^2 + 848^2) :
    (((pack x 768 1024 % 2^32 + (pack y 768 1024 + 256) % 2^32) % 2^32) >>> 10)
      = (x+y)/768 := by
  exact cachedQuotient x y 768 10 (by decide) (by decide) (by decide) (by omega)

end WasmDivision
