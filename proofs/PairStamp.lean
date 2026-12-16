import Init

namespace PairStamp

def key (a b : Nat) := a * 256 + b

theorem packed (a b c d : Nat) (ha : a < 256) (hb : b < 256) (hd : d < 256) :
    key a b < 65536 ∧ (key a b = key c d ↔ a = c ∧ b = d) := by
  unfold key
  omega

def stamp (table : Nat → Nat) (pos k : Nat) : Nat → Nat :=
  fun x => if x = k then pos else table x

def fresh (table : Nat → Nat) (pos : Nat) (seen : List Nat) : Prop :=
  ∀ x, table x ≤ pos ∧ (table x = pos ↔ x ∈ seen)

theorem start : fresh (fun _ => 0) 1 [] := by
  intro x
  simp

theorem record (table : Nat → Nat) (pos k : Nat) (seen : List Nat)
    (h : fresh table pos seen) : fresh (stamp table pos k) pos (k :: seen) := by
  intro x
  by_cases hx : x = k
  · simp [stamp, hx]
  · simpa [stamp, hx] using h x

theorem restart (table : Nat → Nat) (pos : Nat) (seen : List Nat)
    (h : fresh table pos seen) : fresh table (pos+1) [] := by
  intro x
  have := (h x).1
  simp only [List.not_mem_nil, iff_false]
  omega

def scan (seen : List Nat) : List Nat → Nat
  | [] => 0
  | k :: ks => if k ∈ seen then scan seen ks else 1 + scan (k :: seen) ks

def count (table : Nat → Nat) (pos : Nat) : List Nat → Nat
  | [] => 0
  | k :: ks =>
    if table k = pos then count table pos ks else 1 + count (stamp table pos k) pos ks

theorem distinct (ks : List Nat) (table : Nat → Nat) (pos : Nat) (seen : List Nat)
    (h : fresh table pos seen) : count table pos ks = scan seen ks := by
  induction ks generalizing table seen with
  | nil => rfl
  | cons k ks ih =>
    simp only [count, scan, (h k).2]
    split
    · exact ih _ _ h
    · rw [ih _ _ (record table pos k seen h)]

end PairStamp
