import Init

namespace AdjacentSignals

-- Extra bytes in the left list are ignored when the right slice ends.
def sad : List Int → List Int → Nat
  | a :: xs, b :: ys => (a-b).natAbs + sad xs ys
  | _, _ => 0

def change : List Int → Nat
  | a :: b :: xs => ((b-48)-(a-48)).natAbs + change (b :: xs)
  | _ => 0

theorem variation (xs : List Int) : sad xs xs.tail = change xs := by
  match xs with
  | [] => rfl
  | [_] => rfl
  | a :: b :: rest =>
    have ih := variation (b :: rest)
    change (a-b).natAbs + sad (b :: rest) (b :: rest).tail =
      ((b-48)-(a-48)).natAbs + change (b :: rest)
    rw [ih]
    omega

theorem slices (n : Nat) (h : 1 < n) (cap : n ≤ 256) :
    0 + (n-1) ≤ 256 ∧ 1 + (n-1) = n ∧ n-1 ≤ 255 ∧ (n-1)*255 ≤ 65025 := by
  omega

-- i is the index of the center byte. The new sample is at i+1.
def carry (i last pair : Int) : List Int → Int
  | [] => 0
  | x :: xs =>
    let next := last + x
    i * ((pair + next - 192) / 4) + carry (i+1) x next xs

def reference (i a b : Int) : List Int → Int
  | [] => 0
  | c :: xs =>
    i * (((a-48) + 2*(b-48) + (c-48)) / 4) + reference (i+1) b c xs

theorem smooth (xs : List Int) (i a b : Int) :
    carry i b (a+b) xs = reference i a b xs := by
  induction xs generalizing i a b with
  | nil => rfl
  | cons c xs ih =>
    rw [carry, reference, ih]
    rw [show a+b+(b+c)-192 = (a-48)+2*(b-48)+(c-48) by omega]

theorem start (xs : List Int) (a b : Int) :
    carry 0 a 96 (b :: xs) = reference 1 a b xs := by
  rw [carry, Int.zero_mul, Int.zero_add, smooth]
  rfl

theorem empty (stale : Int) : carry 0 stale 96 [] = 0 := rfl

-- A separate subtotal and direct accumulation have the same final
-- result or failure for nonnegative contributions. No partial total
-- is printed on the failure path.
def addAll (limit acc : Nat) : List Nat → Option Nat
  | [] => some acc
  | x :: xs =>
    if acc+x ≤ limit then addAll limit (acc+x) xs else none

theorem complete (xs : List Nat) (limit acc : Nat) (ok : acc ≤ limit) :
    addAll limit acc xs =
    if acc + xs.sum ≤ limit then some (acc + xs.sum) else none := by
  induction xs generalizing acc with
  | nil => simp [addAll, ok]
  | cons x xs ih =>
    rw [addAll, List.sum_cons, ← Nat.add_assoc]
    split
    · exact ih _ ‹_›
    · rw [ite_eq_right (by omega)]

theorem direct (xs : List Nat) (limit acc : Nat) (ok : acc ≤ limit) :
    addAll limit acc xs =
    (addAll limit 0 xs).bind (fun v => if acc+v ≤ limit then some (acc+v) else none) := by
  rw [complete xs limit acc ok, complete xs limit 0 (by omega), Nat.zero_add]
  by_cases h : xs.sum ≤ limit
  · rw [ite_eq_left h]
    rfl
  · rw [ite_eq_right h, ite_eq_right (by omega)]
    rfl

theorem nonnegative (pair a b i : Int) (hp : 96 ≤ pair) (ha : 48 ≤ a) (hb : 48 ≤ b)
    (hi : 1 ≤ i) : 0 ≤ ((pair + (a+b) - 192) / 4) * (i-1) := by
  exact Int.mul_nonneg (by omega) (by omega)

end AdjacentSignals
