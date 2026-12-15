import Init

namespace WordFields

/- A true bit denotes a byte other than space or tab. The left neighbor
   of lane zero is the final bit of the preceding block, initially false. -/
def changes (x : BitVec 16) (prev : Bool) :=
  x ^^^ ((x <<< 1) ||| (if prev then 1#16 else 0#16))

theorem lane (x : BitVec 16) (prev : Bool) (i : Nat) (ok : i < 16) :
    (changes x prev).getLsbD i =
      (xor (x.getLsbD i) (if i = 0 then prev else x.getLsbD (i-1))) := by
  cases prev <;> cases i <;>
    simp [changes, ok] <;> rfl

def edges (prev : Bool) (pos : Nat) : List Bool → List Nat
  | [] => []
  | x :: xs =>
    if x = prev then edges x (pos+1) xs else pos :: edges x (pos+1) xs

def carry (prev : Bool) : List Bool → Bool
  | [] => prev
  | x :: xs => carry x xs

theorem split (xs ys : List Bool) (prev : Bool) (pos : Nat) :
    edges prev pos (xs ++ ys) =
      edges prev pos xs ++ edges (carry prev xs) (pos+xs.length) ys := by
  induction xs generalizing prev pos with
  | nil => simp [edges, carry]
  | cons x xs ih =>
    have h : pos + (xs.length + 1) = pos + 1 + xs.length := by omega
    by_cases same : x = prev <;> simp [edges, carry, same, ih, h]

theorem ordered (xs : List Bool) (prev : Bool) (pos : Nat) :
    (edges prev pos xs).Pairwise (· < ·) ∧
    ∀ i ∈ edges prev pos xs, pos ≤ i ∧ i < pos + xs.length := by
  induction xs generalizing prev pos with
  | nil => simp [edges]
  | cons x xs ih =>
    obtain ⟨sorted, bounds⟩ := ih x (pos+1)
    rw [edges, List.length_cons]
    split
    · exact ⟨sorted, fun i hi => by specialize bounds i hi; omega⟩
    · rw [List.pairwise_cons]
      refine ⟨⟨fun i hi => ?_, sorted⟩, fun i hi => ?_⟩
      · specialize bounds i hi
        omega
      · rcases List.mem_cons.mp hi with eq | mem
        · omega
        · specialize bounds i mem
          omega

/- Append one false bit to emit the end of a word reaching the slice
   boundary. This is also the effect of shifting zeros into a short tail. -/
theorem parity (xs : List Bool) (prev : Bool) (pos : Nat) :
    (edges prev pos (xs ++ [false])).length % 2 = prev.toNat := by
  induction xs generalizing prev pos with
  | nil => cases prev <;> simp [edges]
  | cons x xs ih =>
    have h := ih x (pos+1)
    cases x <;> cases prev <;> simp [edges] at h ⊢ <;> omega

theorem bounded (xs : List Bool) (pos limit cap : Nat) (ok : limit ≤ cap / 2) :
    let out := (edges false pos (xs ++ [false])).take (2*limit)
    out.length ≤ cap ∧ out.length % 2 = 0 := by
  have h := parity xs false pos
  simp only [List.length_take, Bool.toNat_false] at *
  omega

theorem overlap (start pos stop i : Nat) (full : start+16 ≤ pos)
    (short : pos < stop ∧ stop < pos+16) (active : i < stop-pos) :
    start ≤ stop-16 ∧ stop-16 + (16-(stop-pos)) + i = pos+i ∧ pos+i < stop := by
  omega

end WordFields
