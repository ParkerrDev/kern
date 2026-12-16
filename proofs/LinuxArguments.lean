import Decimal
import WordStack

/- Arguments of a pure Linux image after the checksum check. Each list
   contains the bytes before the first NUL. The shared Windows and macOS
   helper starts with an already separated argument and an explicit length. -/
namespace LinuxArguments
open Decimal (Byte Digit Word ascii signed limit encoded)
open Kern.WordReplay (CPU Bytes)
open Kern.WordProof (Env Term eval)
open Slop.WordStack

inductive Parser where
  | x86 | arm | desktop

/- Read unbounded decimal digits. Apply the signed range check only at
   the end. Unlike a fixed-width decimal field, leading zeros are unbounded. -/
def magnitude (n : Nat) : List Byte → Option Nat
  | [] => some n
  | b :: bs => (ascii b).bind fun d => magnitude (10*n + d.val) bs

def answer (neg : Bool) (n : Nat) : Option Int :=
  if -(2^63) ≤ signed neg n ∧ signed neg n < 2^63 then some (signed neg n) else none

def sign (parse : Bool → List Byte → Option Int) : List Byte → Option Int
  | [] => none
  | b :: bs =>
    if b.toNat = 45 then
      if bs.isEmpty then none else parse true bs
    else parse false (b :: bs)

def number (neg : Bool) : List Byte → Option Int
  | [] => none
  | b :: bs => (magnitude 0 (b :: bs)).bind (answer neg)

def spec : List Byte → Option Int
  | b :: bs => if b = 45 then number true bs else number false (b :: bs)
  | [] => none

/- SUB on the zero-extended byte is 32-bit. The following unsigned
   comparison rejects underflow as well as values above nine. -/
def digit (b : Byte) : Option Digit :=
  let d := (BitVec.ofNat 32 b.toNat - 48).toNat
  if h : d ≤ 9 then some ⟨d, by omega⟩ else none

theorem digit_exact (b : Byte) : digit b = ascii b := by
  have hb : b.toNat < 256 := b.isLt
  simp only [digit, ascii, BitVec.toNat_sub, BitVec.toNat_ofNat, show (48 : BitVec 32).toNat = 48 by decide]
  split <;> split <;> try omega
  · apply congrArg some
    apply Fin.ext
    dsimp
    omega
  · rfl

abbrev fits (x : Int) := -(2^63) ≤ x ∧ x < 2^63
instance (x : Int) : Decidable (fits x) := by unfold fits; infer_instance

/- IMUL and SUB each branch on signed overflow. ARM compares against
   the quotient before MADD. C tests the quotient after removing d. -/
def step (neg : Bool) (r : Word) (d : Digit) : Parser → Option Word
  | .x86 =>
    let t := 10 * r.toInt
    if fits t then
      if fits (t - d.val) then some (BitVec.ofInt 64 (t - d.val)) else none
    else none
  | .arm =>
    let q := 0xcccccccccccccccc / 16
    if r.toNat > q ∨ (r.toNat = q ∧ d.val > (if neg then 8 else 7)) then none
    else some (r * 10 + BitVec.ofNat 64 d.val)
  | .desktop =>
    if r.toNat > (limit neg - d.val) / 10 then none
    else some (r * 10 + BitVec.ofNat 64 d.val)

def finish (neg : Bool) (r : Word) : Parser → Option Int
  | .x86 =>
    if neg then some r.toInt else
      if fits (-r.toInt) then some (-r.toInt) else none
  | .arm => some (if neg then -r else r).toInt
  | .desktop =>
    if neg ∧ r.toNat ≠ 0 then some (-((r.toNat-1 : Nat) : Int) - 1) else some r.toInt

def loop (p : Parser) (neg : Bool) (r : Word) : List Byte → Option Int
  | [] => finish neg r p
  | b :: bs => (digit b).bind fun d => (step neg r d p).bind fun next => loop p neg next bs

def parse (p : Parser) := sign fun neg bs => loop p neg 0 bs

/- x86 accumulates the negative value even for positive inputs, then
   tests the final NEG for overflow. Both other paths keep the magnitude. -/
abbrev cap (neg : Bool) : Parser → Nat
  | .x86 => 2^63
  | .arm | .desktop => limit neg

def reg (n : Nat) : Parser → Word
  | .x86 => encoded true n
  | .arm | .desktop => BitVec.ofNat 64 n

theorem update (n : Nat) (d : Digit) :
    BitVec.ofNat 64 n * 10 + BitVec.ofNat 64 d.val = BitVec.ofNat 64 (10*n+d.val) := by
  rw [Nat.mul_comm 10, BitVec.ofNat_add, BitVec.ofNat_mul]
  rfl

theorem next (p : Parser) (neg : Bool) (n : Nat) (d : Digit) (ok : n ≤ cap neg p) :
    step neg (reg n p) d p =
      if 10*n + d.val ≤ cap neg p then some (reg (10*n + d.val) p) else none := by
  have hd := d.isLt
  have small : n < 2^64 := by
    cases p <;> cases neg <;> simp [cap, limit] at ok <;> omega
  cases p with
  | x86 =>
    have h := Decimal.decode true n ok
    simp only [step, reg, cap, h, signed, ↓reduceIte, fits]
    by_cases smallStep : 10*n + d.val ≤ 2^63
    · rw [ite_eq_left (by omega), ite_eq_left (by omega), ite_eq_left smallStep]
      rw [show 10 * -(n : Int) - d.val = -((10*n+d.val : Nat) : Int) by omega]
      simp only [encoded, ↓reduceIte, BitVec.ofInt_neg, BitVec.ofInt_natCast]
    · rw [ite_eq_right smallStep]
      split
      · exact ite_eq_right (by omega)
      · rfl
  | arm | desktop =>
    simp only [step, reg, update, BitVec.toNat_ofNat, Nat.mod_eq_of_lt small]
    all_goals cases neg <;> simp only [cap, limit, Bool.false_eq_true, ↓reduceIte] <;>
      split <;> split <;> first | rfl | omega

theorem finish_exact (p : Parser) (neg : Bool) (n : Nat) (ok : n ≤ cap neg p) :
    finish neg (reg n p) p = answer neg n := by
  unfold answer
  simp only [← Decimal.in_range]
  cases p with
  | x86 =>
    have h := Decimal.decode true n ok
    cases neg <;> simp [finish, reg, h, fits, cap, signed, limit] at ok ⊢
    all_goals try omega
    split <;> split <;> first | rfl | omega
  | arm =>
    rw [ite_eq_left ok]
    exact congrArg some (Decimal.decode neg n ok)
  | desktop =>
    rw [ite_eq_left ok]
    have small : n < 2^64 := by cases neg <;> simp [cap,limit] at ok <;> omega
    simp only [finish, reg, BitVec.toNat_ofNat, Nat.mod_eq_of_lt small]
    split
    · congr 1
      rename_i pos
      simp [signed, pos.1]
      omega
    · cases neg
      · exact congrArg some (Decimal.decode false n ok)
      · rename_i bad
        have : n = 0 := by simpa using bad
        subst n
        rfl

theorem magnitude_ge (bs : List Byte) (n m : Nat) (h : magnitude n bs = some m) : n ≤ m := by
  induction bs generalizing n with
  | nil => simp [magnitude] at h; omega
  | cons b bs ih =>
    rw [magnitude] at h
    cases he : ascii b with
    | none => simp [he] at h
    | some d =>
      rw [he] at h
      exact Nat.le_trans (by omega : n ≤ 10*n+d.val) (ih _ h)

theorem too_large (p : Parser) (neg : Bool) (n : Nat) (bs : List Byte)
    (h : cap neg p < n) : (magnitude n bs).bind (answer neg) = none := by
  cases hm : magnitude n bs with
  | none => rfl
  | some m =>
    have bound : limit neg ≤ cap neg p := by cases p <;> cases neg <;> decide
    have := magnitude_ge bs n m hm
    change answer neg m = none
    unfold answer
    exact ite_eq_right (mt (Decimal.in_range neg m).mpr (by omega))

theorem loop_exact (p : Parser) (neg : Bool) (n : Nat) (bs : List Byte) (ok : n ≤ cap neg p) :
    loop p neg (reg n p) bs = (magnitude n bs).bind (answer neg) := by
  induction bs generalizing n with
  | nil => exact finish_exact p neg n ok
  | cons b bs ih =>
    simp only [loop, magnitude, digit_exact]
    cases ascii b with
    | none => rfl
    | some d =>
      change (step neg (reg n p) d p).bind _ = (magnitude (10*n+d.val) bs).bind (answer neg)
      rw [next p neg n d ok]
      split
      · exact ih _ (by assumption)
      · exact (too_large p neg _ bs (by omega)).symm

theorem parse_exact (p : Parser) : parse p = spec := by
  have zero : reg 0 p = 0 := by cases p <;> rfl
  have digits (neg : Bool) (bs : List Byte) :
      loop p neg 0 bs = (magnitude 0 bs).bind (answer neg) := by
    simpa only [zero] using loop_exact p neg 0 bs (Nat.zero_le _)
  funext input
  cases input with
  | nil => rfl
  | cons b bs =>
    by_cases h : b = 45
    · subst b
      cases bs with
      | nil => rfl
      | cons d ds => exact digits true (d :: ds)
    · have ne : b.toNat ≠ 45 := fun he => h (BitVec.eq_of_toNat_eq he)
      simp only [parse, sign, ite_eq_right ne, digits, spec, ite_eq_right h, number]

/- The source-order list is independent of either CPU's push loop. -/
def words : List (List Byte) → Option (List Word)
  | [] => some []
  | b :: bs => (spec b).bind fun i => (words bs).map (BitVec.ofInt 64 i :: ·)

theorem words_length (argv : List (List Byte)) (vs : List Word)
    (valid : words argv = some vs) : vs.length = argv.length := by
  induction argv generalizing vs with
  | nil => simp [words] at valid; simp [← valid]
  | cons b bs ih =>
    cases hs : spec b <;> cases hw : words bs <;> simp [words, hs, hw] at valid
    rw [← valid, List.length_cons, List.length_cons, ih _ hw]

def native : CPU → Parser
  | .x86 => .x86
  | .arm => .arm

def load (cpu : CPU) (top : Nat) (m : Memory) : List (List Byte) → Option Memory
  | [] => some m
  | b :: bs => (parse (native cpu) b).bind fun i =>
    load cpu (top-1) (put m (top-1) (BitVec.ofInt 64 i)) bs

theorem load_ok (cpu : CPU) (top : Nat) (m : Memory) (argv : List (List Byte)) :
    load cpu top m argv = (words argv).map (fun vs => pushArgs vs top m) := by
  induction argv generalizing top m with
  | nil => rfl
  | cons b bs ih =>
    rw [load, words, parse_exact]
    cases spec b with
    | none => rfl
    | some i =>
      simp only [Option.bind]
      rw [ih]
      cases words bs <;> rfl

/- Fixed instruction blocks after the arity fixup. The ARM error exit
   follows the formatter and is included separately. These templates
   assume the indicated instruction meanings, including the flags. -/
def x86Code : Bytes := [
  0x4c,0x8b,0x1c,0x24,0x49,0xff,0xcb,0x4d,0x39,0xd3,0x75,0x51,  -- argc
  0x4d,0x85,0xd2,0x74,0x58,0x4c,0x8d,0x4c,0x24,0x10,  -- zero arguments
  0x49,0x8b,0x31,0x45,0x31,0xc0,0x31,0xc0,0x80,0x3e,0x2d,0x75,0x06,  -- sign
  0x48,0xff,0xc6,0x41,0xff,0xc0,  -- minus
  0x0f,0xb6,0x16,0x83,0xea,0x30,0x83,0xfa,0x09,0x77,0x29,  -- digit
  0x48,0x6b,0xc0,0x0a,0x70,0x23,0x48,0x29,0xd0,0x70,0x1e,  -- overflow
  0x48,0xff,0xc6,0x80,0x3e,0x00,0x75,0xe2,  -- next byte
  0x45,0x85,0xc0,0x75,0x05,0x48,0xf7,0xd8,0x70,0x0c,  -- final sign
  0x50,0x49,0x83,0xc1,0x08,0x49,0xff,0xca,0x75,0xbb,0xeb,0x0c,  -- push and advance
  0xbf,0x40,0x00,0x00,0x00,0xb8,0x3c,0x00,0x00,0x00,0x0f,0x05]  -- exit 64

def armCode : Bytes :=
  [
   0xb94001ea,0xf94003eb,0xd100056b,0xeb0a017f,0x54000721,  -- argc
   0x910003fc,0xd14403ff,0xb40003aa,0x91004389,  -- stack and zero arguments
   0xb202e7e6,0xd344fcc6,0xd2800147,  -- cutoff and radix
   0xf8408521,0x39400022,0x7100b45f,0x1a9f17e5,0x8b050021,  -- sign
   0x11001ca8,0xd2800000,  -- last digit and initial value
   0x38401422,0x5100c042,0x7100245f,0x540004e8,  -- digit
   0xeb06001f,0x540004a8,0x54000063,0x6b08005f,0x54000448,  -- overflow
   0x9b070800,0x39400022,0x35fffea2,  -- multiply, add and advance
   0x710000bf,0xda800400,0xf81f8f80,0xf100054a,0x54fffd21,  -- sign, push and repeat
   0xd2800800,0x14000002,0xd2800820,0xd2800ba8,0xd4000001]  -- exit 64 or 65
  |>.flatMap (Kern.WordReplay.le 4)

def expected : CPU → Bytes
  | .x86 => x86Code
  | .arm => armCode

variable {n : Nat}

def start (cpu : CPU) (code : Bytes) (f : Frame n) (c : Caller)
    (argv : List (List Byte)) : Option Caller :=
  if code = expected cpu ∧ argv.length = n then
    (load cpu (f.base+2+n) c.mem argv).map fun m =>
      match cpu with
      | .x86 => {c with mem := put m (f.base+1) c.link}
      | .arm => {c with mem := m}
  else none

theorem rejected (cpu : CPU) (code : Bytes) (f : Frame n) (c : Caller)
    (argv : List (List Byte))
    (bad : code ≠ expected cpu ∨ argv.length ≠ n ∨ words argv = none) :
    start cpu code f c argv = none := by
  unfold start
  split
  · rename_i h
    rw [load_ok, (bad.resolve_left (fun ne => ne h.1)).resolve_left (fun ne => ne h.2)]
    rfl
  · rfl

theorem ready (cpu : CPU) (f : Frame n) (c : Caller) (args : Env n)
    (argv : List (List Byte)) (arity : argv.length = n)
    (valid : words argv = some (List.ofFn args)) :
    start cpu (expected cpu) f c argv = some (prepare f cpu c args) := by
  rw [start, ite_eq_left ⟨rfl, arity⟩, load_ok, valid]
  cases cpu <;> rfl

theorem accepted (cpu : CPU) (code : Bytes) (f : Frame n) (c : Caller)
    (argv : List (List Byte)) :
    (start cpu code f c argv).isSome = true ↔
      code = expected cpu ∧ argv.length = n ∧ (words argv).isSome = true := by
  unfold start
  split
  · rename_i h
    simp [load_ok, h.1, h.2]
  · rename_i h
    simp
    intro eq length
    exact False.elim (h ⟨eq, length⟩)

open Kern.WordReplay (saves program scratch)

theorem verified_call {cpu : CPU} {image source : Bytes} {names : List Bytes} {t u : Term n}
    (secured : Secured cpu image source names t u)
    (f : Frame n) (c : Caller) (vs : List Word) (space : f.limit = saves t)
    (argv : List (List Byte)) (arity : argv.length = n)
    (valid : words argv = some vs) :
    ∃ args : Env n, ∃ caller x, List.ofFn args = vs ∧
      start cpu (expected cpu) f c argv = some caller ∧
      f.args caller.mem = args ∧ execute f cpu caller (program t []) = some x ∧
      Restored f cpu caller (eval args u) (scratch args c.b t) x ∧
      x.pc = c.link ∧ x.fp = c.fp ∧ f.args x.mem = args ∧
      ∀ j, j < f.base - f.limit ∨ f.base + 2 + n ≤ j → x.mem j = c.mem j := by
  have size := (words_length argv vs valid).trans arity
  subst size
  let args := vs.get
  have order : List.ofFn args = vs := by
    apply List.ext_getElem
    · simp
    · intro i hi hj
      simp [args]
  obtain ⟨x, run⟩ := secured.2.2.2.2 f c args space
  exact ⟨args, _, x, order, ready cpu f c args argv arity (by rw [order, valid]),
    supplied f cpu c args, run⟩

end LinuxArguments
#print axioms LinuxArguments.parse_exact
#print axioms LinuxArguments.accepted
#print axioms LinuxArguments.rejected
#print axioms LinuxArguments.verified_call
