import Init

/- A model for findbyte over a checked slice. The result of a miss is
   the exclusive end. Byte ordering is increasing within every vector. -/
namespace ByteScan

abbrev Byte := BitVec 8
abbrev Register := BitVec 32

/- A validated byte times 0x01010101 fits exactly in a 32-bit word.
   Each byte copied by the word shuffle is the original needle. -/
theorem broadcast (key : Nat) (valid : key ≤ 255) :
    let word := key * 16843009
    word < 4294967296 ∧ word % 256 = key ∧ (word / 256) % 256 = key ∧
    (word / 65536) % 256 = key ∧ word / 16777216 = key := by
  dsimp only
  have one : key * 16843009 / 256 = key * 65793 := by omega
  have two : key * 16843009 / 65536 = key * 257 := by omega
  rw [one,two]
  omega

def eqLane (needle x : Byte) : Byte := if x = needle then 255 else 0

theorem absent (n x : Byte) : eqLane n x = 0#8 ↔ x ≠ n := by
  by_cases h : x = n <;> simp [eqLane,h]

theorem combined (n a b c d : Byte) :
    ((eqLane n a ||| eqLane n b) ||| (eqLane n c ||| eqLane n d)) = 0#8 ↔
    (a ≠ n ∧ b ≠ n) ∧ (c ≠ n ∧ d ≠ n) := by
  simp only [BitVec.or_eq_zero_iff,absent]

/- SHRN keeps the high nibble of the low byte and the low nibble of
   the high byte. Each matching input therefore contributes four bits. -/
theorem nibbles (n a b : Byte) :
    BitVec.extractLsb' 4 8 (eqLane n b ++ eqLane n a) =
    ((if a=n then 15 else 0) ||| (if b=n then 240 else 0)) := by
  by_cases ha : a=n <;> by_cases hb : b=n <;>
    simp only [eqLane,ha,hb,ite_true,ite_false] <;> decide

def trailing (bits : Nat) (n : Byte) : List Byte → Nat
  | [] => 0
  | x::xs => if x=n then 0 else bits + trailing bits n xs

theorem first_bit (bits : Nat) (n : Byte) (xs : List Byte) :
    trailing bits n xs = bits * xs.idxOf n := by
  induction xs with
  | nil => simp [trailing]
  | cons x xs ih =>
    rw [trailing,List.idxOf_cons,ih]
    by_cases h : x=n <;> simp [h,Nat.mul_add,Nat.add_comm]

theorem arm_offset (n : Byte) (xs : List Byte) :
    trailing 4 n xs / 4 = xs.idxOf n := by rw [first_bit]; omega

theorem x86_offset (n : Byte) (xs : List Byte) :
    trailing 1 n xs = xs.idxOf n := by rw [first_bit,Nat.one_mul]

theorem filter (n : Byte) (a b c d : List Byte) :
    n ∉ (a++b++c++d) ↔ (n ∉ a ∧ n ∉ b) ∧ (n ∉ c ∧ n ∉ d) := by
  simp only [List.mem_append,not_or]
  exact ⟨fun h => ⟨h.1.1,h.1.2,h.2⟩,fun h => ⟨⟨h.1,h.2.1⟩,h.2.2⟩⟩

/- Complete groups may be skipped only on an empty mask. A hit
   resolves the first lane in address order, even for multiple matches.
   At a short tail or a phase boundary use a direct search. -/
def grouped (n : Byte) (width : Nat) : Nat → List Byte → Nat
  | 0,xs => xs.idxOf n
  | fuel+1,xs =>
    if width ≤ xs.length then
      if n ∈ xs.take width then trailing 1 n (xs.take width)
      else width + grouped n width fuel (xs.drop width)
    else xs.idxOf n

theorem ordered (n : Byte) (width fuel : Nat) (xs : List Byte) :
    grouped n width fuel xs = xs.idxOf n := by
  induction fuel generalizing xs with
  | zero => rfl
  | succ fuel ih =>
    rw [grouped]
    split
    · rename_i enough
      have h := List.idxOf_append (a:=n) (l₁:=xs.take width) (l₂:=xs.drop width)
      rw [List.take_append_drop,List.length_take,Nat.min_eq_left enough] at h
      rw [x86_offset,ih,h,Nat.add_comm width]
    · rfl

theorem bounds (base count width lane cap : Nat)
    (range : base+count ≤ cap) (room : width ≤ count) (index : lane < width) :
    base+lane < cap ∧ base+width+(count-width) = base+count := by omega

theorem prefix_len (total : Nat) (long : 131072 ≤ total) :
    1024+(total-1024) = total ∧ 128 ≤ total-1024 := by omega

/- After 16+1024 bytes with no match, a round-down to 64-byte alignment
   can scan a small part of the checked prefix again. -/
def aligned (addr : Nat) := 1040 - (addr+1040)%64

theorem alignment (addr : Nat) :
    977 ≤ aligned addr ∧ aligned addr ≤ 1040 ∧ (addr + aligned addr)%64 = 0 := by
  unfold aligned
  omega

theorem rewind (xs : List Byte) (n : Byte) (k : Nat) (room : 1040 ≤ xs.length)
    (miss : n ∉ xs.take 1040) (early : k ≤ 1040) :
    k + (xs.drop k).idxOf n = xs.idxOf n := by
  have ok : n ∉ xs.take k := by
    intro hit
    apply miss
    apply List.mem_of_mem_take (i:=k)
    rwa [List.take_take,Nat.min_eq_left early]
  have h := List.idxOf_append (a:=n) (l₁:=xs.take k) (l₂:=xs.drop k)
  rw [List.take_append_drop,ite_eq_right ok,List.length_take,Nat.min_eq_left (by omega)] at h
  omega

theorem long_result (xs : List Byte) (n : Byte) (addr start fuel : Nat)
    (room : 1040 ≤ xs.length) (miss : n ∉ xs.take 1040) :
    start + aligned addr + grouped n 128 fuel (xs.drop (aligned addr)) = start + xs.idxOf n := by
  rw [ordered,Nat.add_assoc,rewind xs n _ room miss (alignment addr).2.1]

theorem result_range (xs : List Byte) (start width fuel : Nat) (n : Byte) :
    let offset := start + grouped n width fuel xs
    start ≤ offset ∧ offset ≤ start + xs.length ∧ (offset < start + xs.length ↔ n ∈ xs) := by
  dsimp only
  rw [ordered,Nat.add_lt_add_iff_left,List.idxOf_lt_length_iff]
  exact ⟨Nat.le_add_right _ _,Nat.add_le_add_left List.idxOf_le_length _,Iff.rfl⟩

/- The shared x86 check tests the required bits in the complement.
   The low-byte tests use masks with no bits above bit seven. -/
theorem required_bits (x mask : Register) :
    (~~~x) &&& mask = 0 ↔ x &&& mask = mask := by
  constructor <;> intro h <;> apply BitVec.eq_of_getLsbD_eq <;> intro i hi <;>
    have bit := congrArg (fun r : Register => r.getLsbD i) h <;>
    simp only [BitVec.getLsbD_and, BitVec.getLsbD_not, decide_eq_true hi] at bit ⊢ <;>
    cases hx : x.getLsbD i <;> cases hm : mask.getLsbD i <;> simp_all

def vectorState (maxLeaf : Nat) (features : Register) : Prop :=
  7 ≤ maxLeaf ∧ features &&& 0x18000000 = 0x18000000

def useWide (maxLeaf : Nat) (features state ext : Register) : Prop :=
  vectorState maxLeaf features ∧ state &&& 6 = 6 ∧ ext &&& 32 ≠ 0

theorem before_xgetbv (maxLeaf : Nat) (f : Register) (ok : vectorState maxLeaf f) :
    7 ≤ maxLeaf ∧ f.getLsbD 27 = true ∧ f.getLsbD 28 = true := by
  refine ⟨ok.1,?_,?_⟩
  · have h := congrArg (fun x : Register => x.getLsbD 27) ok.2
    simpa using h
  · have h := congrArg (fun x : Register => x.getLsbD 28) ok.2
    simpa using h

theorem before_avx (maxLeaf : Nat) (f state ext : Register)
    (ok : useWide maxLeaf f state ext) :
    vectorState maxLeaf f ∧ state.getLsbD 1 = true ∧ state.getLsbD 2 = true ∧
    ext.getLsbD 5 = true := by
  refine ⟨ok.1,?_,?_,?_⟩
  · have h := congrArg (fun x : Register => x.getLsbD 1) ok.2.1
    simpa using h
  · have h := congrArg (fun x : Register => x.getLsbD 2) ok.2.1
    simpa using h
  · apply Classical.byContradiction
    intro fail
    apply ok.2.2
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    by_cases bit : i=5
    · subst i
      simpa using fail
    · simp [show (32 : Register) = BitVec.twoPow 32 5 by decide,Ne.symm bit]

/- The cached scanner processes a 64-byte prefix. The earlier 1040-byte
   result above still applies to the archived scanner. -/
def umax (a b : Byte) := if a.toNat < b.toNat then b else a

theorem maximum (needle a b c d : Byte) :
    umax (umax (eqLane needle a) (eqLane needle b))
        (umax (eqLane needle c) (eqLane needle d)) =
    ((eqLane needle a ||| eqLane needle b) ||| (eqLane needle c ||| eqLane needle d)) := by
  by_cases ha : a=needle <;> by_cases hb : b=needle <;>
    by_cases hc : c=needle <;> by_cases hd : d=needle <;>
    simp only [eqLane,ha,hb,hc,hd,ite_true,ite_false] <;> decide

theorem resolve (n : Byte) (a b c d : List Byte)
    (na : a.length = 32) (nb : b.length = 32) (nc : c.length = 32) :
    (a ++ (b ++ (c ++ d))).idxOf n =
    (if n ∈ a then trailing 1 n a
     else if n ∈ b then 32 + trailing 1 n b
     else if n ∈ c then 64 + trailing 1 n c
     else 96 + trailing 1 n d) := by
  simp only [List.idxOf_append,x86_offset,na,nb,nc]
  by_cases ha : n ∈ a <;> by_cases hb : n ∈ b <;> by_cases hc : n ∈ c <;>
    simp only [ha,hb,hc,ite_true,ite_false] <;> omega

def restart (addr : Nat) := 64 - (addr+64)%64

theorem first_group (addr size : Nat) (long : 256 ≤ size) :
    1 ≤ restart addr ∧ restart addr ≤ 64 ∧
    (addr + restart addr)%64 = 0 ∧ restart addr + 128 ≤ size := by
  unfold restart
  omega

theorem after_prefix (xs : List Byte) (n : Byte) (known start : Nat)
    (room : known ≤ xs.length) (miss : n ∉ xs.take known) (earlier : start ≤ known) :
    start + (xs.drop start).idxOf n = xs.idxOf n := by
  have ok : n ∉ xs.take start := by
    intro hit
    apply miss
    apply List.mem_of_mem_take (i:=start)
    rwa [List.take_take,Nat.min_eq_left earlier]
  have h := List.idxOf_append (a:=n) (l₁:=xs.take start) (l₂:=xs.drop start)
  rw [List.take_append_drop,ite_eq_right ok,List.length_take,Nat.min_eq_left (by omega)] at h
  omega

/- After two empty groups, one more unaligned group fits. Keeping
   the cursor at 128 for dispatch also fits a full wide group. -/
theorem third_group (xs : List Byte) (n : Byte) (fuel : Nat)
    (room : 256 ≤ xs.length) (miss : n ∉ xs.take 128) :
    128 + 64 ≤ xs.length ∧ 128 + 128 ≤ xs.length ∧
    128 + grouped n 64 1 (xs.drop 128) = xs.idxOf n ∧
    128 + grouped n 128 fuel (xs.drop 128) = xs.idxOf n := by
  rw [ordered,ordered]
  have h := after_prefix xs n 128 128 (by omega) miss (by omega)
  exact ⟨by omega, room, h, h⟩

theorem restart_result (xs : List Byte) (n : Byte) (addr fuel : Nat)
    (room : 256 ≤ xs.length) (miss : n ∉ xs.take 64) :
    restart addr + grouped n 128 fuel (xs.drop (restart addr)) = xs.idxOf n := by
  rw [ordered]
  exact after_prefix xs n 64 _ (by omega) miss (first_group _ _ room).2.1

theorem double_group (cursor size : Nat) (large : 256 ≤ size)
    (ok : cursor ≤ size - 128 - 128) :
    cursor + 128 ≤ size - 128 ∧ cursor + 256 ≤ size ∧
    (cursor + 256 > size - 128 - 128 → size - (cursor + 256) < 256) := by
  omega

/- The last unaligned group ends exactly at the limit. Its overlap is
   a prefix previously checked in full, including both sides of a pair. -/
theorem final_group (xs : List Byte) (n : Byte) (cursor : Nat)
    (size : 256 ≤ xs.length) (few : xs.length-128 < cursor)
    (left : cursor < xs.length) (miss : n ∉ xs.take cursor) :
    let k := xs.length - 128
    k < cursor ∧ k + 128 = xs.length ∧
    k + trailing 1 n (xs.drop k) = xs.idxOf n := by
  dsimp only
  rw [x86_offset]
  exact ⟨few,by omega,after_prefix xs n cursor _ (by omega) miss (by omega)⟩

/- After an empty 64-byte prefix, SSE2 may back up by at most 15
   bytes. The group filter restarts only within that prefix. -/
def narrowStart (addr : Nat) := 64 - (addr + 64) % 16

theorem narrow_start (addr size : Nat) (room : 256 ≤ size) :
    49 ≤ narrowStart addr ∧ narrowStart addr ≤ 64 ∧
    (addr + narrowStart addr) % 16 = 0 ∧ narrowStart addr + 64 ≤ size := by
  unfold narrowStart
  omega

theorem narrow_result (xs : List Byte) (n : Byte) (addr fuel : Nat)
    (room : 256 ≤ xs.length) (miss : n ∉ xs.take 64) :
    narrowStart addr + grouped n 64 fuel (xs.drop (narrowStart addr)) = xs.idxOf n := by
  rw [ordered]
  exact after_prefix xs n 64 _ (by omega) miss (narrow_start _ _ room).2.1

/- Before classification a second 64-byte miss permits both
   restarts. Alignment stays inside the known prefix. The first
   complete group still fits even at the minimum eligible length. -/
theorem second_restart (xs : List Byte) (n : Byte) (addr fuel : Nat)
    (room : 256 ≤ xs.length) (miss : n ∉ xs.take 128) :
    let a := 128 - (addr+128)%16
    let b := 128 - (addr+128)%64
    113 ≤ a ∧ (addr+a)%16 = 0 ∧ a+64 ≤ xs.length ∧
    65 ≤ b ∧ (addr+b)%64 = 0 ∧ b+128 ≤ xs.length ∧
    a + grouped n 64 fuel (xs.drop a) = xs.idxOf n ∧
    b + grouped n 128 fuel (xs.drop b) = xs.idxOf n ∧
    (8192-128 ≤ xs.length-128 ↔ 8192 ≤ xs.length) ∧
    (131073-128 ≤ xs.length-128 ↔ 131072 < xs.length) := by
  dsimp only
  rw [ordered, ordered]
  refine ⟨by omega, by omega, by omega, by omega, by omega, by omega, ?_, ?_, by omega, by omega⟩
  · exact after_prefix xs n 128 _ (by omega) miss (by omega)
  · exact after_prefix xs n 128 _ (by omega) miss (by omega)

/- After a third empty group, align within it. The first complete
   narrow group fits even at the minimum length of 256 bytes. -/
theorem third_restart (xs : List Byte) (n : Byte) (addr fuel : Nat)
    (room : 256 ≤ xs.length) (miss : n ∉ xs.take 192) :
    let cursor := 192 - (addr+192)%16
    177 ≤ cursor ∧ cursor ≤ 192 ∧ (addr+cursor)%16 = 0 ∧
    cursor + 64 ≤ xs.length ∧
    cursor + grouped n 64 fuel (xs.drop cursor) = xs.idxOf n := by
  dsimp only
  rw [ordered]
  exact ⟨by omega, by omega, by omega, by omega,
    after_prefix xs n 192 _ (by omega) miss (by omega)⟩

/- The two conditional moves select the same end and restart marker
   as the length decision. The unmodified key cannot name an end. -/
theorem scan_end (addr size limit key : Nat) (room : 256 ≤ size)
    (minimum : 8192 ≤ limit) (valid : key ≤ 255) :
    let large := limit - 192 ≤ size - 192
    let saved := if large then addr + size else key
    let left := if large then 2048 - 192 else size - 192
    (255 < saved ↔ limit ≤ size) ∧
    addr + 192 + left = addr + (if limit ≤ size then 2048 else size) ∧
    64 ≤ left ∧ 192 + left ≤ size := by
  dsimp only
  split <;> split <;> omega

/- A fresh long search uses a temporary limit 2048 bytes from the
   slice start. The cursor is rounded down inside the known miss. -/
theorem probe_window (addr size : Nat) (long : 8192 ≤ size) :
    let start := 192 - (addr+192)%16
    let stop := start + 29*64
    255 < addr+size ∧
    (∀ i, start+i*64 ≤ 2048-64 ↔ i < 29) ∧
    2033 ≤ stop ∧ stop ≤ 2048 ∧
    (addr+size)-(addr+stop) = size-stop ∧ 128 ≤ size-stop := by
  dsimp only
  refine ⟨by omega, ?_, by omega, by omega, by omega, by omega⟩
  intro i
  omega

/- A hit in a complete prefix group makes the shorter limit sufficient
   for the ordered rescan. No match in the suffix can precede it. -/
theorem probe_hit (xs : List Byte) (n : Byte) (cursor fuel : Nat)
    (long : 8192 ≤ xs.length) (fits : cursor+64 ≤ 2048)
    (miss : n ∉ xs.take cursor) (hit : n ∈ xs.take 2048) :
    cursor + grouped n 16 fuel ((xs.take 2048).drop cursor) = xs.idxOf n := by
  have h := List.idxOf_append (a:=n) (l₁:=xs.take 2048) (l₂:=xs.drop 2048)
  rw [List.take_append_drop, ite_eq_left hit] at h
  have before : n ∉ (xs.take 2048).take cursor := by
    rwa [List.take_take,Nat.min_eq_left (by omega)]
  rw [ordered,h]
  exact after_prefix _ n cursor cursor (by rw [List.length_take]; omega) before (by omega)

/- After 29 empty aligned groups, the SSE2 and AVX2 loops may each align
   within the extended miss and still test a complete group. -/
theorem probe_resume (xs : List Byte) (n : Byte) (addr stop fuel : Nat)
    (long : 8192 ≤ xs.length) (lo : 2033 ≤ stop) (hi : stop ≤ 2048)
    (miss : n ∉ xs.take stop) :
    let a := stop - (addr+stop)%16
    let b := stop - (addr+stop)%64
    (addr+a)%16 = 0 ∧ (addr+b)%64 = 0 ∧
    a+64 ≤ xs.length ∧ b+128 ≤ xs.length ∧
    a + grouped n 64 fuel (xs.drop a) = xs.idxOf n ∧
    b + grouped n 128 fuel (xs.drop b) = xs.idxOf n := by
  dsimp only
  rw [ordered, ordered]
  refine ⟨by omega, by omega, by omega, by omega, ?_, ?_⟩
  · exact after_prefix xs n stop _ (by omega) miss (by omega)
  · exact after_prefix xs n stop _ (by omega) miss (by omega)

/- A hit leaves the cursor at the start of the group for a second
   pass. A miss advances exactly 64 bytes without passing the limit. -/
theorem narrow_group (cursor size : Nat) (large : 256 ≤ size)
    (ok : cursor ≤ size - 64) :
    cursor + 64 ≤ size ∧ (size - 64 + 64) - cursor = size - cursor ∧
    (size - 64 < cursor + 64 → size - (cursor + 64) < 64) := by
  omega

/- The final vector may overlap as much as a full vector if the
   cursor is already at the limit. All overlap is known to be clear. -/
theorem narrow_tail (xs : List Byte) (n : Byte) (cursor : Nat)
    (room : 16 ≤ xs.length) (bound : cursor ≤ xs.length)
    (few : xs.length - 16 ≤ cursor) (miss : n ∉ xs.take cursor) :
    let k := cursor + (xs.length - cursor) - 16
    k ≤ cursor ∧ k + 16 = xs.length ∧
    k + trailing 1 n (xs.drop k) = xs.idxOf n := by
  dsimp only
  rw [x86_offset]
  exact ⟨by omega, by omega, after_prefix xs n cursor _ bound miss (by omega)⟩

theorem private_byte (size index : Nat) (fits : size < 2^29) (user : index < size) :
    index ≠ size ∧ size + 1 ≤ 2^29 := by omega

/- Four records the OS and AVX checks. Only two authorizes AVX2.
   A cached result assumes stable OS and core capabilities. -/
def avxReady (leaf : Nat) (f state : Register) :=
  vectorState leaf f ∧ state &&& 6 = 6

def validCache (wide avx : Prop) (b : Byte) :=
  b = 0 ∨ b = 3 ∨ b = 6 ∨ b = 9 ∨ b = 12 ∨ b = 1 ∨ (b = 2 ∧ wide) ∨ (b = 4 ∧ avx)

theorem publish (wide avx : Prop) [Decidable wide] (b : Byte) (ok : validCache wide avx b) :
    validCache wide avx (if b = 0 ∨ b = 3 ∨ b = 6 ∨ b = 9 ∨ b = 12 ∨ b = 4 then (if wide then 2 else 1) else b) := by
  by_cases cold : b = 0 ∨ b = 3 ∨ b = 6 ∨ b = 9 ∨ b = 12 ∨ b = 4
  · rw [ite_eq_left cold]
    by_cases h : wide <;> simp [validCache,h]
  · rw [ite_eq_right cold]
    exact ok

/- Before a caller adds a site, both summaries fit the task budget.
   The first sum outside the budget disables further additions. Actual
   uses can be smaller when a branch containing the call is skipped. -/
theorem dispatch_budget (used calls caller callee : Nat)
    (h₁ : used ≤ caller) (h₂ : calls ≤ callee) (h₃ : caller ≤ 4) (h₄ : callee ≤ 4) :
    caller + callee ≤ 8 ∧
    (caller + callee ≤ 4 → used + calls ≤ 4) ∧
    (4 < used + calls → 4 < caller + callee) := by
  omega

/- The compiler emits a limit for one to four calls. After the
   192-byte prefix the remaining-length test is still exact. -/
theorem bounded_limit (calls size : Nat) (pos : 0 < calls)
    (small : calls ≤ 4) (fits : 256 ≤ size) :
    let width := 131072 / calls
    32768 ≤ width ∧ width ≤ 131072 ∧
    (width + 1 - 192 ≤ size - 192 ↔ width < size) := by
  have lo := Nat.div_le_div_left (a:=131072) small pos
  have hi := Nat.div_le_self 131072 calls
  dsimp only
  omega

/- Even unequal slices that finish below the selected limit have
   at most 128 KiB of total length. Earlier hits only reduce work. -/
theorem bounded_total (sizes : List Nat) (calls : Nat)
    (count : sizes.length ≤ calls) (small : ∀ n ∈ sizes, n ≤ 131072 / calls) :
    sizes.sum ≤ 131072 := by
  suffices sizes.sum ≤ sizes.length * (131072 / calls) from
    Nat.le_trans this (Nat.le_trans (Nat.mul_le_mul_right _ count) (Nat.mul_div_le _ _))
  clear count
  induction sizes with
  | nil => simp
  | cons n ns ih =>
    have h := small n (by simp)
    have t := ih (fun m hm => small m (by simp [hm]))
    simp only [List.length_cons,List.sum_cons,Nat.succ_mul]
    omega

/- Only a pending count below twelve advances in findbyte. Exclude
   final decisions before testing the two branches in the helper. -/
theorem scan_defer (wide avx : Prop) (b : Byte) (ok : validCache wide avx b)
    (open₁ : b ≠ 1) (open₂ : b ≠ 2) :
    (b ≠ 4 ∧ b < 12) ↔ (b = 0 ∨ b = 3 ∨ b = 6 ∨ b = 9) := by
  rcases ok with rfl | rfl | rfl | rfl | rfl | rfl | ⟨rfl,_⟩ | ⟨rfl,_⟩ <;>
    first | contradiction | decide

theorem pending (wide avx : Prop) (b : Byte) (ok : validCache wide avx b) :
    validCache wide avx (if b = 0 ∨ b = 3 ∨ b = 6 ∨ b = 9 then b + 3 else b) := by
  split
  · rename_i h
    rcases h with rfl | rfl | rfl | rfl <;> simp [validCache]
  · exact ok

/- Only the observed pending byte may advance. A competing publication
   makes the compare-and-exchange fail and leaves that publication intact. -/
theorem raced (seen live : Byte) (done : live = 1 ∨ live = 2 ∨ live = 4)
    (defer : seen = 0 ∨ seen = 3 ∨ seen = 6 ∨ seen = 9) :
    (if live = seen then seen + 3 else live) = live := by
  rcases done with rfl | rfl | rfl <;>
    rcases defer with rfl | rfl | rfl | rfl <;> decide

theorem provisional (wide avx : Prop) (b : Byte) (ok : validCache wide avx b) (checked : avx) :
    validCache wide avx (if b = 0 ∨ b = 3 ∨ b = 6 ∨ b = 9 ∨ b = 12 then 4 else b) := by
  split
  · simp [validCache,checked]
  · exact ok

/- With one writer the byte read before the update is still current.
   Both deferral and publication of the partial AVX decision preserve
   the cache invariant when written directly. -/
theorem exclusive_store (wide avx : Prop) (seen live next : Byte)
    (alone : live = seen)
    (allowed : ((seen = 0 ∨ seen = 3 ∨ seen = 6 ∨ seen = 9) ∧ next = seen + 3) ∨
      ((seen = 0 ∨ seen = 3 ∨ seen = 6 ∨ seen = 9 ∨ seen = 12) ∧ avx ∧ next = 4)) :
    (if live = seen then next else live) = next ∧ validCache wide avx next := by
  refine ⟨ite_eq_left alone, ?_⟩
  rcases allowed with ⟨h,rfl⟩ | ⟨_,ready,rfl⟩
  · rcases h with rfl | rfl | rfl | rfl <;> simp [validCache]
  · simp [validCache,ready]

theorem resume_probe (leaf : Nat) (f state ext : Register) (b : Byte)
    (ok : validCache (useWide leaf f state ext) (avxReady leaf f state) b) (stage : b = 4) :
    7 ≤ leaf ∧ f.getLsbD 27 = true ∧ f.getLsbD 28 = true ∧
    state.getLsbD 1 = true ∧ state.getLsbD 2 = true := by
  have ready : avxReady leaf f state := by simpa [validCache,stage] using ok
  obtain ⟨leaf7,os,feature⟩ := before_xgetbv leaf f ready.1
  refine ⟨leaf7,os,feature,?_,?_⟩
  · simpa using congrArg (fun x : Register => x.getLsbD 1) ready.2
  · simpa using congrArg (fun x : Register => x.getLsbD 2) ready.2

theorem dispatch (leaf : Nat) (f state ext : Register) (b : Byte)
    (ok : validCache (useWide leaf f state ext) (avxReady leaf f state) b) (avx : b = 2) :
    vectorState leaf f ∧ state.getLsbD 1 = true ∧ state.getLsbD 2 = true ∧
    ext.getLsbD 5 = true := by
  apply before_avx
  simpa [validCache,avx] using ok

/- The first mask that differs from the neutral value determines the
   vector number and the complete mask used to locate the byte. -/
private def firstMask (a b c d : BitVec 16) : Nat × BitVec 16 :=
  if a ≠ 0#16 then (0,a)
  else if b ≠ 0#16 then (1,b)
  else if c ≠ 0#16 then (2,c)
  else (3,d)

theorem retained_hit (a b c d : BitVec 16) :
    firstMask a (b ||| a) c ((d ||| c) ||| (b ||| a)) = firstMask a b c d := by
  by_cases ha : a = 0#16
  · by_cases hb : b = 0#16
    · by_cases hc : c = 0#16 <;> simp [firstMask,ha,hb,hc]
    · simp [firstMask,ha,hb]
  · simp [firstMask,ha]

/- Entering from an aligned hit guarantees that the shared ordered
   mask tests return before the empty-group dispatch path. -/
theorem selected_hit (a b c d : BitVec 16)
    (hit : (d ||| c) ||| (b ||| a) ≠ 0#16) :
    (firstMask a (b ||| a) c ((d ||| c) ||| (b ||| a))).2 ≠ 0#16 := by
  unfold firstMask
  split
  · assumption
  split
  · assumption
  split <;> assumption

end ByteScan
