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

/- Each mask of admissible rows covers one bit position. If no
   admissible move can set an outstanding strict bit, even the full
   search cannot produce a witness. The converse need not hold. -/
theorem missing_difference (strict settled : BitVec k) (positions : List (List (Move k)))
    (i : Fin k) (required : strict[i] = true) (pending : settled[i] = false)
    (absent : ∀ rows ∈ positions, ∀ move ∈ rows, move.1[i] = false) :
    ¬ possible strict settled positions := by
  induction positions generalizing settled with
  | nil =>
    rw [possible, covered]
    intro h
    simpa [pending, required] using h i
  | cons rows tail ih =>
    rintro ⟨move, ok, _, rest⟩
    have miss := absent rows (by simp) move ok
    apply ih (settled ||| move.1) _ _ rest
    · simp
      exact ⟨pending, miss⟩
    · exact fun r hr => absent r (List.mem_cons_of_mem _ hr)

/- The assembly search can store one difference for two occurrences.
   On every admissible path they must win and lose at the same bits.
   Settled and strict state must also agree. A signed comparison cannot
   be merged with a difference just because its operands match. -/
private theorem same_moves (strict : BitVec k) (i j : Fin k)
    (last : strict[i] = strict[j]) (path : List (Move k))
    (same : ∀ m ∈ path, m.1[i] = m.1[j] ∧ m.2[i] = m.2[j]) :
    inOrder i strict path ↔ inOrder j strict path := by
  induction path with
  | nil => simp only [inOrder, last]
  | cons m tail ih =>
    have head := same m (by simp)
    have rest := ih (fun p h => same p (List.mem_cons_of_mem _ h))
    simp only [inOrder, head.1, head.2, rest]

theorem repeated_difference (strict settled : BitVec k) (positions : List (List (Move k)))
    (keep drop : Fin k) (different : keep ≠ drop)
    (last : strict[keep] = strict[drop]) (first : settled[keep] = settled[drop])
    (same : ∀ path, ChoicePath path positions →
      ∀ m ∈ path, m.1[keep] = m.1[drop] ∧ m.2[keep] = m.2[drop]) :
    possible strict settled positions ↔
      ∃ path, ChoicePath path positions ∧
        ∀ i : Fin k, i ≠ drop → settled[i] = true ∨ inOrder i strict path := by
  rw [ordered_path]
  constructor
  · rintro ⟨path, ok, sat⟩
    exact ⟨path, ok, fun i _ => sat i⟩
  · rintro ⟨path, ok, sat⟩
    refine ⟨path, ok, ?_⟩
    intro i
    by_cases h : i = drop
    · rw [h, ← first, ← same_moves strict keep drop last path (same path ok)]
      exact sat keep different
    exact sat i h

/- A leaf is a complete conjunction after making all required choices.
   Its proposition says that one assignment satisfies that conjunction.
   Forks need not have equal depths on the two sides. -/
inductive Branches where
  | leaf (query : Prop)
  | fork (left right : Branches)

namespace Branches

def feasible : Branches → Prop
  | leaf query => query
  | fork l r => l.feasible ∨ r.feasible

/- Read the high bit first, leaving n bits after one choice. A leaf
   reports the stride for skipping all unused low bits. A path that
   needs another bit at depth zero cannot complete a scan. -/
def read : Branches → Nat → Nat → Option (Prop × Nat)
  | leaf query, n, _ => some (query, 2^n)
  | fork _ _, 0, _ => none
  | fork l r, n+1, i =>
    if i < 2^n then l.read n i else r.read n (i - 2^n)

inductive Exhausted (lookup : Nat → Option (Prop × Nat)) (limit : Nat) : Nat → Prop where
  | done : Exhausted lookup limit limit
  | skip {i query stride} : lookup i = some (query, stride) → ¬ query →
      Exhausted lookup limit (i + stride) → Exhausted lookup limit i

/- Starting at a subtree boundary, a completed scan must have rejected
   the entire subtree and resumed exactly at its end. -/
private theorem consume {lookup : Nat → Option (Prop × Nat)} {limit : Nat}
    (t : Branches) (n start : Nat) (room : start + 2^n ≤ limit)
    (localRead : ∀ i, i < 2^n → lookup (start + i) = t.read n i)
    (scan : Exhausted lookup limit start) :
    ¬t.feasible ∧ Exhausted lookup limit (start + 2^n) := by
  induction t generalizing n start with
  | leaf query =>
    have first := localRead 0 (Nat.two_pow_pos n)
    simp only [Nat.add_zero, read] at first
    cases scan with
    | done => have := Nat.two_pow_pos n; omega
    | skip h failed tail =>
      rw [first] at h
      cases h
      exact ⟨failed, tail⟩
  | fork l r left right =>
    cases n with
    | zero =>
      have first := localRead 0 (by decide)
      simp only [Nat.add_zero, read] at first
      cases scan with
      | done => simp at room; omega
      | skip h _ _ => rw [first] at h; contradiction
    | succ n =>
      rw [Nat.pow_succ] at room localRead ⊢
      obtain ⟨hl, mid⟩ := left n start (by omega) (by
        intro i hi
        rw [localRead i (by omega), read, ite_eq_left hi]) scan
      obtain ⟨hr, last⟩ := right n (start + 2^n) (by omega) (by
        intro i hi
        rw [Nat.add_assoc, localRead (2^n + i) (by omega), read, ite_eq_right (by omega),
          Nat.add_sub_cancel_left]) mid
      rw [show start + 2^n * 2 = start + 2^n + 2^n by omega]
      exact ⟨fun h => Or.elim h hl hr, last⟩

theorem complete_scan (t : Branches) (scan : Exhausted (t.read 64) (2^64) 0) :
    ¬t.feasible := by
  exact (consume t 64 0 (by simp) (by simp) scan).1

/- Signed min and max select a whole word. k represents every later
   operation, including further selections, under its incoming guard. -/
def extreme (high : Bool) (x y : Word) : Word :=
  if high then (if x.toInt > y.toInt then x else y)
  else (if x.toInt < y.toInt then x else y)

def chooseLeft (high : Bool) (x y : Word) : Prop :=
  if high then x.toInt ≥ y.toInt else y.toInt ≥ x.toInt

def chooseRight (high : Bool) (x y : Word) : Prop :=
  if high then y.toInt > x.toInt else x.toInt > y.toInt

theorem select_word (high : Bool) (x y : Word) (p : Word → Prop) :
    p (extreme high x y) ↔
      (chooseLeft high x y ∧ p x) ∨ (chooseRight high x y ∧ p y) := by
  by_cases same : x.toInt = y.toInt
  · have := BitVec.toInt_inj.mp same
    subst y
    cases high <;> simp [extreme, chooseLeft, chooseRight]
  cases high <;> simp [extreme, chooseLeft, chooseRight] <;> split <;> grind

def splitWord {E : Type} (high : Bool) (a b : E → Word)
    (k : (E → Word) → (E → Prop) → Branches) : Branches :=
  .fork (k a (fun e => chooseLeft high (a e) (b e)))
        (k b (fun e => chooseRight high (a e) (b e)))

theorem checked_word {E : Type} (high : Bool) (a b : E → Word)
    (k : (E → Word) → (E → Prop) → Branches) (prior : E → Prop) (bad : E → Word → Prop)
    (ok : ∀ v guard, (k v guard).feasible ↔ ∃ e, prior e ∧ guard e ∧ bad e (v e))
    (scan : Exhausted ((splitWord high a b k).read 64) (2^64) 0) :
    ∀ e, prior e → ¬bad e (extreme high (a e) (b e)) := by
  have h := complete_scan _ scan
  simp only [splitWord, feasible, ok] at h
  intro e prev fail
  rcases (select_word high (a e) (b e) (bad e)).mp fail with left | right
  · exact h (.inl ⟨e, prev, left⟩)
  · exact h (.inr ⟨e, prev, right⟩)

/- The low-byte peak example has a unique output under its independent
   specification, including equal samples with different high bits. -/
theorem peak_byte (x y out : Word) :
    let a := x &&& 255#64
    let b := y &&& 255#64
    out = extreme true a b ↔
      out.toInt ≥ a.toInt ∧ out.toInt ≥ b.toInt ∧ ¬(out ≠ a ∧ out ≠ b) := by
  dsimp [extreme]
  split <;> simp only [← BitVec.toInt_inj] <;> omega

/- The scan in assembly uses carry to detect the end of the 64-bit
   space. The case with no choices is handled before shifting. -/
theorem next_path (p : BitVec 64) {d : Nat} (bits : d < 64)
    (room : p.toNat + 2^d ≤ 2^64) :
    let stride := (1#64 <<< d)
    (p + stride).toNat = (if p.toNat + 2^d = 2^64 then 0 else p.toNat + 2^d) ∧
    ((p + stride).toNat < p.toNat ↔ p.toNat + 2^d = 2^64) := by
  have step : (1#64 <<< d).toNat = 2^d := by
    rw [BitVec.toNat_shiftLeft, Nat.shiftLeft_eq, BitVec.toNat_ofNat]
    change (1 * 2^d) % 2^64 = 2^d
    rw [Nat.one_mul]
    exact Nat.mod_eq_of_lt (Nat.pow_lt_pow_right (by decide) bits)
  dsimp only
  rw [BitVec.toNat_add, step]
  split
  · rename_i top
    have small : 2^d < 2^64 := Nat.pow_lt_pow_right (by decide) bits
    rw [top, Nat.mod_self]
    omega
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega

/- Interpret each atom at a whole input assignment. The continuation
   carries the remaining assertions, all on that same assignment. -/
inductive Formula (E : Type) where
  | atom (p : E → Prop)
  | neg (f : Formula E)
  | both (l r : Formula E)
  | either (l r : Formula E)
  | select (guard yes no : Formula E)

namespace Formula
variable {E : Type}

def eval : Formula E → E → Prop
  | atom p, e => p e
  | neg f, e => ¬f.eval e
  | both l r, e => l.eval e ∧ r.eval e
  | either l r, e => l.eval e ∨ r.eval e
  | select g y n, e => (g.eval e ∧ y.eval e) ∨ (¬g.eval e ∧ n.eval e)

def lower : Formula E → Bool → ((E → Prop) → Branches) → Branches
  | atom p, true, k => k p
  | atom p, false, k => k (fun e => ¬p e)
  | neg f, want, k => f.lower (!want) k
  | both l r, true, k =>
    l.lower true fun a => r.lower true fun b => k (fun e => a e ∧ b e)
  | both l r, false, k => .fork (l.lower false k) (r.lower false k)
  | either l r, true, k => .fork (l.lower true k) (r.lower true k)
  | either l r, false, k =>
    l.lower false fun a => r.lower false fun b => k (fun e => a e ∧ b e)
  | select g y n, want, k =>
    .fork (g.lower true fun a => y.lower want fun b => k (fun e => a e ∧ b e))
          (g.lower false fun a => n.lower want fun b => k (fun e => a e ∧ b e))

private theorem preserves (f : Formula E) (want : Bool)
    (k : (E → Prop) → Branches) (prior : E → Prop)
    (ok : ∀ p, (k p).feasible ↔ ∃ e, prior e ∧ p e) :
    (f.lower want k).feasible ↔ ∃ e, prior e ∧ (if want then f.eval e else ¬f.eval e) := by
  induction f generalizing want prior k with
  | atom p => cases want <;> simp [lower, eval, ok]
  | neg f ih => cases want <;> simp [lower, eval, ih _ k prior ok]
  | both l r hl hr =>
    cases want with
    | true =>
      simp only [lower, eval, ↓reduceIte]
      rw [hl true _ (fun e => prior e ∧ r.eval e)]
      · simp [and_left_comm, and_comm]
      intro a
      rw [hr true _ (fun e => prior e ∧ a e)]
      · simp [and_assoc, and_left_comm, and_comm]
      · intro b
        simp [ok, and_assoc]
    | false =>
      simp only [lower, feasible, hl false k prior ok, hr false k prior ok, eval,
        Bool.false_eq_true, ↓reduceIte]
      rw [← exists_or]
      exact exists_congr fun e => by grind

  | either l r hl hr =>
    cases want with
    | true =>
      simp only [lower, feasible, hl true k prior ok, hr true k prior ok, eval, ↓reduceIte]
      rw [← exists_or]
      exact exists_congr fun e => by grind
    | false =>
      simp only [lower, eval, Bool.false_eq_true, ↓reduceIte]
      rw [hl false _ (fun e => prior e ∧ ¬r.eval e)]
      · exact exists_congr fun e => by grind
      intro a
      rw [hr false _ (fun e => prior e ∧ a e)]
      · simp [and_assoc, and_left_comm, and_comm]
      · intro b
        simp [ok, and_assoc]
  | select g y n hg hy hn =>
    simp only [lower, feasible, eval]
    rw [hg true _ (fun e => prior e ∧ (if want then y.eval e else ¬y.eval e)),
        hg false _ (fun e => prior e ∧ (if want then n.eval e else ¬n.eval e))]
    · rw [← exists_or]
      exact exists_congr fun e => by cases want <;> grind
    · intro a
      rw [hn want _ (fun e => prior e ∧ a e)]
      · simp [and_assoc, and_left_comm, and_comm]
      · intro b
        simp [ok, and_assoc]
    · intro a
      rw [hy want _ (fun e => prior e ∧ a e)]
      · simp [and_assoc, and_left_comm, and_comm]
      · intro b
        simp [ok, and_assoc]

/- In the true arm the right operand keeps the required polarity.
   In the false arm it flips. Inequality negates the whole formula. -/
theorem equivalent (a b : Formula E) (e : E) :
    (select a b (neg b)).eval e ↔ (a.eval e ↔ b.eval e) := by
  simp only [eval]
  grind

/- The caller supplies the atomic predicates and the common premises.
   A failed implication uses its antecedent as an additional premise. -/
theorem checked (f : Formula E) (prior : E → Prop)
    (scan : Exhausted ((f.lower false fun p => .leaf (∃ e, prior e ∧ p e)).read 64)
      (2^64) 0) :
    ∀ e, prior e → f.eval e := by
  have h := complete_scan _ scan
  rw [preserves f false _ prior (fun _ => Iff.rfl)] at h
  simp at h
  exact h

/- The same formula selects a whole word on both paths. A negated
   conjunction in the guard can itself split the second path. The
   continuation checks the selected value under the resulting facts. -/
def conditional (f : Formula E) (yes no : E → Word)
    (k : (E → Word) → (E → Prop) → Branches) : Branches :=
  .fork (f.lower true (k yes)) (f.lower false (k no))

theorem checked_conditional (f : Formula E) (yes no : E → Word)
    (k : (E → Word) → (E → Prop) → Branches) (prior : E → Prop) (bad : E → Word → Prop)
    (ok : ∀ v guard, (k v guard).feasible ↔ ∃ e, prior e ∧ guard e ∧ bad e (v e))
    (scan : Exhausted ((conditional f yes no k).read 64) (2^64) 0) :
    ∀ e, prior e → ((f.eval e → ¬bad e (yes e)) ∧ (¬f.eval e → ¬bad e (no e))) := by
  have arm (want : Bool) (v : E → Word) :
      (f.lower want (k v)).feasible ↔
        ∃ e, (prior e ∧ bad e (v e)) ∧ (if want then f.eval e else ¬f.eval e) := by
    apply preserves
    intro guard
    rw [ok]
    exact exists_congr fun _ => by grind
  have h := complete_scan _ scan
  simp only [conditional, feasible, arm, Bool.false_eq_true, ↓reduceIte] at h
  intro e he
  constructor
  · exact fun cond fail => h (.inl ⟨e, ⟨he, fail⟩, cond⟩)
  · exact fun cond fail => h (.inr ⟨e, ⟨he, fail⟩, cond⟩)

end Formula

end Branches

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
#print axioms Kern.WordProof.Branches.complete_scan
#print axioms Kern.WordProof.Branches.next_path
#print axioms Kern.WordProof.Branches.Formula.checked
#print axioms Kern.WordProof.Branches.select_word
#print axioms Kern.WordProof.Branches.checked_word
#print axioms Kern.WordProof.Branches.peak_byte
#print axioms Kern.WordProof.Branches.Formula.checked_conditional
#print axioms Kern.WordProof.Branches.Formula.equivalent
#print axioms Kern.WordProof.repeated_difference
#print axioms Kern.WordProof.missing_difference
