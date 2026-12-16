import Init

namespace SecureField

abbrev Bytes := List UInt8
def dots (count : Nat) : Bytes := (List.replicate count [226, 128, 162]).flatten

def mask (single : Bool) (scalars : Nat) : Bytes :=
  dots (if single then scalars else if scalars = 0 then 0 else 12)

theorem width (count : Nat) : (dots count).length = 3 * count := by
  induction count with
  | zero => rfl
  | succ n ih =>
    unfold dots at *
    rw [List.replicate_succ, List.flatten_cons, List.length_append, ih]
    simp
    omega

theorem single_width (n : Nat) : (mask true n).length = 3 * n := width n

theorem fixed (n m : Nat) (a : n ≠ 0) (b : m ≠ 0) :
    mask false n = mask false m ∧ (mask false n).length = 36 := by
  simp [mask, a, b, width]

theorem empty (single : Bool) : mask single 0 = [] := by
  cases single <;> rfl

/- Widths are the byte lengths of valid Unicode scalars. rank floors a
   byte position. offset finds the byte boundary for a bullet number. -/
def Valid (ws : List Nat) := ∀ w ∈ ws, 0 < w ∧ w ≤ 4

def rank : List Nat → Nat → Nat
  | [], _ => 0
  | w :: ws, p => if p < w then 0 else 1 + rank ws (p - w)

def offset : List Nat → Nat → Nat
  | [], _ => 0
  | _ :: _, 0 => 0
  | w :: ws, k + 1 => w + offset ws k

theorem rank_le (ws : List Nat) (p : Nat) : rank ws p ≤ ws.length := by
  induction ws generalizing p with
  | nil => simp [rank]
  | cons w ws ih =>
    rw [rank, List.length_cons]
    have := ih (p - w)
    split <;> omega

theorem offset_le (ws : List Nat) (k : Nat) : offset ws k ≤ ws.sum := by
  induction ws generalizing k with
  | nil => simp [offset]
  | cons w ws ih =>
    cases k with
    | zero => simp [offset]
    | succ j => simp [offset, ih j]

theorem rank_offset (ws : List Nat) (k : Nat) (ok : Valid ws) :
    rank ws (offset ws k) = min k ws.length := by
  induction ws generalizing k with
  | nil => simp [rank]
  | cons w ws ih =>
    have hw := (ok w (by simp)).1
    have rest : Valid ws := fun x hx => ok x (by simp [hx])
    cases k with
    | zero => simp [rank, offset, hw]
    | succ j =>
      have step : ¬ w + offset ws j < w := by omega
      simp [offset, rank, ih j rest, step]
      omega

theorem hit (ws : List Nat) (k inside : Nat) (ok : Valid ws)
    (bound : k ≤ ws.length) (part : inside < 3) :
    3 * rank ws (offset ws ((3 * k + inside) / 3)) = 3 * k := by
  rw [rank_offset _ _ ok]
  omega

theorem floor_le (ws : List Nat) (p : Nat) : offset ws (rank ws p) ≤ p := by
  induction ws generalizing p with
  | nil => simp [offset]
  | cons w ws ih =>
    rw [rank]
    split
    · simp [offset]
    · rw [Nat.add_comm, offset]
      have := ih (p - w)
      omega

/- Splice lengths are checked before moving a suffix. The trim loop
   then writes zero from the new end through the entire unused tail. -/
def store (cap : Nat) (text : Bytes) := text ++ List.replicate (cap - text.length) 0

theorem no_tail (cap : Nat) (text : Bytes) :
    (store cap text).drop text.length = List.replicate (cap - text.length) 0 := by
  simp [store]

theorem exact_capacity (cap : Nat) (text : Bytes) (fits : text.length ≤ cap) :
    (store cap text).length = cap := by
  simp [store]
  omega

theorem copies (cap n a b size : Nat) (ordered : a ≤ b) (endOk : b ≤ n)
    (old : n ≤ cap) (fits : a + size + (n - b) ≤ cap) :
    b + (n - b) ≤ cap ∧ a + size ≤ cap ∧
    a + size + (n - b) = n - (b - a) + size := by
  omega

def hiddenStart (n a b : Nat) (fresh : Bool) :=
  if a ≠ b ∨ fresh then 0 else n

theorem first_edit (n a b : Nat) : hiddenStart n a b true = 0 := by
  simp [hiddenStart]

theorem later_edit (n a b : Nat) :
    hiddenStart n a b false = (if a = b then n else 0) := by
  by_cases h : a = b <;> simp [hiddenStart, h]

end SecureField
