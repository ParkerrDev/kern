import Probing

/- Representation invariants for bounded maps. An unused row and a stored
   pair of zeros have the same bits. Only the zero-key slot needs a tag. -/
namespace Map32
open Probing

def packed : Option Entry → Nat
  | none => 0
  | some (k,v) => k + 4294967296*v

def Tagged (t : Table) (tag : Nat) :=
  ∀ i, tag = i+1 ↔ ∃ v, t i = some (0,v)

def Located (cap : Nat) (t : Table) :=
  ∀ i k v, t i = some (k,v) → probe cap t k = some i

def retag (tag i k : Nat) := if k = 0 then i+1 else tag

def used (t : Table) : Nat → Nat
  | 0 => 0
  | n+1 => used t n + if t n = none then 0 else 1

variable {cap i j k v tag : Nat} {t : Table}

theorem word (key : k < 2^32) (value : v < 2^32) :
    let w := packed (some (k,v))
    w < 2^64 ∧ w % 2^32 = k ∧ w / 2^32 = v := by
  simp only [packed]
  omega

theorem empty (tags : Tagged t tag) (i : Nat) :
    t i = none ↔ packed (t i) = 0 ∧ tag ≠ i+1 := by
  rw [Ne, tags i]
  cases h : t i with
  | none => simp [packed]
  | some row =>
    obtain ⟨a,b⟩ := row
    simp [packed]
    omega

theorem initial (n : Nat) :
    Located n (fun _ => none) ∧ Tagged (fun _ => none) 0 ∧ used (fun _ => none) n = 0 := by
  refine ⟨by simp [Located],by simp [Tagged],?_⟩
  induction n <;> simp_all [used]

theorem location (locations : Located cap t) (slot : probe cap t k = some i) :
    Located cap (write t i k v) := by
  intro j q a value
  by_cases eq : j = i
  · subst j
    simp [write] at value
    rw [← value.1]
    exact same_key slot
  have old : t j = some (q,a) := by simpa [write,eq] using value
  have found := locations j q a old
  have ne : q ≠ k := by
    rintro rfl
    rw [found] at slot
    exact eq (Option.some.inj slot)
  exact (other_key (v:=v) slot ne found old).1

theorem marker (locations : Located cap t) (tags : Tagged t tag) (slot : probe cap t k = some i) :
    Tagged (write t i k v) (retag tag i k) := by
  intro j
  by_cases zero : k = 0
  · subst k
    by_cases eq : j = i
    · simp [write,eq,retag]
    have absent : ¬ ∃ a, t j = some (0,a) := by
      rintro ⟨a,h⟩
      exact eq (Option.some.inj ((locations j 0 a h).symm.trans slot))
    simp [retag,write,eq,Ne.symm eq,absent]
  · have different : tag ≠ i+1 := by
      intro h
      obtain ⟨a,h⟩ := (tags i).mp h
      have accepts := List.find?_some slot
      simp [stop,h,Ne.symm zero] at accepts
    by_cases eq : j = i
    · simp [retag,zero,eq,write,different]
    · simpa [retag,zero,write,eq] using tags j

theorem count_outside (outside : cap ≤ i) : used (write t i k v) cap = used t cap := by
  induction cap with
  | zero => rfl
  | succ n ih =>
    have ne : n ≠ i := by omega
    simp only [used,ih (by omega),show write t i k v n = t n by simp [write,ne]]

theorem count_write (inside : i < cap) :
    used (write t i k v) cap = used t cap + if t i = none then 1 else 0 := by
  induction cap with
  | zero => omega
  | succ n ih =>
    by_cases eq : n = i
    · subst n
      rw [used,used,count_outside (Nat.le_refl _)]
      by_cases vacant : t i = none <;> simp [write,vacant]
    · rw [used,used,ih (by omega),show write t i k v n = t n by simp [write,eq]]
      omega

theorem count_bound (t : Table) (n : Nat) : used t n ≤ n := by
  induction n with
  | zero => exact Nat.le_refl _
  | succ n ih => rw [used]; split <;> omega

theorem exhausted (cap k : Nat) (t : Table) :
    probe cap t k = none ↔ ∀ i, i < cap → ∃ a b, t i = some (a,b) ∧ a ≠ k := by
  unfold probe
  rw [List.find?_eq_none]
  simp only [(cycle_all cap k).mem_iff,List.mem_range]
  apply forall_congr'
  intro i
  cases h : t i with
  | none => simp [stop,h]
  | some row => cases row; simp [stop,h]

def Inactive (t : Table) (n : Nat) := ∀ i, n ≤ i → t i = none

theorem cleared (inactive : Inactive t cap) :
    (fun j => if j < cap then none else t j) = (fun _ => none) := by
  funext j
  by_cases inside : j < cap
  · simp [inside]
  · simp [inside,inactive j (Nat.le_of_not_gt inside)]

theorem stays_inactive (inactive : Inactive t cap) (slot : probe cap t k = some i) :
    Inactive (write t i k v) cap := by
  intro j beyond
  have bound := probe_bound slot
  simp [write, show j ≠ i by omega, inactive j beyond]

variable {spec : Spec}

theorem insert (m : Models cap t spec) (loc : Located cap t) (tags : Tagged t tag)
    (inactive : Inactive t cap) (slot : probe cap t k = some i) :
    Models cap (write t i k v) (put spec k v) ∧
    Located cap (write t i k v) ∧ Tagged (write t i k v) (retag tag i k) ∧
    Inactive (write t i k v) cap ∧
    used (write t i k v) cap = used t cap + if t i = none then 1 else 0 :=
  ⟨update m slot, location loc slot, marker loc tags slot, stays_inactive inactive slot,
   count_write (probe_bound slot)⟩

theorem absent_when_exhausted (m : Models cap t spec) (h : probe cap t k = none) :
    spec k = none := by
  cases e : spec k with
  | none => rfl
  | some a =>
    obtain ⟨i,hi,_⟩ := m.hit k a e
    rw [h] at hi
    contradiction

theorem reply (limit : v < 2^32) :
    v*256+1 < 2^40 ∧ (v*256+1)%256 = 1 ∧ (v*256+1)/256 = v := by omega


/- Read only packed words and the tag, using the same probe route as the
   native loop. A match in the low half is meaningful only on a live row. -/
def Fits (t : Table) :=
  ∀ i k v, t i = some (k,v) → k < 2^32 ∧ v < 2^32

def vacant (rows : Nat → Nat) (tag i : Nat) : Bool :=
  rows i == 0 && tag != i+1

def seek (cap : Nat) (rows : Nat → Nat) (tag k : Nat) :=
  (route cap k).find? fun i => vacant rows tag i || rows i % 2^32 == k

def lookup (cap : Nat) (rows : Nat → Nat) (tag k : Nat) : Option Nat :=
  (seek cap rows tag k).bind fun i =>
    if vacant rows tag i then none else some (rows i / 2^32)

theorem stays_fit (fits : Fits t) (key : k < 2^32) (value : v < 2^32) :
    Fits (write t i k v) := by
  intro j a b row
  by_cases eq : j = i
  · simp [write,eq] at row
    exact row.1 ▸ row.2 ▸ And.intro key value
  · exact fits j a b (by simpa [write,eq] using row)

theorem vacancy (tags : Tagged t tag) (i : Nat) :
    vacant (packed ∘ t) tag i = true ↔ t i = none := by
  simp [vacant,empty tags i]

theorem same_route (tags : Tagged t tag) (fits : Fits t) (cap k : Nat) :
    seek cap (packed ∘ t) tag k = probe cap t k := by
  unfold seek probe
  apply congrArg (List.find? · (route cap k))
  funext i
  have eq := vacancy tags i
  cases h : t i with
  | none => simp [stop,h,eq.mpr h]
  | some row =>
    obtain ⟨a,b⟩ := row
    have live : vacant (packed ∘ t) tag i = false := by
      apply Bool.eq_false_iff.mpr
      rw [Ne,eq,h]
      simp
    obtain ⟨ha,hb⟩ := fits i a b h
    simp only [stop,h,live,Bool.false_or,Function.comp_apply,(word ha hb).2.1]

theorem packed_lookup (m : Models cap t spec) (tags : Tagged t tag) (fits : Fits t) (k : Nat) :
    lookup cap (packed ∘ t) tag k = spec k := by
  unfold lookup
  rw [same_route tags fits]
  cases h : spec k with
  | some a =>
    obtain ⟨i,slot,row⟩ := m.hit k a h
    obtain ⟨hk,ha⟩ := fits i k a row
    simp only [slot,Option.bind_some,vacancy tags i,row,reduceCtorEq,ite_false,
               Function.comp_apply,(word hk ha).2.2]
  | none =>
    cases slot : probe cap t k with
    | none => rfl
    | some i =>
      have free : t i = none := by
        cases row : t i with
        | none => rfl
        | some pair =>
          obtain ⟨q,a⟩ := pair
          have found := List.find?_some slot
          simp [stop,row] at found
          subst q
          exact False.elim (m.live i k a row h)
      simp [vacancy tags i,free]

theorem all_used (t : Table) (n : Nat) :
    used t n = n ↔ ∀ i, i < n → t i ≠ none := by
  induction n with
  | zero => simp [used]
  | succ n ih =>
    rw [used,Nat.forall_lt_succ_right,← ih]
    have bound := count_bound t n
    by_cases eq : t n = none <;> simp [eq] <;> omega

theorem no_slot (m : Models cap t spec) (tags : Tagged t tag) (fits : Fits t) (k : Nat) :
    seek cap (packed ∘ t) tag k = none ↔ used t cap = cap ∧ spec k = none := by
  rw [same_route tags fits,all_used]
  constructor
  · intro h
    refine ⟨?_,absent_when_exhausted m h⟩
    intro i bound
    obtain ⟨a,b,row,_⟩ := (exhausted cap k t).mp h i bound
    simp [row]
  · rintro ⟨full,missing⟩
    apply (exhausted cap k t).mpr
    intro i bound
    obtain ⟨⟨a,b⟩,row⟩ := Option.ne_none_iff_exists'.mp (full i bound)
    refine ⟨a,b,row,?_⟩
    rintro rfl
    exact m.live i a b row missing

/- Update exactly one packed row. A successful probe may either replace
   an entry or use a free slot. No free slot is needed for replacement. -/
theorem store (m : Models cap t spec) (loc : Located cap t) (tags : Tagged t tag)
    (inactive : Inactive t cap) (fits : Fits t) (key : k < 2^32) (value : v < 2^32)
    (slot : seek cap (packed ∘ t) tag k = some i) :
    let rows := fun j => if j = i then k + 4294967296*v else packed (t j)
    (∀ q, lookup cap rows (retag tag i k) q = put spec k v q) ∧
    used (write t i k v) cap = used t cap + if vacant (packed ∘ t) tag i then 1 else 0 := by
  rw [same_route tags fits] at slot
  obtain ⟨model,_,marker',_,count⟩ := insert (v:=v) m loc tags inactive slot
  have packed_write : (fun j => if j = i then k + 4294967296*v else packed (t j)) =
      packed ∘ write t i k v := by
    funext j
    by_cases eq : j = i <;> simp [write,eq,packed]
  dsimp only
  simp only [packed_write,vacancy tags i]
  exact ⟨packed_lookup model marker' (stays_fit fits key value),count⟩

theorem reset (inactive : Inactive t cap) (newCap : Nat) :
    let wiped := fun j => if j < cap then 0 else packed (t j)
    ∀ q, lookup newCap wiped 0 q = none := by
  have wiped : (fun j => if j < cap then 0 else packed (t j)) =
      packed ∘ (fun _ => none) := by
    funext j
    by_cases inside : j < cap
    · simp [inside,packed]
    · simp [inside,inactive j (Nat.le_of_not_gt inside),packed]
  have m : Models newCap (fun _ => none) (fun _ => none) := by
    constructor <;> simp
  dsimp only
  rw [wiped]
  exact packed_lookup m (initial newCap).2.1 (by simp [Fits])

end Map32
