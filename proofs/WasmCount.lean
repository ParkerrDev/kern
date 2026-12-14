import Std

/- Arithmetic obligations for the countbyte templates in tools/wasm_ops.py.
   The compiler and engines still have to preserve the loads, comparison
   masks, lane order and the connection between loops and slice bounds. -/
namespace WasmCount

/- One byte in the scalar word. The masked add cannot carry into its
    neighbor. The high bit of the result marks a nonzero XOR byte. -/
theorem marker (x : BitVec 8) :
    ((x &&& 127) + 127 ||| x) &&& 128 = (if x = 0 then 0 else 128) := by
  bv_decide

theorem noCarry (x : BitVec 8) :
    (x &&& 127).toNat + 127 < 256 := by
  have : x &&& 127 ≤ (127 : BitVec 8) := by bv_decide
  have bound : (x &&& 127).toNat ≤ 127 := this
  omega

/- Round the remaining bytes down to 128-byte iterations. -/
def chunk (left : Nat) := if left ≥ 3968 then 3968 else left / 128 * 128

theorem bounds (left : Nat) (large : 256 ≤ left) :
    0 < chunk left ∧ chunk left ≤ left ∧ chunk left % 128 = 0 ∧
    chunk left / 16 ≤ 248 := by
  unfold chunk
  split <;> omega

/- The bulk loop runs at least once after its entry test. The prefix
   may consume up to 15 bytes only when the original input has 512. -/
theorem bulkEntry (n leading : Nat) (entered : 256 ≤ n)
    (aligned : leading = 0 ∨ (512 ≤ n ∧ leading ≤ 15)) :
    256 ≤ n - leading := by
  omega

/- The short path counts four adjacent vectors in a single iteration. -/
theorem fourVectors (start left group : Nat) (enough : 64 ≤ left)
    (index : group < 4) :
    start + 16 * group + 16 ≤ start + left ∧
    start + 64 + (left - 64) = start + left ∧ left - 64 < left := by
  omega

/- An equal byte adds 255. Four independent lane totals are combined
    modulo 256 and negated before unsigned widening. -/
def lane (n : Nat) := (255 * n) % 256

theorem exactLane (a b c d vectors : Nat)
    (matchesBound : a + b + c + d ≤ vectors) (limit : vectors ≤ 248) :
    (256 - (((lane a + lane b) % 256 + (lane c + lane d) % 256) % 256)) % 256 =
      a + b + c + d := by
  unfold lane
  omega

theorem laneWidths (x y z w : Nat)
    (hx : x ≤ 248) (hy : y ≤ 248) (hz : z ≤ 248) (hw : w ≤ 248) :
    x + y < 2^16 ∧ z + w < 2^16 ∧ x + y + (z + w) < 2^32 := by
  omega

theorem totalFits (hits consumed added size : Nat)
    (prior : hits ≤ consumed) (current : added ≤ size)
    (capacity : consumed + size ≤ 512 * 1024 * 1024) :
    (hits + added) % 2^32 = hits + added := by
  apply Nat.mod_eq_of_lt
  omega

/- Prefix and suffix groups in count_blocks. The helpers use byte addresses
   in the 512 MiB storage prefix, so no valid endpoint wraps a u32. -/
theorem alignedStart (start : BitVec 32) :
    let leading := (-start) &&& 15
    leading ≤ 15 ∧ ((start + leading) &&& 15) = 0 := by
  bv_decide

theorem prefixBound (start n leading : Nat) (big : n ≥ 512)
    (shortPrefix : leading ≤ 15) (fits : start + n ≤ 512 * 1024 * 1024) :
    start + 16 ≤ start + n ∧
    start + leading + (n - leading) = start + n ∧ start + n < 2^32 := by
  omega

theorem prefixBit (bits leading lane : BitVec 32)
    (hp : leading ≤ 15) (hl : lane ≤ 15) :
    let selected := bits &&& (((1 : BitVec 32) <<< leading) - 1)
    (selected &&& ((1 : BitVec 32) <<< lane)) = (if lane < leading then bits &&& ((1 : BitVec 32) <<< lane) else 0) := by
  bv_decide

/- The final 16 bytes overlap a group whose contribution is already in
   the count. Only lanes at or after the cursor may contribute again. -/
theorem suffixBound (start n cursor rest : Nat)
    (full : 16 ≤ n) (invariant : cursor + rest = start + n)
    (shortRest : rest < 16) :
    start ≤ cursor + rest - 16 ∧
    (cursor + rest - 16) + 16 = start + n ∧
    (cursor + rest - 16) + (16 - rest) = cursor := by
  omega

theorem suffixBit (bits rest lane : BitVec 32)
    (mask : bits < 65536) (hr : 0 < rest ∧ rest < 16) (hl : lane < 16) :
    let shift := 16 - rest
    let selected := bits >>> shift
    ((selected >>> lane) &&& 1) =
      (if lane < rest then (bits >>> (shift + lane)) &&& 1 else 0) := by
  bv_decide

end WasmCount
