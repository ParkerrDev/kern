import Std

namespace CsvSeparator

def separator (quoted : Bool) : Int := if quoted then -44 else 44

def original : List Nat → Bool → Nat → Nat
  | [], _, n => n
  | b :: bs, q, n =>
    let next := if b = 34 then !q else q
    original bs next (if b = 44 ∧ next = false then n + 1 else n)

def signed : List Nat → Int → Nat → Nat
  | [], _, n => n
  | b :: bs, s, n =>
    let next := if b = 34 then -s else s
    signed bs next (if (b : Int) = next then n + 1 else n)

theorem flip (q : Bool) : -separator q = separator (!q) := by
  cases q <;> rfl

theorem hit (q : Bool) (b : Nat) :
    (b : Int) = separator q ↔ b = 44 ∧ q = false := by
  cases q <;> simp [separator] <;> omega

theorem same (bs : List Nat) (q : Bool) (n : Nat) :
    signed bs (separator q) n = original bs q n := by
  induction bs generalizing q n with
  | nil => rfl
  | cons b bs ih =>
    simp only [signed, original]
    split <;> simp only [flip, hit, ih]

theorem limit (bs : List Nat) (q : Bool) (n : Nat) :
    original bs q n ≤ n + bs.length := by
  induction bs generalizing q n with
  | nil => simp [original]
  | cons b bs ih =>
    simp only [original, List.length_cons]
    exact Nat.le_trans (ih _ _) (by split <;> split <;> omega)

theorem bounds (bs : List Nat) (size : bs.length ≤ 256) (q : Bool) :
    -44 ≤ -separator q ∧ -separator q ≤ 44 ∧ signed bs (separator q) 1 ≤ 257 := by
  rw [same]
  have h := limit bs q 1
  cases q <;> simp [separator] <;> omega

end CsvSeparator
