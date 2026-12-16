import Init

namespace DigitLoops

-- s is the sum of the k decoded digits retained so far.
def biased (s k : Int) := s + 48 * k - 240

theorem initial : biased 0 0 = -240 := by decide

theorem grow (s k d : Int) :
    biased s k + (48+d) = biased (s+d) (k+1) := by
  unfold biased
  omega

theorem partialWindow (s k : Int) (hk : 0 ≤ k ∧ k < 5) (hs : 0 ≤ s ∧ s ≤ 9*k) :
    -240 ≤ biased s k ∧ biased s k < 0 := by
  unfold biased
  omega

theorem slide (s d old : Int) (hs : 0 ≤ s ∧ s ≤ 45) (hd : 0 ≤ d ∧ d ≤ 9) :
    biased s 5 = s ∧ biased s 5 + (48+d) ≤ 102 ∧
    biased s 5 + (48+d) - (48+old) = biased (s+d-old) 5 := by
  unfold biased
  omega

theorem smooth (a b c : Int) (ha : 48 ≤ a ∧ a ≤ 57)
    (hb : 48 ≤ b ∧ b ≤ 57) (hc : 48 ≤ c ∧ c ≤ 57) :
    0 ≤ (a+b)+(b+c)-192 ∧ (a+b)+(b+c)-192 ≤ 36 ∧
    ((a+b)+(b+c)-192) / 4 = ((a-48)+2*(b-48)+(c-48)) / 4 := by omega

theorem seed (a b : Int) (ha : 48 ≤ a ∧ a ≤ 57) (hb : 48 ≤ b ∧ b ≤ 57) :
    0 ≤ 96+(a+b)-192 ∧ 0 * ((96+(a+b)-192) / 4) = 0 := by omega

def doubled (d : Int) := if 2*d > 9 then 2*d-9 else 2*d

theorem luhn (a b : Int) (ha : 48 ≤ a ∧ a ≤ 57) (hb : 48 ≤ b ∧ b ≤ 57) :
    0 ≤ b-48 ∧ b-48 ≤ 9 ∧ 0 ≤ a-45 ∧ (a-45)/8 ≤ 1 ∧
    b + 2*a - 144 - 9*((a-45)/8) = (b-48) + doubled (a-48) ∧
    0 ≤ doubled (a-48) ∧ doubled (a-48) ≤ 9 := by
  unfold doubled
  split <;> omega

theorem pairIndex (i size : Int) (hi : 2 ≤ i ∧ i ≤ size) (hs : size ≤ 256) :
    0 ≤ i-2 ∧ i-2+1 < size ∧ i-2+1 < 256 ∧ i-2 < i := by omega

def step (x : Nat) := if x%2 = 0 then x/2 else 3*x+1

-- The odd step is still checked before halving. The intermediate
-- cannot terminate the original loop and the next step must be even.
theorem odd (x : Nat) (hx : 1 < x) (ho : x%2 ≠ 0) :
    step x = 3*x+1 ∧ 1 < step x ∧ step x % 2 = 0 ∧
    step (step x) = (3*x+1)/2 := by
  have he : (3*x+1)%2 = 0 := by omega
  have h : step x = 3*x+1 := by simp [step, ho]
  rw [h]
  simp [step, he]
  omega

theorem even (x : Nat) (h : x%2 = 0) : step x = x/2 := by
  simp [step, h]

-- The first digit in an odd-length input is undoubled. Reading
-- from the right makes the parity independent of the total length.
def reference (twice : Bool) : List Int → Int
  | [] => 0
  | b :: rest =>
    (if twice then doubled (b-48) else b-48) + reference (!twice) rest

def checksum : List Int → Int
  | [] => 0
  | [b] => b-48
  | b :: a :: rest => b + 2*a - 144 - 9*((a-45)/8) + checksum rest

theorem pairs (xs : List Int) (valid : ∀ x ∈ xs, 48 ≤ x ∧ x ≤ 57) :
    checksum xs = reference false xs := by
  match xs with
  | [] => rfl
  | [b] => simp [checksum, reference]
  | b :: a :: rest =>
    have ha := valid a (by simp)
    have hb := valid b (by simp)
    have ih := pairs rest (by
      intro x hx
      exact valid x (by simp [hx]))
    have h := (luhn a b ha hb).2.2.2.2.1
    simp [checksum, reference, ih, h, Int.add_assoc]

-- A finite trace is a witness, with one constructor per ordinary
-- step. Compress it without assuming that every starting value reaches 1.
inductive Trace : Nat → Nat → Prop where
  | stop : Trace 1 0
  | more {x k : Nat} : 1 < x → Trace (step x) k → Trace x (k+1)

inductive Fused : Nat → Nat → Prop where
  | stop : Fused 1 0
  | half {x k : Nat} : 1 < x → x%2 = 0 → Fused (x/2) k → Fused x (k+1)
  | doubleStep {x k : Nat} :
    1 < x → x%2 ≠ 0 → Fused ((3*x+1)/2) k → Fused x (k+2)

theorem trace {n k : Nat} (h : Trace n k) : Fused n k := by
  cases h with
  | stop => exact .stop
  | @more _ j hx rest =>
    by_cases he : n%2 = 0
    · rw [even n he] at rest
      exact .half hx he (trace rest)
    · obtain ⟨_, hgt, _, eq⟩ := odd n hx he
      cases j with
      | zero =>
        have done : ∀ y, Trace y 0 → y = 1 := by
          intro y hy
          cases hy
          rfl
        exact False.elim (by have := done _ rest; omega)
      | succ j =>
        have advance : ∀ y, Trace y (j+1) → Trace (step y) j := by
          intro y hy
          cases hy with
          | more _ tail => exact tail
        have tail := advance _ rest
        rw [eq] at tail
        exact .doubleStep hx he (trace tail)
termination_by k

end DigitLoops
