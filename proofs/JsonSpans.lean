import Init

namespace JsonSpans

/- For a path through an object, each decoded member either leaves the
   previous span alone or replaces it with the new descendant. A missing
   descendant is a replacement too. Offsets refer to input bytes. -/
abbrev Span := Nat × Nat
abbrev Member := List UInt8 × Option Span

def visit (key : List UInt8) (old : Option Span) (item : Member) : Option Span :=
  if item.1 = key then item.2 else old

def lastMatch (key : List UInt8) : List Member → Option Span → Option Span
  | [], old => old
  | item :: rest, old =>
    if item.1 = key then item.2 else lastMatch key rest old

theorem appendOne (key : List UInt8) (xs : List Member) (m : Member) (old : Option Span) :
    lastMatch key (xs ++ [m]) old = lastMatch key xs (visit key old m) := by
  induction xs with
  | nil => simp [lastMatch, visit]
  | cons a xs ih => simp only [List.cons_append, lastMatch, ih]

theorem selection (key : List UInt8) (xs : List Member) (old : Option Span) :
    xs.foldl (visit key) old = lastMatch key xs.reverse old := by
  induction xs generalizing old with
  | nil => rfl
  | cons a xs ih => rw [List.foldl_cons, ih, List.reverse_cons, appendOne]

theorem cleared (key : List UInt8) (xs : List Member) :
    (xs ++ [(key, none)]).foldl (visit key) none = none := by
  simp [List.foldl_append, visit]

theorem slot (words fields rows row col : Nat) (space : 2 * fields * rows ≤ words)
    (r : row < rows) (c : col < fields) :
    2 * fields * row + 2 * col + 1 < words := by
  have hi := Nat.mul_le_mul_left (2 * fields) r
  rw [Nat.mul_succ] at hi
  omega

theorem pending (words fields rows : Nat) (used : 2 * fields * rows ≤ words) :
    2 * fields ≤ words - 2 * fields * rows ↔ 2 * fields * (rows + 1) ≤ words := by
  rw [Nat.mul_succ]
  omega

/- At most one record can start before a read. Every later complete
   record has a value byte and an LF inside that read. -/
theorem batch (newBytes later fields : Nat) (limit : newBytes ≤ 65536)
    (used : 2 * later ≤ newBytes) (width : fields ≤ 16) :
    2 * fields * (later + 1) ≤ 1048608 := by
  exact Nat.mul_le_mul (show 2 * fields ≤ 32 by omega) (show later + 1 ≤ 32769 by omega)

theorem capture (start finish limit base cap : Nat) (lo : base ≤ start)
    (nonempty : start < finish) (hi : finish ≤ limit) (bound : limit ≤ cap) :
    base ≤ start ∧ 0 < finish - start ∧ start + (finish - start) ≤ cap := by omega

theorem block (pos endOff cap lane : Nat) (within : endOff ≤ cap)
    (fits : pos + 16 ≤ endOff) (active : lane < 16) : pos + lane < cap := by omega

end JsonSpans
