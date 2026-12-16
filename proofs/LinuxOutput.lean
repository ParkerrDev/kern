import LinuxArguments

/- Pure console output after a normal function return. Work in bytes,
   including the line feed, independently of locale and character encoding. -/
namespace LinuxOutput
open Decimal (Byte Word)
open Kern.WordReplay (CPU Bytes program saves)
open Kern.WordProof (Env Term eval)
open Slop.WordStack
open LinuxArguments (magnitude spec number answer words start)

def digits (n : Nat) : List Byte :=
  (Nat.toDigits 10 n).map fun c => BitVec.ofNat 8 c.toNat

def token (v : Word) : List Byte :=
  let ds := digits v.toInt.natAbs
  if v.toInt < 0 then 45 :: ds else ds

def line (v : Word) := token v ++ [10]

/- NEG, CNEG and unsigned subtraction all work at the negative endpoint.
   The magnitude is subsequently divided as an unsigned word. -/
def unsigned (v : Word) := if v.toInt < 0 then -v else v

theorem absolute (v : Word) : (unsigned v).toNat = v.toInt.natAbs := by
  have bound := v.isLt
  simp only [unsigned, BitVec.toInt_eq_toNat_cond]
  split <;> split <;> (try rw [BitVec.toNat_neg]) <;> omega

theorem width (v : Word) : (digits v.toInt.natAbs).length ≤ 19 := by
  have lo := BitVec.le_toInt v
  have hi := BitVec.toInt_lt (x := v)
  simp only [digits, List.length_map, Nat.length_toDigits_le_iff (by decide : 1 < 10)
    (by decide : 0 < 19)]
  omega

theorem size (v : Word) : 2 ≤ (line v).length ∧ (line v).length ≤ 21 := by
  have bound := width v
  have pos : 0 < (digits v.toInt.natAbs).length := by
    simpa [digits] using Nat.length_toDigits_pos (b := 10) (n := v.toInt.natAbs)
  unfold line token
  dsimp
  split <;> simp only [List.length_append, List.length_cons, List.length_nil] <;> omega

/- x86 divides RDX:RAX with a zero high half. ARM uses UDIV followed
   by MSUB. In the second case both the product and difference fit. -/
def remainder (v : Word) : CPU → Word
  | .x86 => v % 10
  | .arm => v - v / 10 * 10

theorem quotient (v : Word) : (v / 10).toNat = v.toNat / 10 := by
  rw [BitVec.toNat_udiv]
  rfl

theorem rem_exact (v : Word) (cpu : CPU) : (remainder v cpu).toNat = v.toNat % 10 := by
  cases cpu with
  | x86 => rw [remainder, BitVec.toNat_umod]; rfl
  | arm =>
    have bound := v.isLt
    have prod : (v / 10 * 10).toNat = v.toNat / 10 * 10 := by
      rw [BitVec.toNat_mul, quotient, show (10 : Word).toNat = 10 by decide]
      exact Nat.mod_eq_of_lt (by omega)
    have small : v / 10 * 10 ≤ v := by
      change (v / 10 * 10).toNat ≤ v.toNat
      rw [prod]
      omega
    rw [remainder, BitVec.toNat_sub_of_le small, prod]
    omega

def byte (n : Nat) : Byte := BitVec.ofNat 8 (n + 48)

theorem decimal (d : Nat) (h : d < 10) :
    BitVec.ofNat 8 d.digitChar.toNat = byte d := by
  have all : ∀ i : Fin 10, BitVec.ofNat 8 i.val.digitChar.toNat = byte i.val := by decide
  exact all ⟨d, h⟩

theorem split_digits (n : Nat) : digits n =
    if n < 10 then [byte n] else digits (n / 10) ++ [byte (n % 10)] := by
  unfold digits
  rw [Nat.toDigits_eq_ite (by decide : 1 < 10)]
  split
  · rename_i h
    simp [decimal n h]
  · simp [decimal (n % 10) (by omega)]

/- Each iteration prepends one byte below the previous cursor. Zero
   still takes one iteration. Exhaustion means a missing space proof. -/
def writeDigits (cpu : CPU) : Nat → Word → List Byte → Option (List Byte)
  | 0, _, _ => none
  | k+1, v, tail =>
    let q := v / 10
    let out := byte (remainder v cpu).toNat :: tail
    if q.toNat = 0 then some out else writeDigits cpu k q out

theorem write_exact (cpu : CPU) (k : Nat) (v : Word) (tail : List Byte)
    (space : (digits v.toNat).length ≤ k) :
    writeDigits cpu k v tail = some (digits v.toNat ++ tail) := by
  induction k generalizing v tail with
  | zero =>
    simp [digits, Nat.toDigits_ne_nil] at space
  | succ k ih =>
    rw [writeDigits]
    simp only [quotient, rem_exact]
    rw [split_digits v.toNat] at space ⊢
    by_cases last : v.toNat < 10
    · rw [ite_eq_left last, ite_eq_left (by omega), Nat.mod_eq_of_lt last]
      rfl
    · rw [ite_eq_right last] at space ⊢
      simp only [List.length_append, List.length_cons, List.length_nil] at space
      rw [ite_eq_right (by omega), ih _ _ (by rw [quotient]; omega), quotient]
      simp

def render (cpu : CPU) (v : Word) : Option (List Byte) :=
  (writeDigits cpu 19 (unsigned v) [10]).map fun ds =>
    if v.toInt < 0 then 45 :: ds else ds

theorem render_exact (cpu : CPU) (v : Word) : render cpu v = some (line v) := by
  unfold render
  rw [write_exact _ _ _ _ (by rw [absolute]; exact width v), absolute]
  simp [line, token]
  split <;> rfl

/- The desktop helper writes least significant digits first, then
   reverses only the digit region. The sign and LF stay outside it. -/
def forward : Nat → Word → List Byte → Option (List Byte)
  | 0, _, _ => none
  | k+1, v, acc =>
    let q := v / 10
    let out := acc ++ [byte (v % 10).toNat]
    if q.toNat = 0 then some out else forward k q out

theorem forward_exact (k : Nat) (v : Word) (acc : List Byte)
    (space : (digits v.toNat).length ≤ k) :
    forward k v acc = some (acc ++ (digits v.toNat).reverse) := by
  induction k generalizing v acc with
  | zero => simp [digits, Nat.toDigits_ne_nil] at space
  | succ k ih =>
    rw [forward]
    simp only [quotient, BitVec.toNat_umod, show (10 : Word).toNat = 10 by decide]
    rw [split_digits v.toNat] at space ⊢
    by_cases last : v.toNat < 10
    · rw [ite_eq_left last, ite_eq_left (by omega), Nat.mod_eq_of_lt last]
      simp
    · rw [ite_eq_right last] at space ⊢
      simp only [List.length_append, List.length_cons, List.length_nil] at space
      rw [ite_eq_right (by omega), ih _ _ (by rw [quotient]; omega), quotient]
      simp

def desktop (v : Word) : Option (List Byte) :=
  (forward 19 (unsigned v) []).map fun ds =>
    (if v.toInt < 0 then [45] else []) ++ ds.reverse ++ [10]

theorem desktop_exact (v : Word) :
    desktop v = some (line v) ∧ (line v).length ≤ 32 := by
  refine ⟨?_, Nat.le_trans (size v).2 (by decide)⟩
  unfold desktop
  rw [forward_exact _ _ _ (by rw [absolute]; exact width v), absolute]
  simp [line, token]
  split <;> rfl

/- Reading the digits as an argument recovers the original value. Use
   an arbitrary suffix so the induction consumes every digit in order. -/
theorem read_byte (a d : Nat) (bs : List Byte) (h : d < 10) :
    magnitude a (byte d :: bs) = magnitude (10*a+d) bs := by
  have ok : ∀ i : Fin 10, Decimal.ascii (byte i.val) = some i := by decide
  rw [magnitude, show Decimal.ascii (byte d) = some ⟨d,h⟩ from ok ⟨d,h⟩]
  rfl

theorem read_digits (n : Nat) (bs : List Byte) :
    magnitude 0 (digits n ++ bs) = magnitude n bs := by
  rw [split_digits]
  split
  · rename_i small
    simpa using read_byte 0 n bs small
  · rename_i big
    rw [List.append_assoc, read_digits (n / 10), List.singleton_append,
        read_byte _ _ _ (by omega), Nat.div_add_mod]
termination_by n
decreasing_by omega

theorem read_token (v : Word) : spec (token v) = some v.toInt := by
  let n := v.toInt.natAbs
  have read : magnitude 0 (digits n) = some n := by
    simpa [magnitude] using read_digits n []
  have lo := BitVec.le_toInt v
  have hi := BitVec.toInt_lt (x := v)
  have ok (neg : Bool) (h : Decimal.signed neg n = v.toInt) :
      number neg (digits n) = some v.toInt := by
    have valid : answer neg n = some v.toInt := by
      unfold answer
      rw [h, ite_eq_left (by omega)]
    cases e : digits n with
    | nil => simp [digits, Nat.toDigits_ne_nil] at e
    | cons b bs =>
      rw [e] at read
      rw [number, read]
      exact valid
  unfold token
  dsimp
  split
  · exact ok true (by simp [Decimal.signed, n]; omega)
  · have result := ok false (by simp [Decimal.signed, n]; omega)
    change spec (digits n) = _
    cases e : digits n with
    | nil => simp [digits, Nat.toDigits_ne_nil] at e
    | cons b bs =>
      rw [e] at read result
      have ne : b ≠ 45 := by
        intro bad
        subst b
        rw [magnitude, show Decimal.ascii 45 = none by decide] at read
        contradiction
      rw [spec, ite_eq_right ne]
      exact result

/- The newline goes at RSP on x86 and at X28-1 on ARM. Work backwards
   from the exclusive upper address, after the result has been obtained.
   This memory is byte-addressed, unlike the function's word stack. -/
abbrev Buffer := Nat → Byte

def stop (cpu : CPU) (sp : Nat) : Nat :=
  match cpu with
  | .x86 => 8*sp + 1
  | .arm => 8*sp

def place (hi : Nat) (m : Buffer) : List Byte → Buffer
  | [] => m
  | b :: bs =>
    let old := place hi m bs
    fun j => if j = hi - (bs.length+1) then b else old j

theorem outside (hi : Nat) (m : Buffer) (bs : List Byte) (j : Nat)
    (fits : bs.length ≤ hi) (away : j < hi - bs.length ∨ hi ≤ j) :
    place hi m bs j = m j := by
  induction bs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.length_cons] at fits away
    simp only [place, ite_eq_right (by omega : j ≠ hi - (bs.length+1))]
    exact ih (by omega) (by omega)

theorem inside (hi : Nat) (m : Buffer) (bs : List Byte) (i : Nat) (b : Byte)
    (fits : bs.length ≤ hi) (item : bs[i]? = some b) :
    place hi m bs (hi - bs.length + i) = b := by
  induction bs generalizing i with
  | nil => simp at item
  | cons a bs ih =>
    simp only [List.length_cons] at fits
    cases i with
    | zero => simpa [place] using item
    | succ i =>
      simp only [place, List.length_cons]
      rw [ite_eq_right (by omega), show hi - (bs.length+1) + (i+1) = hi - bs.length + i by omega]
      exact ih i (by omega) (by simpa using item)

/- Linux compares the syscall return word to the requested count.
   Errors and partial writes both select status one. -/
def status (count : Nat) (result : Word) : Nat :=
  if result = BitVec.ofNat 64 count then 0 else 1

theorem status_exact (v result : Word) :
    status (line v).length result = if result.toInt = (line v).length then 0 else 1 := by
  have h := (size v).2
  have eq := Decimal.decode false (line v).length (by simp [Decimal.limit]; omega)
  simp only [Decimal.encoded, Decimal.signed, Bool.false_eq_true, ↓reduceIte] at eq
  unfold status
  simp only [← eq, BitVec.toInt_inj]

variable {n : Nat}

/- The function stack ends in words. Its upper bound prevents wrap
   on conversion to bytes. Assume room below it for the longest line. -/
def Sent (cpu : CPU) (sp : Nat) (m : Buffer) (v : Word) : Prop :=
  let hi := stop cpu sp
  let bs := line v
  let out := place hi m bs
  render cpu v = some bs ∧ bs.length ≤ hi ∧ hi < 2^64 ∧
  (∀ i b, bs[i]? = some b → out (hi - bs.length + i) = b) ∧
  (∀ j, j < hi - bs.length ∨ hi ≤ j → out j = m j) ∧
  (∀ r, status bs.length r = if r.toInt = bs.length then 0 else 1)

theorem buffer_exact (cpu : CPU) (f : Frame n) (m : Buffer) (v : Word)
    (space : 21 ≤ stop cpu (f.base+2)) : Sent cpu (f.base+2) m v := by
  have fits := Nat.le_trans (size v).2 space
  have top := f.upper
  refine ⟨render_exact cpu v, fits, ?_, fun i b => inside _ m _ i b fits,
    fun j => outside _ m _ j fits, status_exact v⟩
  cases cpu <;> simp [stop] <;> omega

/- Fixed code after CALL or BLR. The ARM success path jumps over the
   two error branches to the shared exit syscall. -/
def x86Code : Bytes := [
  0x49,0x89,0xc0,0x48,0x85,0xc0,0x79,0x03,0x48,0xf7,0xd8,  -- unsigned magnitude
  0x48,0x89,0xe6,0xc6,0x06,0x0a,0xb9,0x0a,0x00,0x00,0x00,  -- newline and base
  0x31,0xd2,0x48,0xf7,0xf1,0x48,0xff,0xce,0x80,0xc2,0x30,0x88,0x16,  -- divide and store
  0x48,0x85,0xc0,0x75,0xee,  -- next digit
  0x4d,0x85,0xc0,0x79,0x06,0x48,0xff,0xce,0xc6,0x06,0x2d,  -- sign
  0x48,0x89,0xe2,0x48,0x29,0xf2,0x48,0xff,0xc2,  -- length
  0xbf,0x01,0x00,0x00,0x00,0xb8,0x01,0x00,0x00,0x00,0x0f,0x05,  -- write
  0x48,0x39,0xd0,0x40,0x0f,0x95,0xc7,0xb8,0x3c,0x00,0x00,0x00,0x0f,0x05]  -- compare and exit

def armCode : Bytes :=
  [
   0xf100001f,0x1a9fa7e5,0xda80a400,  -- unsigned magnitude
   0xaa1c03e1,0x52800142,0x381ffc22,  -- base and newline
   0x9ac20803,0x9b028064,0x1100c084,0x381ffc24,  -- UDIV, MSUB and store
   0xaa0303e0,0xb5ffff60,  -- next digit
   0x34000065,0x528005a4,0x381ffc24,  -- sign
   0xcb010382,0xd2800020,0xd2800808,0xd4000001,  -- length and write
   0xeb02001f,0x9a9f07e0,0x14000004,  -- compare and branch
   0xd2800ba8,0xd4000001]  -- exit
  |>.flatMap (Kern.WordReplay.le 4)

def expected : CPU → Bytes
  | .x86 => x86Code
  | .arm => armCode

def checked (cpu : CPU) (code : Bytes) (v : Word) : Option (List Byte) :=
  if code = expected cpu then render cpu v else none

theorem checked_exact (cpu : CPU) (code : Bytes) (v : Word) :
    checked cpu code v = if code = expected cpu then some (line v) else none := by
  simp only [checked, render_exact]

/- Relate the bytes requested from write to the specification, even
   when the write itself fails. The initial output buffer is arbitrary. -/
theorem console {cpu : CPU} {image source : Bytes} {names : List Bytes} {t u : Term n}
    (secured : Secured cpu image source names t u)
    (f : Frame n) (c : Caller) (vs : List Word) (space : f.limit = saves t)
    (argv : List (List Byte)) (arity : argv.length = n)
    (valid : words argv = some vs) (room : 21 ≤ stop cpu (f.base+2))
    (code : Bytes) (matchCode : code = expected cpu) :
    ∃ args : Env n, ∃ caller x, List.ofFn args = vs ∧
      start cpu (LinuxArguments.expected cpu) f c argv = some caller ∧
      execute f cpu caller (program t []) = some x ∧ x.pc = c.link ∧ x.fp = c.fp ∧
      checked cpu code x.result = some (line (eval args u)) ∧
      (∀ m, Sent cpu x.sp m (eval args u)) ∧
      words [token x.result] = some [eval args u] := by
  obtain ⟨args, caller, x, order, entry, _, run, restored, pc, fp, _⟩ :=
    LinuxArguments.verified_call secured f c vs space argv arity valid
  refine ⟨args, caller, x, order, entry, run, pc, fp, ?_, ?_, ?_⟩
  · rw [checked_exact, ite_eq_left matchCode, restored.result]
  · rw [restored.sp]
    exact fun m => buffer_exact cpu f m _ room
  · rw [words, read_token]
    simp [words, BitVec.ofInt_toInt, restored.result]

end LinuxOutput
#print axioms LinuxOutput.render_exact
#print axioms LinuxOutput.desktop_exact
#print axioms LinuxOutput.read_token
#print axioms LinuxOutput.console
