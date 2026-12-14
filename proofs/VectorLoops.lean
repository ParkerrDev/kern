import Init

namespace VectorLoops

/- The signed guard can be replaced by unsigned tests only on the fast
   path. Negative indices and limits fail at least one entry condition. -/
theorem enter (start stop cap : Int) (lo : -(2^63) ≤ start) (hi : start < 2^63)
    (lo' : -(2^63) ≤ stop) (hi' : stop < 2^63) (small : cap ≤ 2^29) :
    (stop % 2^64 ≤ cap ∧ start % 2^64 < stop % 2^64) ↔
    (0 ≤ start ∧ start < stop ∧ stop ≤ cap) := by
  omega

theorem groups (start stop : Nat) (ok : start < stop) :
    let last := start + (stop - start) / 4 * 4
    last ≤ stop ∧ stop < last + 4 ∧
    ∀ k : Nat, k < (stop - start) / 4 → start + 4*k + 3 < last := by
  dsimp
  refine ⟨by omega, by omega, ?_⟩
  intro k hk
  omega

theorem doubling (s : Int) :
    (-(2^63) ≤ s+s ∧ s+s < 2^63) ↔ (-(2^62) ≤ s ∧ s < 2^62) := by
  omega

def union : List Nat → Nat
  | [] => 0
  | x :: xs => x ||| union xs

theorem highHalf (xs : List Nat) (ok : union xs >>> 32 = 0) :
    ∀ x ∈ xs, x < 2^32 := by
  rw [Nat.shiftRight_eq_div_pow] at ok
  have lt : union xs < 2^32 := by omega
  clear ok
  induction xs with
  | nil => simp
  | cons x xs ih =>
    rw [union] at lt
    have left := Nat.lt_of_le_of_lt Nat.left_le_or lt
    have right := Nat.lt_of_le_of_lt Nat.right_le_or lt
    intro y hy
    cases List.mem_cons.mp hy with
    | inl he => exact he ▸ left
    | inr he => exact ih right y he

def Small (xs : List Int) := ∀ x ∈ xs, -4294967295 ≤ x ∧ x ≤ 4294967295

theorem signedTerm (x : Nat) (small : x < 2^32) (minus : Bool) :
    let d : Int := if minus then -(x : Int) else (x : Int)
    (-4294967295 ≤ d ∧ d ≤ 4294967295) := by
  cases minus <;> simp <;> omega

theorem growth (xs : List Int) (bounded : Small xs) :
    -(xs.length : Int) * 4294967295 ≤ xs.sum ∧
    xs.sum ≤ (xs.length : Int) * 4294967295 := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have head := bounded x (by simp)
    have rest := ih (fun y hy => bounded y (List.mem_cons_of_mem x hy))
    rw [List.sum_cons, List.length_cons]
    omega

/- Count individual operations, including a subtraction after an addition.
   A final result in range alone cannot justify skipping the scalar traps. -/
theorem intermediates (s : Int) (xs : List Int) (seed : -(2^62) ≤ s ∧ s < 2^62)
    (count : xs.length ≤ 2 * 2^29) (bounded : Small xs) (i : Nat) :
    -(2^63) ≤ s + (xs.take i).sum ∧ s + (xs.take i).sum < 2^63 := by
  have len : (xs.take i).length = min i xs.length := List.length_take
  have bound := growth (xs.take i) (fun x hx => bounded x (List.mem_of_mem_take hx))
  omega

def lane : List Int → BitVec 64
  | [] => 0
  | d :: ds => BitVec.ofInt 64 d + lane ds

theorem subtraction (x y : Int) :
    BitVec.ofInt 64 x - BitVec.ofInt 64 y = BitVec.ofInt 64 (x + -y) := by
  rw [BitVec.sub_eq_add_neg, BitVec.ofInt_add, BitVec.ofInt_neg]

theorem modular (xs : List Int) : lane xs = BitVec.ofInt 64 xs.sum := by
  induction xs with
  | nil => rfl
  | cons x xs ih => rw [lane, ih, List.sum_cons, BitVec.ofInt_add]

theorem reorder (xs ys : List Int) (p : xs.Perm ys) : xs.sum = ys.sum := by
  induction p with
  | nil => rfl
  | cons x _ ih => rw [List.sum_cons, List.sum_cons, ih]
  | swap x y zs => simp only [List.sum_cons]; omega
  | trans _ _ h₁ h₂ => exact h₁.trans h₂

theorem commit (s : Int) (xs even odd : List Int) (order : (even ++ odd).Perm xs)
    (seed : -(2^62) ≤ s ∧ s < 2^62)
    (count : xs.length ≤ 2 * 2^29) (bounded : Small xs) :
    (BitVec.ofInt 64 s + (lane even + lane odd)).toInt = s + xs.sum := by
  have fits := intermediates s xs seed count bounded xs.length
  rw [List.take_length] at fits
  rw [modular, modular, ← BitVec.ofInt_add, ← List.sum_append, reorder _ _ order,
      ← BitVec.ofInt_add]
  exact BitVec.toInt_ofInt_eq_self (by decide) fits.1 fits.2

/- Reordering stores at distinct indices preserves even the case where
   the same array appears twice, provided order within each cell is kept. -/
def put (a : Nat → Int) (i : Nat) (x : Int) := fun j => if j = i then x else a j

theorem distinct (a : Nat → Int) (i j : Nat) (x y : Int) (ne : i ≠ j) :
    put (put a i x) j y = put (put a j y) i x := by
  funext k
  by_cases h : k = i
  · subst k; simp [put, ne]
  · simp [put, h]

/- The vector prefix interleaves 32 sequences, preserving every position
   of x ← (x*m) % d. A lane stores a possibly noncanonical residue below
   2*d. With d = 2^k-1 this fits one unsigned doubleword for k ≤ 31. -/
def reduceProduct (d z : Nat) := z % (d + 1) + z / (d + 1)

theorem maskShift (k z : Nat) :
    (z &&& (2^k - 1)) + (z >>> k) = reduceProduct (2^k - 1) z := by
  have p : 0 < 2^k := Nat.pow_pos (by decide)
  rw [Nat.and_two_pow_sub_one_eq_mod, Nat.shiftRight_eq_div_pow, reduceProduct,
      Nat.sub_add_cancel (by omega)]

theorem foldResidue (d z : Nat) : reduceProduct d z % d = z % d := by
  have eq : reduceProduct d z + d * (z / (d + 1)) = z := by
    unfold reduceProduct
    have h := Nat.mod_add_div z (d+1)
    rw [Nat.add_mul, Nat.one_mul] at h
    omega
  exact (Nat.add_mul_mod_self_left _ _ _).symm.trans (congrArg (· % d) eq)

theorem foldBound (d z : Nat) (small : z < d*d) : reduceProduct d z < 2*d := by
  have lo := Nat.mod_lt z (show 0 < d + 1 by omega)
  have hi : z / (d + 1) < d := by
    rw [Nat.div_lt_iff_lt_mul (by omega), Nat.mul_add, Nat.mul_one]
    omega
  unfold reduceProduct
  omega

def factor (d r : Nat) := if r ≤ d / 2 then r else d - r

theorem factorBound (d r : Nat) : 2 * factor d r ≤ d := by
  unfold factor
  split <;> omega

theorem factorSquare (d r : Nat) (lt : r < d) :
    factor d r ^ 2 % d = r ^ 2 % d := by
  unfold factor
  split
  · rfl
  · let s := d - r
    have eq : (s + r)*r + s*s = (s + r)*s + r*r := by
      rw [Nat.add_mul, Nat.add_mul, Nat.mul_comm r s]
      omega
    rw [show s + r = d by unfold s; omega] at eq
    rw [Nat.pow_two, Nat.pow_two]
    exact (Nat.mul_add_mod d r (s*s)).symm.trans
      ((congrArg (· % d) eq).trans (Nat.mul_add_mod d s (r*r)))

theorem strideBound (d x r : Nat) (p : 0 < d) (bound : x < 2*d) :
    x * factor d r < d*d := by
  have h := Nat.mul_le_mul_left d (factorBound d r)
  rw [← Nat.mul_assoc, Nat.mul_comm d 2] at h
  by_cases z : factor d r = 0
  · rw [z, Nat.mul_zero]; exact Nat.mul_pos p p
  · exact Nat.lt_of_lt_of_le (Nat.mul_lt_mul_of_pos_right bound (by omega)) h

theorem machineBounds (d m x : Nat) (hd : d < 2^31) (hm : m < 2^31) (hx : x < 2*d) :
    x < 2^32 ∧ d*d < 2^63 ∧ x*m < 2^63 ∧ (if x < d then x else x-d) = x % d := by
  have h1 := Nat.mul_le_mul (Nat.le_of_lt hd) (Nat.le_of_lt hd)
  have h2 := Nat.mul_le_mul (show x ≤ 2^32 - 1 by omega) (Nat.le_of_lt hm)
  refine ⟨by omega, by omega, by omega, ?_⟩
  split
  · exact (Nat.mod_eq_of_lt (by omega)).symm
  · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]

def state (d m x : Nat) : Nat → Nat
  | 0 => x
  | n+1 => state d m x n * m % d

theorem statePower (d m x n : Nat) (seed : x < d) :
    state d m x n = x * m ^ n % d := by
  induction n with
  | zero => simp [state, Nat.mod_eq_of_lt seed]
  | succ n ih => rw [state, ih, Nat.mod_mul_mod, Nat.pow_succ, Nat.mul_assoc]

def interleaved (d m x j : Nat) : Nat → Nat
  | 0 => reduceProduct d (x * (m^j % d))
  | n+1 => reduceProduct d (interleaved d m x j n * factor d (m^32 % d))

theorem boundedLane (d m x j n : Nat) (seed : x < d) :
    interleaved d m x j n < 2*d := by
  induction n with
  | zero =>
    rw [interleaved]
    exact foldBound _ _ (Nat.mul_lt_mul_of_le_of_lt (Nat.le_of_lt seed) (Nat.mod_lt _ (by omega)) (by omega))
  | succ n ih =>
    rw [interleaved]
    exact foldBound _ _ (strideBound _ _ _ (by omega) ih)

theorem laneResidue (d m x j n : Nat) :
    interleaved d m x j n % d = x * m^j * factor d (m^32 % d)^n % d := by
  induction n with
  | zero => rw [interleaved, foldResidue, Nat.mul_mod_mod, Nat.pow_zero, Nat.mul_one]
  | succ n ih =>
    rw [interleaved, foldResidue, ← Nat.mod_mul_mod, ih, Nat.mod_mul_mod,
        Nat.pow_succ (factor d (m^32 % d)) n, Nat.mul_assoc]

theorem evenFactor (d m n : Nat) (p : 0 < d) :
    factor d (m^32 % d) ^ (2*n) % d = m^(64*n) % d := by
  rw [Nat.pow_mul, Nat.pow_mod, factorSquare d _ (Nat.mod_lt _ p),
      ← Nat.pow_mod (m^32), ← Nat.pow_mod, ← Nat.pow_mul, ← Nat.pow_mul, ← Nat.mul_assoc]

theorem lastBlock (d m x j n : Nat) (seed : x < d) :
    interleaved d m x j (2*n) % d = state d m x (j+64*n) := by
  rw [laneResidue, ← Nat.mul_mod_mod, evenFactor d m n (by omega),
      Nat.mul_mod_mod, statePower _ _ _ _ seed, Nat.pow_add, Nat.mul_assoc]

theorem adjacent (d m x j n : Nat) (seed : x < d) :
    interleaved d m x j (2*n) * m % d = interleaved d m x (j+1) (2*n) % d := by
  rw [← Nat.mod_mul_mod, lastBlock _ _ _ _ _ seed, lastBlock _ _ _ _ _ seed,
      show j + 1 + 64*n = j + 64*n + 1 by omega, state]

theorem stepJoin (d m x a b : Nat) :
    state d m (state d m x a) b = state d m x (a+b) := by
  induction b with
  | zero => rfl
  | succ b ih => rw [state, ih, Nat.add_succ, state.eq_2 d m x (a+b)]

theorem strideTail (d m x start stop : Nat) (seed : x < d) (enough : start + 4096 ≤ stop) :
    let pairs := (stop - start - 32) / 64
    let consumed := 32 + 64 * pairs
    let tail := stop - start - consumed
    start + consumed + tail = stop ∧ tail < 64 ∧
    state d m (interleaved d m x 32 (2*pairs) % d) tail = state d m x (stop - start) := by
  dsimp
  refine ⟨by omega, by omega, ?_⟩
  rw [lastBlock _ _ _ _ _ seed, stepJoin]
  congr 1
  omega

end VectorLoops
