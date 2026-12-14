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

end Kern.BridgeCRC
