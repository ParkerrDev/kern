import Init

namespace WordArguments

-- Abstract signed base and mathematical byte capacity. Every access
-- spans four bytes. The last offset is a nonnegative multiple of four.
theorem contiguous (p n last : Int) (hl : 0 ≤ last) :
    (0 ≤ p ∧ p < (n - 3) - last) ↔
    ∀ k : Int, 0 ≤ k → k ≤ last → 0 ≤ p + k ∧ p + k + 4 ≤ n := by
  constructor
  · intro h k lo hi
    omega
  · intro h
    have := h 0 (by omega) hl
    have := h last hl (by omega)
    omega

-- The original first check excludes negative bases and large positive
-- inputs, so every later signed addition is representable on this path.
theorem offset (p n k : Int) (first : 0 ≤ p ∧ p < n - 3)
    (capacity : n ≤ 2^29) (small : 0 ≤ k ∧ k ≤ 124) :
    0 ≤ p + k ∧ p + k < 2^63 := by omega

-- The effective address after folding the byte offset into disp32.
theorem address (buffer p k : Int) :
    buffer + (p + k) = (buffer + k) + p := by omega

-- Statically short buffers stay on the original path. In all other
-- cases the reduced signed immediate is strictly positive and fits.
theorem immediate (n last : Int) (capacity : n ≤ 2^29)
    (room : last < n - 3) (hl : 0 ≤ last) :
    0 < n - 3 - last ∧ n - 3 - last < 2^31 := by omega

end WordArguments
