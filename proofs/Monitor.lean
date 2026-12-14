import WordReplay

/- A kept slot is addressed at its lowest address. Words appear here in
   increasing address order. In a triple, d represents an untouched neighbor.
   The comparisons use whole words. No bound on the size of a fault is needed. -/
namespace Kern.Monitor
open WordReplay (CPU Bytes le)

inductive Count where
  | three | four

inductive Format where
  | kpm | linux

structure Cells where
  a : Int
  b : Int
  c : Int
  d : Int

inductive Pair where
  | ab | ac | bc | ad | cd

inductive Action where
  | branch (pair : Pair) (equal : Bool) (skip : Nat)
  | jump (skip : Nat)
  | takeB | takeC
  | fixA | fixB | fixC | fixABC | fixAll
  | refuse

/- Both execution and byte generation use the same list. A branch skips
   whole actions. All comparison operands have been loaded before the
   first store, except x86's direct comparisons with the fourth word. -/
def actions : CPU → Count → List Action
  | .x86, .three =>
    [.branch .ab false 3, .branch .ac true 10, .fixC, .jump 8,
     .branch .ac false 2, .fixB, .jump 5,
     .branch .bc false 3, .takeB, .fixA, .jump 1, .refuse]
  | .arm, .three =>
    [.branch .ab true 3, .branch .ac true 2, .branch .bc false 3,
     .takeB, .fixABC, .jump 1, .refuse]
  | _, .four =>
    [.branch .ab false 3, .branch .ac true 6, .branch .ad true 5, .jump 6,
     .branch .cd false 5, .branch .ac true 2, .branch .bc false 3, .takeC,
     .fixAll, .jump 1, .refuse]

def same (m : Cells) : Pair → Bool
  | .ab => m.a == m.b
  | .ac => m.a == m.c
  | .bc => m.b == m.c
  | .ad => m.a == m.d
  | .cd => m.c == m.d

inductive Outcome where
  | returned (v : Int) (after : Cells)
  | exit (status : Nat)
  | stuck

def execute : Nat → List Action → Int → Cells → Outcome
  | _, [], x, m => .returned x m
  | 0, _ :: _, _, _ => .stuck
  | fuel+1, op :: rest, x, m =>
    match op with
    | .branch pair yes n => if same m pair = yes then execute fuel (rest.drop n) x m else execute fuel rest x m
    | .jump n => execute fuel (rest.drop n) x m
    | .takeB => execute fuel rest m.b m
    | .takeC => execute fuel rest m.c m
    | .fixA => execute fuel rest x {m with a := x}
    | .fixB => execute fuel rest x {m with b := x}
    | .fixC => execute fuel rest x {m with c := x}
    | .fixABC => execute fuel rest x ⟨x,x,x,m.d⟩
    | .fixAll => execute fuel rest x ⟨x,x,x,x⟩
    | .refuse => .exit 66

def vote (cpu : CPU) (count : Count) (m : Cells) : Outcome :=
  execute 12 (actions cpu count) m.a m

def repaired (n : Count) (v : Int) (m : Cells) : Cells :=
  ⟨v,v,v, match n with | .three => m.d | .four => v⟩

def copies (n : Count) (v : Int) (m : Cells) : Nat :=
  (if m.a = v then 1 else 0) + (if m.b = v then 1 else 0) +
  (if m.c = v then 1 else 0) + (match n with
    | .three => 0
    | .four => if m.d = v then 1 else 0)

def needed : Count → Nat
  | .three => 2
  | .four => 3

theorem one_fault (cpu : CPU) (n : Count) (v : Int) (m : Cells)
    (enough : needed n ≤ copies n v m) :
    vote cpu n m = .returned v (repaired n v m) := by
  cases m
  cases n <;> cases cpu <;>
    simp [vote, actions, execute, same, needed, copies, repaired] at * <;> grind

theorem refusal (cpu : CPU) (n : Count) (m : Cells) :
    vote cpu n m = .exit 66 ↔ ∀ v, copies n v m < needed n := by
  constructor
  · intro stopped v
    by_cases ok : needed n ≤ copies n v m
    · rw [one_fault cpu n v m ok] at stopped
      contradiction
    · omega
  · intro short
    have a := short m.a
    have b := short m.b
    have c := short m.c
    clear short
    cases m
    cases n <;> cases cpu <;>
      simp [vote, actions, execute, same, copies, needed] at * <;> grind

theorem two_faults (cpu : CPU) (v : Int) (m : Cells) (h : copies .four v m = 2) :
    vote cpu .four m = .exit 66 := by
  cases m
  simp [vote, actions, execute, same, copies] at *
  grind

theorem no_pair (cpu : CPU) (m : Cells)
    (ab : m.a ≠ m.b) (ac : m.a ≠ m.c) (bc : m.b ≠ m.c) :
    vote cpu .three m = .exit 66 := by
  cases cpu <;> simp [vote, actions, execute, same, ab, ac, bc]

theorem shared_error (cpu : CPU) (v w : Int) (h : v ≠ w) (d : Int) :
    vote cpu .three ⟨w,w,v,d⟩ = .returned w ⟨w,w,w,d⟩ := by
  cases cpu <;> simp [vote, actions, execute, same, Ne.symm h]

/- Each read may encounter a fresh fault. On success RAX/X0 holds the
   recovered value, RCX/X1 still contains the observed second word, and
   the slots must be repaired before the continuation may reuse them. -/
def Read (n : Count) (v : Int) (post : Int → Int → Prop) : Prop :=
  ∀ (cpu : CPU) (m : Cells), needed n ≤ copies n v m →
    match vote cpu n m with
    | .returned x after => after = repaired n v m ∧ post x m.b
    | _ => False

theorem read_iff (n : Count) (v : Int) (post : Int → Int → Prop) :
    Read n v post ↔ ∀ b, post v b := by
  constructor
  · intro h b
    let m : Cells := ⟨v,b,v,v⟩
    have ok : needed n ≤ copies n v m := by
      cases n <;> simp [needed, copies, m] <;> omega
    have got := h .x86 m ok
    rw [one_fault .x86 n v m ok] at got
    exact got.2
  · intro h cpu m ok
    rw [one_fault cpu n v m ok]
    exact ⟨rfl, h m.b⟩

/- The KPM1 bridge supplies the failure continuation in r15 or x27.
   A direct Linux image requests process exit. -/
def failure (cpu : CPU) (fmt : Format) (status : Nat) : Bytes :=
  match cpu, fmt with
  | .x86, .kpm => [0xb8,status,0,0,0,0x41,0xff,0xe7]
  | .x86, .linux => [0xbf,status,0,0,0,0xb8,60,0,0,0,0x0f,0x05,0x0f,0x0b]
  | .arm, _ => le 4 (0xd2800000 + status*32) ++ match fmt with
    | .kpm => le 4 0xd61f0360
    | .linux => le 4 0xd2800ba8 ++ le 4 0xd4000001 ++ le 4 0xd4200000

def comparePair (cpu : CPU) (p : Pair) : Bytes :=
  match cpu with
  | .x86 => match p with
    | .ab => [0x48,0x39,0xc8]
    | .ac => [0x4c,0x39,0xc0]
    | .bc => [0x4c,0x39,0xc1]
    | .ad => [0x48,0x3b,0x42,24]
    | .cd => [0x4c,0x3b,0x42,24]
  | .arm => le 4 (match p with
    | .ab => 0xeb01001f
    | .ac => 0xeb03001f
    | .bc => 0xeb03003f
    | .ad => 0xeb04001f
    | .cd => 0xeb04007f)

def branch (cpu : CPU) (eq : Bool) (distance : Nat) : Bytes :=
  match cpu with
  | .x86 => [if eq then 0x74 else 0x75, distance]
  | .arm => le 4 (0x54000000 + (distance/4+1)*32 + if eq then 0 else 1)

def emit (cpu : CPU) (fmt : Format) (distance : Nat) : Action → Bytes
  | .branch pair eq _ => comparePair cpu pair ++ branch cpu eq distance
  | .jump _ => select [0xeb,distance] (le 4 (0x14000001 + distance/4))
  | .takeB => select [0x48,0x89,0xc8] (le 4 0xaa0103e0)
  | .takeC => select [0x4c,0x89,0xc0] (le 4 0xaa0303e0)
  | .fixA => select [0x48,0x89,0x02] []
  | .fixB => select [0x48,0x89,0x42,8] []
  | .fixC => select [0x48,0x89,0x42,16] []
  | .fixABC => select [] (le 4 0xa9000040 ++ le 4 0xf9000840)
  | .fixAll => select [0x48,0x89,0x02,0x48,0x89,0x42,8,0x48,0x89,0x42,16,0x48,0x89,0x42,24]
      (le 4 0xa9000040 ++ le 4 0xa9010040)
  | .refuse => failure cpu fmt 66
where
  select (x a : Bytes) := match cpu with | .x86 => x | .arm => a

def skip : Action → Nat
  | .branch _ _ n | .jump n => n
  | _ => 0

def assemble (cpu : CPU) (fmt : Format) : List Action → Bytes
  | [] => []
  | op :: rest =>
    let distance := ((rest.take (skip op)).flatMap (emit cpu fmt 0)).length
    emit cpu fmt distance op ++ assemble cpu fmt rest

/- Check every branch span against the actual assembled suffix. Short
   x86 displacements must be positive and fit signed imm8. ARM offsets
   must be word aligned. No unimplemented action may disappear. -/
def layout (cpu : CPU) (fmt : Format) : List Action → Bool
  | [] => true
  | op :: rest =>
    let n := skip op
    let width := (emit cpu fmt 0 op).length
    let distance := ((rest.take n).flatMap (emit cpu fmt 0)).length
    let target := assemble cpu fmt (rest.drop n)
    0 < width && n ≤ rest.length && distance < 128 &&
      (match cpu with | .x86 => true | .arm => distance % 4 == 0) &&
      (emit cpu fmt distance op).length == width &&
      (assemble cpu fmt rest).length == distance + target.length && layout cpu fmt rest

set_option maxRecDepth 8192 in
set_option maxHeartbeats 2000000 in
theorem jumps (cpu : CPU) (fmt : Format) (n : Count) :
    layout cpu fmt (actions cpu n) = true := by
  cases cpu <;> cases fmt <;> cases n <;> decide +kernel

def reader (cpu : CPU) (fmt : Format) (n : Count) : Bytes :=
  let loads := match cpu with
    | .x86 => [0x48,0x8b,0x02,0x48,0x8b,0x4a,8,0x4c,0x8b,0x42,16]
    | .arm => le 4 0xa9400440 ++ le 4 (match n with
      | .three => 0xf9400843 | .four => 0xa9411043)
  loads ++ assemble cpu fmt (actions cpu n)

def watch (cpu : CPU) (fmt : Format) : Bytes :=
  let check := match cpu with
    | .x86 => [0x48,0x83,0xf8,1]
    | .arm => le 4 0xf100041f
  let failed := failure cpu fmt 67
  check ++ branch cpu true failed.length ++ failed

end Kern.Monitor

#print axioms Kern.Monitor.one_fault
#print axioms Kern.Monitor.refusal
#print axioms Kern.Monitor.two_faults
#print axioms Kern.Monitor.read_iff
#print axioms Kern.Monitor.jumps
