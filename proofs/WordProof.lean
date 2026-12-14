import Std

/- Word mode of the local checker. Inputs must already fit i64.
   Words represent signed values by their two's complement bits. -/
namespace Kern.WordProof

abbrev Word := BitVec 64
abbrev Env (n : Nat) := Fin n → Word

inductive Term (n : Nat) where
  | arg (k : Fin n)
  | lit (x : Word)
  | band (a b : Term n)
  | bor (a b : Term n)
  | bxor (a b : Term n)
  | bnot (a : Term n)

variable {n : Nat}

def eval (e : Env n) : Term n → Word
  | .arg k => e k
  | .lit x => x
  | .band a b => eval e a &&& eval e b
  | .bor a b => eval e a ||| eval e b
  | .bxor a b => eval e a ^^^ eval e b
  | .bnot a => ~~~ eval e a

/- A row is the compiler's assignment counter. Each input bit is
   broadcast to all positions, while literal positions stay unchanged. -/
def row (n q : Nat) : Env n := fun j =>
  if q.testBit j.val then ~~~0 else 0

def counter (e : Env n) (i : Nat) :=
  (BitVec.ofBoolListLE (List.ofFn fun k => (e k).getLsbD i)).toNat

theorem bound (e : Env n) (i : Nat) : counter e i < 2^n := by
  unfold counter
  apply BitVec.toNat_lt_twoPow_of_le
  simp

theorem broadcast (e : Env n) (i : Nat) (hi : i < 64) (k : Fin n) :
    (row n (counter e i) k).getLsbD i = (e k).getLsbD i := by
  have eq : (counter e i).testBit k.val = (e k).getLsbD i := by
    unfold counter
    rw [← BitVec.getLsbD, BitVec.getLsbD_ofBoolListLE]
    simp [List.getD, k.isLt]
  rw [row, eq]
  cases (e k).getLsbD i <;> simp only [Bool.false_eq_true, ite_false, ite_true, BitVec.getLsbD_not] <;> simp [hi]

theorem local_bit (e : Env n) (i : Nat) (hi : i < 64) (t : Term n) :
    (eval (row n (counter e i)) t).getLsbD i = (eval e t).getLsbD i := by
  induction t with
  | arg k => exact broadcast e i hi k
  | lit => rfl
  | band a b ha hb => simp only [eval, BitVec.getLsbD_and, ha, hb]
  | bor a b ha hb => simp only [eval, BitVec.getLsbD_or, ha, hb]
  | bxor a b ha hb => simp only [eval, BitVec.getLsbD_xor, ha, hb]
  | bnot a ha => simp only [eval, BitVec.getLsbD_not, ha]

/- Equalities, including the normalized negation of disequality,
   project in both directions. The domain check is true on words. -/
inductive Fact (n : Nat) where
  | truth (value : Bool)
  | eq (a b : Term n)
  | both (a b : Fact n)

def holds (e : Env n) : Fact n → Prop
  | .truth b => b = true
  | .eq a b => eval e a = eval e b
  | .both a b => holds e a ∧ holds e b

def atBit (e : Env n) (i : Nat) : Fact n → Prop
  | .truth b => b = true
  | .eq a b => (eval e a).getLsbD i = (eval e b).getLsbD i
  | .both a b => atBit e i a ∧ atBit e i b

theorem fact_iff (e : Env n) (a : Fact n) :
    holds e a ↔ ∀ i < 64, atBit (row n (counter e i)) i a := by
  induction a with
  | truth b =>
    constructor
    · exact fun h _ _ => h
    · exact fun h => h 0 (by decide)
  | eq a b =>
    constructor
    · intro eq i hi
      unfold holds at eq
      rw [atBit, local_bit e i hi, local_bit e i hi, eq]
    · intro h
      apply BitVec.eq_of_getLsbD_eq
      intro i hi
      have eq := h i hi
      rw [atBit, local_bit e i hi, local_bit e i hi] at eq
      exact eq
  | both a b ha hb =>
    simp only [holds, atBit, ha, hb, forall_and]

/- Inequality and implication are conclusion-only. A true implication
   between whole words need not be true at every position. -/
inductive Goal (n : Nat) where
  | fact (a : Fact n)
  | diff (a b : Term n)
  | both (a b : Goal n)
  | implies (a : Fact n) (b : Goal n)

def valid (e : Env n) : Goal n → Prop
  | .fact a => holds e a
  | .diff a b => eval e a ≠ eval e b
  | .both a b => valid e a ∧ valid e b
  | .implies a b => holds e a → valid e b

def lane (e : Env n) (i : Nat) : Goal n → Prop
  | .fact a => atBit e i a
  | .diff a b => (eval e a).getLsbD i ≠ (eval e b).getLsbD i
  | .both a b => lane e i a ∧ lane e i b
  | .implies a b => atBit e i a → lane e i b

theorem lift_goal (e : Env n) (g : Goal n)
    (h : ∀ i < 64, lane (row n (counter e i)) i g) : valid e g := by
  induction g with
  | fact a => exact (fact_iff e a).mpr h
  | diff a b =>
    intro eq
    have bad := h 0 (by decide)
    rw [lane, local_bit e 0 (by decide), local_bit e 0 (by decide), eq] at bad
    exact bad rfl
  | both a b ha hb =>
    exact And.intro (ha fun i hi => (h i hi).1) (hb fun i hi => (h i hi).2)
  | implies a b hb =>
    intro ha
    exact hb fun i hi => h i hi ((fact_iff e a).mp ha i hi)

theorem sound (assumptions : Fact n) (claim : Goal n)
    (checked : ∀ q < 2^n, ∀ i < 64,
      atBit (row n q) i assumptions → lane (row n q) i claim) :
    ∀ e : Env n, holds e assumptions → valid e claim := by
  intro e h
  apply lift_goal
  intro i hi
  exact checked _ (bound e i) i hi ((fact_iff e assumptions).mp h i hi)

def vote : Term 3 :=
  .bor (.band (.arg 0) (.arg 1)) (.band (.arg 2) (.bxor (.arg 0) (.arg 1)))

def mask : Term 3 :=
  .bor (.band (.arg 0) (.arg 2)) (.band (.arg 1) (.bnot (.arg 2)))

def inputs (a b c : Word) : Env 3 := fun i =>
  match i.val with
  | 0 => a
  | 1 => b
  | _ => c

theorem majority (a b c : Word) :
    eval (inputs a b c) vote = (a &&& b) ||| (a &&& c) ||| (b &&& c) := by
  change (a &&& b) ||| (c &&& (a ^^^ b)) = _
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_or, BitVec.getLsbD_xor]
  cases a.getLsbD i <;> cases b.getLsbD i <;> cases c.getLsbD i <;> rfl

theorem selection (a b m : Word) :
    eval (inputs a b m) mask = b ^^^ ((a ^^^ b) &&& m) := by
  change (a &&& m) ||| (b &&& (~~~m)) = _
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_or, BitVec.getLsbD_xor,
    BitVec.getLsbD_not, decide_eq_true hi]
  cases a.getLsbD i <;> cases b.getLsbD i <;> cases m.getLsbD i <;> rfl

theorem repair (x p q r : Word) (pq : p &&& q = 0#64)
    (pr : p &&& r = 0#64) (qr : q &&& r = 0#64) :
    eval (inputs (x ^^^ p) (x ^^^ q) (x ^^^ r)) vote = x := by
  rw [majority]
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  have hpq := congrArg (fun v : Word => v.getLsbD i) pq
  have hpr := congrArg (fun v : Word => v.getLsbD i) pr
  have hqr := congrArg (fun v : Word => v.getLsbD i) qr
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_or, BitVec.getLsbD_xor] at *
  cases hx : x.getLsbD i <;> cases ha : p.getLsbD i <;>
    cases hb : q.getLsbD i <;> cases hc : r.getLsbD i <;>
    first | rfl | simp [ha,hb,hc] at hpq hpr hqr

theorem shared (x p : Word) :
    eval (inputs (x ^^^ p) x (x ^^^ p)) vote = x ^^^ p := by
  rw [majority]
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_or]
  cases (x ^^^ p).getLsbD i <;> cases x.getLsbD i <;> rfl

theorem signed_in (x : Int) (lo : -(2^63) ≤ x) (hi : x < 2^63) :
    (BitVec.ofInt 64 x).toInt = x := by
  rw [BitVec.toInt_ofInt]
  apply Int.bmod_eq_of_le <;> omega

theorem signed_out (x : Word) :
    -(2^63) ≤ x.toInt ∧ x.toInt < 2^63 ∧ BitVec.ofInt 64 x.toInt = x :=
  ⟨BitVec.le_toInt x, BitVec.toInt_lt, BitVec.ofInt_toInt⟩

end Kern.WordProof

#print axioms Kern.WordProof.sound
#print axioms Kern.WordProof.repair
