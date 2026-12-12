import Init

namespace Parallel

/-- A point is a dynamic operation number in one process and phase.
    Phase 0 precedes clone, 1 contains both predicates, and 2 follows join. -/
structure Point where
  phase : Nat
  child : Bool
  step : Nat
  deriving DecidableEq

inductive Space where
  | image
  | localTo (child : Bool)
  deriving DecidableEq

structure Access where
  point : Point
  space : Space
  start : Nat
  width : Nat
  writes : Bool
  atomic : Bool
  deriving DecidableEq

/-- A local store always targets the current process's private snapshot.
    Image reads include instruction fetches. No shared writer or atomics. -/
inductive Op where
  | fetch (address bytes : Nat)
  | load (address bytes : Nat)
  | store (address bytes : Nat)

def access (p : Point) : Op → Access
  | .fetch a n => ⟨p,.image,a,n,false,false⟩
  | .load a n => ⟨p,.localTo p.child,a,n,false,false⟩
  | .store a n => ⟨p,.localTo p.child,a,n,true,false⟩

structure Schedule where
  setup : List Op
  left : List Op
  right : List Op
  afterJoin : List Op

def code (t : Schedule) (phase : Nat) (child : Bool) : List Op :=
  match phase, child with
  | 0, false => t.setup
  | 1, true => t.left
  | 1, false => t.right
  | 2, false => t.afterJoin
  | _, _ => []

def eventAt (t : Schedule) (p : Point) :=
  (code t p.phase p.child)[p.step]?.map (access p)

def issued (t : Schedule) (e : Access) := eventAt t e.point = some e

def authority (e : Access) : Prop :=
  e.atomic = false ∧
  match e.space with
  | .image => e.writes = false
  | .localTo owner => e.point.child = owner

def authorized (e : Access) :=
  e.point.phase ≤ 2 ∧ (e.point.child = true → e.point.phase = 1) ∧ authority e

def overlaps (a b : Access) :=
  a.space = b.space ∧ 0 < a.width ∧ 0 < b.width ∧
  a.start < b.start + b.width ∧ b.start < a.start + a.width

def conflict (a b : Access) := overlaps a b ∧ (a.writes = true ∨ b.writes = true)

def before (a b : Access) :=
  a.point.phase < b.point.phase ∨
    (a.point.phase = b.point.phase ∧ a.point.child = b.point.child ∧ a.point.step < b.point.step)

theorem op_authority (p : Point) (op : Op) : authority (access p op) := by
  cases op <;> exact ⟨rfl,rfl⟩

theorem phase_limits (t : Schedule) (p : Point) (op : Op)
    (present : (code t p.phase p.child)[p.step]? = some op) :
    p.phase ≤ 2 ∧ (p.child = true → p.phase = 1) := by
  rcases p with ⟨phase,actor,i⟩
  match phase,actor with
  | 0,false => exact ⟨by dsimp only; omega, fun bad => by cases bad⟩
  | 1,true => exact ⟨by dsimp only; omega, fun _ => rfl⟩
  | 1,false => exact ⟨by dsimp only; omega, fun _ => rfl⟩
  | 2,false => exact ⟨by dsimp only; omega, fun bad => by cases bad⟩
  | 0,true | 2,true | _+3,_ => simp [code] at present

theorem issued_authorized (t : Schedule) (e : Access) (mem : issued t e) : authorized e := by
  obtain ⟨op,idx,same⟩ := Option.map_eq_some_iff.mp mem
  obtain ⟨bounded,actor⟩ := phase_limits _ _ _ idx
  exact ⟨bounded,actor,same ▸ op_authority _ _⟩

theorem single_point (t : Schedule) (a b : Access) (ha : issued t a) (hb : issued t b)
    (eq : a.point = b.point) : a = b := by
  unfold issued at ha hb
  rw [eq] at ha
  exact Option.some.inj (ha.symm.trans hb)

theorem no_shared_store (e : Access) (h : authorized e) (shared : e.space = .image) :
    e.writes = false := by
  have rule := h.2.2.2
  rw [shared] at rule
  exact rule

theorem no_mixed_atomic (e : Access) (h : authorized e) : e.atomic = false := h.2.2.1

theorem owner_only (e : Access) (h : authorized e) (owner : Bool)
    (privateSlot : e.space = .localTo owner) : e.point.child = owner := by
  have rule := h.2.2.2
  rw [privateSlot] at rule
  exact rule

theorem conflict_owner (a b : Access) (ha : authorized a) (hb : authorized b)
    (bad : conflict a b) : a.point.child = b.point.child := by
  have same := bad.1.1
  cases h : a.space with
  | image =>
    have readA := no_shared_store a ha h
    have readB := no_shared_store b hb (same.symm.trans h)
    rcases bad.2 with w | w
    · exact False.elim (Bool.false_ne_true (readA.symm.trans w))
    · exact False.elim (Bool.false_ne_true (readB.symm.trans w))
  | localTo owner =>
    exact (owner_only _ ha owner h).trans (owner_only _ hb owner (same.symm.trans h)).symm

theorem snapshots_exclude_conflict (t : Schedule) (a b : Access)
    (ha : issued t a) (hb : issued t b) (different : a.point.child ≠ b.point.child) :
    ¬ conflict a b :=
  fun bad => different (conflict_owner _ _ (issued_authorized _ _ ha) (issued_authorized _ _ hb) bad)

theorem law006 (t : Schedule) (a b : Access) (ha : issued t a) (hb : issued t b)
    (different : a ≠ b) (bad : conflict a b) : before a b ∨ before b a := by
  have actor := conflict_owner _ _ (issued_authorized _ _ ha) (issued_authorized _ _ hb) bad
  rcases Nat.lt_trichotomy a.point.phase b.point.phase with lt | same | gt
  · exact .inl (.inl lt)
  · rcases Nat.lt_trichotomy a.point.step b.point.step with earlier | eq | later
    · exact .inl (.inr ⟨same,actor,earlier⟩)
    · apply False.elim
      apply different
      apply single_point _ _ _ ha hb
      exact Point.mk.injEq _ _ _ _ _ _ |>.mpr ⟨same,actor,eq⟩
    · exact .inr (.inr ⟨same.symm,actor.symm,later⟩)
  · exact .inr (.inl gt)

/-- A byte-addressed private view starts as an identical snapshot.
    Updates are process-local even at equal numeric addresses. -/
abbrev Heap := Nat → BitVec 8
abbrev Views := Bool → Heap

def clone (h : Heap) : Views := fun _ => h

def write (views : Views) (who : Bool) (address : Nat) (value : BitVec 8) : Views :=
  fun actor pos => if actor = who ∧ pos = address then value else views actor pos

def stores (views : Views) (actor : Bool) : List (Nat × BitVec 8) → Views
  | [] => views
  | (a,b) :: rest => stores (write views actor a b) actor rest

theorem private_updates (views : Views) (actor other : Bool) (writes : List (Nat × BitVec 8))
    (distinct : other ≠ actor) (offset : Nat) :
    stores views actor writes other offset = views other offset := by
  induction writes generalizing views with
  | nil => rfl
  | cons head rest ih =>
    rcases head with ⟨address,value⟩
    rw [stores, ih]
    simp [write, distinct]

theorem snapshot (h : Heap) (actor : Bool) (writes : List (Nat × BitVec 8)) (addr : Nat) :
    stores (clone h) actor writes (!actor) addr = h addr :=
  private_updates _ _ _ _ (by cases actor <;> decide) _

/- The runtime consumes a 32-bit wait status. Both target decoders
   subtract in 32 bits. x86 masks after shifting a 32-bit register,
   AArch64 masks a shifted zero-extended status against a 64-bit word. -/
inductive ISA where
  | x86 | arm
  deriving DecidableEq

abbrev Status := BitVec 32
abbrev Word := BitVec 64

def bit (b : Bool) : Word := if b then 1 else 0

def childExit (b : Bool) : Status := 48 + BitVec.ofNat 32 b.toNat
def normal (b : Bool) : Status := childExit b <<< 8

def masked (arch : ISA) (delta : Status) (right : Bool) : Word :=
  match arch with
  | .x86 => ((delta >>> 8) &&& (bit right).setWidth 32).zeroExtend 64
  | .arm => (bit right) &&& ((delta.zeroExtend 64) >>> 8)

/-- The positive PID premise comes from the parent branch of clone.
    On denial, the native error path exits with code 74. -/
def join (arch : ISA) (expected returned : Int) (raw : Status) (right : Bool) : Option Word :=
  let delta := raw - 0x3000
  if returned = expected ∧ (delta = 0 ∨ delta = 0x100)
  then some (masked arch delta right)
  else none

theorem tag_false (raw : Status) : raw - 0x3000 = 0 ↔ raw = normal false := by
  rw [BitVec.sub_eq_iff_eq_add]
  rfl

theorem tag_true (raw : Status) : raw - 0x3000 = 0x100 ↔ raw = normal true := by
  rw [BitVec.sub_eq_iff_eq_add]
  rfl

theorem mask_spec (arch : ISA) (left right : Bool) :
    masked arch (normal left - 0x3000) right = bit (left && right) := by
  cases arch <;> cases left <;> cases right <;> decide

theorem eager (arch : ISA) (pid : Int) (left right : Bool) :
    join arch pid pid (normal left) right = some (bit (left && right)) := by
  have valid : normal left - 0x3000 = 0 ∨ normal left - 0x3000 = 0x100 := by
    cases left <;> decide
  unfold join
  dsimp only
  rw [ite_eq_left ⟨rfl,valid⟩, mask_spec]

theorem joined_iff (arch : ISA) (pid returned : Int) (raw : Status) (right : Bool) (result : Word) :
    join arch pid returned raw right = some result ↔
      returned = pid ∧ ∃ left, raw = normal left ∧ result = bit (left && right) := by
  constructor
  · intro ok
    unfold join at ok
    dsimp only at ok
    split at ok
    · next h =>
        refine ⟨h.1,?_⟩
        have same := (Option.some.inj ok).symm
        cases h.2 with
        | inl f =>
          obtain rfl := (tag_false raw).mp f
          exact ⟨false,rfl,same.trans (mask_spec _ _ _)⟩
        | inr t =>
          obtain rfl := (tag_true raw).mp t
          exact ⟨true,rfl,same.trans (mask_spec _ _ _)⟩
    · cases ok
  · rintro ⟨rfl,left,rfl,rfl⟩
    exact eager _ _ _ _

theorem wrong_pid (arch : ISA) (pid returned : Int) (raw : Status) (right : Bool)
    (wrong : returned ≠ pid) : join arch pid returned raw right = none := by
  simp [join, wrong]

theorem abnormal (arch : ISA) (pid returned : Int) (raw : Status) (right : Bool)
    (bad : raw ≠ normal false ∧ raw ≠ normal true) :
    join arch pid returned raw right = none := by
  unfold join
  dsimp only
  rw [ite_eq_right (fun h => h.2.elim (fun f => bad.1 ((tag_false _).mp f))
    (fun t => bad.2 ((tag_true _).mp t)))]

theorem signal_rejected (arch : ISA) (pid returned : Int) (raw : Status) (right : Bool)
    (signal : raw.toNat % 256 ≠ 0) : join arch pid returned raw right = none := by
  apply abnormal
  constructor <;> intro h <;> apply signal <;> rw [h] <;> decide


def runPair (arch : ISA) (pid returned : Int) (raw : Status)
    (right : Option Bool) : Option Word :=
  if pid > 0 then right.bind (join arch pid returned raw) else none

theorem successful_join (arch : ISA) (pid returned : Int) (raw : Status)
    (right : Option Bool) (result : Word) :
    runPair arch pid returned raw right = some result ↔
      0 < pid ∧ returned = pid ∧
      ∃ l r, raw = normal l ∧ right = some r ∧ result = bit (l && r) := by
  unfold runPair
  by_cases positive : pid > 0
  · rw [ite_eq_left positive]
    cases right with
    | none => simp
    | some r =>
      change join arch pid returned raw r = some result ↔ _
      rw [joined_iff]
      constructor
      · rintro ⟨same,l,word,out⟩
        exact ⟨positive,same,l,r,word,rfl,out⟩
      · rintro ⟨_,same,l,b,word,eq,out⟩
        obtain rfl := Option.some.inj eq
        exact ⟨same,l,word,out⟩
  · rw [ite_eq_right positive]
    exact ⟨(fun h => by cases h), fun h => False.elim (positive h.1)⟩

def resume (t : Schedule) (result : Option Word) :=
  { t with afterJoin := if result.isSome then t.afterJoin else [] }

theorem no_continuation (t : Schedule) (e : Access) (post : e.point.phase = 2) :
    ¬ issued (resume t none) e := by
  unfold issued eventAt
  rw [post]
  cases e.point.child <;> simp [code,resume]

theorem after_join (t : Schedule) (e : Access) (arch : ISA) (pid returned : Int)
    (raw : Status) (right : Option Bool) (post : e.point.phase = 2)
    (exec : issued (resume t (runPair arch pid returned raw right)) e) :
    0 < pid ∧ returned = pid ∧ ∃ l r, raw = normal l ∧ right = some r := by
  cases h : runPair arch pid returned raw right with
  | none =>
    rw [h] at exec
    exact False.elim (no_continuation t e post exec)
  | some word =>
    obtain ⟨pos,same,l,r,status,yes,_⟩ := (successful_join _ _ _ _ _ _).mp h
    exact ⟨pos,same,l,r,status,yes⟩

theorem eager_failure (arch : ISA) (pid : Int) :
    runPair arch pid pid (normal false) none = none ∧
    runPair arch pid pid (BitVec.ofNat 32 (74*256)) (some false) = none := by
  constructor
  · simp [runPair]
  · have denied := abnormal arch pid pid (BitVec.ofNat 32 (74*256)) false (by decide)
    simp [runPair, denied]

def inRange (v : Int) := decide (0 ≤ v) && decide (v < 100)

def exampleResult (arch : ISA) (pid x y : Int) :=
  runPair arch pid pid (normal (inRange x)) (some (inRange y))

theorem example_value (arch : ISA) (pid x y : Int) (pos : 0 < pid) :
    exampleResult arch pid x y = some (bit (inRange x && inRange y)) := by
  unfold exampleResult runPair
  rw [ite_eq_left pos]
  exact eager _ _ _ _

theorem accepted (arch : ISA) (pid x y : Int) (pos : 0 < pid) :
    exampleResult arch pid x y = some 1 ↔ 0 ≤ x ∧ x < 100 ∧ 0 ≤ y ∧ y < 100 := by
  have one (b : Bool) : some (bit b) = some 1 ↔ b = true := by cases b <;> decide
  rw [example_value _ _ _ _ pos, one]
  simp [inRange, and_assoc]

theorem past_end (arch : ISA) (pid x y : Int) (pos : 0 < pid) (bad : x ≥ 100 ∨ y ≥ 100) :
    exampleResult arch pid x y ≠ some 1 := by
  intro yes
  have ok := (accepted _ _ _ _ pos).mp yes
  omega

/- Instruction layouts for examples/parallel.kn. Each piece represents
   an x86-64 byte sequence or AArch64 little-endian words. The header,
   argument parsing and decimal output stub are outside this region. -/
inductive Block where
  | range | setup | fork | left | finish | savePid | right | wait | result
  deriving DecidableEq

def blocks : List Block := [.range,.setup,.fork,.left,.finish,.savePid,.right,.wait,.result]

def index_x86 (i : Nat) :=
  [0x48,0xc7,0xc0,i,0,0,0, 0x48,0x3d,2,0,0,0, 0x72,2, 0x0f,0x0b, 0x0f,0xae,0xe8,
   0x48,0x8b,0x84,0xc5,0xf0,0xff,0xff,0xff,0x50]

def argument_x86 (displacement : Nat) := [0x48,0x8b,0x85,displacement,0,0,0]

def call_x86 (displacement : Nat) (rel : List Nat) :=
  argument_x86 displacement ++ [0x50] ++ index_x86 0 ++ index_x86 1 ++
  [0xe8] ++ rel ++ [0x48,0x81,0xc4,0x18,0,0,0]

def compare_x86 (a b cc : Nat) :=
  argument_x86 a ++ [0x50] ++ argument_x86 b ++
  [0x48,0x89,0xc1,0x58,0x48,0x39,0xc8,0x0f,cc,0xc0,0x0f,0xb6,0xc0]

def fail_x86 := [0xbf,74,0,0,0,0xb8,60,0,0,0,0x0f,0x05,0x0f,0x0b]

def x86 : Block → List Nat
  | .range =>
    [0x55,0x48,0x89,0xe5,0x48,0x81,0xec,0,0,0,0] ++ compare_x86 24 32 0x9e ++
    [0x48,0x85,0xc0,0x0f,0x84,0x1c,0,0,0] ++ compare_x86 32 16 0x9c ++ [0xc9,0xc3]
  | .setup =>
    [0x55,0x48,0x89,0xe5,0x48,0x81,0xec,24,0,0,0,
     0x48,0xc7,0xc0,0,0,0,0,0x50, 0x48,0xc7,0xc0,100,0,0,0,0x50,
     0x58,0x48,0x89,0x85,0xf8,0xff,0xff,0xff, 0x58,0x48,0x89,0x85,0xf0,0xff,0xff,0xff]
  | .fork =>
    [0xbf,17,0,0,0,0x31,0xf6,0x31,0xd2,0x45,0x31,0xd2,0x45,0x31,0xc0,
     0xb8,56,0,0,0,0x0f,5,0x48,0x85,0xc0,0x79,0x0e] ++ fail_x86 ++ [0x0f,0x85,0x5a,0,0,0]
  | .left => call_x86 24 [0x11,0xff,0xff,0xff]
  | .finish => [0x8d,0x78,48,0xb8,60,0,0,0,0x0f,5,0x0f,0x0b]
  | .savePid => [0x50]
  | .right => call_x86 16 [0xb6,0xfe,0xff,0xff]
  | .wait =>
    [0x49,0x89,0xc0,0x48,0x8b,0x3c,0x24,0x48,0x89,0xe6,0x31,0xd2,0x45,0x31,0xd2,
     0xb8,61,0,0,0,0x0f,5,0x48,0x39,0xf8,0x75,0x1d,
     0x8b,4,0x24,0x48,0x83,0xc4,8,0x2d,0,0x30,0,0,0x74,7,0x3d,0,1,0,0,0x75,8,
     0xc1,0xe8,8,0x44,0x21,0xc0,0xeb,0x0e] ++ fail_x86
  | .result =>
    [0x48,0x89,0x85,0xe8,0xff,0xff,0xff, 0x48,0x8b,0x85,0xe8,0xff,0xff,0xff,
     0x48,0x85,0xc0,0x0f,0x84,12,0,0,0, 0x48,0xc7,0xc0,1,0,0,0,0xe9,7,0,0,0,
     0x48,0xc7,0xc0,0,0,0,0,0xc9,0xc3]


def arguments_arm (imm : Nat) := [imm,0x8b020fa2,0xf9400040]

def index_arm (imm : Nat) :=
  [imm,0xf100081f,0x54000043,0xd4200000,0xd5033f9f,0xd5033fdf,
   0xd2800042,0xcb020fa2,0xf8607840,0xf81f8f80]

def call_arm (imm branch : Nat) :=
  arguments_arm imm ++ [0xf81f8f80] ++ index_arm 0xd2800000 ++
  index_arm 0xd2800020 ++ [branch,0x9100639c]

def compare_arm (a b cc : Nat) :=
  arguments_arm a ++ [0xf81f8f80] ++ arguments_arm b ++
  [0xaa0003e1,0xf8408780,0xeb01001f,cc]

def leave_arm := [0xaa1d03fc,0xa8c17b9d,0xd65f03c0]
def fail_arm := [0xd2800940,0xd2800ba8,0xd4000001,0xd4200000]

def arm : Block → List Nat
  | .range =>
    [0xa9bf7b9d,0xaa1c03fd,0xd2800002,0xcb020f9c] ++
    compare_arm 0xd2800062 0xd2800082 0x9a9fc7e0 ++
    [0xf100001f,0x54000041,0x1400000c] ++
    compare_arm 0xd2800082 0xd2800042 0x9a9fa7e0 ++ leave_arm
  | .setup =>
    [0xa9bf7b9d,0xaa1c03fd,0xd2800062,0xcb020f9c,
     0xd2800000,0xf81f8f80,0xd2800c80,0xf81f8f80,
     0xf8408780,0xd2800022,0xcb020fa2,0xf9000040,
     0xf8408780,0xd2800042,0xcb020fa2,0xf9000040]
  | .fork =>
    [0xd2800220,0xd2800001,0xd2800002,0xd2800003,0xd2800004,
     0xd2801b88,0xd4000001,0xb6f800a0] ++ fail_arm ++ [0xb4000040,0x1400001f]
  | .left => call_arm 0xd2800062 0x97ffffaa
  | .finish => [0x9100c000,0xd2800ba8,0xd4000001,0xd4200000]
  | .savePid => [0xf81f8f80]
  | .right => call_arm 0xd2800042 0x97ffff8b
  | .wait =>
    [0xaa0003ea,0xf9400389,0xaa0903e0,0xaa1c03e1,
     0xd2800002,0xd2800003,0xd2802088,0xd4000001,0xeb09001f,0x54000121,
     0xb840878b,0x5286000c,0x4b0c016b,0x3400006b,0x7104017f,0x54000061,
     0x8a4b2140,0x14000005] ++ fail_arm
  | .result =>
    [0xd2800062,0xcb020fa2,0xf9000040,0xd2800062,0xcb020fa2,0xf9400040,
     0xf100001f,0x54000041,0x14000003,0xd2800020,0x14000002,0xd2800000] ++ leave_arm

def body : ISA → List Nat
  | .x86 => blocks.flatMap x86
  | .arm => blocks.flatMap arm

/-- Fields at the example's ELF offsets. These projections are only used
    on images checked equal to the exact layouts above. -/
structure Controls where
  flags : Nat
  cloneCall : Nat
  exitCall : Nat
  waitCall : Nat
  childBias : Nat
  waitBase : Status
  trueDelta : Status
  errorCode : Nat
  parentTarget : Int
  leftCall : Int
  rightCall : Int
  deriving DecidableEq

def u32 (bytes : List Nat) (atPC : Nat) :=
  let i := atPC - 176
  bytes[i]?.getD 0 + 256 * (bytes[i+1]?.getD 0 + 256 *
    (bytes[i+2]?.getD 0 + 256 * bytes[i+3]?.getD 0))

def relative (bits : Nat) (v : Nat) : Int :=
  if v < 2^(bits-1) then v else (v : Int) - (2^bits : Nat)

def fields (arch : ISA) (units : List Nat) : Controls :=
  match arch with
  | .x86 =>
    let get := u32 units
    let call := fun addr => (addr : Int) + 5 + relative 32 (get (addr.toNat+1))
    ⟨get 0x12a, get 0x139, get 0x1aa, get 0x211, get 0x1a8 % 256,
     BitVec.ofNat 32 (get 0x224), BitVec.ofNat 32 (get 0x22b), get 0x23a,
     0x158 + relative 32 (get 0x154), call 0x19a, call 0x1f5⟩
  | .arm =>
    let get := fun addr => units[(addr-176)/4]?.getD 0
    let mov := fun addr => (get addr / 32) % 65536
    let imm := fun addr => (get addr / 1024) % 4096
    let branch := fun addr => (addr : Int) + 4 * relative 26 (get addr.toNat % 2^26)
    ⟨mov 0x170, mov 0x184, mov 0x214, mov 0x2a4, imm 0x210,
     BitVec.ofNat 32 (mov 0x2b8),BitVec.ofNat 32 (imm 0x2c4),mov 0x2d4,
     branch 0x1a4,branch 0x208,branch 0x284⟩

def intended : ISA → Controls
  | .x86 => ⟨17,56,60,61,48,0x3000,256,74,0x1b2,176,176⟩
  | .arm => ⟨17,220,93,260,48,0x3000,256,74,0x220,176,176⟩

set_option maxRecDepth 4096 in
theorem layout_fields (arch : ISA) : fields arch (body arch) = intended arch := by
  cases arch <;> decide

theorem private_flags (arch : ISA) (units : List Nat) (bound : units = body arch) :
    (fields arch units).flags = 17 ∧
    ((fields arch units).flags &&& (0x100 ||| 0x400 ||| 0x800 ||| 0x10000)) = 0 := by
  rw [bound, layout_fields]
  cases arch <;> decide

def boundJoin (arch : ISA) (control : Controls) (pid waited : Int) (raw : Status) (right : Bool) :=
  let delta := raw - control.waitBase
  if waited = pid ∧ (delta = 0 ∨ delta = control.trueDelta)
  then some (masked arch delta right)
  else none

theorem bound_join (arch : ISA) (units : List Nat) (bound : units = body arch)
    (pid waited : Int) (raw : Status) (right : Bool) :
    boundJoin arch (fields arch units) pid waited raw right = join arch pid waited raw right := by
  rw [bound, layout_fields]
  cases arch <;> rfl

theorem bound_example (arch : ISA) (units : List Nat) (bound : units = body arch)
    (pid x y : Int) (positive : 0 < pid) :
    boundJoin arch (fields arch units) pid pid (normal (inRange x)) (inRange y) = some 1 ↔
      0 ≤ x ∧ x < 100 ∧ 0 ≤ y ∧ y < 100 := by
  rw [bound_join _ _ bound, eager, ← example_value arch pid _ _ positive]
  exact accepted arch _ _ _ positive


/- A concrete collision of numeric stack addresses in the example.
   With three local words, both first pushes address frameBase - 32.
   The child pushes x there while the parent saves the positive PID. -/
def exampleStack (base : Nat) : Schedule :=
  ⟨[.store (base-8) 8, .store (base-16) 8],
   [.load (base+24) 8, .store (base-32) 8],
   [.store (base-32) 8, .load (base+16) 8, .load (base-32) 8, .store (base-32) 4],
   [.load (base-32) 4, .store (base-24) 8]⟩

def pushLeft (base : Nat) := access ⟨1,true,1⟩ (.store (base-32) 8)
def pushPid (base : Nat) := access ⟨1,false,0⟩ (.store (base-32) 8)

theorem push_collision (base : Nat) :
    issued (exampleStack base) (pushLeft base) ∧ issued (exampleStack base) (pushPid base) ∧
    (pushLeft base).start = (pushPid base).start ∧
    (pushLeft base).writes = true ∧ (pushPid base).writes = true ∧
    ¬ conflict (pushLeft base) (pushPid base) := by
  exact ⟨rfl,rfl,rfl,rfl,rfl,snapshots_exclude_conflict (exampleStack base)
    (pushLeft base) (pushPid base) rfl rfl (by exact Bool.noConfusion)⟩

theorem reject_other_space (t : Schedule) (e : Access) (owner : Bool)
    (space : e.space = .localTo owner) (other : e.point.child ≠ owner) : ¬ issued t e :=
  fun h => other (owner_only e (issued_authorized t e h) owner space)

theorem reject_image_write (t : Schedule) (e : Access) (shared : e.space = .image)
    (store : e.writes = true) : ¬ issued t e :=
  fun h => Bool.false_ne_true ((no_shared_store _ (issued_authorized _ _ h) shared).symm.trans store)

theorem reject_atomic (t : Schedule) (e : Access) (mixed : e.atomic = true) : ¬ issued t e :=
  fun h => Bool.false_ne_true ((no_mixed_atomic _ (issued_authorized _ _ h)).symm.trans mixed)

example : join .x86 41 41 0x3000 true = some 0 := by decide
example : join .arm 41 41 0x3100 true = some 1 := by decide
example : join .arm 41 41 0x3100 false = some 0 := by decide
example : join .x86 17 18 0x3100 false = none := by decide
example : join .arm 17 (-4) 0x3100 true = none := by decide
example : join .x86 17 17 0x3109 true = none := by decide
example : join .arm 17 17 0x10003100 false = none := by decide
example : runPair .x86 (-1) (-1) 0x3000 (some false) = none := by decide
example : (pushPid 1024).start = (pushLeft 1024).start := rfl

#print axioms op_authority
#print axioms phase_limits
#print axioms issued_authorized
#print axioms single_point
#print axioms no_shared_store
#print axioms no_mixed_atomic
#print axioms owner_only
#print axioms conflict_owner
#print axioms snapshots_exclude_conflict
#print axioms law006
#print axioms private_updates
#print axioms snapshot
#print axioms tag_false
#print axioms tag_true
#print axioms mask_spec
#print axioms eager
#print axioms joined_iff
#print axioms wrong_pid
#print axioms abnormal
#print axioms signal_rejected
#print axioms successful_join
#print axioms no_continuation
#print axioms after_join
#print axioms eager_failure
#print axioms example_value
#print axioms accepted
#print axioms past_end
#print axioms layout_fields
#print axioms private_flags
#print axioms bound_join
#print axioms bound_example
#print axioms push_collision
#print axioms reject_other_space
#print axioms reject_image_write
#print axioms reject_atomic

end Parallel
