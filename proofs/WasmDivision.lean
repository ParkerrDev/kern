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

end WasmDivision
