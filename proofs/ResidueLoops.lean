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

end ResidueLoops
