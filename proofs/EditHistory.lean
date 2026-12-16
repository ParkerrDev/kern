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
  afterPairs : Pairs

def prior (c : Change) : State :=
  (c.left ++ c.old ++ c.suffix, c.before)

def current (c : Change) : State :=
  (c.left ++ c.newText ++ c.suffix, c.afterPairs)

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
    (splice text c.left.length c.old.length c.newText, c.afterPairs)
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

/- Past a run's exclusive stop, no later caret in document order can
   need that run as its current run. The array remains available for
   the backward search. -/
def remaining (pos : Nat) : List Nat → List Nat
  | [] => []
  | x :: xs => if x ≤ pos then remaining pos xs else x :: xs

theorem word_cursor (stops : List Nat) (p q : Nat) (ordered : p ≤ q) :
    remaining q (remaining p stops) = remaining q stops := by
  induction stops with
  | nil => rfl
  | cons x xs ih =>
    by_cases h : x ≤ p
    · simp [remaining, h, Nat.le_trans h ordered, ih]
    · simp [remaining, h]

/- Option+Right scans (exclusive byte stop, run kind) pairs. Kinds
   0 and 1 are words and punctuation. Spaces and breaks are skipped
   even when their stop is ahead of the current caret. -/
def optionRuns (pos : Nat) : Pairs → Pairs
  | [] => []
  | r :: rest =>
    if r.1 ≤ pos ∨ 2 ≤ r.2 then optionRuns pos rest else r :: rest

theorem option_cursor (runs : Pairs) (p q : Nat) (ordered : p ≤ q) :
    optionRuns q (optionRuns p runs) = optionRuns q runs := by
  induction runs with
  | nil => rfl
  | cons r rest ih =>
    by_cases h : r.1 ≤ p ∨ 2 ≤ r.2
    · have later : r.1 ≤ q ∨ 2 ≤ r.2 := by omega
      simp [optionRuns, h, later, ih]
    · simp [optionRuns, h]

theorem option_first (runs : Pairs) (pos : Nat) :
    ∃ skipped, runs = skipped ++ optionRuns pos runs ∧
      (∀ r ∈ skipped, r.1 ≤ pos ∨ 2 ≤ r.2) ∧
      (∀ r tail, optionRuns pos runs = r :: tail → pos < r.1 ∧ r.2 ≤ 1) := by
  induction runs with
  | nil => exact ⟨[], by simp [optionRuns]⟩
  | cons r rest ih =>
    by_cases h : r.1 ≤ pos ∨ 2 ≤ r.2
    · obtain ⟨pre, eq, skip, first⟩ := ih
      refine ⟨r :: pre, ?_, ?_, ?_⟩
      · simp only [optionRuns, h, ↓reduceIte, List.cons_append, ← eq]
      · intro x hx
        rcases List.mem_cons.mp hx with rfl | m
        · exact h
        · exact skip x m
      · simpa only [optionRuns, h, ↓reduceIte] using first
    · refine ⟨[], by simp [optionRuns, h], by simp, ?_⟩
      intro x tail eq
      simp [optionRuns, h] at eq
      obtain ⟨rfl, rfl⟩ := eq
      omega

theorem option_bounds (runs : Pairs) (pos size : Nat) (before : pos < size)
    (inside : ∀ r ∈ runs, r.1 ≤ size) :
    let target := ((optionRuns pos runs).headD (size, 0)).1
    pos < target ∧ target ≤ size := by
  obtain ⟨pre, eq, _, first⟩ := option_first runs pos
  cases h : optionRuns pos runs with
  | nil => exact ⟨before, Nat.le_refl _⟩
  | cons r tail =>
    exact ⟨(first r tail h).1, inside r (by rw [eq, h]; simp)⟩

/- Each entry in breaks is the byte index of an LF. The current line
   owns the LF at its right edge, so advance only on a strict inequality. -/
def lineCursor (pos start : Nat) : List Nat → Nat × List Nat
  | [] => (start, [])
  | i :: rest =>
    if i < pos then lineCursor pos (i+1) rest else (start, i :: rest)

theorem line_cursor (breaks : List Nat) (p q start : Nat) (ordered : p ≤ q) :
    let saved := lineCursor p start breaks
    lineCursor q saved.1 saved.2 = lineCursor q start breaks := by
  induction breaks generalizing start with
  | nil => rfl
  | cons i rest ih =>
    by_cases h : i < p
    · simp [lineCursor, h, Nat.lt_of_lt_of_le h ordered, ih]
    · simp [lineCursor, h]

theorem line_bounds (breaks : List Nat) (pos start size : Nat)
    (left : start ≤ pos) (right : pos ≤ size) (inside : ∀ b ∈ breaks, b < size) :
    let saved := lineCursor pos start breaks
    saved.1 ≤ pos ∧ pos ≤ saved.2.headD size ∧ saved.2.headD size ≤ size := by
  induction breaks generalizing start with
  | nil => exact ⟨left, right, Nat.le_refl _⟩
  | cons i rest ih =>
    by_cases h : i < pos
    · simp only [lineCursor, h, ↓reduceIte]
      exact ih (i+1) h (fun b m => inside b (List.mem_cons_of_mem i m))
    · simp only [lineCursor, h, ↓reduceIte, List.headD_cons]
      have bound := inside i (by simp)
      omega

def forwardEdge (pos edge size : Nat) :=
  if pos = edge ∧ edge < size then edge+1 else edge

theorem line_erase (pos edge size : Nat) (a : pos ≤ edge) (b : edge ≤ size) :
    let stop := forwardEdge pos edge size
    pos ≤ stop ∧ stop ≤ size ∧
    (covers (eraseRange pos pos stop) edge ↔ pos = edge ∧ edge < size) := by
  simp only [forwardEdge, covers, eraseRange, ↓reduceIte]
  split <;> omega

/- For ordinary unmasked text, the second forward step can pass a space
   run only if another word or punctuation run follows on this line. -/
def wordStop (kind next following stop after : Nat) :=
  if kind ≤ 1 ∧ next = 2 ∧ following ≤ 1 then after else stop

theorem word_forward (pos stop after size kind next following : Nat)
    (a : pos < stop) (b : stop ≤ after) (c : after ≤ size) :
    let target := wordStop kind next following stop after
    pos < target ∧ target ≤ size ∧
    (target > stop ↔ kind ≤ 1 ∧ next = 2 ∧ following ≤ 1 ∧ after > stop) := by
  unfold wordStop
  split <;> omega

namespace Budget

/- A list holds the unit costs of complete graphemes in one replacement.
   The scan stops at the first cluster that cannot be paid for. -/
def fit (room : Nat) : List Nat → List Nat
  | [] => []
  | cost :: rest =>
      if cost ≤ room then cost :: fit (room - cost) rest else []

theorem fits (room : Nat) (costs : List Nat) :
    (fit room costs).sum ≤ room ∧ ∃ suffix, fit room costs ++ suffix = costs := by
  induction costs generalizing room with
  | nil => simp [fit]
  | cons cost rest ih =>
    rw [fit]
    split
    · obtain ⟨bound, suffix, eq⟩ := ih (room - cost)
      exact ⟨by rw [List.sum_cons]; omega, suffix, by simp [eq]⟩
    · exact ⟨by simp, cost :: rest, rfl⟩

theorem longest (room : Nat) (xs ys : List Nat) (ok : xs.sum ≤ room) :
    xs.length ≤ (fit room (xs ++ ys)).length := by
  induction xs generalizing room with
  | nil => simp
  | cons cost rest ih =>
    rw [List.sum_cons] at ok
    rw [List.cons_append, fit, ite_eq_left (by omega), List.length_cons, List.length_cons]
    exact Nat.succ_le_succ (ih (room - cost) (by omega))

/- Process insertion candidates in order. In the second pass each
   rejected selection is one atomic candidate, regardless of length. -/
def spend (room : Nat) : List (List Nat) → Nat
  | [] => 0
  | part :: more =>
      let used := (fit room part).sum
      used + spend (room - used) more

theorem within (room : Nat) (parts : List (List Nat)) : spend room parts ≤ room := by
  induction parts generalizing room with
  | nil => simp [spend]
  | cons part more ih =>
    have := (fits room part).1
    specialize ih (room - (fit room part).sum)
    simp only [spend]
    omega

theorem shared (kept limit : Nat) (parts : List (List Nat)) (rejected : List Nat)
    (inserted : 0 < spend (limit - kept) parts) :
    let used := spend (limit - kept) parts
    kept + used + spend (limit - kept - used) (rejected.map fun n => [n]) ≤ limit := by
  have first := within (limit - kept) parts
  have second := within (limit - kept - spend (limit - kept) parts) (rejected.map fun n => [n])
  dsimp only
  omega

/- The top bit stays clear. Bit 30 distinguishes pairs from points. -/
theorem tag (count flag : Nat) (small : count < 1073741824) (format : flag ≤ 1) :
    let word := count + 1073741824 * flag
    word < 2147483648 ∧ word &&& 1073741823 = count ∧ 1 + word / 1073741824 = 1 + flag := by
  have mask (n : Nat) : n &&& 1073741823 = n % 1073741824 :=
    Nat.and_two_pow_sub_one_eq_mod n 30
  simp only [mask]
  omega

theorem pair_fields (before count i : Nat) (inside : i < count) :
    20 + 8*before + 8*i + 4 + 4 ≤ payload before (2*count) := by
  unfold payload
  omega

end Budget
end EditHistory
