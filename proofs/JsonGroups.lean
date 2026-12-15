import Init

namespace JsonGroups

/- Assign a rank to each distinct scalar in its decoded order. A row's
   second component is its input position. Retaining it distinguishes ties. -/
abbrev Row := Nat × Nat
abbrev Rows := List Row
def same (k : Nat) (r : Row) := decide (r.1 = k)
def before (a b : Row) := decide (a.1 ≤ b.1)
def Ordered (xs : Rows) := xs.Pairwise (fun a b => before a b = true)

theorem merge_order (a b : Rows) (ha : Ordered a) (hb : Ordered b) :
    Ordered (a.merge b before) := by
  apply List.pairwise_merge _ _ _ _ ha hb
  · intro x y z p q
    simp [before] at *
    omega
  · intro x y
    simp [before]
    omega

theorem merge_perm (a b : Rows) : (a.merge b before).Perm (a ++ b) :=
  List.merge_perm_append before

theorem merge_stable (k : Nat) (a b : Rows) (ha : Ordered a) :
    (a.merge b before).filter (same k) =
      a.filter (same k) ++ b.filter (same k) := by
  induction a, b using List.merge.induct before with
  | case1 ys => simp
  | case2 xs _ => simp
  | case3 x xs y ys take ih =>
    rw [List.cons_merge_cons_pos _ _ _ take]
    have tail := ih (List.pairwise_cons.mp ha).2
    simp only [List.filter_cons, tail]
    split <;> rfl
  | case4 x xs y ys skip ih =>
    rw [List.cons_merge_cons_neg _ _ _ skip]
    by_cases hit : same k y = true
    · have empty : (x :: xs).filter (same k) = [] := by
        apply List.filter_eq_nil_iff.mpr
        intro z mem
        have le : x.1 ≤ z.1 := by
          rcases List.mem_cons.mp mem with eq|rest
          · exact eq.symm ▸ Nat.le_refl _
          · exact of_decide_eq_true ((List.pairwise_cons.mp ha).1 z rest)
        simp [same, before] at skip hit ⊢
        omega
      rw [List.filter_cons_of_pos hit, ih ha, List.filter_cons_of_pos hit, empty]
      rfl
    · rw [List.filter_cons_of_neg hit, ih ha, List.filter_cons_of_neg hit]

/- A maximal equal run of a stable sorted result is exactly the original
   subsequence for that key. This also supplies the count and first row. -/
theorem run (k : Nat) (input pre block post : Rows)
    (stable : (pre ++ block ++ post).filter (same k) = input.filter (same k))
    (lower : ∀ r ∈ pre, r.1 < k) (equal : ∀ r ∈ block, r.1 = k)
    (upper : ∀ r ∈ post, k < r.1) :
    block = input.filter (same k) := by
  have l : pre.filter (same k) = [] := List.filter_eq_nil_iff.mpr (by
    intro r mem
    simp [same, Nat.ne_of_lt (lower r mem)])
  have h : post.filter (same k) = [] := List.filter_eq_nil_iff.mpr (by
    intro r mem
    simp [same, Nat.ne_of_gt (upper r mem)])
  have all : block.filter (same k) = block :=
    List.filter_eq_self.mpr (by intro r mem; simp [same, equal r mem])
  simpa only [List.filter_append, l, h, all, List.nil_append, List.append_nil] using stable

/- A cursor starts at the length of earlier buckets and advances once
   per prior occurrence. Its write stays inside its own bucket. -/
theorem scatter (k base : Nat) (seen rest : Rows) (r : Row) (h : r.1 = k)
    (rows : Nat) (space : base + ((seen ++ r :: rest).filter (same k)).length ≤ rows) :
    let slot := base + (seen.filter (same k)).length
    let bucket := (seen ++ r :: rest).filter (same k)
    slot < base + bucket.length ∧ slot < rows ∧ bucket[slot-base]? = some r := by
  have hit : same k r = true := by simp [same, h]
  simp only [List.filter_append, List.filter_cons_of_pos hit, List.length_append,
    List.length_cons] at *
  refine ⟨by omega, by omega, ?_⟩
  rw [Nat.add_sub_cancel_left, List.getElem?_append_right (by omega)]
  simp

theorem range_guard (lo hi x : Int) (ordered : lo ≤ x ∧ x ≤ hi)
    (limit : hi ≤ 9223372036854775807)
    (guard : lo > 9223372036854710272 ∨ hi ≤ lo + 65535) :
    0 ≤ x - lo ∧ x - lo ≤ hi - lo ∧ hi - lo < 65536 := by omega

/- For two rows, each pair contains the ranks of the two scalar values
   in one column. A stable pass changes their relative order precisely
   when the column distinguishes them. The old order breaks a full tie. -/
abbrev Columns := List (Nat × Nat)

def step (earlier : Bool) (column : Nat × Nat) : Bool :=
  if column.1 = column.2 then earlier else decide (column.1 < column.2)

def first (earlier : Bool) : Columns → Bool
  | [] => earlier
  | c :: cs => if c.1 = c.2 then first earlier cs else decide (c.1 < c.2)

theorem lastFirst (cols : Columns) (earlier : Bool) :
    cols.reverse.foldl step earlier = first earlier cols := by
  induction cols with
  | nil => rfl
  | cons c cs ih =>
    rw [List.reverse_cons, List.foldl_append, ih]
    rfl

theorem tied (cols : Columns) (all : ∀ c ∈ cols, c.1 = c.2) (earlier : Bool) :
    first earlier cols = earlier := by
  induction cols with
  | nil => rfl
  | cons c cs ih =>
    have head := all c (by simp)
    simp [first, head, ih (fun x hx => all x (by simp [hx]))]

theorem unequal (pre suffix : Columns) (head : Nat × Nat)
    (equal : ∀ c ∈ pre, c.1 = c.2) (ne : head.1 ≠ head.2) (earlier : Bool) :
    first earlier (pre ++ head :: suffix) = decide (head.1 < head.2) := by
  induction pre with
  | nil => simp [first, ne]
  | cons c cs ih =>
    have h := equal c (by simp)
    simp [first, h, ih (fun x hx => equal x (by simp [hx]))]

/- The scanner reserves one more span than the number of columns in
   each row. The same bound protects both halves of the permutation. -/
theorem capacity (rows fields : Nat) (pos : 1 ≤ fields) (limit : fields ≤ 15)
    (fits : rows * (fields + 1) ≤ 524304) :
    2*rows ≤ 524304 ∧ rows*fields ≤ 491535 := by
  have lo := Nat.mul_le_mul_left rows pos
  have hi := Nat.mul_le_mul_left rows limit
  simp only [Nat.mul_add, Nat.mul_one] at fits lo
  omega

theorem cell (row column rows fields : Nat)
    (r : row < rows) (c : column < fields)
    (limit : fields ≤ 15) (fits : rows * (fields + 1) ≤ 524304) :
    let i := row*fields + column
    let record := 2 * (row*(fields+1)+fields)
    i < 491535 ∧ 491536 + 8*i + 8 ≤ 16777217 ∧
    2*(i + row) + 1 < record ∧ record + 1 < 1048608 := by
  have bound := (capacity rows fields (by omega) limit fits).2
  have key := Nat.mul_le_mul_right fields r
  have whole := Nat.mul_le_mul_right (fields+1) r
  simp only [Nat.succ_mul, Nat.mul_add, Nat.mul_one] at key whole fits ⊢
  omega

end JsonGroups
