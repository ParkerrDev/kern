import Init

namespace EditHistory

abbrev Bytes := List UInt8
abbrev Pairs := List (Nat × Nat)
abbrev State := Bytes × Pairs

/- The log stores the two middles and the two sets of positions.
   The live document supplies the unchanged prefix and suffix. -/
structure Change where
  left : Bytes
  old : Bytes
  newText : Bytes
  suffix : Bytes
  before : Pairs
  stops : List Nat

def prior (c : Change) : State :=
  (c.left ++ c.old ++ c.suffix, c.before)

def current (c : Change) : State :=
  (c.left ++ c.newText ++ c.suffix, c.stops.map fun i => (i,i))

def splice (bytes : Bytes) (start width : Nat) (replacement : Bytes) : Bytes :=
  bytes.take start ++ replacement ++ bytes.drop (start+width)

theorem splice_middle (left old right replacement : Bytes) :
    splice (left ++ old ++ right) left.length old.length replacement =
      left ++ replacement ++ right := by
  unfold splice
  rw [← List.length_append, List.drop_left]
  simp [List.append_assoc]

def move (c : Change) (redo : Bool) (text : Bytes) : State :=
  if redo then
    (splice text c.left.length c.old.length c.newText, c.stops.map fun i => (i,i))
  else
    (splice text c.left.length c.newText.length c.old, c.before)

theorem undo (c : Change) : move c false (current c).1 = prior c := by
  simp only [move, current, prior, Bool.false_eq_true, ite_false, splice_middle]

theorem redo (c : Change) : move c true (prior c).1 = current c := by
  simp only [move, current, prior, ite_true, splice_middle]

theorem round_trip (c : Change) :
    move c true (move c false (current c).1).1 = current c ∧
    move c false (move c true (prior c).1).1 = prior c := by
  rw [undo, redo, undo]
  exact ⟨rfl, rfl⟩

/- A retargeted step is cut against the recovered original. Its new
   span may start earlier or end later than either constituent edit. -/
theorem typing_run (first next combined : Change)
    (linked : prior next = current first)
    (original : prior combined = prior first)
    (finalState : current combined = current next) :
    move combined false (current next).1 =
      move first false (move next false (current next).1).1 ∧
    move combined true (prior first).1 =
      move next true (move first true (prior first).1).1 := by
  rw [undo next, linked, undo first, redo first, ← linked, redo next]
  rw [← finalState, ← original, undo, redo]
  exact ⟨rfl, rfl⟩

/- A split at UTF-8 boundaries is a split between lists of encoded
   scalars. Removing the middle can neither trim nor fuse a neighbor. -/
theorem scalar_splice (left old right replacement : List Bytes) :
    splice (left ++ old ++ right).flatten left.flatten.length old.flatten.length replacement.flatten =
      (left ++ replacement ++ right).flatten := by
  simp only [List.flatten_append, splice_middle]

/- Five header words, two words per original pair, one per collapsed
   destination and two byte runs. Offsets are relative to the record. -/
def payload (before afterCount : Nat) := 20 + 8*before + 4*afterCount

theorem fields (before afterCount i j : Nat) (hi : i < before) (hj : j < afterCount) :
    24 + 8*i + 4 ≤ 20 + 8*before ∧
    20 + 8*before + 4*j + 4 ≤ payload before afterCount := by
  unfold payload
  repeat' first | apply And.intro | omega

theorem restore_bounds (left old newSize suffix limit : Nat)
    (source : left + old + suffix ≤ limit)
    (target : left + newSize + suffix ≤ limit) :
    (left + old + suffix) - left - old = suffix ∧
    (left + old + suffix) - old + newSize = left + newSize + suffix ∧
    left + newSize ≤ limit ∧ left + old ≤ limit := by
  repeat' first | apply And.intro | omega

/- Discarding all older steps always suffices, including when the new
   step takes the entire buffer. Retained pairs precede both payloads. -/
theorem eviction_stops (index offset width limit : Nat) (fits : width ≤ limit) :
    index - index < 128 ∧ offset - offset + width ≤ limit := by
  repeat' first | apply And.intro | omega

theorem compact (evicted index skip stop retained width used limit : Nat)
    (order : evicted ≤ index) (slots : index - evicted < 128)
    (ordered : skip ≤ stop) (past : stop + retained ≤ used) (space : used ≤ limit)
    (head : retained ≤ width) (fits : stop - skip + width ≤ limit) :
    index - evicted + evicted = index ∧ 1 ≤ index - evicted + 1 ∧ index - evicted + 1 < 129 ∧
    skip + (stop - skip + retained) ≤ used ∧ skip + (stop - skip + retained) ≤ limit ∧
    stop - skip + retained ≤ stop - skip + width ∧ stop - skip + width ≤ limit := by
  repeat' first | apply And.intro | omega

/- The clipboard reports unique stops in document order. Move the
   primary to slot zero and leave all other stops in relative order. -/
def sourceSlot (primary i : Nat) : Nat :=
  if i = 0 then primary else if i ≤ primary then i - 1 else i

def outputSlot (primary j : Nat) : Nat :=
  if j = primary then 0 else if j < primary then j + 1 else j

theorem slot_inverse (primary i : Nat) :
    outputSlot primary (sourceSlot primary i) = i ∧
    sourceSlot primary (outputSlot primary i) = i := by
  unfold outputSlot sourceSlot
  constructor <;> repeat' first | omega | split

theorem slot_bounds (primary count i : Nat) (hp : primary < count) (hi : i < count) :
    sourceSlot primary i < count ∧ outputSlot primary i < count := by
  unfold outputSlot sourceSlot
  constructor <;> repeat' first | omega | split

theorem secondary_order (primary i j : Nat) (secondary : 0 < i) (ordered : i < j) :
    sourceSlot primary i < sourceSlot primary j := by
  unfold sourceSlot
  repeat' first | omega | split

/- A collapsed caret expands to a supplied boundary. A selection is
   erased as it stands. Sorted endpoints are byte offsets. -/
def eraseRange (a b target : Nat) : Nat × Nat :=
  if a = b then (min a target, max a target) else (a,b)

def covers (r : Nat × Nat) (pos : Nat) : Prop := r.1 ≤ pos ∧ pos < r.2

theorem erase_bounds (a b target size : Nat) (order : a ≤ b) (fits : b ≤ size)
    (boundary : target ≤ size) :
    (eraseRange a b target).1 ≤ a ∧
    (eraseRange a b target).1 ≤ (eraseRange a b target).2 ∧
    b ≤ (eraseRange a b target).2 ∧
    (eraseRange a b target).2 ≤ size := by
  unfold eraseRange
  split <;> simp only <;> repeat' first | apply And.intro | omega

theorem erase_selection (a b target : Nat) (selected : a < b) :
    eraseRange a b target = (a,b) := by
  simp [eraseRange, Nat.ne_of_lt selected]

/- Expanded ranges may overlap inside a single grapheme. Merging them
   removes each covered byte only once and no other bytes. -/
theorem erase_union (a b c d pos : Nat) (ordered : a ≤ c) (touch : c ≤ b) :
    covers (a, max b d) pos ↔ covers (a,b) pos ∨ covers (c,d) pos := by
  simp only [covers]
  constructor
  · intro h
    by_cases before : pos < b
    · exact Or.inl ⟨h.1, before⟩
    · exact Or.inr ⟨by omega, by omega⟩
  · rintro (h | h)
    · exact ⟨h.1, by omega⟩
    · exact ⟨Nat.le_trans ordered h.1, by omega⟩

theorem erase_length (a b c d size : Nat) (ordered : a ≤ c) (touch : c ≤ b)
    (right : c ≤ d) (fits : max b d ≤ size) :
    size - (max b d - a) = size - (b-a) - (d-c - (min b d - c)) := by
  omega

end EditHistory
