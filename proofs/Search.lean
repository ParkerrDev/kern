import Init

namespace Search

abbrev Byte := BitVec 8
abbrev Bytes := List Byte
def lf : Byte := 10

structure Query where
  patterns : List Bytes
  ignoreCase : Bool
  invert : Bool

def code (ignore : Bool) (b : Byte) : Nat :=
  if ignore then
    if 65 ≤ b.toNat ∧ b.toNat ≤ 90 then b.toNat + 32 else b.toNat
  else b.toNat

def normalize (ignore : Bool) : Bytes → List Nat
  | [] => []
  | b :: rest => code ignore b :: normalize ignore rest

def Matches (q : Query) (data : Bytes) : Prop :=
  ∃ p, p ∈ q.patterns ∧ ∃ before after,
    normalize q.ignoreCase data = before ++ (normalize q.ignoreCase p ++ after)

def Selected (q : Query) (data : Bytes) : Prop :=
  if q.invert then ¬Matches q data else Matches q data

def begins : List Nat → List Nat → Bool
  | [], _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys => if x = y then begins xs ys else false

def scan (p : List Nat) : List Nat → Bool
  | [] => begins p []
  | b :: rest => begins p (b :: rest) || scan p rest

def someHit {α : Type} (f : α → Bool) : List α → Bool
  | [] => false
  | x :: xs => f x || someHit f xs

def accepts (q : Query) (data : Bytes) : Bool :=
  let hit := someHit (fun p => scan (normalize q.ignoreCase p)
    (normalize q.ignoreCase data)) q.patterns
  if q.invert then !hit else hit

theorem memCons {α : Type} (x a : α) (xs : List α) :
    x ∈ (a :: xs) ↔ x = a ∨ x ∈ xs := by
  constructor
  · intro h
    cases h with
    | head => exact Or.inl rfl
    | tail _ t => exact Or.inr t
  · rintro (rfl | inTail)
    · exact .head _
    · exact .tail _ inTail

theorem orTrue (a b : Bool) : (a || b) = true ↔ a = true ∨ b = true := by
  cases a <;> cases b <;> decide

theorem someHit_spec {α : Type} (f : α → Bool) (xs : List α) :
    someHit f xs = true ↔ ∃ x, x ∈ xs ∧ f x = true := by
  induction xs with
  | nil =>
    constructor
    · intro bad
      cases bad
    · rintro ⟨x, h, _⟩
      cases h
  | cons a xs ih =>
    constructor
    · intro h
      cases (orTrue _ _).mp h with
      | inl yes => exact ⟨a, .head _, yes⟩
      | inr later =>
        obtain ⟨x, found, hit⟩ := ih.mp later
        exact ⟨x, .tail _ found, hit⟩
    · rintro ⟨x, found, yes⟩
      apply (orTrue (f a) (someHit f xs)).mpr
      cases found with
      | head => exact .inl yes
      | tail _ t => exact .inr (ih.mpr ⟨x, t, yes⟩)

theorem begins_spec (p data : List Nat) :
    begins p data = true ↔ ∃ suffix, data = p ++ suffix := by
  induction p generalizing data with
  | nil => exact ⟨fun _ => ⟨data, rfl⟩, fun _ => rfl⟩
  | cons x p ih =>
    cases data with
    | nil =>
      constructor
      · intro bad
        cases bad
      · rintro ⟨suffix, bad⟩
        cases bad
    | cons y tail =>
      constructor
      · intro h
        rw [begins] at h
        by_cases eq : x = y
        · rw [ite_eq_left eq] at h
          obtain ⟨suffix, rest⟩ := (ih tail).mp h
          subst y
          exact ⟨suffix, congrArg (List.cons x) rest⟩
        · rw [ite_eq_right eq] at h
          cases h
      · rintro ⟨suffix, eq⟩
        change y :: tail = x :: (p ++ suffix) at eq
        obtain ⟨rfl, same⟩ := List.cons.inj eq
        rw [begins, ite_eq_left rfl]
        exact (ih tail).mpr ⟨suffix, same⟩

theorem scan_spec (p data : List Nat) :
    scan p data = true ↔ ∃ before after, data = before ++ (p ++ after) := by
  induction data with
  | nil =>
    constructor
    · intro yes
      obtain ⟨tail, h⟩ := (begins_spec p []).mp yes
      exact ⟨[], tail, h⟩
    · rintro ⟨before, after, eq⟩
      cases before with
      | nil => exact (begins_spec p []).mpr ⟨after, eq⟩
      | cons => cases eq
  | cons a data ih =>
    constructor
    · intro h
      cases (orTrue _ _).mp h with
      | inl first =>
        obtain ⟨after, eq⟩ := (begins_spec p (a :: data)).mp first
        exact ⟨[], after, eq⟩
      | inr later =>
        obtain ⟨before, after, eq⟩ := ih.mp later
        exact ⟨a :: before, after, congrArg (List.cons a) eq⟩
    · rintro ⟨before, after, eq⟩
      apply (orTrue (begins p (a :: data)) (scan p data)).mpr
      cases before with
      | nil => exact .inl ((begins_spec p (a :: data)).mpr ⟨after, eq⟩)
      | cons b rest =>
        change a :: data = b :: (rest ++ (p ++ after)) at eq
        exact .inr (ih.mpr ⟨rest, after, (List.cons.inj eq).2⟩)

theorem switch_spec (invert hit : Bool) (P : Prop) (eq : hit = true ↔ P) :
    (if invert then !hit else hit) = true ↔ (if invert then ¬P else P) := by
  cases invert with
  | false => exact eq
  | true =>
    cases hit with
    | false =>
      constructor
      · intro _ h
        cases (eq.mpr h)
      · exact fun _ => rfl
    | true =>
      constructor
      · intro h
        cases h
      · exact fun h => False.elim (h (eq.mp rfl))

theorem accepts_spec (q : Query) (data : Bytes) :
    accepts q data = true ↔ Selected q data := by
  unfold accepts Selected
  apply switch_spec
  constructor
  · intro yes
    obtain ⟨p, hp, found⟩ := (someHit_spec _ _).mp yes
    exact ⟨p, hp, (scan_spec _ _).mp found⟩
  · rintro ⟨p, hp, h⟩
    exact (someHit_spec _ _).mpr ⟨p, hp, (scan_spec _ _).mpr h⟩

/- LF framing. The specification gives a whole-input relation and the
   executable decoder keeps a partial record across arbitrary chunks. -/
structure Row where
  payload : Bytes
  terminated : Bool
  deriving DecidableEq

def Clean (p : Bytes) := lf ∉ p

inductive Reads : Bytes → List Row → Prop where
  | empty : Reads [] []
  | last {p} (nonempty : p ≠ []) (clean : Clean p) : Reads p [⟨p, false⟩]
  | next {p raw rows} (clean : Clean p) (rest : Reads raw rows) :
      Reads (p ++ (lf :: raw)) (⟨p, true⟩ :: rows)

abbrev Buffer := Bytes → Bytes

def finish : Bytes → List Row
  | [] => []
  | x :: xs => [⟨x :: xs, false⟩]

def atEnd (acc : Buffer) : List Row := finish (acc [])

def feed : Bytes → Buffer → (Buffer → List Row) → List Row
  | [], acc, k => k acc
  | b :: bs, acc, k =>
    if b = lf then ⟨acc [], true⟩ :: feed bs id k
    else feed bs (fun xs => acc (b :: xs)) k

def chunks : List Bytes → Buffer → List Row
  | [], acc => atEnd acc
  | b :: bs, acc => feed b acc (fun left => chunks bs left)

def split (parts : List Bytes) := chunks parts id

def patternFile (parts : List Bytes) := (split parts).map Row.payload

def flatten : List Bytes → Bytes
  | [] => []
  | b :: bs => b ++ flatten bs

theorem feed_append (bs tail : Bytes) (k : Buffer → List Row)
    (ok : ∀ acc, k acc = feed tail acc atEnd) (acc : Buffer) :
    feed bs acc k = feed (bs ++ tail) acc atEnd := by
  induction bs generalizing acc with
  | nil => exact ok acc
  | cons b bs ih =>
    change feed (b :: bs) acc k = feed (b :: (bs ++ tail)) acc atEnd
    unfold feed
    by_cases eq : b = lf
    · rw [ite_eq_left eq, ite_eq_left eq, ih]
    · rw [ite_eq_right eq, ite_eq_right eq, ih]

theorem chunks_flatten (parts : List Bytes) (acc : Buffer) :
    chunks parts acc = feed (flatten parts) acc atEnd := by
  induction parts generalizing acc with
  | nil => rfl
  | cons b bs ih => exact feed_append b (flatten bs) (fun left => chunks bs left) ih acc

theorem cleanAdd (p : Bytes) (b : Byte) (clean : Clean p) (ne : b ≠ lf) :
    Clean (p ++ [b]) := by
  induction p with
  | nil =>
    intro found
    cases (memCons _ _ _).mp found with
    | inl eq => exact ne eq.symm
    | inr bad => cases bad
  | cons a p ih =>
    intro found
    cases (memCons lf a (p ++ [b])).mp found with
    | inl eq => exact clean ((memCons _ _ _).mpr (.inl eq))
    | inr t => exact ih (fun f => clean (.tail a f)) t

def Valid (acc : Buffer) := ∀ x y : Bytes, acc (x ++ y) = acc x ++ y

theorem feed_sound (raw : Bytes) (acc : Buffer) (ok : Valid acc)
    (clean : Clean (acc [])) : Reads (acc raw) (feed raw acc atEnd) := by
  induction raw generalizing acc with
  | nil =>
    change Reads (acc []) (finish (acc []))
    cases hx : acc [] with
    | nil => exact .empty
    | cons b bs =>
      rw [hx] at clean
      exact .last (fun bad => by cases bad) clean
  | cons b raw ih =>
    rw [feed]
    by_cases eq : b = lf
    · subst b
      have decomp : acc (lf :: raw) = acc [] ++ (lf :: raw) := ok [] _
      rw [ite_eq_left rfl, decomp]
      exact .next clean (ih id (fun _ _ => rfl) (fun h => by cases h))
    · rw [ite_eq_right eq]
      have decomp : acc [b] = acc [] ++ [b] := ok [] _
      have left : Clean (acc [b]) := by
        rw [decomp]
        exact cleanAdd _ _ clean eq
      exact ih (fun xs => acc (b :: xs)) (fun x y => ok (b :: x) y) left

theorem skipClean (p : Bytes) (clean : Clean p) (raw : Bytes) (acc : Buffer) :
    ∃ left, feed (p ++ raw) acc atEnd = feed raw left atEnd ∧ left [] = acc p := by
  induction p generalizing acc with
  | nil => exact ⟨acc, rfl, rfl⟩
  | cons b p ih =>
    have ne : b ≠ lf := by
      intro eq
      subst b
      exact clean (.head _)
    change ∃ left, feed (b :: (p ++ raw)) acc atEnd = feed raw left atEnd ∧ _
    rw [feed, ite_eq_right ne]
    exact ih (fun f => clean (.tail b f)) (fun xs => acc (b :: xs))

theorem appendEmpty {α : Type} (xs : List α) : xs ++ [] = xs := by
  induction xs with
  | nil => rfl
  | cons b _ ih => exact congrArg (List.cons b) ih

theorem reads_complete {raw : Bytes} {rows : List Row} (h : Reads raw rows) :
    feed raw id atEnd = rows := by
  induction h with
  | empty => rfl
  | @last p ne clean =>
    obtain ⟨left, eq, buf⟩ := skipClean p clean [] id
    rw [appendEmpty] at eq
    rw [eq]
    change finish (left []) = [⟨p, false⟩]
    change left [] = p at buf
    rw [buf]
    cases p with
    | nil => exact False.elim (ne rfl)
    | cons => rfl
  | @next p raw rows clean _ ih =>
    obtain ⟨left, eq, buf⟩ := skipClean p clean (lf :: raw) id
    rw [eq, feed, ite_eq_left rfl, buf, ih]
    rfl

theorem split_spec (parts : List Bytes) (rows : List Row) :
    split parts = rows ↔ Reads (flatten parts) rows := by
  constructor
  · intro h
    subst rows
    unfold split
    rw [chunks_flatten]
    exact feed_sound _ id (fun _ _ => rfl) (fun bad => by cases bad)
  · intro h
    exact (chunks_flatten parts id).trans (reads_complete h)

theorem split_chunks {a b : List Bytes} (eq : flatten a = flatten b) :
    split a = split b := by
  unfold split
  rw [chunks_flatten a, chunks_flatten b, eq]

/- An occurrence is specified by positions in lists, independently of
   how the executable collector numbers, filters or concatenates rows. -/
structure Mark (α : Type) where
  ordinal : Nat
  value : α
  deriving DecidableEq

structure Operand where
  name : Bytes
  parts : List Bytes
  deriving DecidableEq

abbrev Input := Mark Operand
abbrev Line := Mark Row
abbrev Record := Input × Line

def Position {α : Type} (xs : List α) (item : Mark α) (start : Nat := 1) : Prop :=
  ∃ front back, xs = front ++ (item.value :: back) ∧ item.ordinal = start + front.length

def Occurs (ops : List Operand) (r : Record) : Prop :=
  Position ops r.1 ∧ ∃ rows, Reads (flatten r.1.value.parts) rows ∧ Position rows r.2

def number {α : Type} : Nat → List α → List (Mark α)
  | _, [] => []
  | n, x :: xs => ⟨n, x⟩ :: number (n + 1) xs

theorem number_spec {α : Type} (xs : List α) (item : Mark α) (start : Nat) :
    item ∈ number start xs ↔ Position xs item start := by
  induction xs generalizing start with
  | nil =>
    constructor
    · intro h
      cases h
    · rintro ⟨front, back, eq, _⟩
      cases front <;> cases eq
  | cons x xs ih =>
    constructor
    · intro h
      cases (memCons _ ⟨start, x⟩ (number (start + 1) xs)).mp h with
      | inl eq =>
        subst item
        exact ⟨[], xs, rfl, rfl⟩
      | inr tail =>
        obtain ⟨front, back, eq, pos⟩ := (ih (start + 1)).mp tail
        refine ⟨x :: front, back, congrArg (List.cons x) eq, ?_⟩
        change item.ordinal = start + (front.length + 1)
        rw [pos, Nat.succ_add]
        rfl
    · rintro ⟨front, back, eq, pos⟩
      cases front with
      | nil =>
        obtain ⟨rfl, rfl⟩ := List.cons.inj eq
        cases item with
        | mk i val =>
          change i = start at pos
          subst i
          exact .head _
      | cons a front =>
        apply List.Mem.tail
        refine (ih (start + 1)).mpr ⟨front, back, (List.cons.inj eq).2, ?_⟩
        rw [Nat.succ_add]
        exact pos

def keep {α : Type} (f : α → Bool) : List α → List α
  | [] => []
  | x :: xs => if f x then x :: keep f xs else keep f xs

theorem keep_spec {α : Type} (f : α → Bool) (xs : List α) (x : α) :
    x ∈ keep f xs ↔ x ∈ xs ∧ f x = true := by
  induction xs with
  | nil => exact ⟨fun h => (by cases h), fun h => h.1⟩
  | cons a xs ih =>
    rw [keep]
    by_cases eq : f a = true
    · rw [ite_eq_left eq]
      constructor
      · intro h
        cases h with
        | head => exact ⟨.head _, eq⟩
        | tail _ t => exact ⟨.tail _ (ih.mp t).1, (ih.mp t).2⟩
      · rintro ⟨h, yes⟩
        cases h with
        | head => exact .head _
        | tail _ t => exact .tail _ (ih.mpr ⟨t, yes⟩)
    · rw [ite_eq_right eq]
      constructor
      · intro h
        exact ⟨.tail _ (ih.mp h).1, (ih.mp h).2⟩
      · rintro ⟨h, yes⟩
        cases h with
        | head => exact False.elim (eq yes)
        | tail _ t => exact ih.mpr ⟨t, yes⟩

def lines (f : Input) := number 1 (split f.value.parts)
def matchLine (q : Query) (l : Line) := accepts q l.value.payload
def hits (q : Query) (f : Input) := keep (matchLine q) (lines f)

def attach (f : Input) : List Line → List Record → List Record
  | [], rest => rest
  | l :: ls, rest => (f, l) :: attach f ls rest

def collect (q : Query) : List Input → List Record
  | [] => []
  | f :: fs => attach f (hits q f) (collect q fs)

def search (q : Query) (ops : List Operand) := collect q (number 1 ops)

theorem attach_spec (f : Input) (ls : List Line) (rest : List Record) (r : Record) :
    r ∈ attach f ls rest ↔ (r.1 = f ∧ r.2 ∈ ls) ∨ r ∈ rest := by
  induction ls with
  | nil =>
    constructor
    · exact fun h => .inr h
    · rintro (⟨_, bad⟩ | h)
      · cases bad
      · exact h
  | cons l ls ih =>
    constructor
    · intro h
      cases h with
      | head => exact .inl ⟨rfl, .head _⟩
      | tail _ t =>
        cases ih.mp t with
        | inl yes => exact .inl ⟨yes.1, .tail _ yes.2⟩
        | inr later => exact .inr later
    · rintro (⟨eq, m⟩ | later)
      · subst f
        cases (memCons _ _ _).mp m with
        | inl h =>
          subst l
          exact .head _
        | inr t => exact .tail _ (ih.mpr (.inl ⟨rfl, t⟩))
      · exact .tail _ (ih.mpr (.inr later))

theorem collect_spec (q : Query) (files : List Input) (r : Record) :
    r ∈ collect q files ↔ r.1 ∈ files ∧ r.2 ∈ hits q r.1 := by
  induction files with
  | nil =>
    constructor
    · intro bad
      cases bad
    · rintro ⟨bad, _⟩
      cases bad
  | cons f fs ih =>
    constructor
    · intro h
      cases (attach_spec f (hits q f) (collect q fs) r).mp h with
      | inl here =>
        obtain ⟨eq, yes⟩ := here
        subst f
        exact ⟨.head _, yes⟩
      | inr later => exact ⟨.tail _ (ih.mp later).1, (ih.mp later).2⟩
    · rintro ⟨m, yes⟩
      apply (attach_spec f (hits q f) (collect q fs) r).mpr
      cases (memCons _ _ _).mp m with
      | inl eq =>
        subst f
        exact .inl ⟨rfl, yes⟩
      | inr t => exact .inr (ih.mpr ⟨t, yes⟩)

theorem hits_spec (q : Query) (f : Input) (l : Line) :
    l ∈ hits q f ↔ (∃ rows, Reads (flatten f.value.parts) rows ∧ Position rows l) ∧
      Selected q l.value.payload := by
  constructor
  · intro m
    obtain ⟨source, yes⟩ := (keep_spec (matchLine q) (lines f) l).mp m
    exact ⟨⟨_, (split_spec _ _).mp rfl, (number_spec _ _ _).mp source⟩,
      (accepts_spec _ _).mp yes⟩
  · rintro ⟨⟨rows, parsed, pos⟩, yes⟩
    have eq := (split_spec f.value.parts rows).mpr parsed
    subst rows
    exact (keep_spec (matchLine q) (lines f) l).mpr
      ⟨(number_spec _ _ _).mpr pos, (accepts_spec _ _).mpr yes⟩

theorem law007_sound (q : Query) (ops : List Operand) (r : Record)
    (h : r ∈ search q ops) : Occurs ops r ∧ Selected q r.2.value.payload := by
  obtain ⟨f, l⟩ := (collect_spec q (number 1 ops) r).mp h
  obtain ⟨row, yes⟩ := (hits_spec _ _ _).mp l
  exact ⟨⟨(number_spec _ _ _).mp f, row⟩, yes⟩

theorem law008_chunks (q : Query) (f g : Input)
    (same : flatten f.value.parts = flatten g.value.parts) :
    hits q f = hits q g := by
  unfold hits lines
  rw [split_chunks same]

theorem law008_complete (q : Query) (ops : List Operand) (r : Record)
    (occ : Occurs ops r) (yes : Selected q r.2.value.payload) : r ∈ search q ops := by
  exact (collect_spec _ _ _).mpr ⟨(number_spec _ _ _).mpr occ.1,
    (hits_spec _ _ _).mpr ⟨occ.2, yes⟩⟩

def Strict {α : Type} (rel : α → α → Prop) : List α → Prop
  | [] => True
  | x :: rest => (∀ y, y ∈ rest → rel x y) ∧ Strict rel rest

def earlier {α : Type} (x y : Mark α) := x.ordinal < y.ordinal

def lex (r s : Record) :=
  earlier r.1 s.1 ∨ (r.1.ordinal = s.1.ordinal ∧ earlier r.2 s.2)

theorem strictNumber {α : Type} (xs : List α) (n : Nat) :
    Strict earlier (number n xs) := by
  induction xs generalizing n with
  | nil => trivial
  | cons x xs ih =>
    refine ⟨?_, ih (n + 1)⟩
    intro y hy
    obtain ⟨front, _, _, pos⟩ := (number_spec xs y (n + 1)).mp hy
    change n < y.ordinal
    rw [pos]
    exact Nat.le_add_right (n + 1) front.length

theorem strictKeep {α : Type} (rel : α → α → Prop) (f : α → Bool) (xs : List α)
    (h : Strict rel xs) : Strict rel (keep f xs) := by
  induction xs with
  | nil => trivial
  | cons x xs ih =>
    rw [keep]
    by_cases eq : f x = true
    · rw [ite_eq_left eq]
      exact ⟨fun y hy => h.1 y ((keep_spec _ _ _).mp hy).1, ih h.2⟩
    · rw [ite_eq_right eq]
      exact ih h.2

theorem strictAttach (f : Input) (ls : List Line) (rest : List Record)
    (rows : Strict earlier ls) (tail : Strict lex rest)
    (sep : ∀ s, s ∈ rest → earlier f s.1) : Strict lex (attach f ls rest) := by
  induction ls with
  | nil => exact tail
  | cons l ls ih =>
    refine ⟨?_, ih rows.2⟩
    intro s hs
    cases (attach_spec f ls rest s).mp hs with
    | inl here => exact .inr ⟨congrArg Mark.ordinal here.1.symm, rows.1 _ here.2⟩
    | inr later => exact .inl (sep s later)

theorem strictCollect (q : Query) (files : List Input)
    (h : Strict earlier files) : Strict lex (collect q files) := by
  induction files with
  | nil => trivial
  | cons f fs ih =>
    have ordered : Strict earlier (hits q f) :=
      strictKeep _ (matchLine q) (lines f) (strictNumber _ 1)
    exact strictAttach _ _ _ ordered (ih h.2)
      (fun s hs => h.1 s.1 ((collect_spec q fs s).mp hs).1)

theorem law009_order (q : Query) (ops : List Operand) : Strict lex (search q ops) :=
  strictCollect q _ (strictNumber ops 1)

theorem different_id (r s : Record) (h : lex r s) :
    (r.1.ordinal, r.2.ordinal) ≠ (s.1.ordinal, s.2.ordinal) := by
  intro eq
  obtain ⟨fst, snd⟩ := Prod.mk.inj eq
  cases h with
  | inl lt => exact Nat.ne_of_lt lt fst
  | inr rest => exact Nat.ne_of_lt rest.2 snd

/- Existence tests and file listing short-circuit through someHit. -/
def positive (q : Query) (f : Input) := someHit (matchLine q) (lines f)
def anyFile (q : Query) (files : List Input) := someHit (positive q) files
def listed (q : Query) (ops : List Operand) := keep (positive q) (number 1 ops)

theorem positive_spec (q : Query) (f : Input) :
    positive q f = true ↔ ∃ l, l ∈ hits q f := by
  constructor
  · intro h
    obtain ⟨l, m, yes⟩ := (someHit_spec (matchLine q) (lines f)).mp h
    exact ⟨l, (keep_spec _ _ _).mpr ⟨m, yes⟩⟩
  · rintro ⟨l, m⟩
    exact (someHit_spec (matchLine q) (lines f)).mpr ⟨l, (keep_spec _ _ _).mp m⟩

theorem any_spec (q : Query) (files : List Input) :
    anyFile q files = true ↔ ∃ r, r ∈ collect q files := by
  constructor
  · intro yes
    obtain ⟨f, present, found⟩ := (someHit_spec (positive q) files).mp yes
    obtain ⟨l, m⟩ := (positive_spec q f).mp found
    exact ⟨(f, l), (collect_spec _ _ _).mpr ⟨present, m⟩⟩
  · rintro ⟨r, m⟩
    obtain ⟨present, found⟩ := (collect_spec _ _ _).mp m
    exact (someHit_spec (positive q) files).mpr ⟨r.1, present,
      (positive_spec q _).mpr ⟨r.2, found⟩⟩

def Witness (q : Query) (ops : List Operand) (r : Record) :=
  Occurs ops r ∧ Selected q r.2.value.payload

theorem law007_filename (q : Query) (ops : List Operand) (f : Input) :
    f ∈ listed q ops ↔ ∃ l, Witness q ops (f, l) := by
  constructor
  · intro h
    obtain ⟨present, found⟩ := (keep_spec (positive q) (number 1 ops) f).mp h
    obtain ⟨l, yes⟩ := (positive_spec _ _).mp found
    exact ⟨l, law007_sound _ _ _ ((collect_spec _ _ _).mpr ⟨present, yes⟩)⟩
  · rintro ⟨l, occ, yes⟩
    obtain ⟨present, found⟩ := (collect_spec q (number 1 ops) (f, l)).mp
      (law008_complete _ _ _ occ yes)
    exact (keep_spec _ _ _).mpr ⟨present, (positive_spec _ _).mpr ⟨l, found⟩⟩

theorem law009_listed (q : Query) (ops : List Operand) : Strict earlier (listed q ops) :=
  strictKeep _ (positive q) (number 1 ops) (strictNumber _ _)

theorem law007_existence (q : Query) (ops : List Operand) :
    anyFile q (number 1 ops) = true ↔ ∃ r, Witness q ops r := by
  constructor
  · intro h
    obtain ⟨r, m⟩ := (any_spec q (number 1 ops)).mp h
    exact ⟨r, law007_sound _ _ _ m⟩
  · rintro ⟨r, occ, yes⟩
    exact (any_spec _ _).mpr ⟨r, law008_complete _ _ _ occ yes⟩

theorem law007_absence (q : Query) (ops : List Operand) :
    anyFile q (number 1 ops) = false ↔ ∀ r, ¬Witness q ops r := by
  constructor
  · intro no r yes
    have conflict := (law007_existence _ _).mpr ⟨r, yes⟩
    rw [no] at conflict
    cases conflict
  · intro none
    cases eq : anyFile q (number 1 ops) with
    | false => rfl
    | true =>
      obtain ⟨r, yes⟩ := (law007_existence _ _).mp eq
      exact False.elim (none r yes)

/- An early probe ignores the partial row at its right edge. A witness
   before that edge persists for every possible continuation. -/
def completeRows (observed : Bytes) := feed observed id (fun _ => [])

def early (q : Query) (observed : Bytes) :=
  someHit (matchLine q) (number 1 (completeRows observed))

theorem feed_prefix (observed suffix : Bytes) (acc : Buffer) :
    ∃ extra, feed (observed ++ suffix) acc atEnd =
      feed observed acc (fun _ => []) ++ extra := by
  induction observed generalizing acc with
  | nil => exact ⟨feed suffix acc atEnd, rfl⟩
  | cons b bs ih =>
    change ∃ extra, feed (b :: (bs ++ suffix)) acc atEnd =
      feed (b :: bs) acc (fun _ => []) ++ extra
    by_cases eq : b = lf
    · obtain ⟨extra, same⟩ := ih id
      refine ⟨extra, ?_⟩
      unfold feed
      rw [ite_eq_left eq, ite_eq_left eq]
      exact congrArg (List.cons ⟨acc [], true⟩) same
    · obtain ⟨extra, same⟩ := ih (fun xs => acc (b :: xs))
      refine ⟨extra, ?_⟩
      unfold feed
      rw [ite_eq_right eq, ite_eq_right eq]
      exact same

theorem number_prefix {α : Type} (xs suffix : List α) (start : Nat) (x : Mark α)
    (m : x ∈ number start xs) : x ∈ number start (xs ++ suffix) := by
  induction xs generalizing start with
  | nil => cases m
  | cons a xs ih =>
    cases m with
    | head => exact .head _
    | tail _ t => exact .tail _ (ih _ t)

theorem law007_early (q : Query) (observed : Bytes) (yes : early q observed = true) :
    ∃ l, Position (completeRows observed) l ∧ Selected q l.value.payload ∧
      ∀ suffix, ∃ rows, Reads (observed ++ suffix) rows ∧ Position rows l := by
  obtain ⟨l, m, hit⟩ := (someHit_spec (matchLine q) (number 1 (completeRows observed))).mp yes
  refine ⟨l, (number_spec _ _ _).mp m, (accepts_spec _ _).mp hit, ?_⟩
  intro suffix
  obtain ⟨extra, eq⟩ := feed_prefix observed suffix id
  have h : Reads (observed ++ suffix) (feed (observed ++ suffix) id atEnd) :=
    feed_sound _ id (fun _ _ => rfl) (fun bad => by cases bad)
  rw [eq] at h
  exact ⟨_, h, (number_spec _ _ _).mp (number_prefix _ extra 1 l m)⟩

/- Tally examines the predicate once per line. Its independent reference
   is the length of the selected sequence. -/
def tally (q : Query) : List Line → Nat
  | [] => 0
  | l :: ls => if matchLine q l then tally q ls + 1 else tally q ls

theorem tally_spec (q : Query) (ls : List Line) :
    tally q ls = (keep (matchLine q) ls).length := by
  induction ls with
  | nil => rfl
  | cons l ls ih =>
    rw [tally, keep]
    by_cases eq : matchLine q l = true
    · rw [ite_eq_left eq, ite_eq_left eq, List.length_cons, ih]
    · rw [ite_eq_right eq, ite_eq_right eq, ih]

def count (q : Query) (f : Input) := tally q (lines f)

theorem law010_count (q : Query) (f : Input) : count q f = (hits q f).length :=
  tally_spec _ _

def over (q : Query) (cap : Nat) (f : Input) : Bool :=
  if cap < count q f then true else false

def overflow (q : Query) (cap : Nat) (files : List Input) := someHit (over q cap) files

theorem overflow_spec (q : Query) (cap : Nat) (files : List Input) :
    overflow q cap files = true ↔ ∃ f, f ∈ files ∧ cap < (hits q f).length := by
  constructor
  · intro h
    obtain ⟨f, present, tooMany⟩ := (someHit_spec (over q cap) files).mp h
    refine ⟨f, present, ?_⟩
    unfold over at tooMany
    rw [law010_count] at tooMany
    by_cases eq : cap < (hits q f).length
    · exact eq
    · rw [ite_eq_right eq] at tooMany
      cases tooMany
  · rintro ⟨f, m, big⟩
    apply (someHit_spec (over q cap) files).mpr
    refine ⟨f, m, ?_⟩
    unfold over
    rw [law010_count, ite_eq_left big]

/- The adapter leaves numeric fields as naturals and preserves the exact
   bytes of names and LF-terminated payloads. Prefix policy is resolved
   before entry. Only the count branch uses the representation cap. -/
structure Flags where
  quiet : Bool
  names : Bool
  counts : Bool
  numbered : Bool
  showName : Bool

inductive Frame where
  | row (name : Option Bytes) (line : Option Nat) (body : Bytes)
  | file (nameLF : Bytes)
  | total (name : Option Bytes) (value : Nat)
  deriving DecidableEq

structure Reply where
  status : Nat
  output : List Frame
  deriving DecidableEq

def filePrefix (flags : Flags) (f : Input) :=
  if flags.showName then some f.value.name else none

def render (flags : Flags) (r : Record) : Frame :=
  .row (filePrefix flags r.1) (if flags.numbered then some r.2.ordinal else none)
    (r.2.value.payload ++ [lf])

def filename (f : Input) := Frame.file (f.value.name ++ [lf])

def status (q : Query) (ops : List Operand) : Nat :=
  if anyFile q (number 1 ops) then 0 else 1

def report (flags : Flags) (q : Query) (ops : List Operand) (cap : Nat) : Reply :=
  let code := status q ops
  let files := number 1 ops
  if flags.quiet then ⟨code, []⟩
  else if flags.names then ⟨code, (listed q ops).map filename⟩
  else if flags.counts then
    if overflow q cap files then ⟨2, []⟩
    else ⟨code, files.map (fun f => .total (filePrefix flags f) (count q f))⟩
  else ⟨code, (search q ops).map (render flags)⟩

theorem law010_status (q : Query) (ops : List Operand) :
    (status q ops = 0 ↔ ∃ r, Witness q ops r) ∧
    (status q ops = 1 ↔ ∀ r, ¬Witness q ops r) := by
  unfold status
  cases eq : anyFile q (number 1 ops) with
  | false =>
    have absent := (law007_absence _ _).mp eq
    constructor
    · constructor
      · intro bad
        cases bad
      · rintro ⟨r, found⟩
        exact False.elim (absent r found)
    · exact ⟨fun _ => absent, fun _ => rfl⟩
  | true =>
    have yes := (law007_existence _ _).mp eq
    constructor
    · exact ⟨fun _ => yes, fun _ => rfl⟩
    · constructor
      · intro bad
        cases bad
      · intro none
        obtain ⟨r, found⟩ := yes
        exact False.elim (none r found)

theorem law009_quiet (q : Query) (ops : List Operand) (cap : Nat)
    (names counts numbered showName : Bool) :
    report ⟨true, names, counts, numbered, showName⟩ q ops cap = ⟨status q ops, []⟩ := rfl

theorem law009_names (q : Query) (ops : List Operand) (cap : Nat)
    (counts numbered showName : Bool) :
    report ⟨false, true, counts, numbered, showName⟩ q ops cap =
      ⟨status q ops, (listed q ops).map filename⟩ := rfl

theorem law009_rows (q : Query) (ops : List Operand) (cap : Nat)
    (numbered showName : Bool) :
    let flags : Flags := ⟨false, false, false, numbered, showName⟩
    report flags q ops cap = ⟨status q ops, (search q ops).map (render flags)⟩ := rfl

theorem law010_overflow (q : Query) (ops : List Operand) (cap : Nat)
    (numbered showName : Bool)
    (big : ∃ f, f ∈ number 1 ops ∧ cap < (hits q f).length) :
    report ⟨false, false, true, numbered, showName⟩ q ops cap = ⟨2, []⟩ := by
  have eq := (overflow_spec _ _ _).mpr big
  unfold report
  dsimp only
  rw [eq]
  rfl

theorem exactTotals (flags : Flags) (q : Query) (files : List Input) :
    files.map (fun f => Frame.total (filePrefix flags f) (count q f)) =
    files.map (fun f => Frame.total (filePrefix flags f) (hits q f).length) := by
  induction files with
  | nil => rfl
  | cons f fs ih => rw [List.map_cons, List.map_cons, law010_count, ih]

theorem law010_totals (q : Query) (ops : List Operand) (cap : Nat)
    (numbered showName : Bool)
    (fits : ∀ f, f ∈ number 1 ops → (hits q f).length ≤ cap) :
    let flags : Flags := ⟨false, false, true, numbered, showName⟩
    report flags q ops cap =
      ⟨status q ops, (number 1 ops).map (fun f => .total (filePrefix flags f)
        (hits q f).length)⟩ := by
  have no : ¬ overflow q cap (number 1 ops) = true := by
    intro bad
    obtain ⟨f, m, big⟩ := (overflow_spec _ _ _).mp bad
    exact Nat.not_lt_of_ge (fits f m) big
  intro flags
  change (if overflow q cap (number 1 ops) then (⟨2, []⟩ : Reply) else
    ⟨status q ops, (number 1 ops).map (fun f => .total (filePrefix flags f)
      (count q f))⟩) = _
  rw [ite_eq_right no, exactTotals]

theorem map_spec {α β : Type} (f : α → β) (xs : List α) (y : β) :
    y ∈ xs.map f ↔ ∃ x, x ∈ xs ∧ y = f x := by
  induction xs with
  | nil =>
    constructor
    · intro bad
      cases bad
    · rintro ⟨_, bad, _⟩
      cases bad
  | cons a xs ih =>
    constructor
    · intro m
      cases m with
      | head => exact ⟨a, .head _, rfl⟩
      | tail _ t =>
        obtain ⟨x, h, eq⟩ := ih.mp t
        exact ⟨x, .tail _ h, eq⟩
    · rintro ⟨x, h, eq⟩
      subst y
      cases h with
      | head => exact .head _
      | tail _ t => exact .tail _ (ih.mpr ⟨x, t, rfl⟩)

theorem law007_008_render (q : Query) (ops : List Operand) (cap : Nat)
    (numbered showName : Bool) (out : Frame) :
    let flags : Flags := ⟨false, false, false, numbered, showName⟩
    out ∈ (report flags q ops cap).output ↔
    ∃ r, Witness q ops r ∧ out = .row
      (if showName then some r.1.value.name else none)
      (if numbered then some r.2.ordinal else none) (r.2.value.payload ++ [lf]) := by
  intro flags
  constructor
  · intro m
    obtain ⟨r, h, eq⟩ := (map_spec (render flags) (search q ops) out).mp m
    exact ⟨r, law007_sound _ _ _ h, eq⟩
  · rintro ⟨r, ⟨occ, yes⟩, eq⟩
    exact (map_spec (render flags) (search q ops) out).mpr
      ⟨r, law008_complete _ _ _ occ yes, eq⟩

theorem law010_line (q : Query) (ops : List Operand) (r : Record)
    (selected : r ∈ search q ops) :
    ∃ rows front back, Reads (flatten r.1.value.parts) rows ∧
      rows = front ++ (r.2.value :: back) ∧ r.2.ordinal = 1 + front.length := by
  obtain ⟨rows, parsed, front, back, eq, pos⟩ := (law007_sound _ _ _ selected).1.2
  exact ⟨rows, front, back, parsed, eq, pos⟩

theorem law007_name_output (q : Query) (ops : List Operand) (cap : Nat)
    (counts numbered showName : Bool) (out : Frame) :
    out ∈ (report ⟨false, true, counts, numbered, showName⟩ q ops cap).output ↔
      ∃ f l, Witness q ops (f, l) ∧ out = .file (f.value.name ++ [lf]) := by
  constructor
  · intro m
    obtain ⟨f, yes, eq⟩ := (map_spec filename (listed q ops) out).mp m
    obtain ⟨l, found⟩ := (law007_filename _ _ _).mp yes
    exact ⟨f, l, found, eq⟩
  · rintro ⟨f, l, yes, eq⟩
    exact (map_spec filename (listed q ops) out).mpr
      ⟨f, (law007_filename _ _ _).mpr ⟨l, yes⟩, eq⟩

/- Small closed reductions exercise the interfaces together. -/
namespace Examples

def query : Query := ⟨[[97, 98], [90], [97, 98]], true, false⟩
def file : Operand := ⟨[102], [[0, 65], [], [98, 255, 10, 10, 90], [10, 90]]⟩
def absent : Operand := ⟨[103], [[65, 10], [98]]⟩

example : split [[], []] = [] := by decide
example : split [[10], [10]] = [⟨[], true⟩, ⟨[], true⟩] := by decide
example : split file.parts = [⟨[0, 65, 98, 255], true⟩, ⟨[], true⟩,
    ⟨[90], true⟩, ⟨[90], false⟩] := by decide
example : patternFile [[]] = [] := by decide
example : patternFile [[10, 97], [98]] = [[], [97, 98]] := by decide
example : accepts ⟨[], false, false⟩ [] = false := by decide
example : accepts ⟨[], false, true⟩ [0, 255] = true := by decide
example : accepts ⟨[[]], false, false⟩ [] = true := by decide
example : accepts ⟨[[]], false, false⟩ [0, 255] = true := by decide
example : accepts ⟨[[90]], false, false⟩ [122] = false := by decide
example : accepts ⟨[[195, 132]], true, false⟩ [195, 164] = false := by decide
example : accepts query [0, 65, 98, 255] = true := by decide
example : accepts query [122] = true := by decide
example : early query [90] = false := by decide
example : early query [90, 10, 255] = true := by decide
example : early {query with invert := true} [65] = false := by decide

example : report ⟨false, false, false, true, true⟩ query [file] 10 =
    ⟨0, [.row (some [102]) (some 1) [0, 65, 98, 255, 10],
         .row (some [102]) (some 3) [90, 10],
         .row (some [102]) (some 4) [90, 10]]⟩ := by decide
example : report ⟨false, false, false, true, false⟩ {query with invert := true}
    [file, file] 10 = ⟨0, [.row none (some 2) [10], .row none (some 2) [10]]⟩ := by decide
example : report ⟨false, false, true, true, true⟩ query [file, absent, file] 3 =
    ⟨0, [.total (some [102]) 3, .total (some [103]) 0, .total (some [102]) 3]⟩ := by decide
example : report ⟨false, false, true, false, false⟩ query [file] 2 = ⟨2, []⟩ := by decide
example : report ⟨false, false, true, true, false⟩ query [absent] 0 =
    ⟨1, [.total none 0]⟩ := by decide
example : report ⟨false, true, true, true, true⟩ query [file, absent, file] 0 =
    ⟨0, [.file [102, 10], .file [102, 10]]⟩ := by decide
example : report ⟨true, true, true, true, true⟩ query [file, absent, file] 0 =
    ⟨0, []⟩ := by decide
example : report ⟨true, true, true, true, true⟩ query [absent] 0 =
    ⟨1, []⟩ := by decide

end Examples

#print axioms split_spec
#print axioms accepts_spec
#print axioms hits_spec
#print axioms law007_sound
#print axioms law007_filename
#print axioms law007_name_output
#print axioms law007_008_render
#print axioms law007_existence
#print axioms law007_absence
#print axioms law007_early
#print axioms law008_complete
#print axioms law008_chunks
#print axioms law009_order
#print axioms different_id
#print axioms law009_listed
#print axioms law009_quiet
#print axioms law009_names
#print axioms law009_rows
#print axioms law010_count
#print axioms law010_line
#print axioms law010_status
#print axioms law010_overflow
#print axioms law010_totals

end Search
