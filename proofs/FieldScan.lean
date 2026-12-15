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

theorem miss (key : UInt8) (xs : List UInt8) (pos k : Nat) (many : xs.length ≤ k) :
    search key pos k xs = pos+xs.length := by
  rw [scalar, List.getElem?_eq_none (Nat.le_trans (limit key xs pos) many)]
  rfl

theorem bounds (pos n cap i lane : Nat) (base : pos ≤ cap) (ok : n ≤ cap-pos)
    (full : i + 16 ≤ n) (active : lane < 16) : pos+i+lane < pos+n ∧ pos+n ≤ cap := by
  omega

end FieldScan
