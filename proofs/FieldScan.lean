import Init

namespace FieldScan

/- Model the comparison mask by its matching offsets in ascending order.
   A scalar step examines one byte. Either vector path can discard a whole
   block after consuming that block's matches. All offsets are absolute. -/
def hits (key : UInt8) (atPos : Nat) : List UInt8 → List Nat
  | [] => []
  | x :: xs =>
    if x = key then atPos :: hits key (atPos+1) xs else hits key (atPos+1) xs

def search (key : UInt8) (atPos skip : Nat) : List UInt8 → Nat
  | [] => atPos
  | x :: xs =>
    if x = key then
      if skip = 0 then atPos else search key (atPos+1) (skip-1) xs
    else search key (atPos+1) skip xs

theorem scalar (key : UInt8) (xs : List UInt8) (pos k : Nat) :
    search key pos k xs = ((hits key pos xs)[k]?).getD (pos+xs.length) := by
  induction xs generalizing pos k with
  | nil => simp [search, hits]
  | cons x xs ih =>
    have h : pos + (xs.length + 1) = pos + 1 + xs.length := by omega
    by_cases eq : x = key
    · cases k <;> simp [search, hits, eq, ih, h]
    · simp [search, hits, eq, ih, h]

/- The two eight-byte comparisons overlap. Move the high byte of the
   comparison mask down by 16-n positions. The repeated bits now name
   the same input offsets, so OR keeps each hit exactly once. -/
theorem overlap (n front back : Nat) (hit : Nat → Bool) (width : 8 ≤ n ∧ n < 16)
    (first : ∀ i, front.testBit i = (decide (i < 8) && hit i))
    (last : ∀ i, back.testBit i = (decide (i < 8) && hit (n-8+i))) (i : Nat) :
    (front ||| (((back <<< 8) <<< n) >>> 16)).testBit i = (decide (i < n) && hit i) := by
  simp only [Nat.testBit_or, Nat.testBit_shiftRight, Nat.testBit_shiftLeft, first, last]
  by_cases h : i < n
  · by_cases k : 16+i-n ≥ 8
    · have same : n-8+(16+i-n-8) = i := by omega
      simp [same, h, k, show 16+i ≥ n by omega, show 16+i-n-8 < 8 by omega]
    · simp [k, h, show i < 8 by omega]
  · simp [h, show ¬ i < 8 by omega, show ¬ 16+i-n-8 < 8 by omega]

theorem overlapWidth (n back : Nat) (width : n < 16) (byte : back < 256) :
    ((back <<< 8) <<< n) < 2^32 := by
  rw [Nat.shiftLeft_eq, Nat.shiftLeft_eq]
  have bound := Nat.pow_le_pow_right (show 0 < 2 by decide) (show n ≤ 15 by omega)
  exact Nat.lt_of_le_of_lt (Nat.mul_le_mul (show back*2^8 ≤ 255*256 by omega) bound) (by decide)

theorem split (key : UInt8) (xs ys : List UInt8) (pos : Nat) :
    hits key pos (xs ++ ys) =
    hits key pos xs ++ hits key (pos + xs.length) ys := by
  induction xs generalizing pos with
  | nil => simp [hits]
  | cons x xs ih =>
    have h : pos + (xs.length + 1) = pos + 1 + xs.length := by omega
    by_cases eq : x = key <;> simp [hits, eq, ih, h]

theorem discard (key : UInt8) (xs ys : List UInt8) (pos k : Nat)
    (enough : (hits key pos xs).length ≤ k) :
    search key pos k (xs ++ ys) =
    search key (pos+xs.length) (k-(hits key pos xs).length) ys := by
  rw [scalar, split, List.getElem?_append_right enough, scalar, List.length_append, Nat.add_assoc]

theorem found (key : UInt8) (xs ys : List UInt8) (pos k : Nat)
    (inside : k < (hits key pos xs).length) :
    search key pos k (xs ++ ys) = search key pos k xs := by
  rw [scalar, split, List.getElem?_append_left inside, scalar, List.getElem?_eq_getElem inside]
  rfl

theorem limit (key : UInt8) (xs : List UInt8) (pos : Nat) :
    (hits key pos xs).length ≤ xs.length := by
  induction xs generalizing pos with
  | nil => simp [hits]
  | cons x xs ih =>
    have := ih (pos+1)
    by_cases eq : x = key <;> simp [hits, eq] <;> omega

/- The group counter collects eight bytes per lane. Model the transpose
   as a permutation. Summing lane counts must preserve the number to
   subtract from skip, even when all 128 bytes match. -/
theorem tally (key : UInt8) (xs : List UInt8) (pos : Nat) :
    (hits key pos xs).length = xs.count key := by
  induction xs generalizing pos with
  | nil => simp [hits]
  | cons x xs ih =>
    by_cases eq : x = key <;> simp [hits, eq, ih]

theorem lanes (key : UInt8) (rows : List (List UInt8)) :
    (rows.map fun lane => lane.count key).sum = rows.flatten.count key := by
  induction rows with
  | nil => simp
  | cons x xs ih => simp [ih]

theorem group (key : UInt8) (xs ys : List UInt8) (pos k : Nat)
    (rows : List (List UInt8)) (transpose : rows.flatten.Perm xs)
    (width : xs.length = 128) (small : ∀ lane ∈ rows, lane.length = 8)
    (n : Nat) (total : n = (rows.map fun lane => lane.count key).sum) :
    (∀ lane ∈ rows, lane.count key ≤ 8) ∧ n ≤ 128 ∧
    search key pos k (xs ++ ys) =
      if k < n then search key pos k xs else search key (pos+128) (k-n) ys := by
  have count : n = (hits key pos xs).length := by
    rw [total, lanes, tally, transpose.count_eq]
  refine ⟨?_, ?_, ?_⟩
  · intro lane hl
    rw [← tally key lane 0, ← small lane hl]
    exact limit key lane 0
  · rw [count, ← width]
    exact limit key xs pos
  · rw [count, ← width]
    split
    · exact found key xs ys pos k (by assumption)
    · exact discard key xs ys pos k (by omega)

/- The Arm path combines four equality vectors modulo 256. Each
   comparison contributes 255 or 0. Negating each lane recovers its
   exact count before the horizontal sum. -/
def flag (key x : UInt8) : BitVec 8 := if x = key then 255 else 0

theorem armLane (key a b c d : UInt8) :
    (-(flag key a + flag key b + (flag key c + flag key d))).toNat =
      [a,b,c,d].count key := by
  by_cases ha : a = key <;> by_cases hb : b = key <;>
    by_cases hc : c = key <;> by_cases hd : d = key <;>
    simp [flag, ha, hb, hc, hd]

theorem armPair (key a b : UInt8) :
    (BitVec.extractLsb' 4 8 (flag key b ++ flag key a) &&& 17#8).toNat =
      (if a = key then 1 else 0) + (if b = key then 16 else 0) := by
  by_cases ha : a = key <;> by_cases hb : b = key <;>
    simp only [flag, ha, hb, ite_true, ite_false] <;> decide

def packed (key : UInt8) : List UInt8 → Nat
  | [] => 0
  | x :: xs => 16 * packed key xs + (if x = key then 1 else 0)

theorem fitsMask (key : UInt8) (xs : List UInt8) :
    packed key xs < 16^xs.length := by
  induction xs with
  | nil => simp [packed]
  | cons x xs ih =>
    rw [packed, List.length_cons, Nat.pow_succ]
    split <;> omega

def clear (m : Nat) := m &&& (m-1)

theorem clearNibble (m b : Nat) (bit : b ≤ 1) :
    clear (16*m+b) = 16*(if b = 0 then clear m else m) := by
  have div : clear (16*m+b) / 16 = m &&& ((16*m+b-1)/16) := by
    unfold clear
    rw [show 16 = 2^4 by decide, Nat.and_div_two_pow]
    congr 1
    omega
  have low : clear (16*m+b) % 16 = 0 := by
    unfold clear
    rw [show 16 = 2^4 by decide, Nat.and_mod_two_pow]
    by_cases h : b = 0
    · rw [show (2^4*m+b)%2^4 = 0 by omega, Nat.zero_and]
    · rw [show (2^4*m+b-1)%2^4 = 0 by omega, Nat.and_zero]
  split
  · rw [show (16*m+b-1)/16 = m-1 by omega] at div
    unfold clear at *
    omega
  · rw [show (16*m+b-1)/16 = m by omega, Nat.and_self] at div
    omega

def pop : Nat → Nat → Nat
  | 0, m => m
  | k+1, m => pop k (clear m)

theorem popGap (k m : Nat) : pop k (16*m) = 16*pop k m := by
  induction k generalizing m with
  | zero => rfl
  | succ k ih =>
    have h : clear (16*m) = 16*clear m := clearNibble m 0 (by decide)
    rw [pop, h, ih, pop]

/- The winning mask has exactly four zero bits per preceding byte,
   then a set bit. Dividing its trailing-zero count by four therefore
   returns the scalar offset. -/
theorem armRank (key : UInt8) (xs : List UInt8) (k : Nat) (inside : k < xs.count key) :
    ∃ high, pop k (packed key xs) = (16*high+1)*16^(search key 0 k xs) := by
  induction xs generalizing k with
  | nil => simp at inside
  | cons x xs ih =>
    have offset (j : Nat) : search key 1 j xs = search key 0 j xs + 1 := by
      have aux (pos : Nat) (ys : List UInt8) (n : Nat) :
          search key (pos+1) n ys = search key pos n ys + 1 := by
        induction ys generalizing pos n with
        | nil => rfl
        | cons y ys step =>
          by_cases eq : y = key <;> cases n <;> simp [search, eq, step]
      exact aux 0 xs j
    by_cases eq : x = key
    · subst x
      cases k with
      | zero => exact ⟨packed key xs, by simp [packed, search, pop]⟩
      | succ k =>
        obtain ⟨h, e⟩ := ih k (by simpa using inside)
        refine ⟨h, ?_⟩
        simp [packed, pop, clearNibble, popGap, search, offset, e, Nat.pow_succ]
        ac_rfl
    · obtain ⟨h, e⟩ := ih k (by simpa [eq] using inside)
      refine ⟨h, ?_⟩
      simp [packed, eq, popGap, search, offset, e, Nat.pow_succ]
      ac_rfl

theorem armGroup (key : UInt8) (xs ys : List UInt8) (pos k : Nat)
    (rows : List (List UInt8)) (transpose : rows.flatten.Perm xs)
    (width : xs.length = 64 ∨ xs.length = 16)
    (n : Nat) (total : n = (rows.map fun lane => lane.count key).sum % 256) :
    n = xs.count key ∧ search key pos k (xs ++ ys) =
      if k < n then search key pos k xs else search key (pos+xs.length) (k-n) ys := by
  have count : n = (hits key pos xs).length := by
    rw [total, lanes, transpose.count_eq, ← tally key xs pos, Nat.mod_eq_of_lt]
    have := limit key xs pos
    omega
  refine ⟨count.trans (tally key xs pos), ?_⟩
  rw [count]
  split
  · exact found key xs ys pos k (by assumption)
  · exact discard key xs ys pos k (by omega)

theorem miss (key : UInt8) (xs : List UInt8) (pos k : Nat) (many : xs.length ≤ k) :
    search key pos k xs = pos+xs.length := by
  rw [scalar, List.getElem?_eq_none (Nat.le_trans (limit key xs pos) many)]
  rfl

theorem bounds (pos n cap i lane : Nat) (base : pos ≤ cap) (ok : n ≤ cap-pos)
    (full : i + 16 ≤ n) (active : lane < 16) : pos+i+lane < pos+n ∧ pos+n ≤ cap := by
  omega

/- Column numbers in lfields are zero-based internally. When the test
   starts after 'prefix', that prefix contains exactly 'test' separators.
   An earlier addend's opening separator must be in the prefix. -/
theorem earlier (sep : UInt8) (pre rest : List UInt8) (row amount test : Nat)
    (count : (hits sep row pre).length = test) (before : 0 < amount ∧ amount < test) :
    search sep row (amount-1) (pre ++ rest) = search sep row (amount-1) pre ∧
    search sep row (amount-1) pre < row + pre.length := by
  have inside : amount-1 < (hits sep row pre).length := by omega
  refine ⟨found sep pre rest row _ inside, ?_⟩
  have bound : ∀ (xs : List UInt8) (p i : Nat), i < (hits sep p xs).length →
      search sep p i xs < p + xs.length := by
    intro xs
    induction xs with
    | nil => simp [hits]
    | cons x xs ih =>
      intro p i h
      have size : p + (x :: xs).length = (p+1) + xs.length := by
        rw [List.length_cons]
        omega
      rw [size]
      by_cases same : x = sep
      · cases i with
        | zero => simp [search, same]; omega
        | succ k =>
          simp [hits, same] at h
          simpa [search, same] using ih (p+1) k h
      · simp [hits, same] at h
        simpa [search, same] using ih (p+1) i h
  exact bound _ _ _ inside

/- To locate a later field, restart *at* the end of the first field.
   Include that delimiter in the remaining skip count. A missing
   delimiter still returns the end of the original row. -/
theorem later (sep : UInt8) (pre rest : List UInt8) (row first second : Nat)
    (count : (hits sep row pre).length = first) (ordered : first < second) :
    search sep row (second-1) (pre ++ rest) =
      search sep (row+pre.length) (second-first-1) rest := by
  rw [discard sep pre rest row (second-1) (by omega), count,
      show second-1-first = second-first-1 by omega]

/- Fetch in file order, including the equal-index case, then restore
   operand order before interpreting either value. None means missing. -/
def paired (fields : List α) (a b : Nat) : Option α × Option α :=
  let left := fields[min a b]?
  let right := if a = b then left else fields[max a b]?
  if a > b then (right, left) else (left, right)

theorem operands (fields : List α) (a b : Nat) :
    paired fields a b = (fields[a]?, fields[b]?) := by
  by_cases eq : a = b
  · subst b
    simp [paired]
  by_cases rev : a > b
  · simp [paired, eq, rev, Nat.min_eq_right (by omega : b ≤ a), Nat.max_eq_left (by omega : b ≤ a)]
  · simp [paired, eq, rev, Nat.min_eq_left (by omega : a ≤ b), Nat.max_eq_right (by omega : a ≤ b)]

/- After all arguments have been checked, keep the last output pair
   pending while reading the next one. It can change only when the
   next test names that same column. -/
abbrev Test := Nat × Int

def combine (pending : Test) : List Test → List Test
  | [] => [pending]
  | next :: rest =>
    if pending.1 = next.1 then combine (pending.1, max pending.2 next.2) rest
    else pending :: combine next rest

def required : List Test → Nat
  | [] => 0
  | (k,_) :: rest => max (k+1) (required rest)

/- Presence is checked before parsing. None denotes a malformed
   number. A false comparison ends evaluation before later errors. -/
def accepts (read : Nat → Option Int) : List Test → Option Bool
  | [] => some true
  | (k,v) :: rest =>
    match read k with
    | none => none
    | some x => if x > v then accepts read rest else some false

theorem requiredColumns (p : Test) (rest : List Test) :
    required (combine p rest) = required (p :: rest) := by
  induction rest generalizing p with
  | nil => rfl
  | cons q rest ih =>
    rcases p with ⟨i,a⟩
    rcases q with ⟨j,b⟩
    by_cases eq : i = j
    · subst j
      simp [combine, ih, required]
      omega
    · simp [combine, eq, required, ih]

theorem orderedTests (read : Nat → Option Int) (p : Test) (rest : List Test) :
    accepts read (combine p rest) = accepts read (p :: rest) := by
  induction rest generalizing p with
  | nil => rfl
  | cons q rest ih =>
    rcases p with ⟨i,a⟩
    rcases q with ⟨j,b⟩
    by_cases eq : i = j
    · subst j
      cases hx : read i with
      | none => simp [combine, ih, accepts, hx]
      | some x =>
        by_cases ha : x > a
        · by_cases hb : x > b
          · simp [combine, ih, accepts, hx, ha, hb, show x > max a b by omega]
          · simp [combine, ih, accepts, hx, ha, hb, show ¬ x > max a b by omega]
        · simp [combine, ih, accepts, hx, ha, show ¬ x > max a b by omega]
    · simp [combine, eq, accepts, ih]

theorem compactBound (p : Test) (rest : List Test) :
    1 ≤ (combine p rest).length ∧ (combine p rest).length ≤ rest.length + 1 := by
  induction rest generalizing p with
  | nil => simp [combine]
  | cons q rest ih =>
    rw [combine]
    split
    · have := ih (p.1, max p.2 q.2)
      simp only [List.length_cons]
      omega
    · have := ih q
      simp only [List.length_cons]
      omega
end FieldScan
