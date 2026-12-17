import WordProof

namespace Kern.WordProof

variable {n : Nat}

/- If the operands have no set bit in common, even the sign bit
   cannot carry. This equality is over Int, without modular wrap. -/
theorem disjoint_add (x y : Word) (h : x &&& y = 0#64) :
    (x ^^^ y).toInt = x.toInt + y.toInt := by
  have same : x ^^^ y = x ||| y := by
    apply BitVec.eq_of_getLsbD_eq
    intro i _
    have hi := congrArg (fun v : Word => v.getLsbD i) h
    simp only [BitVec.getLsbD_and, BitVec.getLsbD_zero] at hi
    rw [BitVec.getLsbD_xor, BitVec.getLsbD_or]
    cases hx : x.getLsbD i <;> cases hy : y.getLsbD i <;>
      first | rfl | simp [hx, hy] at hi
  rw [same, ← BitVec.add_eq_or_of_and_eq_zero _ _ h, BitVec.toInt_add_of_not_saddOverflow]
  have hs := congrArg BitVec.msb h
  simp only [BitVec.msb_and, BitVec.msb_zero] at hs
  rw [BitVec.saddOverflow_eq, BitVec.add_eq_or_of_and_eq_zero _ _ h, BitVec.msb_or]
  cases hx : x.msb <;> cases hy : y.msb <;> simp_all

theorem contained_sub (x y : Word) (h : ~~~x &&& y = 0#64) :
    (x ^^^ y).toInt = x.toInt - y.toInt := by
  have disjoint : (x ^^^ y) &&& y = 0#64 := by
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    have hp := congrArg (fun v : Word => v.getLsbD i) h
    simp only [BitVec.getLsbD_and, BitVec.getLsbD_not, BitVec.getLsbD_zero, hi] at hp
    rw [BitVec.getLsbD_and, BitVec.getLsbD_xor, BitVec.getLsbD_zero]
    cases hx : x.getLsbD i <;> cases hy : y.getLsbD i <;>
      first | rfl | simp [hx, hy] at hp
  have eq := disjoint_add _ _ disjoint
  rw [BitVec.xor_assoc, BitVec.xor_self, BitVec.xor_zero] at eq
  omega

/- A row only needs to be admissible at the bit under consideration.
   Requiring the entire broadcast row to satisfy the premise would
   incorrectly discard solutions assembled from several rows. -/
theorem guarded_fields (a b : Term n) (remove : Bool) (prior : Fact n)
    (check : ∀ q < 2^n, ∀ i < 64, atBit (row n q) i prior →
      (((if remove then ~~~eval (row n q) a else eval (row n q) a) &&&
        eval (row n q) b).getLsbD i) = false)
    (e : Env n) (admitted : holds e prior) :
    (eval e (.bxor a b)).toInt =
      if remove then (eval e a).toInt - (eval e b).toInt
      else (eval e a).toInt + (eval e b).toInt := by
  let left := if remove then Term.bnot a else a
  have ok : eval e (.band left b) = 0#64 := by
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    rw [← local_bit e i hi, BitVec.getLsbD_zero]
    have h := check (counter e i) (bound e i) i hi ((fact_iff e prior).mp admitted i hi)
    cases hr : remove <;> simpa [left, eval, hr] using h
  cases hr : remove
  · exact disjoint_add _ _ (by simpa [left, eval, hr] using ok)
  · exact contained_sub _ _ (by simpa [left, eval, hr] using ok)

/- Without earlier equalities, every position of every row must pass. -/
theorem fields (a b : Term n) (remove : Bool)
    (check : ∀ q < 2^n,
      (if remove then ~~~eval (row n q) a else eval (row n q) a) &&& eval (row n q) b = 0#64)
    (e : Env n) :
    (eval e (.bxor a b)).toInt =
      if remove then (eval e a).toInt - (eval e b).toInt
      else (eval e a).toInt + (eval e b).toInt := by
  apply guarded_fields a b remove (.truth true) _ e rfl
  intro q hq i _ _
  rw [check q hq, BitVec.getLsbD_zero]

/- examples/replace-bits.kn first removes the selected bits of x, then
   adds the selected bits of y. Both intermediate results fit i64. -/
theorem replace_bits (x y m : Word) :
    x.toInt - (x &&& m).toInt + (y &&& m).toInt =
      ((x &&& ~~~m) ||| (y &&& m)).toInt := by
  have clear : ~~~x &&& (x &&& m) = 0#64 := by
    ext i
    cases hx : x[i] <;> simp [hx]
  have add : (x ^^^ (x &&& m)) &&& (y &&& m) = 0#64 := by
    ext i
    simp only [BitVec.getElem_and, BitVec.getElem_xor, BitVec.getElem_zero]
    cases x[i] <;> cases y[i] <;> cases m[i] <;> rfl
  rw [← contained_sub _ _ clear, ← disjoint_add _ _ add]
  apply congrArg BitVec.toInt
  ext i
  simp only [BitVec.getElem_and, BitVec.getElem_xor, BitVec.getElem_or, BitVec.getElem_not]
  cases x[i] <;> cases y[i] <;> cases m[i] <;> rfl

/- Slots are numbered in evaluation order. On a fixed search path,
   uses lists exactly the operands needed by a result. For a conditional
   this includes the selected data arm. Guard comparisons, fits tests
   and both sides of an ordering constraint are independently required. -/
def demand (uses : Nat → Nat → Prop) : Nat → (Nat → Prop) → Nat → Prop
  | 0, needed => needed
  | n+1, needed => demand uses n (fun j => needed j ∨ (needed n ∧ uses n j))

theorem retains (uses : Nat → Nat → Prop) (n : Nat) (needed : Nat → Prop) (i : Nat)
    (h : needed i) : demand uses n needed i := by
  induction n generalizing needed with
  | zero => exact h
  | succ n ih => exact ih _ (Or.inl h)

/- Omitted slots can have arbitrary values. At each demanded slot the
   caller must show that equal operands give the correct result, e.g.
   by guarded_fields. A single reverse scan suffices even with sharing. -/
theorem demand_sound {α : Type} (uses : Nat → Nat → Prop)
    (earlier : ∀ i j, uses i j → j < i) (actual projected : Nat → α)
    (n : Nat) (needed : Nat → Prop)
    (step : ∀ i < n, demand uses n needed i →
      (∀ j, uses i j → actual j = projected j) → actual i = projected i) :
    ∀ i < n, needed i → actual i = projected i := by
  induction n generalizing needed with
  | zero => intro i hi; exact False.elim (Nat.not_lt_zero i hi)
  | succ n ih =>
    let next := fun j => needed j ∨ (needed n ∧ uses n j)
    have smaller := ih next (fun i hi => step i (Nat.lt_succ_of_lt hi))
    intro i hi wanted
    rcases Nat.lt_or_eq_of_le (Nat.le_of_lt_succ hi) with below | rfl
    · exact smaller i below (Or.inl wanted)
    · apply step i hi (retains uses _ _ i wanted)
      exact fun j read => smaller j (earlier i j read) (Or.inr ⟨wanted, read⟩)

/- Forward replay relates a machine result to its mathematical value
   and records when it may be used. A comparison or word operation is
   a total binary function on exact operands. Unary operations can
   supply a constant second argument. Boolean shortcuts are choices. -/
inductive Audit : {α : Type} → α → α → Prop → Prop where
  | input {α : Type} (x : α) : Audit x x True
  | apply {α β γ : Type} {x a : α} {y b : β} {p q : Prop} (f : α → β → γ) :
      Audit x a p → Audit y b q → Audit (f x y) (f a b) (p ∧ q)
  | add {x y : Word} {a b : Int} {p q : Prop} :
      Audit x.toInt a p → Audit y.toInt b q →
      Audit (x+y).toInt (a+b) (p ∧ q ∧ ¬ x.saddOverflow y)
  | sub {x y : Word} {a b : Int} {p q : Prop} :
      Audit x.toInt a p → Audit y.toInt b q →
      Audit (x-y).toInt (a-b) (p ∧ q ∧ ¬ x.ssubOverflow y)
  | choose {α : Type} {g h : Bool} {x a y b : α} {r p q : Prop} :
      Audit g h r → Audit x a p → Audit y b q →
      Audit (if g then x else y) (if h then a else b) (r ∧ (if g then p else q))

theorem audit_sound {α : Type} {x a : α} {p : Prop} (run : Audit x a p) : p → x = a := by
  induction run with
  | input => exact fun _ => rfl
  | apply f _ _ left right =>
    intro h
    rw [left h.1, right h.2]
  | add _ _ left right =>
    intro h
    rw [BitVec.toInt_add_of_not_saddOverflow h.2.2, left h.1, right h.2.1]
  | sub _ _ left right =>
    intro h
    rw [BitVec.toInt_sub_of_not_ssubOverflow h.2.2, left h.1, right h.2.1]
  | @choose _ g _ _ _ _ _ _ _ _ _ _ _ guard yes no =>
    intro h
    rw [← guard h.1]
    cases g
    · exact no h.2
    · exact yes h.2

/- examples/reserve-bits.kn. Under the free-bit guard, the selected
   addition and its inverse subtraction are exact signed operations. -/
theorem reserve_release (x m : Word) (free : x &&& m = 0#64) :
    (x ^^^ m).toInt = x.toInt + m.toInt ∧
    (x ^^^ m) &&& m = m ∧ (x ^^^ m).toInt - m.toInt = x.toInt := by
  have sum := disjoint_add x m free
  refine ⟨sum, ?_, by omega⟩
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  have h := congrArg (fun v : Word => v.getLsbD i) free
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_zero] at h
  rw [BitVec.getLsbD_and, BitVec.getLsbD_xor]
  cases hx : x.getLsbD i <;> cases hm : m.getLsbD i <;>
    first | rfl | simp [hx, hm] at h

end Kern.WordProof

#print axioms Kern.WordProof.fields
#print axioms Kern.WordProof.guarded_fields
#print axioms Kern.WordProof.replace_bits
#print axioms Kern.WordProof.demand_sound
#print axioms Kern.WordProof.audit_sound
#print axioms Kern.WordProof.reserve_release
