import ArithmeticReplay
import WordStack

/- Refine the signed replay's two lists to a single addressed stack.
   A cell is eight bytes. Arithmetic and observed faults use the same
   mathematical integers as ArithmeticReplay and Monitor. -/
namespace Slop.ArithmeticStack
open Kern
open Kern.WordProof (Word Env)
open Kern.WordReplay (Bytes CPU)
open Kern.ArithmeticReplay (Code Op State Inputs fits pushes)
open Slop.WordStack (Frame Caller)

variable {n : Nat}
abbrev Memory := Nat → Int

structure Area (n : Nat) extends Frame n where
  slots : Nat
  enough : slots ≤ limit

def Area.top (f : Area n) : Nat := f.base - f.slots
def Area.low (f : Area n) : Nat := f.base - f.limit
def Area.cap (f : Area n) : Nat := f.limit - f.slots
def Area.addr (f : Area n) (i : Nat) : Nat := f.base - (i+1)

theorem localBounds (f : Area n) {i : Nat} (hi : i < f.slots) :
    f.top ≤ f.addr i ∧ f.addr i < f.base := by
  have := f.lower
  have := f.enough
  unfold Area.addr Area.top
  omega

structure Machine where
  a : Int
  b : Int
  sp : Nat
  mem : Memory

def put (m : Memory) (i : Nat) (x : Int) : Memory :=
  fun j => if i = j then x else m j

/- Locals grow down from the frame pointer. The first temporary starts
   below the entire allocation, including any uninitialized locals. -/
structure Rep (f : Area n) (initial : Memory) (s : State) (r : Machine) : Prop where
  first : r.a = s.a
  second : r.b = s.b
  count : s.locals.length ≤ f.slots
  cursor : r.sp + s.stack.length = f.top
  room : s.stack.length ≤ f.cap
  locals : ∀ i x, s.locals[i]? = some x → r.mem (f.addr i) = x
  saved : ∀ i x, s.stack[i]? = some x → r.mem (r.sp+i) = x
  outside : ∀ j, j < f.low ∨ f.base ≤ j → r.mem j = initial j

variable {f : Area n} {initial : Memory} {s : State} {r : Machine}

theorem cursorBounds (h : Rep f initial s r) :
    f.low ≤ r.sp ∧ r.sp ≤ f.top ∧ (s.stack.length < f.cap → f.low < r.sp) := by
  have := f.lower
  have := f.enough
  have cur := h.cursor
  have room := h.room
  unfold Area.low Area.top Area.cap at *
  omega

theorem stored (h : Rep f initial s r) {i : Nat}
    (pos : i = s.locals.length) (space : i < f.slots) :
    Rep f initial {s with locals := s.locals ++ [s.a]}
      {r with mem := put r.mem (f.addr i) r.a} := by
  have limits := localBounds f space
  have := f.lower
  have := f.enough
  refine ⟨h.first,h.second,?_,h.cursor,h.room,?_,?_,?_⟩
  · simp only [List.length_append, List.length_cons, List.length_nil]
    omega
  · intro j x item
    by_cases earlier : j < s.locals.length
    · have diff : f.addr i ≠ f.addr j := by unfold Area.addr; omega
      rw [List.getElem?_append_left earlier] at item
      exact (ite_eq_right diff).trans (h.locals j x item)
    · have bound := (List.getElem?_eq_some_iff.mp item).choose
      simp only [List.length_append, List.length_cons, List.length_nil] at bound
      have : j = s.locals.length := by omega
      simp [this] at item
      simp [put, pos, this, h.first, item]
  · intro j x item
    change s.stack[j]? = some x at item
    have := (List.getElem?_eq_some_iff.mp item).choose
    have := h.cursor
    exact (ite_eq_right (show f.addr i ≠ r.sp + j by omega)).trans (h.saved j x item)
  · intro j hj
    have := (cursorBounds h).1
    have := h.cursor
    exact (ite_eq_right (show f.addr i ≠ j by omega)).trans (h.outside j hj)

theorem pushed (h : Rep f initial s r) (space : s.stack.length < f.cap) :
    Rep f initial {s with stack := s.a :: s.stack}
      {r with sp := r.sp-1, mem := put r.mem (r.sp-1) r.a} := by
  have below := (cursorBounds h).2.2 space
  have cur := h.cursor
  have top : f.top ≤ f.base := Nat.sub_le _ _
  refine ⟨h.first,h.second,h.count,?_,space,?_,?_,?_⟩
  · simp only [List.length_cons]
    omega
  · intro i x item
    have hi := (List.getElem?_eq_some_iff.mp item).choose
    have := localBounds f (Nat.lt_of_lt_of_le hi h.count)
    exact (ite_eq_right (show r.sp - 1 ≠ f.addr i by omega)).trans (h.locals i x item)
  · intro i x item
    cases i with
    | zero =>
      simp only [List.getElem?_cons_zero, Option.some.injEq] at item
      simp [put, h.first, item]
    | succ i =>
      simp only [List.getElem?_cons_succ] at item
      change put r.mem (r.sp-1) r.a (r.sp-1+(i+1)) = x
      rw [show r.sp - 1 + (i+1) = r.sp + i by omega]
      exact (ite_eq_right (show r.sp-1 ≠ r.sp+i by omega)).trans (h.saved i x item)
  · intro j hj
    exact (ite_eq_right (show r.sp-1 ≠ j by omega)).trans (h.outside j hj)

theorem popped (h : Rep f initial s r) {x : Int} {xs : List Int}
    (eq : s.stack = x :: xs) (a b : Int) :
    Rep f initial ⟨a,b,s.locals,xs⟩ ⟨a,b,r.sp+1,r.mem⟩ := by
  have cur := h.cursor
  have room := h.room
  simp only [eq, List.length_cons] at cur room
  refine ⟨rfl,rfl,h.count,?_,Nat.le_of_succ_le room,h.locals,?_,h.outside⟩
  · change r.sp + 1 + xs.length = f.top
    omega
  · intro i v item
    change r.mem (r.sp+1+i) = v
    rw [show r.sp+1+i = r.sp+(i+1) by omega]
    exact h.saved (i+1) v (by simp [eq, item])

/- Apply the returned snapshot only to the protected cells. In a triple
   the neighboring fourth cell may be part of another object. -/
def patch (k : Monitor.Count) (m : Memory) (start : Nat) (after : Monitor.Cells) : Memory :=
  let three := put (put (put m start after.a) (start+1) after.b) (start+2) after.c
  match k with
  | .three => three
  | .four => put three (start+3) after.d

theorem patchSame (k : Monitor.Count) (m : Memory) (start : Nat) (v : Int)
    (same : ∀ j, j ≤ Monitor.needed k → m (start+j) = v) (obs : Monitor.Cells) :
    patch k m start (Monitor.repaired k v obs) = m := by
  have keep (i : Nat) (h : m i = v) : put m i v = m := by
    funext j
    unfold put
    split <;> grind
  have h0 : m start = v := same 0 (by cases k <;> decide)
  have h1 := same 1 (by cases k <;> decide)
  have h2 := same 2 (by cases k <;> decide)
  cases k with
  | three => simp only [patch, Monitor.repaired, keep _ h0, keep _ h1, keep _ h2]
  | four =>
    have h3 := same 3 (by decide)
    simp only [patch, Monitor.repaired, keep _ h0, keep _ h1, keep _ h2, keep _ h3]

def read (cpu : CPU) (f : Area n) (r : Machine) (post : Machine → Prop)
    (k : Monitor.Count) (i : Nat) : Prop :=
  let start := f.addr i
  let v := r.mem start
  f.top ≤ start ∧ start + Monitor.needed k < f.base ∧
  (∀ j, j ≤ Monitor.needed k → r.mem (start+j) = v) ∧
  ∀ obs, Monitor.needed k ≤ Monitor.copies k v obs →
    match Monitor.vote cpu k obs with
    | .returned x after => post {r with a := x, b := obs.b, mem := patch k r.mem start after}
    | _ => False

theorem voted (h : Rep f initial s r) (cpu : CPU) (k : Monitor.Count) (i : Nat)
    {p : State → Prop} {q : Machine → Prop}
    (after : ∀ t u, Rep f initial t u → p t → q u)
    (ok : ArithmeticReplay.replicated s p k i) : read cpu f r q k i := by
  unfold ArithmeticReplay.replicated at ok
  cases item : s.locals[i]? with
  | none => simp [item] at ok
  | some v =>
    rw [item] at ok
    obtain ⟨extent, one, two, three, vote⟩ := ok
    have fits := Nat.lt_of_lt_of_le (List.getElem?_eq_some_iff.mp item).choose h.count
    have := f.lower
    have := f.enough
    have same : ∀ j, j ≤ Monitor.needed k → r.mem (f.addr i + j) = v := by
      intro j hj
      rw [show f.addr i + j = f.addr (i-j) by unfold Area.addr; omega]
      apply h.locals
      cases k <;> simp only [Monitor.needed] at hj three <;> grind
    unfold read
    dsimp only
    rw [h.locals i v item]
    refine ⟨(localBounds f fits).1, by unfold Area.addr; omega, same, ?_⟩
    intro obs enough
    have checked := vote cpu obs enough
    rw [Monitor.one_fault cpu k v obs enough] at checked ⊢
    dsimp only at checked ⊢
    rw [patchSame k r.mem (f.addr i) v same obs]
    exact after {s with a := v, b := obs.b} _ ⟨rfl,rfl,h.count,h.cursor,h.room,h.locals,h.saved,h.outside⟩ checked.2

def write (r : Machine) (post : Machine → Prop) (x : Int) : Prop :=
  fits x ∧ post {r with a := x}

def step (cpu : CPU) (f : Area n) (r : Machine) (post : Machine → Prop) : Op → Prop
  | .arg i => i < n ∧ post {r with a := r.mem (f.base + (n+1-i))}
  | .lit x => write r post x
  | .load i => i < f.slots ∧ post {r with a := r.mem (f.addr i)}
  | .store i => i < f.slots ∧ post {r with mem := put r.mem (f.addr i) r.a}
  | .vote k i => read cpu f r post k i
  | .watch => r.a = 1 ∧ post r
  | .median =>
    let y := r.mem r.sp
    let x := r.mem (r.sp+1)
    f.low ≤ r.sp ∧ r.sp+2 ≤ f.top ∧
      post ⟨max (min r.a y) (min (max r.a y) x),y,r.sp+2,r.mem⟩
  | .save => f.low < r.sp ∧ r.sp ≤ f.top ∧
      post {r with sp := r.sp - 1, mem := put r.mem (r.sp - 1) r.a}
  | .swap => f.low ≤ r.sp ∧ r.sp < f.top ∧ post ⟨r.mem r.sp,r.a,r.sp+1,r.mem⟩
  | .middle => post {r with a := r.b}
  | .neg => write r post (-r.a)
  | .twice => write r post (r.a + r.a)
  | .inc => write r post (r.a + 1)
  | .dec => write r post (r.a - 1)
  | .add => write r post (r.a + r.b)
  | .sub => write r post (r.a - r.b)
  | .mul => write r post (r.a * r.b)
  | .min => post {r with a := if r.a ≤ r.b then r.a else r.b}
  | .max => post {r with a := if r.a ≥ r.b then r.a else r.b}
  | .compare rel => post {r with a := ArithmeticReplay.selectIf rel r.a r.b 1 0}

def runs (cpu : CPU) (f : Area n) : Code → Machine → (Machine → Prop) → Prop
  | .done, r, post => post r
  | .step op k, r, post => step cpu f r (fun u => runs cpu f k u post) op
  | .branch y no k, r, post =>
    let next := fun u => runs cpu f k u post
    if r.a = 0 then runs cpu f no r next else runs cpu f y r next

def supplied (f : Area n) (m : Memory) (args : Inputs) : Prop :=
  ∀ i, i < n → m (f.base + (n+1-i)) = args i

theorem one (cpu : CPU) (op : Op) {args : Inputs} (inputs : supplied f initial args)
    (h : Rep f initial s r) {p : State → Prop} {q : Machine → Prop}
    (after : ∀ t u, Rep f initial t u → p t → q u)
    (ok : ArithmeticReplay.step args n f.slots f.cap s p op) : step cpu f r q op := by
  have value : ∀ x, p {s with a := x} → q {r with a := x} :=
    fun x => after _ _ ⟨rfl,h.second,h.count,h.cursor,h.room,h.locals,h.saved,h.outside⟩
  have bounds := cursorBounds h
  have cursor := h.cursor
  cases op with
  | arg i =>
    obtain ⟨lt, next⟩ := ok
    have access := h.outside (f.base + (n+1-i)) (.inr (by omega))
    refine ⟨lt, ?_⟩
    rw [access, inputs i lt]
    exact value _ next
  | load i =>
    cases item : s.locals[i]? with
    | none => simp [ArithmeticReplay.step, item] at ok
    | some x =>
      simp only [ArithmeticReplay.step, item] at ok
      refine ⟨Nat.lt_of_lt_of_le (List.getElem?_eq_some_iff.mp item).choose h.count, ?_⟩
      rw [h.locals i x item]
      exact value _ ok
  | store i =>
    obtain ⟨pos, space, next⟩ := ok
    exact ⟨space, after _ _ (stored h pos space) next⟩
  | save =>
    obtain ⟨room, next⟩ := ok
    exact ⟨bounds.2.2 room, bounds.2.1, after _ _ (pushed h room) next⟩
  | swap =>
    cases eq : s.stack with
    | nil => simp [ArithmeticReplay.step, eq] at ok
    | cons x xs =>
      simp only [ArithmeticReplay.step, eq] at ok
      simp only [eq, List.length_cons] at cursor
      refine ⟨bounds.1, by omega, ?_⟩
      have top : r.mem r.sp = x := h.saved 0 x (by simp [eq])
      rw [top, h.first]
      exact after _ _ (popped h eq x s.a) ok
  | median =>
    match eq : s.stack with
    | [] | [_] => simp [ArithmeticReplay.step, eq] at ok
    | y :: x :: xs =>
      simp only [ArithmeticReplay.step, eq] at ok
      simp only [eq, List.length_cons] at cursor
      refine ⟨bounds.1, by omega, ?_⟩
      have top : r.mem r.sp = y := h.saved 0 y (by simp [eq])
      have beneath := h.saved 1 x (by simp [eq])
      rw [top, beneath, h.first]
      exact after _ _ (popped (popped h eq s.a y) rfl _ y) ok
  | vote k i => exact voted h cpu k i after ok
  | watch => exact ⟨h.first.trans ok.1, after _ _ h ok.2⟩
  | lit | neg | twice | inc | dec | add | sub | mul =>
    simp only [step, ArithmeticReplay.step, write, ArithmeticReplay.write, h.first, h.second] at value ok ⊢
    exact ⟨ok.1, value _ ok.2⟩
  | middle | min | max | compare =>
    simp only [step, ArithmeticReplay.step, h.first, h.second] at value ok ⊢
    exact value _ ok

theorem simulate (cpu : CPU) (code : Code) {args : Inputs} (inputs : supplied f initial args)
    (h : Rep f initial s r) {p : State → Prop} {q : Machine → Prop}
    (after : ∀ t u, Rep f initial t u → p t → q u)
    (ok : ArithmeticReplay.runs args n f.slots f.cap code s p) : runs cpu f code r q := by
  induction code generalizing s r p q with
  | done => exact after _ _ h ok
  | step op k ih =>
    exact one cpu op inputs h (fun _ _ valid => ih valid after) ok
  | branch y no k yes otherwise next =>
    simp only [runs, ArithmeticReplay.runs, h.first] at ok ⊢
    split at ok <;> rename_i test
    · rw [ite_eq_left test]
      exact otherwise h (fun _ _ valid => next valid after) ok
    · rw [ite_eq_right test]
      exact yes h (fun _ _ valid => next valid after) ok

/- Use the same argument placement and saved frame pair as the bitwise
   proof. The replay reads signed words, including the caller's registers. -/
def signed (args : Env n) : Inputs :=
  fun i => if h : i < n then (args ⟨i,h⟩).toInt else 0

def entry (f : Area n) (cpu : CPU) (c : Caller) (args : Env n) : Memory :=
  let supplied := WordStack.prepare f.toFrame cpu c args
  fun j => (WordStack.entered f.toFrame cpu supplied j).toInt

theorem placed (f : Area n) (cpu : CPU) (c : Caller) (args : Env n) :
    supplied f (entry f cpu c args) (signed args) := by
  intro i hi
  have values := (WordStack.inputs f.toFrame cpu (WordStack.prepare f.toFrame cpu c args)).trans
    (WordStack.supplied f.toFrame cpu c args)
  have item := congrFun values ⟨i,hi⟩
  simp only [Frame.args, Frame.arg] at item
  simp only [entry, signed, hi, dite_true, item]

def Returned (f : Area n) (c : Caller) (args : Env n) (rule : ArithmeticReplay.Rule)
    (r : Machine) : Prop :=
  r.sp = f.top ∧ r.sp + f.slots + 2 = f.base + 2 ∧
  ArithmeticReplay.result (signed args) n rule r.a ∧
  r.mem f.base = c.fp.toInt ∧ r.mem (f.base+1) = c.link.toInt ∧
  supplied f r.mem (signed args) ∧
  ∀ j, j < f.low ∨ f.base+2+n ≤ j → r.mem j = (c.mem j).toInt

def Safe (cpu : CPU) (arity slots : Nat) (code : Code) (rule : ArithmeticReplay.Rule) : Prop :=
  ∀ (f : Area arity) (c : Caller) (args : Env arity), f.slots = slots → f.cap = pushes code →
    runs cpu f code ⟨c.a.toInt,c.b.toInt,f.top,entry f cpu c args⟩ (Returned f c args rule)

theorem signedFits (x : Word) : fits x.toInt :=
  ⟨BitVec.le_toInt x, BitVec.toInt_lt⟩

theorem safe (cpu : CPU) {slots : Nat} {code : Code} {rule : ArithmeticReplay.Rule}
    (ok : ArithmeticReplay.Correct n slots code rule) : Safe cpu n slots code rule := by
  intro f c args locals budget
  have inputs := placed f cpu c args
  have valid : ∀ i, i < n → fits (signed args i) := by
    intro i hi
    simp only [signed, hi, dite_true]
    exact signedFits _
  have check := (ok (signed args) c.a.toInt c.b.toInt valid (signedFits _) (signedFits _)).2
  rw [← locals, ← budget] at check
  have init : Rep f (entry f cpu c args) ⟨c.a.toInt,c.b.toInt,[],[]⟩
      ⟨c.a.toInt,c.b.toInt,f.top,entry f cpu c args⟩ :=
    ⟨rfl,rfl,Nat.zero_le _,rfl,Nat.zero_le _,by simp,by simp,fun _ _ => rfl⟩
  refine simulate cpu code inputs init ?_ check
  intro t u done post
  have cursor : u.sp = f.top := by simpa [post.1] using done.cursor
  have := f.lower
  have := f.enough
  refine ⟨cursor, by unfold Area.top at cursor; omega, done.first ▸ post.2, ?_, ?_, ?_, ?_⟩
  · rw [done.outside f.base (.inr (Nat.le_refl _))]
    cases cpu <;> simp [entry, WordStack.entered, WordStack.prepare, WordStack.put]
  · rw [done.outside (f.base+1) (.inr (by omega))]
    cases cpu <;> simp [entry, WordStack.entered, WordStack.prepare, WordStack.put]
  · intro i hi
    exact (done.outside _ (.inr (by omega))).trans (inputs i hi)
  · intro j hj
    unfold Area.low at hj
    rw [done.outside j (by unfold Area.low; omega)]
    unfold entry
    rw [WordStack.preserved _ _ _ j (by omega), WordStack.untouched _ _ _ _ j hj]

/- Check the actual displacement and addressing mode in each memory
   instruction. Distances measured in words start at one below the base. -/
inductive Access where
  | load | store | address

def armCount (bs : Bytes) (count : Nat) : Bool :=
  let w := WordStack.little bs
  bs.length == 4 && w / 2^21 == 0xd2800002 / 2^21 && w % 32 == 2 &&
    w / 32 % 65536 == count

def localOK (cpu : CPU) (k : Access) (i : Nat) (bs : Bytes) : Bool :=
  match cpu, bs with
  | .x86, [0x48,op,reg,a,b,c,d] =>
    let disp := WordStack.little [a,b,c,d]
    let mode := match k with
      | .load => op == 0x8b && reg == 0x85
      | .store => op == 0x89 && reg == 0x85
      | .address => op == 0x8d && reg == 0x95
    mode && 2^31 ≤ disp && disp + 8*(i+1) == 2^32
  | .arm, a :: b :: c :: d :: 0xa2 :: 0x0f :: 0x02 :: 0xcb :: tail =>
    armCount [a,b,c,d] (i+1) && match k with
      | .load => tail == [0x40,0x00,0x40,0xf9]
      | .store => tail == [0x40,0x00,0x00,0xf9]
      | .address => tail.isEmpty
  | _, _ => false

def compareOK (cpu : CPU) (rel : ArithmeticReplay.Relation) (bs : Bytes) : Bool :=
  match cpu with
  | .x86 =>
    let cc := match rel with
      | .lt => 0x9c | .le => 0x9e | .gt => 0x9f | .ge => 0x9d | .eq => 0x94 | .ne => 0x95
    bs == [0x48,0x39,0xc8,0x0f,cc,0xc0,0x0f,0xb6,0xc0]
  | .arm =>
    let cc := match rel with
      | .lt => 0xa7 | .le => 0xc7 | .gt => 0xd7 | .ge => 0xb7 | .eq => 0x17 | .ne => 0x07
    bs == [0x1f,0,1,0xeb,0xe0,cc,0x9f,0x9a]

def opOK (cpu : CPU) (fmt : Monitor.Format) (arity : Nat) (op : Op) (bs : Bytes) : Bool :=
  let fixed := fun (x a : Bytes) => bs == (match cpu with | .x86 => x | .arm => a)
  let simple := fun (act : WordStack.Action) => decide (WordStack.decode cpu bs = some act)
  bs.all (· < 256) && match op with
  | .arg i => i < arity && simple (.read (arity+1-i))
  | .lit x => simple (.literal (BitVec.ofInt 64 x))
  | .save => simple .push
  | .swap => simple .swap
  | .load i => localOK cpu .load i bs
  | .store i => localOK cpu .store i bs
  | .vote k i =>
    let size := match cpu with | .x86 => 7 | .arm => 8
    localOK cpu .address i (bs.take size) && bs.drop size == Monitor.reader cpu fmt k
  | .watch => bs == Monitor.watch cpu fmt
  | .median => fixed
    [0x59,0x5a,0x48,0x89,0xc6,0x48,0x39,0xc8,0x48,0x0f,0x4f,0xf1,0x48,0x0f,0x4c,0xc1,
     0x48,0x39,0xd0,0x48,0x0f,0x4f,0xc2,0x48,0x39,0xf0,0x48,0x0f,0x4c,0xc6]
    [0x81,0x0b,0xc1,0xa8,0x1f,0,1,0xeb,3,0xb0,0x81,0x9a,0,0xa0,0x81,0x9a,
     0x1f,0,2,0xeb,0,0xd0,0x82,0x9a,0x1f,0,3,0xeb,0,0xa0,0x83,0x9a]
  | .middle => fixed [0x48,0x89,0xc8] [0xe0,3,1,0xaa]
  | .neg => fixed [0x48,0xf7,0xd8] [0xe0,3,0,0xcb]
  | .twice => fixed [0x48,1,0xc0] [0,0,0,0x8b]
  | .inc => fixed [0x48,0xff,0xc0] [0,4,0,0x91]
  | .dec => fixed [0x48,0xff,0xc8] [0,4,0,0xd1]
  | .add => fixed [0x48,1,0xc8] [0,0,1,0x8b]
  | .sub => fixed [0x48,0x29,0xc8] [0,0,1,0xcb]
  | .mul => fixed [0x48,0x0f,0xaf,0xc1] [0,0x7c,1,0x9b]
  | .min => fixed [0x48,0x39,0xc8,0x48,0x0f,0x4f,0xc1] [0x1f,0,1,0xeb,0,0xd0,0x81,0x9a]
  | .max => fixed [0x48,0x39,0xc8,0x48,0x0f,0x4c,0xc1] [0x1f,0,1,0xeb,0,0xa0,0x81,0x9a]
  | .compare rel => compareOK cpu rel bs

/- A positive x86 relative offset starts at the end of the instruction.
   An ARM B includes its own four bytes and must have a positive imm26. -/
def jumpOK (cpu : CPU) (bs : Bytes) (span : Nat) : Bool :=
  match cpu, bs with
  | .x86, [0xe9,a,b,c,d] => d < 128 && WordStack.little [a,b,c,d] == span
  | .arm, [a,b,c,d] =>
    let inst := WordStack.little [a,b,c,d]
    inst / 2^25 == 10 && (inst % 2^25)*4 == span+4
  | _, _ => false

def zeroOK (cpu : CPU) (bs : Bytes) (span : Nat) : Bool :=
  match cpu, bs with
  | .x86, [0x48,0x85,0xc0,0x0f,0x84,a,b,c,d] => d < 128 && WordStack.little [a,b,c,d] == span
  | .arm, 0x1f :: 0 :: 0 :: 0xf1 :: 0x41 :: 0 :: 0 :: 0x54 :: tail => jumpOK cpu tail span
  | _, _ => false

/- A trace proposes instruction and block boundaries. Reassemble the
   checked slices, including the case with an empty alternative, and
   require that they consume the entire function in the selected file. -/
def block (cpu : CPU) (fmt : Monitor.Format) (arity : Nat) : Code → Option Bytes
  | .done => some []
  | .step op k => do
    let bs := ArithmeticReplay.encode cpu fmt arity op
    guard (opOK cpu fmt arity op bs)
    let rest ← block cpu fmt arity k
    return bs ++ rest
  | .branch yes no k => do
    let left ← block cpu fmt arity yes
    let right ← block cpu fmt arity no
    let rest ← block cpu fmt arity k
    let skip := if right.isEmpty then [] else ArithmeticReplay.jump cpu right.length
    guard (right.isEmpty || jumpOK cpu skip right.length)
    let size := left.length + skip.length
    let cond := ArithmeticReplay.ifZero cpu size
    guard (zeroOK cpu cond size)
    return cond ++ left ++ skip ++ right ++ rest

def frameOK (cpu : CPU) (fmt : Monitor.Format) (arity slots : Nat) (code : Code)
    (raw : Bytes) : Bool :=
  raw.all (· < 256) && match block cpu fmt arity code with
  | none => false
  | some body =>
    match cpu with
    | .x86 =>
      let size := (raw.drop 7).take 4
      size.length == 4 && WordStack.little size == 8*slots &&
        raw == [0x55,0x48,0x89,0xe5,0x48,0x81,0xec] ++ size ++ body ++ [0xc9,0xc3]
    | .arm =>
      let mov := (raw.drop 8).take 4
      armCount mov slots &&
        raw == [0x9d,0x7b,0xbf,0xa9,0xfd,3,0x1c,0xaa] ++ mov ++ [0x9c,0x0f,2,0xcb] ++
          body ++ [0xfc,3,0x1d,0xaa,0x9d,0x7b,0xc1,0xa8,0xc0,3,0x5f,0xd6]

def moduleOK (cpu : CPU) (arity slots : Nat) (code : Code) (image : Bytes) : Bool :=
  let budget := WordStack.little ((image.drop 24).take 8)
  8*(arity+2+slots+pushes code) ≤ budget && budget ≤ 1048576 &&
    frameOK cpu .kpm arity slots code ((image.drop 32).take (image.length-40))

def Secured (cpu : CPU) (image source : Bytes) (names : List Bytes)
    (slots : Nat) (code : Code) (rule : ArithmeticReplay.Rule) : Prop :=
  ArithmeticReplay.Certified cpu image source names slots code rule ∧
  moduleOK cpu names.length slots code image = true ∧ Safe cpu names.length slots code rule

theorem certifyStack {cpu : CPU} {image source : Bytes} {names : List Bytes}
    {slots : Nat} {code : Code} {rule : ArithmeticReplay.Rule}
    (prior : ArithmeticReplay.Certified cpu image source names slots code rule)
    (layout : moduleOK cpu names.length slots code image = true) :
    Secured cpu image source names slots code rule :=
  ⟨prior, layout, safe cpu prior.2.2⟩

def LinuxSecured (cpu : CPU) (image linuxBody source : Bytes) (names : List Bytes)
    (slots : Nat) (code : Code) (rule : ArithmeticReplay.Rule) : Prop :=
  ArithmeticReplay.LinuxCertified cpu image linuxBody source names slots code rule ∧
  Secured cpu image source names slots code rule ∧
  frameOK cpu .linux names.length slots code linuxBody = true

end Slop.ArithmeticStack
#print axioms Slop.ArithmeticStack.certifyStack
