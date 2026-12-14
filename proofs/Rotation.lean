import Init

namespace Rotation

/- State may include a complete observable trace. An unsuccessful step
   terminates the loop with its result. Fuel counts attempts at the body,
   including an early return. An initially false test never spends fuel. -/
variable {S R : Type} (guard : S → Bool) (step : S → Except R S)

def head : Nat → S → Option (Except R S)
  | 0, s => if guard s then none else some (.ok s)
  | n+1, s =>
    if guard s then
      match step s with
      | .ok t => head n t
      | .error r => some (.error r)
    else some (.ok s)

def body : Nat → S → Option (Except R S)
  | 0, _ => none
  | n+1, s => match step s with
    | .error r => some (.error r)
    | .ok t => if guard t then body n t else some (.ok t)

theorem rotate (n : Nat) (s : S) :
    head guard step n s = if guard s then body guard step n s else some (.ok s) := by
  induction n generalizing s with
  | zero => simp [head, body]
  | succ n ih =>
    rw [head, body]
    split
    · cases step s <;> simp [ih]
    · rfl

def bias (x d : Int) := if x < 0 then d - 1 else 0

theorem noWrap (x d : Int) (lo : -(2^63) ≤ x) (hi : x < 2^63)
    (pos : 0 < d) (top : d ≤ 2^63) :
    -(2^63) ≤ x + bias x d ∧ x + bias x d < 2^63 := by
  unfold bias
  split <;> omega

theorem quotient (x d : Int) (pos : 0 < d) :
    (x + bias x d) / d = x.tdiv d := by
  by_cases h : x < 0
  · have eq := Int.neg_tdiv x d
    rw [Int.tdiv_eq_ediv_of_nonneg (by omega)] at eq
    have rem := Int.emod_add_mul_ediv (-x) d
    have low := Int.emod_nonneg (-x) (by omega : d ≠ 0)
    have high := Int.emod_lt_of_pos (-x) pos
    rw [Int.ediv_eq_iff_of_pos pos, Int.mul_comm (x.tdiv d), ← Int.neg_neg (x.tdiv d),
        ← eq, Int.mul_neg]
    simp only [bias, ite_eq_left h]
    omega
  · simp [bias, h, Int.tdiv_eq_ediv_of_nonneg (Int.not_lt.mp h)]

theorem remainder (x d : Int) (pos : 0 < d) :
    (x + bias x d) % d - bias x d = x.tmod d := by
  have h := Int.emod_add_mul_ediv (x + bias x d) d
  rw [quotient x d pos] at h
  have := Int.tmod_add_mul_tdiv x d
  omega

theorem negative (x d : Int) (pos : 0 < d) :
    (-((x + bias x d) / d), (x + bias x d) % d - bias x d) =
      (x.tdiv (-d), x.tmod (-d)) := by
  rw [Int.tdiv_neg, Int.tmod_neg, quotient x d pos, remainder x d pos]

theorem unsigned (x k : Nat) :
    (x >>> k, x &&& (2^k - 1)) = (x / 2^k, x % 2^k) := by
  rw [Nat.shiftRight_eq_div_pow, Nat.and_two_pow_sub_one_eq_mod]

abbrev Word := BitVec 64
abbrev scale (k : Nat) : Int := ↑(2^k : Nat)

theorem signMask (x : Word) (k : Nat) (hk : k < 64) :
    let sign := if x.msb then BitVec.allOnes 64 else (0 : Word)
    (↑((sign >>> (64 - k)).toNat) : Int) = bias x.toInt (scale k) := by
  dsimp only
  rw [BitVec.msb_eq_toInt, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]
  by_cases h : x.toInt < 0
  · have prod : (2:Nat)^k * 2^(64-k) = 2^64 := by
      rw [← Nat.pow_add, Nat.add_sub_of_le (by omega)]
    have pos : 1 ≤ (2:Nat)^k := Nat.pow_pos (by decide)
    have other : 1 ≤ (2:Nat)^(64-k) := Nat.pow_pos (by decide)
    have div : ((2:Nat)^64 - 1) / 2^(64-k) = 2^k - 1 := by
      apply Nat.div_eq_of_lt_le
      · rw [Nat.sub_mul, Nat.one_mul, prod]
        omega
      · rw [Nat.sub_add_cancel pos, prod]
        decide
    simp only [h, decide_true, ite_true, BitVec.toNat_allOnes, div, Int.natCast_sub pos]
    simp [bias, h, scale]
  · simp [bias, h]

/- A 64-bit encoding of a negative number differs by a multiple of
   2^64. Taking k low bits therefore agrees with Euclidean remainder. -/
theorem lowBits (x : Int) (k : Nat) (hk : k < 64) :
    (↑((BitVec.ofInt 64 x).toNat &&& (2^k - 1)) : Int) = x % scale k := by
  have hd : scale k ∣ scale 64 := by
    obtain ⟨q, eq⟩ := Nat.pow_dvd_pow 2 (Nat.le_of_lt hk)
    exact ⟨↑q, by unfold scale; rw [eq, Int.natCast_mul]⟩
  rw [Nat.and_two_pow_sub_one_eq_mod, Int.natCast_emod, BitVec.toNat_ofInt,
      Int.toNat_of_nonneg (Int.emod_nonneg _ (by decide))]
  exact Int.emod_emod_of_dvd x hd

/- The unit case bypasses both shifts in machine code. -/
theorem signedShift (x : Word) (k : Nat) (hk : k < 64) :
    let sign := if x.msb then BitVec.allOnes 64 else (0 : Word)
    let b := (↑((sign >>> (64 - k)).toNat) : Int)
    let t := BitVec.ofInt 64 (x.toInt + b)
    ((t.sshiftRight k).toInt, (↑(t.toNat &&& (2^k - 1)) : Int) - b) =
      (x.toInt.tdiv (scale k), x.toInt.tmod (scale k)) := by
  have pos : 0 < scale k := by
    have : 0 < (2:Nat)^k := Nat.pow_pos (by decide)
    unfold scale
    omega
  have top : scale k ≤ 2^63 := by
    have : (2:Nat)^k ≤ 2^63 := Nat.pow_le_pow_right (by decide) (by omega)
    unfold scale
    omega
  have safe := noWrap x.toInt (scale k) x.le_toInt BitVec.toInt_lt pos top
  dsimp only
  rw [signMask x k hk, BitVec.toInt_sshiftRight, Int.shiftRight_eq_div_pow,
      BitVec.toInt_ofInt_eq_self (by decide) safe.1 safe.2,
      lowBits _ k hk, quotient x.toInt (scale k) pos, remainder x.toInt (scale k) pos]

/- The fused operand still checks the array capacity and high bit before
   the consuming instruction. Both failure paths bypass that instruction. -/
def read (a : Array Word) (index : Word) (cast : Bool) : Option Int := do
  let x ← a[index.toNat]?
  if cast && x.msb then none else some x.toInt

theorem operand (a : Array Word) (i left : Word) (cast : Bool) (op : Int → Int → Option Int) :
    (read a i cast).bind (op left.toInt) =
      if h : i.toNat < a.size then
        if cast && a[i.toNat].msb then none else op left.toInt a[i.toNat].toInt
      else none := by
  by_cases h : i.toNat < a.size
  · simp [read, h, apply_ite Option.bind]
    split <;> rfl
  · simp [read, h]

end Rotation
