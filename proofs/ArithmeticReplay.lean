import Monitor

/- The module envelope, argument ABI, temporary saves and immediates
   are shared with the bitwise checker. Arithmetic has different proof
   obligations. A value in a specification is a mathematical integer.
   Every operation reached in a function must also fit a signed word. -/
namespace Kern.ArithmeticReplay
open WordReplay (Bytes CPU le ascii)

inductive Relation where
  | lt | le | gt | ge | eq | ne

def selectIf {α : Sort u} (r : Relation) (x y : Int) (yes no : α) : α :=
  match r with
  | .lt => if x < y then yes else no
  | .le => if x ≤ y then yes else no
  | .gt => if x > y then yes else no
  | .ge => if x ≥ y then yes else no
  | .eq => if x = y then yes else no
  | .ne => if x ≠ y then yes else no

inductive Op where
  | arg (i : Nat)
  | lit (x : Int)
  | load (i : Nat)
  | store (i : Nat)
  | vote (count : Monitor.Count) (i : Nat)
  | watch | median
  | save | swap | middle
  | neg | twice | inc | dec
  | add | sub | mul | min | max
  | compare (r : Relation)

inductive Code where
  | done
  | step (op : Op) (rest : Code)
  | branch (yes no rest : Code)

def pushes : Code → Nat
  | .done => 0
  | .step .save k => 1 + pushes k
  | .step _ k => pushes k
  | .branch y n k => pushes y + pushes n + pushes k

/- Register a is RAX or X0 and b is RCX or X1. Locals are initialized
   in order below the frame pointer. Temporary pushes grow below them.
   No argument slot or return address can be written by this grammar. -/
structure State where
  a : Int
  b : Int
  locals : List Int
  stack : List Int

abbrev Inputs := Nat → Int

def fits (x : Int) : Prop := -(2^63) ≤ x ∧ x < 2^63

def write (s : State) (post : State → Prop) (x : Int) : Prop :=
  fits x ∧ post {s with a := x}

/- Voting starts at the lowest address. Frame indices increase away
   from the base, so the adjacent copies have decreasing indices. -/
def replicated (s : State) (post : State → Prop) (count : Monitor.Count) (i : Nat) : Prop :=
  match s.locals[i]? with
  | none => False
  | some v => Monitor.needed count ≤ i ∧ s.locals[i-1]? = some v ∧ s.locals[i-2]? = some v ∧
      (match count with | .three => True | .four => s.locals[i-3]? = some v) ∧
      Monitor.Read count v (fun x b => post {s with a := x, b := b})

def step (args : Inputs) (arity slots limit : Nat) (s : State) (post : State → Prop) :
    Op → Prop
  | .arg i => i < arity ∧ post {s with a := args i}
  | .lit x => write s post x
  | .load i => match s.locals[i]? with
    | some x => post {s with a := x}
    | none => False
  | .store i => i = s.locals.length ∧ i < slots ∧ post {s with locals := s.locals ++ [s.a]}
  | .vote n i => replicated s post n i
  | .watch => s.a = 1 ∧ post s
  | .median => match s.stack with
    | y :: x :: xs =>
      let lo := min s.a y
      let hi := max s.a y
      post {s with a := max lo (min hi x), b := y, stack := xs}
    | _ => False
  | .save => s.stack.length < limit ∧ post {s with stack := s.a :: s.stack}
  | .swap => match s.stack with
    | x :: xs => post {s with a := x, b := s.a, stack := xs}
    | [] => False
  | .middle => post {s with a := s.b}
  | .neg => write s post (-s.a)
  | .twice => write s post (s.a + s.a)
  | .inc => write s post (s.a + 1)
  | .dec => write s post (s.a - 1)
  | .add => write s post (s.a + s.b)
  | .sub => write s post (s.a - s.b)
  | .mul => write s post (s.a * s.b)
  | .min => post {s with a := if s.a ≤ s.b then s.a else s.b}
  | .max => post {s with a := if s.a ≥ s.b then s.a else s.b}
  | .compare r => post {s with a := selectIf r s.a s.b 1 0}

/- Weakest precondition for successful execution. The continuation after
   a branch runs from the state left by the selected arm. Only that arm
   may assume its branch condition when discharging arithmetic bounds. -/
def runs (args : Inputs) (arity slots limit : Nat) :
    Code → State → (State → Prop) → Prop
  | .done, s, post => post s
  | .step op k, s, post => step args arity slots limit s
      (fun t => runs args arity slots limit k t post) op
  | .branch y n k, s, post =>
    let next := fun t => runs args arity slots limit k t post
    if s.a = 0 then runs args arity slots limit n s next
    else runs args arity slots limit y s next

/- A checked result can be used to prove a weaker postcondition without
   repeating the instruction proof, including all fresh vote outcomes. -/
theorem step_consequence (args : Inputs) (arity slots limit : Nat) (s : State)
    (op : Op) {p q : State → Prop} (weaken : ∀ t, p t → q t) :
    step args arity slots limit s p op → step args arity slots limit s q op := by
  cases op <;> simp only [step, write, replicated, Monitor.read_iff] <;>
    (try split) <;> grind

theorem consequence (args : Inputs) (arity slots limit : Nat) (code : Code) (s : State)
    {p q : State → Prop} (weaken : ∀ t, p t → q t) :
    runs args arity slots limit code s p → runs args arity slots limit code s q := by
  induction code generalizing s p q with
  | done => exact weaken s
  | step op k ih =>
    simp only [runs]
    exact step_consequence args arity slots limit s op fun t => ih t weaken
  | branch y n k yes no next =>
    simp only [runs]
    split
    · exact no s fun t => next t weaken
    · exact yes s fun t => next t weaken

def slot (cpu : CPU) (i : Nat) (store : Bool) : Bytes :=
  match cpu with
  | .x86 => [0x48, if store then 0x89 else 0x8b, 0x85] ++ le 4 (2^32 - 8*(i+1))
  | .arm => le 4 (0xd2800002 + (i+1)*32) ++ le 4 0xcb020fa2 ++
      le 4 (if store then 0xf9000040 else 0xf9400040)

def comparison (cpu : CPU) (r : Relation) : Bytes :=
  match cpu with
  | .x86 =>
    let cc := match r with
      | .lt => 12 | .le => 14 | .gt => 15 | .ge => 13 | .eq => 4 | .ne => 5
    [0x48,0x39,0xc8,0x0f,0x90+cc,0xc0,0x0f,0xb6,0xc0]
  | .arm =>
    let inv := match r with
      | .lt => 10 | .le => 12 | .gt => 13 | .ge => 11 | .eq => 1 | .ne => 0
    le 4 0xeb01001f ++ le 4 (0x9a9f07e0 + inv*4096)

def address (cpu : CPU) (i : Nat) : Bytes :=
  match cpu with
  | .x86 => [0x48,0x8d,0x95] ++ le 4 (2^32 - 8*(i+1))
  | .arm => le 4 (0xd2800002 + (i+1)*32) ++ le 4 0xcb020fa2

def encode (cpu : CPU) (fmt : Monitor.Format) (arity : Nat) : Op → Bytes
  | .arg i => if h : i < arity then WordReplay.code cpu (.load ⟨i,h⟩) else []
  | .lit x => WordReplay.code (n := 0) cpu (.literal (BitVec.ofInt 64 x))
  | .load i => slot cpu i false
  | .store i => slot cpu i true
  | .vote n i => address cpu i ++ Monitor.reader cpu fmt n
  | .watch => Monitor.watch cpu fmt
  | .median => match cpu with
    | .x86 => [0x59,0x5a,0x48,0x89,0xc6,0x48,0x39,0xc8,0x48,0x0f,0x4f,0xf1,0x48,0x0f,0x4c,0xc1,
        0x48,0x39,0xd0,0x48,0x0f,0x4f,0xc2,0x48,0x39,0xf0,0x48,0x0f,0x4c,0xc6]
    | .arm => [0xa8c10b81,0xeb01001f,0x9a81b003,0x9a81a000,
        0xeb02001f,0x9a82d000,0xeb03001f,0x9a83a000].flatMap (le 4)
  | .save => WordReplay.code (n := 0) cpu .save
  | .swap => WordReplay.code (n := 0) cpu .swap
  | .middle => select [0x48,0x89,0xc8] 0xaa0103e0
  | .neg => select [0x48,0xf7,0xd8] 0xcb0003e0
  | .twice => select [0x48,0x01,0xc0] 0x8b000000
  | .inc => select [0x48,0xff,0xc0] 0x91000400
  | .dec => select [0x48,0xff,0xc8] 0xd1000400
  | .add => select [0x48,0x01,0xc8] 0x8b010000
  | .sub => select [0x48,0x29,0xc8] 0xcb010000
  | .mul => select [0x48,0x0f,0xaf,0xc1] 0x9b017c00
  | .min => lePair 0x4f 0x9a81d000
  | .max => lePair 0x4c 0x9a81a000
  | .compare r => comparison cpu r
where
  select (x : Bytes) (a : Nat) := match cpu with | .x86 => x | .arm => le 4 a
  lePair (x a : Nat) := match cpu with
    | .x86 => [0x48,0x39,0xc8,0x48,0x0f,x,0xc1]
    | .arm => le 4 0xeb01001f ++ le 4 a

/- x86 offsets start after the displacement. AArch64 branches start
   at the B instruction and count 4-byte words. When the second arm
   is empty a false condition skips straight to the continuation. -/
def jump (cpu : CPU) (distance : Nat) : Bytes :=
  match cpu with
  | .x86 => [0xe9] ++ le 4 distance
  | .arm => le 4 (0x14000001 + distance/4)

def ifZero (cpu : CPU) (distance : Nat) : Bytes :=
  match cpu with
  | .x86 => [0x48,0x85,0xc0,0x0f,0x84] ++ le 4 distance
  | .arm => le 4 0xf100001f ++ le 4 0x54000041 ++ jump cpu distance

def body (cpu : CPU) (fmt : Monitor.Format) (arity : Nat) : Code → Bytes
  | .done => []
  | .step op k => encode cpu fmt arity op ++ body cpu fmt arity k
  | .branch y n k =>
    let fallback := body cpu fmt arity n
    let taken := body cpu fmt arity y ++ (if fallback.isEmpty then [] else jump cpu fallback.length)
    ifZero cpu taken.length ++ taken ++ fallback ++ body cpu fmt arity k

def frame (cpu : CPU) (fmt : Monitor.Format) (arity slots : Nat) (p : Code) : Bytes :=
  WordReplay.framed cpu slots (body cpu fmt arity p)

def packed (cpu : CPU) (arity slots : Nat) (p : Code) : Bytes :=
  WordReplay.envelope cpu arity (slots + pushes p)
    (frame cpu .kpm arity slots p)

def encodable (arity slots : Nat) : Code → Bool
  | .done => true
  | .step op k =>
    let ok : Bool := match op with
      | .arg i => i < arity
      | .load i | .store i => i < slots
      | .vote n i => Monitor.needed n ≤ i && i < slots
      | .lit x => -(2^63) ≤ x && x < 2^63
      | _ => true
    ok && encodable arity slots k
  | .branch y n k => encodable arity slots y && encodable arity slots n && encodable arity slots k

/- Specification syntax. Each variable names a parameter or an earlier
   binding. Explicit groups survive the round trip to the input text. -/
inductive Expr where
  | var (i : Nat)
  | num (v : Nat)
  | group (x : Expr)
  | neg (x : Expr)
  | add (x y : Expr)
  | sub (x y : Expr)
  | mul (x y : Expr)
  | min (x y : Expr)
  | max (x y : Expr)
  | clamp (x lo hi : Expr)
  | between (x y z : Expr)
  | choose (r : Relation) (x y yes no : Expr)

def eval (e : Inputs) : Expr → Int
  | .var i => e i
  | .num v => v
  | .group x => eval e x
  | .neg x => -eval e x
  | .add x y => eval e x + eval e y
  | .sub x y => eval e x - eval e y
  | .mul x y => eval e x * eval e y
  | .min x y => min (eval e x) (eval e y)
  | .max x y => max (eval e x) (eval e y)
  | .clamp x lo hi => min (max (eval e x) (eval e lo)) (eval e hi)
  | .between x y z => if eval e x ≤ eval e y ∧ eval e y ≤ eval e z then 1 else 0
  | .choose r x y yes no => selectIf r (eval e x) (eval e y) (eval e yes) (eval e no)

/- A clamp's bounds are an obligation even in a specification. Like
   function execution, an unreachable branch contributes no obligation. -/
def defined (e : Inputs) : Expr → Prop
  | .var _ | .num _ => True
  | .group x | .neg x => defined e x
  | .add x y | .sub x y | .mul x y | .min x y | .max x y => defined e x ∧ defined e y
  | .clamp x l h => defined e x ∧ defined e l ∧ defined e h ∧ eval e l ≤ eval e h
  | .between x y z => defined e x ∧ defined e y ∧ defined e z
  | .choose r x y a b => defined e x ∧ defined e y ∧
      selectIf r (eval e x) (eval e y) (defined e a) (defined e b)

def symbol : Relation → Bytes
  | .lt => [60] | .le => [60,61] | .gt => [62] | .ge => [62,61]
  | .eq => [61,61] | .ne => [33,61]

def spell (names : List Bytes) : Expr → List Bytes
  | .var i => [names[i]?.getD []]
  | .num v => [ascii (toString v)]
  | .group x => [[40]] ++ spell names x ++ [[41]]
  | .neg x => [[45]] ++ spell names x
  | .add x y => spell names x ++ [[43]] ++ spell names y
  | .sub x y => spell names x ++ [[45]] ++ spell names y
  | .mul x y => spell names x ++ [[42]] ++ spell names y
  | .min x y => [ascii "min",[40]] ++ spell names x ++ [[44]] ++ spell names y ++ [[41]]
  | .max x y => [ascii "max",[40]] ++ spell names x ++ [[44]] ++ spell names y ++ [[41]]
  | .clamp x lo hi => [ascii "clamp",[40]] ++ spell names x ++ [[44]] ++
      spell names lo ++ [[44]] ++ spell names hi ++ [[41]]
  | .between x y z => [ascii "int",[40]] ++ spell names x ++ [[60,61]] ++
      spell names y ++ [[60,61]] ++ spell names z ++ [[41]]
  | .choose r x y yes no => [ascii "if"] ++ spell names x ++ [symbol r] ++
      spell names y ++ [[123]] ++ spell names yes ++ [ascii "}",ascii "else",[123]] ++
      spell names no ++ [[125]]

/- Precedence is checked even for forged witnesses. In particular x-y-z
   cannot be read as x-(y-z) without explicit parentheses. -/
def syntaxOK (n : Nat) : Expr → Nat → Bool
  | .var i, _ => i < n
  | .num v, _ => v < 2^63
  | .group x, _ => syntaxOK n x 0
  | .neg (.num v), _ => v ≤ 2^63
  | .neg x, _ => syntaxOK n x 3
  | .add x y, p | .sub x y, p => p ≤ 1 && syntaxOK n x 1 && syntaxOK n y 2
  | .mul x y, p => p ≤ 2 && syntaxOK n x 2 && syntaxOK n y 3
  | .min x y, _ | .max x y, _ => syntaxOK n x 0 && syntaxOK n y 0
  | .clamp x l h, _ | .between x l h, _ => syntaxOK n x 0 && syntaxOK n l 0 && syntaxOK n h 0
  | .choose _ x y a b, p => p == 0 && syntaxOK n x 1 && syntaxOK n y 1 &&
      syntaxOK n a 0 && syntaxOK n b 0

inductive Rule where
  | answer (x : Expr)
  | ranges (pairs : List (Expr × Expr))
  | bind (name : Bytes) (x : Expr) (k : Rule)

def allowed (e : Inputs) (pairs : List (Expr × Expr)) (v : Int) : Prop :=
  fits v ∧ ∀ p ∈ pairs, eval e p.1 ≤ v ∧ v ≤ eval e p.2

/- A conjunction of ranges must allow exactly the returned signed word.
   Merely showing that the answer lies in every range is insufficient. -/
def result (e : Inputs) (n : Nat) : Rule → Int → Prop
  | .answer x, v => v = eval e x
  | .ranges pairs, v => allowed e pairs v ∧ ∀ w, allowed e pairs w → w = v
  | .bind _ x k, v => result (fun i => if i = n then eval e x else e i) (n+1) k v

def meaningful (e : Inputs) (n : Nat) : Rule → Prop
  | .answer x => defined e x
  | .ranges pairs => ∀ p ∈ pairs, defined e p.1 ∧ defined e p.2
  | .bind _ x k => defined e x ∧ meaningful (fun i => if i = n then eval e x else e i) (n+1) k

def formula (names : List Bytes) : Rule → List Bytes
  | .ranges pairs =>
    let clauses := pairs.map fun p =>
      spell names p.1 ++ [[60,61],ascii "out",[60,61]] ++ spell names p.2
    (clauses.intersperse [[38,38]]).flatten
  | .answer x => [ascii "out",[61,61]] ++ spell names x
  | .bind name x k => [ascii "let",name,[61]] ++ spell names x ++ [[59]] ++
      formula (names ++ [name]) k

def validName (s : Bytes) : Bool :=
  WordReplay.identifier s && !["fn","law","never","def","raw","req","ens","let","prove",
    "if","else","true","false","asm","bytes","fold","in","inv","len","keep","watch","both",
    "enum","match","clamp","int","min","max"].any (fun k => s == ascii k)

def validRule (names : List Bytes) : Rule → Bool
  | .answer x => syntaxOK names.length x 0
  | .ranges pairs => !pairs.isEmpty && pairs.all fun p =>
      syntaxOK names.length p.1 1 && syntaxOK names.length p.2 1
  | .bind name x k => validName name && !names.contains name && syntaxOK names.length x 0 &&
      validRule (names ++ [name]) k

/- Match whole identifiers, including mandatory separation in "let x"
   and "if x". The remaining token boundaries are punctuation. -/
def reads (s : Bytes) : List Bytes → Bool
  | [] => (WordReplay.spaces s).isEmpty
  | tok :: toks =>
    let rest := WordReplay.spaces s
    let tail := rest.drop tok.length
    let sep := tok == ascii "let" || tok == ascii "if"
    let b := tail.headD 0
    rest.take tok.length == tok && (!sep || [9,10,13,32,40,45].contains b) && reads tail toks

def describes (source : Bytes) (names : List Bytes) (rule : Rule) : Bool :=
  let tokens := formula names rule
  let rhs := match rule with
    | .answer _ | .ranges _ => tokens
    | .bind .. => [[123]] ++ tokens ++ [[125]]
  names.all validName && decide names.Nodup && validRule names rule &&
    reads source ([ascii "spec",[40]] ++ names.intersperse [44] ++ [[41],[61]] ++ rhs)

def matchesImage (cpu : CPU) (image : Bytes) (arity slots : Nat) (p : Code) : Bool :=
  arity ≤ 8 && slots ≤ 64 && image.length ≤ 4096 && encodable arity slots p &&
    packed cpu arity slots p == image

def Correct (arity slots : Nat) (p : Code) (rule : Rule) : Prop :=
  ∀ (args : Inputs) (a b : Int), (∀ i, i < arity → fits (args i)) → fits a → fits b →
    meaningful args arity rule ∧ runs args arity slots (pushes p) p ⟨a,b,[],[]⟩
      (fun s => s.stack = [] ∧ result args arity rule s.a)

def Certified (cpu : CPU) (image source : Bytes) (names : List Bytes)
    (slots : Nat) (p : Code) (rule : Rule) : Prop :=
  matchesImage cpu image names.length slots p = true ∧ describes source names rule = true ∧
    Correct names.length slots p rule

def LinuxCertified (cpu : CPU) (moduleImage linuxBody source : Bytes) (names : List Bytes)
    (slots : Nat) (p : Code) (rule : Rule) : Prop :=
  Certified cpu moduleImage source names slots p rule ∧
  frame cpu .linux names.length slots p = linuxBody

end Kern.ArithmeticReplay
