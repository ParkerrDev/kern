import ArithmeticReplay

/- A register instruction starts after its inputs have been evaluated.
   Model the normal transition of a fetched instruction. The caller owns
   the stack, code mapping and the argument evaluation proof. -/
namespace Slop.InstructionEffects
open Kern
open Kern.WordReplay (Bytes CPU)
open Kern.WordProof (Word)

inductive Operand where
  | reg (index : Nat)
  | zero | one

inductive ALU where
  | add | sub | mul | band | bor | bxor | orn

inductive Status where
  | unchanged | keepCarry | arithmetic

structure Instruction where
  dst : Nat
  op : ALU
  left : Operand
  right : Operand
  flags : Status

/- REX.W without register extensions. ModRM mode 3 is mandatory. The
   two-operand IMUL writes the reg field, unlike the other binary forms. -/
def decodeX : Bytes → Option Instruction
  | [0x48, opcode, m] => do
    guard (m / 64 == 3)
    let d := m % 8
    let r := m / 8 % 8
    let binary := fun op => some (Instruction.mk d op (.reg d) (.reg r) .arithmetic)
    match opcode, r with
    | 0xff, 0 => some ⟨d, .add, .reg d, .one, .keepCarry⟩
    | 0xff, 1 => some ⟨d, .sub, .reg d, .one, .keepCarry⟩
    | 0xf7, 2 => some ⟨d, .orn, .zero, .reg d, .unchanged⟩
    | 0xf7, 3 => some ⟨d, .sub, .zero, .reg d, .arithmetic⟩
    | 0x01, _ => binary .add
    | 0x29, _ => binary .sub
    | 0x21, _ => binary .band
    | 0x09, _ => binary .bor
    | 0x31, _ => binary .bxor
    | _, _ => none
  | [0x48, 0x0f, 0xaf, m] => do
    guard (m / 64 == 3)
    let d := m / 8 % 8
    some ⟨d, .mul, .reg d, .reg (m % 8), .arithmetic⟩
  | _ => none

def armReg (r : Nat) : Operand := if r == 31 then .zero else .reg r

/- Unshifted 64-bit forms only. Split Rn across bytes 0 and 1. In the
   immediate forms register 31 names SP, so exclude it. In the shifted
   forms it names XZR. MUL is MADD with the addend register set to XZR. -/
def decodeA : Bytes → Option Instruction
  | [lo, mid, hi, opcode] => do
    let d := lo % 32
    let n := lo / 32 + 8 * (mid % 4)
    guard (lo < 256 && d != 31)
    let binary := fun op b => some (Instruction.mk d op (armReg n) b .unchanged)
    match opcode, mid / 4, hi / 32 with
    | 0x91, 1, 0 => do guard (n != 31 && hi == 0); binary .add .one
    | 0xd1, 1, 0 => do guard (n != 31 && hi == 0); binary .sub .one
    | 0x8b, 0, 0 => binary .add (armReg hi)
    | 0xcb, 0, 0 => binary .sub (armReg hi)
    | 0x9b, 31, 0 => binary .mul (armReg hi)
    | 0x8a, 0, 0 => binary .band (armReg hi)
    | 0xaa, 0, 0 => binary .bor (armReg hi)
    | 0xaa, 0, 1 => binary .orn (armReg (hi % 32))
    | 0xca, 0, 0 => binary .bxor (armReg hi)
    | _, _, _ => none
  | _ => none

def decode : CPU → Bytes → Option Instruction
  | .x86 => decodeX
  | .arm => decodeA

/- Only the six arithmetic flags are modeled on x86. Quantify over all
   values of the clobbered flags, including undefined results of IMUL.
   For ARM the entire condition state is opaque and preserved. -/
structure Flags where
  carry : Bool
  other : BitVec 5

structure Machine where
  regs : Nat → Word
  pc : Word
  memory : Word → BitVec 8
  flags : Flags

def Machine.read (s : Machine) : Operand → Word
  | .reg i => s.regs i
  | .zero => 0
  | .one => 1

def compute (x y : Word) : ALU → Word
  | .add => x + y
  | .sub => x - y
  | .mul => x * y
  | .band => x &&& y
  | .bor => x ||| y
  | .bxor => x ^^^ y
  | .orn => x ||| (~~~y)

def status (old fresh : Flags) : Status → Flags
  | .unchanged => old
  | .keepCarry => {fresh with carry := old.carry}
  | .arithmetic => fresh

def Machine.write (s : Machine) (dst : Nat) (value : Word) (width : Nat) (flags : Flags) :
    Machine :=
  {s with regs := fun r => if r = dst then value else s.regs r,
          pc := s.pc + BitVec.ofNat 64 width, flags := flags}

def run (cpu : CPU) (image : Bytes) (s : Machine) (fresh : Flags) : Option Machine :=
  (decode cpu image).map fun i =>
    s.write i.dst (compute (s.read i.left) (s.read i.right) i.op) image.length
      (status s.flags fresh i.flags)

inductive Signed where
  | inc | dec | neg | twice | add | sub | mul

inductive Logic where
  | band | bor | bxor | bnot

inductive Checked where
  | signed (k : Signed)
  | logic (k : Logic)

def Signed.replay : Signed → ArithmeticReplay.Op
  | .inc => .inc
  | .dec => .dec
  | .neg => .neg
  | .twice => .twice
  | .add => .add
  | .sub => .sub
  | .mul => .mul

def Logic.replay {n : Nat} : Logic → WordReplay.Op n
  | .band => .band
  | .bor => .bor
  | .bxor => .bxor
  | .bnot => .bnot

def bytes (cpu : CPU) : Checked → Bytes
  | .signed k => ArithmeticReplay.encode cpu .kpm 0 k.replay
  | .logic k => WordReplay.code (n := 0) cpu k.replay

def Signed.math (x y : Int) : Signed → Int
  | .inc => x+1
  | .dec => x-1
  | .neg => -x
  | .twice => x+x
  | .add => x+y
  | .sub => x-y
  | .mul => x*y

def result (x y : Word) : Checked → Word
  | .signed .inc => x + 1
  | .signed .dec => x - 1
  | .signed .neg => 0 - x
  | .signed .twice => x + x
  | .signed .add => x + y
  | .signed .sub => x - y
  | .signed .mul => x * y
  | .logic .band => x &&& y
  | .logic .bor => x ||| y
  | .logic .bxor => x ^^^ y
  | .logic .bnot => 0 ||| (~~~x)

def width : CPU → Checked → Nat
  | .arm, _ => 4
  | .x86, .signed .mul => 4
  | .x86, _ => 3

def changes : CPU → Checked → Status
  | .arm, _ | .x86, .logic .bnot => .unchanged
  | .x86, .signed .inc | .x86, .signed .dec => .keepCarry
  | .x86, _ => .arithmetic

theorem transition (cpu : CPU) (k : Checked) (s : Machine) (fresh : Flags) :
    run cpu (bytes cpu k) s fresh =
      some (s.write 0 (result (s.regs 0) (s.regs 1) k) (width cpu k)
        (status s.flags fresh (changes cpu k))) := by
  cases k with
  | signed op | logic op => cases cpu <;> cases op <;> rfl

theorem congruent (op : Signed) (x y : Word) :
    result x y (.signed op) = BitVec.ofInt 64 (op.math x.toInt y.toInt) := by
  cases op <;>
    simp only [result, Signed.math, Int.sub_eq_add_neg, BitVec.ofInt_add,
      BitVec.ofInt_neg, BitVec.ofInt_mul, BitVec.ofInt_toInt,
      BitVec.sub_eq_add_neg, BitVec.ofInt_ofNat]
  · rfl
  · rfl
  · exact BitVec.zero_add _

/- The flags premise is deliberately one-way. Slop does not consume a
   condition code left by a checked expression. The rest of the register
   file includes the stack pointer, frame pointer and second input. -/
structure Preserves (cpu : CPU) (k : Checked) (s t : Machine) : Prop where
  memory : t.memory = s.memory
  registers : ∀ r, r ≠ 0 → t.regs r = s.regs r
  next : t.pc = s.pc + BitVec.ofNat 64 (width cpu k)
  unchanged : changes cpu k = .unchanged → t.flags = s.flags
  carry : changes cpu k = .keepCarry → t.flags.carry = s.flags.carry

theorem footprint (cpu : CPU) (k : Checked) (s : Machine) (fresh : Flags) :
    ∃ t, run cpu (bytes cpu k) s fresh = some t ∧ Preserves cpu k s t ∧
      t.regs 0 = result (s.regs 0) (s.regs 1) k := by
  refine ⟨_, transition cpu k s fresh, ?_, rfl⟩
  refine ⟨rfl, ?_, rfl, ?_, ?_⟩
  · intro r ne
    exact ite_eq_right ne
  · intro keep
    rw [keep]
    rfl
  · intro keep
    rw [keep]
    rfl

def Machine.signed (s : Machine) (locals stack : List Int) : ArithmeticReplay.State :=
  ⟨(s.regs 0).toInt, (s.regs 1).toInt, locals, stack⟩

/- Transport any postcondition proved by the existing arithmetic checker
   to the actual register result. Its range check is essential here. -/
theorem arithmetic (cpu : CPU) (op : Signed) (s : Machine) (fresh : Flags)
    (fmt : Monitor.Format) (args : ArithmeticReplay.Inputs) (arity slots limit : Nat)
    (locals stack : List Int) (post : ArithmeticReplay.State → Prop)
    (safe : ArithmeticReplay.step args arity slots limit (s.signed locals stack) post op.replay) :
    ∃ t, run cpu (ArithmeticReplay.encode cpu fmt arity op.replay) s fresh = some t ∧
      Preserves cpu (.signed op) s t ∧ post (t.signed locals stack) := by
  have encoding : ArithmeticReplay.encode cpu fmt arity op.replay =
      bytes cpu (.signed op) := by cases op <;> rfl
  rw [encoding]
  let z := op.math (s.regs 0).toInt (s.regs 1).toInt
  have checked : ArithmeticReplay.fits z ∧ post ⟨z, (s.regs 1).toInt, locals, stack⟩ := by
    cases op <;> exact safe
  obtain ⟨t, ran, preserve, out⟩ := footprint cpu (.signed op) s fresh
  refine ⟨t, ran, preserve, ?_⟩
  have exactValue : (BitVec.ofInt 64 z).toInt = z :=
    BitVec.toInt_ofInt_eq_self (by decide) checked.1.1 checked.1.2
  unfold Machine.signed
  rw [out, congruent, preserve.registers 1 (by decide), exactValue]
  exact checked.2

def Machine.logic (s : Machine) (stack : List Word) : WordReplay.State :=
  ⟨s.regs 0, s.regs 1, stack⟩

theorem bitwise (cpu : CPU) (op : Logic) (s : Machine) (fresh : Flags)
    {n : Nat} (args : WordProof.Env n) (limit : Nat) (stack : List Word) :
    ∃ t, run cpu (WordReplay.code (n := n) cpu op.replay) s fresh = some t ∧
      Preserves cpu (.logic op) s t ∧
      WordReplay.step args limit (s.logic stack) op.replay = some (t.logic stack) := by
  have encoding : WordReplay.code (n := n) cpu op.replay =
      bytes cpu (.logic op) := by cases cpu <;> cases op <;> rfl
  rw [encoding]
  obtain ⟨t, ran, preserve, out⟩ := footprint cpu (.logic op) s fresh
  refine ⟨t, ran, preserve, ?_⟩
  unfold Machine.logic
  rw [out, preserve.registers 1 (by decide)]
  cases op <;> simp only [Logic.replay, WordReplay.step, result]
  exact congrArg (fun v => some (WordReplay.State.mk v (s.regs 1) stack)) BitVec.zero_or.symm

/- The field checker calls the same signed instructions as the integer
   checker. Relate its checked word transition to the register decoder. -/
theorem field (cpu : CPU) (remove : Bool) (s : Machine) (fresh : Flags)
    {n : Nat} (args : WordProof.Env n) (limit : Nat) (stack : List Word)
    (after : WordReplay.State)
    (ok : WordReplay.step args limit (s.logic stack) (if remove then .sub else .add) = some after) :
    ∃ t, run cpu (WordReplay.code (n := n) cpu (if remove then .sub else .add)) s fresh = some t ∧
      Preserves cpu (.signed (if remove then .sub else .add)) s t ∧ t.logic stack = after ∧
      (t.regs 0).toInt = (if remove then Signed.sub else Signed.add).math
        (s.regs 0).toInt (s.regs 1).toInt := by
  have encoding : WordReplay.code (n := n) cpu (if remove then .sub else .add) =
      bytes cpu (.signed (if remove then .sub else .add)) := by
    cases cpu <;> cases remove <;> rfl
  rw [encoding]
  obtain ⟨t, ran, preserve, out⟩ := footprint cpu (.signed (if remove then .sub else .add)) s fresh
  refine ⟨t, ran, preserve, ?_⟩
  unfold Machine.logic at *
  rw [out, preserve.registers 1 (by decide)]
  cases remove <;> simp only [Bool.false_eq_true, ite_false, ite_true, WordReplay.step,
    result, Signed.math] at ok ⊢ <;> split at ok
  all_goals first | contradiction | exact ⟨Option.some.inj ok, by assumption⟩

#print axioms field
#print axioms transition
#print axioms footprint
#print axioms arithmetic
#print axioms bitwise
end Slop.InstructionEffects
