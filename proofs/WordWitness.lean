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

/- Two differences can use separate positions. If both require one
   position, the same admissible row must exhibit both differences. -/
def witnessAt (a : Fact n) (x y : Term n) (i : Fin 64) (q : Nat) : Prop :=
  q < 2^n ∧ atBit (row n q) i.val a ∧
    (eval (row n q) x).getLsbD i.val ≠ (eval (row n q) y).getLsbD i.val

private theorem locate (e : Env n) (a : Fact n) (x y : Term n)
    (ha : holds e a) (hd : eval e x ≠ eval e y) :
    ∃ i : Fin 64, witnessAt a x y i (counter e i.val) := by
  apply Classical.byContradiction
  intro none
  apply hd
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  apply Classical.byContradiction
  intro diff
  apply none
  refine ⟨⟨i, hi⟩, bound e i, (fact_iff e a).mp ha i hi, ?_⟩
  simpa only [local_bit e i hi] using diff

private theorem realize (pick : Fin 64 → Nat) (a : Fact n) (x y : Term n)
    (i : Fin 64) (h : witnessAt a x y i (pick i)) :
    eval (assemble n pick) x ≠ eval (assemble n pick) y := by
  intro eq
  apply h.2.2
  have hx := local_bit (assemble n pick) i.val i.isLt x
  have hy := local_bit (assemble n pick) i.val i.isLt y
  rw [assembled_row pick i, eq] at hx
  rw [assembled_row pick i] at hy
  exact hx.trans hy.symm

theorem paired (a : Fact n) (x y u v : Term n) :
    (∃ e : Env n, holds e a ∧ eval e x ≠ eval e y ∧ eval e u ≠ eval e v) ↔
      (∀ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a) ∧
      (∃ i j : Fin 64, ∃ q r : Nat, witnessAt a x y i q ∧
        witnessAt a u v j r ∧ (i = j → q = r)) := by
  constructor
  · rintro ⟨e, ha, hxy, huv⟩
    obtain ⟨i, hi⟩ := locate e a x y ha hxy
    obtain ⟨j, hj⟩ := locate e a u v ha huv
    refine ⟨(feasible a).mp ⟨e, ha⟩, i, j, _, _, hi, hj, ?_⟩
    exact fun h => congrArg (fun k : Fin 64 => counter e k.val) h
  · rintro ⟨allBits, i, j, q, r, hi, hj, same⟩
    let pick (k : Fin 64) := if k = j then r else if k = i then q else Classical.choose (allBits k)
    have pi : pick i = q := by
      by_cases h : i = j
      · simp [pick, h, same h]
      · simp [pick, h]
    have pj : pick j = r := by simp [pick]
    refine ⟨assemble n pick, (fact_iff _ _).mpr ?_,
      realize pick a x y i (pi.symm ▸ hi), realize pick a u v j (pj.symm ▸ hj)⟩
    intro k hk
    let t : Fin 64 := ⟨k, hk⟩
    rw [assembled_row pick t]
    change atBit (row n (pick t)) t.val a
    by_cases h : t = j
    · rw [h, pj]
      exact hj.2.1
    by_cases g : t = i
    · rw [g, pi]
      exact hi.2.1
    simpa [pick, h, g] using (Classical.choose_spec (allBits t)).2

/- The differences can include a failed equality as well as any finite
   list of premise inequalities. Each position can contribute at most one
   row. A transition unions all its differences with the previous
   state, or leaves the state alone. -/
variable {k : Nat}

abbrev Differences (n k : Nat) := Fin k → Term n × Term n
abbrev Covered (k : Nat) := Fin k → Prop

def marks (a : Fact n) (d : Differences n k) (i : Fin 64) (q : Nat) : Covered k :=
  fun j => witnessAt a (d j).1 (d j).2 i q

def reaches (a : Fact n) (d : Differences n k) : List (Fin 64) → Covered k → Prop
  | [], s => ∀ j, ¬ s j
  | i :: rest, s => reaches a d rest s ∨
      ∃ t q, reaches a d rest t ∧ q < 2^n ∧ atBit (row n q) i.val a ∧
        ∀ j, s j ↔ t j ∨ marks a d i q j

private theorem accumulate (e : Env n) (a : Fact n) (d : Differences n k) (ok : holds e a)
    (is : List (Fin 64)) :
    reaches a d is (fun j => ∃ i ∈ is, marks a d i (counter e i.val) j) := by
  induction is with
  | nil => simp [reaches]
  | cons i is ih =>
    rw [reaches]
    right
    refine ⟨_, counter e i.val, ih, bound e i.val, (fact_iff e a).mp ok i.val i.isLt, ?_⟩
    intro j
    simp [or_comm]

/- The choices from earlier positions remain valid because no position
   occurs twice. Skipped positions keep an arbitrary admissible row. -/
private theorem reconstruct (a : Fact n) (d : Differences n k)
    (available : ∀ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a)
    (is : List (Fin 64)) (unique : is.Nodup) (s : Covered k) (reach : reaches a d is s) :
    ∃ pick : Fin 64 → Nat, (∀ i, atBit (row n (pick i)) i.val a) ∧
      ∀ j, s j → ∃ i ∈ is, marks a d i (pick i) j := by
  induction is generalizing s with
  | nil =>
    exact ⟨fun i => Classical.choose (available i),
           fun i => (Classical.choose_spec (available i)).2,
           fun j h => False.elim ((show ∀ j, ¬ s j from reach) j h)⟩
  | cons i is ih =>
    obtain ⟨fresh, rest⟩ := List.nodup_cons.mp unique
    rw [reaches] at reach
    rcases reach with same | ⟨t,q,prev,_,ok,step⟩
    · obtain ⟨pick, valid, found⟩ := ih rest _ same
      refine ⟨pick, valid, ?_⟩
      intro j hj
      obtain ⟨k,hk,mark⟩ := found j hj
      exact ⟨k,List.mem_cons_of_mem _ hk,mark⟩
    · obtain ⟨pick, valid, found⟩ := ih rest _ prev
      refine ⟨fun k => if k = i then q else pick k, ?_, ?_⟩
      · intro k
        by_cases eq : k = i
        · simpa [eq] using ok
        · simpa [eq] using valid k
      · intro j hj
        rcases (step j).mp hj with old | here
        · obtain ⟨k,hk,mark⟩ := found j old
          have ne : k ≠ i := fun eq => fresh (eq ▸ hk)
          exact ⟨k,List.mem_cons_of_mem _ hk,by simpa [ne] using mark⟩
        · exact ⟨i,by simp,by simpa using here⟩

theorem cover (a : Fact n) (d : Differences n k) (order : List (Fin 64))
    (unique : order.Nodup) (full : ∀ i, i ∈ order) :
    (∃ e : Env n, holds e a ∧ ∀ j, eval e (d j).1 ≠ eval e (d j).2) ↔
      (∀ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a) ∧
      reaches a d order (fun _ => True) := by
  constructor
  · rintro ⟨e,ok,diff⟩
    refine ⟨(feasible a).mp ⟨e,ok⟩, ?_⟩
    have all : (fun j => ∃ i ∈ order, marks a d i (counter e i.val) j) =
        (fun _ => True) := by
      funext j
      obtain ⟨i,h⟩ := locate e a _ _ ok (diff j)
      exact propext (iff_true_intro ⟨i,full i,h⟩)
    rw [← all]
    exact accumulate e a d ok _
  · rintro ⟨available,reach⟩
    obtain ⟨pick,valid,found⟩ := reconstruct a d available _ unique _ reach
    refine ⟨assemble n pick, (fact_iff _ _).mpr ?_, ?_⟩
    · intro i hi
      let k : Fin 64 := ⟨i,hi⟩
      rw [assembled_row pick k]
      exact valid k
    · intro j
      obtain ⟨i,_,h⟩ := found j trivial
      exact realize pick a _ _ i h

/- A word holds the reachable subsets for up to six differences. Each
   bit index is itself a mask. Read the previous word while forming
   the new one, so a position never contributes two different rows. -/
private def unpack (s : BitVec k) : Covered k := fun j => s.getLsbD j.val

private noncomputable def pack (s : Covered k) : BitVec k := by
  classical
  exact (BitVec.ofBoolListLE (List.ofFn fun j => decide (s j))).setWidth k

private theorem pack_test (s : Covered k) (j : Fin k) :
    unpack (pack s) j ↔ s j := by
  classical
  unfold unpack pack
  rw [BitVec.getLsbD_setWidth, digit (fun t => decide (s t)) j]
  simp

private theorem union_test (s t : BitVec k) (m : Covered k) :
    (t ||| pack m) = s ↔ ∀ j, unpack s j ↔ unpack t j ∨ m j := by
  have bit (j : Fin k) : unpack (t ||| pack m) j ↔ unpack t j ∨ m j := by
    rw [← pack_test m j]
    simp [unpack]
  constructor
  · rintro rfl
    exact bit
  · intro h
    apply BitVec.eq_of_getLsbD_eq
    intro i hi
    exact Bool.eq_iff_iff.mpr ((bit ⟨i,hi⟩).trans (h ⟨i,hi⟩).symm)

private def insert (w : Word) (s : BitVec k) := w ||| (1#64 <<< s.toNat)

private theorem inserted (hk : k ≤ 6) (w : Word) (s t : BitVec k) :
    (insert w t).getLsbD s.toNat ↔ w.getLsbD s.toNat ∨ t = s := by
  have bound : s.toNat < 64 := Nat.lt_of_lt_of_le s.isLt (Nat.pow_le_pow_right (by decide) hk)
  have same : t = s ↔ t.toNat = s.toNat := ⟨congrArg BitVec.toNat, BitVec.eq_of_toNat_eq⟩
  simp only [insert, BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft, BitVec.getLsbD_one,
    Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_eq_eq_not, Bool.not_true,
    decide_eq_true_eq, decide_eq_false_iff_not, same]
  apply or_congr_right
  omega

private theorem inserted_all (hk : k ≤ 6) (w : Word) (s : BitVec k) (xs : List (BitVec k)) :
    (xs.foldl insert w).getLsbD s.toNat ↔ w.getLsbD s.toNat ∨ s ∈ xs := by
  induction xs generalizing w with
  | nil => simp
  | cons x xs ih =>
    rw [List.foldl_cons, ih, inserted hk, List.mem_cons, eq_comm (a := x), or_assoc]

private noncomputable def successors (a : Fact n) (d : Differences n k) (i : Fin 64)
    (before : Word) : List (BitVec k) := by
  classical
  exact (List.finRange (2^k)).flatMap fun f =>
    let t := BitVec.ofFin f
    ((List.range (2^n)).filter fun q =>
      decide (before.getLsbD t.toNat ∧ atBit (row n q) i.val a)).map fun q =>
        t ||| pack (marks a d i q)

noncomputable def bitmap (a : Fact n) (d : Differences n k) : List (Fin 64) → Word
  | [] => 1#64
  | i :: is =>
    let before := bitmap a d is
    (successors a d i before).foldl insert before

private theorem bitmap_test (hk : k ≤ 6) (a : Fact n) (d : Differences n k)
    (is : List (Fin 64)) (s : BitVec k) :
    (bitmap a d is).getLsbD s.toNat ↔ reaches a d is (unpack s) := by
  induction is generalizing s with
  | nil =>
    rw [bitmap, reaches]
    simp only [BitVec.getLsbD_one, decide_eq_true (by decide : 0 < 64), Bool.true_and,
      decide_eq_true_eq]
    constructor
    · intro h
      have z : s = 0#k := BitVec.eq_of_toNat_eq h
      simp [z, unpack]
    · intro h
      have z : s = 0#k := by
        apply BitVec.eq_of_getLsbD_eq
        intro j hj
        simpa [unpack] using h ⟨j,hj⟩
      simp [z]
  | cons i is ih =>
    rw [bitmap, inserted_all hk, ih, reaches]
    simp only [successors, List.mem_flatMap, List.mem_finRange, true_and, List.mem_map,
      List.mem_filter, List.mem_range, decide_eq_true_eq, ih, union_test]
    apply or_congr_right
    constructor
    · rintro ⟨f,q,⟨bound,prev,ok⟩,step⟩
      exact ⟨_,q,prev,bound,ok,step⟩
    · rintro ⟨t,q,prev,bound,ok,step⟩
      have inverse : unpack (pack t) = t := funext fun j => propext (pack_test t j)
      refine ⟨(pack t).toFin,q,?_⟩
      simpa only [BitVec.ofFin_toFin, inverse] using And.intro (And.intro bound (And.intro prev ok)) step

theorem bitmap_cover (hk : k ≤ 6) (a : Fact n) (d : Differences n k)
    (order : List (Fin 64)) (unique : order.Nodup) (full : ∀ i, i ∈ order) :
    (∃ e : Env n, holds e a ∧ ∀ j, eval e (d j).1 ≠ eval e (d j).2) ↔
      (∀ i : Fin 64, ∃ q < 2^n, atBit (row n q) i.val a) ∧
      (bitmap a d order).getLsbD (2^k - 1) := by
  have top : unpack (BitVec.allOnes k) = fun _ => True := by
    funext j
    simp [unpack, j.isLt]
  rw [cover a d order unique full, ← BitVec.toNat_allOnes, bitmap_test hk, top]

/- The residual error after voting is exactly the majority of the
   error masks. This also describes simultaneous overlapping faults. -/
theorem error_mask (x p q r : Word) :
    eval (inputs (x ^^^ p) (x ^^^ q) (x ^^^ r)) vote ^^^ x = eval (inputs p q r) vote := by
  rw [majority, majority]
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_or, BitVec.getLsbD_xor]
  cases x.getLsbD i <;> cases p.getLsbD i <;>
    cases q.getLsbD i <;> cases r.getLsbD i <;> rfl

theorem overlap (x p q r : Word) (qr : q &&& r ≠ 0#64) :
    eval (inputs (x ^^^ p) (x ^^^ q) (x ^^^ r)) vote ≠ x := by
  intro intact
  apply qr
  have h := error_mask x p q r
  rw [intact, BitVec.xor_self, majority] at h
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  have zero := congrArg (fun v : Word => v.getLsbD i) h
  simp only [BitVec.getLsbD_and, BitVec.getLsbD_or, BitVec.getLsbD_zero] at *
  cases hp : p.getLsbD i <;> cases hq : q.getLsbD i <;> cases hr : r.getLsbD i <;>
    first | rfl | simp [hp,hq,hr] at zero

/- The native implementation replaces the same set of positions in
   every input. The mask selects new bits where a row is admissible and
   either no previous row was found or this row falsifies the goal. -/
theorem pick_bits (old fresh seen eligible goal : Word) :
    let m := eligible &&& ~~~(seen &&& goal)
    old ^^^ ((old ^^^ fresh) &&& m) = (fresh &&& m) ||| (old &&& ~~~m) := by
  intro m
  rw [BitVec.xor_comm old fresh]
  exact (selection fresh old m).symm

/- Toggling the sign position converts signed order to natural order.
   Lower positions are unchanged. -/
private theorem biased (x : Word) :
    ((x ^^^ 0x8000000000000000#64).toNat : Int) = x.toInt + 2^63 := by
  have mask : 0x8000000000000000#64 = BitVec.cons true (0#63) := by decide
  rw [mask, ← BitVec.cons_msb_setWidth (w := 63) x, BitVec.cons_xor_cons,
    BitVec.toInt_eq_msb_cond, BitVec.msb_cons, BitVec.toNat_cons', BitVec.toNat_cons']
  cases x.msb <;> simp [Nat.shiftLeft_eq] <;> omega

theorem signed_order (x y : Word) :
    x.toInt > y.toInt ↔
      (x ^^^ 0x8000000000000000#64).toNat > (y ^^^ 0x8000000000000000#64).toNat := by
  have := biased x
  have := biased y
  omega

/- Each position offers one pair of masks per admissible input row.
   The first mask wins, the second loses. A tied position has neither
   bit. Lists run from the sign position down to bit zero. -/
abbrev Move (k : Nat) := BitVec k × BitVec k
variable {k : Nat}

def inOrder (i : Fin k) (strict : BitVec k) : List (Move k) → Prop
  | [] => strict[i] = false
  | (win, lose) :: tail =>
    lose[i] = false ∧ (win[i] = true ∨ inOrder i strict tail)

def possible (strict settled : BitVec k) : List (List (Move k)) → Prop
  | [] => strict &&& ~~~settled = 0
  | rows :: tail => ∃ step ∈ rows, step.2 &&& ~~~settled = 0 ∧
      possible strict (settled ||| step.1) tail

private theorem covered (a b : BitVec k) :
    a &&& ~~~b = 0 ↔ ∀ i : Fin k, b[i] = true ∨ a[i] = false := by
  constructor
  · intro h i
    have bit := congrArg (fun x : BitVec k => x[i]) h
    simp at bit
    cases ha : a[i] <;> cases hb : b[i] <;> simp_all
  · intro h
    apply BitVec.eq_of_getElem_eq
    intro i hi
    specialize h ⟨i, hi⟩
    simp
    grind

inductive ChoicePath : List (Move k) → List (List (Move k)) → Prop where
  | nil : ChoicePath [] []
  | cons {step rows path tail} : step ∈ rows → ChoicePath path tail →
      ChoicePath (step :: path) (rows :: tail)

theorem ordered_path (strict settled : BitVec k) (positions : List (List (Move k))) :
    possible strict settled positions ↔
      ∃ path, ChoicePath path positions ∧
        ∀ i : Fin k, settled[i] = true ∨ inOrder i strict path := by
  induction positions generalizing settled with
  | nil =>
    rw [possible, covered]
    constructor
    · exact fun h => ⟨[], .nil, h⟩
    · rintro ⟨_, valid, h⟩
      cases valid
      exact h
  | cons rows tail ih =>
    simp only [possible, covered, ih]
    constructor
    · rintro ⟨⟨win, lose⟩, ok, losses, path, valid, holds⟩
      refine ⟨(win, lose) :: path, .cons ok valid, ?_⟩
      intro i
      specialize losses i
      specialize holds i
      simp [inOrder] at holds ⊢
      grind
    · rintro ⟨path, valid, holds⟩
      cases valid with
      | @cons step _ path _ ok rest =>
        obtain ⟨win, lose⟩ := step
        refine ⟨(win, lose), ok, ?_, path, rest, ?_⟩ <;> intro i <;>
          specialize holds i <;> simp [inOrder] at holds ⊢ <;> grind

end Kern.WordProof

#print axioms Kern.WordProof.feasible
#print axioms Kern.WordProof.separate
#print axioms Kern.WordProof.guarded
#print axioms Kern.WordProof.paired
#print axioms Kern.WordProof.pick_bits
#print axioms Kern.WordProof.cover
#print axioms Kern.WordProof.error_mask
#print axioms Kern.WordProof.overlap
#print axioms Kern.WordProof.bitmap_cover
#print axioms Kern.WordProof.signed_order
#print axioms Kern.WordProof.ordered_path
