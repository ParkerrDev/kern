import WordReplay

/- The bitwise replay uses a list of saved operands. Refine that list to
   addressed, aligned 64-bit cells shared with the caller. Addresses below
   are word indices. The frame bounds exclude 64-bit byte-address wrap. -/
namespace Slop.WordStack
open Kern.WordProof (Word Term Env eval)
open Kern.WordReplay (CPU Bytes Op State code frame program saves)
open Kern

variable {n : Nat}
abbrev Memory := Nat → Word

structure Frame (n : Nat) where
  base : Nat
  limit : Nat
  lower : limit ≤ base
  upper : base + 2 + n < 2^61

def Frame.arg (f : Frame n) (i : Fin n) : Nat := f.base + (n + 1 - i.val)

theorem argument_bounds (f : Frame n) (i : Fin n) :
    f.base + 2 ≤ f.arg i ∧ f.arg i < f.base + 2 + n ∧ 8 * f.arg i + 7 < 2^64 := by
  have := f.upper
  unfold Frame.arg
  omega

def Frame.args (f : Frame n) (m : Memory) : Env n := fun i => m (f.arg i)

def put (m : Memory) (i : Nat) (x : Word) : Memory :=
  fun j => if i = j then x else m j

/- The cursor denotes RSP on x86 and the private X28 on ARM. The saved
   frame pointer and return address occupy base and base+1. Argument zero
   is the most distant argument. The scratch X2 used for loads is dead. -/
structure Registers where
  a : Word
  b : Word
  sp : Nat
  mem : Memory

inductive Action where
  | read (offset : Nat)
  | literal (w : Word)
  | push | swap | band | bor | bxor | bnot | add | sub
  deriving DecidableEq

def target : Op n → Action
  | .load i => .read (n + 1 - i.val)
  | .literal w => .literal w
  | .save => .push
  | .swap => .swap
  | .add => .add
  | .sub => .sub
  | .band => .band
  | .bor => .bor
  | .bxor => .bxor
  | .bnot => .bnot

/- Guard every memory access. A read must be in the argument area or
   at a live stack slot. A write must fit below the two saved cells. -/
def step (f : Frame n) (r : Registers) : Action → Option Registers
  | .read d => do
    guard (2 ≤ d && d ≤ n+1)
    return {r with a := r.mem (f.base + d)}
  | .literal w => some {r with a := w}
  | .push => do
    guard (f.base - f.limit < r.sp && r.sp ≤ f.base)
    return {r with sp := r.sp - 1, mem := put r.mem (r.sp - 1) r.a}
  | .swap => do
    guard (f.base - f.limit ≤ r.sp && r.sp < f.base)
    return ⟨r.mem r.sp, r.a, r.sp + 1, r.mem⟩
  | .add => some {r with a := r.a + r.b}
  | .sub => some {r with a := r.a - r.b}
  | .band => some {r with a := r.a &&& r.b}
  | .bor => some {r with a := r.a ||| r.b}
  | .bxor => some {r with a := r.a ^^^ r.b}
  | .bnot => some {r with a := ~~~r.a}

/- Snapshot the entire entry memory. Popped cells need not be cleared,
   but live cells and all memory outside the temporary area are exact. -/
structure Represents (f : Frame n) (initial : Memory) (s : State) (r : Registers) : Prop where
  first : r.a = s.a
  second : r.b = s.b
  cursor : r.sp + s.stack.length = f.base
  space : s.stack.length ≤ f.limit
  saved : ∀ j v, s.stack[j]? = some v → r.mem (r.sp + j) = v
  outside : ∀ j, j < f.base - f.limit ∨ f.base ≤ j → r.mem j = initial j

theorem pushed {f : Frame n} {initial : Memory} {s : State} {r : Registers}
    (h : Represents f initial s r) (room : s.stack.length < f.limit) :
    Represents f initial {s with stack := s.a :: s.stack}
      {r with sp := r.sp - 1, mem := put r.mem (r.sp - 1) r.a} := by
  have := f.lower
  have := h.cursor
  have pos : 0 < r.sp := by omega
  refine ⟨h.first, h.second, ?_, ?_, ?_, ?_⟩
  · simp only [List.length_cons]
    omega
  · exact room
  · intro j v hv
    cases j with
    | zero =>
      simp only [List.getElem?_cons_zero, Option.some.injEq] at hv
      simp [put, h.first, hv]
    | succ j =>
      simp only [List.getElem?_cons_succ] at hv
      change put r.mem (r.sp - 1) r.a (r.sp - 1 + (j+1)) = v
      rw [show r.sp - 1 + (j+1) = r.sp + j by omega]
      exact (ite_eq_right (show r.sp - 1 ≠ r.sp + j by omega)).trans (h.saved j v hv)
  · intro j hj
    exact (ite_eq_right (show r.sp - 1 ≠ j by omega)).trans (h.outside j hj)

theorem popped {f : Frame n} {initial : Memory} {s : State} {r : Registers}
    (h : Represents f initial s r) {v : Word} {vs : List Word} (eq : s.stack = v :: vs) :
    Represents f initial ⟨v,s.a,vs⟩ ⟨r.mem r.sp,r.a,r.sp+1,r.mem⟩ := by
  have cur := h.cursor
  have room := h.space
  simp only [eq, List.length_cons] at cur room
  refine ⟨h.saved 0 v (by simp [eq]), h.first, ?_, ?_, ?_, h.outside⟩
  · change r.sp + 1 + vs.length = f.base
    omega
  · exact Nat.le_of_succ_le room
  · intro j x hx
    change r.mem (r.sp + 1 + j) = x
    rw [show r.sp + 1 + j = r.sp + (j+1) by omega]
    exact h.saved (j+1) x (by simp [eq, hx])

theorem one {f : Frame n} {initial : Memory} {s t : State} {r : Registers}
    (h : Represents f initial s r) (op : Op n)
    (ok : WordReplay.step (f.args initial) f.limit s op = some t) :
    ∃ u, step f r (target op) = some u ∧ Represents f initial t u := by
  cases op with
  | save =>
    simp only [WordReplay.step] at ok
    split at ok
    · rename_i room
      cases ok
      have := h.cursor
      have := f.lower
      refine ⟨_, ?_, pushed h room⟩
      simp [target, step, guard, show f.base - f.limit < r.sp by omega, show r.sp ≤ f.base by omega]
    · contradiction
  | swap =>
    cases eq : s.stack with
    | nil => simp [WordReplay.step, eq] at ok
    | cons x xs =>
      simp only [WordReplay.step, eq, Option.some.injEq] at ok
      subst t
      have cur := h.cursor
      have room := h.space
      simp only [eq, List.length_cons] at cur room
      refine ⟨_, ?_, popped h eq⟩
      simp [target, step, guard, show f.base - f.limit ≤ r.sp by omega, show r.sp < f.base by omega]
  | load i =>
    cases ok
    have read := h.outside (f.arg i) (.inr (by unfold Frame.arg; omega))
    refine ⟨{r with a := r.mem (f.arg i)}, ?_, read, h.second, h.cursor, h.space, h.saved, h.outside⟩
    simp [target, step, guard, Frame.arg, show 2 ≤ n + 1 - i.val by omega]
  | add | sub =>
    simp only [WordReplay.step] at ok
    split at ok
    · cases ok
      refine ⟨_, rfl, ?_, h.second, h.cursor, h.space, h.saved, h.outside⟩
      simp [h.first, h.second]
    · contradiction
  | literal | band | bor | bxor | bnot =>
    cases ok
    refine ⟨_, rfl, ?_, h.second, h.cursor, h.space, h.saved, h.outside⟩
    simp [h.first, h.second]

/- The witness proposes instruction boundaries. Each complete slice
   must decode, and concatenating the slices must recover the frame. -/
def little (bytes : Bytes) : Nat :=
  bytes.foldr (fun b acc => b + 256 * acc) 0

def x86 : Bytes → Option Action
  | [0x48,0x8b,0x85,a,b,c,d] => do
    let offset := little [a,b,c,d]
    guard (offset < 2^31 && offset % 8 == 0)
    return .read (offset / 8)
  | [0x48,0xc7,0xc0,a,b,c,d] =>
    let v := little [a,b,c,d]
    some (.literal (BitVec.ofNat 64 (if v < 2^31 then v else v + 2^64 - 2^32)))
  | [0x48,0xb8,a,b,c,d,e,f,g,h] =>
    some (.literal (BitVec.ofNat 64 (little [a,b,c,d,e,f,g,h])))
  | [0x50] => some .push
  | [0x48,0x89,0xc1,0x58] => some .swap
  | [0x48,0x01,0xc8] => some .add
  | [0x48,0x29,0xc8] => some .sub
  | [0x48,0x21,0xc8] => some .band
  | [0x48,0x09,0xc8] => some .bor
  | [0x48,0x31,0xc8] => some .bxor
  | [0x48,0xf7,0xd0] => some .bnot
  | _ => none

/- MOVZ X0 initializes the low halfword. Each optional MOVK X0
   overwrites the next, previously zero, halfword. -/
def wide (index : Nat) : Bytes → Option Nat
  | [] => if index = 0 then none else some 0
  | a :: b :: c :: d :: rest => do
    let inst := little [a,b,c,d]
    let opcode := if index = 0 then 0xd2800000 else 0xf2800000 + index * 2^21
    guard (index < 4 && inst / 2^21 == opcode / 2^21 && inst % 32 == 0)
    let higher ← wide (index+1) rest
    return (inst / 32 % 65536) + 65536 * higher
  | _ => none

def arm : Bytes → Option Action
  | [a,b,c,d,0xa2,0x0f,0x02,0x8b,0x40,0x00,0x40,0xf9] => do
    let inst := little [a,b,c,d]
    guard (inst / 2^21 == 0xd2800000 / 2^21 && inst % 32 == 2)
    return .read (inst / 32 % 65536)
  | [0x80,0x8f,0x1f,0xf8] => some .push
  | [0xe1,0x03,0x00,0xaa,0x80,0x87,0x40,0xf8] => some .swap
  | [0x00,0x00,0x01,0x8b] => some .add
  | [0x00,0x00,0x01,0xcb] => some .sub
  | [0x00,0x00,0x01,0x8a] => some .band
  | [0x00,0x00,0x01,0xaa] => some .bor
  | [0x00,0x00,0x01,0xca] => some .bxor
  | [0xe0,0x03,0x20,0xaa] => some .bnot
  | bs => (wide 0 bs).map fun w => .literal (BitVec.ofNat 64 w)

def decode (cpu : CPU) (bs : Bytes) : Option Action := do
  guard (bs.all (· < 256))
  match cpu with | .x86 => x86 bs | .arm => arm bs

def run (f : Frame n) (cpu : CPU) : Registers → List Bytes → Option Registers
  | r, [] => some r
  | r, bs :: rest => do
    let action ← decode cpu bs
    let next ← step f r action
    run f cpu next rest

def matchesOp (cpu : CPU) (op : Op n) : Bool :=
  decide (decode cpu (code cpu op) = some (target op))

theorem simulate {f : Frame n} {initial : Memory} {s t : State} {r : Registers}
    (cpu : CPU) (ops : List (Op n)) (checked : ops.all (matchesOp cpu) = true)
    (h : Represents f initial s r)
    (ok : WordReplay.run (f.args initial) f.limit s ops = some t) :
    ∃ u, run f cpu r (ops.map (code cpu)) = some u ∧ Represents f initial t u := by
  induction ops generalizing r s with
  | nil =>
    cases ok
    exact ⟨r, rfl, h⟩
  | cons op rest ih =>
    obtain ⟨first, remaining⟩ := Bool.and_eq_true_iff.mp checked
    have same : decode cpu (code cpu op) = some (target op) := of_decide_eq_true first
    cases eq : WordReplay.step (f.args initial) f.limit s op with
    | none => simp [WordReplay.run, eq] at ok
    | some mid =>
      simp only [WordReplay.run, eq, Option.bind_some] at ok
      obtain ⟨temp, advanced, inv⟩ := one h op eq
      obtain ⟨u, ran, valid⟩ := ih remaining inv ok
      refine ⟨u, ?_, valid⟩
      simp [run, same, advanced, ran]

/- These spellings are independent of the encoder. The short x86
   MOV RAX,[RSP+8] followed by RET never stores a frame pointer. -/
def short (cpu : CPU) (ops : List (Op n)) : Bool :=
  match cpu, ops with
  | .x86, [.load i] => n == 1 && i.val == 0
  | _, _ => false

def layout (cpu : CPU) (ops : List (Op n)) : Bytes :=
  if short cpu ops then [0x48,0x8b,0x44,0x24,8,0xc3]
  else
    let body := (ops.map (code cpu)).flatten
    match cpu with
    | .x86 => [0x55,0x48,0x89,0xe5,0x48,0x81,0xec,0,0,0,0] ++ body ++ [0xc9,0xc3]
    | .arm =>
      [0x9d,0x7b,0xbf,0xa9,0xfd,0x03,0x1c,0xaa,0x02,0x00,0x80,0xd2,0x9c,0x0f,0x02,0xcb] ++
      body ++ [0xfc,0x03,0x1d,0xaa,0x9d,0x7b,0xc1,0xa8,0xc0,0x03,0x5f,0xd6]

def accepts (cpu : CPU) (ops : List (Op n)) : Bool :=
  frame cpu ops == layout cpu ops && ops.all (matchesOp cpu)

structure Caller where
  a : Word
  b : Word
  fp : Word
  link : Word
  mem : Memory

structure Exit where
  result : Word
  scratch : Word
  fp : Word
  pc : Word
  sp : Nat
  mem : Memory

def resume (f : Frame n) (cpu : CPU) (c : Caller) : Word :=
  match cpu with
  | .x86 => c.mem (f.base + 1)
  | .arm => c.link

def entered (f : Frame n) (cpu : CPU) (c : Caller) : Memory :=
  let m := put c.mem f.base c.fp
  match cpu with
  | .x86 => m
  | .arm => put m (f.base + 1) c.link

theorem preserved (f : Frame n) (cpu : CPU) (c : Caller) (j : Nat)
    (outside : j < f.base - f.limit ∨ f.base + 2 ≤ j) :
    entered f cpu c j = c.mem j := by
  have left : f.base ≠ j := by omega
  have right : f.base + 1 ≠ j := by omega
  cases cpu <;> simp [entered, put, left, right]

theorem inputs (f : Frame n) (cpu : CPU) (c : Caller) :
    f.args (entered f cpu c) = f.args c.mem := by
  funext i
  exact preserved f cpu c _ (.inr (argument_bounds f i).1)

def execute (f : Frame n) (cpu : CPU) (c : Caller) (ops : List (Op n)) : Option Exit := do
  if short cpu ops then
    return ⟨c.mem (f.base+2), c.b, c.fp, c.mem (f.base+1), f.base+2, c.mem⟩
  let r ← run f cpu ⟨c.a,c.b,f.base,entered f cpu c⟩ (ops.map (code cpu))
  guard (r.sp == f.base)
  return ⟨r.a, r.b, r.mem f.base, r.mem (f.base+1), f.base+2, r.mem⟩

structure Restored (f : Frame n) (cpu : CPU) (c : Caller) (a b : Word) (x : Exit) : Prop where
  result : x.result = a
  scratch : x.scratch = b
  fp : x.fp = c.fp
  pc : x.pc = resume f cpu c
  sp : x.sp = f.base + 2
  outside : ∀ j, j < f.base - f.limit ∨ f.base + 2 ≤ j → x.mem j = c.mem j

theorem returned (f : Frame n) (cpu : CPU) (c : Caller) (ops : List (Op n))
    (checked : ops.all (matchesOp cpu) = true) (a b : Word)
    (ok : WordReplay.run (f.args c.mem) f.limit ⟨c.a,c.b,[]⟩ ops = some ⟨a,b,[]⟩) :
    ∃ x, execute f cpu c ops = some x ∧ Restored f cpu c a b x := by
  cases fast : short cpu ops with
  | true =>
    cases cpu with
    | arm => simp [short] at fast
    | x86 =>
      cases ops with
      | nil => contradiction
      | cons op rest =>
        cases rest with
        | cons => simp [short] at fast
        | nil =>
          cases op <;> try contradiction
          rename_i i
          simp only [short, Bool.and_eq_true, beq_iff_eq] at fast
          have addr : f.arg i = f.base + 2 := by unfold Frame.arg; omega
          simp [WordReplay.run, WordReplay.step, Frame.args, addr] at ok
          refine ⟨⟨c.mem (f.base+2),c.b,c.fp,c.mem (f.base+1),f.base+2,c.mem⟩,
            ?_, ok.1, ok.2, rfl, rfl, rfl, fun _ _ => rfl⟩
          simp [execute, short, fast]
  | false =>
    have init : Represents f (entered f cpu c) ⟨c.a,c.b,[]⟩
        ⟨c.a,c.b,f.base,entered f cpu c⟩ :=
      ⟨rfl, rfl, rfl, Nat.zero_le _, by simp, fun _ _ => rfl⟩
    rw [← inputs f cpu c] at ok
    obtain ⟨r, ran, final⟩ := simulate cpu ops checked init ok
    have cursor : r.sp = f.base := by simpa using final.cursor
    refine ⟨⟨r.a,r.b,r.mem f.base,r.mem (f.base+1),f.base+2,r.mem⟩, ?_,
      final.first, final.second, ?_, ?_, rfl, ?_⟩
    · simp [execute, fast, ran, guard, cursor]
    · change r.mem f.base = c.fp
      rw [final.outside f.base (.inr (Nat.le_refl _))]
      cases cpu <;> simp [entered, put]
    · change r.mem (f.base+1) = resume f cpu c
      rw [final.outside (f.base+1) (.inr (by omega))]
      cases cpu <;> simp [entered, put, resume]
    · intro j hj
      exact (final.outside j (by omega)).trans (preserved f cpu c j hj)

/- The caller pushes input words in source order, starting just past
   the argument area. CALL also pushes the return address on x86.
   BL leaves it in X30 on ARM. This models already supplied values. -/
def pushArgs : List Word → Nat → Memory → Memory
  | [], _, m => m
  | v :: vs, top, m => pushArgs vs (top-1) (put m (top-1) v)

theorem pushOutside (vs : List Word) (top : Nat) (m : Memory) (j : Nat)
    (fits : vs.length ≤ top) (outside : j < top - vs.length ∨ top ≤ j) :
    pushArgs vs top m j = m j := by
  induction vs generalizing top m with
  | nil => rfl
  | cons v vs ih =>
    simp only [List.length_cons] at fits outside
    rw [pushArgs, ih _ _ (by omega) (by omega)]
    exact ite_eq_right (show top - 1 ≠ j by omega)

theorem pushRead (vs : List Word) (top : Nat) (m : Memory) (i : Nat) (v : Word)
    (fits : vs.length ≤ top) (item : vs[i]? = some v) :
    pushArgs vs top m (top - 1 - i) = v := by
  induction vs generalizing top m i with
  | nil => simp at item
  | cons u us ih =>
    simp only [List.length_cons] at fits
    rw [pushArgs]
    cases i with
    | zero =>
      rw [pushOutside _ _ _ _ (by omega) (.inr (by omega))]
      simpa [put] using item
    | succ i =>
      rw [show top - 1 - (i+1) = top - 1 - 1 - i by omega]
      exact ih _ _ i (by omega) (by simpa using item)

def prepare (f : Frame n) (cpu : CPU) (c : Caller) (args : Env n) : Caller :=
  let m := pushArgs (List.ofFn args) (f.base + 2 + n) c.mem
  match cpu with
  | .x86 => {c with mem := put m (f.base+1) c.link}
  | .arm => {c with mem := m}

theorem supplied (f : Frame n) (cpu : CPU) (c : Caller) (args : Env n) :
    f.args (prepare f cpu c args).mem = args := by
  funext i
  have read := pushRead (List.ofFn args) (f.base + 2 + n) c.mem i.val (args i)
    (by simp) (by simp)
  rw [show f.base + 2 + n - 1 - i.val = f.arg i by unfold Frame.arg; omega] at read
  have above := (argument_bounds f i).1
  have diff : f.base + 1 ≠ f.arg i := by omega
  cases cpu <;> simp [Frame.args, prepare, put, diff, read]

theorem untouched (f : Frame n) (cpu : CPU) (c : Caller) (args : Env n) (j : Nat)
    (outside : j < f.base - f.limit ∨ f.base + 2 + n ≤ j) :
    (prepare f cpu c args).mem j = c.mem j := by
  have same := pushOutside (List.ofFn args) (f.base + 2 + n) c.mem j
    (by simp) (by rw [List.length_ofFn]; omega)
  have diff : f.base + 1 ≠ j := by omega
  cases cpu <;> simp [prepare, put, diff, same]

/- Include both frame cells and all input words in the size bound.
   Only the temporary cells and frame pair may have changed on exit. -/
def SecuredOps (cpu : CPU) (image source : Bytes) (names : List Bytes) (t u : Term n)
    (ops : List (Op n)) : Prop :=
  WordReplay.CertifiedOps cpu image source names t u ops ∧
  WordReplay.envelope cpu n (saves t) (layout cpu ops) = image ∧
  8 * (saves t + 2 + n) ≤ 336 + 8 * saves t ∧ 336 + 8 * saves t ≤ 1048576 ∧
  ∀ (f : Frame n) (c : Caller) (args : Env n), f.limit = saves t →
    ∃ x, execute f cpu (prepare f cpu c args) ops = some x ∧
      Restored f cpu (prepare f cpu c args) (eval args u) (WordReplay.scratch args c.b t) x ∧
      x.pc = c.link ∧ x.fp = c.fp ∧ f.args x.mem = args ∧
      ∀ j, j < f.base - f.limit ∨ f.base + 2 + n ≤ j → x.mem j = c.mem j

theorem certifyOps {cpu : CPU} {image source : Bytes} {names : List Bytes} {t u : Term n}
    {ops : List (Op n)} (prior : WordReplay.CertifiedOps cpu image source names t u ops)
    (encoded : accepts cpu ops = true)
    (bounds : n ≤ 8 ∧ 336 + 8 * saves t ≤ 1048576) : SecuredOps cpu image source names t u ops := by
  obtain ⟨same, checked⟩ := Bool.and_eq_true_iff.mp encoded
  refine ⟨prior, ?_, by omega, bounds.2, ?_⟩
  · rw [← eq_of_beq same]
    exact prior.1
  · intro f c args space
    obtain ⟨x, ran, done⟩ := returned f cpu (prepare f cpu c args) _ checked (eval args u)
      (WordReplay.scratch args c.b t) (by
        rw [space, supplied]
        cases cpu <;> exact prior.2.2 args c.a c.b)
    refine ⟨x, ran, done, ?_, ?_, ?_, ?_⟩
    · rw [done.pc]
      cases cpu <;> simp [resume, prepare, put]
    · rw [done.fp]
      cases cpu <;> rfl
    · refine Eq.trans ?_ (supplied f cpu c args)
      funext i
      exact done.outside (f.arg i) (.inr (argument_bounds f i).1)
    · intro j hj
      exact (done.outside j (by omega)).trans (untouched f cpu c args j hj)

def Secured (cpu : CPU) (image source : Bytes) (names : List Bytes) (t u : Term n) : Prop :=
  SecuredOps cpu image source names t u (program t [])

theorem certifyStack {cpu : CPU} {image source : Bytes} {names : List Bytes} {t u : Term n}
    (prior : WordReplay.Certified cpu image source names t u)
    (encoded : accepts cpu (program t []) = true)
    (bounds : n ≤ 8 ∧ 336 + 8 * saves t ≤ 1048576) : Secured cpu image source names t u :=
  certifyOps prior encoded bounds

end Slop.WordStack
#print axioms Slop.WordStack.certifyStack
