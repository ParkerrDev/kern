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

-- CQO gives -1 for a negative input. Subtracting this sign word
-- implements the signed bias before a single arithmetic right shift.
theorem half (x : Int) (fits : -(2^63) ≤ x ∧ x < 2^63) :
    let sign := if x < 0 then -1 else 0
    (-(2^63) ≤ x - sign ∧ x - sign < 2^63) ∧
    (x - sign) / 2 = x.tdiv 2 ∧
    -((x - sign) / 2) = x.tdiv (-2) := by
  dsimp
  have h : x - (if x < 0 then -1 else 0) = x + bias x 2 := by
    unfold bias
    split <;> omega
  rw [h, Int.tdiv_neg, quotient x 2 (by decide)]
  exact ⟨noWrap x 2 fits.1 fits.2 (by decide) (by decide), rfl, rfl⟩

-- The product check stays in the program. For positive k, the largest
-- representable multiple of k leaves exactly MAX % k units available.
theorem affine (x k b : Int) (pos : 0 < k)
    (fit : -(2^63) ≤ x*k ∧ x*k ≤ 2^63-1)
    (room : 0 < b ∧ b ≤ (2^63-1) % k) :
    -(2^63) ≤ x*k+b ∧ x*k+b < 2^63 := by
  have bound := (Int.le_ediv_iff_mul_le pos).mpr fit.2
  have product := Int.mul_le_mul_of_nonneg_right bound (Int.le_of_lt pos)
  have rem := Int.emod_add_mul_ediv (2^63-1) k
  rw [Int.mul_comm k] at rem
  omega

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

/- Model the nonnegative part of the checked remainder loop. Int.ofNat_tmod
   identifies each natural remainder with signed truncation. A zero trip must
   retain the original temporary. -/
theorem signedStep (a b : Nat) (pb : 0 < b) (ub : b < 2^63) :
    Int.tmod a b = ↑(a % b) ∧ a % b < 2^63 :=
  ⟨(Int.ofNat_tmod a b).symm, Nat.lt_trans (Nat.mod_lt a pb) ub⟩

def remainders (a b t : Nat) : Nat × Nat × Nat :=
  if b = 0 then (a, b, t) else remainders b (a % b) (a % b)
termination_by b
decreasing_by exact Nat.mod_lt _ (by omega)

theorem remainderState (a b t : Nat) :
    remainders a b t = (a.gcd b, 0, if b = 0 then t else 0) := by
  induction b using Nat.strongRecOn generalizing a t with
  | ind b ih =>
    rw [remainders]
    split
    · subst b; simp
    · rw [ih _ (Nat.mod_lt a (by omega)), Nat.gcd_comm a b, Nat.gcd_rec b a,
          Nat.gcd_comm b (a % b)]
      split <;> simp_all

def trailing (x : Nat) : Nat :=
  if x = 0 then 0 else if x % 2 = 0 then trailing (x / 2) + 1 else 0
termination_by x
decreasing_by omega

def strip (x : Nat) := x / 2 ^ trailing x

theorem stripEven (x : Nat) (p : 0 < x) (h : x % 2 = 0) : strip x = strip (x / 2) := by
  unfold strip
  rw [trailing, ite_eq_right (by omega), ite_eq_left h, Nat.pow_succ', Nat.div_div_eq_div_mul]

theorem stripOdd (x : Nat) (h : x % 2 = 1) : strip x = x := by
  unfold strip
  rw [trailing, ite_eq_right (by omega), ite_eq_right (by omega)]
  simp

theorem normalized (x : Nat) (p : 0 < x) : strip x % 2 = 1 ∧ strip x ≤ x := by
  induction x using Nat.strongRecOn with
  | ind x ih =>
    by_cases h : x % 2 = 0
    · rw [stripEven x p h]
      have := ih (x / 2) (by omega) (by omega)
      omega
    · rw [stripOdd x (by omega)]
      omega

theorem shiftBound (x : Nat) (p : 0 < x) (u : x < 2^64) : trailing x < 64 := by
  false_or_by_contra
  have gt := Nat.pow_le_pow_right (n := 2) (by decide) (show 64 ≤ trailing x by omega)
  have zero : strip x = 0 := Nat.div_eq_of_lt (by omega)
  have := normalized x p
  omega

/- BSF can run on the wrapped subtraction before selecting its absolute value. -/
theorem trailingNeg (k x : Nat) (p : 0 < x) (u : x < 2^k) :
    trailing (2^k - x) = trailing x := by
  induction k generalizing x with
  | zero => simp at u; omega
  | succ k ih =>
    rw [Nat.pow_succ] at u ⊢
    rw [trailing, trailing.eq_1 x, ite_eq_right (by omega), ite_eq_right (by omega : x ≠ 0)]
    by_cases h : x % 2 = 0
    · rw [ite_eq_left (by omega), ite_eq_left h, show (2^k * 2 - x) / 2 = 2^k - x / 2 by omega,
          ih (x / 2) (by omega) (by omega)]
    · rw [ite_eq_right (by omega), ite_eq_right h]

theorem stripRight (a b : Nat) (ha : a % 2 = 1) : a.gcd (strip b) = a.gcd b := by
  induction b using Nat.strongRecOn with
  | ind b ih =>
    by_cases hb : b = 0
    · subst b; simp [strip]
    by_cases even : b % 2 = 0
    · have cop : a.gcd 2 = 1 := by
        rw [Nat.gcd_comm, Nat.gcd_rec, ha, Nat.gcd_one_left]
      rw [stripEven b (by omega) even, ih (b / 2) (by omega),
          ← Nat.gcd_mul_right_right_of_gcd_eq_one cop, show 2 * (b / 2) = b by omega]
    · rw [stripOdd b (by omega)]

theorem commonFactor (a b : Nat) (pa : 0 < a) (pb : 0 < b) :
    2 ^ trailing (a ||| b) * (strip a).gcd (strip b) = a.gcd b := by
  induction a using Nat.strongRecOn generalizing b with
  | ind a ih =>
    have pos : 0 < a ||| b := Nat.or_pos_iff.mpr (.inl pa)
    have odd := Nat.or_mod_two_eq_one (a := a) (b := b)
    rw [trailing, ite_eq_right (by omega)]
    split
    · have ea : a % 2 = 0 := by omega
      have eb : b % 2 = 0 := by omega
      rw [Nat.or_div_two, stripEven a pa ea, stripEven b pb eb, Nat.pow_succ',
          Nat.mul_assoc, ih (a / 2) (by omega) (b / 2) (by omega) (by omega),
          ← Nat.gcd_mul_left, show 2 * (a / 2) = a by omega, show 2 * (b / 2) = b by omega]
    · rw [Nat.pow_zero, Nat.one_mul]
      rcases odd.mp (by omega) with ha | hb
      · rw [stripOdd a ha, stripRight a b ha]
      · rw [stripOdd b hb, Nat.gcd_comm, stripRight b a hb, Nat.gcd_comm]

def reduceOdd (a b : Nat) : Nat :=
  if a = 0 ∨ b = 0 then a + b
  else if a = b then a
  else if a < b then reduceOdd a (strip (b - a))
  else reduceOdd b (strip (a - b))
termination_by a + b
decreasing_by
  · have := normalized (b - a) (by omega)
    omega
  · have := normalized (a - b) (by omega)
    omega

theorem reduceCorrect (a b : Nat) (ha : a % 2 = 1) (hb : b % 2 = 1) :
    reduceOdd a b = a.gcd b := by
  induction a, b using reduceOdd.induct with
  | case1 => omega
  | case2 => rw [reduceOdd, ite_eq_right (by omega)]; simp
  | case3 a b _ _ lt ih =>
    rw [reduceOdd, ite_eq_right (by omega), ite_eq_right (by omega), ite_eq_left lt,
        ih ha (normalized _ (by omega)).1, stripRight a _ ha, Nat.gcd_sub_self_right (by omega)]
  | case4 a b _ _ ge ih =>
    rw [reduceOdd, ite_eq_right (by omega), ite_eq_right (by omega), ite_eq_right ge,
        ih hb (normalized _ (by omega)).1, stripRight b _ hb, Nat.gcd_sub_self_right (by omega),
        Nat.gcd_comm]

def binaryGcd (a b : Nat) := 2 ^ trailing (a ||| b) * reduceOdd (strip a) (strip b)

theorem binaryCorrect (a b : Nat) (pa : 0 < a) (pb : 0 < b) :
    binaryGcd a b = a.gcd b := by
  unfold binaryGcd
  rw [reduceCorrect _ _ (normalized a pa).1 (normalized b pb).1, commonFactor a b pa pb]

def firstDivision (a b : Nat) := if a % b = 0 then b else binaryGcd b (a % b)

theorem firstCorrect (a b : Nat) (pb : 0 < b) : firstDivision a b = a.gcd b := by
  rw [firstDivision, Nat.gcd_comm a b, Nat.gcd_rec b a]
  split
  · simp_all
  · rw [binaryCorrect _ _ pb (by omega), Nat.gcd_comm]

def hybrid (a b : Nat) :=
  if b ≤ a / 64 then firstDivision a b
  else if a ≤ b / 64 then firstDivision b a
  else binaryGcd a b

theorem hybridState (a b t : Nat) (pa : 0 < a) (pb : 0 < b) (ua : a < 2^63) :
    remainders a b t = (hybrid a b, 0, 0) ∧ hybrid a b < 2^63 := by
  have eq : hybrid a b = a.gcd b := by
    unfold hybrid
    split
    · exact firstCorrect _ _ pb
    split
    · rw [firstCorrect _ _ pa, Nat.gcd_comm]
    · exact binaryCorrect _ _ pa pb
  rw [eq, remainderState, ite_eq_right (by omega)]
  exact ⟨rfl, Nat.lt_of_le_of_lt (Nat.gcd_le_left b pa) ua⟩

/- Multiplying the gcds of coprime pieces gives the gcd of the product.
   A piece is applied only after an exact division and a coprimality test. -/
theorem gcdPiece (a b x : Nat) (h : a.gcd b = 1) :
    (a*b).gcd x = a.gcd x * b.gcd x := by
  apply Nat.dvd_antisymm
  · have w := Nat.gcd_dvd_left (a*b) x
    have z := Nat.gcd_dvd_right (a*b) x
    have m := Nat.dvd_gcd w (Nat.dvd_trans z (Nat.dvd_mul_left x a))
    rw [Nat.gcd_mul_left] at m
    have n := Nat.dvd_gcd m (Nat.dvd_trans z (Nat.dvd_mul_right x (b.gcd x)))
    rwa [Nat.gcd_mul_right] at n
  · have c : (a.gcd x).gcd (b.gcd x) = 1 := by
      apply Nat.eq_one_of_dvd_one
      rw [← h]
      exact Nat.dvd_gcd (Nat.dvd_trans (Nat.gcd_dvd_left _ _) (Nat.gcd_dvd_left _ _))
        (Nat.dvd_trans (Nat.gcd_dvd_right _ _) (Nat.gcd_dvd_left _ _))
    apply Nat.dvd_gcd (Nat.mul_dvd_mul (Nat.gcd_dvd_left _ _) (Nat.gcd_dvd_left _ _))
    have k := Nat.dvd_gcd (Nat.mul_dvd_mul_left (a.gcd x) (Nat.gcd_dvd_right b x))
      (Nat.mul_dvd_mul_right (Nat.gcd_dvd_right a x) (b.gcd x))
    rw [Nat.mul_comm x (b.gcd x), Nat.gcd_mul_right, c, Nat.one_mul] at k
    exact k

/- Entry j of a piece's table is gcd(d,j). The period may be a multiple
   of d so even very short periods can move by 16 with one wrap. -/
theorem tableLane (d period x lane : Nat) (h : d ∣ period) :
    d.gcd (x % period + lane) = d.gcd (x + lane) := by
  have w := Nat.dvd_trans h (Nat.dvd_mul_right period (x / period))
  have t : x + lane = x % period + lane + period * (x / period) := by
    rw [Nat.add_right_comm, Nat.mod_add_div]
  obtain ⟨k,hk⟩ := w
  rw [t, hk, Nat.gcd_add_mul_left_right]

theorem tableBlock (a b c p q r x j : Nat)
    (ab : a.gcd (b*c) = 1) (bc : b.gcd c = 1) (pa : a ∣ p) (pb : b ∣ q) (pc : c ∣ r) :
    a.gcd (x % p + j) * b.gcd (x % q + j) * c.gcd (x % r + j) =
      (a*(b*c)).gcd (x+j) := by
  rw [tableLane _ _ _ _ pa, tableLane _ _ _ _ pb, tableLane _ _ _ _ pc,
      gcdPiece a _ _ ab, gcdPiece b _ _ bc, Nat.mul_assoc]

theorem nextResidue (x p j : Nat) (lo : 16 ≤ p) (hi : p ≤ 127) (lane : j < 16) :
    x % p + j < p + 15 ∧ p + 15 ≤ 142 ∧
    (if x % p < p - 16 then x % p + 16 else x % p - (p - 16)) = (x+16) % p := by
  have := Nat.mod_lt x (show 0 < p by omega)
  refine ⟨by omega, by omega, ?_⟩
  rw [← Nat.mod_add_mod]
  split
  · exact (Nat.mod_eq_of_lt (by omega)).symm
  · rw [Nat.mod_eq_sub_mod (show p ≤ x % p + 16 by omega), Nat.mod_eq_of_lt (show x % p + 16 - p < p by omega)]
    omega

theorem packedBounds (a b c : Nat) (pa : a ≤ 127) (pb : b ≤ 127) (pc : c ≤ 127) :
    a*b < 2^15 ∧ a*b*c ≤ 127^3 ∧ 127^3 + a*b*c < 2^31 := by
  have h := Nat.mul_le_mul pa pb
  have k := Nat.mul_le_mul h pc
  omega

/- VPMADDWD contributes two products to each dword. The next
   VPADDD retains the bound until we widen the batch to qwords. -/
theorem batchBound (sum pair used : Nat) (room : used < 512)
    (prior : sum ≤ used * (2 * 127^3)) (next : pair ≤ 2 * 127^3) :
    sum + pair ≤ (used+1) * (2 * 127^3) ∧ sum + pair < 2^31 := by
  omega

def gcdSum (d x : Nat) : Nat → Nat
  | 0 => 0
  | n+1 => gcdSum d x n + d.gcd (x+n)

theorem sumJoin (d x n m : Nat) :
    gcdSum d x (n+m) = gcdSum d x n + gcdSum d (x+n) m := by
  induction m with
  | zero => simp [gcdSum]
  | succ m ih => rw [← Nat.add_assoc, gcdSum, ih, gcdSum, Nat.add_assoc, Nat.add_assoc x]

theorem sumBound (d x n : Nat) (p : 0 < d) (b : d ≤ 127^3) :
    gcdSum d x n ≤ n * 127^3 := by
  induction n with
  | zero => simp [gcdSum]
  | succ n ih =>
    rw [gcdSum, Nat.succ_mul]
    exact Nat.add_le_add ih (Nat.le_trans (Nat.gcd_le_left _ p) b)

/- The vector prefix leaves at least one original iteration. Its final
   checked addition suffices since every partial sum is nonnegative
   and no greater than the full prefix. -/
theorem rangePrefix (d x last i j : Nat) (acc : Int)
    (p : 0 < d) (b : d ≤ 127^3) (u : last < 2^31) (h : i + 256 ≤ last)
    (shorter : j ≤ (last-i)/16*16)
    (low : -(2^63) ≤ acc)
    (ok : acc + gcdSum d x ((last-i)/16*16) < 2^63) :
    let n := (last-i)/16*16
    n < last+1-i ∧ last+1-i ≤ n+16 ∧ gcdSum d x n < 2^63 ∧
    -(2^63) ≤ acc + gcdSum d x j ∧ acc + gcdSum d x j < 2^63 := by
  let n := (last-i)/16*16
  have bound := sumBound d x n p b
  have sub := sumJoin d x j (n-j)
  rw [Nat.add_sub_of_le shorter] at sub
  dsimp only
  unfold n at *
  omega

/- An immediate word fill cannot read a value written earlier in the
   loop. Compare the two orders at an arbitrary observed array slot. -/
def descending (v : Int) (slot : Nat) : Nat → Int → Int
  | 0, old => old
  | n+1, old => descending v slot n (if slot = n+1 then v else old)

def ascending (v : Int) (slot : Nat) : Nat → Int → Int
  | 0, old => old
  | n+1, old => if slot = n+1 then v else ascending v slot n old

theorem fillOrder (v old : Int) (slot n : Nat) :
    descending v slot n old = ascending v slot n old := by
  induction n generalizing old with
  | zero => rfl
  | succ n ih =>
    rw [descending, ascending, ih]
    by_cases hit : slot = n+1
    · simp only [hit, ite_true]
      suffices h : ∀ m, ascending v (n+1) m v = v from h n
      intro m
      induction m with
      | zero => rfl
      | succ m h => simp [ascending, h]
    · simp [hit]

/-- The first scalar store is the largest index. Once it fits, every
    decrement and every forward store fits, including the last byte. -/
theorem fillBounds (n cap k : Nat) (first : n < cap) (step : k < n) :
    0 < n-k ∧ n-k ≤ n ∧ n-(k+1) = n-k-1 ∧
    1+k < cap ∧ 8*(1+k)+7 < 8*cap ∧ n-n = 0 := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩ <;> omega

/- The native signed divide checks the two invalid inputs before
   exposing either result. Model a trap separately from exhaustion of
   fuel, so a zero dividend or a unit divisor need not terminate. -/
def checkedPair (x d : Int) : Option (Int × Int) :=
  if d = 0 ∨ (x = -(2^63) ∧ d = -1) then none
  else some (x.tdiv d, x.tmod d)

inductive FactorStep where
  | trap
  | exit (x : Int)
  | update (q : Int)

def separate (x d : Int) : FactorStep :=
  match (checkedPair x d).map Prod.snd with
  | none => .trap
  | some r =>
    if r ≠ 0 then .exit x
    else match (checkedPair x d).map Prod.fst with
      | none => .trap
      | some q => .update q

def reused (x d : Int) : FactorStep :=
  match checkedPair x d with
  | none => .trap
  | some (q, r) => if r = 0 then .update q else .exit x

theorem reuseStep (x d : Int) : reused x d = separate x d := by
  unfold separate reused
  cases checkedPair x d with
  | none => rfl
  | some pair =>
    obtain ⟨q,r⟩ := pair
    by_cases h : r = 0 <;> simp [h]

/- Read the divisor from the current state. Distinct registers use a
   constant function and an aliased dividend and divisor use identity. -/
def factors (test : Int → Int → FactorStep) (d : Int → Int) : Nat → Int → Option (Option Int)
  | 0, _ => none
  | n+1, x =>
    match test x (d x) with
    | .trap => some none
    | .exit y => some (some y)
    | .update q => factors test d n q

theorem reuseLoop (d : Int → Int) (fuel : Nat) (x : Int) :
    factors reused d fuel x = factors separate d fuel x := by
  induction fuel generalizing x with
  | zero => rfl
  | succ n ih =>
    rw [factors, factors, reuseStep]
    cases separate x (d x) <;> simp [ih]

end Rotation
