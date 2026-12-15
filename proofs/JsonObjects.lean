import Init

namespace JsonObjects

abbrev Bytes := List UInt8
abbrev Field := Bytes × Bytes

/- Each new member overwrites the value in the original position, or
   appends a new pair after all previously seen keys. -/
def put (k v : Bytes) : List Field → List Field
  | [] => [(k, v)]
  | (a, b) :: rest =>
      if a = k then (a, v) :: rest else (a, b) :: put k v rest

def read (k : Bytes) : List Field → Option Bytes
  | [] => none
  | (a, b) :: rest => if a = k then some b else read k rest

theorem latest (k v : Bytes) (xs : List Field) : read k (put k v xs) = some v := by
  induction xs with
  | nil => simp [read, put]
  | cons pair rest ih =>
    rcases pair with ⟨a,b⟩
    by_cases h : a = k <;> simp [put, read, h, ih]

theorem unrelated (k q v : Bytes) (ne : k ≠ q) (xs : List Field) :
    read q (put k v xs) = read q xs := by
  induction xs with
  | nil => simp [read, put, ne]
  | cons pair rest ih =>
    rcases pair with ⟨a,b⟩
    by_cases h : a = k <;> simp [put, read, h, ne, ih]

theorem keyOrder (k v : Bytes) (xs : List Field) :
    (put k v xs).map Prod.fst =
      if k ∈ xs.map Prod.fst then xs.map Prod.fst else xs.map Prod.fst ++ [k] := by
  induction xs with
  | nil => simp [put]
  | cons pair rest ih =>
    rcases pair with ⟨a,b⟩
    by_cases h : a = k
    · simp [h, put]
    · simp only [put, ite_eq_right h, List.map_cons, List.mem_cons, or_iff_right (Ne.symm h), ih, List.cons_append]
      split <;> rfl

/- Closing the two gaps leaves the intervening fields followed by the
   replacement. Three reversals move the replacement to the front. -/
theorem rotate (middle replacement : Bytes) :
    (middle.reverse ++ replacement.reverse).reverse = replacement ++ middle := by
  simp

theorem shrink (atByte prior key value finish : Nat)
    (a : atByte ≤ prior) (b : prior ≤ key) (c : key ≤ value) (d : value ≤ finish) :
    atByte + (key - prior) + (finish - value) ≤ finish := by omega

theorem slots (first count limit : Nat) (room : first + 2 * count ≤ limit)
    (i : Nat) (hi : i < count) : first + 2 * i + 1 < limit := by omega

theorem copyRoom (next limit count bytes : Nat) (base : next + 2 * count ≤ limit)
    (space : (bytes + 7) / 8 ≤ limit - next - 2 * count) :
    8 * (next + 2 * count) + bytes ≤ 8 * limit := by omega

theorem escapedByte (pending extra encoded : Nat)
    (fit : pending + extra ≤ encoded) (byte : 0 < pending) :
    pending - 1 ≤ encoded - (1 + extra) := by omega

end JsonObjects
