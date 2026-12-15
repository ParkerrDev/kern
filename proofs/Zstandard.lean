import Init

namespace Zstandard

/-- An overlapping match repeats the preceding distance bytes. For each
    prefix doubling step, the new bytes agree with this periodic stream. -/
theorem repeat_prefix (src out : Nat → UInt8) (distance used chunk : Nat)
    (aligned : distance ∣ used) (fits : chunk ≤ used)
    (prior : ∀ i, i < used → out i = src (i % distance))
    (i : Nat) (inside : i < chunk) :
    out i = src ((used + i) % distance) := by
  rw [prior i (by omega), Nat.add_mod, Nat.mod_eq_zero_of_dvd aligned, Nat.zero_add, Nat.mod_mod]

/-- A further doubling preserves the whole-period prefix. A partial
    copy is allowed only when it completes the match. -/
theorem next_prefix (distance used n : Nat) (aligned : distance ∣ used)
    (positive : 0 < used) (more : used < n) :
    let next := used + min used (n - used)
    used < next ∧ next ≤ n ∧ (next = n ∨ distance ∣ next) := by
  dsimp
  by_cases h : n ≤ used + used
  · exact ⟨by omega, by omega, Or.inl (by omega)⟩
  · rw [Nat.min_eq_left (by omega)]
    exact ⟨by omega, by omega, Or.inr (Nat.dvd_add aligned aligned)⟩

/-- With a distance of at least eight, the first eight-byte load ends
    before the match. The second ends within the now written prefix.
    Together the stores cover every byte in a match of length 8 to 16. -/
theorem short_match (pos distance n : Nat) (prior : distance ≤ pos)
    (far : 8 ≤ distance) (lo : 8 ≤ n) (hi : n ≤ 16) :
    pos - distance + distance = pos ∧ pos - distance + 8 ≤ pos ∧ pos + n - 8 - distance + 8 ≤ pos + 8 ∧
    (∀ i, i < n → i < 8 ∨ n - 8 ≤ i ∧ i < n - 8 + 8) := by
  refine ⟨by omega, by omega, by omega, ?_⟩
  intro i inside
  by_cases first : i < 8
  · exact Or.inl first
  · exact Or.inr ⟨by omega, by omega⟩

/-- A four-byte store starting at a short literal can overwrite only
    positions the following match must write before they become output. -/
theorem short_literal (n m : Nat) (positive : 1 ≤ n) (matchLen : 3 ≤ m)
    (i : Nat) (extra : n ≤ i) (written : i < 4) : n ≤ i ∧ i < n + m := by
  exact ⟨extra, by omega⟩

/-- Compaction retains all legal match sources, the unprocessed
    checksum tail, and enough space for one maximum-sized block. -/
theorem compact (pos window hashed distance : Nat)
    (limit : window ≤ 16777216) (full : 25165824 < pos + 131072 ∨ 2 * window + 131072 < pos)
    (tail : pos ≤ hashed + 31) (legal : distance ≤ window) :
    let shift := pos - window - 32
    shift ≤ hashed ∧ shift ≤ pos - distance ∧
    pos - shift - distance + shift = pos - distance ∧ pos - shift + 131072 ≤ 25165824 := by
  dsimp
  cases full <;> exact ⟨by omega, by omega, by omega, by omega⟩

/-- A pair lookup either fits both codes into twelve bits or
    advances by exactly the first code. Both cases make progress. -/
theorem pair_bits (a b : Nat) (first : 1 ≤ a) (second : 1 ≤ b) (depth : a ≤ 11) :
    let used := if a + b ≤ 12 then a + b else a
    1 ≤ used ∧ used ≤ 12 ∧ (used = a + b ↔ a + b ≤ 12) := by
  dsimp
  split
  · exact ⟨by omega, by omega, by simp_all⟩
  · exact ⟨by omega, by omega, ⟨by omega, by omega⟩⟩

end Zstandard
