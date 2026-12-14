import Init

/- The parser stores a reference per numeric cell before publishing the
   columns as native lists. Assume a complete rectangle of parsed words. -/
namespace NumericTable

def slot (row column : Nat) := 256 * column + row

theorem fits (r c : Nat) (hr : r < 256) (hc : c < 64) :
    slot r c < 16384 ∧ 8 * slot r c + 7 < 131072 := by
  unfold slot
  omega

theorem distinct (r c s d : Nat) (hr : r < 256) (hs : s < 256)
    (same : slot r c = slot s d) : r = s ∧ c = d := by
  unfold slot at same
  omega

theorem previous (r c : Nat) (h : 0 < r) :
    8 * slot r c - 8 = 8 * slot (r - 1) c ∧ slot (r - 1) c < slot r c := by
  unfold slot
  omega

def column (memory : Nat → Int) (n c : Nat) :=
  List.ofFn (fun i : Fin n => memory (slot i.val c))

theorem exported (memory : Nat → Int) (n c r : Nat) (h : r < n) :
    (column memory n c)[r]'(by simpa [column] using h) = memory (slot r c) := by
  simp [column]

theorem repeated (memory : Nat → Int) (n c r : Nat) (h : r+1 < n)
    (copy : memory (slot (r+1) c) = memory (slot r c)) :
    (column memory n c)[r+1]'(by simpa [column] using h) =
    (column memory n c)[r]'(by simp [column]; omega) := by
  simp [column, copy]

end NumericTable
