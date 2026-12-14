import Init

namespace Assumptions

abbrev Mask := BitVec 64

/- The bit corresponding to a declaration is set alongside every bit
   inherited from its earlier dependencies. -/
def record (seen bit inherited : Mask) := seen ||| (bit ||| inherited)

theorem record_bit (seen bit inherited : Mask) (i : Nat) :
    (record seen bit inherited).getLsbD i = true ↔
    seen.getLsbD i = true ∨ bit.getLsbD i = true ∨ inherited.getLsbD i = true := by
  simp [record]

theorem duplicate (a b c : Mask) : record (record a b c) b c = record a b c := by
  simp [record, BitVec.or_assoc]

/- Nodes 0 through 63 stand for the named predicates in order of
   declaration. A law can be represented by an additional terminal node.
   Only dependencies need bit positions. -/
abbrev Edges := Nat → Nat → Prop

inductive Path (uses : Edges) : Nat → Nat → Prop
  | here {i j} : uses i j → Path uses i j
  | via {i j k} : uses i j → Path uses j k → Path uses i k

def Earlier (uses : Edges) := ∀ i j, uses i j → j < i ∧ j < 64

def Folded (uses : Edges) (m : Nat → Mask) :=
  ∀ i k, (m i).getLsbD k = true ↔
    uses i k ∨ ∃ j, uses i j ∧ (m j).getLsbD k = true

theorem complete {uses : Edges} {m : Nat → Mask} (rule : Folded uses m)
    {i k : Nat} (path : Path uses i k) : (m i).getLsbD k = true := by
  induction path with
  | here h => exact (rule _ _).mpr (.inl h)
  | via h _ ih => exact (rule _ _).mpr (.inr ⟨_, h, ih⟩)

theorem justified {uses : Edges} {m : Nat → Mask} (order : Earlier uses)
    (rule : Folded uses m) (i k : Nat) (bit : (m i).getLsbD k = true) :
    Path uses i k := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    rcases (rule i k).mp bit with h | ⟨j, h, prev⟩
    · exact .here h
    · exact .via h (ih j (order i j h).1 prev)

theorem exactClosure {uses : Edges} {m : Nat → Mask} (order : Earlier uses)
    (rule : Folded uses m) (i k : Nat) :
    (m i).getLsbD k = true ↔ Path uses i k :=
  ⟨justified order rule i k, complete rule⟩

theorem noSelf {uses : Edges} (order : Earlier uses) {i k : Nat}
    (path : Path uses i k) : k < i ∧ k < 64 := by
  induction path with
  | here h => exact order _ _ h
  | via h _ ih => exact ⟨Nat.lt_trans ih.1 (order _ _ h).1, ih.2⟩

theorem hidden {uses : Edges} {m : Nat → Mask} (rule : Folded uses m)
    {i k : Nat} (path : Path uses i k) (approved : Mask)
    (absent : approved.getLsbD k = false) : m i ≠ approved := by
  intro same
  have present := complete rule path
  rw [same, absent] at present
  contradiction

/- A satisfied premise together with a valid implication rules out
   using a conditional law to establish an everywhere false conclusion. -/
theorem witness {α : Type} {domain premise claim : α → Prop}
    (sat : ∃ x, domain x ∧ premise x)
    (valid : ∀ x, domain x → premise x → claim x) :
    ∃ x, domain x ∧ claim x := by
  obtain ⟨x, d, p⟩ := sat
  exact ⟨x, d, valid x d p⟩

/- The two fields start at zero. The list is in reverse call order.
   Shifting a one at the callee ordinal gives its identity mask. -/
abbrev Fields := Mask × Mask

def combine (before : Fields) (id inherited : Mask) : Fields :=
  (before.1 ||| id, record before.2 id inherited)

def accumulate (m : Nat → Mask) : List Nat → Fields
  | [] => (0, 0)
  | j :: rest => combine (accumulate m rest) (1#64 <<< j) (m j)

theorem identity_bit (j k : Nat) (hi : k < 64) :
    (1#64 <<< j).getLsbD k = true ↔ k = j := by
  rw [BitVec.getLsbD_shiftLeft, BitVec.getLsbD_one]
  simp [hi]
  constructor
  · rintro ⟨lower, sub⟩
    exact Nat.le_antisymm (Nat.sub_eq_zero_iff_le.mp sub) lower
  · rintro rfl
    exact ⟨Nat.le_refl _, Nat.sub_self _⟩

theorem direct (m : Nat → Mask) (xs : List Nat) (k : Nat) (hi : k < 64) :
    (accumulate m xs).1.getLsbD k = true ↔ k ∈ xs := by
  induction xs with
  | nil => simp [accumulate]
  | cons j rest ih =>
    simp only [accumulate, combine, BitVec.getLsbD_or, Bool.or_eq_true,
      identity_bit j k hi, ih, List.mem_cons, or_comm]

theorem inherited (m : Nat → Mask) (xs : List Nat) (k : Nat) (hi : k < 64) :
    (accumulate m xs).2.getLsbD k = true ↔
    k ∈ xs ∨ ∃ j, j ∈ xs ∧ (m j).getLsbD k = true := by
  induction xs with
  | nil => simp [accumulate]
  | cons j rest ih =>
    simp only [accumulate, combine, record_bit, identity_bit j k hi, ih, List.mem_cons]
    constructor
    · rintro ((h | ⟨i, e, bit⟩) | eq | bit)
      · exact .inl (.inr h)
      · exact .inr ⟨i, .inr e, bit⟩
      · exact .inl (.inl eq)
      · exact .inr ⟨j, .inl rfl, bit⟩
    · rintro ((eq | h) | ⟨i, eq | e, bit⟩)
      · exact .inr (.inl eq)
      · exact .inl (.inl h)
      · subst i
        exact .inr (.inr bit)
      · exact .inl (.inr ⟨i, e, bit⟩)

theorem accumulatedClosure (calls : Nat → List Nat) (m : Nat → Mask)
    (order : Earlier (fun i j => j ∈ calls i))
    (built : ∀ i, m i = (accumulate m (calls i)).2) (i k : Nat) :
    (m i).getLsbD k = true ↔ Path (fun u v => v ∈ calls u) i k := by
  apply exactClosure order
  intro u v
  by_cases h : v < 64
  · conv => lhs; rw [built u]
    exact inherited m (calls u) v h
  · constructor
    · exact fun bit => False.elim (h (BitVec.lt_of_getLsbD bit))
    · rintro (edge | ⟨_, _, bit⟩)
      · exact False.elim (h (order _ _ edge).2)
      · exact False.elim (h (BitVec.lt_of_getLsbD bit))

/- Compiler-side x86-64 instruction layout. The expected entry checks the
   context, branches to rejection, loads the current descriptor pointer,
   loads identity from the callee, ORs it into direct, ORs the callee
   closure into the register, then ORs that register into closure.
   Identity and direct now fit a signed one-byte displacement.
   The interpretation of these instructions as combine is assumed. -/
def little (n : Nat) : List UInt8 :=
  [n.toUInt8, (n / 256).toUInt8, (n / 65536).toUInt8, (n / 16777216).toUInt8]

def routine (entry reject context current : Nat) : List UInt8 :=
  [0x48,0x83,0x3c,0x25] ++ little context ++ [1,0x0f,0x85] ++
  little (reject + 4294967296 - (entry + 15)) ++ [0x48,0x8b,0x0c,0x25] ++
  little current ++ [0x48,0x8b,0x43,112,0x48,0x09,0x41,120] ++
  [0x48,0x0b,0x83] ++ little 128 ++ [0x48,0x09,0x81] ++ little 128 ++ [0xc3]

end Assumptions
