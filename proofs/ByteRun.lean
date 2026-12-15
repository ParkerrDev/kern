import Init

namespace ByteRun

/-- A set bit at i represents a run of k members starting at i.
    The input predicate is false outside the loaded lanes. -/
def Run (member : Nat → Prop) (i k : Nat) : Prop :=
  ∀ j, j < k → member (i+j)

theorem extend (member : Nat → Prop) (i k s : Nat) (overlap : s ≤ k) :
    Run member i (k+s) ↔ Run member i k ∧ Run member (i+s) k := by
  constructor
  · intro h
    constructor
    · intro j hj
      exact h j (by omega)
    · intro j hj
      rw [Nat.add_assoc]
      exact h (s+j) (by omega)
  · rintro ⟨left, right⟩ j hj
    by_cases early : j < k
    · exact left j early
    · have eq : i + j = i + s + (j-s) := by omega
      rw [eq]
      exact right (j-s) (by omega)

/-- The two 16-byte halves and the low three bits address the same
    bit as one table of 256 bits. -/
theorem bitmap (c : Nat) (byte : c < 256) :
    (if c < 128 then 0 else 16) + c / 8 % 16 = c / 8 ∧
    (c / 8) * 8 + c % 8 = c ∧ c / 8 < 32 ∧ c % 8 < 8 := by
  split <;> omega

/-- The final width-1 bytes of a full window remain candidates for
    the next window. No earlier run can be skipped on a miss. -/
theorem skip (member : Nat → Prop) (pos lanes width i : Nat)
    (fits : width ≤ lanes)
    (miss : ∀ j, pos ≤ j → j + width ≤ pos + lanes → ¬Run member j width) :
    pos ≤ i ∧ Run member i width ↔
    pos + (lanes + 1 - width) ≤ i ∧ Run member i width := by
  constructor
  · rintro ⟨le, hit⟩
    have h : ¬ i + width ≤ pos + lanes := fun fits' => miss i le fits' hit
    exact ⟨by omega, hit⟩
  · rintro ⟨le, hit⟩
    exact ⟨by omega, hit⟩

/-- A long requirement may be shortened for filtering only. -/
theorem shorten (member : Nat → Prop) (i small large : Nat) (fits : small ≤ large)
    (hit : Run member i large) : Run member i small :=
  fun j hj => hit j (Nat.lt_of_lt_of_le hj fits)

/-- A run over a mask that clears LF stays in one record. -/
theorem delimiter (data : Nat → UInt8) (mask : UInt8 → Prop) (excluded : ¬mask 10)
    (i width j : Nat) (inside : i ≤ j ∧ j < i + width)
    (hit : Run (fun k => mask (data k)) i width) : data j ≠ 10 := by
  intro eq
  have h := hit (j-i) (by omega)
  rw [show i + (j-i) = j by omega, eq] at h
  exact excluded h

end ByteRun
