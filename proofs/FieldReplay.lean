import WordArithmetic
import WordStack

/- Reconstruct the actual operators while projecting carry-free arithmetic
   to word terms. Check each intermediate separately, before using XOR. -/
namespace Kern.FieldReplay
open WordProof WordReplay

inductive Binary where
  | band | bor | bxor | add | sub

inductive Expr (n : Nat) where
  | arg (k : Fin n)
  | lit (x : Word)
  | bnot (x : Expr n)
  | bin (op : Binary) (x y : Expr n)

variable {n : Nat}

def Binary.term (x y : Term n) : Binary → Term n
  | .band => .band x y
  | .bor => .bor x y
  | .bxor | .add | .sub => .bxor x y

def Binary.op : Binary → Op n
  | .band => .band
  | .bor => .bor
  | .bxor => .bxor
  | .add => .add
  | .sub => .sub

def Binary.check (x y : Term n) : Binary → Bool
  | .add => agrees (.band x y) (.lit 0)
  | .sub => agrees (.band (.bnot x) y) (.lit 0)
  | _ => true

def project : Expr n → Term n
  | .arg i => .arg i
  | .lit w => .lit w
  | .bnot x => .bnot (project x)
  | .bin op x y => op.term (project x) (project y)

def safe : Expr n → Bool
  | .arg _ | .lit _ => true
  | .bnot x => safe x
  | .bin op x y => safe x && safe y && op.check (project x) (project y)

def instructions : Expr n → List (Op n) → List (Op n)
  | .arg i, k => .load i :: k
  | .lit w, k => .literal w :: k
  | .bnot x, k => instructions x (.bnot :: k)
  | .bin op x y, k => instructions x (.save :: instructions y (.swap :: op.op :: k))

private theorem exact_mod (w : Word) : w.toInt.bmod (2^64) = w.toInt := by
  rw [← BitVec.toInt_ofInt, BitVec.ofInt_toInt]

theorem binary_step (args : Env n) (x y : Term n) (op : Binary)
    (ok : op.check x y = true) (limit : Nat) (stack : List Word) :
    step args limit ⟨eval args x, eval args y, stack⟩ op.op =
      some ⟨eval args (op.term x y), eval args y, stack⟩ := by
  cases op with
  | band | bor | bxor => rfl
  | add =>
    have h := disjoint_add (eval args x) (eval args y) (equal _ _ ok args)
    have add : eval args x + eval args y = eval args x ^^^ eval args y := by
      apply BitVec.toInt_inj.mp
      rw [BitVec.toInt_add, ← h, exact_mod]
    simp only [Binary.op, step, add, h, ite_true]
    rfl
  | sub =>
    have h := contained_sub (eval args x) (eval args y) (equal _ _ ok args)
    have sub : eval args x - eval args y = eval args x ^^^ eval args y := by
      apply BitVec.toInt_inj.mp
      rw [BitVec.toInt_sub, ← h, exact_mod]
    simp only [Binary.op, step, sub, h, ite_true]
    rfl

theorem execute (args : Env n) (t : Expr n) (ok : safe t = true)
    (s : State) (limit : Nat) (space : s.stack.length + saves (project t) ≤ limit)
    (k : List (Op n)) :
    run args limit s (instructions t k) =
      run args limit ⟨eval args (project t), scratch args s.b (project t), s.stack⟩ k := by
  induction t generalizing s k with
  | arg | lit => rfl
  | bnot x ih =>
    rw [instructions, ih ok s (by simpa [project, saves] using space)]
    rfl
  | bin op x y left right =>
    simp only [safe, Bool.and_eq_true] at ok
    have size : saves (project (.bin op x y)) =
        saves (project x) + saves (project y) + 1 := by cases op <;> rfl
    rw [size] at space
    have room : s.stack.length < limit := by omega
    rw [instructions, left ok.1.1 s (by omega)]
    simp only [run, step, room, ite_true, Option.bind_some]
    rw [right ok.1.2 _ (by simp only [List.length_cons]; omega)]
    rw [run, step, Option.bind_some, run, binary_step _ _ _ _ ok.2, Option.bind_some]
    cases op <;> rfl

def packed (cpu : CPU) (t : Expr n) : Bytes :=
  envelope cpu n (saves (project t)) (frame cpu (instructions t []))

theorem certify (cpu : CPU) (image source : Bytes) (names : List Bytes)
    (t : Expr n) (u : Term n)
    (bytes : packed cpu t = image) (spec : describes source names u = true)
    (valid : safe t = true) (table : agrees (project t) u = true) :
    CertifiedOps cpu image source names (project t) u (instructions t []) := by
  refine ⟨bytes, spec, ?_⟩
  intro args a b
  rw [execute args t valid _ _ (by simp), equal _ _ table]
  rfl

end Kern.FieldReplay
#print axioms Kern.FieldReplay.certify
