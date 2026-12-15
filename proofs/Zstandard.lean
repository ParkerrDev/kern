import Init

namespace Zstandard

/-- The first d bytes are the initialized history. Each subsequent
    byte copies the byte d positions earlier, including during overlap. -/
theorem forward_copy (byte : Nat → UInt8) (d n : Nat) (positive : 0 < d)
    (copy : ∀ i, i < n → byte (i+d) = byte i)
    (i : Nat) (inside : i < n+d) : byte i = byte (i % d) := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    by_cases h : i < d
    · rw [Nat.mod_eq_of_lt h]
    · have step := copy (i-d) (by omega)
      rw [Nat.sub_add_cancel (by omega : d ≤ i)] at step
      rw [Nat.mod_eq_sub_mod (by omega : d ≤ i), step]
      exact ih (i-d) (by omega) (by omega)

/-- A full word can be copied forward when its last source byte
    precedes the first destination byte. -/
theorem word_source (pos distance n stop : Nat) (prior : distance ≤ pos)
    (far : 8 ≤ distance) (fits : pos+n ≤ stop) (remaining : 8 ≤ n) :
    pos - distance + 8 ≤ pos ∧ pos + 8 ≤ stop ∧
    pos + 8 - distance = pos - distance + 8 := by
  exact ⟨by omega, by omega, by omega⟩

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

/-- The first three lanes have equal strides. The shared four-lane
    loop leaves at most three symbols in each of the first three. -/
theorem lane_layout (n : Nat) (enough : 6 ≤ n) :
    let stride := (n+3)/4
    let last := n - 3*stride
    3*stride + last = n ∧ last ≤ stride ∧ stride - last ≤ 3 := by
  dsimp
  exact ⟨by omega, by omega, by omega⟩

/-- Prefix lookup may read padding but its four-byte field stays
    inside the source. The next bit cursor cannot wrap. -/
theorem prefix_read (cap floor cursor depth width : Nat)
    (guard : depth ≤ floor) (order : floor ≤ cursor)
    (upper : cursor/8 + 4 ≤ cap) (valid : width ≤ depth) :
    (cursor-depth)/8 + 4 ≤ cap ∧ width ≤ cursor := by
  exact ⟨by omega, by omega⟩

/-- A decoded state cannot reach outside the eight-byte row array. -/
theorem state_address (i : Nat)
    (ok : i < 512 ∨ (512 ≤ i ∧ i < 768) ∨ (1024 ≤ i ∧ i < 1536)) :
    64 ≤ 64 + 8*i ∧ 64 + 8*i + 8 ≤ 12352 := by
  exact ⟨by omega, by omega⟩

/-- Every stripe reads exactly four complete eight-byte words. -/
theorem stripe_bounds (start n cap j k : Nat) (fits : start + n ≤ cap)
    (stripe : j < n/32) (lane : k < 4) :
    start + 32*j + 8*k + 8 ≤ cap := by
  omega

end Zstandard
