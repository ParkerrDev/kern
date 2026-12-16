import Init

namespace ResidueLoops

-- A zero divisor never occurs in the program. Keeping the positive
-- check explicit makes termination independent of that precondition.
def reduce (v i : Nat) : Nat :=
  if 0 < i ∧ i ≤ v then reduce (v-i) i else v
termination_by v
decreasing_by omega

theorem remainder (v i : Nat) (hi : 0 < i) : reduce v i = v % i := by
  rw [reduce]
  split
  next h =>
    rw [remainder (v-i) i hi]
    exact (Nat.mod_eq_sub_mod h.2).symm
  next h => exact (Nat.mod_eq_of_lt (by omega)).symm
termination_by v
decreasing_by omega

theorem ring (v i : Nat) (hi : 2 ≤ i) (bound : v < i-1) (cap : i ≤ 5000) :
    reduce (v+7) i = (v+7) % i ∧ reduce (v+7) i < i ∧
    v+7 ≤ 5005 ∧ v+7 < 4*i ∧ (6 ≤ i → v+7 < 2*i) := by
  rw [remainder _ _ (by omega)]
  exact ⟨rfl, Nat.mod_lt _ (by omega), by omega, by omega, by omega⟩

abbrev modulus : Nat := 1000003

def trim (v : Nat) := if v ≥ modulus then v - modulus else v

theorem once (v : Nat) (h : v < 2*modulus) :
    trim v = v % modulus ∧ trim v < modulus := by
  unfold trim
  split
  next high =>
    rw [Nat.mod_eq_sub_mod high, Nat.mod_eq_of_lt (show v-modulus < modulus by omega)]
    exact ⟨rfl, by omega⟩
  next low =>
    rw [Nat.mod_eq_of_lt (show v < modulus by omega)]
    exact ⟨rfl, by omega⟩

-- A missing predecessor is represented by zero, outside ASCII digits.
def valid (last x : Nat) := last = 49 ∨ last = 50 ∧ x ≤ 54

theorem pair (last x : Nat)
    (hx : 48 ≤ x ∧ x ≤ 57) :
    valid last x ↔ 10 ≤ 10*(last-48)+(x-48) ∧ 10*(last-48)+(x-48) ≤ 26 := by
  unfold valid
  omega

theorem decode (a b : Nat) (ha : a < modulus) (hb : b < modulus)
    (single double : Bool) :
    let v := (if single then b else 0) + (if double then a else 0)
    v ≤ 2000004 ∧ trim v = v % modulus ∧ trim v < modulus := by
  intro v
  have bound : v < 2*modulus := by
    unfold v
    split <;> split <;> omega
  have hv : v ≤ 2000004 := by
    unfold modulus at ha hb
    unfold v
    split <;> split <;> omega
  exact ⟨hv, once v bound⟩

def seek (n d : Nat) : Nat :=
  if 0 < d ∧ d ≤ 6*n then seek n (d+(d+5)/6) else d
termination_by 6*n+1-d
decreasing_by omega

theorem resume (n d : Nat) (hd : 0 < d) :
    seek (n+1) d = seek (n+1) (seek n d) := by
  rw [seek.eq_1 n d]
  split
  · rw [seek.eq_1 (n+1) d, ite_eq_left (by omega)]
    exact resume n _ (by omega)
  · rfl
termination_by 6*n+1-d
decreasing_by omega

theorem wrap (n d v : Nat) (hn : 0 < n) (near : 6*(n-1) < d)
    (sum : d+v = 7*n) : seek n d + v%n = 7*n := by
  rw [seek]
  split
  · have hv : n ≤ v := by omega
    rw [show (d+5)/6 = n by omega, Nat.mod_eq_sub_mod hv]
    exact wrap n (d+n) (v-n) hn (by omega) (by omega)
  · rw [Nat.mod_eq_of_lt (show v < n by omega)]
    exact sum
termination_by v
decreasing_by omega

def joseph : Nat → Nat
  | 0 => 0
  | n+1 => (joseph n + 7) % (n+1)

theorem result (n : Nat) (hn : 0 < n) : seek n 1 + joseph n = 7*n := by
  induction n with
  | zero => omega
  | succ n ih =>
    cases n with
    | zero =>
      have h := wrap 1 1 6 (by decide) (by decide) (by decide)
      rw [show joseph 1 = 6%1 by decide]
      exact h
    | succ k =>
      have h := ih (by omega)
      have hj : joseph (k+1) < k+1 := Nat.mod_lt _ (by omega)
      rw [resume (k+1) 1 (by decide), joseph.eq_2 (k+1)]
      exact wrap _ _ _ hn (by omega) (by omega)

theorem bounds (n d : Nat) (cap : n ≤ 5000) (step : d ≤ 6*n) :
    d+5 ≤ 30005 ∧ d+(d+5)/6 ≤ 7*n ∧ 7*n ≤ 35000 := by omega

-- Carry the five-unit bias in the loop variable instead of adding it
-- before each division. Inputs are positive, so the first ring is known.
def shifted (n e : Nat) : Nat :=
  if 6 ≤ e ∧ e ≤ 6*n+5 then shifted n (e+e/6) else e
termination_by 6*n+6-e
decreasing_by omega

theorem bias (n d : Nat) (hd : 0 < d) :
    shifted n (d+5) = seek n d + 5 := by
  rw [shifted, seek]
  by_cases h : d ≤ 6*n
  · rw [ite_eq_left (by omega), ite_eq_left (by omega)]
    rw [show d+5+(d+5)/6 = d+(d+5)/6+5 by omega]
    exact bias n _ (by omega)
  · rw [ite_eq_right (by omega), ite_eq_right (by omega)]
termination_by 6*n+1-d
decreasing_by omega

theorem seed (n : Nat) (hn : 0 < n) : seek n 1 = seek n 7 := by
  have first : seek 1 1 = 7 := by
    have h := result 1 (by decide)
    rw [show joseph 1 = 0 by decide] at h
    omega
  induction n with
  | zero => omega
  | succ k ih =>
    cases k with
    | zero =>
      rw [first, seek.eq_1 1 7, ite_eq_right (by omega)]
    | succ k =>
      rw [resume (k+1) 1 (by decide), resume (k+1) 7 (by decide), ih (by omega)]

theorem survivor (n : Nat) (hn : 0 < n) :
    shifted n 12 + joseph n = 7*n+5 := by
  have h := result n hn
  rw [seed n hn] at h
  have b := bias n 7 (by decide)
  change shifted n 12 = seek n 7 + 5 at b
  omega

theorem shiftedBound (n e : Nat) (cap : n ≤ 5000) (step : e ≤ 6*n+5) :
    e+e/6 ≤ 7*n+5 ∧ 7*n+5 ≤ 35005 := by omega

-- The two counts are for prefixes ending before and at the previous
-- digit. A zero byte here is ASCII 48, distinct from the initial sentinel.
def ways (a b last : Nat) : List Nat → Nat
  | [] => b
  | x :: xs =>
    let v := (if x = 48 then 0 else b) +
      (if last = 49 ∨ last = 50 ∧ x ≤ 54 then a else 0)
    ways b (trim v) x xs

theorem emptyCounts (xs : List Nat) (last : Nat) : ways 0 0 last xs = 0 := by
  induction xs generalizing last with
  | nil => rfl
  | cons x xs ih =>
    simp [ways, trim, modulus, ih]

theorem invalidZero (a b last : Nat) (xs : List Nat) (bad : last < 49 ∨ last > 50) :
    ways a b last (48 :: xs) = 0 := by
  have h : ¬(last = 49 ∨ last = 50 ∧ 48 ≤ 54) := by omega
  rw [ways, ite_eq_left rfl, ite_eq_right h]
  change ways b 0 48 xs = 0
  cases xs with
  | nil => rfl
  | cons x rest => simp [ways, trim, modulus, emptyCounts]

-- A pair of ASCII digits encodes ten times the first digit plus
-- the second, with a bias of 11 * 48. The sentinel cannot lead a pair.
theorem decimalPair (last x : Nat) (hx : 48 ≤ x ∧ x ≤ 57) :
    (49 ≤ last ∧ last*10+x ≤ 554) ↔ valid last x := by
  unfold valid
  omega

theorem decimalBound (last x : Nat) (hl : last ≤ 57) (hx : x ≤ 57) :
    last*10 ≤ 570 ∧ last*10+x ≤ 627 := by omega

def decimal (a b last : Nat) : List Nat → Nat
  | [] => b
  | x :: xs =>
    let v := if x = 48 then 0 else b
    if 49 ≤ last ∧ last*10+x ≤ 554 then decimal b ((v+a)%modulus) x xs
    else if x = 48 then 0 else decimal b v x xs

theorem decimalExact (xs : List Nat) (a b last : Nat)
    (ha : a < modulus) (hb : b < modulus)
    (digits : ∀ x ∈ xs, 48 ≤ x ∧ x ≤ 57) :
    decimal a b last xs = ways a b last xs := by
  induction xs generalizing a b last with
  | nil => rfl
  | cons x xs ih =>
    have hx := digits x (by simp)
    have tail : ∀ y ∈ xs, 48 ≤ y ∧ y ≤ 57 := by
      intro y hy
      exact digits y (by simp [hy])
    rw [decimal]
    split
    next yes =>
      have ok := (decimalPair last x hx).mp yes
      unfold valid at ok
      rw [ways, ite_eq_left ok]
      have small : (if x = 48 then 0 else b) + a < 2*modulus := by split <;> omega
      rw [(once _ small).1]
      exact ih _ _ _ hb (Nat.mod_lt _ (by decide)) tail
    next no =>
      have bad := mt (decimalPair last x hx).mpr no
      unfold valid at bad
      split
      next zero =>
        subst x
        exact (invalidZero a b last xs (by omega)).symm
      next nz =>
        rw [ways, ite_eq_right bad]
        simp only [nz, ↓reduceIte, Nat.add_zero]
        have reduced : trim b = b := by unfold trim; split <;> omega
        rw [reduced]
        exact ih _ _ _ hb hb tail

end ResidueLoops
