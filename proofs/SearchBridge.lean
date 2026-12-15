import Search

namespace SearchBridge

open Search
abbrev Codes := List Nat

/- A partial match of length k ends at the current input boundary.
   The cap excludes the whole prefix while constructing a failure link. -/
structure Best (p seen : Codes) (cap k : Nat) : Prop where
  fits : k ≤ cap
  matched : p.take k <:+ seen
  max : ∀ j, j ≤ cap → p.take j <:+ seen → j ≤ k

def Link (p : Codes) (k v : Nat) := Best p (p.take k) (k-1) v

abbrev Table := Nat → Nat

def Ready (p : Codes) (table : Table) (ready : Nat) : Prop :=
  ∀ k, 0 < k → k ≤ ready → Link p k (table k)

theorem zero_best (p seen : Codes) : Best p seen 0 0 := by
  exact ⟨Nat.le_refl _, List.nil_suffix, fun _ h _ => h⟩

theorem empty_best (p : Codes) (cap : Nat) (bound : cap ≤ p.length) :
    Best p [] cap 0 := by
  refine ⟨Nat.zero_le _, List.nil_suffix, ?_⟩
  intro j le hit
  have short := hit.length_le
  rw [List.length_take_of_le (Nat.le_trans le bound)] at short
  exact short

theorem extend_iff (p seen : Codes) (j c : Nat) (valid : j < p.length) :
    p.take (j+1) <:+ seen ++ [c] ↔ p.take j <:+ seen ∧ p[j]? = some c := by
  rw [List.take_succ_eq_append_getElem valid, List.getElem?_eq_getElem valid]
  constructor
  · rintro ⟨left, eq⟩
    rw [← List.append_assoc, List.append_singleton_inj] at eq
    exact ⟨⟨left, eq.1⟩, congrArg some eq.2⟩
  · rintro ⟨⟨left, eq⟩, same⟩
    exact ⟨left, by rw [← List.append_assoc, eq, Option.some.inj same]⟩

theorem grow {p seen : Codes} {cap k c : Nat} (h : Best p seen cap k)
    (bound : cap < p.length) (eq : p[k]? = some c) :
    Best p (seen ++ [c]) (cap+1) (k+1) := by
  refine ⟨Nat.succ_le_succ h.fits,
    (extend_iff p seen k c (Nat.lt_of_le_of_lt h.fits bound)).mpr ⟨h.matched, eq⟩, ?_⟩
  intro j le matched
  cases j with
  | zero => exact Nat.zero_le _
  | succ j =>
    have lim := Nat.le_of_succ_le_succ le
    have earlier := (extend_iff p seen j c (Nat.lt_of_le_of_lt lim bound)).mp matched
    exact Nat.succ_le_succ (h.max j lim earlier.1)

theorem skip_mismatch {p seen : Codes} {cap k c : Nat} (h : Best p seen cap k)
    (bound : cap < p.length) (bad : p[k]? ≠ some c) (j : Nat)
    (le : j ≤ cap+1) (matched : p.take j <:+ seen ++ [c]) : j ≤ k := by
  cases j with
  | zero => exact Nat.zero_le _
  | succ j =>
    have lim := Nat.le_of_succ_le_succ le
    have prior := (extend_iff p seen j c (Nat.lt_of_le_of_lt lim bound)).mp matched
    have close := h.max j lim prior.1
    exact Nat.lt_of_le_of_ne close (fun eq => bad (eq ▸ prior.2))

theorem follow {p seen : Codes} {cap k v : Nat} (h : Best p seen cap k)
    (bound : cap < p.length) (link : Link p k v) :
    Best p seen (k-1) v := by
  refine ⟨link.fits, link.matched.trans h.matched, ?_⟩
  intro j le matched
  have short := Nat.le_trans le (Nat.sub_le k 1)
  have full := Nat.le_trans h.fits (Nat.le_of_lt bound)
  exact link.max j le (List.suffix_of_suffix_length_le matched h.matched (by
    rw [List.length_take_of_le (Nat.le_trans short full), List.length_take_of_le full]
    exact short))

theorem widen {p seen : Codes} {cap k c v : Nat} (h : Best p seen cap k)
    (bound : cap < p.length) (bad : p[k]? ≠ some c)
    (small : Best p (seen ++ [c]) k v) : Best p (seen ++ [c]) (cap+1) v := by
  refine ⟨Nat.le_trans small.fits (Nat.le_succ_of_le h.fits), small.matched, ?_⟩
  intro j le matched
  exact small.max j (skip_mismatch h bound bad j le matched) matched

/- Keep the executable lookup structurally recursive. The standard
   optional index pulls propext into closed byte comparisons. -/
def lookup : Codes → Nat → Option Nat
  | [], _ => none
  | c :: _, 0 => some c
  | _ :: rest, k+1 => lookup rest k

theorem lookup_ok (p : Codes) (i : Nat) : lookup p i = p[i]? := by
  induction p generalizing i with
  | nil => simp [lookup]
  | cons c rest ih => cases i <;> simp [lookup, ih]

/- Table index k means fallback[base+k-1]. Each back edge decreases k.
   The zero-fuel branch is proved unreachable at positive k. -/
def advance (p : Codes) (t : Table) (c : Nat) : Nat → Nat → Nat
  | 0, k => if lookup p k = some c then k+1 else 0
  | fuel+1, k =>
    if lookup p k = some c then k+1 else
    if k = 0 then 0 else advance p t c fuel (t k)

theorem advance_best (p seen : Codes) (t : Table) (c ready fuel cap k : Nat)
    (h : Best p seen cap k) (bound : cap < p.length) (valid : Ready p t ready)
    (enough : k ≤ fuel) (cached : k ≤ ready ∨ p[k]? = some c) :
    Best p (seen ++ [c]) (cap+1) (advance p t c fuel k) := by
  induction fuel generalizing cap k with
  | zero =>
    have base := Nat.eq_zero_of_le_zero enough
    subst k
    rw [advance, lookup_ok]
    split
    · exact grow h bound ‹_›
    · exact widen h bound ‹_› (zero_best _ _)
  | succ fuel ih =>
    rw [advance, lookup_ok]
    split
    · exact grow h bound ‹_›
    · rename_i mismatch
      split
      · subst k
        exact widen h bound mismatch (zero_best _ _)
      · rename_i nz
        have available := cached.resolve_right mismatch
        have smaller := valid k (Nat.pos_of_ne_zero nz) available
        have fits := h.fits
        have lt := smaller.fits
        have step := ih (k-1) (t k) (follow h bound smaller) (by omega)
          (by omega) (.inl (by omega))
        rw [Nat.sub_add_cancel (Nat.pos_of_ne_zero nz)] at step
        exact widen h bound mismatch step


structure Cache where
  ready : Nat
  table : Table

def empty : Cache := ⟨0, fun _ => 0⟩

structure Warm (p : Codes) (s : Cache) : Prop where
  zero : s.table 1 = 0
  entries : Ready p s.table s.ready
  size : s.ready ≤ p.length

theorem cold (p : Codes) : Warm p empty :=
  ⟨rfl, fun _ pos le => False.elim (Nat.not_lt_of_ge le pos), Nat.zero_le _⟩

def extendTable (p : Codes) (s : Cache) (i : Nat) : Cache :=
  if i = 0 then ⟨1, s.table⟩ else
  let v := advance p s.table ((lookup p i).getD 0) (s.table i) (s.table i)
  ⟨i+1, fun j => if j = i+1 then v else s.table j⟩

/- Unroll only missing entries. The first computed slot is ready = 1,
   backed by the initial zero in the first fallback word. -/
def prepare (p : Codes) (s : Cache) : Nat → Cache
  | 0 => s
  | i+1 => if i+1 ≤ s.ready then s else extendTable p (prepare p s i) i

theorem next_link (p : Codes) (s : Cache) (i : Nat)
    (warm : Warm p s) (pos : 0 < i) (current : s.ready = i) (bound : i < p.length) :
    Link p (i+1) (advance p s.table (p[i]?.getD 0) (s.table i) (s.table i)) := by
  have prev := warm.entries i pos (Nat.le_of_eq current.symm)
  have step := advance_best p (p.take i) s.table p[i] s.ready (s.table i)
    (i-1) (s.table i) prev (by omega) warm.entries (Nat.le_refl _)
    (.inl (Nat.le_trans prev.fits (by omega)))
  rw [Nat.sub_add_cancel pos] at step
  unfold Link
  rw [List.take_succ_eq_append_getElem bound, List.getElem?_eq_getElem bound]
  exact step

theorem extend_ok (p : Codes) (s : Cache) (i : Nat)
    (warm : Warm p s) (current : s.ready = i) (bound : i < p.length) :
    Warm p (extendTable p s i) ∧ (extendTable p s i).ready = i+1 := by
  by_cases start : i = 0
  · subst start
    rw [extendTable, ite_eq_left rfl]
    refine ⟨⟨warm.zero, ?_, bound⟩, rfl⟩
    intro k pos le
    change k ≤ 1 at le
    have one : k = 1 := by omega
    subst k
    change Link p 1 (s.table 1)
    rw [warm.zero]
    exact zero_best _ _
  · rw [extendTable, ite_eq_right start]
    refine ⟨⟨?_, ?_, bound⟩, rfl⟩
    · dsimp only
      rw [ite_eq_right (show 1 ≠ i+1 by omega)]
      exact warm.zero
    · intro k pos le
      change k ≤ i+1 at le
      dsimp only
      split
      · subst k
        rw [lookup_ok]
        exact next_link p s i warm (Nat.pos_of_ne_zero start) current bound
      · exact warm.entries k pos (by omega)

theorem prepare_ok (p : Codes) (s : Cache) (width : Nat)
    (warm : Warm p s) (bound : width ≤ p.length) :
    Warm p (prepare p s width) ∧ (prepare p s width).ready = max s.ready width := by
  induction width with
  | zero => exact ⟨warm, by simp [prepare]⟩
  | succ i ih =>
    rw [prepare]
    split
    · rename_i old
      exact ⟨warm, (Nat.max_eq_left old).symm⟩
    · rename_i newer
      obtain ⟨prior, size⟩ := ih (by omega)
      rw [Nat.max_eq_right (show s.ready ≤ i+1 by omega)]
      exact extend_ok p _ i prior (by omega) bound

/- The search requests the table up to k only on a mismatch. Any further
   mismatch in the same iteration uses a strictly shorter cached link. -/
def ensure (p : Codes) (s : Cache) (k c : Nat) : Cache :=
  if lookup p k = some c then s else
  if s.ready < k then prepare p s k else s

def step (p : Codes) (s : Cache) (k c : Nat) : Cache × Nat :=
  let filled := ensure p s k c
  (filled, advance p filled.table c k k)

theorem step_ok (p seen : Codes) (s : Cache) (cap k c : Nat)
    (warm : Warm p s) (h : Best p seen cap k) (bound : cap < p.length) :
    Warm p (step p s k c).1 ∧ Best p (seen ++ [c]) (cap+1) (step p s k c).2 := by
  have checked : Warm p (ensure p s k c) ∧
      (k ≤ (ensure p s k c).ready ∨ p[k]? = some c) := by
    rw [ensure, lookup_ok]
    split
    · exact ⟨warm, .inr ‹_›⟩
    · split
      · obtain ⟨ok,size⟩ := prepare_ok p s k warm (Nat.le_trans h.fits (Nat.le_of_lt bound))
        exact ⟨ok, .inl (by omega)⟩
      · exact ⟨warm, .inl (by omega)⟩
  exact ⟨checked.1, advance_best p seen _ c _ k cap k h bound checked.1.entries
    (Nat.le_refl _) checked.2⟩


theorem infix_scan (p data : Codes) : p <:+: data ↔ Search.scan p data = true := by
  rw [Search.scan_spec]
  constructor
  · rintro ⟨a,b,eq⟩
    exact ⟨a,b,by rw [← List.append_assoc]; exact eq.symm⟩
  · rintro ⟨a,b,eq⟩
    exact ⟨a,b,by rw [List.append_assoc]; exact eq.symm⟩

theorem snoc (p seen : Codes) (c : Nat) :
    p <:+: seen ++ [c] ↔ p <:+: seen ∨ p <:+ seen ++ [c] := by
  constructor
  · rintro ⟨a,b,eq⟩
    by_cases done : b = []
    · subst b
      exact .inr ⟨a, by rw [List.append_nil] at eq; exact eq⟩
    · rw [← List.dropLast_concat_getLast done, ← List.append_assoc, List.append_singleton_inj] at eq
      exact .inl ⟨a, _, eq.1⟩
  · rintro (⟨a,b,eq⟩ | suffix)
    · exact ⟨a,b ++ [c],by rw [← List.append_assoc, eq]⟩
    · exact suffix.isInfix

theorem full (p seen : Codes) (k : Nat) (h : Best p seen p.length k) :
    k = p.length ↔ p <:+ seen := by
  constructor
  · intro same
    have hit := h.matched
    rw [same, List.take_length] at hit
    exact hit
  · intro matched
    exact Nat.le_antisymm h.fits (h.max _ (Nat.le_refl _) (by rw [List.take_length]; exact matched))

theorem narrower (p seen : Codes) (k : Nat) (h : Best p seen p.length k)
    (miss : k ≠ p.length) : Best p seen (p.length-1) k := by
  have fits := h.fits
  exact ⟨by omega, h.matched, fun j le => h.max j (by omega)⟩

def walk (p : Codes) : Codes → Cache → Nat → Cache × Bool
  | [], s, _ => (s, false)
  | c :: rest, s, k =>
    let next := step p s k c
    if next.2 = p.length then (next.1,true) else walk p rest next.1 next.2

/- The case-sensitive scanner can jump over a whole run at state zero.
   Skipping also preserves the lazily populated failure table. -/
theorem skip_run (first : Nat) (tail block rest : Codes) (s : Cache)
    (absent : first ∉ block) :
    walk (first :: tail) (block ++ rest) s 0 = walk (first :: tail) rest s 0 := by
  induction block with
  | nil => rfl
  | cons c block ih =>
    simp only [List.mem_cons, not_or] at absent
    have zero : step (first :: tail) s 0 c = (s,0) := by
      have miss : lookup (first :: tail) 0 ≠ some c := fun h => absent.1 (Option.some.inj h)
      have enough : ¬s.ready < 0 := Nat.not_lt_zero _
      unfold step ensure
      rw [ite_eq_right miss, ite_eq_right enough]
      simp only [advance, ite_eq_right miss]
    rw [List.cons_append, walk, zero]
    exact ih absent.2

theorem walk_ok (p seen rest : Codes) (s : Cache) (k : Nat)
    (positive : 0 < p.length) (warm : Warm p s)
    (h : Best p seen (p.length-1) k) (prior : ¬p <:+: seen) :
    Warm p (walk p rest s k).1 ∧ ((walk p rest s k).2 = true ↔ p <:+: seen ++ rest) := by
  induction rest generalizing seen s k with
  | nil => exact ⟨warm, by simp [walk, prior]⟩
  | cons c rest ih =>
    obtain ⟨ok,best⟩ := step_ok p seen s _ k c warm h (by omega)
    rw [Nat.sub_add_cancel positive] at best
    rw [walk]
    split
    · rename_i endMatch
      have suf := (full p _ _ best).mp endMatch
      obtain ⟨left, eq⟩ := suf
      refine ⟨ok, fun _ => ⟨left, rest, ?_⟩, fun _ => rfl⟩
      rw [eq, List.append_assoc]
      rfl
    · rename_i miss
      have still : ¬p <:+: seen ++ [c] := by
        intro hit
        exact miss ((full p _ _ best).mpr (((snoc p seen c).mp hit).resolve_left prior))
      have next := ih (seen ++ [c]) _ _ ok (narrower p _ _ best miss) still
      rw [List.append_assoc] at next
      exact next

def contains (p data : Codes) (s : Cache) : Cache × Bool :=
  if p.length = 0 then (s,true) else
  if data.length < p.length then (s,false) else walk p data s 0

theorem contains_ok (p data : Codes) (s : Cache) (warm : Warm p s) :
    Warm p (contains p data s).1 ∧ (contains p data s).2 = Search.scan p data := by
  suffices Warm p (contains p data s).1 ∧
      ((contains p data s).2 = true ↔ p <:+: data) from
    ⟨this.1, Bool.eq_iff_iff.mpr (this.2.trans (infix_scan p data))⟩
  rw [contains]
  split
  · rename_i zero
    have nil := List.eq_nil_of_length_eq_zero zero
    subst p
    exact ⟨warm, fun _ => ⟨[],data,rfl⟩, fun _ => rfl⟩
  · rename_i pos
    split
    · rename_i long
      exact ⟨warm, fun bad => by contradiction,
        fun hit => False.elim (Nat.not_le.mpr long hit.length_le)⟩
    · exact walk_ok p [] data s 0 (Nat.pos_of_ne_zero pos) warm
        (empty_best _ _ (Nat.sub_le _ _)) (fun hit => pos (Nat.eq_zero_of_le_zero hit.length_le))


/- One independent cache per pattern occurrence. The final operand is
   skipped on an earlier hit, just as in selected(). -/
abbrev Bank := List Cache

def Aligned (fold : Bool) : List Bytes → Bank → Prop
  | [], [] => True
  | p :: ps, s :: ss => Warm (normalize fold p) s ∧ Aligned fold ps ss
  | _, _ => False

def start (ps : List Bytes) : Bank := ps.map (fun _ => empty)

theorem initialized (fold : Bool) (ps : List Bytes) : Aligned fold ps (start ps) := by
  induction ps with
  | nil => trivial
  | cons p ps ih => exact ⟨cold _, ih⟩

def select (fold invert : Bool) (data : Codes) : List Bytes → Bank → Bank × Bool
  | [], ss => (ss, invert)
  | _ :: _, [] => ([], invert)
  | p :: ps, s :: ss =>
    let hit := contains (normalize fold p) data s
    if hit.2 then (hit.1 :: ss, !invert) else
    let rest := select fold invert data ps ss
    (hit.1 :: rest.1, rest.2)

theorem selected (q : Query) (data : Bytes) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    let out := select q.ignoreCase q.invert (normalize q.ignoreCase data) q.patterns ss
    Aligned q.ignoreCase q.patterns out.1 ∧ out.2 = accepts q data := by
  cases q with
  | mk ps fold invert =>
    induction ps generalizing ss with
    | nil =>
      exact ⟨good, by cases invert <;> rfl⟩
    | cons p ps ih =>
      cases ss with
      | nil => contradiction
      | cons s ss =>
        obtain ⟨head, tail⟩ := (show Warm (normalize fold p) s ∧ Aligned fold ps ss from good)
        obtain ⟨valid, eq⟩ := contains_ok _ (normalize fold data) _ head
        obtain ⟨remaining, result⟩ := ih ss tail
        dsimp only [select, accepts, someHit]
        rw [eq]
        split
        · rename_i hit
          exact ⟨⟨valid, tail⟩, by cases invert <;> simp [hit]⟩
        · rename_i miss
          refine ⟨⟨valid, remaining⟩, ?_⟩
          simp only [miss, Bool.false_or]
          exact result

/- Explicit pending bytes represent record[0..size). Each non-LF appends
   one byte. LF emits even an empty record. EOF emits only if size > 0. -/
def load (pending : Bytes) : Bytes → Bytes := fun tail => pending ++ tail

def consume : Bytes → Bytes → (Bytes → List Row) → List Row
  | [], pending, finishRows => finishRows pending
  | c :: rest, pending, finishRows =>
    if c = lf then ⟨pending,true⟩ :: consume rest [] finishRows
    else consume rest (pending ++ [c]) finishRows

theorem consume_span (block rest pending : Bytes) (next : Bytes → List Row)
    (absent : lf ∉ block) :
    consume (block ++ rest) pending next = consume rest (pending ++ block) next := by
  induction block generalizing pending with
  | nil => simp
  | cons c block ih =>
    simp only [List.mem_cons, not_or] at absent
    rw [List.cons_append, consume, ite_eq_right (Ne.symm absent.1), ih _ absent.2]
    simp

def decode : List Bytes → Bytes → List Row
  | [], pending => finish pending
  | part :: parts, pending => consume part pending (decode parts)

theorem consume_ok (part pending : Bytes) (next : Bytes → List Row) (k : Buffer → List Row)
    (after : ∀ buf, next buf = feed [] (load buf) k) :
    consume part pending next = feed part (load pending) k := by
  induction part generalizing pending with
  | nil => exact after pending
  | cons c part ih =>
    rw [consume, feed]
    split
    · rw [ih]
      simp [load]
      rfl
    · rw [ih]
      have append : load (pending ++ [c]) = fun xs => load pending (c :: xs) := by
        funext xs
        simp [load]
      rw [append]

theorem decode_ok (parts : List Bytes) (pending : Bytes) :
    decode parts pending = chunks parts (load pending) := by
  induction parts generalizing pending with
  | nil => simp [decode, chunks, atEnd, load]
  | cons part parts ih => exact consume_ok part pending (decode parts) (fun a => chunks parts a) ih

theorem rows_ok (parts : List Bytes) : decode parts [] = split parts :=
  decode_ok parts []

def limitRows (early : Bool) (ls : List Line) := if early then ls.take 1 else ls

/- Conceptual occurrence trace. Ordinals increment before filtering.
   No output mode ever sees the same occurrence twice. -/
def pass (q : Query) (stop : Bool) : List Row → Nat → Bank → Bank × List Line
  | [], _, ss => (ss,[])
  | row :: rows, ordinal, ss =>
    let next := select q.ignoreCase q.invert (normalize q.ignoreCase row.payload) q.patterns ss
    let here : Line := ⟨ordinal+1,row⟩
    if next.2 && stop then (next.1,[here]) else
    let tail := pass q stop rows (ordinal+1) next.1
    (tail.1, if next.2 then here :: tail.2 else tail.2)

theorem pass_ok (q : Query) (stop : Bool) (rows : List Row) (ordinal : Nat) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    let out := pass q stop rows ordinal ss
    Aligned q.ignoreCase q.patterns out.1 ∧
      out.2 = limitRows stop (keep (matchLine q) (number (ordinal+1) rows)) := by
  induction rows generalizing ordinal ss with
  | nil => exact ⟨good, by cases stop <;> rfl⟩
  | cons row rows ih =>
    obtain ⟨ok, eq⟩ := selected q row.payload ss good
    obtain ⟨valid, later⟩ := ih (ordinal+1) _ ok
    dsimp only [pass, number, keep, matchLine]
    rw [eq]
    by_cases hit : accepts q row.payload = true
    · cases stop
      · simp only [hit, Bool.true_and, Bool.false_eq_true, ite_false, ite_true, limitRows] at later ⊢
        exact ⟨valid, congrArg (List.cons _) later⟩
      · simp only [hit, Bool.true_and, ite_true, limitRows, List.take_succ_cons, List.take_zero]
        exact ⟨ok, trivial⟩
    · simp only [Bool.eq_false_iff.mpr hit, Bool.false_and, Bool.false_eq_true, ite_false]
      exact ⟨valid, later⟩


def oneFile (q : Query) (stop : Bool) (f : Input) (ss : Bank) :=
  pass q stop (decode f.value.parts []) 0 ss

theorem oneFile_ok (q : Query) (stop : Bool) (f : Input) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    Aligned q.ignoreCase q.patterns (oneFile q stop f ss).1 ∧
    (oneFile q stop f ss).2 = limitRows stop (hits q f) := by
  unfold oneFile
  rw [rows_ok]
  exact pass_ok q stop _ 0 ss good

theorem file_witness (q : Query) (stop : Bool) (f : Input) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    (!(oneFile q stop f ss).2.isEmpty) = positive q f := by
  rw [(oneFile_ok q stop f ss good).2, Bool.eq_iff_iff, positive_spec]
  cases hits q f <;> cases stop <;> simp [limitRows]

theorem all_chunks (q : Query) (stop : Bool) (f g : Input) (a b : Bank)
    (ha : Aligned q.ignoreCase q.patterns a) (hb : Aligned q.ignoreCase q.patterns b)
    (same : flatten f.value.parts = flatten g.value.parts) :
    (oneFile q stop f a).2 = (oneFile q stop g b).2 := by
  rw [(oneFile_ok _ _ _ _ ha).2, (oneFile_ok _ _ _ _ hb).2, law008_chunks _ _ _ same]

theorem counted (q : Query) (f : Input) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    (oneFile q false f ss).2.length = count q f := by
  rw [(oneFile_ok _ _ _ _ good).2, law010_count]
  rfl

def frames (flags : Flags) (f : Input) (ls : List Line) : List Frame :=
  if flags.quiet then [] else
  if flags.names then (if !ls.isEmpty then [filename f] else []) else
  if flags.counts then [.total (filePrefix flags f) ls.length] else
  ls.map (fun l => render flags (f,l))

/-- Only numbered record output observes ordinals. Clearing the
    hidden positions preserves the frames, their count and existence. -/
def visibleOrdinal (flags : Flags) :=
  flags.numbered && !(flags.quiet || flags.names || flags.counts)

def track (flags : Flags) (n : Nat) :=
  if visibleOrdinal flags then n else 0

theorem visible_frames (flags : Flags) (f : Input) (ls : List Line) :
    let kept := ls.map fun l => { l with ordinal := track flags l.ordinal }
    frames flags f kept = frames flags f ls ∧
      kept.length = ls.length ∧ kept.isEmpty = ls.isEmpty := by
  rcases flags with ⟨q,l,c,n,h⟩
  cases q <;> cases l <;> cases c <;> cases n <;>
    simp [frames, render, filePrefix, track, visibleOrdinal, Function.comp_def]

theorem track_add (flags : Flags) (n skip : Nat) :
    track flags (n + skip) =
      if visibleOrdinal flags then track flags n + skip else track flags n := by
  unfold track
  cases visibleOrdinal flags <;> rfl

def files (flags : Flags) (q : Query) : List Input → Bank → Bool × List Frame
  | [], _ => (false,[])
  | f :: fs, ss =>
    let current := oneFile q (flags.quiet || flags.names) f ss
    let found := !current.2.isEmpty
    if flags.quiet && found then (true,[]) else
    let rest := files flags q fs current.1
    (found || rest.1, frames flags f current.2 ++ rest.2)

def expected (flags : Flags) (q : Query) (fs : List Input) : List Frame :=
  if flags.quiet then [] else
  if flags.names then (keep (positive q) fs).map filename else
  if flags.counts then fs.map (fun f => .total (filePrefix flags f) (count q f)) else
  (collect q fs).map (render flags)

theorem attach_rows (flags : Flags) (f : Input) (ls : List Line) (tail : List Record) :
    (attach f ls tail).map (render flags) =
      ls.map (fun l => render flags (f,l)) ++ tail.map (render flags) := by
  induction ls with
  | nil => rfl
  | cons l ls ih => simp [attach, ih]

theorem expected_cons (flags : Flags) (q : Query) (f : Input) (fs : List Input) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    frames flags f (oneFile q (flags.quiet || flags.names) f ss).2 ++ expected flags q fs =
      expected flags q (f :: fs) := by
  unfold expected frames
  rw [file_witness _ _ _ _ good]
  cases quiet : flags.quiet
  · cases names : flags.names
    · rw [Bool.false_or, (oneFile_ok _ _ _ _ good).2]
      cases flags.counts <;> simp [collect, limitRows, attach_rows, law010_count]
    · cases pos : positive q f <;> simp [keep, pos]
  · rfl

theorem files_ok (flags : Flags) (q : Query) (fs : List Input) (ss : Bank)
    (good : Aligned q.ignoreCase q.patterns ss) :
    files flags q fs ss = (anyFile q fs, expected flags q fs) := by
  induction fs generalizing ss with
  | nil =>
    unfold expected
    cases flags.quiet <;> cases flags.names <;> cases flags.counts <;> rfl
  | cons f fs ih =>
    have head := oneFile_ok q (flags.quiet || flags.names) f ss good
    rw [files]
    dsimp only
    rw [file_witness _ _ _ _ good]
    split
    · rename_i first
      have both := Bool.and_eq_true _ _ |>.mp first
      simp [expected, anyFile, someHit, both.1, both.2]
    · rw [ih _ head.1]
      exact congrArg (fun output => (positive q f || anyFile q fs,output))
        (expected_cons flags q f fs ss good)

def run (flags : Flags) (q : Query) (ops : List Operand) : Reply :=
  let out := files flags q (number 1 ops) (start q.patterns)
  ⟨if out.1 then 0 else 1, out.2⟩

theorem refinement (flags : Flags) (q : Query) (ops : List Operand) (cap : Nat)
    (fit : ∀ f, f ∈ number 1 ops → (hits q f).length ≤ cap) :
    run flags q ops = report flags q ops cap := by
  have no : overflow q cap (number 1 ops) ≠ true := by
    intro fail
    obtain ⟨f, present, big⟩ := (overflow_spec _ _ _).mp fail
    exact Nat.not_lt_of_ge (fit f present) big
  unfold run
  rw [files_ok _ _ _ _ (initialized _ _)]
  unfold expected report
  cases flags.quiet <;> cases flags.names <;> cases flags.counts <;>
    simp [status, no, listed, search]


/- Ordinal and hit count each increment by one. The checked arithmetic
   path must fail at the first increment that would exceed the cap. -/
def bump (cap : Nat) : Nat → Nat → Option Nat
  | 0, n => some n
  | k+1, n => if n < cap then bump cap k (n+1) else none

theorem increment (cap k n : Nat) (initial : n ≤ cap) :
    bump cap k n = if n+k ≤ cap then some (n+k) else none := by
  induction k generalizing n with
  | zero => simp [bump, initial]
  | succ k ih =>
    rw [bump]
    split
    · rename_i room
      rw [ih _ room, Nat.succ_add]
      rfl
    · rename_i full
      rw [ite_eq_right (show ¬n + (k+1) ≤ cap by omega)]

theorem bounded_hits (q : Query) (f : Input) (ss : Bank) (cap : Nat)
    (good : Aligned q.ignoreCase q.patterns ss) :
    bump cap (oneFile q false f ss).2.length 0 =
      if (hits q f).length ≤ cap then some (hits q f).length else none := by
  rw [counted _ _ _ good, law010_count, increment _ _ _ (Nat.zero_le _), Nat.zero_add]

theorem ordinal_limit (parts : List Bytes) (cap : Nat) :
    bump cap (decode parts []).length 0 = none ↔ cap < (split parts).length := by
  rw [rows_ok, increment _ _ _ (Nat.zero_le _), Nat.zero_add]
  split <;> simp_all

/- The runtime converts the remainder to ASCII and writes digits from the
   end of a scratch buffer backwards. This model lists those digits in
   store order before reversing them to get the observable output. -/
def digit (n : Nat) := BitVec.ofNat 8 (48 + n%10)

def digitsRev : Nat → Nat → Bytes
  | 0, n => [digit n]
  | fuel+1, n => if n < 10 then [digit n] else digit n :: digitsRev fuel (n/10)

def digits (n : Nat) := (digitsRev n n).reverse

def decodeRev : Bytes → Nat
  | [] => 0
  | x :: xs => (x.toNat - 48) + 10 * decodeRev xs

theorem digit_ascii (n : Nat) :
    (digit n).toNat = 48 + n%10 ∧ 48 ≤ (digit n).toNat ∧ (digit n).toNat ≤ 57 := by
  simp only [digit, BitVec.toNat_ofNat]
  change (48 + n % 10) % 256 = _ ∧ 48 ≤ (48 + n % 10) % 256 ∧ (48 + n % 10) % 256 ≤ 57
  have bound : n%10 ≤ 9 := Nat.le_of_lt_succ (Nat.mod_lt n (by decide))
  have high : 48+n%10 ≤ 57 := Nat.add_le_add_left bound 48
  rw [Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt high (by decide : 57 < 256))]
  exact ⟨rfl, Nat.le_add_right _ _, high⟩

theorem decimal (fuel n : Nat) (bound : n ≤ fuel) :
    decodeRev (digitsRev fuel n) = n := by
  induction fuel generalizing n with
  | zero => have : n = 0 := by omega
            subst n
            rfl
  | succ fuel ih =>
    rw [digitsRev]
    split
    · rw [decodeRev, decodeRev, (digit_ascii n).1]
      omega
    · rw [decodeRev, (digit_ascii n).1, ih _ (by omega)]
      omega

theorem decimal_unique (n m : Nat) (eq : digits n = digits m) : n = m := by
  have same := congrArg List.reverse eq
  simp only [digits, List.reverse_reverse] at same
  exact (decimal n n (Nat.le_refl _)).symm.trans
    ((congrArg decodeRev same).trans (decimal m m (Nat.le_refl _)))

def nameBytes : Option Bytes → Bytes
  | none => []
  | some name => name ++ [58]

def ordinalBytes : Option Nat → Bytes
  | none => []
  | some n => digits n ++ [58]

def frameBytes : Frame → Bytes
  | .row name line body => nameBytes name ++ ordinalBytes line ++ body
  | .file nameLF => nameLF
  | .total name n => nameBytes name ++ digits n ++ [lf]

def wire (r : Reply) := (r.status, r.output.flatMap frameBytes)

/- A full queue is drained before the next frame. An oversize frame
   goes straight to the sink. A read boundary can force a flush too. -/
def batch (cap : Nat) : Bytes → List Bytes → Bytes
  | pending, [] => pending
  | pending, row :: rest =>
    if cap < pending.length + row.length then
      if cap < row.length then pending ++ row ++ batch cap [] rest
      else pending ++ batch cap row rest
    else batch cap (pending ++ row) rest

theorem batch_ok (cap : Nat) (pending : Bytes) (rows : List Bytes) :
    batch cap pending rows = pending ++ rows.flatten := by
  induction rows generalizing pending with
  | nil => simp [batch]
  | cons row rows ih =>
    rw [batch]
    split
    · split <;> simp [ih]
    · simp [ih]

theorem flush_ok (cap : Nat) (pending : Bytes) (rows : List Bytes) :
    batch cap pending rows = pending ++ batch cap [] rows := by
  simp [batch_ok]

theorem wire_refinement (flags : Flags) (q : Query) (ops : List Operand) (cap : Nat)
    (fit : ∀ f, f ∈ number 1 ops → (hits q f).length ≤ cap) :
    wire (run flags q ops) = wire (report flags q ops cap) :=
  congrArg wire (refinement flags q ops cap fit)

theorem status_ok (flags : Flags) (q : Query) (ops : List Operand) :
    ((run flags q ops).status = 0 ↔ ∃ r, Witness q ops r) ∧
    ((run flags q ops).status = 1 ↔ ∀ r, ¬Witness q ops r) := by
  unfold run
  rw [files_ok _ _ _ _ (initialized _ _)]
  exact law010_status _ _


/- The execution probe reports one ready count followed by exactly that
   pattern's initialized links after each operand. -/
def snapshot (s : Cache) : List Nat :=
  s.ready :: (List.range s.ready).map (fun i => s.table (i+1))

def observed (q : Query) : List Input → Bank → List (List Nat)
  | [], _ => []
  | f :: fs, ss =>
    let out := oneFile q false f ss
    out.1.map snapshot ++ observed q fs out.1

def traces (q : Query) (ops : List Operand) :=
  observed q (number 1 ops) (start q.patterns)

theorem trace_bound (p : Codes) (s : Cache) (ok : Warm p s) :
    (snapshot s).length = s.ready+1 ∧
    ∀ k, 0 < k → k ≤ s.ready → s.table k < k := by
  refine ⟨by simp [snapshot], ?_⟩
  intro k pos le
  have proper := (ok.entries k pos le).fits
  omega

#print axioms zero_best
#print axioms lookup_ok
#print axioms empty_best
#print axioms extend_iff
#print axioms grow
#print axioms skip_mismatch
#print axioms follow
#print axioms widen
#print axioms advance_best
#print axioms cold
#print axioms next_link
#print axioms extend_ok
#print axioms prepare_ok
#print axioms step_ok
#print axioms skip_run
#print axioms consume_span
#print axioms batch_ok
#print axioms flush_ok
#print axioms infix_scan
#print axioms snoc
#print axioms full
#print axioms narrower
#print axioms walk_ok
#print axioms contains_ok
#print axioms initialized
#print axioms selected
#print axioms consume_ok
#print axioms decode_ok
#print axioms rows_ok
#print axioms pass_ok
#print axioms oneFile_ok
#print axioms file_witness
#print axioms all_chunks
#print axioms counted
#print axioms attach_rows
#print axioms expected_cons
#print axioms files_ok
#print axioms refinement
#print axioms increment
#print axioms bounded_hits
#print axioms ordinal_limit
#print axioms digit_ascii
#print axioms decimal
#print axioms decimal_unique
#print axioms wire_refinement
#print axioms status_ok
#print axioms trace_bound
end SearchBridge
