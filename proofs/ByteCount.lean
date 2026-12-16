import Init

namespace ByteCount

-- A byte equality comparison yields all ones or all zeros. Wrapping
-- addition by one inverts the predicate. Masking by one preserves it.
def mask (p : Bool) : Nat := if p then 255 else 0

theorem invert (p : Bool) : (mask p + 1) % 256 = (!p).toNat := by cases p <;> rfl
theorem keep (p : Bool) : mask p &&& 1 = p.toNat := by cases p <;> rfl

-- Natural subtraction models unsigned saturation on byte inputs.
theorem saturated (x y : Nat) :
    (y - x ≠ 0 ↔ x < y) ∧ (y - x = 0 ↔ x ≥ y) ∧
    (x - y ≠ 0 ↔ x > y) ∧ (x - y = 0 ↔ x ≤ y) := by omega

-- After all complete groups, a final load ending at the exclusive
-- limit is inside the span. Exactly the uncounted suffix is enabled.
theorem tail (start stop lane : Nat) (enough : start + 16 ≤ stop) (k : lane < 16) :
    start ≤ stop - 16 + lane ∧ stop - 16 + lane < stop ∧
    ((15 - lane < (stop - start) % 16) ↔
      start + 16 * ((stop - start) / 16) ≤ stop - 16 + lane) := by omega

theorem cover (start stop i : Nat) (hi : i < stop)
    (left : start + 16 * ((stop - start) / 16) ≤ i) (enough : start + 16 ≤ stop) :
    ∃ k : Nat, k < 16 ∧ i = stop - 16 + k ∧ 15 - k < (stop - start) % 16 := by
  exact ⟨i - (stop - 16), by omega, by omega, by omega⟩

-- Each byte contributes zero or one. Both partial sums and the final
-- sum fit an unsigned lane. A successful signed add certifies every
-- earlier scalar update. On overflow control returns to the scalar loop.
theorem monotone (v : Int) (part total n : Nat) (h : part ≤ total)
    (count : total ≤ n) (capacity : n ≤ 2^29) (low : -(2^63) ≤ v)
    (ok : v + total < 2^63) :
    part < 2^64 ∧ -(2^63) ≤ v + part ∧ v + part < 2^63 := by omega

end ByteCount
