import Std
import Rotation

namespace WasmSigned

/- Equal local reads have the same signed interpretation. The division
   instructions require a separate proof that the word is nonzero. -/
theorem sameReads (x : BitVec 64) :
    x - x = 0 ∧ (x.toInt ≠ 0 → x.sdiv x = 1 ∧ x.srem x = 0) := by
  refine ⟨by simp, fun nz => ?_⟩
  have safe : x ≠ BitVec.intMin 64 ∨ x ≠ -1#64 := by
    by_cases h : x = -1#64
    · subst x
      exact .inl (by decide)
    · exact .inr h
  constructor
  · apply BitVec.eq_of_toInt_eq
    rw [BitVec.toInt_sdiv_of_ne_or_ne _ _ safe, Int.tdiv_self nz]
    decide
  · apply BitVec.eq_of_toInt_eq
    rw [BitVec.toInt_srem, Int.tmod_self]
    decide

/- Lift the integer identities in Rotation to the Wasm word operations.
   Both shift counts are masked by the machine. The lower bound excludes
   shifting by 64 and the upper bound keeps the literal positive. -/
theorem powerOfTwo (x : BitVec 64) (k : Nat) (lo : 1 ≤ k) (hi : k ≤ 62) :
    let d := BitVec.ofNat 64 (2^k)
    let b := x.sshiftRight 63 >>> ((64 - k) % 64)
    let t := x + b
    (t.sshiftRight (k % 64), (t &&& BitVec.ofNat 64 (2^k - 1)) - b) =
      (x.sdiv d, x.srem d) := by
  have pos : 0 < (2 : Nat)^k := Nat.pow_pos (by decide)
  have top : (2 : Nat)^k < 2^63 := Nat.pow_lt_pow_right (by decide) (by omega)
  have hd : (BitVec.ofNat 64 (2^k)).toInt = Rotation.scale k := by
    unfold Rotation.scale
    rw [← BitVec.ofInt_natCast, BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]
  have safe : BitVec.ofNat 64 (2^k) ≠ -1#64 := by
    rw [← BitVec.toInt_ne, hd, show (-1#64).toInt = -1 by decide]
    unfold Rotation.scale
    omega
  have sign : (if x.msb then BitVec.allOnes 64 else 0) = x.sshiftRight 63 := by
    apply BitVec.eq_of_toInt_eq
    rw [BitVec.toInt_sshiftRight, Int.shiftRight_eq_div_pow, BitVec.msb_eq_toInt]
    have := x.le_toInt
    have := BitVec.toInt_lt (x := x)
    simp only [decide_eq_true_eq]
    split <;> simp <;> omega
  have h := Rotation.signedShift x k (by omega)
  dsimp only at h ⊢
  rw [sign, ← hd, ← BitVec.toInt_sdiv_of_ne_or_ne _ _ (.inr safe), ← BitVec.toInt_srem] at h
  have words := congrArg (fun p => (BitVec.ofInt 64 p.1, BitVec.ofInt 64 p.2)) h
  rw [Nat.mod_eq_of_lt (by omega : 64 - k < 64), Nat.mod_eq_of_lt (by omega : k < 64)]
  simpa only [Int.sub_eq_add_neg, BitVec.ofInt_add, BitVec.ofInt_neg,
    BitVec.ofInt_toInt, BitVec.ofInt_natCast, BitVec.ofNat_and,
    BitVec.ofNat_toNat, BitVec.setWidth_eq, BitVec.sub_eq_add_neg] using words

/- Negative words exceed every positive signed bound in unsigned order. -/
theorem clamp (x high : BitVec 64) (positive : (0#64).slt high) :
    (if x.ult high then x else if (0#64).slt x then high else 0) =
      (let y := if (0#64).slt x then x else 0
       if y.slt high then y else high) := by
  simp only [BitVec.slt_iff_toInt_lt, BitVec.ult_iff_toNat_lt, BitVec.toInt_zero] at *
  by_cases h : 0 < x.toInt
  · have eq : x.toNat < high.toNat ↔ x.toInt < high.toInt := by
      simp only [BitVec.toInt_eq_toNat_cond] at *
      omega
    simp [h, eq]
  · simp [h, positive]
    simp only [BitVec.toInt_eq_toNat_cond] at *
    intro hx
    apply BitVec.eq_of_toNat_eq
    simp
    omega

/- The Number adapter checks the original result against its wrapped,
   sign-extended copy. Exactly the signed i32 range passes this test. -/
theorem numberResult (x : BitVec 64) :
    (x.setWidth 32).signExtend 64 = x ↔ -2 ^ 31 ≤ x.toInt ∧ x.toInt < 2 ^ 31 := by
  rw [← BitVec.toInt_inj, BitVec.toInt_signExtend_of_le (by decide)]
  constructor
  · intro h
    rw [← h]
    exact ⟨BitVec.le_toInt _, BitVec.toInt_lt⟩
  · rintro ⟨lo, hi⟩
    rw [← BitVec.signExtend_eq_setWidth_of_le x (by decide)]
    exact BitVec.toInt_ofInt_eq_self (by decide) lo hi

/- The direct Number entry can return a signed one-byte LEB immediately.
   The low seven bits carry its sign at either width. -/
theorem shortResult (x : BitVec 7) :
    ((x.signExtend 64).setWidth 32).signExtend 64 = x.signExtend 64 ∧
    (x.signExtend 64).setWidth 32 = x.signExtend 32 := by
  bv_decide

/- Model the private, non-reentrant paths admitted by wasm_leaf.s.
   State includes the locals and private storage. All operations between
   guards are total and cannot observe the seal. None denotes a trap with
   no further access to that instance. This assumes correct instruction
   decoding and complete guards, including bounds on memory accesses. -/
inductive Leaf (σ : Type) where
  | finish (value : σ → BitVec 64)
  | update (step : σ → σ) (next : Leaf σ)
  | fault (bad : σ → Bool) (next : Leaf σ)
  | reject (test : σ → Bool) (value : BitVec 7) (next : Leaf σ)

namespace Leaf

variable {σ : Type}

def full : Leaf σ → σ → Option (σ × BitVec 64)
  | .finish value, s => some (s, value s)
  | .update step next, s => full next (step s)
  | .fault bad next, s => if bad s then none else full next s
  | .reject test value next, s =>
    if test s then some (s, value.signExtend 64) else full next s

def adapter : Option (σ × BitVec 64) → Option (σ × BitVec 32)
  | none => none
  | some (s, x) =>
    if -2^31 ≤ x.toInt ∧ x.toInt < 2^31 then some (s, x.setWidth 32) else none

def direct : Leaf σ → σ → Option (σ × BitVec 32)
  | .finish value, s =>
    let x := value s
    let y := x.setWidth 32
    if y.signExtend 64 = x then some (s, y) else none
  | .update step next, s => direct next (step s)
  | .fault bad next, s => if bad s then none else direct next s
  | .reject test value next, s =>
    if test s then some (s, value.signExtend 32) else direct next s

theorem direct_eq_adapter (p : Leaf σ) (s : σ) :
    direct p s = adapter (full p s) := by
  induction p generalizing s with
  | finish => simp only [direct, full, adapter, numberResult]
  | update _ _ ih => exact ih _
  | fault bad _ ih => cases h : bad s <;> simp [direct, full, h, adapter, ih]
  | reject test x _ ih =>
    cases h : test s <;> simp [direct, full, h, adapter, (shortResult x).2, ih]
    exact (numberResult _).mp (shortResult x).1

end Leaf

/- The linker retains the trap and replaces only its predicate when
   the right operand cannot have its sign bit set. -/
theorem addNonnegative (x y : BitVec 64) (h : 0 ≤ y.toInt) :
    (x + y).toInt < x.toInt ↔ x.saddOverflow y := by
  have xlo := x.le_toInt
  have xhi := BitVec.toInt_lt (x := x)
  have yhi := BitVec.toInt_lt (x := y)
  simp only [BitVec.toInt_add, BitVec.saddOverflow, Bool.or_eq_true, decide_eq_true_eq,
    Int.bmod_def]
  split <;> omega

/- A signed sum with a nonnegative first operand can compare against
   the second operand. The emitter preserves the order of evaluation. -/
theorem addNonnegativeLeft (x y : BitVec 64) (h : 0 ≤ x.toInt) :
    (x + y).toInt < y.toInt ↔ x.saddOverflow y := by
  rw [BitVec.add_comm]
  simpa only [BitVec.saddOverflow, Int.add_comm] using addNonnegative y x h

private theorem clearSign (x : BitVec 64) : x.msb = false ↔ 0 ≤ x.toInt := by
  simp [BitVec.msb_eq_toInt]

theorem shiftSign (x : BitVec 64) (k : Nat) (lo : 0 < k) (hi : k < 64) :
    0 ≤ (x >>> (k % 64)).toInt := by
  rw [← clearSign, BitVec.msb_ushiftRight, Nat.mod_eq_of_lt hi]
  simp [lo]

theorem maskSign (x y : BitVec 64) (h : 0 ≤ x.toInt ∨ 0 ≤ y.toInt) :
    0 ≤ (x &&& y).toInt := by
  simp only [← clearSign, BitVec.msb_and] at *
  rcases h with hx | hy
  · simp [hx]
  · simp [hy]

theorem extendedSign (x : BitVec 32) : 0 ≤ (x.setWidth 64).toInt := by
  rw [← clearSign]
  bv_decide

theorem subNonnegative (x y : BitVec 64) (h : 0 ≤ y.toInt) :
    x.toInt < (x - y).toInt ↔ x.ssubOverflow y := by
  have xlo := x.le_toInt
  have xhi := BitVec.toInt_lt (x := x)
  have yhi := BitVec.toInt_lt (x := y)
  simp only [BitVec.toInt_sub, BitVec.ssubOverflow, Bool.or_eq_true, decide_eq_true_eq,
    Int.bmod_def]
  split <;> omega

/- Storage identities, all writers and the matching index are checked
   by the compiler. Model the array at the selected location as two
   arbitrary lists around one element. The reset may leave any bounded
   contents, even if it did not clear every cell. -/
namespace Balance

def holds (capacity : Nat) (total : Int) (cells : List Nat) : Prop :=
  -(capacity : Int) ≤ total - cells.sum ∧ total - cells.sum ≤ 0

theorem bound (cells : List Nat) (m : Nat) (h : ∀ x ∈ cells, x ≤ m) :
    cells.sum ≤ cells.length * m := by
  induction cells with
  | nil => simp
  | cons x xs ih =>
    rw [List.forall_mem_cons] at h
    have := ih h.2
    rw [List.sum_cons, List.length_cons, Nat.succ_mul]
    omega

theorem reset (cells : List Nat) (m : Nat) (h : ∀ x ∈ cells, x ≤ m) :
    holds (cells.length * m) 0 cells := by
  have := bound cells m h
  unfold holds
  omega

theorem replace (before after : List Nat) (m old new cap : Nat) (total : Int)
    (size : cap = (before ++ old :: after).length * m)
    (elements : ∀ x ∈ before ++ old :: after, x ≤ m) (incoming : new ≤ m)
    (ok : holds cap total (before ++ old :: after)) :
    holds cap (total - old + new) (before ++ new :: after) ∧
    (-(cap : Int) ≤ total - old ∧ total - old ≤ cap) ∧
    (-(cap : Int) ≤ total - old + new ∧ total - old + new ≤ cap) := by
  have next : ∀ x ∈ before ++ new :: after, x ≤ m := by
    intro x hx
    simp only [List.mem_append, List.mem_cons] at hx
    rcases hx with h | rfl | h
    · exact elements x (by simp [h])
    · exact incoming
    · exact elements x (by simp [h])
  have upper := bound _ m next
  have same : (before ++ new :: after).length * m = cap := by simp [size]
  rw [same] at upper
  simp only [holds, List.sum_append, List.sum_cons] at ok upper ⊢
  omega

theorem checked (a b c : BitVec 64) (cap : Nat) (wide : cap < 2^63)
    (sub : -(cap : Int) ≤ a.toInt - b.toInt ∧ a.toInt - b.toInt ≤ cap)
    (add : -(cap : Int) ≤ a.toInt - b.toInt + c.toInt ∧ a.toInt - b.toInt + c.toInt ≤ cap) :
    ¬ a.ssubOverflow b ∧ ¬ (a-b).saddOverflow c ∧
    (a-b+c).toInt = a.toInt - b.toInt + c.toInt ∧
    (cap < 2^31 → ((a-b+c).setWidth 32).signExtend 64 = a-b+c) := by
  have diff : (a-b).toInt = a.toInt - b.toInt := by
    rw [BitVec.toInt_sub, Int.bmod_eq_of_le] <;> (simp <;> omega)
  have result : (a-b+c).toInt = a.toInt - b.toInt + c.toInt := by
    rw [BitVec.toInt_add, diff, Int.bmod_eq_of_le] <;> (simp <;> omega)
  simp only [BitVec.ssubOverflow, BitVec.saddOverflow, Bool.or_eq_true, decide_eq_true_eq,
    numberResult, result, diff, true_and]
  omega

end Balance

/- A cached row may represent private scalars with locals, keeping the
   remaining memory in place. Observe every result before a fault and
   the final state only on success. No imports can observe mid-call state. -/
namespace Batch

variable {Row State Cache Value : Type}

def run (step : Row → State → Option (State × Value)) :
    List Row → State → List Value × Option State
  | [], s => ([], some s)
  | x :: xs, s =>
    match step x s with
    | none => ([], none)
    | some (next, y) =>
      let (out, last) := run step xs next
      (y :: out, last)

/- A fault preserves the completed prefix and prevents any later row. -/
def follow (first : List Value × Option State)
    (rest : State → List Value × Option State) : List Value × Option State :=
  match first.2 with
  | none => (first.1, none)
  | some s =>
    let result := rest s
    (first.1 ++ result.1, result.2)

theorem splitRun (step : Row → State → Option (State × Value))
    (xs ys : List Row) (s : State) :
    run step (xs ++ ys) s = follow (run step xs s) (run step ys) := by
  induction xs generalizing s with
  | nil => simp [run, follow]
  | cons x xs ih =>
    simp only [List.cons_append, run]
    cases h : step x s with
    | none => rfl
    | some next =>
      simp only [ih, follow]
      cases (run step xs next.1).2 <;> rfl

def groups (step : Row → State → Option (State × Value)) :
    Nat → List Row → State → List Value × Option State
  | 0, xs, s => run step xs s
  | n+1, xs, s =>
    follow (run step (xs.take 4) s) (groups step n (xs.drop 4))

theorem groupedRun (step : Row → State → Option (State × Value))
    (n : Nat) (xs : List Row) (s : State) :
    groups step n xs s = run step xs s := by
  induction n generalizing xs s with
  | zero => rfl
  | succ n ih =>
    rw [groups, show groups step n (xs.drop 4) = run step (xs.drop 4) from funext (ih _),
        ← splitRun, List.take_append_drop]

/- The preflight bounds the byte end. The main loop covers exactly the
   first n / 4 groups and the scalar loop covers the remaining rows. -/
theorem groupBytes (n : BitVec 32) :
    ((n <<< 2) &&& (-16)) = ((n &&& (-4)) <<< 2) ∧
    ((n <<< 3) &&& (-32)) = ((n &&& (-4)) <<< 3) := by
  bv_decide

theorem groupExtent (n width : Nat) (stride : width = 4 ∨ width = 8)
    (bound : n * width ≤ 32767 * 65536) :
    n / 4 * (4 * width) + n % 4 * width = n * width ∧
    n % 4 < 4 ∧ n / 4 * (4 * width) ≤ n * width ∧ n * width < 2^32 := by
  rcases stride with rfl | rfl <;> omega

def publish (decode : Cache → State) (obs : List Value × Option Cache) :=
  (obs.1, obs.2.map decode)

/- The per-row hypothesis covers the bytecode translation, including
   guard order, fresh temporaries, and result width. It is checked
   independently against the compiler. No row may call another method. -/
theorem carry (scalar : Row → State → Option (State × Value))
    (cached : Row → Cache → Option (Cache × Value)) (decode : Cache → State)
    (translated : ∀ x c, scalar x (decode c) =
      (cached x c).map (fun pair => (decode pair.1, pair.2)))
    (rows : List Row) (c : Cache) :
    run scalar rows (decode c) = publish decode (run cached rows c) := by
  induction rows generalizing c with
  | nil => rfl
  | cons x rows ih =>
    simp only [run, translated]
    cases h : cached x c with
    | none => rfl
    | some p =>
      rcases p with ⟨next, value⟩
      simp [ih, publish]

/- Even write-only slots must start with their current values. An
   early return can bypass the store on every row. -/
def commit (writes : Fin 4 → Bool) (old cached : Fin 4 → BitVec 64) (i : Fin 4) :=
  if writes i then cached i else old i

theorem unchanged (writes : Fin 4 → Bool) (old : Fin 4 → BitVec 64) :
    commit writes old old = old := by
  funext i
  simp [commit]

def storeSlot (state : Fin 4 → BitVec 64) (slot : Fin 4) (v : BitVec 64) (i : Fin 4) :=
  if i = slot then v else state i

theorem update (writes : Fin 4 → Bool) (old cached : Fin 4 → BitVec 64)
    (slot : Fin 4) (tracked : writes slot = true) (v : BitVec 64) :
    commit writes old (storeSlot cached slot v) =
      storeSlot (commit writes old cached) slot v := by
  funext i
  by_cases h : i = slot
  · subst i
    simp [commit, storeSlot, tracked]
  · simp [commit, storeSlot, h]

end Batch

/- A checked adapter may return the low word directly when both
   operands of a bitwise operation were sign-extended words. -/
theorem bitwiseWords (a b : BitVec 32) :
    ((a &&& b).signExtend 64 = a.signExtend 64 &&& b.signExtend 64) ∧
    ((a ||| b).signExtend 64 = a.signExtend 64 ||| b.signExtend 64) ∧
    ((a ^^^ b).signExtend 64 = a.signExtend 64 ^^^ b.signExtend 64) := by
  bv_decide

namespace Median

/- Each i64x2 comparison supplies one all-ones or all-zero lane.
   XOR of two such lanes is a selector for unequal comparisons. -/
def mask (b : Bool) : BitVec 64 := if b then -1 else 0

theorem selectXor (p q : Bool) (x y : BitVec 64) :
    let m := mask p ^^^ mask q
    (x &&& m) ||| (y &&& ~~~m) = if p != q then x else y := by
  cases p <;> cases q <;> simp [mask] <;> bv_decide

def rank (a b c : Int) : Int :=
  if decide (a < b) != decide (a < c) then a
  else if decide (a < b) != decide (b < c) then c else b

def middle (a b c : Int) := max (min a b) (min (max a b) c)

theorem ranked (a b c : Int) : rank a b c = middle a b c := by
  by_cases ab : a < b <;> by_cases ac : a < c <;> by_cases bc : b < c <;>
    simp [rank, ab, ac, bc, middle] <;> omega

/- The matcher accepts either order at each node and the dual network.
   The three choices of the repeated pair give the same signed word. -/
theorem networks (a b c : Int) :
    rank a b c = min (max a b) (max (min a b) c) ∧
    rank a b c = middle a c b ∧ rank a b c = middle b c a ∧
    rank a b c = middle b a c := by
  rw [ranked]
  unfold middle
  omega

end Median

end WasmSigned
