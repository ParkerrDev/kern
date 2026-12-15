import Init

namespace Progression

/- Count forward from a, adding each term exactly once. The last included
   index is a + n - 1 when n is positive. -/
def series (a : Nat) : Nat → Nat
  | 0 => 0
  | n+1 => series a n + (a+n)

theorem twice (a n : Nat) : 2 * series a n + n = (a+a+n)*n := by
  induction n with
  | zero => simp [series]
  | succ n ih =>
    rw [series, Nat.mul_add, Nat.mul_add (a+a+(n+1)), Nat.mul_one,
        ← Nat.add_assoc (a+a) n 1, Nat.add_mul, Nat.one_mul]
    omega

theorem formula (a b : Nat) (h : a < b) :
    (a+b-1)*(b-a)/2 = series a (b-a) := by
  have t := twice a (b-a)
  have e : a+a+(b-a) = (a+b-1)+1 := by omega
  rw [e, Nat.add_mul, Nat.one_mul] at t
  omega

theorem productFits (a b : Nat) (h : a < b) (lim : b < 2^31) :
    (a+b-1)*(b-a) < 2^63 := by
  have hi : a+b-1 ≤ 2^32-1 := by omega
  have lo : b-a ≤ 2^31-1 := by omega
  have := Nat.mul_le_mul hi lo
  omega

theorem termFits (i b m : Nat) (hi : i < b) (lim : b < 2^31) (small : m < 2^31) :
    i*m < 2^63 ∧ i+1 < 2^63 := by
  have := Nat.mul_le_mul (show i ≤ 2^31 by omega) (show m ≤ 2^31 by omega)
  omega

theorem partialSum (a k n m : Nat) (h : k ≤ n) : series a k * m ≤ series a n * m := by
  apply Nat.mul_le_mul_right
  induction h with
  | refl => exact Nat.le_refl _
  | step _ ih => rw [series]; omega

theorem accumulator (a k n m : Nat) (h : k ≤ n) (s : Int) (safe : -(2^63) ≤ s)
    (ok : s + ↑(series a n * m) < 2^63) :
    -(2^63) ≤ s + ↑(series a k * m) ∧ s + ↑(series a k * m) < 2^63 := by
  have := partialSum a k n m h
  omega

end Progression
