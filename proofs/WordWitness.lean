import WordProof

/- Each bit position may require a different assignment of input bits.
   Only whole-word conjunctions of the facts in WordProof decompose
   in both directions. This argument does not distribute inequalities. -/
namespace Kern.WordProof

variable {n : Nat}

private theorem digit {w : Nat} (f : Fin w → Bool) (i : Fin w) :
    (BitVec.ofBoolListLE (List.ofFn f)).getLsbD i.val = f i := by
  rw [BitVec.getLsbD_ofBoolListLE]
  simp [List.getD, i.isLt]

def assemble (n : Nat) (pick : Fin 64 → Nat) : Env n := fun k =>
  BitVec.ofBoolListLE (List.ofFn fun i : Fin 64 => (pick i).testBit k.val)

theorem assembled_row (pick : Fin 64 → Nat) (i : Fin 64) :
    row n (counter (assemble n pick) i.val) = row n (pick i) := by
  funext k
  have h : (counter (assemble n pick) i.val).testBit k.val = (pick i).testBit k.val := by
    unfold counter
    rw [← BitVec.getLsbD, BitVec.getLsbD_ofBoolListLE]
    simp [List.getD, k.isLt, assemble]
    exact digit (fun j : Fin 64 => (pick j).testBit k.val) i
  simp only [row, h]

theorem feasible (a : Fact n) :
    (∃ e : Env n, holds e a) ↔
    ∀ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a := by
  constructor
  · rintro ⟨e, h⟩ i
    exact ⟨_, bound e i.val, (fact_iff e a).mp h i.val i.isLt⟩
  · intro h
    let pick := fun i => Classical.choose (h i)
    refine ⟨assemble n pick, (fact_iff _ _).mpr ?_⟩
    intro i hi
    let j : Fin 64 := ⟨i,hi⟩
    rw [assembled_row pick j]
    exact (Classical.choose_spec (h j)).2

/- A refutation of a disequality must make its operands equal at
   every bit. One impossible position therefore suffices for a proof. -/
theorem separate (a : Fact n) (x y : Term n) :
    (∀ e : Env n, holds e a → eval e x ≠ eval e y) ↔
      ∃ i : Fin 64, ∀ q < 2^n, atBit (row n q) i.val a →
        (eval (row n q) x).getLsbD i.val ≠ (eval (row n q) y).getLsbD i.val := by
  have neg := not_congr (feasible (.both a (.eq x y)))
  simpa [holds, atBit, Classical.not_forall] using neg

/- A whole-word inequality in the assumptions needs a single position
   where its operands can differ under the same equalities. These can
   include the equality obtained by negating a disequality goal. -/
theorem guarded (a : Fact n) (x y : Term n) :
    (∃ e : Env n, holds e a ∧ eval e x ≠ eval e y) ↔
      (∀ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a) ∧
      (∃ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a ∧
        (eval (row n q) x).getLsbD i.val ≠ (eval (row n q) y).getLsbD i.val) := by
  constructor
  · rintro ⟨e, ha, hd⟩
    refine ⟨(feasible a).mp ⟨e, ha⟩, Classical.byContradiction fun noBit => ?_⟩
    apply hd
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    apply Classical.byContradiction
    intro hne
    apply noBit
    refine ⟨⟨i, hi⟩, _, bound e i, (fact_iff e a).mp ha i hi, ?_⟩
    simpa only [local_bit e i hi] using hne
  · rintro ⟨allBits, i, q, _, hi, diff⟩
    let pick (j : Fin 64) := if j = i then q else Classical.choose (allBits j)
    refine ⟨assemble n pick, (fact_iff _ _).mpr ?_, ?_⟩
    · intro k hk
      let j : Fin 64 := ⟨k, hk⟩
      rw [assembled_row pick j]
      change atBit (row n (pick j)) j.val a
      by_cases h : j = i
      · simpa [pick, h] using hi
      · simpa [pick, h] using (Classical.choose_spec (allBits j)).2
    · intro eq
      apply diff
      have hx := local_bit (assemble n pick) i.val i.isLt x
      have hy := local_bit (assemble n pick) i.val i.isLt y
      rw [assembled_row pick i, eq] at hx
      rw [assembled_row pick i] at hy
      simpa [pick] using hx.trans hy.symm

/- The native implementation replaces the same set of positions in
   every input. The mask selects new bits where a row is admissible and
   either no previous row was found or this row falsifies the goal. -/
theorem pick_bits (old fresh seen eligible goal : Word) :
    let m := eligible &&& ~~~(seen &&& goal)
    old ^^^ ((old ^^^ fresh) &&& m) = (fresh &&& m) ||| (old &&& ~~~m) := by
  intro m
  rw [BitVec.xor_comm old fresh]
  exact (selection fresh old m).symm

end Kern.WordProof

#print axioms Kern.WordProof.feasible
#print axioms Kern.WordProof.separate
#print axioms Kern.WordProof.guarded
#print axioms Kern.WordProof.pick_bits
