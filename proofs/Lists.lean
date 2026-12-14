import Init

/- The compiler uses equality choices for small lists and a chain of SMT
   stores for larger lists. This model assumes integer parsing, the ISA
   load and branch semantics, and a readable contiguous immutable image. -/
namespace StaticList

def stores (a : Nat → Int) (base : Nat) : List Int → Nat → Int
  | [] => a
  | w :: ws => stores (fun j => if j = base then w else a j) (base + 1) ws

def choices (base : Nat) (i : Int) : List Int → Int
  | [] => 0
  | w :: ws => if i = base then w else choices (base + 1) i ws

theorem chosen (ws : List Int) (base i : Nat) (h : i < ws.length) :
    choices base (↑(base + i)) ws = ws[i] := by
  induction ws generalizing base i with
  | nil => simp at h
  | cons w ws ih =>
    cases i with
    | zero => simp [choices]
    | succ i =>
      have hi : i < ws.length := by simpa using h
      rw [choices]
      split
      · omega
      rw [show base + i.succ = (base + 1) + i by omega, ih _ _ hi]
      simp

theorem before (a : Nat → Int) (ws : List Int) (base i : Nat) (h : i < base) :
    stores a base ws i = a i := by
  induction ws generalizing a base with
  | nil => rfl
  | cons w ws ih =>
    rw [stores, ih _ _ (by omega)]
    simp [Nat.ne_of_lt h]

theorem lookup (ws : List Int) (a : Nat → Int) (base i : Nat) (h : i < ws.length) :
    stores a base ws (base + i) = ws[i] := by
  induction ws generalizing a base i with
  | nil => simp at h
  | cons w ws ih =>
    cases i with
    | zero =>
      rw [stores, before _ _ _ _ (by omega)]
      simp
    | succ i =>
      have hi : i < ws.length := by simpa using h
      rw [stores, show base + i.succ = (base + 1) + i by omega, ih _ _ _ hi]
      simp

def unsigned (i : Int) := if i < 0 then i + 2^64 else i

theorem bounds (i : Int) (n : Nat) (lo : -(2^63) ≤ i) (size : n ≤ 256) :
    unsigned i < n ↔ 0 ≤ i ∧ i < n := by
  unfold unsigned
  split <;> omega

theorem wordInside (base n i : Nat) (h : i < n) :
    base ≤ base + 8*i ∧ base + 8*i + 7 < base + 8*n := by
  omega

theorem x86Relative (pc table : Nat) (ahead : pc + 4 ≤ table)
    (fits : table ≤ 2^24) :
    table - (pc + 4) < 2^31 ∧ pc + 4 + (table - (pc + 4)) = table := by
  omega

theorem armRelative (pc table : Nat) (ahead : pc ≤ table)
    (fits : table < 2^24) (aligned : (table - pc) % 4 = 0) :
    let d := table - pc
    d / 4096 < 4096 ∧ (d % 4096) / 4 < 1024 ∧
    pc + 4 * ((d % 4096) / 4) + 4096 * (d / 4096) = table := by
  dsimp
  omega

end StaticList
