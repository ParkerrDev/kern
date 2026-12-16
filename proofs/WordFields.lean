import Init

namespace WordFields

/- A true bit denotes a byte other than space or tab. The left neighbor
   of lane zero is the final bit of the preceding block, initially false. -/
def changes {n : Nat} (x : BitVec n) (p : Bool) :=
  x ^^^ ((x <<< 1) ||| (if p then 1#n else 0#n))

theorem lane {n : Nat} (x : BitVec n) (p : Bool) (i : Nat) (ok : i < n) :
    (changes x p).getLsbD i =
      xor (x.getLsbD i) (if i = 0 then p else x.getLsbD (i-1)) := by
  cases p <;> cases i <;> simp [changes, ok] <;> rfl

theorem pair (lo hi : BitVec 16) (p : Bool) :
    changes (hi ++ lo) p = changes hi (lo.getLsbD 15) ++ changes lo p := by
  apply BitVec.eq_of_getLsbD_eq
  intro i ok
  rw [BitVec.getLsbD_append, lane _ _ _ ok]
  by_cases h : i < 16
  · have h' : i-1 < 16 := by omega
    rw [ite_eq_left h, lane _ _ _ h]
    simp only [BitVec.getLsbD_append, ite_eq_left h, ite_eq_left h']
  · have h' : i-16 < 16 := by omega
    rw [ite_eq_right h, lane _ _ _ h']
    by_cases eq : i = 16
    · subst i
      simp only [BitVec.getLsbD_append]
      rfl
    · have prev : ¬ i-1 < 16 := by omega
      have nz : i ≠ 0 := by omega
      have nz' : i-16 ≠ 0 := by omega
      simp only [BitVec.getLsbD_append, ite_eq_right h, ite_eq_right nz, ite_eq_right nz', ite_eq_right prev]
      rw [show i-1-16 = i-16-1 by omega]

theorem pairCarry (lo hi : BitVec 16) :
    (hi ++ lo).getLsbD 31 = hi.getLsbD 15 := by
  rw [BitVec.getLsbD_append]
  rfl

theorem range32 (start pos stop : Nat) (h : start ≤ pos) (ok : pos+32 ≤ stop) :
    start ≤ pos ∧ pos+16 ≤ stop ∧ start ≤ pos+16 ∧ pos+16+16 ≤ stop := by
  omega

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

/- Wasm widens the bitmask into an i32. Clear the extra edge that
   shifting the final lane would otherwise place at position 16. -/
theorem wasmMask (x : BitVec 16) (p : Bool) :
    (changes (x.zeroExtend 32) p &&& 65535#32) = (changes x p).zeroExtend 32 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have mask : 65535#32 = (BitVec.allOnes 16).zeroExtend 32 := by decide
  rw [mask, BitVec.getLsbD_and, lane _ _ _ hi]
  have prev : i-1 < 32 := by omega
  simp only [BitVec.getLsbD_setWidth, BitVec.getLsbD_allOnes, decide_eq_true hi,
    decide_eq_true prev, Bool.true_and]
  by_cases small : i < 16
  · rw [lane _ _ _ small, decide_eq_true small, Bool.and_true]
  · rw [decide_eq_false small, Bool.and_false, BitVec.getLsbD_of_ge _ _ (Nat.le_of_not_gt small)]

theorem wasmCarry (x : BitVec 16) :
    (x.zeroExtend 32 >>> 15) = (if x.getLsbD 15 then 1#32 else 0#32) := by
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  rw [BitVec.getLsbD_ushiftRight, BitVec.getLsbD_setWidth]
  cases i with
  | zero => cases x.getLsbD 15 <;> decide
  | succ i =>
    have big : 16 ≤ 15 + (i + 1) := by omega
    rw [BitVec.getLsbD_of_ge _ _ big]
    split <;> simp

/- Both arrays fit the task arena. Validate the limit before scaling
   to bytes. If the final word is still open, its closing slot exists. -/
theorem wasmOutput (base capacity limit written : Nat)
    (arena : base + 8 * capacity ≤ 536870912) (bound : limit ≤ capacity / 2)
    (room : written < 2 * limit) :
    base + 8 * written + 8 ≤ base + 16 * limit ∧
    base + 16 * limit ≤ base + 8 * capacity ∧ base + 16 * limit < 2^32 := by
  omega

theorem wasmOffset (base capacity start n pos lane : Nat)
    (arena : base + capacity ≤ 536870912)
    (valid : start + n ≤ capacity) (left : base + start ≤ pos)
    (full : pos + 16 ≤ base + start + n) (active : lane < 16) :
    pos + 16 < 2^32 ∧ start ≤ pos - base + lane ∧ pos - base + lane < start + n := by
  omega

end WordFields
