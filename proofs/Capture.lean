import Init

namespace Capture

/-- Each child stream is a list of successful reads in issue order.
    The parent visits the streams in index order. -/
def collect : Nat → List (List UInt8) → Option (List UInt8)
  | _, [] => some []
  | room, chunk :: rest =>
    if chunk.length ≤ room then
      (collect (room - chunk.length) rest).map (chunk ++ ·)
    else none

theorem bounded (room : Nat) (chunks : List (List UInt8)) :
    collect room chunks =
      if chunks.flatten.length ≤ room then some chunks.flatten else none := by
  induction chunks generalizing room with
  | nil => simp [collect]
  | cons chunk rest ih =>
    simp only [collect, List.flatten_cons, List.length_append, ih]
    split <;> split <;> first | contradiction | omega | simp_all [Option.map] <;> omega

theorem ordered (room : Nat) (streams : List (List (List UInt8)))
    (fits : streams.flatten.flatten.length ≤ room) :
    collect room streams.flatten = some (streams.map List.flatten).flatten := by
  rw [bounded, ite_eq_left fits, List.flatten_flatten]

theorem exact (chunks : List (List UInt8)) :
    collect chunks.flatten.length chunks = some chunks.flatten := by
  rw [bounded, ite_eq_left (Nat.le_refl _)]

theorem overflow (room : Nat) (chunks : List (List UInt8))
    (tooLong : room < chunks.flatten.length) : collect room chunks = none := by
  rw [bounded, ite_eq_right (by omega)]

theorem progress (size used count : Nat) (valid : used ≤ size)
    (fits : count ≤ size - used) :
    used + count ≤ size ∧ size - used - count = size - (used + count) := by
  omega

/-- The worker advances at least one root, then follows its estimate
    until it reaches either the threshold or the last permitted root.
    The estimate can be arbitrarily inaccurate. -/
def cut (start stop width : Nat) (estimate : Nat → Nat) : Nat → Nat
  | 0 => start
  | i+1 => if i+1 = width then stop else
      min (stop - (width - (i+1))) (max (cut start stop width estimate i + 1) (estimate (i+1)))

variable (start stop width : Nat) (estimate : Nat → Nat)

theorem first : cut start stop width estimate 0 = start := by rfl

theorem last (positive : 0 < width) : cut start stop width estimate width = stop := by
  cases width with
  | zero => omega
  | succ w => simp [cut]

theorem spare (enough : start + width ≤ stop) (i : Nat) (hi : i ≤ width) :
    cut start stop width estimate i + (width - i) ≤ stop := by
  cases i <;> rw [cut]
  · omega
  · split <;> omega

theorem advance (enough : start + width ≤ stop) (i : Nat) (hi : i < width) :
    cut start stop width estimate i < cut start stop width estimate (i+1) := by
  have room := spare start stop width estimate enough i (by omega)
  rw [cut]
  split <;> omega

theorem coverage (i id : Nat) (lo : start ≤ id) (hi : id < cut start stop width estimate i) :
    ∃ j, j < i ∧ cut start stop width estimate j ≤ id ∧ id < cut start stop width estimate (j+1) := by
  induction i with
  | zero =>
    rw [first] at hi
    omega
  | succ i ih =>
    by_cases h : id < cut start stop width estimate i
    · obtain ⟨j, less, l, r⟩ := ih h
      exact ⟨j, by omega, l, r⟩
    · exact ⟨i, by omega, by omega, hi⟩

theorem disjoint (enough : start + width ≤ stop) (i j id : Nat) (earlier : i < j)
    (inside : j < width) (left : id < cut start stop width estimate (i+1)) :
    id < cut start stop width estimate j := by
  induction j with
  | zero => omega
  | succ j ih =>
    by_cases h : i < j
    · exact Nat.lt_trans (ih h (by omega)) (advance start stop width estimate enough j (by omega))
    · have eq : j = i := by omega
      rw [eq]
      exact left

def rebase (base delta id : Nat) := if id < base then id else id + delta

theorem prior (base delta parent child : Nat) (before : parent < child) :
    rebase base delta parent < rebase base delta child := by
  unfold rebase
  split <;> split <;> omega

theorem fresh (base delta id : Nat) (localId : base ≤ id) :
    base + delta ≤ rebase base delta id := by
  unfold rebase
  split <;> omega

end Capture
