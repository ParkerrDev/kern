import Init

/- Input framing for utilities/stream_fields.kn. The reference reads one byte
   at a time. The task looks for the last LF only in the newly read bytes,
   consumes complete lines with the saved prefix and moves the suffix to zero.
   Assume correct byte search, copying and the host transfer contract. -/
namespace StreamFields

abbrev Bytes := List UInt8
def lf : UInt8 := 10

structure State where
  lines : List Bytes
  pending : Bytes

def byte (s : State) (x : UInt8) : State :=
  if x = lf then ⟨s.lines ++ [s.pending], []⟩
  else ⟨s.lines, s.pending ++ [x]⟩

def read (s : State) (xs : Bytes) : State := xs.foldl byte s

theorem join (s : State) (x y : Bytes) :
    read s (x ++ y) = read (read s x) y := by
  simp only [read, List.foldl_append]

theorem partialLine (s : State) (xs : Bytes) (noLF : lf ∉ xs) :
    read s xs = ⟨s.lines, s.pending ++ xs⟩ := by
  induction xs generalizing s with
  | nil => simp [read]
  | cons x xs ih =>
    have h : x ≠ lf := fun e => noLF (List.mem_cons.mpr (Or.inl e.symm))
    have t : lf ∉ xs := fun m => noLF (List.mem_cons.mpr (Or.inr m))
    change read (byte s x) xs = _
    rw [ih _ t]
    simp [byte, h]

/- An arbitrary number of reads. A hit splits just after the final LF.
   Both constructors preserve any earlier rows, including an empty one. -/
inductive Reads : State → Bytes → State → Prop
  | start (s) : Reads s [] s
  | miss {s xs t} (prev : Reads s xs t) (chunk : Bytes) (noLF : lf ∉ chunk) :
      Reads s (xs ++ chunk) ⟨t.lines, t.pending ++ chunk⟩
  | hit {s xs t} (prev : Reads s xs t) (part rest : Bytes) (noLF : lf ∉ rest) :
      Reads s (xs ++ (part ++ [lf] ++ rest))
        ⟨(read ⟨t.lines, []⟩ (t.pending ++ part ++ [lf])).lines, rest⟩

theorem lastLF (chunk : Bytes) :
    lf ∉ chunk ∨ ∃ part rest : Bytes, chunk = part ++ [lf] ++ rest ∧ lf ∉ rest := by
  induction chunk with
  | nil => simp
  | cons b bs ih =>
    rcases ih with none | ⟨part, rest, eq, clean⟩
    · by_cases first : b = lf
      · exact Or.inr ⟨[], bs, by simp [first], none⟩
      · exact Or.inl (by simp [Ne.symm first, none])
    · exact Or.inr ⟨b :: part, rest, by simp [eq], clean⟩

theorem extend {s xs t} (steps : Reads s xs t) (chunk : Bytes) :
    ∃ u, Reads s (xs ++ chunk) u := by
  rcases lastLF chunk with none | ⟨part, rest, rfl, clean⟩
  · exact ⟨_, .miss steps chunk none⟩
  · exact ⟨_, .hit steps part rest clean⟩

theorem framing {xs : Bytes} {s t : State} (clean : lf ∉ s.pending)
    (steps : Reads s xs t) : read s xs = t ∧ lf ∉ t.pending := by
  induction steps with
  | start => exact ⟨rfl, clean⟩
  | miss prev chunk noLF ih =>
    rw [join, ih.1, partialLine _ _ noLF]
    exact ⟨rfl, by simp [ih.2, noLF]⟩
  | hit prev part rest noLF ih =>
    rw [join, ih.1, join, join, partialLine _ _ noLF, join, join, partialLine _ _ ih.2]
    simp [read, byte, noLF]

/- A header must be LF-terminated. A final unfinished data line acquires
   exactly one LF. Trailing LF never creates a second empty record. -/
def finish (s : State) : Option (Bytes × List Bytes) :=
  match s.lines with
  | [] => none
  | header :: rows =>
    some (header, if s.pending.isEmpty then rows else rows ++ [s.pending])

theorem partition {xs : Bytes} {t : State} (steps : Reads ⟨[], []⟩ xs t) :
    finish t = finish (read ⟨[], []⟩ xs) := by
  rw [(framing (by simp) steps).1]

theorem finalRecord (header rest : Bytes) (rows : List Bytes) (someBytes : rest ≠ []) :
    finish ⟨header :: rows, rest⟩ = finish (byte ⟨header :: rows, rest⟩ lf) := by
  cases rest with
  | nil => contradiction
  | cons => simp [finish, byte]

theorem room (n : Nat) (fits : n < 16777217) :
    0 < min 65536 (16777217 - n) ∧
    n + min 65536 (16777217 - n) ≤ 16777217 ∧ n ≤ 16777216 := by omega

theorem carry (n got last : Nat) (fits : n + got ≤ 16777217)
    (hit : n ≤ last ∧ last < n + got) :
    last + 1 + (n + got - (last+1)) = n + got ∧
    n + got - (last+1) < got ∧ n + got - (last+1) < 16777217 := by omega

/- A column k > 1 needs the (k-1)st tab. Checking the largest request
   before short-circuiting a filter is sufficient, even with duplicates. -/
theorem required (columns : List Nat) (highest tabs : Nat)
    (member : highest ∈ columns) (top : ∀ k ∈ columns, k ≤ highest) :
    (highest ≤ 1 ∨ highest - 2 < tabs) ↔ ∀ k ∈ columns, k ≤ tabs + 1 := by
  constructor
  · intro ok k mem
    have := top k mem
    omega
  · intro all
    have := all highest member
    omega

theorem billionths (whole fraction : Nat) (a : whole < 1000000000)
    (b : fraction < 1000000000) :
    whole * 1000000000 + fraction < 9223372036854775808 := by omega

/- The stream host may retain task storage. Tally records each newly
   occupied slot. On success groups clears just that list, even when two
   keys started at the same home slot. Model the slot array as a function. -/
abbrev Table := Nat → Nat

def tracked (t : Table) (slots : List Nat) : Prop := ∀ i, t i ≠ 0 → i ∈ slots

def store (t : Table) (slot entry : Nat) : Table :=
  fun i => if i = slot then entry else t i

theorem trackInsert (t : Table) (slots : List Nat) (ok : tracked t slots)
    (slot id : Nat) : tracked (store t slot (id+1)) (slots ++ [slot]) := by
  intro i live
  by_cases eq : i = slot
  · simp [eq]
  · have prior := ok i (by simpa [store, eq] using live)
    simp [prior]

def clear (t : Table) (slots : List Nat) : Table :=
  slots.foldl (fun table i => store table i 0) t

theorem reset (t : Table) (slots : List Nat) (ok : tracked t slots) :
    ∀ i, clear t slots i = 0 := by
  induction slots generalizing t with
  | nil =>
    intro i
    by_cases eq : t i = 0
    · exact eq
    · exact False.elim (List.not_mem_nil (ok i eq))
  | cons slot slots ih =>
    apply ih
    intro i live
    have neq : i ≠ slot := by
      intro eq
      simp [store, eq] at live
    exact (List.mem_cons.mp (ok i (by simpa [store, neq] using live))).resolve_left neq

theorem insertBounds (used n count slot : Nat) (space : used ≤ 8388608)
    (fits : n ≤ 8388608 - used) (free : count < 131072) (atSlot : slot < 262144) :
    used + n ≤ 8388608 ∧ count+1 < 131073 ∧ 0 < count+1 ∧ count+1 < 2^32 ∧
    4*slot+4 ≤ 1048576 ∧ 2*(count+1) ≤ 262144 := by omega

/- For padding, names starts with one space. Each copy appends the
   initialized prefix once. Capacity is checked before the doubled
   length is used. The final copy may overshoot the requested width. -/
theorem doubleSpaces (filled width : Nat) (positive : 0 < filled)
    (more : filled < width) (limit : width ≤ 65536) :
    (List.replicate filled (32 : UInt8) ++ List.replicate filled 32 =
      List.replicate (filled * 2) 32) ∧
    filled * 2 < 131072 ∧ width - filled * 2 < width - filled := by
  constructor
  · rw [Nat.mul_two, List.replicate_append_replicate]
  · omega

theorem padded (width filled : Nat) (field : Bytes) (ready : width ≤ filled) :
    let spaces := (List.replicate filled (32 : UInt8)).take (width - field.length)
    (spaces ++ field).length = max width field.length ∧
    (spaces ++ field).drop (width - field.length) = field := by
  have bound : width - field.length ≤ filled := by omega
  simp only [List.take_replicate, Nat.min_eq_left bound, List.length_append,
    List.length_replicate]
  constructor
  · omega
  · exact List.drop_left' (by simp)

/- A call to wordspans returns at most 4096 complete words. If the
   result is full, resume at the last word's exclusive end. Assuming
   the spans in order, batching cannot change the sequence of tallies. -/
theorem batchStep (start last finish stop i : Nat)
    (range : start ≤ last ∧ last < finish ∧ finish ≤ stop) (index : i < 4096) :
    2*i+1 < 8192 ∧ stop - finish < stop - start := by omega

theorem batchTally {α : Type} (tally : α → Bytes → α) (s : α) (words : List Bytes) :
    (words.drop 4096).foldl tally ((words.take 4096).foldl tally s) =
      words.foldl tally s := by
  rw [← List.foldl_append, List.take_append_drop]

/- The two labels, least key and greatest key occupy disjoint ranges
   in names. No grouping operation runs while these bytes are live. -/
theorem summaryRanges (a b lo hi : Nat) (labels : a+b ≤ 65536)
    (least : lo ≤ 65536) (most : hi ≤ 65536) :
    a ≤ a+b ∧ a+b ≤ 65536 ∧ 65536+lo ≤ 131072 ∧ 131072+hi ≤ 8388608 := by omega

end StreamFields
