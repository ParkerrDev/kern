import Init

/- Integer operations in examples/streams. The input counts are
   little-endian unsigned words. Assume read, load32 and the host
   honor their contracts. The plot proof covers indices and progress,
   leaving the floating-point iteration to the pixel comparison. -/
namespace StreamArithmetic

/- Both readers reserve one extra byte so the last read can distinguish
   exact length from extra data, including on the next block. -/
theorem readStep (width used got : Nat) (ok : used ≤ width)
    (shortRead : got ≤ width + 1 - used) :
    used + got ≤ width + 1 ∧
    (width < used + got ↔ used + got = width + 1) ∧
    (0 < got → width + 1 - (used + got) < width + 1 - used) := by omega

def total : Nat → Nat
  | 0 => 0
  | i+1 => total i + i * 2

theorem closed (n : Nat) : total n = n * (n-1) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    rw [total, ih, Nat.add_sub_cancel, Nat.succ_mul]
    cases n with
    | zero => rfl
    | succ n =>
      rw [Nat.succ_sub_one, Nat.mul_succ (n+1) n]
      omega

theorem step (i steps : Nat) (more : i < steps) (cap : steps ≤ 10000000) :
    i * 2 < 2^63 ∧ total i + i * 2 < 2^63 ∧ i+1 ≤ steps ∧
    steps - (i+1) < steps - i := by
  have bound := Nat.mul_le_mul (show i+1 ≤ 10000000 by omega) (show i ≤ 10000000 by omega)
  have next : total i + i * 2 = (i+1)*i := by
    rw [← total, closed, Nat.succ_sub_one]
  omega

theorem defaultSum : total 10000000 = 99999990000000 := by
  rw [closed]

theorem palette (i : Nat) (more : i < 32) :
    i / 4 < 8 ∧ 8 < (9 : Nat) ∧ 32 - (i+1) < 32 - i := by omega

theorem row (w h r c : Nat) (width : w < 16385) (height : h < 16385)
    (x : c < w) (y : r < h) :
    c < 16385 ∧ c ≠ w ∧ w + 1 ≤ 16385 ∧
    w - (c+1) < w - c ∧ h - (r+1) < h - r ∧ (w+1)*h < 2^63 := by
  have := Nat.mul_le_mul (show w+1 ≤ 16385 by omega) (show h ≤ 16384 by omega)
  omega

end StreamArithmetic
