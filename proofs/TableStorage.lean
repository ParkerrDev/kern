import Std

namespace Kern.TableStorage

def signed (x : Int) : Prop := -(2^63) ≤ x ∧ x < 2^63

def zig (x : Int) : Nat :=
  (if x < 0 then -2*x-1 else 2*x).toNat

def unzig (n : Nat) : Int :=
  if n % 2 = 0 then ↑(n / 2) else -↑(n / 2)-1

theorem unzig_zig (x : Int) : unzig (zig x) = x := by
  unfold unzig zig
  split <;> split <;> omega

theorem zig_unzig (n : Nat) : zig (unzig n) = n := by
  unfold unzig zig
  split <;> split <;> omega

theorem range (x : Int) : zig x < 2^64 ↔ signed x := by
  unfold zig signed
  split <;> omega

theorem signed_unzig (n : Nat) : signed (unzig n) ↔ n < 2^64 := by
  rw [← range, zig_unzig]

/- In these two expressions XOR only ever sees an all-zero or all-one
   mask. Fail for any other mask so that the range proof is explicit. -/
def xorMask (x mask : Int) : Option Int :=
  if mask = 0 then some x else if mask = -1 then some (~~~x) else none

theorem complement (x : Int) : ~~~x = -x-1 := by
  cases x with
  | ofNat n => change Int.negSucc n = -(n : Int)-1; omega
  | negSucc n => change (n : Int) = _; omega

theorem signed_shift (x : Int) (h : signed x) :
    xorMask (x <<< 1) (x >>> 63) = some ↑(zig x) := by
  rw [Int.shiftLeft_eq, Int.shiftRight_eq_div_pow]
  unfold signed at h
  unfold xorMask zig
  rw [complement]
  split
  · congr 1; split <;> omega
  · split
    · congr 1; split <;> omega
    · omega

theorem unsigned_shift (n : Nat) :
    xorMask ↑(n >>> 1) (-↑(n &&& 1)) = some (unzig n) := by
  have mask : n &&& 1 = n % 2 := Nat.and_two_pow_sub_one_eq_mod n 1
  rw [Nat.shiftRight_eq_div_pow, mask]
  unfold xorMask unzig
  rw [complement]
  split
  · congr 1; split <;> omega
  · split
    · congr 1; split <;> omega
    · omega

def put (n : Nat) : List Nat :=
  if n < 128 then [n] else (128 + n % 128) :: put (n / 128)
termination_by n
decreasing_by omega

theorem bytes (n : Nat) : ∀ b ∈ put n, b < 256 := by
  induction n using Nat.strongRecOn with
  | ind n ih =>
    rw [put]
    split
    · simp
      omega
    · intro b hb
      simp only [List.mem_cons] at hb
      rcases hb with rfl | h
      · omega
      · exact ih (n/128) (by omega) b h

theorem length_iff (k n : Nat) :
    (put n).length ≤ k + 1 ↔ n < 128^(k + 1) := by
  induction k generalizing n with
  | zero =>
    rw [put]
    split
    · simp_all
    · have hn : put (n / 128) ≠ [] := by rw [put]; split <;> simp
      simp_all
  | succ k ih =>
    rw [put]
    split
    · have hk : 0 < 128^(k+1) := Nat.pow_pos (by decide)
      rw [Nat.pow_succ]
      simp only [List.length_singleton]
      omega
    · rw [List.length_cons, Nat.succ_le_succ_iff, ih, Nat.pow_succ 128 (k+1)]
      omega

/- A continuation needs a nonzero high part. That condition rejects the
   zero terminal byte on any multi-byte spelling. -/
def get : Nat → List Nat → Option (Nat × List Nat)
  | 0, _ => none
  | _ + 1, [] => none
  | k + 1, b :: tail =>
    if b < 128 then some (b, tail)
    else if b < 256 then
      match get k tail with
      | some (q, rest) =>
        if q = 0 then none else some (b - 128 + 128*q, rest)
      | none => none
    else none

theorem read_back (k n : Nat) (rest : List Nat) (h : (put n).length ≤ k) :
    get k (put n ++ rest) = some (n, rest) := by
  induction k generalizing n with
  | zero => rw [put] at h; split at h <;> simp at h
  | succ k ih =>
    rw [put] at h ⊢
    split
    · rename_i hn
      simp [get, hn]
    · rename_i hn
      rw [ite_eq_right hn, List.length_cons, Nat.succ_le_succ_iff] at h
      have low : ¬ 128 + n % 128 < 128 := by omega
      have high : 128 + n % 128 < 256 := by omega
      have nz : n / 128 ≠ 0 := by omega
      simp [get, low, high, ih (n/128) h, nz]
      omega

theorem canonical (k n : Nat) (input rest : List Nat)
    (h : get k input = some (n, rest)) :
    input = put n ++ rest := by
  induction k generalizing n input with
  | zero => simp [get] at h
  | succ k ih =>
    cases input with
    | nil => simp [get] at h
    | cons b tail =>
      rw [get] at h
      split at h
      · rename_i hb
        cases h
        simp [put, hb]
      · rename_i hb
        split at h
        · rename_i hu
          cases hq : get k tail with
          | none => simp [hq] at h
          | some pair =>
            obtain ⟨q, suffix⟩ := pair
            simp only [hq] at h
            split at h
            · contradiction
            · rename_i hn
              cases h
              rw [put, ite_eq_right (by omega), List.cons_append]
              have mod : 128 + (b - 128 + 128*q) % 128 = b := by omega
              have div : (b - 128 + 128*q) / 128 = q := by omega
              rw [mod, div, ih q tail hq]
        · contradiction

def unsigned (input : List Nat) : Option (Nat × List Nat) := do
  let (n, rest) ← get 10 input
  if n < 2^64 then some (n, rest) else none

theorem length64 (n : Nat) (h : n < 2^64) : (put n).length ≤ 10 := by
  apply (length_iff 9 n).mpr
  omega

theorem last_group (k n : Nat) (h : (put n).length = k + 1) :
    (put n).drop k = [n / 128^k] := by
  induction k generalizing n with
  | zero =>
    rw [put] at h ⊢
    split
    · simp
    · rename_i hn
      have hq : put (n / 128) ≠ [] := by rw [put]; split <;> simp
      simp [hn, hq] at h
  | succ k ih =>
    rw [put] at h ⊢
    split
    · rename_i hn
      simp [hn] at h
    · rename_i hn
      simp only [ite_eq_right hn, List.length_cons, Nat.succ.injEq] at h
      rw [List.drop_succ_cons, ih _ h, Nat.div_div_eq_div_mul, Nat.pow_succ']

theorem tenth (n : Nat) (h : (put n).length = 10) :
    n < 2^64 ↔ (put n).drop 9 = [1] := by
  rw [last_group 9 n h, List.cons.injEq]
  have hlarge := mt (length_iff 8 n).mpr (by omega)
  simp only [and_true]
  omega

theorem exact (input rest : List Nat) (n : Nat) :
    unsigned input = some (n, rest) ↔ n < 2^64 ∧ input = put n ++ rest := by
  constructor
  · intro h
    cases hg : get 10 input with
    | none => simp [unsigned, hg] at h
    | some x =>
      obtain ⟨m, suffix⟩ := x
      simp [unsigned, hg] at h
      obtain ⟨hm, rfl, rfl⟩ := h
      exact ⟨hm, canonical 10 m input suffix hg⟩
  · rintro ⟨h, rfl⟩
    simp [unsigned, read_back 10 n rest (length64 n h), h]

def readSigned (input : List Nat) : Option (Int × List Nat) :=
  (unsigned input).map fun (n, rest) => (unzig n, rest)

theorem exact_signed (input rest : List Nat) (x : Int) :
    readSigned input = some (x, rest) ↔ signed x ∧ input = put (zig x) ++ rest := by
  constructor
  · intro h
    cases hu : unsigned input with
    | none => simp [readSigned, hu] at h
    | some p =>
      obtain ⟨n, tail⟩ := p
      simp [readSigned, hu] at h
      obtain ⟨rfl, rfl⟩ := h
      rw [signed_unzig, zig_unzig]
      exact (exact input tail n).mp hu
  · rintro ⟨h, rfl⟩
    have hu := (exact (put (zig x) ++ rest) rest (zig x)).mpr ⟨(range x).mpr h, rfl⟩
    simp [readSigned, hu, unzig_zig]

theorem unique_prefix (x y : Int) (hx : signed x) (hy : signed y)
    (a b : List Nat) (h : put (zig x) ++ a = put (zig y) ++ b) :
    x = y ∧ a = b := by
  have h₁ := (exact_signed _ a x).mpr ⟨hx, h.symm⟩
  have h₂ := (exact_signed _ b y).mpr ⟨hy, rfl⟩
  rw [h₂] at h₁
  cases h₁
  exact ⟨rfl, rfl⟩

def readMany : Nat → List Nat → Option (List Int × List Nat)
  | 0, input => some ([], input)
  | count + 1, input => do
    let (x, rest) ← readSigned input
    let (xs, tail) ← readMany count rest
    return (x :: xs, tail)

theorem read_column (xs : List Int) (h : ∀ x ∈ xs, signed x) (tail : List Nat) :
    readMany xs.length (xs.flatMap (fun x => put (zig x)) ++ tail) = some (xs, tail) := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    simp only [List.forall_mem_cons] at h
    simp only [List.length_cons, List.flatMap_cons, List.append_assoc, readMany]
    have hx (rest : List Nat) : readSigned (put (zig x) ++ rest) = some (x, rest) :=
      (exact_signed _ _ x).mpr ⟨h.1, rfl⟩
    simp [hx, ih h.2]

/- The reader checks just the last point of a run before expanding it. -/
theorem run_bound (base step : Int) (i count : Nat)
    (start : signed base) (finish : signed (base + count * step))
    (hi : i ≤ count) : signed (base + i * step) := by
  unfold signed at *
  have hc : (i : Int) ≤ count := by omega
  have h₀ : (0 : Int) ≤ i := by omega
  by_cases hs : 0 ≤ step
  · have := Int.mul_le_mul_of_nonneg_right hc hs
    have := Int.mul_nonneg h₀ hs
    omega
  · have hn : step ≤ 0 := by omega
    have := Int.mul_le_mul_of_nonpos_right hc hn
    have := Int.mul_nonpos_of_nonneg_of_nonpos h₀ hn
    omega


/- The byte-at-a-time and packed paths agree when every high bit is clear. -/
theorem short_column (bs tail : List Nat) (h : ∀ b ∈ bs, b < 128) :
    readMany bs.length (bs ++ tail) = some (bs.map unzig, tail) := by
  induction bs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.forall_mem_cons] at h
    have first : readSigned (b :: (bs ++ tail)) = some (unzig b, bs ++ tail) := by
      apply (exact_signed _ _ _).mpr
      rw [signed_unzig, zig_unzig]
      exact ⟨by omega, by rw [put, ite_eq_left h.1]; rfl⟩
    simp [readMany, first, ih h.2]

theorem short_sum (bs : List Nat) (h : ∀ b ∈ bs, b < 128) :
    -64 * (bs.length : Int) ≤ (bs.map unzig).sum ∧
    (bs.map unzig).sum ≤ 63 * (bs.length : Int) := by
  induction bs with
  | nil => simp
  | cons b bs ih =>
    simp only [List.forall_mem_cons] at h
    have := ih h.2
    have step : -64 ≤ unzig b ∧ unzig b ≤ 63 := by
      unfold unzig
      split <;> omega
    simp only [List.map_cons, List.sum_cons, List.length_cons, Int.natCast_add, Int.natCast_one]
    omega

theorem short_prefix (base : Int) (bs : List Nat) (count : Nat)
    (h : ∀ b ∈ bs, b < 128) (len : bs.length ≤ count)
    (lo : -(2^63) + 64 * (count : Int) ≤ base)
    (hi : base ≤ 2^63 - 1 - 63 * (count : Int)) :
    signed (base + (bs.map unzig).sum) := by
  have := short_sum bs h
  unfold signed
  omega

/- Count expanded literals in bytes, without the repeated-value shorthand. -/
def digits (n : Nat) : Nat :=
  if n < 10 then 1 else 1 + digits (n / 10)
termination_by n
decreasing_by omega

theorem digit_bound (n k : Nat) (h : n < 10^(k+1)) : digits n ≤ k+1 := by
  induction k generalizing n with
  | zero => rw [digits, ite_eq_left (by omega)]; omega
  | succ k ih =>
    rw [digits]
    split
    · omega
    · rw [Nat.pow_succ] at h
      have := ih (n/10) (by omega)
      omega

def utf8 (n : Nat) : Nat :=
  if n < 128 then 1 else if n < 2048 then 2 else if n < 65536 then 3 else 4

def escaped (n : Nat) : Nat :=
  if n ∈ [8, 9, 10, 12, 13, 34, 92] then 2 else if n < 32 then 6 else utf8 n

theorem text_bound (xs : List Nat) :
    xs.length ≤ (xs.map utf8).sum ∧ (xs.map utf8).sum ≤ 4 * xs.length ∧
    (xs.map escaped).sum ≤ 6 * xs.length := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have width : 1 ≤ utf8 x ∧ utf8 x ≤ 4 := by
      unfold utf8
      repeat' split <;> try omega
    have escape : escaped x ≤ 6 := by
      unfold escaped
      repeat' split <;> try omega
    simp only [List.map_cons, List.sum_cons, List.length_cons]
    omega

inductive Cell where
  | null
  | integer (x : Int) (h : signed x)
  | text (xs : List Nat) (quoted : Bool)

def literal : Cell → Nat
  | .null => 1
  | .integer x _ => digits x.natAbs + (if x < 0 then 1 else 0)
  | .text xs quoted => if quoted then 2 + (xs.map escaped).sum else (xs.map utf8).sum

def units (wire : Bool) : Cell → Nat
  | .text xs _ => if wire then (xs.map utf8).sum else xs.length
  | _ => 0

theorem cell_bound (c : Cell) (wire : Bool) :
    1 + literal c ≤ 21 + 6 * units wire c := by
  cases c with
  | null => simp [literal, units]
  | integer x h =>
    unfold signed at h
    have := digit_bound x.natAbs 18 (by omega)
    simp only [literal, units]
    split <;> omega
  | text xs quoted =>
    have := text_bound xs
    simp only [literal, units]
    repeat' split <;> try omega

theorem expansion_bound (cells : List Cell) (wire : Bool) :
    (cells.map (fun c => 1 + literal c)).sum ≤
      21 * cells.length + 6 * (cells.map (units wire)).sum := by
  induction cells with
  | nil => simp
  | cons c cells ih =>
    have := cell_bound c wire
    simp only [List.map_cons, List.sum_cons, List.length_cons]
    omega

theorem fits (header limit : Nat) (cells : List Cell) (wire : Bool)
    (h : header + 21 * cells.length + 6 * (cells.map (units wire)).sum ≤ limit) :
    header + (cells.map (fun c => 1 + literal c)).sum ≤ limit := by
  have := expansion_bound cells wire
  omega

end Kern.TableStorage
