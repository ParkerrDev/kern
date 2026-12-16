import Init

namespace Gzip

/-- A pair can begin partway through the first of seven buffered bytes. -/
theorem lookahead (shift lit extra dist low : Nat)
    (hs : shift < 8) (hl : lit ≤ 15) (he : extra ≤ 5)
    (hd : dist ≤ 15) (hb : low ≤ 13) :
    shift + lit + extra + dist + low ≤ 7 * 8 := by omega

/-- gEntry stores the base, mask, total bits and prefix width in
    disjoint fields. A valid match cannot be a literal or a reserved code. -/
def pack (base mask extra width : Nat) :=
  base * 4194304 + mask * 512 + (width + extra) * 16 + width

theorem fields (base mask extra width : Nat) (b : 1 ≤ base) (hi : base ≤ 24577)
    (m : mask < 8192) (e : extra ≤ 13) (h : width ≤ 15) :
    let entry := pack base mask extra width
    8192 < entry ∧ entry < 2^37 ∧ entry / 4194304 = base ∧
    entry / 512 % 8192 = mask ∧ entry / 16 % 32 = width + extra ∧ entry % 16 = width := by
  let n := pack base mask extra width
  have middle : n / 512 = base * 8192 + mask := by unfold n pack; omega
  have total : n / 16 = (base * 8192 + mask) * 32 + (width + extra) := by
    unfold n pack
    omega
  refine ⟨by unfold pack; omega, by unfold pack; omega, by unfold pack; omega, ?_, ?_, ?_⟩
  · rw [middle, Nat.mul_add_mod_self_right, Nat.mod_eq_of_lt m]
  · rw [total, Nat.mul_add_mod_self_right, Nat.mod_eq_of_lt (show width + extra < 32 by omega)]
  · unfold pack
    omega

/-- After the optional literal, the same word still holds either a
    complete match or one unrestricted code and three short literals. -/
theorem word (shift first lit extra dist low : Nat) (s : shift < 8)
    (f : first ≤ 9) (l : lit ≤ 15) (e : extra ≤ 5)
    (d : dist ≤ 15) (b : low ≤ 13) :
    shift + 57 ≤ 64 ∧ first + lit + extra + dist + low ≤ 57 ∧
    first + lit + 3 * 9 ≤ 57 := by
  exact ⟨by omega, by omega, by omega⟩

/-- One leading byte can bring the cursor to the flush threshold.
    The match may then use the new byte or any earlier legal distance. -/
theorem burst (pos lead width d : Nat) (p : pos < 131072) (l : lead ≤ 1)
    (w : width ≤ 258) (ready : d ≤ pos + lead) (positive : 0 < d) :
    pos + lead + width ≤ 131330 ∧ pos + 5 ≤ 131330 ∧
    pos + lead - d < pos + lead ∧
    (width ≤ d → pos + lead - d + width ≤ pos + lead) := by
  exact ⟨by omega, by omega, by omega, by omega⟩

theorem prefix_slot (slot key : Nat) (h : slot = 0 ∨ slot = 16) (hk : key < 512) :
    slot * 32 ≤ slot * 32 + key ∧ slot * 32 + key < slot * 32 + 512 ∧
    slot * 32 + 512 ≤ 1024 := by
  exact ⟨by omega, by omega, by omega⟩

/-- The copy source stays fixed. Each step reads only the initialized
    prefix, advances the cursor and ends at or before the requested end. -/
theorem extend (source pos stop : Nat) (ready : source < pos) (more : pos < stop) :
    let n := min (stop - pos) (pos - source)
    source + n ≤ pos ∧ pos < pos + n ∧ pos + n ≤ stop ∧
    (pos + n = stop ∨ pos + n - source = 2 * (pos - source)) := by
  dsimp
  exact ⟨by omega, by omega, by omega, by omega⟩

/-- Offsets relative to the fixed source. At a full doubling step, the
    initialized prefix length remains a multiple of the distance. -/
theorem double_period (d n : Nat) (period : d ∣ n) : d ∣ n + n :=
  Nat.dvd_add period period

theorem repeat_chunk (byte : Nat → UInt8) (d n take : Nat)
    (period : d ∣ n) (fits : take ≤ n)
    (history : ∀ i, i < n → byte i = byte (i % d))
    (copy : ∀ j, j < take → byte (n+j) = byte j) :
    ∀ i, i < n + take → byte i = byte (i % d) := by
  intro i inside
  by_cases h : i < n
  · exact history i h
  · obtain ⟨j, rfl⟩ := Nat.exists_eq_add_of_le (Nat.le_of_not_gt h)
    have hj : j < take := by omega
    have residue : (n+j) % d = j % d := by
      rw [Nat.add_mod, Nat.mod_eq_zero_of_dvd period, Nat.zero_add, Nat.mod_mod]
    exact (copy j hj).trans ((history j (by omega)).trans (congrArg byte residue.symm))

/-- Compaction keeps every legal reference and never copies into itself. -/
theorem retain (pos d : Nat) (flush : 131072 ≤ pos) (lo : 0 < d) (hi : d ≤ 32768) :
    32768 ≤ pos - 32768 ∧ 32768 - d < 32768 ∧
    pos - 32768 + (32768 - d) = pos - d := by
  exact ⟨by omega, by omega, by omega⟩

theorem size_step (total start pos : Nat) (ordered : start ≤ pos) :
    (total % 4294967296 + pos - start) % 4294967296 =
    (total + (pos - start)) % 4294967296 := by
  rw [Nat.add_sub_assoc ordered, Nat.mod_add_mod]

/-- The stored-block check assumes a complete payload and valid wrapper. -/
def stored (len complement : Nat) (payload : List UInt8) : Nat × List UInt8 :=
  if len + complement = 65535 ∧ len = payload.length then (0, payload) else (2, [])

theorem stored_ok (payload : List UInt8) (bound : payload.length ≤ 65535) :
    stored payload.length (65535 - payload.length) payload = (0, payload) := by
  unfold stored
  exact ite_eq_left ⟨by omega, rfl⟩

end Gzip
