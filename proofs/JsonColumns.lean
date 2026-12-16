import Init

namespace JsonColumns

abbrev Bytes := List Nat

/- Work on decoded bytes. A CSV string begins with one quote. Inside
   it, the next quote either doubles the current one or closes the field. -/
def csv : Bytes → Bytes
  | [] => []
  | c :: cs => if c = 34 then 34 :: 34 :: csv cs else c :: csv cs

def readCsv : Bytes → Bytes × Bytes
  | [] => ([], [])
  | c :: cs =>
    if c = 34 then
      match cs with
      | 34 :: rest => let p := readCsv rest; (34 :: p.1, p.2)
      | _ => ([], cs)
    else
      let p := readCsv cs
      (c :: p.1, p.2)

theorem csv_round_trip (text tail : Bytes) (sep : Nat) (stop : sep = 44 ∨ sep = 10) :
    readCsv (csv text ++ 34 :: sep :: tail) = (text, sep :: tail) := by
  induction text with
  | nil => rcases stop with rfl | rfl <;> rfl
  | cons c rest ih =>
    by_cases h : c = 34
    · subst c
      rw [csv, ite_eq_left rfl, List.cons_append, List.cons_append, readCsv.eq_def]
      simp only [ih, ite_true]
    · rw [csv, ite_eq_right h, List.cons_append, readCsv.eq_def]
      simp [h, ih]

def tsv : Bytes → Bytes
  | [] => []
  | c :: cs =>
    if c = 9 then 92 :: 116 :: tsv cs
    else if c = 10 then 92 :: 110 :: tsv cs
    else if c = 13 then 92 :: 114 :: tsv cs
    else if c = 92 then 92 :: 92 :: tsv cs
    else c :: tsv cs

def unescape (c : Nat) :=
  if c = 116 then 9 else if c = 110 then 10 else if c = 114 then 13 else c

def readTsv : Bytes → Bytes × Bytes
  | [] => ([], [])
  | c :: cs =>
    if c = 9 ∨ c = 10 then ([], c :: cs)
    else if c = 92 then
      match cs with
      | [] => ([], [])
      | x :: rest => let p := readTsv rest; (unescape x :: p.1, p.2)
    else
      let p := readTsv cs
      (c :: p.1, p.2)

theorem tsv_round_trip (text tail : Bytes) (sep : Nat) (stop : sep = 9 ∨ sep = 10) :
    readTsv (tsv text ++ sep :: tail) = (text, sep :: tail) := by
  induction text with
  | nil => simp only [tsv, List.nil_append]; rw [readTsv.eq_def]; simp [stop]
  | cons c rest ih =>
    rw [tsv]
    repeat' split
    all_goals
      simp only [List.cons_append]
      rw [readTsv.eq_def]
      simp [*, unescape]

theorem csv_size (text : Bytes) : (csv text).length ≤ 2 * text.length := by
  induction text with
  | nil => simp [csv]
  | cons c rest ih =>
    rw [csv]
    split <;> simp only [List.length_cons] <;> omega

theorem tsv_size (text : Bytes) : (tsv text).length ≤ 2 * text.length := by
  induction text with
  | nil => simp [tsv]
  | cons c rest ih =>
    rw [tsv]
    (repeat' split) <;> simp only [List.length_cons] <;> omega

/- The two words for every selected column fit, even with a partial
   record ahead of the 32,768 shortest records in a 64 KiB read. -/
theorem span_bound (row col fields : Nat) (batch : row < 32769)
    (column : col < fields) (width : fields ≤ 16) :
    row * 2 * fields + 2 * col + 1 < 1048608 := by
  have := Nat.mul_le_mul_left (row * 2) width
  omega

end JsonColumns
