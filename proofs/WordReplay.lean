import WordProof

/- A straight-line word module under the KPM1 calling convention.
   The native instruction meanings, argument layout, bridge and return
   convention are assumptions. The two scratch registers and private
   stack below model the effects of the encoded expression instructions.
   No instruction in this model can modify an argument or jump. -/
namespace Kern.WordReplay
open WordProof

inductive CPU where
  | x86 | arm

inductive Op (n : Nat) where
  | load (i : Fin n)
  | literal (w : Word)
  | save | swap | band | bor | bxor | bnot | add | sub

variable {n : Nat}

structure State where
  a : Word
  b : Word
  stack : List Word

def step (args : Env n) (limit : Nat) (s : State) : Op n → Option State
  | .load i => some {s with a := args i}
  | .literal w => some {s with a := w}
  | .save => if s.stack.length < limit then some {s with stack := s.a :: s.stack} else none
  | .swap => match s.stack with
    | [] => none
    | x :: xs => some ⟨x, s.a, xs⟩
  | .band => some {s with a := s.a &&& s.b}
  | .bor => some {s with a := s.a ||| s.b}
  | .bxor => some {s with a := s.a ^^^ s.b}
  | .bnot => some {s with a := ~~~s.a}
  /- A wrapped intermediate result invalidates the entire execution. -/
  | .add => if (s.a + s.b).toInt = s.a.toInt + s.b.toInt then
      some {s with a := s.a + s.b} else none
  | .sub => if (s.a - s.b).toInt = s.a.toInt - s.b.toInt then
      some {s with a := s.a - s.b} else none

def run (args : Env n) (limit : Nat) (s : State) : List (Op n) → Option State
  | [] => some s
  | i :: rest => (step args limit s i).bind fun t => run args limit t rest

def program : Term n → List (Op n) → List (Op n)
  | .arg i, k => .load i :: k
  | .lit w, k => .literal w :: k
  | .bnot x, k => program x (.bnot :: k)
  | .band x y, k => program x (.save :: program y (.swap :: .band :: k))
  | .bor x y, k => program x (.save :: program y (.swap :: .bor :: k))
  | .bxor x y, k => program x (.save :: program y (.swap :: .bxor :: k))

def saves : Term n → Nat
  | .arg _ | .lit _ => 0
  | .bnot x => saves x
  | .band x y | .bor x y | .bxor x y => saves x + saves y + 1

/- A continuation may depend on the second register, so record its final
   value as well. Neither an overflow nor an empty pop can produce some. -/
def scratch (args : Env n) (b : Word) : Term n → Word
  | .arg _ | .lit _ => b
  | .bnot x => scratch args b x
  | .band _ y | .bor _ y | .bxor _ y => eval args y

theorem execute (args : Env n) (t : Term n) (s : State) (limit : Nat)
    (space : s.stack.length + saves t ≤ limit) (k : List (Op n)) :
    run args limit s (program t k) =
      run args limit ⟨eval args t, scratch args s.b t, s.stack⟩ k := by
  induction t generalizing s k with
  | arg | lit => rfl
  | bnot x ih =>
    rw [program, ih s (by simpa [saves] using space)]
    rfl
  | band x y left right | bor x y left right | bxor x y left right =>
    simp only [saves] at space
    have room : s.stack.length < limit := by omega
    rw [program, left s (by omega)]
    simp only [run, step, room, ite_true, Option.bind_some]
    rw [right _ (by simp only [List.length_cons]; omega)]
    rfl

def agrees (t u : Term n) : Bool :=
  (List.range (2^n)).all fun q => eval (row n q) t == eval (row n q) u

theorem equal (t u : Term n) (ok : agrees t u = true) (args : Env n) :
    eval args t = eval args u := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have same := List.all_eq_true.mp ok (counter args i)
    (List.mem_range.mpr (bound args i))
  have h : eval (row n (counter args i)) t = eval (row n (counter args i)) u :=
    eq_of_beq same
  rw [← local_bit args i hi t, ← local_bit args i hi u, h]

abbrev Bytes := List Nat

def le (size value : Nat) : Bytes :=
  (List.range size).map fun i => value / 256^i % 256

def immediate (w : Word) : Bytes :=
  let x := w.toNat
  if x < 2^31 || x ≥ 2^64 - 2^31 then [0x48,0xc7,0xc0] ++ le 4 x
  else [0x48,0xb8] ++ le 8 x

def armImmediate (w : Word) : Bytes :=
  let x := w.toNat
  let piece := fun i => le 4 (0xf2800000 + i*2^21 + (x / 2^(16*i) % 65536)*32)
  le 4 (0xd2800000 + x % 65536 * 32) ++
    (if x ≥ 2^16 then piece 1 else []) ++
    (if x ≥ 2^32 then piece 2 else []) ++
    (if x ≥ 2^48 then piece 3 else [])

/- On entry the final argument is closest to the return address.
   The argument file has exactly n slots. -/
def code : CPU → Op n → Bytes
  | .x86, .load i => [0x48,0x8b,0x85] ++ le 4 (8*(n+1-i.val))
  | .x86, .literal w => immediate w
  | .x86, .save => [0x50]
  | .x86, .swap => [0x48,0x89,0xc1,0x58]
  | .x86, .add => [0x48,0x01,0xc8]
  | .x86, .sub => [0x48,0x29,0xc8]
  | .x86, .band => [0x48,0x21,0xc8]
  | .x86, .bor => [0x48,0x09,0xc8]
  | .x86, .bxor => [0x48,0x31,0xc8]
  | .x86, .bnot => [0x48,0xf7,0xd0]
  | .arm, .load i =>
    le 4 (0xd2800002 + (n+1-i.val)*32) ++ le 4 0x8b020fa2 ++ le 4 0xf9400040
  | .arm, .literal w => armImmediate w
  | .arm, .save => le 4 0xf81f8f80
  | .arm, .swap => le 4 0xaa0003e1 ++ le 4 0xf8408780
  | .arm, .add => le 4 0x8b010000
  | .arm, .sub => le 4 0xcb010000
  | .arm, .band => le 4 0x8a010000
  | .arm, .bor => le 4 0xaa010000
  | .arm, .bxor => le 4 0xca010000
  | .arm, .bnot => le 4 0xaa2003e0

def framed (cpu : CPU) (slots : Nat) (body : Bytes) : Bytes :=
  match cpu with
  | .x86 => [0x55,0x48,0x89,0xe5,0x48,0x81,0xec] ++ le 4 (8*slots) ++ body ++ [0xc9,0xc3]
  | .arm =>
    le 4 0xa9bf7b9d ++ le 4 0xaa1c03fd ++ le 4 (0xd2800002 + slots*32) ++ le 4 0xcb020f9c ++
    body ++ le 4 0xaa1d03fc ++ le 4 0xa8c17b9d ++ le 4 0xd65f03c0

def frame (cpu : CPU) (p : List (Op n)) : Bytes :=
  let full := framed cpu 0 (p.flatMap (code cpu))
  match cpu, p with
  | .x86, [.load _] =>
    if n = 1 then [0x48,0x8b,0x44,0x24,8,0xc3] else full
  | _, _ => full

def shiftCRC (s : Nat) : Nat :=
  if s % 2 = 1 then (s / 2) ^^^ 0x82f63b78 else s / 2

def crcByte (s b : Nat) : Nat :=
  let two := fun x => shiftCRC (shiftCRC x)
  let four := fun x => two (two x)
  four (four (s ^^^ b))

def envelope (cpu : CPU) (n slots : Nat) (body : Bytes) : Bytes :=
  let id := match cpu with | .x86 => 62 | .arm => 183
  let size := 40 + body.length
  let stack := 336 + 8*slots
  let bytes := [75,80,77,49] ++ le 4 id ++ le 4 n ++ le 4 32 ++ le 8 size ++ le 8 stack ++
    body ++ [75,82,78,49]
  bytes ++ le 4 (bytes.foldl crcByte 0xffffffff ^^^ 0xffffffff)

def packed (cpu : CPU) (t : Term n) : Bytes :=
  envelope cpu n (saves t) (frame cpu (program t []))

/- Match the separate specification one whole token at a time.
   Whitespace is permitted between tokens, never within them. -/
def ascii (s : String) : Bytes := s.toList.map Char.toNat

def spelling (names : List Bytes) : Term n → List Bytes
  | .arg i => [names[i.val]?.getD []]
  | .lit w => if w.toInt < 0 then [[45], ascii (toString w.toInt.natAbs)]
              else [ascii (toString w.toNat)]
  | .bnot a => [ascii "bnot", [40]] ++ spelling names a ++ [[41]]
  | .band a b => [ascii "bit", [40]] ++ spelling names a ++ [[44]] ++ spelling names b ++ [[41]]
  | .bor a b => [ascii "bor", [40]] ++ spelling names a ++ [[44]] ++ spelling names b ++ [[41]]
  | .bxor a b => [ascii "bxor", [40]] ++ spelling names a ++ [[44]] ++ spelling names b ++ [[41]]

def spaces (s : Bytes) := s.dropWhile fun b => [9,10,13,32].contains b

def reads (s : Bytes) : List Bytes → Bool
  | [] => (spaces s).isEmpty
  | tok :: toks =>
    let rest := spaces s
    rest.take tok.length == tok && reads (rest.drop tok.length) toks

def identifier (s : Bytes) : Bool :=
  let start := fun b => b == 95 || (65 ≤ b && b ≤ 90) || (97 ≤ b && b ≤ 122)
  match s with
  | [] => false
  | h :: t => start h && t.all (fun b => start b || (48 ≤ b && b ≤ 57)) && s != ascii "out"

def describes (source : Bytes) (names : List Bytes) (u : Term n) : Bool :=
  names.length == n && names.all identifier && decide names.Nodup &&
    reads source ([ascii "spec", [40]] ++ names.intersperse [44] ++
      [[41], [61], ascii "out", [61,61]] ++ spelling names u)

/- Each certificate binds both original byte strings. The implementation
   term is just a witness, reconstructed independently from the module.
   Even a mistaken witness must match the entire encoding and satisfy
   the stated formula. No compiler transcript is an input. -/
def CertifiedOps (cpu : CPU) (image source : Bytes) (names : List Bytes)
    (t u : Term n) (ops : List (Op n)) : Prop :=
  envelope cpu n (saves t) (frame cpu ops) = image ∧ describes source names u = true ∧
  ∀ (args : Env n) (a b : Word),
    run args (saves t) ⟨a,b,[]⟩ ops =
      some ⟨eval args u, scratch args b t, []⟩

def Certified (cpu : CPU) (image source : Bytes) (names : List Bytes)
    (t u : Term n) : Prop :=
  CertifiedOps cpu image source names t u (program t [])

theorem certify (cpu : CPU) (image source : Bytes) (names : List Bytes) (t u : Term n)
    (bytes : packed cpu t = image) (spec : describes source names u = true)
    (table : agrees t u = true) : Certified cpu image source names t u := by
  refine ⟨bytes, spec, ?_⟩
  intro args a b
  rw [execute args t _ _ (by simp), equal t u table]
  rfl

end Kern.WordReplay
#print axioms Kern.WordReplay.certify
