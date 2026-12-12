import Init

/- Public reference models for LAW-001 through LAW-006.
The two instruction layouts below cover the pure example's midpoint and
checked_add bodies. They presume the stated instruction and frame semantics. -/
namespace Foundations

def successor (n : Nat) := n + 1

theorem law001 (n : Nat) : successor n ≠ n :=
  Nat.succ_ne_self n

abbrev Unsigned (w : Nat) := Fin (2^w)

/- Argument positions are word offsets from the saved frame pointer. -/
structure Args where
  slot2 : Nat
  slot3 : Nat
  slot4 : Nat

inductive Expr where
  | arg2 | arg3 | arg4
  | add (left right : Expr)
  | sub (left right : Expr)
  | half (input : Expr)

def value (p : Args) : Expr → Nat
  | .arg2 => p.slot2
  | .arg3 => p.slot3
  | .arg4 => p.slot4
  | .add a b => value p a + value p b
  | .sub a b => value p a - value p b
  | .half a => value p a / 2

def safe (top : Nat) (p : Args) : Expr → Prop
  | .arg2 => p.slot2 ≤ top
  | .arg3 => p.slot3 ≤ top
  | .arg4 => p.slot4 ≤ top
  | .add a b => safe top p a ∧ safe top p b ∧ value p a + value p b ≤ top
  | .sub a b => safe top p a ∧ safe top p b ∧ value p b ≤ value p a
  | .half a => safe top p a ∧ value p a / 2 ≤ top

def middle : Expr := .add .arg3 (.half (.sub .arg2 .arg3))

def midpoint (lo hi : Nat) := value ⟨hi, lo, 0⟩ middle

theorem law002 (w : Nat) (_width : 1 ≤ w) (lo hi : Unsigned w)
    (ordered : lo.val ≤ hi.val) :
    safe (2^w - 1) ⟨hi.val, lo.val, 0⟩ middle ∧
    hi.val - lo.val < 2^w ∧ (hi.val - lo.val) / 2 < 2^w ∧
    midpoint lo.val hi.val < 2^w ∧
    midpoint lo.val hi.val = (lo.val + hi.val) / 2 ∧
    lo.val ≤ midpoint lo.val hi.val ∧ midpoint lo.val hi.val ≤ hi.val := by
  have hmax := Nat.le_sub_one_of_lt hi.isLt
  have lmax := Nat.le_trans ordered hmax
  have gap := Nat.sub_le hi.val lo.val
  have half := Nat.div_le_self (hi.val - lo.val) 2
  have cap := Nat.add_le_add_left half lo.val
  rw [Nat.add_sub_of_le ordered] at cap
  have below := Nat.lt_of_le_of_lt (Nat.le_trans half gap) hi.isLt
  have eq : lo.val + (hi.val - lo.val) / 2 = (lo.val + hi.val) / 2 := by
    rw [← Nat.mul_add_div (by decide : 2 > 0), Nat.two_mul, Nat.add_assoc,
      Nat.add_sub_of_le ordered]
  exact ⟨⟨lmax, ⟨⟨hmax, lmax, ordered⟩, Nat.le_sub_one_of_lt below⟩,
    Nat.le_trans cap hmax⟩, Nat.lt_of_le_of_lt gap hi.isLt, below,
    Nat.lt_of_le_of_lt cap hi.isLt, eq, Nat.le_add_right _ _, cap⟩

def validatedMid (lo hi : Nat) : Option Nat :=
  if lo ≤ hi then some (midpoint lo hi) else none

theorem law002_reversed (lo hi : Nat) (bad : hi < lo) :
    validatedMid lo hi = none := by
  exact ite_eq_right (Nat.not_le.mpr bad)

inductive Fault where
  | bounds | overflow | revoked | uninitialized
  deriving DecidableEq

/- The sequence itself indexes a refined slot. Mutation creates a new value
and a length-changing mutation cannot re-use this type. -/
structure Index {α : Type} (xs : List α) where
  pos : Fin xs.length

def makeIndex {α : Type} (xs : List α) (i : Int) : Except Fault (Index xs) :=
  if h : 0 ≤ i ∧ i < (xs.length : Int) then
    .ok ⟨⟨i.toNat, (Int.toNat_lt h.1).mpr h.2⟩⟩
  else .error .bounds

def atIndex {α : Type} (xs : List α) (j : Index xs) : α :=
  xs.get j.pos

theorem law003_create {α : Type} (xs : List α) (i : Int) :
    (∃ j, makeIndex xs i = .ok j ∧ (j.pos.val : Int) = i) ↔
    0 ≤ i ∧ i < (xs.length : Int) := by
  unfold makeIndex
  split
  · rename_i valid
    exact ⟨fun _ => valid, fun _ => ⟨_, rfl, Int.toNat_of_nonneg valid.1⟩⟩
  · rename_i invalid
    constructor
    · rintro ⟨_, h, _⟩
      cases h
    · intro h
      exact False.elim (invalid h)

theorem law003_failure {α : Type} (xs : List α) (i : Int) :
    makeIndex xs i = .error .bounds ↔ i < 0 ∨ (xs.length : Int) ≤ i := by
  unfold makeIndex
  split
  · rename_i valid
    constructor
    · intro h
      cases h
    · rintro (lo | hi)
      · exact False.elim (Int.not_le.mpr lo valid.1)
      · exact False.elim (Int.not_le.mpr valid.2 hi)
  · rename_i invalid
    refine ⟨fun _ => ?_, fun _ => rfl⟩
    rcases Int.lt_or_le i 0 with lo | hi
    · exact .inl lo
    · exact .inr (Int.not_lt.mp (fun upper => invalid ⟨hi, upper⟩))

theorem law003_access {α : Type} (xs : List α) (i : Int) (j : Index xs)
    (made : makeIndex xs i = .ok j) :
    0 ≤ i ∧ i < (xs.length : Int) ∧
    (j.pos.val : Int) = i ∧ xs[i.toNat]? = some (atIndex xs j) := by
  unfold makeIndex at made
  split at made
  · rename_i valid
    cases made
    exact ⟨valid.1, valid.2, Int.toNat_of_nonneg valid.1,
      List.getElem?_eq_getElem ((Int.toNat_lt valid.1).mpr valid.2)⟩
  · cases made

theorem law003_empty {α : Type} (i : Int) :
    makeIndex ([] : List α) i = .error .bounds :=
  (law003_failure _ _).mpr (Int.lt_or_le i 0)

def room : Expr := .sub .arg4 .arg2
def sum : Expr := .add .arg3 .arg2

def checkedAdd (top a b : Nat) : Except Fault Nat :=
  let p : Args := ⟨b, a, top⟩
  if value p .arg3 ≤ value p room then .ok (value p sum) else .error .overflow

theorem law004 (w : Nat) (_width : 1 ≤ w) (a b : Unsigned w) :
    let top := 2^w - 1
    let p : Args := ⟨b.val, a.val, top⟩
    safe top p room ∧
    (value p .arg3 ≤ value p room → safe top p sum) ∧
    (∀ c, checkedAdd top a.val b.val = .ok c ↔ a.val + b.val < 2^w ∧ c = a.val + b.val) ∧
    (checkedAdd top a.val b.val = .error .overflow ↔ 2^w ≤ a.val + b.val) := by
  have bound := Nat.le_sub_one_of_lt b.isLt
  have cap : a.val ≤ 2^w - 1 - b.val ↔ a.val + b.val < 2^w :=
    (Nat.le_sub_iff_add_le bound).trans
      (Nat.le_sub_one_iff_lt (Nat.lt_of_le_of_lt (Nat.zero_le _) a.isLt))
  have left := Nat.le_sub_one_of_lt a.isLt
  refine ⟨⟨Nat.le_refl _, bound, bound⟩,
    fun h => ⟨left, bound, Nat.le_sub_one_of_lt (cap.mp h)⟩, ?_, ?_⟩
  · intro c
    simp only [checkedAdd, room, sum, value]
    split
    · rename_i valid
      exact ⟨fun h => ⟨cap.mp valid, (Except.ok.inj h).symm⟩,
        fun h => congrArg Except.ok h.2.symm⟩
    · rename_i invalid
      constructor
      · intro h
        cases h
      · intro h
        exact False.elim (invalid (cap.mpr h.1))
  · simp only [checkedAdd, room, value]
    split
    · rename_i valid
      constructor
      · intro h
        cases h
      · intro h
        exact False.elim (Nat.not_le.mpr (cap.mp valid) h)
    · rename_i invalid
      exact ⟨fun _ => Nat.not_lt.mp (fun below => invalid (cap.mpr below)),
        fun _ => rfl⟩

def encoded : Except Fault Nat → Int
  | .ok n => (n : Int)
  | .error _ => -1

theorem law004_encoding (top a b : Nat) (valid : b ≤ top) :
    encoded (checkedAdd top a b) =
    if a+b ≤ top then ((a+b : Nat) : Int) else -1 := by
  simp only [checkedAdd, value, room, sum, Nat.le_sub_iff_add_le valid]
  split <;> rfl

/- Fixed-width aligned word events. A permit binds a concrete allocation,
its authority generation, and one actor. Reads and writes have different
initialization rules. end-of-life and move each advance the generation. -/
abbrev Word := Fin (2^64)

structure Region where
  allocation : Nat
  generation : Nat
  owner : Nat
  live : Bool
  baseWord : Nat
  cells : List (Option Word)

structure Permit where
  allocation : Nat
  generation : Nat
  owner : Nat

def permit (r : Region) : Permit := ⟨r.allocation, r.generation, r.owner⟩

def move (r : Region) (next : Nat) : Region :=
  {r with owner := next, generation := r.generation + 1}

def release (r : Region) : Region :=
  {r with live := false, generation := r.generation + 1}

def reuse (r : Region) (id who : Nat) (xs : List (Option Word)) : Region :=
  ⟨id, r.generation + 1, who, true, r.baseWord, xs⟩

inductive Action where
  | read
  | write (data : Word)

structure Result where
  addr : Nat
  data : Word
  after : Region

def access (r : Region) (p : Permit) (actor : Nat) (i : Int) (op : Action) :
    Except Fault Result :=
  if r.live = true ∧ r.allocation = p.allocation ∧ r.generation = p.generation ∧
      r.owner = p.owner ∧ p.owner = actor then
    match makeIndex r.cells i with
    | .error e => .error e
    | .ok j =>
      let off := 8 * (r.baseWord + j.pos.val)
      match op with
      | .read =>
        match atIndex r.cells j with
        | some v => .ok ⟨off, v, r⟩
        | none => .error .uninitialized
      | .write v =>
        .ok ⟨off, v, {r with cells := r.cells.set j.pos.val (some v)}⟩
  else .error .revoked

theorem law005 (r : Region) (p : Permit) (actor : Nat) (i : Int)
    (op : Action) (result : Result) (ok : access r p actor i op = .ok result) :
    r.live = true ∧ r.allocation = p.allocation ∧ r.generation = p.generation ∧
    r.owner = actor ∧ p.owner = actor ∧ 0 ≤ i ∧ i < (r.cells.length : Int) ∧
    result.addr = 8 * (r.baseWord + i.toNat) ∧ result.addr % 8 = 0 ∧
    8 * r.baseWord ≤ result.addr ∧ result.addr + 7 < 8 * (r.baseWord + r.cells.length) ∧
    match op with
    | .read => r.cells[i.toNat]? = some (some result.data) ∧ result.after = r
    | .write v => result.data = v ∧
        result.after = {r with cells := r.cells.set i.toNat (some v)} := by
  unfold access at ok
  split at ok
  · rename_i auth
    obtain ⟨live, allocation, generation, owner, who⟩ := auth
    split at ok
    · cases ok
    · rename_i j made
      obtain ⟨lo, hi, valueEq, elem⟩ := law003_access _ _ _ made
      have same : j.pos.val = i.toNat := by omega
      have bound := (Int.toNat_lt lo).mpr hi
      refine ⟨live, allocation, generation, owner.trans who, who, lo, hi, ?_⟩
      cases op with
      | read =>
        dsimp only at ok
        split at ok
        · rename_i v read
          cases ok
          rw [read] at elem
          simp only [same]
          exact ⟨True.intro, Nat.mul_mod_right _ _, by omega, by omega, elem, True.intro⟩
        · cases ok
      | write v =>
        cases ok
        simp only [same]
        exact ⟨True.intro, Nat.mul_mod_right _ _, by omega, by omega, True.intro, True.intro⟩
  · cases ok

theorem stale (r : Region) (p : Permit) (actor : Nat) (i : Int) (op : Action)
    (old : p.generation < r.generation) : access r p actor i op = .error .revoked := by
  unfold access
  apply ite_eq_right
  intro h
  have := h.2.2.1
  omega

theorem law005_move (r : Region) (next actor : Nat) (i : Int) (op : Action) :
    access (move r next) (permit r) actor i op = .error .revoked :=
  stale _ _ _ _ _ (Nat.lt_succ_self _)

theorem law005_release (r : Region) (p : Permit) (actor : Nat) (i : Int) (op : Action) :
    access (release r) p actor i op = .error .revoked := by
  unfold access
  apply ite_eq_right
  intro h
  exact Bool.false_ne_true h.1

theorem law005_reuse (r : Region) (id next actor : Nat) (xs : List (Option Word))
    (i : Int) (op : Action) :
    (reuse (release r) id next xs).baseWord = r.baseWord ∧
    access (reuse (release r) id next xs) (permit r) actor i op = .error .revoked := by
  exact ⟨rfl, stale _ _ _ _ _ (Nat.lt_succ_of_lt (Nat.lt_succ_self _))⟩

/- Every phase ends with a completion barrier. A slot either has an exclusive
owner or is shared read-only. Each actor numbers its own operations. -/
structure Event where
  phase : Nat
  actor : Nat
  step : Nat
  slot : Nat
  writes : Bool

abbrev Policy := Nat → Nat → Option Nat

def admitted (policy : Policy) (e : Event) : Prop :=
  match policy e.phase e.slot with
  | some owner => e.actor = owner
  | none => e.writes = false

def conflicts (a b : Event) : Prop :=
  8 * a.slot < 8 * b.slot + 8 ∧ 8 * b.slot < 8 * a.slot + 8 ∧
  (a.writes = true ∨ b.writes = true)

def before (a b : Event) : Prop :=
  a.phase < b.phase ∨ (a.phase = b.phase ∧ a.actor = b.actor ∧ a.step < b.step)

theorem law006 (policy : Policy) (a b : Event) (allowA : admitted policy a)
    (allowB : admitted policy b) (conflict : conflicts a b)
    (distinct : (a.phase, a.actor, a.step) ≠ (b.phase, b.actor, b.step)) :
    before a b ∨ before b a := by
  obtain ⟨start, finish, writes⟩ := conflict
  rcases Nat.lt_trichotomy a.phase b.phase with early | phase | late
  · exact .inl (.inl early)
  · have same : a.slot = b.slot := by omega
    unfold admitted at allowA allowB
    rw [phase, same] at allowA
    cases h : policy b.phase b.slot with
    | none =>
      rw [h] at allowA allowB
      rcases writes with wa | wb
      · exact False.elim (Bool.false_ne_true (allowA.symm.trans wa))
      · exact False.elim (Bool.false_ne_true (allowB.symm.trans wb))
    | some owner =>
      rw [h] at allowA allowB
      have who : a.actor = b.actor := Eq.trans allowA (Eq.symm allowB)
      rcases Nat.lt_trichotomy a.step b.step with first | eq | last
      · exact .inl (.inr ⟨phase, who, first⟩)
      · exact False.elim (distinct (by rw [phase, who, eq]))
      · exact .inr (.inr ⟨phase.symm, who.symm, last⟩)
  · exact .inr (.inl late)

def owners : Policy := fun phase slot => if slot = 0 then some phase else none

example : admitted owners ⟨0,0,0,0,true⟩ ∧ admitted owners ⟨1,1,0,0,true⟩ :=
  ⟨rfl, rfl⟩

example : ¬ admitted owners ⟨0,1,0,0,true⟩ := Nat.noConfusion

example : admitted owners ⟨0,1,0,1,false⟩ ∧ ¬ admitted owners ⟨0,2,0,1,true⟩ :=
  ⟨rfl, fun h => Bool.false_ne_true (Eq.symm h)⟩

/- Exact layouts for this example. Lists use bytes on AMD64 and 32-bit
little-endian instruction words on AArch64. Binary operations first push
the left operand and then move the right operand aside before popping. -/
inductive ISA where
  | amd64
  | arm64

abbrev Code := List Nat

def start : ISA → Code
  | .amd64 => [0x55,0x48,0x89,0xe5,0x48,0x81,0xec,0,0,0,0]
  | .arm64 => [0xa9bf7b9d,0xaa1c03fd,0xd2800002,0xcb020f9c]

def stop : ISA → Code
  | .amd64 => [0xc9,0xc3]
  | .arm64 => [0xaa1d03fc,0xa8c17b9d,0xd65f03c0]

def load (slot : Nat) : ISA → Code
  | .amd64 => [0x48,0x8b,0x85,8*slot,0,0,0]
  | .arm64 => [0xd2800002 + 32*slot,0x8b020fa2,0xf9400040]

def push : ISA → Code
  | .amd64 => [0x50]
  | .arm64 => [0xf81f8f80]

def pop : ISA → Code
  | .amd64 => [0x48,0x89,0xc1,0x58]
  | .arm64 => [0xaa0003e1,0xf8408780]

def emit (t : ISA) : Expr → Code
  | .arg2 => load 2 t
  | .arg3 => load 3 t
  | .arg4 => load 4 t
  | .add a b => emit t a ++ push t ++ emit t b ++ pop t ++
    match t with
    | .amd64 => [0x48,0x01,0xc8]
    | .arm64 => [0x8b010000]
  | .sub a b => emit t a ++ push t ++ emit t b ++ pop t ++
    match t with
    | .amd64 => [0x48,0x29,0xc8]
    | .arm64 => [0xcb010000]
  | .half a => emit t a ++ push t ++
    match t with
    | .amd64 => [0x48,0xc7,0xc0,2,0,0,0] ++ pop t ++ [0x48,0x99,0x48,0xf7,0xf9]
    | .arm64 => [0xd2800040] ++ pop t ++ [0x9ac10c00]

def midBody (t : ISA) : Code := start t ++ emit t middle ++ stop t

/- Compare signed a with top-b. A false comparison skips the sum. A true
comparison executes the sum and jumps over the -1 overflow sentinel. -/
def addBody (t : ISA) : Code :=
  let inputs := start t ++ emit t .arg3 ++ push t ++ emit t room ++ pop t
  let success := emit t sum
  match t with
  | .amd64 => inputs ++
    [0x48,0x39,0xc8,0x0f,0x9e,0xc0,0x0f,0xb6,0xc0,0x48,0x85,0xc0,
     0x0f,0x84,success.length + 5,0,0,0] ++ success ++
    [0xe9,7,0,0,0,0x48,0xc7,0xc0,0xff,0xff,0xff,0xff] ++ stop t
  | .arm64 => inputs ++
    [0xeb01001f,0x9a9fc7e0,0xf100001f,0x54000041,0x14000002 + success.length] ++
    success ++ [0x14000005,0xd29fffe0,0xf2bfffe0,0xf2dfffe0,0xf2ffffe0] ++ stop t

example : midpoint 0 255 = 127 := rfl
example : encoded (checkedAdd 255 254 1) = 255 := rfl
example : encoded (checkedAdd 255 255 1) = -1 := rfl

def exampleRegion : Region := ⟨7, 2, 1, true, 128, [none, some ⟨42, by decide⟩]⟩

example : access exampleRegion (permit exampleRegion) 1 0 .read =
    .error .uninitialized := rfl

example : access exampleRegion (permit exampleRegion) 1 1 .read =
    .ok ⟨1032, ⟨42, by decide⟩, exampleRegion⟩ := rfl

example : access exampleRegion (permit exampleRegion) 1 2 .read =
    .error .bounds := rfl

#print axioms law001
#print axioms law002
#print axioms law002_reversed
#print axioms law003_create
#print axioms law003_failure
#print axioms law003_access
#print axioms law003_empty
#print axioms law004
#print axioms law004_encoding
#print axioms law005
#print axioms stale
#print axioms law005_move
#print axioms law005_release
#print axioms law005_reuse
#print axioms law006

end Foundations
