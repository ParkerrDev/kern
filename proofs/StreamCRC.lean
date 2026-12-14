import BridgeCRC

namespace Kern.BridgeCRC

/- The portable instructions introduce an entire byte with XOR, then
   shift eight times. A shifted operand carries all the unconsumed bits. -/
private theorem distribute (x y : State) :
    (x ^^^ y) >>> 1 = (x >>> 1) ^^^ (y >>> 1) := by
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  simp only [BitVec.getLsbD_ushiftRight, BitVec.getLsbD_xor]

private theorem feed (s x : State) :
    step (s ^^^ x) 0 = step s (x.toNat % 2) ^^^ (x >>> 1) := by
  have p : (s ^^^ x).toNat % 2 = 1 ↔ (s.toNat + x.toNat % 2) % 2 = 1 := by
    rw [BitVec.toNat_xor, Nat.xor_mod_two_pow (n := 1)]
    rcases (by omega : s.toNat % 2 = 0 ∨ s.toNat % 2 = 1) with a | a <;>
      rcases (by omega : x.toNat % 2 = 0 ∨ x.toNat % 2 = 1) with b | b <;>
      simp only [show 2^1 = (2 : Nat) by rfl, a, b, Nat.zero_xor, Nat.xor_zero, Nat.xor_self, true_iff] <;>
      omega
  simp only [step, Nat.add_zero, p, distribute, BitVec.xor_assoc]
  rw [BitVec.xor_comm (x >>> 1)]

theorem inject_input (n : Nat) (s : State) (x : Nat) (fits : x < 2^n) (small : x < 2^32) :
    bits n s x = bits n (s ^^^ BitVec.ofNat 32 x) 0 := by
  induction n generalizing s x with
  | zero =>
    have eq : x = 0 := by omega
    simp [bits, eq]
  | succ n ih =>
    have limit : x / 2 < 2^n := (Nat.div_lt_iff_lt_mul (by decide)).mpr (by rwa [← Nat.pow_succ])
    have shifted : BitVec.ofNat 32 x >>> 1 = BitVec.ofNat 32 (x / 2) := by
      apply BitVec.eq_of_toNat_eq
      simp only [BitVec.toNat_ushiftRight, BitVec.toNat_ofNat, Nat.shiftRight_eq_div_pow]
      omega
    rw [bits, bits, feed, BitVec.toNat_ofNat, Nat.mod_eq_of_lt small, shifted]
    exact ih _ _ limit (by omega)

def portableStep (s : State) : State :=
  (s >>> 1) ^^^ ((-(s &&& 1)) &&& 0x82f63b78)

theorem mask_step (s : State) : portableStep s = step s 0 := by
  have low : (s &&& 1).toNat = s.toNat % 2 := by
    rw [BitVec.toNat_and, show (1 : State).toNat = 1 by rfl, Nat.and_one_is_mod]
  unfold portableStep step
  by_cases bit : s.toNat % 2 = 1
  · have one : s &&& 1 = 1 := BitVec.eq_of_toNat_eq (by rw [low, bit]; rfl)
    rw [one, Nat.add_zero, ite_eq_left bit]
    rfl
  · have zero : s &&& 1 = 0 := BitVec.eq_of_toNat_eq (by rw [low]; simp; omega)
    rw [zero, Nat.add_zero, ite_eq_right bit]
    rfl

def shifts : Nat → State → State
  | 0, s => s
  | n+1, s => shifts n (portableStep s)

theorem shifts_zero (n : Nat) (s : State) : shifts n s = bits n s 0 := by
  induction n generalizing s with
  | zero => rfl
  | succ n ih => rw [shifts, mask_step, ih, bits]

theorem portable_byte (s : State) (x : Nat) (byte : x < 256) :
    shifts 8 (s ^^^ BitVec.ofNat 32 x) = bits 8 s x := by
  rw [shifts_zero, ← inject_input 8 s x byte (by omega)]

def portable : Nat → State → Nat → State
  | 0, s, _ => s
  | n+1, s, x =>
    portable n (shifts 8 (s ^^^ BitVec.ofNat 32 (x % 256))) (x / 256)

theorem portable_crc (bytes : Nat) (s : State) (x : Nat) :
    portable bytes s x = loads 8 bytes s x := by
  induction bytes generalizing s x with
  | zero => rfl
  | succ n ih =>
    rw [portable, ih, portable_byte _ _ (Nat.mod_lt x (by decide)), loads]

theorem portable_decision (bytes image : Nat) :
    accepts bytes image ↔
      ~~~(portable bytes 0xffffffff image) = BitVec.ofNat 32 (image / 2^(8*bytes)) := by
  rw [accepts, same_crc, portable_crc]

/- A valid complete image (payload followed by its little-endian checksum)
   always ends in the same state, even when the payload itself changes. -/
theorem residue (bytes image : Nat) (ok : accepts bytes image) :
    bits (8*bytes + 32) 0xffffffff image = bits 32 0xffffffff 0 := by
  rw [accepts, same_crc, loads_bits] at ok
  rw [split_bits, ← low_bits 32]
  have bound := Nat.mod_lt (image / 2^(8*bytes)) (Nat.two_pow_pos 32)
  rw [inject_input 32 _ _ bound bound]
  have reduce (x : Nat) : BitVec.ofNat 32 (x % 2^32) = BitVec.ofNat 32 x := by
    apply BitVec.eq_of_toNat_eq
    simp
  rw [reduce, ← ok, ← BitVec.xor_allOnes, ← BitVec.xor_assoc, BitVec.xor_self]
  rfl

private theorem cut (k n lo hi : Nat) (s : State) (small : lo < 2^k) :
    bits (k+n) s (lo + 2^k*hi) = bits n (bits k s lo) hi := by
  rw [split_bits, Nat.add_mul_div_left _ _ (Nat.two_pow_pos _),
      Nat.div_eq_of_lt small, Nat.zero_add]
  rw [← low_bits k s (lo + 2^k*hi), Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt small]

/- Two different windows of at most 32 bits cannot both validate if every
   bit outside the window is fixed. The window can cross the checksum word. -/
theorem burst_detected (bytes k w lo hi a b : Nat) (start : lo < 2^k)
    (width : w ≤ 32) (fits : k+w ≤ 8*bytes+32) (ha : a < 2^w) (hb : b < 2^w)
    (change : a ≠ b) :
    ¬ (accepts bytes (lo + 2^k * (a + 2^w*hi)) ∧
       accepts bytes (lo + 2^k * (b + 2^w*hi))) := by
  rintro ⟨left, right⟩
  let tail := 8*bytes + 32 - (k+w)
  have span : 8*bytes + 32 = k + (w + tail) := by omega
  have same := (residue _ _ left).trans (residue _ _ right).symm
  rw [span, cut _ _ _ _ _ start, cut _ _ _ _ _ start, cut _ _ _ _ _ ha, cut _ _ _ _ _ hb] at same
  have middle := suffix_injective tail hi same
  have limit := Nat.pow_le_pow_right (by decide : 0 < 2) width
  have aa := Nat.lt_of_lt_of_le ha limit
  have bb := Nat.lt_of_lt_of_le hb limit
  rw [inject_input w _ a ha aa, inject_input w _ b hb bb] at middle
  have clash := congrArg BitVec.toNat (BitVec.xor_right_inj _ |>.mp (suffix_injective w 0 middle))
  rw [BitVec.toNat_ofNat, BitVec.toNat_ofNat, Nat.mod_eq_of_lt aa, Nat.mod_eq_of_lt bb] at clash
  exact change clash

end Kern.BridgeCRC

#print axioms Kern.BridgeCRC.cursor
#print axioms Kern.BridgeCRC.same_crc
#print axioms Kern.BridgeCRC.same_decision
#print axioms Kern.BridgeCRC.single_bit_detected
#print axioms Kern.BridgeCRC.checksum_changed
#print axioms Kern.BridgeCRC.inject_input
#print axioms Kern.BridgeCRC.mask_step
#print axioms Kern.BridgeCRC.shifts_zero
#print axioms Kern.BridgeCRC.portable_byte
#print axioms Kern.BridgeCRC.portable_crc
#print axioms Kern.BridgeCRC.portable_decision
#print axioms Kern.BridgeCRC.residue
#print axioms Kern.BridgeCRC.burst_detected
