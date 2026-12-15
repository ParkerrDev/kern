import Std

/- Arithmetic obligations for the countbyte templates in tools/wasm_ops.py
   and the inline paths in src/wasm_stream.s.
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
def chunk (left : Nat) := if left ≥ 8064 then 8064 else left / 128 * 128

theorem bounds (left : Nat) (large : 128 ≤ left) :
    0 < chunk left ∧ chunk left ≤ left ∧ chunk left % 128 = 0 ∧
    chunk left / 128 ≤ 63 ∧ chunk left / 16 ≤ 504 ∧
    left - chunk left < left := by
  unfold chunk
  split <;> omega

/- The bulk loop runs at least once after its entry test. The prefix
   may consume up to 15 bytes only when the original input has 512. -/
theorem bulkEntry (n leading : Nat) (entered : 256 ≤ n)
    (aligned : leading = 0 ∨ (512 ≤ n ∧ leading ≤ 15)) :
    256 ≤ n - leading := by
  omega

/- Between 128 and 255 bytes, eight full vectors leave at most 127
   bytes. A bulk iteration can now also start with exactly 128 bytes. -/
theorem eightVectors (start left group : Nat)
    (enough : 128 ≤ left) (short : left < 256) (index : group < 8) :
    start + 16 * group + 16 ≤ start + left ∧
    start + 128 + (left - 128) = start + left ∧ left - 128 < 128 := by
  omega

theorem afterFour (left : Nat) (short : left < 128) :
    (if 64 ≤ left then left - 64 else left) < 64 := by
  split <;> omega

/- Bits 5 and 4 select disjoint runs of two vectors and one vector.
   The low four bits count precisely the bytes not yet visited. -/
theorem finalVectors (left : BitVec 32) (short : left < 64) :
    let pair := left &&& 32
    let single := left &&& 16
    let rest := left &&& 15
    (pair = 0 ∨ pair = 32) ∧ (single = 0 ∨ single = 16) ∧
    pair ≤ left ∧ pair + single ≤ left ∧ rest < 16 ∧
    pair + single + rest = left := by
  bv_decide

/- The short path counts four adjacent vectors in a single iteration. -/
theorem fourVectors (start left group : Nat) (enough : 64 ≤ left)
    (index : group < 4) :
    start + 16 * group + 16 ≤ start + left ∧
    start + 64 + (left - 64) = start + left ∧ left - 64 < left := by
  omega

/- Each iteration reads eight vectors. An accumulator receives two of
   them, so each pair receives at most 252 matching lanes per chunk. -/
theorem loadBound (offset iteration lane left : Nat) (valid : 128 ≤ left)
    (inside : iteration < chunk left / 128) (index : lane < 8) :
    offset + iteration * 128 + lane * 16 + 16 ≤ offset + left := by
  have := bounds left valid
  omega

theorem subtractMask (prior : Nat) (fits : prior ≤ 125) :
    (prior + 256 - 255) % 256 = prior + 1 ∧
    (prior + 256 - 0) % 256 = prior := by
  omega

theorem pairBound (a b iterations : Nat)
    (x : a ≤ 2 * iterations) (y : b ≤ 2 * iterations) (limit : iterations ≤ 63) :
    a ≤ 126 ∧ b ≤ 126 ∧ a + b ≤ 252 ∧ (a + b) % 256 = a + b := by
  omega

/- First widen unsigned bytes in pairs, then add the halves as words.
   Every word stays nonnegative even under signed interpretation. -/
theorem laneWidths (x y z w : Nat)
    (hx : x ≤ 252) (hy : y ≤ 252) (hz : z ≤ 252) (hw : w ≤ 252) :
    (x + y) % 2^16 = x + y ∧ (z + w) % 2^16 = z + w ∧
    x + y + (z + w) ≤ 1008 ∧ x + y + (z + w) < 2^15 := by
  omega

theorem signedPair (a b : BitVec 16)
    (x : a.toNat ≤ 1008) (y : b.toNat ≤ 1008) :
    (a.signExtend 32 + b.signExtend 32 : BitVec 32).toNat = a.toNat + b.toNat := by
  have ax : a.signExtend 32 = a.zeroExtend 32 := by
    have bound : a ≤ (1008 : BitVec 16) := x
    bv_decide
  have bx : b.signExtend 32 = b.zeroExtend 32 := by
    have bound : b ≤ (1008 : BitVec 16) := y
    bv_decide
  rw [ax, bx]
  simp [BitVec.toNat_add]
  omega

/- Four disjoint partial counts can stay in 32-bit lanes until the
   final horizontal addition, including the unaligned leading bytes. -/
theorem finalFold (a b c d leading bytes : Nat)
    (count : a + b + c + d + leading ≤ bytes) (size : bytes ≤ 512 * 1024 * 1024) :
    (((a + b) % 2^32 + (c + d) % 2^32) % 2^32 + leading) % 2^32 =
      a + b + c + d + leading := by
  omega

/- Two 64-bit reads give (a,b) and (c,d), low word first. The count
   bound rules out a carry from a+c into b+d. The same size bound
   keeps the second addition below 2^64 before i32.wrap_i64. -/
theorem packedFold (a b c d leading bytes : Nat)
    (count : a + b + c + d + leading ≤ bytes) (size : bytes ≤ 512 * 1024 * 1024) :
    let packed := (a + b * 2^32 + (c + d * 2^32)) % 2^64
    packed / 2^32 = b + d ∧
    (((packed + packed / 2^32) % 2^64) % 2^32 + leading) % 2^32 =
      a + b + c + d + leading := by
  dsimp
  have fit : a + b * 2^32 + (c + d * 2^32) < 2^64 := by omega
  rw [Nat.mod_eq_of_lt fit]
  have high : (a + b * 2^32 + (c + d * 2^32)) / 2^32 = b + d := by
    apply Nat.div_eq_of_lt_le <;> omega
  rw [high]
  have folded : a + b * 2^32 + (c + d * 2^32) + (b + d) < 2^64 := by omega
  rw [Nat.mod_eq_of_lt folded]
  have low : (a + b * 2^32 + (c + d * 2^32) + (b + d)) % 2^32 = a + b + c + d := by
    rw [Nat.mod_eq_sub_div_mul]
    have h : (a + b * 2^32 + (c + d * 2^32) + (b + d)) / 2^32 = b + d := by
      apply Nat.div_eq_of_lt_le <;> omega
    rw [h]
    omega
  rw [low]
  constructor
  · rfl
  · apply Nat.mod_eq_of_lt
    omega

/- The inline template appends five parameters, four i32 locals,
   five vectors, one i32 and a final vector. Every relocated local
   is fresh and keeps its single-byte unsigned LEB encoding. -/
theorem inlineSlots (params locals i j : Nat) (space : params + locals ≤ 112)
    (left : i < 16) (right : j < 16) :
    params + locals ≤ params + locals + i ∧ params + locals + i < 128 ∧
    params + locals + j < 128 ∧ (params + locals + i = params + locals + j ↔ i = j) := by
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

/- The unsigned comparison after subtraction excludes tiny lengths
   by wraparound. It also rejects negative signed inputs. -/
theorem fullDispatch (n : BitVec 64) :
    n - 16 < 240 ↔ 16 ≤ n ∧ n < 256 := by
  bv_decide

theorem otherDispatch (n : BitVec 64) (outside : 240 ≤ n - 16) :
    (n < 256 ↔ n < 16) := by
  bv_decide

/- The specialized helper receives only the outside arm when the
   length is at least 256. The full-width capacity check precedes
   narrowing, so no invalid length can wrap into a valid short one. -/
theorem longDispatch (n cap start : BitVec 64)
    (large : 256 ≤ n)
    (fits : start ≤ cap) (valid : n ≤ cap - start) (small : cap < 4294967296) :
    128 ≤ n ∧ n < 4294967296 ∧ (n.setWidth 32).zeroExtend 64 = n := by
  bv_decide

theorem longEntry (n prefixBytes : Nat) (entered : 128 ≤ n)
    (aligned : prefixBytes = 0 ∨ (512 ≤ n ∧ prefixBytes ≤ 15)) :
    128 ≤ n - prefixBytes := by
  omega

/- With no prefix, an exact multiple of 128 leaves no tail. A
   nonempty alignment prefix moves one step to the mask loop. -/
theorem alignedSteps (groups leading : Nat) (positive : 0 < groups)
    (prefixSize : 1 ≤ leading ∧ leading ≤ 15) :
    (128 * groups - leading) / 128 = groups - 1 ∧
    ((128 * groups - leading) % 128) / 16 = 7 ∧
    (128 * groups) % 128 = 0 := by
  omega

theorem delayedPrefix (n leading : Nat) (large : 2048 ≤ n) (size : leading ≤ 15) :
    512 ≤ n ∧ 15 ≤ (n - leading) / 128 ∧ 128 ≤ n - leading := by
  omega

/- At most seven complete loads after the bulk loop. Each advances
   by 16 and preserves the original end used by suffixBound. -/
theorem longTail (cursor left : Nat) (short : left < 128) :
    left / 16 ≤ 7 ∧ left % 16 < 16 ∧
    cursor + left / 16 * 16 + left % 16 = cursor + left ∧
    (16 ≤ left → cursor + 16 ≤ cursor + left ∧ (left - 16) / 16 < left / 16) := by
  omega

/- A small mask or a small buffer rules out a valid long request.
   Test capacity only if the upper bound permits a longer length. -/
theorem shortDispatch (capacity maximum n : Nat) (limited : n ≤ maximum)
    (small : maximum < 256 ∨ capacity < 256) :
    (maximum ≤ capacity ∨ n < capacity + 1) ↔
      n ≤ min maximum capacity ∧ n < 256 := by
  omega

theorem shortStart (n capacity maximum start : Nat) (limited : n ≤ maximum)
    (fits : maximum ≤ capacity) (safe : start ≤ capacity - maximum) :
    start + n ≤ capacity := by
  omega

theorem shortMask (x mask : BitVec 64) :
    (x &&& mask).toNat ≤ mask.toNat := by
  have : x &&& mask ≤ mask := by bv_decide
  exact this


/- The capacity test precedes subtraction on bounded short fields. -/
theorem localGuard (capacity start n : Nat) (small : n < min (capacity + 1) 256) :
    n < 256 ∧ n ≤ capacity ∧
    (start ≤ capacity - n ↔ start ≤ capacity ∧ n ≤ capacity - start) := by
  omega

/- The emitter includes at most fifteen full loads, pruned at the
   declared capacity. A length test selects exactly the full groups. -/
theorem vectorTest (n capacity k : Nat) (small : n < 256) (fits : n ≤ capacity) :
    k < n / 16 ↔ k < 15 ∧ 16 * (k + 1) ≤ capacity ∧ 16 * (k + 1) ≤ n := by
  omega

/- Only the two bits worth 16 and 32 survive in n - 16. Even an
   unsigned length with a high bit set cannot take this branch. -/
theorem wholeBand (n : BitVec 64) :
    ((n - 16) &&& (~~~(48 : BitVec 64)) = 0) ↔
      n = 16 ∨ n = 32 ∨ n = 48 ∨ n = 64 := by
  bv_decide

/- A vector is reached if no earlier equality branch returned. -/
theorem wholeLoad (n start capacity i : Nat)
    (accepted : n = 16 ∨ n = 32 ∨ n = 48 ∨ n = 64)
    (fits : start + n ≤ capacity) (slot : i < 4)
    (next : (1 ≤ i → n ≠ 16) ∧ (2 ≤ i → n ≠ 32) ∧ (3 ≤ i → n ≠ 48)) :
    start + 16 * i + 16 ≤ start + n ∧ start + n ≤ capacity ∧
    (i = 3 → n = 64) ∧ n % 16 = 0 := by
  omega

/- Full vectors form a prefix. A nonempty remainder uses only the
   last n % 16 lanes of the vector ending exactly at the slice end. -/
theorem vectorTail (n start capacity : Nat) (full : 16 ≤ n)
    (valid : start + n ≤ capacity) :
    let covered := 16 * (n / 16)
    start ≤ start + n - 16 ∧ start + n - 16 + 16 ≤ capacity ∧
    covered + n % 16 = n ∧
    start + n - 16 + (16 - n % 16) = start + covered := by
  omega

theorem vectorShift (n : BitVec 64) (short : n < 256) :
    let len := n.setWidth 32
    let rest := len &&& 15
    len.zeroExtend 64 = n ∧
    (rest ≠ 0 → ((0 - len) &&& 15) = 16 - rest) := by
  bv_decide

theorem vectorCount (n hits tail : Nat) (short : n < 256)
    (bounded : hits ≤ 16 * (n / 16)) (partialHits : tail ≤ n % 16) :
    hits + tail ≤ n ∧ hits + tail < 2^32 := by
  omega

/- Model of the grouped loads in revision ea8590f. On an early branch
   the chosen groups exactly cover the original field. -/
theorem localGroups (n : BitVec 32) (short : n < 128) :
    let a := n &&& 64
    let b := n &&& 32
    let c := n &&& 16
    a ≤ n ∧ a + b ≤ n ∧ a + b + c ≤ n ∧
    a + b + c + (n &&& 15) = n ∧
    ((n &&& 63) = 0 → a = n) ∧
    ((n &&& 31) = 0 → a + b = n) ∧
    ((n &&& 15) = 0 → a + b + c = n) := by
  bv_decide

/- Model of the disjoint loads measured in revision 86120b7.
   Select disjoint 8, 4, 2 and 1 byte loads, with no load at zero. -/
theorem smallLoads (n : BitVec 32) (short : n < 16) :
    let a := n &&& 8
    let b := n &&& 4
    let c := n &&& 2
    let d := n &&& 1
    a ≤ n ∧ a + b ≤ n ∧ a + b + c ≤ n ∧
    a + b + c + d = n ∧ (n = 0 → a = 0 ∧ b = 0 ∧ c = 0 ∧ d = 0) := by
  bv_decide

/- Only the low lanes of load64_zero, load32_zero and load16_splat
   correspond to distinct input bytes. This also holds for key zero. -/
theorem partialMask (bits width lane : BitVec 32)
    (size : width = 8 ∨ width = 4 ∨ width = 2) (index : lane < 16) :
    let keep := ((1 : BitVec 32) <<< width) - 1
    let bit := (1 : BitVec 32) <<< lane
    (bits &&& keep &&& bit) = (if lane < width then bits &&& bit else 0) := by
  bv_decide

/- The fixed path knows n fits the declared buffer. Compare the original
   unsigned start against capacity - n before narrowing the address. -/
theorem fixedGuard (capacity start n : Nat) (fits : n ≤ capacity) :
    start ≤ capacity - n ↔ start ≤ capacity ∧ n ≤ capacity - start := by
  omega

/- The short path emits at most eight loads. Its one-byte unsigned load
   offsets are all less than 128, including the final overlapping load. -/
theorem fixedLoad (n cursor : Nat) (low : 16 ≤ n) (high : n ≤ 128)
    (next : cursor < n) (aligned : cursor % 16 = 0) :
    let offset := min cursor (n - 16)
    let skipped := cursor + 16 - n
    cursor / 16 < 8 ∧ offset ≤ 112 ∧ offset + 16 ≤ n ∧
    skipped < 16 ∧ offset + skipped = cursor ∧
    offset + 16 = min (cursor + 16) n := by
  dsimp
  omega

theorem fixedAdvance (n cursor hits added : Nat) (prior : hits ≤ cursor)
    (part : added ≤ min 16 (n - cursor)) (next : cursor < n) (high : n ≤ 128) :
    hits + added ≤ min (cursor + 16) n ∧ hits + added < 2^32 ∧
    n - (cursor + 16) < n - cursor := by
  omega

/- A successful count is bounded by the checked input slice. An
   unsigned four-byte load also fits the destination without a shift
   round trip. In either case the store still checks its own address. -/
theorem countFitsStore (hits n capacity : Nat) (count : hits ≤ n)
    (slice : n ≤ capacity) (memory : capacity ≤ 512 * 1024 * 1024) :
    hits < 2^32 ∧ hits % 2^32 = hits := by
  omega

theorem loadFitsStore (value : BitVec 32) :
    ((value.zeroExtend 64 : BitVec 64) <<< 32) >>> 32 = value.zeroExtend 64 := by
  bv_decide

/- The two reads have the same width. Keep the entire first read in
   the high lanes. The low lanes hold the last read. Removing its
   overlapping prefix leaves exactly the bytes after the first read. -/
theorem packedEnds (n width : Nat) (lo : width ≤ n) (hi : n < 2 * width) :
    let skip := 2 * width - n
    0 < skip ∧ skip ≤ width ∧ n - width + width = n ∧
    n - width + skip = width ∧ width - skip + width = n := by
  omega

/- For each original offset choose a unique retained lane. The first
   word covers [0,width) and the last read contributes [width,n). -/
def packedLane (n width i : Nat) := if i < width then width + i else i - (n - width)

theorem packedIndex (n width i : Nat) (lo : width ≤ n) (hi : n < 2 * width)
    (inside : i < n) :
    let lane := packedLane n width i
    2 * width - n ≤ lane ∧ lane < 2 * width ∧
    (if lane < width then n - width + lane else lane - width) = i := by
  dsimp only [packedLane]
  split <;> split <;> omega

theorem packedMask (bits lane width n : BitVec 32)
    (w : width = 8 ∨ width = 4 ∨ width = 2) (lo : width ≤ n) (hi : n < 2 * width)
    (inRange : lane < 16) :
    let keep := ((1 : BitVec 32) <<< (2 * width)) - 1
    let skip := 2 * width - n
    ((bits &&& keep) >>> skip >>> lane) &&& 1 =
        (if lane < n then (bits >>> (lane + skip)) &&& 1 else 0) := by
  bv_decide

/- Resolving the highest set bit selects a word no larger than the
   field. Values 0 and 1 go to the separate empty and scalar cases. -/
theorem pairSelection (n : Nat) (low : 2 ≤ n) (high : n < 16) :
    let width := if n ≥ 8 then 8 else if n ≥ 4 then 4 else 2
    width ≤ n ∧ n < 2 * width := by
  dsimp only
  split
  · omega
  · split <;> omega

/- When the pair fills the vector, bitmask already returns 16 bits. -/
theorem packedFull (bits : BitVec 32) (mask : bits < 65536) :
    (bits &&& ((1 <<< 16) - 1)) = bits := by
  bv_decide

/- Conversely, every retained lane corresponds to an in-field byte.
   The argument also rules out duplicated contributions. -/
theorem packedSource (n width lane : Nat) (lo : width ≤ n) (hi : n < 2 * width)
    (kept : 2 * width - n ≤ lane) (bound : lane < 2 * width) :
    let i := if lane < width then n - width + lane else lane - width
    i < n ∧ packedLane n width i = lane := by
  dsimp only [packedLane]
  split <;> split <;> omega

/- A local masked with a literal never exceeds that mask in unsigned
   order. The short branch separately checks length against capacity. -/
theorem maskedStart (x mask : BitVec 64) (capacity n : Nat)
    (fits : mask.toNat ≤ capacity - 255) (small : n < 256) (valid : n ≤ capacity) :
    (x &&& mask).toNat + n ≤ capacity := by
  have := shortMask x mask
  omega

theorem maskedKey (x mask : BitVec 64) (fits : mask.toNat ≤ 255) :
    (x &&& mask).toNat ≤ 255 := by
  exact Nat.le_trans (shortMask x mask) fits

/- R is the number of valid starting offsets for a whole word.
   Checking the unscaled index rejects all invalid products even when
   capacity is smaller than the access width. -/
def scaledLimit (capacity width stride : Nat) :=
  ((capacity - (width - 1)) + stride - 1) / stride

theorem scaledRange (i capacity width stride : Nat) (w : 0 < width) (k : 0 < stride) :
    i < scaledLimit capacity width stride ↔ i * stride + width ≤ capacity := by
  unfold scaledLimit
  rw [← Nat.succ_le_iff, Nat.le_div_iff_mul_le k, Nat.succ_mul]
  omega

/- A passing index has no sign bit, its increment fits i64, and
   wrapping the operands and multiplying in i32 preserves the offset. -/
theorem scaledWord (i : BitVec 64) (capacity width stride : Nat)
    (cap : capacity ≤ 2^29) (w : 0 < width) (k : 0 < stride)
    (fits : i.toNat < scaledLimit capacity width stride) :
    i.toInt = i.toNat ∧ i.toInt + 1 < 2^63 ∧
    (i.setWidth 32 * BitVec.ofNat 32 stride).toNat = i.toNat * stride := by
  have exactRange := (scaledRange _ _ _ _ w k).mp fits
  have bound : i.toNat ≤ i.toNat * stride := by
    simpa using Nat.mul_le_mul_left i.toNat k
  have sign : i.toInt = i.toNat := by
    rw [BitVec.toInt_eq_toNat_cond]
    split <;> omega
  refine ⟨sign, by omega, ?_⟩
  rw [BitVec.toNat_mul, BitVec.toNat_setWidth, BitVec.toNat_ofNat,
      ← Nat.mul_mod, Nat.mod_eq_of_lt (by omega : i.toNat * stride < 2^32)]

end WasmCount
