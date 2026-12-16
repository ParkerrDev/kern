import Init

namespace GitIndex

abbrev Path := List UInt8
abbrev Entry := Nat × Path

/- Version 4 stores a count of bytes to remove from the previous name
   and the bytes that replace them. No Unicode interpretation is used. -/
def expand (prev : Path) (e : Entry) : Option Path :=
  if e.1 ≤ prev.length then some (prev.take (prev.length - e.1) ++ e.2) else none

theorem rebuild (shared old suffix : Path) :
    expand (shared ++ old) (old.length, suffix) = some (shared ++ suffix) := by
  simp [expand, List.length_append]

theorem reject (prev : Path) (e : Entry) (bad : prev.length < e.1) :
    expand prev e = none := by
  simp [expand, Nat.not_le.mpr bad]

theorem expanded_size (prev : Path) (e : Entry) (name : Path) (ok : expand prev e = some name) :
    name.length = prev.length - e.1 + e.2.length := by
  unfold expand at ok
  split at ok
  · cases ok
    simp [List.length_take, Nat.min_eq_left (Nat.sub_le ..)]
  · contradiction

/- The first pass must finish before any name is published. An invalid
   suffix after any number of good entries suppresses the whole root. -/
def decode (prev : Path) : List Entry → Option (List Path)
  | [] => some []
  | e :: es => do
    let name ← expand prev e
    let rest ← decode name es
    return name :: rest

def report (es : List Entry) : Nat × Path :=
  match decode [] es with
  | none => (1, [])
  | some names => (0, names.flatMap fun path => path ++ [0])

theorem atomic (prev name : Path) (e : Entry) (es : List Entry)
    (step : expand prev e = some name) (fail : decode name es = none) :
    decode prev (e :: es) = none := by
  simp [decode, step, fail]

theorem multiplicity (prev : Path) (es : List Entry) (names : List Path)
    (ok : decode prev es = some names) : names.length = es.length := by
  induction es generalizing prev names with
  | nil => simp [decode] at ok; subst names; rfl
  | cons e es ih =>
    cases h : expand prev e with
    | none => simp [decode, h] at ok
    | some name =>
      cases d : decode name es with
      | none => simp [decode, h, d] at ok
      | some rest =>
        simp [decode, h, d] at ok
        subst names
        exact congrArg Nat.succ (ih name rest d)

/- The high bit means one more group. Reject an impossible removal
   before the multiply. -/
def extend (count low : Nat) := (count+1)*128 + low

theorem continued (count low previous : Nat) (full : previous ≤ count) :
    previous < extend count low := by
  unfold extend
  omega

theorem two_groups (x y z : Nat) : 4095 < extend (extend x y) z := by
  unfold extend
  omega

theorem bounded (count low previous : Nat) (room : count < previous)
    (limit : previous ≤ 4095) (digit : low < 128) :
    extend count low < 524288 := by
  unfold extend
  omega

theorem copy_bounds (base previous remove width : Nat) (kept : remove ≤ previous)
    (old : base + previous < 4096) (fits : base + (previous-remove+width) < 4096) :
    base + (previous-remove) ≤ base + previous ∧
    base + (previous-remove) + remove < 4096 ∧
    base + (previous-remove) + min remove width < 4096 ∧
    base + (previous-remove) + width + 1 ≤ 4096 := by
  have h := Nat.min_le_left remove width
  repeat' first | apply And.intro | omega

theorem extension_bounds (pos size limit : Nat) (room : pos + 8 ≤ limit)
    (fits : size ≤ limit - (pos+8)) : pos < pos+8+size ∧ pos+8+size ≤ limit := by
  constructor <;> omega

#print axioms rebuild
#print axioms reject
#print axioms expanded_size
#print axioms atomic
#print axioms multiplicity
#print axioms continued
#print axioms two_groups
#print axioms bounded
#print axioms copy_bounds
#print axioms extension_bounds

end GitIndex
