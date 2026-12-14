import Std

/- A module is a little-endian stream of bits, with a known byte length.
   The final four bytes hold the expected checksum. Assume each hardware
   CRC instruction takes the reflected Castagnoli steps for its operand.
   This proof concerns grouping, byte order, extent and finalization. -/
namespace Kern.BridgeCRC

abbrev State := BitVec 32

def step (s : State) (b : Nat) : State :=
  (s >>> 1) ^^^ if (s.toNat + b) % 2 = 1 then 0x82f63b78 else 0

def bits : Nat → State → Nat → State
  | 0, s, _ => s
  | n+1, s, x => bits n (step s (x % 2)) (x / 2)

theorem split_bits (n m : Nat) (s : State) (x : Nat) :
    bits (n+m) s x = bits m (bits n s x) (x / 2^n) := by
  induction n generalizing s x with
  | zero => simp [bits]
  | succ n ih =>
    rw [Nat.succ_add, bits, ih, bits, Nat.div_div_eq_div_mul, Nat.pow_succ, Nat.mul_comm 2]

theorem low_bits (n : Nat) (s : State) (x : Nat) :
    bits n s (x % 2^n) = bits n s x := by
  induction n generalizing s x with
  | zero => rfl
  | succ n ih =>
    rw [bits, Nat.pow_succ, Nat.mod_mul_left_mod, Nat.mod_mul_left_div_self, ih]
    rfl

/- One iteration loads exactly one little-endian operand. -/
def loads (width : Nat) : Nat → State → Nat → State
  | 0, s, _ => s
  | n+1, s, x =>
    loads width n (bits width s (x % 2^width)) (x / 2^width)

theorem loads_bits (w n : Nat) (s : State) (x : Nat) :
    loads w n s x = bits (w*n) s x := by
  induction n generalizing s x with
  | zero => simp [loads, bits]
  | succ n ih =>
    rw [loads, low_bits, ih, Nat.mul_succ, Nat.add_comm (w*n), split_bits]

def grouped (bytes : Nat) (s : State) (x : Nat) : State :=
  let words := bytes / 8
  let tail := bytes % 8
  loads 8 tail (loads 64 words s x) (x / 2^(64*words))

theorem same_crc (bytes : Nat) (s : State) (x : Nat) :
    grouped bytes s x = loads 8 bytes s x := by
  unfold grouped
  simp only [loads_bits]
  rw [← split_bits]
  congr 1
  omega

def accepts (bytes : Nat) (image : Nat) : Prop :=
  ~~~(grouped bytes 0xffffffff image) = BitVec.ofNat 32 (image / 2^(8*bytes))

theorem same_decision (bytes image : Nat) :
    accepts bytes image ↔
      ~~~(bits (8*bytes) 0xffffffff (image % 2^(8*bytes))) =
        BitVec.ofNat 32 (image / 2^(8*bytes)) := by
  rw [accepts, same_crc, loads_bits, low_bits]

/- The assembly loop checks its end cursor after the first word. -/
theorem cursor (size : Nat) (h : 40 ≤ size) :
    let bytes := size-4
    0 < bytes / 8 ∧ 8 * (bytes / 8) + bytes % 8 = bytes ∧
    (∀ i < bytes / 8, 8*i+8 ≤ bytes) ∧
    (∀ j < bytes % 8, 8*(bytes / 8)+j < bytes) ∧ bytes+4 = size := by
  dsimp
  refine ⟨by omega, by omega, ?_, ?_, by omega⟩ <;> intro i hi <;> omega

/- The reflected polynomial has its top bit set. A shifted state has
   top bit zero, so the two feedback choices have disjoint ranges. -/
private theorem disjoint (x y : State) :
    (x >>> 1) ^^^ 0x82f63b78 ≠ (y >>> 1) ^^^ 0 := by
  intro h
  have top := congrArg (fun a : State => a.getLsbD 31) h
  simp [BitVec.getLsbD_of_ge] at top

theorem step_injective {x y : State} {b : Nat} (h : step x b = step y b) : x = y := by
  unfold step at h
  split at h <;> split at h
  · rw [BitVec.xor_left_inj] at h
    have q := congrArg BitVec.toNat h
    simp [Nat.shiftRight_eq_div_pow] at q
    exact BitVec.eq_of_toNat_eq (by omega)
  · exact False.elim (disjoint x y h)
  · exact False.elim (disjoint y x h.symm)
  · rw [BitVec.xor_left_inj] at h
    have q := congrArg BitVec.toNat h
    simp [Nat.shiftRight_eq_div_pow] at q
    exact BitVec.eq_of_toNat_eq (by omega)

theorem different_bit (s : State) : step s 0 ≠ step s 1 := by
  unfold step
  split <;> split
  · omega
  · exact disjoint s s
  · exact Ne.symm (disjoint s s)
  · omega

theorem suffix_injective (n : Nat) {x y : State} (suffix : Nat)
    (h : bits n x suffix = bits n y suffix) : x = y := by
  induction n generalizing x y suffix with
  | zero => exact h
  | succ n ih =>
    rw [bits, bits] at h
    exact step_injective (ih _ h)

private theorem prefix_bits (k n lo hi : Nat) (s : State) (h : lo < 2^k) :
    bits (k+n) s (lo+2^k*hi) = bits n (bits k s lo) hi := by
  rw [split_bits, Nat.add_mul_div_left _ _ (Nat.pow_pos (by decide)),
      Nat.div_eq_of_lt h, Nat.zero_add]
  rw [← low_bits k s (lo+2^k*hi), Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt h]

/- The streams share the k lower bits and all higher bits, including
   the stored checksum. No restriction on the other module bytes. -/
theorem single_bit_detected (bytes k lo hi : Nat) (valid : k < 8*bytes) (lower : lo < 2^k) :
    ¬ (accepts bytes (lo + 2^k * (2*hi)) ∧ accepts bytes (lo + 2^k * (2*hi+1))) := by
  let n := 8*bytes - k - 1
  have length : 8*bytes = k+(n+1) := by omega
  have drop (a : Nat) : (lo + 2^k*a) / 2^(8*bytes) = (a / 2) / 2^n := by
    rw [length, Nat.pow_add, ← Nat.div_div_eq_div_mul, Nat.add_mul_div_left _ _ (Nat.pow_pos (by decide)),
        Nat.div_eq_of_lt lower, Nat.zero_add, Nat.div_div_eq_div_mul, Nat.pow_succ, Nat.mul_comm 2]
  rintro ⟨zero, one⟩
  unfold accepts at zero one
  rw [drop, show 2*hi/2 = hi by omega] at zero
  rw [drop, show (2*hi+1)/2 = hi by omega] at one
  have clash := BitVec.not_inj.mp (zero.trans one.symm)
  rw [same_crc, same_crc, loads_bits, loads_bits, length,
      prefix_bits _ _ _ _ _ lower, prefix_bits _ _ _ _ _ lower, bits, bits] at clash
  rw [show 2*hi%2=0 by omega, show (2*hi+1)%2=1 by omega,
      show 2*hi/2=hi by omega, show (2*hi+1)/2=hi by omega] at clash
  exact different_bit _ (suffix_injective n hi clash)

theorem checksum_changed (bytes x y : Nat) (payload : x % 2^(8*bytes) = y % 2^(8*bytes))
    (check : BitVec.ofNat 32 (x / 2^(8*bytes)) ≠ BitVec.ofNat 32 (y / 2^(8*bytes))) :
    ¬ (accepts bytes x ∧ accepts bytes y) := by
  rw [same_decision, same_decision, payload]
  exact fun h => check (h.1.symm.trans h.2)

end Kern.BridgeCRC
