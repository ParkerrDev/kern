import Init

/- A finite model of linear probing without deletion. A slot is either empty
   or holds a key and value. Zero is an ordinary key and value. -/
namespace Probing

abbrev Entry := Nat × Nat
abbrev Table := Nat → Option Entry
abbrev Spec := Nat → Option Nat

def route (cap k : Nat) :=
  let slots := List.range cap
  slots.drop (k % cap) ++ slots.take (k % cap)

def stop (t : Table) (k i : Nat) : Bool :=
  match t i with
  | none => true
  | some (a, _) => a == k

def probe (cap : Nat) (t : Table) (k : Nat) := (route cap k).find? (stop t k)

def write (t : Table) (i k v j : Nat) : Option Entry :=
  if j = i then some (k,v) else t j

def put (spec : Spec) (k v q : Nat) := if q = k then some v else spec q

def insertAll (cap : Nat) (t : Table) : List Entry → Option Table
  | [] => some t
  | (k,v) :: rows => (probe cap t k).bind fun i => insertAll cap (write t i k v) rows

/- The touched list is proof data only. Replacements can count the same slot
   more than once, so its length upper bounds the number of occupied slots. -/
def Covered (t : Table) (touched : List Nat) := ∀ i, t i ≠ none → i ∈ touched

structure Models (cap : Nat) (t : Table) (spec : Spec) : Prop where
  hit : ∀ k v, spec k = some v → ∃ i, probe cap t k = some i ∧ t i = some (k,v)
  live : ∀ i k v, t i = some (k,v) → spec k ≠ none

variable {cap k v i q a j : Nat} {t : Table} {spec : Spec} {touched : List Nat}

theorem cycle_all (cap k : Nat) : (route cap k).Perm (List.range cap) := by
  unfold route
  apply List.perm_append_comm.trans
  rw [List.take_append_drop]

theorem route_index (positive : 0 < cap) (h : i < (route cap k).length) :
    (route cap k)[i] = (k + i) % cap := by
  have bound := Nat.mod_lt k positive
  have less : i < cap := by
    have len := (cycle_all cap k).length_eq
    rw [List.length_range] at len
    omega
  rw [← Nat.mod_add_mod]
  dsimp only [route] at h ⊢
  by_cases front : i < ((List.range cap).drop (k % cap)).length
  · rw [List.getElem_append_left front, List.getElem_drop, List.getElem_range]
    simp only [List.length_drop,List.length_range] at front
    exact (Nat.mod_eq_of_lt (by omega)).symm
  · rw [List.getElem_append_right (Nat.le_of_not_gt front),List.getElem_take,List.getElem_range]
    simp only [List.length_drop,List.length_range] at front ⊢
    rw [Nat.mod_eq_sub_mod (show cap ≤ k % cap + i by omega),
        Nat.mod_eq_of_lt (show k % cap + i - cap < cap by omega)]
    omega

theorem first_mask (bits k : Nat) (h : 0 < (route (2^bits) k).length) :
    (route (2^bits) k)[0] = k &&& (2^bits-1) := by
  rw [route_index (Nat.two_pow_pos _),Nat.add_zero,Nat.and_two_pow_sub_one_eq_mod]

theorem step_mask (bits k i : Nat) (h : i+1 < (route (2^bits) k).length) :
    (route (2^bits) k)[i+1] = ((route (2^bits) k)[i] + 1) &&& (2^bits-1) := by
  rw [route_index (Nat.two_pow_pos _),route_index (Nat.two_pow_pos _),
      Nat.and_two_pow_sub_one_eq_mod,Nat.mod_add_mod,Nat.add_assoc]

theorem probe_bound (found : probe cap t k = some i) : i < cap := by
  exact List.mem_range.mp ((cycle_all cap k).mem_iff.mp (List.mem_of_find?_eq_some found))

theorem terminates (cov : Covered t touched) (space : touched.length < cap) (k : Nat) :
    ∃ i, probe cap t k = some i := by
  cases h : probe cap t k with
  | some i => exact ⟨i,rfl⟩
  | none =>
    have sub : List.range cap ⊆ touched := by
      intro i hi
      apply cov i
      intro empty
      have skipped := List.find?_eq_none.mp h i ((cycle_all cap k).mem_iff.mpr hi)
      exact skipped (by simp [stop,empty])
    have bound := List.nodup_range.length_le_of_subset sub
    rw [List.length_range] at bound
    omega

theorem covers_write (cov : Covered t touched) :
    Covered (write t i k v) (i::touched) := by
  intro j used
  by_cases eq : j = i
  · simp [eq]
  · exact List.mem_cons_of_mem _ (cov j (by simpa [write,eq] using used))

theorem same_key (slot : probe cap t k = some i) :
    probe cap (write t i k v) k = some i := by
  obtain ⟨ok,xs,ys,path,skips⟩ := List.find?_eq_some_iff_append.mp slot
  refine List.find?_eq_some_iff_append.mpr ⟨by simp [stop,write],xs,ys,path,?_⟩
  intro j hj
  have ne : j ≠ i := by
    rintro rfl
    simpa [ok] using skips j hj
  simpa [stop,write,ne] using skips j hj

theorem other_key (slot : probe cap t k = some i) (different : q ≠ k)
    (found : probe cap t q = some j) (value : t j = some (q,a)) :
    probe cap (write t i k v) q = some j ∧ write t i k v j = some (q,a) := by
  have ne : j ≠ i := by
    rintro rfl
    have ok := List.find?_some slot
    simp [stop,value,different] at ok
  have kept : write t i k v j = some (q,a) := by simp [write,ne,value]
  obtain ⟨_,xs,ys,path,skips⟩ := List.find?_eq_some_iff_append.mp found
  refine ⟨List.find?_eq_some_iff_append.mpr ⟨by simp [stop,kept],xs,ys,path,?_⟩,kept⟩
  intro b hb
  by_cases changes : b = i
  · simp [stop,write,changes,Ne.symm different]
  · simpa [stop,write,changes] using skips b hb

theorem update (m : Models cap t spec) (slot : probe cap t k = some i) :
    Models cap (write t i k v) (put spec k v) := by
  constructor
  · intro q a h
    by_cases eq : q = k
    · subst q
      have va : v = a := by simpa [put] using h
      exact ⟨i,same_key slot,by simp [write,va]⟩
    · obtain ⟨j,found,value⟩ := m.hit q a (by simpa [put,eq] using h)
      exact ⟨j,other_key slot eq found value⟩
  · intro j q a value
    by_cases eq : q = k
    · simp [put,eq]
    by_cases altered : j = i
    · simp [write,altered,Ne.symm eq] at value
    · simpa [put,eq] using m.live j q a (by simpa [write,altered] using value)

/- Insertion in input order is equivalent to reading the last matching
   record. This specification has no buckets or collision strategy. -/
def lastValue (rows : List Entry) (q : Nat) : Option Nat :=
  (rows.reverse.find? (fun row => row.1 == q)).map Prod.snd

def extend (spec : Spec) (rows : List Entry) : Spec :=
  rows.foldl (fun s row => put s row.1 row.2) spec

theorem last_wins (rows : List Entry) (q : Nat) (s : Spec) :
    extend s rows q = (lastValue rows q).or (s q) := by
  induction rows generalizing s with
  | nil => rfl
  | cons row rest ih =>
    change extend (put s row.1 row.2) rest q = _
    rw [ih]
    unfold lastValue
    rw [List.reverse_cons,List.find?_append,List.find?_singleton]
    cases rest.reverse.find? (fun r => r.1 == q) with
    | some p => rfl
    | none =>
      by_cases h : q = row.1
      · simp [h,put]
      · simp [put,h,Ne.symm h]

theorem build (rows : List Entry) (m : Models cap t spec) (cov : Covered t touched)
    (space : touched.length + rows.length < cap) :
    ∃ t' touched', insertAll cap t rows = some t' ∧
      Models cap t' (extend spec rows) ∧ Covered t' touched' ∧ touched'.length < cap := by
  induction rows generalizing spec t touched with
  | nil => exact ⟨t,touched,rfl,m,cov,by simpa using space⟩
  | cons row rest ih =>
    obtain ⟨k,v⟩ := row
    simp only [List.length_cons] at space
    obtain ⟨i,slot⟩ := terminates (cap:=cap) cov (by omega) k
    obtain ⟨t',xs,done,model,covered,room⟩ :=
      ih (update (v:=v) m slot) (covers_write cov) (by simp only [List.length_cons]; omega)
    exact ⟨t',xs,by simp [insertAll,slot,done],model,covered,room⟩

theorem query (m : Models cap t spec) (cov : Covered t touched)
    (space : touched.length < cap) (k : Nat) :
    ∃ i, i < cap ∧ probe cap t k = some i ∧ t i = (spec k).map (fun v => (k,v)) := by
  cases h : spec k with
  | some a =>
    obtain ⟨i,slot,value⟩ := m.hit k a h
    exact ⟨i,probe_bound slot,slot,value⟩
  | none =>
    obtain ⟨i,slot⟩ := terminates cov space k
    refine ⟨i,probe_bound slot,slot,?_⟩
    cases cell : t i with
    | none => rfl
    | some row =>
      obtain ⟨q,a⟩ := row
      have same := List.find?_some slot
      simp [stop,cell] at same
      subst q
      exact False.elim (m.live i k a cell h)

theorem from_empty (rows : List Entry) (space : rows.length < cap) :
    ∃ t, insertAll cap (fun _ => none) rows = some t ∧
      ∀ k, ∃ i, i < cap ∧ probe cap t k = some i ∧
        t i = (lastValue rows k).map (fun v => (k,v)) := by
  have empty : Models cap (fun _ => none) (fun _ => none) := by
    constructor <;> simp
  obtain ⟨t,xs,done,model,cov,room⟩ :=
    build rows empty (touched:=[]) (by simp [Covered]) (by simpa using space)
  refine ⟨t,done,fun k => ?_⟩
  have found := query model cov room k
  rw [last_wins] at found
  cases e : lastValue rows k <;> rw [e] at found <;> exact found

/- At most eight doublings from 512 slots are needed for a 1 MiB
   input containing sixteen-byte records. -/
def grow (need cap : Nat) : Nat → Nat
  | 0 => cap
  | n+1 => if cap < need then grow need (cap*2) n else cap

theorem capacity (need bits steps : Nat) (fits : need ≤ 2^bits * 2^steps) :
    let size := grow need (2^bits) steps
    need ≤ size ∧ size ≤ 2^bits * 2^steps ∧ ∃ m, size = 2^m := by
  induction steps generalizing bits with
  | zero =>
    simp only [grow,Nat.pow_zero,Nat.mul_one] at *
    exact ⟨fits,Nat.le_refl _,bits,rfl⟩
  | succ n ih =>
    dsimp only [grow]
    split
    · rw [← Nat.pow_succ]
      have eq : 2^bits * 2^(n+1) = 2^(bits+1) * 2^n := by
        rw [← Nat.pow_add,← Nat.pow_add,show bits+(n+1) = bits+1+n by omega]
      rw [eq] at fits ⊢
      exact ih (bits+1) fits
    · have positive := Nat.two_pow_pos (n+1)
      exact ⟨by omega,Nat.le_mul_of_pos_right _ positive,bits,rfl⟩

theorem program (rows : List Entry) (limit : 16 * rows.length ≤ 1048576) :
    let size := grow (2*rows.length) 512 8
    size ≤ 131072 ∧ (∃ m, size = 2^m) ∧
    ∃ t, insertAll size (fun _ => none) rows = some t ∧
      ∀ k, ∃ i, i < size ∧ probe size t k = some i ∧
        t i = (lastValue rows k).map (fun v => (k,v)) := by
  obtain ⟨lower,upper,m,eq⟩ := capacity (2*rows.length) 9 8 (by omega)
  change 2*rows.length ≤ grow _ 512 8 at lower
  change grow _ 512 8 = 2^m at eq
  have pos := Nat.two_pow_pos m
  exact ⟨upper,⟨m,eq⟩,from_empty rows (by omega)⟩

end Probing
