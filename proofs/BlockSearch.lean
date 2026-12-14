import Search

namespace BlockSearch
open Search

/- A position relative to the current origin. A miss points one byte
   beyond the slice. Only nonempty LF-free patterns enter the block path. -/
def first (p : Bytes) : Bytes → Nat
  | [] => 0
  | x :: xs =>
    if begins (normalize false p) (normalize false (x :: xs)) then 0
    else first p xs + 1

def earliest : List Bytes → Bytes → Nat
  | [], data => data.length
  | p :: ps, data => min (first p data) (earliest ps data)

theorem first_bound (p data : Bytes) : first p data ≤ data.length := by
  induction data with
  | nil => exact Nat.zero_le _
  | cons x xs ih =>
    rw [first, List.length_cons]
    split <;> omega

theorem first_present (p data : Bytes) (hit : first p data < data.length) :
    begins (normalize false p) (normalize false (data.drop (first p data))) = true := by
  induction data with
  | nil => exact False.elim (Nat.not_lt_zero _ hit)
  | cons x xs ih =>
    rw [first, List.length_cons] at hit
    rw [first]
    split at hit
    · rename_i here
      rw [ite_eq_left here, List.drop_zero]
      exact here
    · rename_i later
      rw [ite_eq_right later, List.drop_succ_cons]
      exact ih (Nat.lt_of_succ_lt_succ hit)

theorem first_minimal (p data : Bytes) (i : Nat)
    (hit : begins (normalize false p) (normalize false (data.drop i)) = true) :
    first p data ≤ i := by
  induction data generalizing i with
  | nil => exact Nat.zero_le _
  | cons x xs ih =>
    rw [first]
    cases i with
    | zero =>
      rw [List.drop_zero] at hit
      rw [ite_eq_left hit]
      exact Nat.zero_le _
    | succ i =>
      rw [List.drop_succ_cons] at hit
      split
      · exact Nat.zero_le _
      · exact Nat.succ_le_succ (ih i hit)

/- A cached index at or after the new origin is still the first match.
   This also proves that a cached miss stays a miss. -/
theorem reuse (p old rest : Bytes) (later : old.length ≤ first p (old ++ rest)) :
    first p (old ++ rest) = old.length + first p rest := by
  induction old with
  | nil => simp
  | cons x xs ih =>
    rw [List.cons_append, first, List.length_cons] at later ⊢
    split at later
    · omega
    · rename_i miss
      rw [ite_eq_right miss, ih (by omega)]
      omega

def refresh (p old rest : Bytes) :=
  let saved := first p (old ++ rest)
  if saved < old.length then first p rest else saved - old.length

theorem refresh_ok (p old rest : Bytes) : refresh p old rest = first p rest := by
  unfold refresh
  dsimp only
  split
  · rfl
  · rename_i later
    rw [reuse p old rest (Nat.le_of_not_gt later)]
    omega

theorem merge_reuse (ps : List Bytes) (old rest : Bytes)
    (later : old.length ≤ earliest ps (old ++ rest)) :
    earliest ps (old ++ rest) = old.length + earliest ps rest := by
  induction ps with
  | nil => exact List.length_append
  | cons p ps ih =>
    rw [earliest, Nat.le_min] at later
    rw [earliest, earliest, reuse p old rest later.1, ih later.2, Nat.add_min_add_left]

theorem prefix_lf (p row tail : Bytes) (clean : Clean p) :
    begins (normalize false p) (normalize false (row ++ lf :: tail)) =
      begins (normalize false p) (normalize false row) := by
  induction p generalizing row with
  | nil => rfl
  | cons c p ih =>
    have diff : c.toNat ≠ lf.toNat := by
      intro eq
      have same := BitVec.eq_of_toNat_eq eq
      exact clean (by rw [same]; exact .head _)
    have rest : Clean p := fun h => clean (.tail _ h)
    cases row with
    | nil => simp [normalize, begins, code, diff]
    | cons x xs =>
      rw [List.cons_append, normalize, normalize, normalize, begins, begins, ih xs rest]

/- The first hit lies before the next row exactly when the reference
   substring matcher accepts this payload. LF cannot join two partial hits. -/
theorem first_row (p row tail : Bytes) (clean : Clean p) (nonempty : p ≠ []) :
    first p (row ++ lf :: tail) < row.length + 1 ↔
      scan (normalize false p) (normalize false row) = true := by
  induction row with
  | nil =>
    have no : begins (normalize false p) [] = false := by
      cases p with
      | nil => contradiction
      | cons => rfl
    have step := prefix_lf p [] tail clean
    rw [List.nil_append] at step
    rw [List.nil_append, first, step]
    simp [normalize, scan, no]
  | cons x xs ih =>
    have step := prefix_lf p (x :: xs) tail clean
    rw [List.cons_append] at step
    rw [List.cons_append, first, step, List.length_cons]
    change _ ↔ scan (normalize false p) (code false x :: normalize false xs) = true
    rw [scan, orTrue, ← ih]
    by_cases hit : begins (normalize false p) (normalize false (x :: xs)) = true
    · rw [ite_eq_left hit]
      exact ⟨fun _ => .inl hit, fun _ => Nat.zero_lt_succ _⟩
    · rw [ite_eq_right hit]
      exact ⟨fun yes => .inr (Nat.lt_of_succ_lt_succ yes),
             fun yes => Nat.succ_lt_succ (yes.resolve_left hit)⟩

def valid (ps : List Bytes) := ∀ p, p ∈ ps → Clean p ∧ p ≠ []

theorem earliest_row (ps : List Bytes) (row tail : Bytes) (ok : valid ps) :
    earliest ps (row ++ lf :: tail) < row.length + 1 ↔
      accepts ⟨ps,false,false⟩ row = true := by
  induction ps with
  | nil =>
    simp [earliest, accepts, someHit]
  | cons p ps ih =>
    obtain ⟨clean, ne⟩ := ok p (.head _)
    have rest : valid ps := fun q h => ok q (.tail _ h)
    rw [earliest]
    change _ ↔ (scan (normalize false p) (normalize false row) ||
      accepts ⟨ps,false,false⟩ row) = true
    rw [orTrue, ← first_row p row tail clean ne, ← ih rest]
    constructor
    · intro hit
      cases Nat.lt_or_ge (first p (row ++ lf :: tail)) (row.length+1) with
      | inl yes => exact .inl yes
      | inr left =>
        exact .inr (Nat.lt_of_not_ge (fun right =>
          Nat.not_lt_of_ge (Nat.le_min.mpr ⟨left,right⟩) hit))
    · rintro (yes | yes)
      · exact Nat.lt_of_le_of_lt (Nat.min_le_left _ _) yes
      · exact Nat.lt_of_le_of_lt (Nat.min_le_right _ _) yes

def encode : List Bytes → Bytes
  | [] => []
  | row :: rows => row ++ lf :: encode rows

def terminated (b : Bytes) : Row := ⟨b,true⟩

theorem complete (rows : List Bytes) (clean : ∀ row, row ∈ rows → Clean row) :
    split [encode rows] = rows.map terminated := by
  apply (split_spec _ _).mpr
  simp only [flatten, List.append_nil]
  induction rows with
  | nil => exact .empty
  | cons row rows ih =>
    exact .next (clean row (.head _)) (ih fun r h => clean r (.tail _ h))

theorem delimiters (rows : List Bytes) (clean : ∀ row, row ∈ rows → Clean row) :
    (encode rows).count lf = rows.length := by
  induction rows with
  | nil => rfl
  | cons row rows ih =>
    rw [encode, List.count_append, List.count_eq_zero_of_not_mem (clean row (.head _)),
        List.count_cons_self, ih (fun r h => clean r (.tail _ h)), List.length_cons, Nat.zero_add]

theorem next_boundary (row tail : Bytes) (clean : Clean row) :
    (row ++ lf :: tail).idxOf lf = row.length := by
  induction row with
  | nil => rw [List.nil_append, List.idxOf_cons]; rfl
  | cons x xs ih =>
    have diff : (x == lf) ≠ true := fun h =>
      clean (by rw [eq_of_beq h]; exact .head _)
    rw [List.cons_append, List.idxOf_cons, ite_eq_right diff, ih (fun h => clean (.tail _ h))]
    rfl

theorem last_boundary (prior before : Bytes) (clean : Clean before) :
    (prior ++ lf :: before).reverse.idxOf lf = before.length := by
  rw [List.reverse_append, List.reverse_cons, List.append_assoc, List.singleton_append,
      next_boundary _ _ (fun h => clean (List.mem_reverse.mp h)), List.length_reverse]

/- A skipped run consumes a single cached minimum. After a hit, discard
   every occurrence in the same row and merge the remaining suffix. -/
def walk (ps : List Bytes) : List Bytes → Nat → Nat → List Line
  | [], _, _ => []
  | row :: rows, n, cursor =>
    if cursor < row.length + 1 then
      ⟨n,terminated row⟩ :: walk ps rows (n+1) (earliest ps (encode rows))
    else walk ps rows (n+1) (cursor - (row.length+1))

theorem walk_ok (ps rows : List Bytes) (n : Nat) (ok : valid ps) :
    walk ps rows n (earliest ps (encode rows)) =
      keep (matchLine ⟨ps,false,false⟩) (number n (rows.map terminated)) := by
  induction rows generalizing n with
  | nil => rfl
  | cons row rows ih =>
    rw [encode, walk, List.map_cons, number, keep]
    have condition := earliest_row ps row (encode rows) ok
    split
    · rename_i hit
      rw [ite_eq_left (show matchLine ⟨ps,false,false⟩ ⟨n,terminated row⟩ = true from condition.mp hit),
          ih (n+1)]
    · rename_i absent
      have miss : matchLine ⟨ps,false,false⟩ ⟨n,terminated row⟩ ≠ true :=
        fun yes => absent (condition.mpr yes)
      have bound : (row ++ [lf]).length ≤ earliest ps ((row ++ [lf]) ++ encode rows) := by
        simpa using Nat.le_of_not_gt absent
      have skipped := merge_reuse ps (row ++ [lf]) (encode rows) bound
      simp only [List.append_assoc, List.singleton_append, List.length_append, List.length_cons,
                 List.length_nil] at skipped
      rw [ite_eq_right miss, skipped, Nat.add_sub_cancel_left, ih (n+1)]

theorem selected_lines (ps rows : List Bytes) (ok : valid ps)
    (clean : ∀ row, row ∈ rows → Clean row) (name : Bytes) (file : Nat) :
    walk ps rows 1 (earliest ps (encode rows)) =
      hits ⟨ps,false,false⟩ ⟨file,⟨name,[encode rows]⟩⟩ := by
  rw [walk_ok ps rows 1 ok]
  unfold hits lines
  dsimp only
  rw [complete rows clean]

end BlockSearch
