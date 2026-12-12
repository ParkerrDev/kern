import Init

namespace Listing

abbrev Byte := BitVec 8
abbrev Bytes := List Byte

/-- The offset identifies an occurrence, independently of its inode and bytes.
    The inode is opaque metadata. It need not be unique. -/
structure Entry where
  offset : Nat
  inode : Nat
  name : Bytes
  dir : Bool
  deriving DecidableEq

abbrev Rows := List Entry

def key (x : Entry) := x.name.map BitVec.toNat

def lex : Bytes → Bytes → Bool
  | [], _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys =>
    if x.toNat = y.toNat then lex xs ys else decide (x.toNat < y.toNat)

def before (a b : Entry) := lex a.name b.name

/-- Comparison on two suffixes of the names arena, including the terminators.
    The exhausted cases are unreachable under the arena premise. -/
def arena : Bytes → Bytes → Bool
  | x :: xs, y :: ys =>
    if x = y then if x = 0 then true else arena xs ys
    else decide (x.toNat < y.toNat)
  | _, _ => false

theorem arena_eq (a b left right : Bytes) (ha : 0 ∉ a) (hb : 0 ∉ b) :
    arena (a ++ 0 :: left) (b ++ 0 :: right) = lex a b := by
  induction a generalizing b with
  | nil =>
    cases b with
    | nil => rfl
    | cons y ys =>
      have h : 0 ≠ y := fun e => hb (List.mem_cons.mpr (.inl e))
      have nz : (0 : Byte).toNat ≠ y.toNat := fun e => h (BitVec.eq_of_toNat_eq e)
      have lt : (0 : Byte).toNat < y.toNat := Nat.lt_of_le_of_ne (Nat.zero_le _) nz
      change arena (0 :: left) (y :: (ys ++ 0 :: right)) = true
      rw [arena, ite_eq_right h, decide_eq_true lt]
  | cons x xs ih =>
    have h : x ≠ 0 := fun e => ha (List.mem_cons.mpr (.inl e.symm))
    cases b with
    | nil =>
      change arena (x :: (xs ++ 0 :: left)) (0 :: right) = false
      rw [arena, ite_eq_right h]
      exact decide_eq_false (Nat.not_lt_zero _)
    | cons y ys =>
      by_cases eq : x = y
      · subst y
        have same := ih ys (fun m => ha (.tail _ m)) (fun m => hb (.tail _ m))
        change arena (x :: (xs ++ 0 :: left)) (x :: (ys ++ 0 :: right)) = _
        rw [arena, ite_eq_left rfl, ite_eq_right h, lex, ite_eq_left rfl, same]
      · have ne : x.toNat ≠ y.toNat := fun e => eq (BitVec.eq_of_toNat_eq e)
        simp [arena, lex, eq, ne]

/-- Lexicographic order on unbounded unsigned byte values. -/
def unsigned : List Nat → List Nat → Prop
  | [], _ => True
  | _ :: _, [] => False
  | x :: xs, y :: ys => x < y ∨ (x = y ∧ unsigned xs ys)

theorem unsigned_trans (xs ys zs : List Nat) (ab : unsigned xs ys) (bc : unsigned ys zs) :
    unsigned xs zs := by
  induction xs generalizing ys zs with
  | nil => trivial
  | cons x xs ih =>
    cases ys with
    | nil => cases ab
    | cons y ys =>
      cases zs with
      | nil => cases bc
      | cons z zs =>
        rcases ab with xy | ⟨rfl, xy⟩ <;> rcases bc with yz | ⟨rfl, yz⟩
        · exact .inl (Nat.lt_trans xy yz)
        · exact .inl xy
        · exact .inl yz
        · exact .inr ⟨rfl, ih _ _ xy yz⟩

theorem unsigned_total (xs ys : List Nat) : unsigned xs ys ∨ unsigned ys xs := by
  induction xs generalizing ys with
  | nil => exact .inl trivial
  | cons x xs ih =>
    cases ys with
    | nil => exact .inr trivial
    | cons y ys =>
      rcases Nat.lt_trichotomy x y with lt | rfl | gt
      · exact .inl (.inl lt)
      · cases ih ys with
        | inl h => exact .inl (.inr ⟨rfl, h⟩)
        | inr h => exact .inr (.inr ⟨rfl, h⟩)
      · exact .inr (.inl gt)

theorem lex_spec (a b : Bytes) :
    lex a b = true ↔ unsigned (a.map BitVec.toNat) (b.map BitVec.toNat) := by
  induction a generalizing b with
  | nil => simp [lex, unsigned]
  | cons x xs ih =>
    cases b with
    | nil => simp [lex, unsigned]
    | cons y ys =>
      by_cases eq : x.toNat = y.toNat
      · simp [lex, unsigned, eq, ih]
      · simp [lex, unsigned, eq]

theorem before_spec (a b : Entry) : before a b = true ↔ unsigned (key a) (key b) :=
  lex_spec _ _

theorem before_trans (a b c : Entry) (ab : before a b) (bc : before b c) :
    before a c :=
  (before_spec _ _).mpr (unsigned_trans _ _ _ ((before_spec _ _).mp ab) ((before_spec _ _).mp bc))

theorem before_total (a b : Entry) : (before a b || before b a) = true := by
  cases unsigned_total (key a) (key b) with
  | inl h => simp [(before_spec _ _).mpr h]
  | inr h => simp [(before_spec _ _).mpr h]

/- Bottom-up stable merges. The inner loop takes from the right until
   the left head wins, or until the right run is consumed. -/
def inner (x : Entry) (xs : Rows) (advance : Rows → Rows) : Rows → Rows
  | [] => x :: xs
  | y :: ys =>
    if before x y then x :: advance (y :: ys) else y :: inner x xs advance ys

def merge : Rows → Rows → Rows
  | [] => id
  | x :: xs => inner x xs (merge xs)

theorem merge_eq (xs ys : Rows) : merge xs ys = List.merge xs ys before := by
  induction xs generalizing ys with
  | nil => simp [merge]
  | cons x xs left =>
    induction ys with
    | nil => simp [merge, inner]
    | cons y ys right =>
      rw [List.cons_merge_cons]
      change inner x xs (merge xs) (y :: ys) = _
      rw [inner, left, show inner x xs (merge xs) ys = _ from right]

def ordered (xs : Rows) := xs.Pairwise (fun a b => before a b = true)

theorem merged (xs ys : Rows) (hx : ordered xs) (hy : ordered ys) :
    ordered (merge xs ys) := by
  rw [merge_eq]
  exact List.pairwise_merge before_trans before_total _ _ hx hy

def pairs : List Rows → List Rows
  | x :: y :: tail => merge x y :: pairs tail
  | rest => rest

/-- The inner sort loop operates on adjacent runs of width w, except
    for a possibly short final run. -/
inductive Fits (w : Nat) : List Rows → Prop where
  | empty : Fits w []
  | last {x : Rows} (pos : 0 < x.length) (size : x.length ≤ w) : Fits w [x]
  | more {x y : Rows} {tail : List Rows} (size : x.length = w) (rest : Fits w (y :: tail)) :
      Fits w (x :: y :: tail)

def hasPair : List Rows → Bool
  | _ :: _ :: _ => true
  | _ => false

theorem initial_width (xs : Rows) : Fits 1 (xs.map fun x => [x]) := by
  induction xs with
  | nil => exact .empty
  | cons x xs ih =>
    cases xs with
    | nil => exact .last (Nat.zero_lt_succ 0) (Nat.le_refl 1)
    | cons y ys => exact .more rfl ih

theorem width_test (w : Nat) (pos : 0 < w) (runs : List Rows) (fit : Fits w runs) :
    w < runs.flatten.length ↔ hasPair runs = true := by
  cases fit with
  | empty => simp [hasPair]
  | last _ size =>
    simp only [List.flatten_cons, List.flatten_nil, List.append_nil, hasPair]
    exact ⟨fun lt => False.elim (Nat.not_lt_of_ge size lt), fun h => by cases h⟩
  | more size rest =>
    cases rest with
    | last next _ =>
      simp only [List.flatten_cons, List.length_append, hasPair]
      exact ⟨fun _ => trivial, fun _ => by omega⟩
    | more next _ =>
      simp only [List.flatten_cons, List.length_append, hasPair]
      exact ⟨fun _ => trivial, fun _ => by omega⟩

theorem fit_cons (w : Nat) (x : Rows) (runs : List Rows) (size : x.length = w)
    (tail : Fits w runs) (nonempty : runs ≠ []) : Fits w (x :: runs) := by
  cases runs with
  | nil => exact False.elim (nonempty rfl)
  | cons y ys => exact .more size tail

theorem double_width (w : Nat) (runs : List Rows) (fit : Fits w runs) :
    Fits (w+w) (pairs runs) := by
  induction runs using pairs.induct with
  | case1 x y tail ih =>
    rw [pairs]
    have len : (merge x y).length = x.length + y.length := by rw [merge_eq, List.length_merge]
    cases fit with
    | more size rest =>
      cases rest with
      | last hy sy => exact .last (by omega) (by omega)
      | @more _ z rest sy hz =>
        apply fit_cons _ _ _ (by omega) (ih hz)
        cases rest <;> simp [pairs]
  | case2 runs no =>
    rw [pairs.eq_2 _ no]
    cases fit with
    | empty => exact .empty
    | last pos size => exact .last pos (by omega)
    | more _ _ => exact False.elim (no _ _ _ rfl)

def rounds : Nat → List Rows → Rows
  | 0, runs => runs.flatten
  | n+1, runs =>
    match runs with
    | x :: y :: tail => rounds n (pairs (x :: y :: tail))
    | rest => rest.flatten

def sort (xs : Rows) := rounds xs.length (xs.map fun x => [x])

theorem pairs_perm (runs : List Rows) : (pairs runs).flatten.Perm runs.flatten := by
  induction runs using pairs.induct with
  | case1 x y tail ih =>
    rw [pairs, List.flatten_cons, List.flatten_cons, List.flatten_cons, ← List.append_assoc, merge_eq]
    exact (List.merge_perm_append before).append ih
  | case2 rest h => rw [pairs.eq_2 _ h]

theorem rounds_perm (fuel : Nat) (runs : List Rows) :
    (rounds fuel runs).Perm runs.flatten := by
  induction fuel generalizing runs with
  | zero => exact List.Perm.refl _
  | succ n ih =>
    match runs with
    | [] => exact List.Perm.refl _
    | [_] => exact List.Perm.refl _
    | x :: y :: tail => exact (ih _).trans (pairs_perm (x :: y :: tail))

theorem law012_permutation (xs : Rows) : (sort xs).Perm xs := by
  have h := rounds_perm xs.length (xs.map fun x => [x])
  suffices eq : (xs.map fun x => [x]).flatten = xs by
    rw [eq] at h
    exact h
  clear h
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg (List.cons x) ih

theorem pairs_length (runs : List Rows) : (pairs runs).length ≤ runs.length := by
  induction runs using pairs.induct with
  | case1 x y tail ih =>
    simp only [pairs, List.length_cons]
    omega
  | case2 rest h => rw [pairs.eq_2 _ h]; exact Nat.le_refl _

def sortedRuns (runs : List Rows) := ∀ xs, xs ∈ runs → ordered xs

theorem pairs_order (runs : List Rows) (h : sortedRuns runs) :
    sortedRuns (pairs runs) := by
  induction runs using pairs.induct with
  | case1 x y rest ih =>
    rw [pairs]
    intro row hr
    cases hr with
    | head => exact merged _ _ (h _ (.head _)) (h _ (.tail _ (.head _)))
    | tail _ later => exact ih (fun _ m => h _ (.tail _ (.tail _ m))) _ later
  | case2 rest h' => rw [pairs.eq_2 _ h']; exact h

theorem rounds_order (fuel : Nat) (runs : List Rows)
    (budget : runs.length ≤ fuel) (h : sortedRuns runs) : ordered (rounds fuel runs) := by
  induction fuel generalizing runs with
  | zero =>
    have empty : runs = [] := List.length_eq_zero_iff.mp (Nat.eq_zero_of_le_zero budget)
    subst runs
    exact .nil
  | succ n ih =>
    match runs with
    | [] => exact .nil
    | [x] => simpa [rounds] using h x (.head [])
    | x :: y :: rest =>
      apply ih _ _ (pairs_order (x :: y :: rest) h)
      have bound := pairs_length rest
      simp only [pairs, List.length_cons] at *
      omega

theorem law012_order (xs : Rows) :
    (sort xs).Pairwise (fun a b => unsigned (key a) (key b)) := by
  have start : sortedRuns (xs.map fun x => [x]) := by
    intro row hr
    obtain ⟨_, _, rfl⟩ := List.mem_map.mp hr
    exact List.pairwise_singleton _ _
  have h := rounds_order xs.length _ (by simp) start
  exact List.Pairwise.imp (fun z => (before_spec _ _).mp z) h


/- Stable equal keys. The address, inode and directory bit travel with
   the bytes even on repeated operands or a changing enumeration. -/
def sameName (n : Bytes) (e : Entry) := decide (e.name = n)

theorem merge_ties (n : Bytes) (xs ys : Rows) (h : ordered xs) :
    (merge xs ys).filter (sameName n) =
      xs.filter (sameName n) ++ ys.filter (sameName n) := by
  rw [merge_eq]
  induction xs, ys using List.merge.induct before with
  | case1 ys => simp
  | case2 xs _ => simp
  | case3 x xs y ys take ih =>
    rw [List.cons_merge_cons_pos _ _ _ take]
    have eq := ih (List.pairwise_cons.mp h).2
    by_cases keep : sameName n x = true
    · rw [List.filter_cons_of_pos keep, eq, List.filter_cons_of_pos keep, List.cons_append]
    · rw [List.filter_cons_of_neg keep, eq, List.filter_cons_of_neg keep]
  | case4 x xs y ys skip ih =>
    rw [List.cons_merge_cons_neg _ _ _ skip]
    by_cases keep : sameName n y = true
    · have none : (x :: xs).filter (sameName n) = [] := by
        suffices absent : ∀ z, z ∈ x :: xs → ¬sameName n z = true by
          cases eq : (x :: xs).filter (sameName n) with
          | nil => rfl
          | cons z tail =>
            have mem : z ∈ (x :: xs).filter (sameName n) := eq.symm ▸ List.Mem.head _
            exact False.elim ((List.mem_filter.mp mem).elim (absent z))
        intro z hz same
        have names : z.name = y.name := (of_decide_eq_true same).trans (of_decide_eq_true keep).symm
        have le : before x z := by
          cases hz with
          | head => exact (before_spec _ _).mpr ((unsigned_total _ _).elim id id)
          | tail _ m => exact (List.pairwise_cons.mp h).1 _ m
        apply skip
        unfold before at *
        rw [← names]
        exact le
      rw [List.filter_cons_of_pos keep, ih h, List.filter_cons_of_pos keep, none]
      rfl
    · rw [List.filter_cons_of_neg keep, ih h, List.filter_cons_of_neg keep]

theorem pairs_ties (n : Bytes) (runs : List Rows) (h : sortedRuns runs) :
    (pairs runs).flatten.filter (sameName n) = runs.flatten.filter (sameName n) := by
  induction runs using pairs.induct with
  | case1 x y tail ih =>
    rw [pairs, List.flatten_cons, List.flatten_cons, List.flatten_cons, List.filter_append,
      merge_ties _ _ _ (h _ (.head _)), ih (fun _ m => h _ (.tail _ (.tail _ m))),
      List.filter_append, List.filter_append, List.append_assoc]
  | case2 rest h' => rw [pairs.eq_2 _ h']

theorem rounds_ties (n : Bytes) (fuel : Nat) (runs : List Rows) (h : sortedRuns runs) :
    (rounds fuel runs).filter (sameName n) = runs.flatten.filter (sameName n) := by
  induction fuel generalizing runs with
  | zero => rfl
  | succ k ih =>
    match runs with
    | [] => rfl
    | [_] => rfl
    | x :: y :: tail => exact (ih _ (pairs_order _ h)).trans (pairs_ties _ _ h)

theorem law012_stable (xs : Rows) (n : Bytes) :
    (sort xs).filter (sameName n) = xs.filter (sameName n) := by
  have start : sortedRuns (xs.map fun x => [x]) := by
    intro row hr
    obtain ⟨_, _, rfl⟩ := List.mem_map.mp hr
    exact List.pairwise_singleton _ _
  unfold sort
  rw [rounds_ties _ _ _ start]
  clear start
  suffices eq : (xs.map fun x => [x]).flatten = xs by rw [eq]
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg (List.cons x) ih

inductive Mode where
  | normal | almost | all
  deriving DecidableEq

def dot : Bytes := [46]
def dots : Bytes := [46, 46]

def synthetic : Mode → Rows
  | .all => [⟨0,0,dot,true⟩, ⟨2,0,dots,true⟩]
  | _ => []

/-- Translate the first-byte and length checks in remember. -/
def remember (m : Mode) (e : Entry) : Bool :=
  match e.name with
  | [] => false
  | x :: rest =>
    if x = 46 then
      !(decide (m = .normal) || decide (rest.length = 0) ||
        (decide (rest.length = 1) && decide (rest.head? = some 46)))
    else true

def collect (m : Mode) (observed : Rows) :=
  synthetic m ++ observed.filter (remember m)

def listing (m : Mode) (observed : Rows) := sort (collect m observed)

/-- First remove device-provided specials, then apply the user's visibility policy. -/
def ordinary (e : Entry) :=
  decide (e.name ≠ [] ∧ e.name ≠ dot ∧ e.name ≠ dots)

def visible (m : Mode) (e : Entry) :=
  decide (m ≠ .normal ∨ e.name.head? ≠ some 46)

def selected (m : Mode) (es : Rows) :=
  (es.filter ordinary).filter (visible m)

theorem remember_spec (m : Mode) (e : Entry) :
    remember m e = (visible m e && ordinary e) := by
  unfold remember visible ordinary dot dots
  cases e.name with
  | nil => simp
  | cons x xs =>
    by_cases h : x = 46
    · subst x
      match xs with
      | [] => simp
      | [y] => simp
      | y :: z :: rest =>
        have neq : (y :: z :: rest).length ≠ 1 := by rw [List.length_cons, List.length_cons]; omega
        simp only [neq, decide_false, Bool.false_and]
        simp
    · change ¬x = 46#8 at h
      simp [h]

theorem collect_spec (m : Mode) (es : Rows) :
    collect m es = synthetic m ++ selected m es := by
  unfold collect selected
  rw [List.filter_filter, show remember m = _ from funext (remember_spec m)]

theorem law011_membership (m : Mode) (es : Rows) :
    (listing m es).Perm (synthetic m ++ selected m es) := by
  have h := law012_permutation (collect m es)
  rw [← collect_spec]
  exact h

theorem law011_occurrences (m : Mode) (es : Rows) (f : Entry → Nat) (i : Nat) :
    ((listing m es).map f).count i =
      ((synthetic m).map f).count i + ((selected m es).map f).count i := by
  rw [((law011_membership m es).map f).count_eq, List.map_append, List.count_append]

theorem law011_alias (m : Mode) (es : Rows) (e : Entry)
    (present : e ∈ es) (valid : ordinary e) (shown : visible m e) :
    e ∈ listing m es := by
  apply (law011_membership m es).mem_iff.mpr
  exact List.mem_append_right _ (List.mem_filter.mpr ⟨List.mem_filter.mpr ⟨present, valid⟩, shown⟩)

theorem ordinary_selected (m : Mode) (es : Rows) (e : Entry) (h : e ∈ selected m es) :
    e.name ≠ [] ∧ e.name ≠ dot ∧ e.name ≠ dots := by
  exact of_decide_eq_true (List.mem_filter.mp (List.mem_filter.mp h).1).2

theorem law011_unique (m : Mode) (es : Rows)
    (unique : ((es.filter ordinary).map Entry.name).Nodup) :
    ((listing m es).map Entry.name).Nodup := by
  apply ((law011_membership m es).map Entry.name).symm.nodup
  rw [List.map_append]
  have kept : ((selected m es).map Entry.name).Nodup :=
    (List.filter_sublist.map _).nodup unique
  have clean : dot ∉ (selected m es).map Entry.name ∧ dots ∉ (selected m es).map Entry.name := by
    constructor
    · intro bad
      obtain ⟨e, he, eq⟩ := List.mem_map.mp bad
      exact (ordinary_selected m es e he).2.1 eq
    · intro bad
      obtain ⟨e, he, eq⟩ := List.mem_map.mp bad
      exact (ordinary_selected m es e he).2.2 eq
  cases m with
  | normal => exact kept
  | almost => exact kept
  | all =>
    change (dot :: dots :: _).Nodup
    exact List.nodup_cons.mpr ⟨fun h => (List.mem_cons.mp h).elim (by decide) clean.1,
      List.nodup_cons.mpr ⟨clean.2, kept⟩⟩

theorem law011_once (m : Mode) (es : Rows) (n : Bytes)
    (unique : ((es.filter ordinary).map Entry.name).Nodup) :
    ((listing m es).map Entry.name).count n =
      if n ∈ (synthetic m ++ selected m es).map Entry.name then 1 else 0 := by
  simp only [(law011_unique m es unique).count, ((law011_membership m es).map Entry.name).mem_iff]

/-- In a fresh arena, the two synthetic names occupy offsets 0 through 4.
    Each retained ordinary name reserves its byte length plus one. -/
def place (next : Nat) : Rows → Rows
  | [] => []
  | e :: tail => {e with offset := next} :: place (next + e.name.length + 1) tail

theorem place_payload (xs : Rows) (next : Nat) :
    (place next xs).map (fun e => (e.name, e.inode, e.dir)) =
      xs.map (fun e => (e.name, e.inode, e.dir)) := by
  induction xs generalizing next with
  | nil => rfl
  | cons e tail ih =>
    rw [place, List.map_cons, List.map_cons, ih]

theorem place_lower (xs : Rows) (next : Nat) (e : Entry) (mem : e ∈ place next xs) :
    next ≤ e.offset := by
  induction xs generalizing next with
  | nil => cases mem
  | cons head xs ih =>
    cases mem with
    | head => exact Nat.le_refl _
    | tail _ m =>
      have h := ih _ m
      omega

theorem place_disjoint (xs : Rows) (next : Nat) :
    (place next xs).Pairwise (fun a b => a.offset + a.name.length < b.offset) := by
  induction xs generalizing next with
  | nil => exact .nil
  | cons e tail ih =>
    rw [place, List.pairwise_cons]
    exact ⟨fun _ mem => place_lower _ _ _ mem, ih _⟩

def packed (m : Mode) (es : Rows) :=
  synthetic m ++ place 5 (es.filter (remember m))

theorem packed_spec (m : Mode) (es : Rows) :
    (sort (packed m es)).map (fun e => (e.name, e.inode, e.dir)) |>.Perm
      ((synthetic m ++ selected m es).map (fun e => (e.name, e.inode, e.dir))) := by
  have h := (law012_permutation (packed m es)).map (fun e => (e.name, e.inode, e.dir))
  unfold packed at *
  rw [List.map_append, place_payload, ← List.map_append] at h
  rw [← collect_spec]
  exact h

def descend (recursive : Bool) (e : Entry) :=
  recursive && e.dir && decide (e.offset ≥ 5)

theorem law011_no_special_descent (m : Mode) (es : Rows) (e : Entry) (recursive : Bool)
    (mem : e ∈ listing m es) (go : descend recursive e) :
    e ∈ selected m es ∧ e.name ≠ dot ∧ e.name ≠ dots := by
  cases List.mem_append.mp ((law011_membership m es).mem_iff.mp mem) with
  | inl special =>
    cases m <;> simp [synthetic] at special
    rcases special with rfl | rfl <;> cases recursive <;> cases go
  | inr proper => exact ⟨proper, (ordinary_selected m es e proper).2⟩


/- Machine names are raw bytes followed by NUL. The human formatter
   escapes all nonprintable bytes and every literal backslash. -/
def hex (n : Nat) : Byte := BitVec.ofNat 8 (if n < 10 then n+48 else n+87)
def unhex (b : Byte) := if b.toNat < 97 then b.toNat - 48 else b.toNat - 87
def printable (b : Byte) := 32 ≤ b.toNat ∧ b.toNat < 127 ∧ b.toNat ≠ 92

instance (b : Byte) : Decidable (printable b) := by unfold printable; infer_instance

def escape : Bytes → Bytes
  | [] => []
  | b :: bs =>
    if printable b then b :: escape bs
    else 92 :: 120 :: hex (b.toNat / 16) :: hex (b.toNat % 16) :: escape bs

def unescape : Bytes → Bytes
  | [] => []
  | b :: rest =>
    if b.toNat = 92 then
      match rest with
      | _ :: hi :: lo :: more => BitVec.ofNat 8 (16 * unhex hi + unhex lo) :: unescape more
      | _ => []
    else b :: unescape rest

theorem hex_spec (n : Nat) (h : n < 16) : unhex (hex n) = n ∧ (hex n).toNat ≥ 48 := by
  unfold hex unhex
  by_cases small : n < 10
  · rw [ite_eq_left small, BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega), ite_eq_left (by omega)]
    constructor <;> omega
  · rw [ite_eq_right small, BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega), ite_eq_right (by omega)]
    constructor <;> omega

theorem escape_spec (name : Bytes) : unescape (escape name) = name := by
  induction name with
  | nil => rfl
  | cons b bs ih =>
    by_cases showRaw : printable b
    · rw [escape, ite_eq_left showRaw, unescape.eq_def]
      dsimp only
      rw [ite_eq_right showRaw.2.2, ih]
    · rw [escape, ite_eq_right showRaw]
      change BitVec.ofNat 8 (16 * unhex (hex (b.toNat / 16)) + unhex (hex (b.toNat % 16))) ::
          unescape (escape bs) = b :: bs
      rw [ih, (hex_spec _ (show b.toNat / 16 < 16 by omega)).1,
          (hex_spec _ (show b.toNat % 16 < 16 by omega)).1]
      congr 1
      exact BitVec.eq_of_toNat_eq (by rw [BitVec.toNat_ofNat]; omega)

theorem escape_clean (name : Bytes) : 10 ∉ escape name := by
  induction name with
  | nil => simp [escape]
  | cons b bs ih =>
    by_cases showRaw : printable b
    · rw [escape, ite_eq_left showRaw]
      intro bad
      exact (List.mem_cons.mp bad).elim (fun e => by subst b; exact (by decide : ¬printable 10) showRaw) ih
    · have clean (n : Nat) (hn : n < 16) : (10 : Byte) ≠ hex n := by
        intro eq
        have bound := (hex_spec n hn).2
        rw [← eq] at bound
        exact (by decide : ¬(10 : Byte).toNat ≥ 48) bound
      rw [escape, ite_eq_right showRaw]
      simp only [List.mem_cons]
      rintro (e | e | e | e | e)
      · cases e
      · cases e
      · exact clean _ (by omega) e
      · exact clean _ (by omega) e
      · exact ih e

def encode (sep : Byte) : List Bytes → Bytes
  | [] => []
  | n :: ns => n ++ sep :: encode sep ns

def split (sep : Byte) : Bytes → Bytes → List Bytes
  | [], _ => []
  | b :: bs, acc =>
    if b = sep then acc :: split sep bs [] else split sep bs (acc ++ [b])

theorem split_row (sep : Byte) (name tail acc : Bytes) (clean : sep ∉ name) :
    split sep (name ++ sep :: tail) acc = (acc ++ name) :: split sep tail [] := by
  induction name generalizing acc with
  | nil => simp [split]
  | cons x xs ih =>
    have ne : x ≠ sep := fun eq => clean (List.mem_cons.mpr (.inl eq.symm))
    have free : sep ∉ xs := fun m => clean (.tail _ m)
    rw [List.cons_append, split, ite_eq_right ne, ih _ free, List.append_assoc]
    rfl

theorem decode_rows (sep : Byte) (names : List Bytes) (clean : ∀ n, n ∈ names → sep ∉ n) :
    split sep (encode sep names) [] = names := by
  induction names with
  | nil => rfl
  | cons x xs ih =>
    rw [encode, split_row _ _ _ _ (clean _ (.head _)), List.nil_append,
      ih (fun _ h => clean _ (.tail _ h))]

theorem law011_human (names : List Bytes) :
    (split 10 (encode 10 (names.map escape)) []).map unescape = names := by
  have clean : ∀ n, n ∈ names.map escape → 10 ∉ n := by
    intro n h
    obtain ⟨x, _, rfl⟩ := List.mem_map.mp h
    exact escape_clean x
  rw [decode_rows _ _ clean, List.map_map]
  simp [Function.comp_def, escape_spec]

theorem law011_zero (names : List Bytes) (clean : ∀ n, n ∈ names → 0 ∉ n) :
    split 0 (encode 0 names) [] = names :=
  decode_rows _ _ clean

theorem law011_lossless (xs ys : List Bytes) (hx : ∀ n, n ∈ xs → 0 ∉ n) (hy : ∀ n, n ∈ ys → 0 ∉ n)
    (same : encode 0 xs = encode 0 ys) : xs = ys := by
  have h := law011_zero xs hx
  rw [same, law011_zero ys hy] at h
  exact h.symm

def namesIn (m : Mode) (observed : Rows) (base : Bytes) :=
  (listing m observed).map (fun e => base ++ e.name)

theorem law011_machine_frame (m : Mode) (es : Rows) (base : Bytes) (prefixOK : 0 ∉ base)
    (adapter : ∀ e, e ∈ es → 0 ∉ e.name) :
    split 0 (encode 0 (namesIn m es base)) [] = namesIn m es base := by
  apply law011_zero
  intro n mem
  obtain ⟨e, h, rfl⟩ := List.mem_map.mp mem
  intro bad
  have nul := (List.mem_append.mp bad).resolve_left prefixOK
  cases List.mem_append.mp ((law011_membership m es).mem_iff.mp h) with
  | inl special =>
    cases m <;> simp [synthetic] at special
    rcases special with rfl | rfl
    · exact (by decide : (0 : Byte) ∉ dot) nul
    · exact (by decide : (0 : Byte) ∉ dots) nul
  | inr real => exact adapter e (List.mem_filter.mp (List.mem_filter.mp real).1).1 nul

/-- Nonzero status is sticky. Explicit operand failures dominate partial errors. -/
def problem (top : Bool) (status : Nat) :=
  if top then 2 else if status = 0 then 1 else status

theorem failed_status (top : Bool) (status : Nat) (later : List Bool) :
    later.foldl (fun code level => problem level code) (problem top status) ≠ 0 := by
  induction later generalizing top status with
  | nil => cases top <;> cases status <;> simp [problem]
  | cons next rest ih => exact ih _ _


/-- The exact non-long single-frame stdout projection. The caller supplies
    a slash-terminated parent for machine sections, or the empty prefix. -/
def render (m : Mode) (es : Rows) (base : Bytes) (zero : Bool) :=
  if zero then encode 0 (namesIn m es base)
  else encode 10 ((namesIn m es []).map escape)

/-- What the diagnostic entry point observes after sort and before descent. -/
def offsets (m : Mode) (es : Rows) := (listing m es).map Entry.offset

def demo : Rows :=
  [⟨5,9,[255],false⟩, ⟨7,9,[97,98],false⟩, ⟨10,4,dot,true⟩, ⟨12,9,[97],false⟩,
   ⟨14,4,dots,true⟩, ⟨17,2,[46,255],false⟩, ⟨20,9,[97],false⟩]

example : offsets .normal demo = [12,20,7,5] := by decide
example : offsets .all demo = [0,2,17,12,20,7,5] := by decide
example : offsets .almost demo = [17,12,20,7,5] := by decide
example : render .normal demo [] true = [97,0,97,0,97,98,0,255,0] := by decide
example : escape [10,92,97,255] = [92,120,48,97,92,120,53,99,97,92,120,102,102] := by decide
example : arena [97,0,249] [97,1,0] = true := by decide
example : arena [97,0,1] [97,0,247] = true := by decide
example : arena [128,0] [127,0] = false := by decide
example : descend true ⟨2,0,dots,true⟩ = false := by decide
example : problem false (problem true 0) = 2 := by decide

#print axioms arena_eq
#print axioms unsigned_trans
#print axioms unsigned_total
#print axioms lex_spec
#print axioms before_spec
#print axioms before_trans
#print axioms before_total
#print axioms merge_eq
#print axioms merged
#print axioms initial_width
#print axioms width_test
#print axioms fit_cons
#print axioms double_width
#print axioms pairs_perm
#print axioms rounds_perm
#print axioms law012_permutation
#print axioms pairs_length
#print axioms pairs_order
#print axioms rounds_order
#print axioms law012_order
#print axioms merge_ties
#print axioms pairs_ties
#print axioms rounds_ties
#print axioms law012_stable
#print axioms remember_spec
#print axioms collect_spec
#print axioms law011_membership
#print axioms law011_occurrences
#print axioms law011_alias
#print axioms ordinary_selected
#print axioms law011_unique
#print axioms law011_once
#print axioms place_payload
#print axioms place_lower
#print axioms place_disjoint
#print axioms packed_spec
#print axioms law011_no_special_descent
#print axioms hex_spec
#print axioms escape_spec
#print axioms escape_clean
#print axioms split_row
#print axioms decode_rows
#print axioms law011_human
#print axioms law011_zero
#print axioms law011_lossless
#print axioms law011_machine_frame
#print axioms failed_status

end Listing
