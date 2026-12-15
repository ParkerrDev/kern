import Std

/- Arithmetic model for the two entry layouts in src/wasm_stream.s.
   The emitter, host, engine and correspondence with the machine code
   still require independent validation. All quantities are bytes. -/
namespace WasmChunks

def limit := 512 * 1024 * 1024

/- A direct input is a task buffer. It cannot reach the passive tables
   or published output. The original and narrowed sums agree. -/
theorem directRegions (base capacity storage tables n out pages : Nat)
    (buffer : base + capacity ≤ storage)
    (storageLimit : storage + tables ≤ limit)
    (input : n ≤ capacity) (output : out ≤ limit)
    (available : storage + tables + out ≤ pages * 65536) :
    base + n ≤ storage ∧ base + n ≤ storage + tables ∧
    base + n ≤ pages * 65536 ∧
    (storage + tables + out) % 2^32 = storage + tables + out := by
  unfold limit at *
  have small : storage + tables + out < 2^32 := by omega
  rw [Nat.mod_eq_of_lt small]
  omega

/- In the reader layout the payload follows storage. Cursor updates
   conserve the endpoint of the readable region for every legal read. -/
theorem readerRegions (storage n out cursor left wanted pages : Nat)
    (storageLimit : storage ≤ limit) (input : n ≤ limit) (output : out ≤ limit)
    (available : storage + n + out ≤ pages * 65536)
    (remaining : cursor + left = storage + n) (valid : storage ≤ cursor) :
    let got := min left wanted
    storage ≤ cursor + got ∧ cursor + got ≤ storage + n ∧
    cursor + got + (left - got) = storage + n ∧
    cursor + got ≤ pages * 65536 ∧
    (storage + n + out) % 2^32 = storage + n + out := by
  unfold limit at *
  have small : storage + n + out < 2^32 := by omega
  rw [Nat.mod_eq_of_lt small]
  dsimp
  omega

/- A partition of the same bytes has the same count. The example
   accumulates into signed i64 and the pipe caps the total at 2^53 - 1. -/
theorem linecount (chunks : List (List UInt8)) :
    chunks.flatten.count 10 = (chunks.map (fun b => b.count 10)).sum := by
  induction chunks with
  | nil => simp
  | cons first rest ih => simp [List.count_append, ih]

theorem totalBound (prior hits n current : Nat) (a : hits ≤ prior)
    (b : current ≤ n) (size : prior + n < 2^53) : hits + current < 2^63 := by
  omega

/- Each library call in the staging area occupies five bytes. The final
   function index is below F_MAX = 2^17, so w_unsigned needs at most
   three groups. Model the continuation bit and the seven payload bits. -/
def indexBytes (n : Nat) : List Nat :=
  if n < 128 then [n]
  else if n / 128 < 128 then [128 + n % 128, n / 128]
  else [128 + n % 128, 128 + n / 128 % 128, n / 16384]

def decodeIndex : List Nat → Option Nat
  | [] => none
  | [b] => if b < 128 then some b else none
  | b :: c :: rest =>
    if 128 ≤ b ∧ b < 256 then
      (decodeIndex (c :: rest)).map fun n => b - 128 + 128 * n
    else none

theorem compactCall (n : Nat) (limit : n < 131072) :
    decodeIndex (indexBytes n) = some n ∧
    1 + (indexBytes n).length < 5 ∧
    (indexBytes n).length = (if n < 128 then 1 else if n < 16384 then 2 else 3) := by
  unfold indexBytes
  split
  · simp [decodeIndex, *]
  · split <;> simp [decodeIndex]
    · omega
    · refine ⟨⟨by omega, n / 128, ?_⟩, by omega⟩
      omega

/- Wasm conditions consume an i32. Extending it to an i64 word and
   wrapping back changes neither the branch test nor its inverse. -/
theorem condition (p : BitVec 32) :
    (p.zeroExtend 64).truncate 32 = p ∧ (p.zeroExtend 64 = 0 ↔ p = 0) := by
  bv_decide

/- The first/last-byte filter tests sixteen starts in ascending order.
   Both loads, including their last lane, stay inside the declared slice. -/
theorem patternWindow (start n width cursor lane : Nat)
    (size : start + n ≤ limit) (pos : 0 < width) (fits : width ≤ n)
    (lower : start ≤ cursor) (upper : cursor + 15 ≤ start + (n - width))
    (valid : lane < 16) :
    start ≤ cursor + lane ∧ cursor + lane + width ≤ start + n ∧
    cursor + 16 ≤ start + n ∧ cursor + (width - 1) + 16 ≤ start + n ∧
    cursor + 16 + 15 < 2^32 := by
  unfold limit at *
  omega

/- The unrolled two-byte loop checks four consecutive groups. Every
   successor load fits and the next cursor follows the last tested start. -/
theorem pairWindow (start n cursor group lane : Nat)
    (size : start + n ≤ limit) (fits : 2 ≤ n) (lower : start ≤ cursor)
    (upper : cursor + 63 ≤ start + (n - 2))
    (g : group < 4) (l : lane < 16) :
    start ≤ cursor + 16 * group + lane ∧
    cursor + 16 * group + lane + 2 ≤ start + n ∧
    cursor + 16 * group + 1 + 16 ≤ start + n ∧
    cursor + 16 * group + lane < cursor + 64 ∧
    cursor + 64 + 63 < 2^32 := by
  unfold limit at *
  omega

theorem pairCoverage (offset : Nat) (inWindow : offset < 64) :
    offset / 16 < 4 ∧ offset % 16 < 16 ∧
    16 * (offset / 16) + offset % 16 = offset := by
  omega

/- Successful endpoints plus equality on the interior cover the pattern,
   even for a width of one or two, when the interior is empty. -/
theorem patternMatch (width : Nat) (same : Nat → Prop)
    (first : same 0) (last : same (width - 1))
    (inside : ∀ i, 0 < i → i < width - 1 → same i) :
    ∀ i, i < width → same i := by
  intro i hi
  by_cases h : i = 0
  · exact h.symm ▸ first
  by_cases h' : i = width - 1
  · exact h'.symm ▸ last
  exact inside i (by omega) (by omega)

/- Model CRLF conversion by retaining a final CR. No decoding is involved. -/
def held (p : Bool) : List UInt8 := if p then [13] else []

def scanLines (p : Bool) : List UInt8 → List UInt8 × Bool
  | [] => ([], p)
  | b :: bs =>
    let rest := scanLines (b == 13) bs
    ((if b = 10 then [] else held p) ++ (if b = 13 then [] else [b]) ++ rest.1, rest.2)

def normalize : List UInt8 → List UInt8
  | [] => []
  | b :: bs =>
    (if b = 13 ∧ bs.head? = some 10 then [] else [b]) ++ normalize bs

theorem joinSteps (p : Bool) (xs ys : List UInt8) :
    scanLines p (xs ++ ys) =
      let a := scanLines p xs
      let b := scanLines a.2 ys
      (a.1 ++ b.1, b.2) := by
  induction xs generalizing p with
  | nil => simp [scanLines]
  | cons x xs ih => simp [scanLines, ih, List.append_assoc]

theorem stepLimit (p : Bool) (xs : List UInt8) :
    (scanLines p xs).1.length + (held (scanLines p xs).2).length ≤
      xs.length + (held p).length := by
  induction xs generalizing p with
  | nil => simp [scanLines]
  | cons x xs ih =>
    specialize ih (x == 13)
    by_cases h : x = 13
    · subst x
      simp [scanLines, held] at ih ⊢
      omega
    · by_cases b : x = 10 <;> simp [scanLines, held, h, b] at ih ⊢ <;> omega

theorem finishLines (p : Bool) (xs : List UInt8) :
    (scanLines p xs).1 ++ held (scanLines p xs).2 =
    (if xs.head? = some 10 then [] else held p) ++ normalize xs := by
  induction xs generalizing p with
  | nil => simp [scanLines, normalize]
  | cons x xs ih =>
    simp only [scanLines, List.append_assoc, ih, normalize, List.head?_cons, Option.some.injEq]
    by_cases h : x = 13
    · subst x
      simp [held]
    · simp [h, held]

/- The last lane of a group tests the first byte of the next group.
   Each decision reads the original successor, even for equal keys. -/
def pack (x y : UInt8) (after : Option UInt8) : List UInt8 → List UInt8
  | [] => []
  | b :: bs =>
    (if b = x ∧ (bs.head?.or after) = some y then [] else [b]) ++ pack x y after bs

theorem packAppend (x y : UInt8) (after : Option UInt8) (left right : List UInt8) :
    pack x y after (left ++ right) =
      pack x y (right.head?.or after) left ++ pack x y after right := by
  induction left with
  | nil => simp [pack]
  | cons b bs ih =>
    simp only [List.cons_append, pack, ih, List.append_assoc]
    cases bs <;> simp

theorem packLength (x y : UInt8) (after : Option UInt8) (xs : List UInt8) :
    (pack x y after xs).length ≤ xs.length := by
  induction xs with
  | nil => simp [pack]
  | cons b bs ih =>
    simp only [pack, List.length_append, List.length_cons]
    split <;> simp <;> omega

theorem packLines (xs : List UInt8) : pack 13 10 none xs = normalize xs := by
  induction xs with
  | nil => rfl
  | cons b bs ih => cases bs <;> simp_all [pack, normalize]

/- Each half stores eight physical bytes but advances only by its
   retained count. Neither store reaches the next unread byte. -/
theorem packBounds (dst src stop low high : Nat) (behind : dst ≤ src)
    (room : src + 17 ≤ stop) (lo : low ≤ 8) (hi : high ≤ 8) :
    dst + 8 ≤ src + 16 ∧ dst + low + 8 ≤ src + 16 ∧
    dst + low + high ≤ src + 16 ∧ src + 16 < stop := by
  omega

theorem controlBounds (tables storage mask : Nat)
    (space : storage + 2048 ≤ tables) (byte : mask < 256) :
    storage ≤ tables - 2048 + mask * 8 ∧ tables - 2048 + mask * 8 + 8 ≤ tables := by
  omega

/- A final write may borrow a slice of input when no previous output was
   emitted. Otherwise the whole reply occupies the ordinary output region.
   A zero input length always selects the ordinary region for main. -/
theorem sliceRegions (base capacity storage start n prior quota pages : Nat)
    (buffer : base + capacity ≤ storage) (slice : start + n ≤ capacity)
    (room : prior + n ≤ quota) (available : storage + quota ≤ pages * 65536)
    (endLimit : storage ≤ limit) (quotaLimit : quota ≤ limit) :
    base + start + n ≤ storage ∧
    storage + prior + n ≤ pages * 65536 ∧
    (storage + prior = storage ↔ prior = 0) ∧
    (base + start + n) - n = base + start ∧
    (storage + prior + n) - (prior + n) = storage ∧
    base + start ≤ limit ∧ prior + n ≤ limit := by
  omega

/- A successful nonempty slice packs its offset and byte count into a
   positive signed word. The host extracts both without loss. -/
theorem sliceResult (offset count : Nat) (pos : 0 < count)
    (address : offset ≤ limit) (length : count ≤ limit) :
    let result := offset * 2^32 + count
    0 < result ∧ result < 2^63 ∧
    result / 2^32 = offset ∧ result % 2^32 = count := by
  unfold limit at *
  dsimp
  omega

/- A task library loads its constant segment after its private buffers.
   Both memory limits are the same number of 64 KiB pages. -/
theorem privatePages (storage tables : Nat) (fits : storage + tables ≤ limit) :
    let pages := (storage + tables + 65535) / 65536
    storage + tables ≤ pages * 65536 ∧
    pages * 65536 < storage + tables + 65536 ∧ pages ≤ 8192 := by
  unfold limit at *
  dsimp
  omega

/- Two permission bits identify each binding, including its aliases.
   The first four scalar slots cannot overlap the table or error globals. -/
theorem scalarSlots (a b : Nat) (small : a < 4) (other : b < 4) :
    (2 * a) / 2 < 4 ∧ (2 * b) / 2 < 4 ∧
    ((2 * a) / 2 = (2 * b) / 2 ↔ a = b) := by
  omega

/- Under the rolling example's window invariant, both checked arithmetic
   steps stay in range, including while unused entries still hold zero. -/
theorem rollingUpdate (sum old sample : Nat)
    (present : old ≤ sum) (rest : sum - old ≤ 63 * 65535) (valid : sample ≤ 65535) :
    (sum : Int) - old ≥ 0 ∧ sum - old + sample ≤ 64 * 65535 ∧
    sum - old + sample < 2^63 := by
  omega

/- Private task slots start at zero. A literal or a bit mask supplies an
   inclusive unsigned bound. Any other write supplies the full word range.
   This model assumes the compiler collects all sites, including aliases,
   and applies the result only to the value read at the recorded site. -/
theorem maskedWord (x mask : BitVec 64) : (x &&& mask).toNat ≤ mask.toNat := by
  have h : x &&& mask ≤ mask := by bv_decide
  exact h

def slotMax : List Nat → Nat
  | [] => 0
  | b :: tail => max b (slotMax tail)

theorem writeBound (sites : List Nat) (b : Nat) (found : b ∈ sites) :
    b ≤ slotMax sites := by
  induction sites with
  | nil => simp at found
  | cons head tail ih =>
    simp only [List.mem_cons] at found
    simp only [slotMax]
    rcases found with h | h
    · omega
    · have := ih h
      omega

/- Calls and loops can execute the writes in any order. At the use site
   the last writer must be one of them, unless the slot is still zero. -/
theorem slotBound (sites : List Nat) (x : BitVec 64)
    (source : x.toNat = 0 ∨ ∃ b ∈ sites, x.toNat ≤ b) :
    x.toNat ≤ slotMax sites := by
  rcases source with h | ⟨b, member, small⟩
  · omega
  · exact Nat.le_trans small (writeBound sites b member)

theorem slotAccess (x : BitVec 64) (cap bound : Nat) (size : 0 < cap)
    (known : x.toNat ≤ bound) (fits : bound ≤ cap - 1) : x.toNat < cap := by
  omega

theorem slotIncrement (x : BitVec 64) (k bound : Nat) (literal : k < 2^63)
    (known : x.toNat ≤ bound) :
    (bound ≤ (2^63 - 1) - k → x.toNat < 2^63 ∧ x.toNat + k < 2^63) ∧
    (bound ≤ (2^64 - 1) - k → x.toNat + k < 2^64) := by
  omega

/- Packed maps count rows before multiplying by their stride. Use a
   stride of one word for a zero-argument function's output. -/
theorem packedRows (pages width arity count row : Nat)
    (pageLimit : pages ≤ 32767) (word : width = 1 ∨ width = 4 ∨ width = 8)
    (fits : count ≤ (pages * 65536 / width) / max 1 arity)
    (current : row < count) :
    (row + 1) * width ≤ (row + 1) * max 1 arity * width ∧
    (row + 1) * max 1 arity * width ≤ count * max 1 arity * width ∧
    count * max 1 arity * width ≤ pages * 65536 ∧ pages * 65536 < 2^31 := by
  have one : 1 ≤ max 1 arity := by omega
  have outputs := Nat.mul_le_mul_left (row + 1) one
  rw [Nat.mul_one] at outputs
  have rows := (Nat.le_div_iff_mul_le one).mp fits
  have bytes := (Nat.le_div_iff_mul_le (by omega : 0 < width)).mp rows
  exact ⟨Nat.mul_le_mul_right width outputs,
    Nat.mul_le_mul_right width (Nat.mul_le_mul_right _ current), bytes, by omega⟩

/- Named integer and floating point maps read a whole group before
   storing one result vector. The compacted output ends at or before
   the start of the next group, including for interleaved rows. -/
theorem packedGroup (pages width lanes arity count row : Nat)
    (pageLimit : pages ≤ 32767)
    (layout : (width = 1 ∧ lanes = 16) ∨ (width = 4 ∧ lanes = 4) ∨ (width = 8 ∧ lanes = 2))
    (fields : 1 ≤ arity)
    (fits : count ≤ (pages * 65536 / width) / max 1 arity)
    (full : row + lanes ≤ count) :
    row * width + 16 = (row + lanes) * width ∧
    row * arity * width + arity * 16 = (row + lanes) * arity * width ∧
    row * width + 16 ≤ row * arity * width + arity * 16 ∧
    row * arity * width + arity * 16 ≤ pages * 65536 ∧ pages * 65536 < 2^31 := by
  have bounds := packedRows pages width arity count (row + lanes - 1)
    pageLimit (by omega) fits (by omega)
  rw [Nat.sub_add_cancel (by omega : 1 ≤ row + lanes), show max 1 arity = arity by omega] at bounds
  rcases layout with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ <;>
    rw [Nat.add_mul row _ arity] at bounds ⊢ <;> omega

/- A complete group can skip its first unsigned rejection when the OR
   passes that comparison. Both > and ≥ are monotone in the left operand.
   For i32 the comparison follows a signed extension to the task word. -/
theorem groupedBound64 (a b c d : BitVec 64) :
    let bound := a ||| b ||| c ||| d
    a ≤ bound ∧ b ≤ bound ∧ c ≤ bound ∧ d ≤ bound := by
  bv_decide

theorem groupedBound32 (a b c d : BitVec 32) :
    let bound := (a ||| b ||| c ||| d).signExtend 64
    a.signExtend 64 ≤ bound ∧ b.signExtend 64 ≤ bound ∧
    c.signExtend 64 ≤ bound ∧ d.signExtend 64 ≤ bound := by
  bv_decide

/- The group AND is a lower bound. A failed upper-limit check on
   that word therefore rejects every row without touching the state. -/
theorem groupedLower64 (a b c d : BitVec 64) :
    let bound := a &&& b &&& c &&& d
    bound ≤ a ∧ bound ≤ b ∧ bound ≤ c ∧ bound ≤ d := by
  bv_decide

theorem groupedLower32 (a b c d : BitVec 32) :
    let bound := (a &&& b &&& c &&& d).signExtend 64
    bound ≤ a.signExtend 64 ∧ bound ≤ b.signExtend 64 ∧
    bound ≤ c.signExtend 64 ∧ bound ≤ d.signExtend 64 := by
  bv_decide

/- A cursor mask with only low bits set leaves every possible
   rejected cursor alone. The table bound applies on both paths. -/
theorem windowCursor (cursor mask : BitVec 64)
    (low : mask &&& (mask + 1) = 0) (within : cursor ≤ mask) :
    cursor &&& mask = cursor := by
  bv_decide

/- On acceptance the replacement proof already established the
   original signed checks. This equality is for the lowered word
   operations and also covers stale cells after a partial reset. -/
theorem windowReplace (total old x cursor mask reject : BitVec 64) (keep : Bool)
    (low : mask &&& (mask + 1) = 0) (within : cursor ≤ mask) :
    let next := if keep then x else old
    let sum := total + (next - old)
    let pos := (cursor + (if keep then 1 else 0)) &&& mask
    (next, sum, pos, if keep then sum else reject) =
      if keep then (x, total - old + x, (cursor + 1) &&& mask, total - old + x)
      else (old, total, cursor, reject) := by
  cases keep
  · simp [windowCursor cursor mask low within]
  · simp [BitVec.sub_eq_add_neg]
    rw [BitVec.add_assoc, BitVec.add_comm (-old) x]

/- Each accepted position can be computed from the original cursor.
   Repeated positions in a short window still require ordered stores. -/
theorem windowIndices (cursor mask : BitVec 64)
    (low : mask &&& (mask + 1) = 0) :
    let advance := fun i => (i + 1) &&& mask
    let a := advance cursor
    let b := advance a
    let c := advance b
    b = (cursor + 2) &&& mask ∧ c = (cursor + 3) &&& mask ∧
      advance c = (cursor + 4) &&& mask := by
  bv_decide

/- Convert the checked slot to an i32 byte offset during conditional
   updates. In particular the last cell of a full window wraps to zero. -/
theorem windowByteCursor (cursor mask : BitVec 64) (keep : Bool)
    (small : mask < 0x20000000) (within : cursor ≤ mask) :
    let bytes := fun i : BitVec 64 => (i.truncate 32) <<< 3
    let next := ((bytes cursor) + (if keep then 8 else 0)) &&& (bytes mask)
    let slot := (cursor + (if keep then 1 else 0)) &&& mask
    ((bytes cursor >>> 3).zeroExtend 64 = cursor) ∧
      next = bytes slot ∧ (next >>> 3).zeroExtend 64 = slot := by
  bv_decide

/- Advancing by a whole group, or addressing one of its four cells,
   can be done directly on the byte offset. This equality also holds
   when two lanes select the same cell of a short window. -/
theorem windowByteOffset (cursor mask delta : BitVec 64) :
    let bytes := fun x : BitVec 64 => x.truncate 32 <<< 3
    ((bytes cursor + bytes delta) &&& bytes mask) =
      bytes ((cursor + delta) &&& mask) := by
  bv_decide

/- Four 64-bit loads give eight signed readings. Fold both halves of
   the AND before extending to the unsigned comparison width. A failed
   comparison then implies that no reading in the block can be used. -/
theorem windowPackedLower (a b c d : BitVec 64) :
    let lo := fun x : BitVec 64 => (x.truncate 32).signExtend 64
    let hi := fun x : BitVec 64 => lo (x >>> 32)
    let packed := a &&& b &&& c &&& d
    let bound := lo (packed &&& (packed >>> 32))
    bound ≤ lo a ∧ bound ≤ hi a ∧ bound ≤ lo b ∧ bound ≤ hi b ∧
    bound ≤ lo c ∧ bound ≤ hi c ∧ bound ≤ lo d ∧ bound ≤ hi d := by
  bv_decide

/- The signed LEB payload has seven bits. Sign extend each rejected
   result to 32 bits, then duplicate it without carrying into the high half. -/
theorem windowRejectedPair (payload : BitVec 7) :
    let value := ((payload.zeroExtend 32 <<< 25).sshiftRight 25).zeroExtend 64
    let pair := (value <<< 32) ||| value
    pair.truncate 32 = payload.signExtend 32 ∧
      (pair >>> 32).truncate 32 = payload.signExtend 32 := by
  bv_decide

/- The extra 32-byte check cannot wrap. Each load and each store is
   inside a complete group. The separate output starts at base. -/
theorem windowLookahead (pos stop base stride lane : Nat)
    (size : base + stop < 2^31) (cursor : pos ≤ stop)
    (group : stride = 16 ∨ stride = 32) (aligned : pos % stride = 0)
    (part : lane < 4) :
    pos + 32 < 2^32 ∧
      (pos + 32 ≤ stop →
        pos + 8 * lane + 8 ≤ stop ∧
        base + pos + 8 * lane + 8 ≤ base + stop ∧
        (pos + 32) % stride = 0) := by
  rcases group with rfl | rfl <;> omega

/- A set bit outside the low mask proves the original unsigned guard.
   A zero intersection is inconclusive, including for a non-power-of-two
   number of accepted values. The narrow ABI sign extends each lane. -/
theorem windowVector64 (x k mask : BitVec 64) (low : mask &&& (mask + 1) = 0)
    (bound : k ≤ mask) (high : x &&& ~~~mask ≠ 0) : k < x := by
  bv_decide

theorem windowVector32 (x k mask : BitVec 32) (low : mask &&& (mask + 1) = 0)
    (bound : k ≤ mask) (high : x &&& ~~~mask ≠ 0) :
    k.zeroExtend 64 < x.signExtend 64 := by
  bv_decide

/- Check the complete 64 bytes before loading any of the four vectors.
   An inconclusive prefix leaves pos unchanged for the ordinary loop. -/
theorem windowVectorBounds (pos stop base stride lane : Nat)
    (size : base + stop < 2^31) (cursor : pos ≤ stop)
    (group : stride = 16 ∨ stride = 32) (aligned : pos % stride = 0)
    (part : lane < 4) :
    pos + 64 < 2^32 ∧
      (pos + 64 ≤ stop →
        pos + 16 * lane + 16 ≤ stop ∧
        base + pos + 16 * lane + 16 ≤ base + stop ∧
        (pos + 64) % stride = 0) := by
  rcases group with rfl | rfl <;> omega

/- The i32 path compares the unsigned minimum of each pair of lanes
   with the low mask. Both signed inputs then fail the unsigned guard. -/
theorem windowMinimum32 (a b k mask : BitVec 32) (bound : k ≤ mask)
    (skip : mask < (if a < b then a else b)) :
    k.zeroExtend 64 < a.signExtend 64 ∧ k.zeroExtend 64 < b.signExtend 64 := by
  bv_decide

/- Each i64 comparison produces all ones for a possible match. A zero
   OR lets the scan reject both lanes without touching either cell. -/
theorem windowEither64 (a b k mask : BitVec 64) (low : mask &&& (mask + 1) = 0)
    (bound : k ≤ mask)
    (skip : ((if a &&& ~~~mask = 0 then -1 else 0 : BitVec 64) |||
      (if b &&& ~~~mask = 0 then -1 else 0 : BitVec 64)) = 0) : k < a ∧ k < b := by
  apply And.intro
  · apply windowVector64 a k mask low bound
    bv_decide
  · apply windowVector64 b k mask low bound
    bv_decide

/- A single matching lane can update the window only with an exact
   test. The i32 comparison is unsigned after the ABI sign extension.
   For i64 the maximum must cover exactly a low mask of ones. -/
theorem windowMatch32 (a k : BitVec 32) (signed : k ≤ 0x7fffffff) :
    a ≤ k ↔ a.signExtend 64 ≤ k.zeroExtend 64 := by
  bv_decide

theorem windowMatch64 (a k : BitVec 64) (low : k &&& (k + 1) = 0) :
    a &&& ~~~k = 0 ↔ a ≤ k := by
  bv_decide

theorem windowPair32Exact (a b k : BitVec 32) :
    (if a < b then a else b) ≤ k ↔ a ≤ k ∨ b ≤ k := by
  bv_decide

theorem windowPair64Exact (a b k : BitVec 64) :
    ((if a &&& ~~~k = 0 then -1 else 0 : BitVec 64) |||
      (if b &&& ~~~k = 0 then -1 else 0 : BitVec 64)) ≠ 0 ↔
    a &&& ~~~k = 0 ∨ b &&& ~~~k = 0 := by
  bv_decide

/- Bitmask numbers lanes from the low end. Pack the second vector
   above the first. A nonzero mask with at most one bit set identifies
   exactly one lane, and its byte range is inside the current block. -/
theorem windowOne32 (left right : BitVec 4) :
    let m := left.zeroExtend 32 ||| (right.zeroExtend 32 <<< 4)
    m ≠ 0 → m.cpop ≤ 1 →
      m = (1 : BitVec 32) <<< m.ctz ∧ m.ctz < 8 ∧ (m.ctz <<< 2) ≤ 28 := by
  bv_decide

theorem windowOne64 (left right : BitVec 2) :
    let m := left.zeroExtend 32 ||| (right.zeroExtend 32 <<< 2)
    m ≠ 0 → m.cpop ≤ 1 →
      m = (1 : BitVec 32) <<< m.ctz ∧ m.ctz < 4 ∧ (m.ctz <<< 3) ≤ 24 := by
  bv_decide

theorem windowOneAddress (pos stop base lane width : Nat)
    (size : base + stop < 2^31) (block : pos + 32 ≤ stop)
    (matchWidth : (width = 4 ∧ lane < 8) ∨ (width = 8 ∧ lane < 4)) :
    pos + lane * width + width ≤ stop ∧
      base + pos + lane * width + width ≤ base + stop ∧
      pos ≠ 2^32 - 1 := by
  rcases matchWidth with ⟨rfl,h⟩ | ⟨rfl,h⟩ <;> omega

/- Consecutive lane masks pack in input order at both widths. -/
theorem windowEight32 (a b : BitVec 4) :
    a.zeroExtend 32 ||| (b.zeroExtend 32 <<< 4) = (b ++ a).zeroExtend 32 := by
  bv_decide

theorem windowEight64 (a b c d : BitVec 2) :
    a.zeroExtend 32 ||| (b.zeroExtend 32 <<< 2) ||| (c.zeroExtend 32 <<< 4) |||
      (d.zeroExtend 32 <<< 6) = (d ++ c ++ b ++ a).zeroExtend 32 := by
  bv_decide

/- The first read stays in the block even on a conditional update
   with no hits. With two hits, ctz and 31 - clz visit each exactly
   once, in increasing order. -/
theorem windowUpdateBits (bits : BitVec 8) :
    let m := bits.zeroExtend 32
    let lo := m.ctz &&& 7
    let hi := 31 - m.clz
    lo < 8 ∧
    (m = 0 → lo = 0) ∧
    (m.cpop = 1 → m = (1 : BitVec 32) <<< lo) ∧
    (m.cpop = 2 → lo < hi ∧ hi < 8 ∧
      m = ((1 : BitVec 32) <<< lo ||| (1 : BitVec 32) <<< hi)) := by
  bv_decide

/- A rejected lane emits one word without changing the state. An
   accepted lane sees the state left by earlier lanes. The state can
   include the whole window, total and cursor. -/
def windowRun {S W : Type} (step : S → W → W × S) (reject : W) :
    S → List (Option W) → List W × S
  | state, [] => ([],state)
  | state, none :: xs =>
    let rest := windowRun step reject state xs
    (reject :: rest.1,rest.2)
  | state, some x :: xs =>
    let hit := step state x
    let rest := windowRun step reject hit.2 xs
    (hit.1 :: rest.1,rest.2)

theorem windowEmpty {S W : Type} (step : S → W → W × S)
    (reject : W) (state : S) (n : Nat) :
    windowRun step reject state (List.replicate n none) =
      (List.replicate n reject,state) := by
  induction n with
  | zero => rfl
  | succ n ih => simp [List.replicate_succ,windowRun,ih]

/- Given the one selected input saved before the fill, overwriting
   its result in a full block of rejections reproduces every output
   and the final state of the ordered scalar loop. -/
theorem windowPatch {S W : Type} (step : S → W → W × S)
    (reject x : W) (state : S) (i tail : Nat) :
    windowRun step reject state
      (List.replicate i none ++ some x :: List.replicate tail none) =
      ((List.replicate (tail + 1 + i) reject).set i (step state x).1,(step state x).2) := by
  induction i with
  | zero => simp [windowRun,windowEmpty,List.replicate_succ]
  | succ i ih =>
    rw [← Nat.add_assoc (tail+1) i 1]
    simp [List.replicate_succ,windowRun,ih]

/- The emitter fills the public output with rejection values after
   both source reads. It stores the second result before the first.
   The private updates still occur in order and can alias one cell. -/
theorem windowPairPatch {S W : Type} (step : S → W → W × S)
    (reject x y : W) (state : S) (i gap tail : Nat) :
    let first := step state x
    let last := step first.2 y
    let init := List.replicate (tail + 1 + gap + 1 + i) reject
    windowRun step reject state
      (List.replicate i none ++ some x :: (List.replicate gap none ++
        some y :: List.replicate tail none)) =
      ((init.set (gap + 1 + i) last.1).set i first.1,last.2) := by
  induction i with
  | zero => simp [windowRun,windowPatch,List.replicate_succ]
  | succ i ih =>
    rw [← Nat.add_assoc (tail+1+gap+1) i 1, ← Nat.add_assoc (gap+1) i 1]
    simp [List.replicate_succ,windowRun,ih]

/- An exact high mask is nonzero. Its first one bit supplies a
   logical shift from zero through 62. Each passing lane has all
   ones, so its low 32 bits preserve the sign bit for i32x4.bitmask. -/
theorem windowHighShift (x : BitVec 64) (k : BitVec 6) :
    let n := k.zeroExtend 64
    let high := (-1 : BitVec 64) <<< n
    let flag := if x >>> n = 0 then (-1 : BitVec 64) else 0
    high ≠ 0 ∧ high.ctz = n ∧
      ((flag.truncate 32).msb = true ↔ x &&& high = 0) := by
  bv_decide

/- Shuffle bytes 0..3, 8..11, 16..19 and 24..27 of two flag
   vectors. The first input row contributes bit zero. -/
theorem windowShuffleFlags (a b c d : BitVec 64) :
    let v := d ++ c ++ b ++ a
    let low := v.extractLsb' 192 32 ++ v.extractLsb' 128 32 ++
      v.extractLsb' 64 32 ++ v.extractLsb' 0 32
    low.getLsbD 31 = a.getLsbD 31 ∧ low.getLsbD 63 = b.getLsbD 31 ∧
      low.getLsbD 95 = c.getLsbD 31 ∧ low.getLsbD 127 = d.getLsbD 31 := by
  bv_decide

/- With more than two matches the shifted mask must equal seven.
   The first row and its two successors all lie in this block. -/
theorem windowThreeBits (bits : BitVec 8) :
    let m := bits.zeroExtend 32
    let i := m.ctz
    m.cpop > 2 → ((m >>> i = 7) ↔
      (i < 6 ∧ m = ((1 : BitVec 32) <<< i ||| (1 : BitVec 32) <<< (i+1) |||
        (1 : BitVec 32) <<< (i+2)))) := by
  bv_decide

/- Every rejection constant accepted by this loop has one signed
   LEB payload byte. The emitter repeats its sign extension. -/
theorem windowRejectWord (payload : BitVec 7) :
    let extended := (payload.zeroExtend 64 <<< 57).sshiftRight 57
    (extended ++ extended) = (payload.signExtend 64 ++ payload.signExtend 64) := by
  bv_decide

/- Three consecutive private updates may touch the same cell.
   The public results are installed in reverse order after the fill. -/
theorem windowTriplePatch {S W : Type} (step : S → W → W × S)
    (reject x y z : W) (state : S) (i tail : Nat) :
    let a := step state x
    let b := step a.2 y
    let c := step b.2 z
    let init := List.replicate (tail + 3 + i) reject
    windowRun step reject state
      (List.replicate i none ++ some x :: some y :: some z :: List.replicate tail none) =
      ((((init.set (i+2) c.1).set (i+1) b.1).set i a.1),c.2) := by
  induction i with
  | zero => simp [windowRun,windowEmpty,List.replicate_succ]
  | succ i ih =>
    rw [← Nat.add_assoc (tail+3) i 1]
    simp [List.replicate_succ,windowRun,ih]

/- In the conditional part of the scan, an empty mask chooses the old
   cell, adds zero and leaves the masked byte cursor unchanged. -/
theorem windowIdle (cell sum : BitVec 64) (cursor mask : BitVec 32)
    (bounded : cursor &&& mask = cursor) :
    sum + (cell - cell) = sum ∧ (cursor + 0) &&& mask = cursor := by
  simp [bounded]

/- The byte before the proposed stop is odd, even when the scan has
   passed it. It never aliases the aligned cursor on a later retry.
   Every full block, lane, and vector stays within both buffers. -/
theorem windowEightAddress (pos stop base proposed width lane vec : Nat)
    (size : base + stop < 2^31) (full : pos + 8*width ≤ stop)
    (row : lane < 8) (aligned : pos % 2 = 0)
    (plan : proposed > 0) (even : proposed % 2 = 0)
    (shape : (width = 4 ∧ vec < 2) ∨ (width = 8 ∧ vec < 4)) :
    pos ≠ proposed - 1 ∧ (pos < proposed - 1 ↔ pos < proposed) ∧
    pos + lane*width + width ≤ stop ∧ base + pos + lane*width + width ≤ base + stop ∧
    pos + 16*vec + 16 ≤ stop ∧ base + pos + 16*vec + 16 ≤ base + stop ∧
    pos + 8*width < 2^32 := by
  rcases shape with ⟨rfl,h⟩ | ⟨rfl,h⟩ <;> omega

/- Check the addition even for a partial last block where there will
   be no vector loads. A failed scan keeps the proposed scalar extent.
   After progress, a retry visits at most the next eight rows. -/
theorem windowEightRetry (start pos stop proposed width : Nat)
    (size : stop < 2^31) (moved : start ≤ pos) (remaining : pos < stop)
    (plan : start < proposed) (word : width = 4 ∨ width = 8)
    (aligned : pos % (4*width) = 0) (groups : stop % (4*width) = 0)
    (whole : proposed % (4*width) = 0) :
    let next := pos + 8*width
    let last := min (if start = pos then proposed else next) stop
    next < 2^32 ∧ start + 4*width ≤ last ∧ pos + 4*width ≤ last ∧ last ≤ stop ∧ last % (4*width) = 0 ∧
      (start < pos → last ≤ next) ∧
      (next > stop → stop = pos + 4*width) := by
  dsimp only
  rcases word with rfl | rfl <;> split <;> omega

/- A scan can pass the proposed scalar stop. After progress its new
   stop is one block beyond the first unread row. Clamp either choice
   to complete groups before entering the individual loop. -/
theorem windowResume (start pos stop proposed base stride lane : Nat)
    (size : base + stop < 2^31) (moved : start ≤ pos) (remaining : pos < stop)
    (plan : start < proposed) (group : stride = 16 ∨ stride = 32)
    (aligned : pos % stride = 0) (groups : stop % stride = 0)
    (whole : proposed % stride = 0) (part : lane < 2) :
    let last := min (if pos = start then proposed else pos + 32) stop
    pos + 32 < 2^32 ∧ start + stride ≤ last ∧ pos + stride ≤ last ∧
    last ≤ stop ∧ last % stride = 0 ∧
      (pos + 32 ≤ stop →
        pos + 16 * lane + 16 ≤ stop ∧
        base + pos + 16 * lane + 16 ≤ base + stop ∧ (pos + 32) % stride = 0) := by
  dsimp only
  rcases group with rfl | rfl <;> split <;> omega

/- The OR and increment cannot wrap inside checked task memory. The
   clamped byte position stops after a positive number of whole groups.
   A group is 16 bytes for i32 or 32 for i64. -/
theorem windowStop (pos stop mask stride : BitVec 32)
    (span : mask < 16384) (low : mask &&& (mask + 1) = 0)
    (word : stride = 16 ∨ stride = 32) (wide : stride ≤ mask + 1)
    (aligned : pos &&& (stride - 1) = 0) (rounded : stop &&& (stride - 1) = 0)
    (room : pos < stop) (limit : stop < 0x80000000) :
    let retry := (pos ||| mask) + 1
    let last := if retry < stop then retry else stop
    pos + stride ≤ last ∧ last ≤ stop ∧ last &&& (stride - 1) = 0 ∧
      last ≤ pos + mask + 1 := by
  bv_decide

/- A mixed group expects the next group at its stopping position. Tag
   one requests a short span and tag two requests a long span. Group
   starts are at least 16 bytes apart. Advancing over a homogeneous
   group or a long span makes either earlier tag obsolete. -/
def windowTag (mark pos : Nat) : Nat :=
  if mark = pos + 1 then 1 else if mark = pos + 2 then 2 else 0

theorem windowTagStep (pos stop mark proposed tag : Nat)
    (remaining : pos + 16 ≤ stop) (limit : stop < 2^31)
    (current : mark ≤ pos + 2) (step : pos + 16 ≤ proposed)
    (span : proposed ≤ pos + 16384) (kind : tag = 1 ∨ tag = 2) :
    let next := min proposed stop
    let saved := proposed + tag
    pos + 2 < 2^32 ∧ saved < 2^32 ∧
    windowTag 0 pos = 0 ∧ windowTag mark next = 0 ∧ mark ≤ next + 2 ∧
    (next < stop → saved ≤ next + 2 ∧ windowTag saved next = tag) := by
  dsimp only
  have beyond : mark < min proposed stop := by omega
  have fresh : windowTag 0 pos = 0 := by simp [windowTag]
  have expired : windowTag mark (min proposed stop) = 0 := by
    unfold windowTag
    split
    · omega
    · split <;> omega
  refine ⟨by omega, by omega, fresh, expired, by omega, ?_⟩
  intro more
  unfold windowTag
  split
  · omega
  · split <;> omega

/- A window keeps the byte position and the end of its recent
   activity interval in the high and low halves of the old slot local.
   A fresh interval clears the position without retaining old bits. -/
theorem windowFields (pos deadline : BitVec 32) :
    let packed := (pos.zeroExtend 64 <<< 32) ||| deadline.zeroExtend 64
    (packed >>> 32).truncate 32 = pos ∧ packed.truncate 32 = deadline ∧
      (deadline.zeroExtend 64 >>> 32).truncate 32 = 0 := by
  bv_decide

/- On entry to a mixed group, a nonexpired mark has exactly one of
   two meanings. A long span requires a previous mixed test. -/
theorem windowChoice (mark pos deadline : Nat) (current : mark ≤ pos + 2) :
    (mark ≤ pos ↔ windowTag mark pos = 0) ∧
    (pos < mark ∧ ¬(mark = pos + 1 ∧ deadline ≤ pos) ↔
      windowTag mark pos = 2 ∨ windowTag mark pos = 1 ∧ pos < deadline) := by
  unfold windowTag
  split
  · omega
  · split <;> omega

/- A proposed span is at most 2048 rows, as is the interval after it.
   The deadline is tested on the second miss, including the exact edge. -/
theorem windowDeadline (pos next width row : Nat)
    (limit : pos < 2^31) (span : next ≤ pos + 16384)
    (word : width = 4 ∨ width = 8) :
    next + 2048 * width < 2^32 ∧
    (next + row * width < next + 2048 * width ↔ row < 2048) := by
  rcases word with rfl | rfl <;> omega

/- The retry boundary is tested after a complete group. Continuing
   without hitting it must leave room for another group. -/
theorem windowRetry (row count : Nat) (aligned : row % 4 = 0)
    (full : row + 4 ≤ count) (more : row + 4 < count / 4 * 4)
    (noRetry : (row + 4) % 256 ≠ 0) :
    row + 8 ≤ count ∧ row / 256 = (row + 4) / 256 := by
  omega

/- A failed group test runs one or all remaining complete groups with
   the original guard. Neither choice consumes any of the scalar tail. -/
theorem checkedGroups (row count lane width base : Nat)
    (word : width = 4 ∨ width = 8) (inGroup : lane < 4)
    (full : row + 4 ≤ count) (aligned : row % 4 = 0)
    (fits : base + count * width < 2^31) (rest : Bool) :
    let stop := if rest then count / 4 * 4 else row + 4
    stop % 4 = 0 ∧ row + 4 ≤ stop ∧ stop ≤ count ∧
    base + row * width + lane * width + width ≤ base + stop * width ∧
    base + stop * width < 2^31 := by
  cases rest <;> rcases word with rfl | rfl <;> simp <;> omega

/- A gathered coordinate is one scalar load from a complete SIMD group.
   Its immediate offset is at most 508 bytes for 32 arguments. -/
theorem floatGather (width lanes arity column lane : Nat)
    (layout : (width = 4 ∧ lanes = 4) ∨ (width = 8 ∧ lanes = 2))
    (arityLimit : arity ≤ 32) (arg : column < arity) (row : lane < lanes) :
    let offset := (lane * arity + column) * width
    offset + width ≤ 16 * arity ∧ offset + width ≤ 512 ∧ column + 3 < 35 := by
  have endRow := Nat.mul_le_mul_right arity (show lane + 1 ≤ lanes from row)
  rw [Nat.add_mul, Nat.one_mul] at endRow
  dsimp
  rcases layout with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ <;> omega

/- Simulate the coordinate shuffles on indices of four-byte words. -/
private def shuffle4 (a b : List Nat) (i j k l : Nat) : List Nat :=
  [i,j,k,l].map (fun n => ((a ++ b)[n]?).getD 99)

theorem floatTranspose3 :
    let a := [0,1,2,3]
    let b := [4,5,6,7]
    let c := [8,9,10,11]
    let u := shuffle4 b c 2 3 5 6
    let v := shuffle4 a b 1 2 4 5
    shuffle4 a u 0 3 4 6 = [0,3,6,9] ∧
    shuffle4 v u 0 2 5 7 = [1,4,7,10] ∧
    shuffle4 v c 1 3 4 7 = [2,5,8,11] := by decide

theorem floatTranspose4 :
    let a := [0,1,2,3]
    let b := [4,5,6,7]
    let c := [8,9,10,11]
    let d := [12,13,14,15]
    let ab := shuffle4 a b 0 1 4 5
    let cd := shuffle4 c d 0 1 4 5
    let ef := shuffle4 a b 2 3 6 7
    let gh := shuffle4 c d 2 3 6 7
    shuffle4 ab cd 0 2 4 6 = [0,4,8,12] ∧
    shuffle4 ab cd 1 3 5 7 = [1,5,9,13] ∧
    shuffle4 ef gh 0 2 4 6 = [2,6,10,14] ∧
    shuffle4 ef gh 1 3 5 7 = [3,7,11,15] := by decide

/- The first read can name any field in a block. A complete block fits
   in each row. For the short final block use the individual field index
   instead, so all distinct singleton loads use distinct keys. -/
theorem floatBlockLoad (width lanes arity field row : Nat)
    (layout : (width = 4 ∧ lanes = 4) ∨ (width = 8 ∧ lanes = 2))
    (arityLimit : arity ≤ 32) (arg : field < arity) (inside : row < lanes) :
    let start := field / lanes * lanes
    let key := if start + lanes ≤ arity then start else field
    key < 32 ∧ start ≤ field ∧ field < start + lanes ∧
    (start + lanes ≤ arity →
      (row * arity + start) * width + 16 ≤ (row + 1) * arity * width ∧
      (row * arity + start) * width + 16 ≤ 512) ∧
    (arity < start + lanes → key = field) := by
  have next := Nat.mul_le_mul_right arity (show row + 1 ≤ lanes from inside)
  rw [Nat.add_mul row 1 arity, Nat.one_mul] at next ⊢
  rcases layout with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ <;> dsimp <;> split <;> omega

/- Interleave two adjacent rows at a time. The same second-stage
   shuffles operate directly on two f64 rows, with two words per lane. -/
theorem floatUnpack :
    let a := [0,1,2,3]
    let b := [4,5,6,7]
    let c := [8,9,10,11]
    let d := [12,13,14,15]
    let lo := shuffle4 a b 0 4 1 5
    let hi := shuffle4 a b 2 6 3 7
    let lo' := shuffle4 c d 0 4 1 5
    let hi' := shuffle4 c d 2 6 3 7
    shuffle4 lo lo' 0 1 4 5 = [0,4,8,12] ∧
    shuffle4 lo lo' 2 3 6 7 = [1,5,9,13] ∧
    shuffle4 hi hi' 0 1 4 5 = [2,6,10,14] ∧
    shuffle4 hi hi' 2 3 6 7 = [3,7,11,15] ∧
    shuffle4 a b 0 1 4 5 = [0,1,4,5] ∧
    shuffle4 a b 2 3 6 7 = [2,3,6,7] := by decide

/- Four byte rows widened to i32x4. The low bytes of the four
   result lanes occupy indices 0, 4, 8 and 12 before compression. -/
theorem widenedBytes (pages arity count row lane field : Nat)
    (pageLimit : pages ≤ 32767) (fits : count ≤ pages * 65536 / max 1 arity)
    (full : row + 4 ≤ count) (group : lane < 4) (arg : field < arity) :
    (row + lane) * arity + field < (row + 4) * arity ∧
    (row + 4) * arity ≤ pages * 65536 ∧ row + 4 ≤ (row + 4) * arity ∧
    4 * lane < 16 ∧ (arity = 3 → row * arity + 8 + 4 = (row + 4) * arity) := by
  have bounds := packedRows pages 1 arity count (row + 3)
    pageLimit (by omega) (by simpa using fits) (by omega)
  simp only [Nat.mul_one, show max 1 arity = arity by omega] at bounds
  rw [show row + 3 + 1 = row + 4 by omega] at bounds
  have next := Nat.mul_le_mul_right arity (show row + lane + 1 ≤ row + 4 by omega)
  rw [Nat.add_mul _ 1, Nat.one_mul] at next
  refine ⟨by omega, by omega, by omega, by omega, ?_⟩
  intro three
  subst arity
  omega

/- Zero extension preserves unsigned order when the original comparison
   operates on signed words. An all-ones comparison mask normalizes to
   the same integer in the byte and word lanes. -/
theorem bytePredicate (x y : BitVec 8) :
    ((x.zeroExtend 64).slt (y.zeroExtend 64) = x.ult y) ∧
    ((x.zeroExtend 64).sle (y.zeroExtend 64) = x.ule y) ∧
    ((x.zeroExtend 64 == y.zeroExtend 64) = (x == y)) := by
  bv_decide

theorem byteTruth (p q : Bool) :
    let mask := fun b : Bool => if b then (255 : BitVec 8) else 0
    (mask p &&& mask q = mask (p && q)) ∧ (mask p ||| mask q = mask (p || q)) ∧
    (mask p &&& 1 = if p then 1 else 0) := by
  cases p <;> cases q <;> decide

/- The swizzle reads byte 3*i mod 16 of each 16-byte block. Write
   the source indices chosen by the two six-byte blends, the two
   five-byte selects and the two concatenations. -/
private def triplePosition (field lane : Nat) : Nat :=
  match field with
  | 0 => if lane < 6 then lane else if lane < 11 then 16 + lane else 32 + lane
  | 1 => if lane < 5 then 11 + lane else if lane < 11 then 16 + (lane - 5)
         else 32 + (lane - 5)
  | _ => if lane < 5 then 6 + lane else if lane < 10 then 16 + (6 + lane)
         else 32 + (lane - 10)

theorem tripleSwizzle (field lane : Nat) (column : field < 3) (row : lane < 16) :
    let pos := triplePosition field lane
    pos < 48 ∧ 16 * (pos / 16) + (3 * (pos % 16)) % 16 = 3 * lane + field := by
  have cases : field = 0 ∨ field = 1 ∨ field = 2 := by omega
  rcases cases with rfl | rfl | rfl <;> simp only [triplePosition] <;> split <;>
    first | omega | split <;> omega

/- Original two-shuffle layout. The first shuffle reads the first 32 RGB bytes. In the second
   shuffle, indices 16..31 select bytes from the last vector. -/
theorem byteTriplet (lane field : Nat) (group : lane < 16) (arg : field < 3) :
    (3 * lane + field < 32 ↔ lane < (if field = 2 then 10 else 11)) ∧
    (32 ≤ 3 * lane + field →
      16 ≤ 3 * lane + field - 16 ∧ 3 * lane + field - 16 < 32 ∧
      32 + (3 * lane + field - 16 - 16) = 3 * lane + field) := by
  split <;> omega

/- The two i8x16.shuffle masks read bytes 0..3 or 4..7 of each pair.
   The lane loads use the same byte index for wider rows. -/
theorem packedByte (arity field lane byte : Nat) (arg : field < arity)
    (group : lane < 4) (word : byte < 4) :
    4 * (lane * arity + field) + byte < 16 * arity ∧
    (arity = 2 → 4 * (lane * arity + field) + byte = 8 * lane + 4 * field + byte) := by
  have h := Nat.mul_le_mul_right arity (show lane + 1 ≤ 4 by omega)
  rw [Nat.add_mul, Nat.one_mul] at h
  constructor
  · omega
  · intro two
    subst arity
    omega

/- Narrowing a signed word first to a signed halfword and then to an
   unsigned byte implements exactly the clamp used by the dot path. -/
theorem channelNarrow (x : Int) :
    min 255 (max 0 (min 32767 (max (-32768) x))) = min 255 (max 0 x) := by
  omega

/- Each selected byte is zero-extended using byte 13 of the seed.
   Byte 12 is the low byte of a one in the first seed lane. -/
theorem channelPositions (lane field : Nat) (row : lane < 4) (col : field < 3) :
    let word := 3 * lane + field
    let block := word / 4
    let offset := 16 * block + 4 * (word % 4)
    word < 12 ∧ offset = 4 * word ∧ offset + 4 ≤ 48 ∧
    16 * block + 16 ≤ 48 := by
  dsimp
  omega

private theorem channelTerm (x w : Int) (byte : 0 ≤ x ∧ x ≤ 255)
    (weight : -32768 ≤ w ∧ w ≤ 32767) : -8355840 ≤ x*w ∧ x*w ≤ 8355585 := by
  have lo := Int.mul_le_mul_of_nonneg_left weight.1 byte.1
  have hi := Int.mul_le_mul_of_nonneg_left weight.2 byte.1
  omega

/- Both signed dots and their sum fit an i32 before the existing
   range-checked shift. Reassociation introduces no overflow. -/
theorem channelDots (a b c x y z k : Int)
    (ha : 0 ≤ a ∧ a ≤ 255) (hb : 0 ≤ b ∧ b ≤ 255) (hc : 0 ≤ c ∧ c ≤ 255)
    (hx : -32768 ≤ x ∧ x ≤ 32767) (hy : -32768 ≤ y ∧ y ≤ 32767)
    (hz : -32768 ≤ z ∧ z ≤ 32767) (hk : -32768 ≤ k ∧ k ≤ 32767) :
    let left := a*x + b*y
    let right := c*z + 1*k
    (-2^31) ≤ left ∧ left < 2^31 ∧ -2^31 ≤ right ∧ right < 2^31 ∧
    (-2^31) ≤ left + right ∧ left + right < 2^31 ∧
    left + right = a*x + b*y + c*z + k := by
  have l := channelTerm a x ha hx
  have m := channelTerm b y hb hy
  have r := channelTerm c z hc hz
  dsimp
  omega

/- Each load covers four byte triples. In the last block select the
   high twelve bytes, so the load stops exactly at the group end. -/
theorem byteDotLoad (row field : Nat) (hr : row < 16) (hf : field < 3) :
    let start := min (12 * (row / 4)) 32
    let index := (if row / 4 = 3 then 4 else 0) + 3 * (row % 4) + field
    start + 16 ≤ 48 ∧ index < 16 ∧ start + index = 3 * row + field := by
  dsimp
  split <;> omega

/- The compiler bound permits packing the unbiased sums before the
   halfword add. Neither saturation nor modular addition changes a lane.
   The final byte bound is the one required for every SIMD byte map. -/
theorem byteDotBias (a b c x y z bias shift : Nat)
    (ha : a ≤ 255) (hb : b ≤ 255) (hc : c ≤ 255)
    (limit : 255 * (x + y + z) + bias ≤ 65535)
    (fits : (a*x + b*y + c*z + bias) >>> shift ≤ 255) :
    let dot := a*x + b*y + c*z
    let packed := (min 65535 dot + bias) % 65536
    dot ≤ 65535 ∧ packed = dot + bias ∧
    min 255 (packed >>> shift) = (dot + bias) >>> shift := by
  have ax := Nat.mul_le_mul_right x ha
  have by' := Nat.mul_le_mul_right y hb
  have cz := Nat.mul_le_mul_right z hc
  rw [Nat.mul_add, Nat.mul_add] at limit
  have bound : a*x + b*y + c*z + bias < 65536 := by omega
  have exactDot : a*x + b*y + c*z ≤ 65535 := by omega
  dsimp
  rw [Nat.min_eq_right exactDot, Nat.mod_eq_of_lt bound, Nat.min_eq_right fits]
  exact ⟨exactDot, rfl, rfl⟩

/- For four i32 triples, read column k starting at offsets 4*k and
   24+4*k. Taking the first and last word from each load recovers the
   column in row order. Both full loads are inside the checked group. -/
theorem tripleColumn (field lane byte : Nat)
    (column : field < 3) (row : lane < 4) (inside : byte < 4) :
    let start := 4 * field + 24 * (lane / 2)
    let mask := 16 * (lane / 2) + 12 * (lane % 2) + byte
    start + 16 ≤ 48 ∧ mask < 32 ∧ mask / 16 = lane / 2 ∧
    start + mask % 16 = 4 * (3 * lane + field) + byte := by
  dsimp
  omega

/- Three consecutive v128 loads contain two triples in row order.
   Each shuffle picks one eight-byte half from each of two loads. -/
theorem pairShuffle (field lane byte : Nat)
    (column : field < 3) (row : lane < 2) (inside : byte < 8) :
    let lo := if field = 2 then 16 else 0
    let hi := if field = 0 then 16 else 32
    let index := if field = 1 then 8 + 8 * lane + byte else 24 * lane + byte
    let source := if index < 16 then lo + index else hi + (index - 16)
    source = 8 * (3 * lane + field) + byte ∧ source < 48 := by
  dsimp
  split <;> split <;> split <;> omega

/- A four-pixel store stays within the checked frame. Every active
   lane and the row number fit the nonnegative range used by wr_node. -/
theorem pixelGroup (pages width height x y : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (row : y < height) (full : x + 4 ≤ width) :
    4 * (y * width + x) + 16 ≤ pages * 65536 ∧
    x + 3 < 2^29 ∧ y < 2^29 ∧ pages * 65536 < 2^31 := by
  have last := Nat.mul_le_mul_right width row
  rw [Nat.succ_mul, Nat.mul_comm height width] at last
  have low := Nat.mul_le_mul_left y (show 1 ≤ width by omega)
  rw [Nat.mul_one] at low
  omega

/- A row in the rendered prefix precedes the cache. The final rows
   can be overwritten in order once the cache is no longer read. -/
theorem columnCache (pages width height x y saved index : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (active : y < height - saved) (slot : index < saved) (full : x + 4 ≤ width) :
    let base := (height - saved) * width
    let start := (height - saved + index) * width
    4 * ((y + 1) * width) ≤ 4 * base ∧
    base ≤ start ∧
    4 * (start + x) + 16 ≤ 4 * (start + width) ∧
    4 * (start + width) ≤ pages * 65536 ∧ pages * 65536 < 2^31 := by
  have prefixEnd := Nat.mul_le_mul_right width active
  rw [Nat.succ_eq_add_one] at prefixEnd
  have first := Nat.mul_le_mul_right width (Nat.le_add_right (height - saved) index)
  have last := Nat.mul_le_mul_right width
    (show height - saved + index + 1 ≤ height by omega)
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm height width] at last
  dsimp
  omega

/- The paired loop processes either one or four vectors. At every
   displacement the final row reads exactly the vector it replaces.
   The next unread address and the suffix stay outside that store. -/
theorem pairedRow (pages width height stopX x groups lane : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (active : 8 ≤ height) (short : stopX ≤ width) (limit : stopX ≤ 32768)
    (size : groups = 1 ∨ groups = 4) (full : x + 4 * groups ≤ stopX)
    (inside : lane < groups) :
    let base := (height - 1) * width
    let cursor := 4 * (base + x)
    let stop := 4 * (base + stopX)
    4 * ((height - 1) * width + (x + 4 * lane)) = cursor + 16 * lane ∧
    cursor + 16 * lane + 16 = cursor + 16 * (lane + 1) ∧
    cursor + 16 * (lane + 1) ≤ cursor + 16 * groups ∧
    cursor + 16 * groups ≤ stop ∧ stop ≤ pages * 65536 ∧
    stop - 4 * base ≤ 131072 ∧ 16 * lane ≤ 48 ∧ pages * 65536 < 2^31 := by
  have last := Nat.mul_le_mul_right width (show height - 1 + 1 ≤ height by omega)
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm height width] at last
  dsimp
  omega

/- Fix the other arguments of a pixel expression. A pure node can
   stop varying once all of its operands (including a select test)
   have stopped. A missing operand can be modeled by a constant. -/
def steady (f : Nat → Int) (start : Nat) : Prop :=
  ∀ x y : Nat, start ≤ x → start ≤ y → f x = f y

theorem steadyOperation (op : Int → Int → Int → Int) (a b c : Nat → Int)
    (i j k : Nat) (ha : steady a i) (hb : steady b j) (hc : steady c k) :
    steady (fun x => op (a x) (b x) (c x)) (max (max i j) k) := by
  intro x y hx hy
  dsimp
  rw [ha x y (by omega) (by omega), hb x y (by omega) (by omega),
      hc x y (by omega) (by omega)]

/- The upper bound alone is insufficient when b also uses x. -/
theorem steadyMinimum (b : Nat → Int) (start : Nat) (upper : Int)
    (bounded : ∀ x, b x ≤ upper) (fixed : steady b start) :
    steady (fun x => min (x : Int) (b x)) (max start upper.toNat) := by
  intro x y hx hy
  have left := bounded x
  have right := bounded y
  have eq := fixed x y (by omega) (by omega)
  dsimp
  omega

theorem prefixMinimum (x stopX : Nat) (b : Int) (inside : x < stopX)
    (lower : (stopX : Int) - 1 ≤ b) : min (x : Int) b = x := by
  omega

/- Each supported operation on an i32x4 row is pointwise. A shift's
   count and any frame constants are also uniform across the lanes.
   Shared nodes can be read again at their already established value. -/
inductive RowExpr where
  | input (slot : Nat)
  | binary (op : BitVec 32 → BitVec 32 → BitVec 32) (a b : RowExpr)

def RowExpr.word (get : Nat → BitVec 32) : RowExpr → BitVec 32
  | .input slot => get slot
  | .binary op a b => op (a.word get) (b.word get)

def RowExpr.lanes (get : Nat → Fin 4 → BitVec 32) : RowExpr → Fin 4 → BitVec 32
  | .input slot => get slot
  | .binary op a b => fun i => op (a.lanes get i) (b.lanes get i)

theorem broadcastRow (e : RowExpr) (get : Nat → Fin 4 → BitVec 32)
    (uniform : ∀ slot i, get slot i = get slot 0) (lane : Fin 4) :
    e.lanes get lane = e.word (fun slot => get slot 0) := by
  induction e with
  | input slot => exact uniform slot lane
  | binary op a b left right =>
    simp only [RowExpr.lanes, RowExpr.word, left, right]

/- The last evaluated lane is in the steady region even if its
   beginning is not aligned to a group boundary. -/
theorem spanSeed (f : Nat → Int) (start x : Nat) (fixed : steady f start)
    (after : (start / 4 + 1) * 4 ≤ x) :
    f ((start / 4 + 1) * 4 - 1) = f x := by
  exact fixed _ _ (by omega) (by omega)

/- The height cap includes the first steady row. At every column, a
   later row has the same value as the initialized source. -/
theorem rowSeed (f : Nat → Nat → Int) (start rows x i : Nat)
    (fixed : ∀ col, steady (f col) start) :
    f x (start+i) = f x (start+rows+i) := by
  exact fixed x _ _ (by omega) (by omega)

/- The source begins at row start. The first copy has one initialized
   row. Writing the smaller of that span and the unfilled space copies
   whole rows, always from initialized memory. All byte addresses are
   bounded by the original checked frame, including an unequal last step. -/
theorem rowCopy (pages width height start rows : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (positive : 0 < width) (ready : 0 < rows) (room : start + rows < height) :
    let stride := 4 * width
    let src := start * stride
    let dst := (start + rows) * stride
    let last := height * stride
    let size := min (dst - src) (last - dst)
    let count := min rows (height - (start + rows))
    src = dst - rows * stride ∧ size = count * stride ∧
    0 < size ∧ src + size ≤ dst ∧ dst + size ≤ last ∧ last < 2^32 ∧
    dst + size = (start + (rows + count)) * stride ∧
    (rows + count = 2 * rows ∨ start + (rows + count) = height) := by
  let stride := 4 * width
  let tail := height - (start + rows)
  have multiple : (start + rows) * stride = start * stride + rows * stride := Nat.add_mul _ _ _
  have remaining : height * stride = (start + rows) * stride + tail * stride := by
    rw [← Nat.add_mul, show start + rows + tail = height by unfold tail; omega]
  have bound : height * stride ≤ pages * 65536 := by
    unfold stride
    rw [Nat.mul_left_comm, Nat.mul_comm height width]
    omega
  have init := Nat.mul_pos ready (show 0 < stride by unfold stride; omega)
  have rest := Nat.mul_pos (show 0 < tail by unfold tail; omega) (show 0 < stride by unfold stride; omega)
  have small : min (rows * stride) (tail * stride) = min rows tail * stride := by
    rcases Nat.le_total rows tail with h | h
    · rw [Nat.min_eq_left h, Nat.min_eq_left (Nat.mul_le_mul_right stride h)]
    · rw [Nat.min_eq_right h, Nat.min_eq_right (Nat.mul_le_mul_right stride h)]
  have advance : (start + (rows + min rows tail)) * stride =
      (start + rows) * stride + min rows tail * stride := by rw [← Nat.add_assoc, Nat.add_mul (start+rows)]
  dsimp only
  unfold tail stride at *
  omega

/- The ready span is measured from the first steady row. The loop
   starts with one such row, doubles while possible and stops when full. -/
def readyRows (total : Nat) : Nat → Nat
  | 0 => 1
  | steps + 1 =>
    let ready := readyRows total steps
    ready + min ready (total - ready)

theorem readyRowsSize (total steps : Nat) (positive : 0 < total) :
    readyRows total steps = min total (2^steps) := by
  induction steps with
  | zero =>
    rw [readyRows, Nat.pow_zero]
    omega
  | succ k ih =>
    rw [readyRows, ih, Nat.pow_succ]
    omega

theorem rowCopyLimit (pages width height start : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (positive : 0 < width) (row : start < height) :
    readyRows (height - start) 29 = height - start := by
  have size := Nat.le_mul_of_pos_left height positive
  rw [readyRowsSize _ _ (by omega)]
  omega

/- The steady suffix starts immediately after the computed prefix.
   Each full step stores two adjacent vectors, then the remaining
   zero to seven pixels take one lane store each. -/
theorem spanPartition (width stopX : Nat) (room : stopX < width) :
    let groups := (width - stopX) / 8
    let rest := (width - stopX) % 8
    rest ≤ 7 ∧ stopX + groups * 8 + rest = width ∧
    (∀ g < groups, stopX + g * 8 + 8 ≤ width) ∧
    (∀ i < rest, stopX + groups * 8 + i < width) := by
  dsimp
  refine ⟨by omega, by omega, ?_, ?_⟩
  · intro g hg
    omega
  · intro i hi
    omega

/- The end computed from the destination and the remaining width is
   the next row's start. The lookahead cannot wrap. A group or a
   single word advances exactly to the first byte it did not store. -/
theorem spanAdvance (pages width height y stopX x : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (row : y < height) (start : stopX ≤ x) (inside : x ≤ width) :
    let base := 4 * (y * width + stopX)
    let stop := base + 4 * (width - stopX)
    let cursor := 4 * (y * width + x)
    stop = 4 * ((y + 1) * width) ∧ stop ≤ pages * 65536 ∧
    cursor + 32 < 2^32 ∧
    (cursor + 32 ≤ stop ↔ x + 8 ≤ width) ∧
    cursor + 16 + 16 = 4 * (y * width + (x + 8)) ∧
    (cursor < stop → cursor + 4 ≤ stop ∧ cursor + 4 = 4 * (y * width + (x + 1))) := by
  have last := Nat.mul_le_mul_right width row
  rw [Nat.succ_mul, Nat.mul_comm height width] at last
  dsimp
  rw [Nat.add_mul y 1 width, Nat.one_mul]
  omega

/- In the previous overlapping fill, at most four words remain. The last
   vector covers the gap even when it overlaps earlier copies.
   The loop test may add 64 to a valid cursor without u32 wrap. -/
theorem spanEnd (pages width height y stopX cursor : Nat)
    (pageLimit : pages ≤ 32767) (fits : width * height ≤ pages * 16384)
    (row : y < height) (room : stopX + 4 ≤ width)
    (inside : cursor ≤ width) (tail : width ≤ cursor + 4) :
    let stop := 4 * (y * width + width)
    4 * (y * width + stopX) ≤ stop - 16 ∧
    stop - 16 ≤ 4 * (y * width + cursor) ∧
    stop - 16 + 16 = stop ∧ stop ≤ pages * 65536 ∧
    4 * (y * width + cursor) + 64 < 2^32 := by
  have last := Nat.mul_le_mul_right width row
  rw [Nat.succ_mul, Nat.mul_comm height width] at last
  dsimp
  omega

/- Each 32-bit word holds a u16 value in its low half and zero in
   its high half. Saturating subtraction on the two halves equals
   a signed subtraction followed by a clamp to zero. -/
theorem saturatedHalves (a b : Nat) (ha : a < 65536) (hb : b < 65536) :
    ((a % 65536 - b % 65536 + 65536 * (a / 65536 - b / 65536) : Nat) : Int) =
      max 0 ((a : Int) - b) := by
  omega

/- Model each vector addition modulo 2^32. Moving an offset to the
   row before a logical shift preserves the bits selected by mask. -/
theorem maskedOffset (x y t k mask : Nat) (shift : k < 32)
    (kept : mask < 2^(32-k)) :
    (((((x + y) % 2^32) >>> k) + t) % 2^32 &&& mask) =
    ((((x + ((y + (t * 2^k) % 2^32) % 2^32)) % 2^32) >>> k) &&& mask) := by
  have factor : 2^32 = 2^k * 2^(32-k) := by
    rw [← Nat.pow_add, Nat.add_sub_of_le (by omega : k ≤ 32)]
  have div : 2^(32-k) ∣ 2^32 := ⟨2^k, by rw [Nat.mul_comm, ← factor]⟩
  have low (n : Nat) : n &&& mask = (n % 2^(32-k)) &&& mask := by
    have eq := Nat.and_mod_two_pow (a := n) (b := mask) (n := 32-k)
    rw [Nat.mod_eq_of_lt kept, Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt Nat.and_le_right kept)] at eq
    exact eq
  have quotient (n : Nat) : ((n % 2^32) >>> k) = (n / 2^k) % 2^(32-k) := by
    rw [Nat.shiftRight_eq_div_pow, factor, Nat.mod_mul_right_div_self]
  rw [Nat.add_mod_mod, ← Nat.add_assoc, Nat.add_mod_mod, quotient, quotient,
      Nat.add_mul_div_right _ _ (Nat.two_pow_pos k)]
  rw [low, Nat.mod_mod_of_dvd _ div, Nat.mod_add_mod]

/- Separate output follows every complete input row. The emitter checks
   capacity divided by arity + 1 before computing byte offsets. This also
   covers zero-argument maps and a group ending at the last byte. -/
theorem separateMap (arity width pages count row lanes : Nat)
    (positive : 0 < width) (limit : pages ≤ 32767)
    (fits : count ≤ (pages * 65536 / width) / (arity + 1))
    (group : row + lanes ≤ count) :
    let output := count * arity * width
    (row + lanes) * arity * width ≤ output ∧
    output ≤ output + row * width ∧
    output + (row + lanes) * width ≤ pages * 65536 ∧
    output + count * width < 2^31 := by
  have elements := (Nat.le_div_iff_mul_le (Nat.succ_pos arity)).mp fits
  have bytes := (Nat.le_div_iff_mul_le positive).mp elements
  rw [Nat.mul_succ, Nat.add_mul] at bytes
  have inputs := Nat.mul_le_mul_right width (Nat.mul_le_mul_right arity group)
  have outputs := Nat.mul_le_mul_right width group
  dsimp
  omega

end WasmChunks
