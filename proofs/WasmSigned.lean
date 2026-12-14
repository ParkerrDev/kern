import Std
import Rotation

namespace WasmSigned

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

theorem subNonnegative (x y : BitVec 64) (h : 0 ≤ y.toInt) :
    x.toInt < (x - y).toInt ↔ x.ssubOverflow y := by
  have xlo := x.le_toInt
  have xhi := BitVec.toInt_lt (x := x)
  have yhi := BitVec.toInt_lt (x := y)
  simp only [BitVec.toInt_sub, BitVec.ssubOverflow, Bool.or_eq_true, decide_eq_true_eq,
    Int.bmod_def]
  split <;> omega

end WasmSigned
