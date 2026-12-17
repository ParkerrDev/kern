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

end Kern.WordProof

#print axioms Kern.WordProof.fields
#print axioms Kern.WordProof.guarded_fields
#print axioms Kern.WordProof.replace_bits
