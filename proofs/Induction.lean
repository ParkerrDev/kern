import Init

/- A symbolic term may have a different natural value at each valuation.
   One argument varies in an induction. All other parameters are fixed
   but arbitrary, including the trailing arguments of a recursive call. -/
namespace NaturalProof

variable {T : Type}

abbrev Rules (T : Type) := List (T × T)
abbrev Expr (T : Type) := Rules T → T → T

def Valid (read : T → Nat) (rs : Rules T) : Prop :=
  ∀ p ∈ rs, read p.1 = read p.2

def Models (read : T → Nat) (e : Expr T) (f : Nat → Nat) : Prop :=
  ∀ rs, Valid read rs → ∀ x, read (e rs x) = f (read x)

/- A single lookup can return only the newest matching right hand side.
   Neither termination of repeated rewriting nor confluence is needed. -/
def lookup [DecidableEq T] : Rules T → T → T
  | [], x => x
  | (a, b) :: rest, x => if x = a then b else lookup rest x

theorem lookup_sound [DecidableEq T] (read : T → Nat) (rs : Rules T)
    (ok : Valid read rs) (x : T) : read (lookup rs x) = read x := by
  induction rs with
  | nil => rfl
  | cons p tail ih =>
    obtain ⟨a, b⟩ := p
    rw [lookup]
    split
    · subst x
      exact (ok (a, b) List.mem_cons_self).symm
    · exact ih (fun q h => ok q (List.mem_cons_of_mem _ h))

def leaf [DecidableEq T] : Expr T := fun rs x => lookup rs x

theorem leaf_sound [DecidableEq T] (read : T → Nat) : Models read leaf id :=
  fun rs ok x => lookup_sound read rs ok x

def fixed [DecidableEq T] (t : T) : Expr T := fun rs _ => lookup rs t

theorem fixed_sound [DecidableEq T] (read : T → Nat) (t : T) :
    Models read (fixed t) (fun _ => read t) :=
  fun rs ok _ => lookup_sound read rs ok t

def applyOne [DecidableEq T] (op : Rules T → T → T) (arg : Expr T) : Expr T :=
  fun rs x => lookup rs (op rs (arg rs x))

theorem applyOne_sound [DecidableEq T] {read : T → Nat} {op arg : Expr T}
    {f g : Nat → Nat} (hop : Models read op f) (harg : Models read arg g) :
    Models read (applyOne op arg) (fun x => f (g x)) := by
  intro rs ok x
  unfold applyOne
  rw [lookup_sound read rs ok, hop rs ok, harg rs ok]

/- The two-input rule includes the predecessor and prev in a step.
   Further fixed arguments may be captured by op. -/
def applyTwo [DecidableEq T] (op : Rules T → T → T → T) (a b : Expr T) : Expr T :=
  fun rs x => lookup rs (op rs (a rs x) (b rs x))

theorem applyTwo_sound [DecidableEq T] {read : T → Nat} {op : Rules T → T → T → T}
    {a b : Expr T} {f : Nat → Nat → Nat} {g h : Nat → Nat}
    (hop : ∀ rs, Valid read rs → ∀ u v, read (op rs u v) = f (read u) (read v))
    (ha : Models read a g) (hb : Models read b h) :
    Models read (applyTwo op a b) (fun x => f (g x) (h x)) := by
  intro rs ok x
  unfold applyTwo
  rw [lookup_sound read rs ok, hop rs ok, ha rs ok, hb rs ok]

inductive Head (T : Type) where
  | zero
  | succ (pred : T)
  | unknown

def Describes (read : T → Nat) (x : T) : Head T → Prop
  | .zero => read x = 0
  | .succ k => read x = Nat.succ (read k)
  | .unknown => True

def primitive (base : Nat) (step : Nat → Nat → Nat) : Nat → Nat
  | 0 => base
  | k + 1 => step k (primitive base step k)

/- Exhaustion has no result. An unknown head stays as a symbolic call.
   The machine additionally charges table probes and nested computations. -/
def reduce (view : T → Head T) (base : T) (step : T → T → T)
    (stuck : T → T) : Nat → T → Option T
  | 0, _ => none
  | fuel + 1, x =>
    match view x with
    | .zero => some base
    | .succ k => (reduce view base step stuck fuel k).map (step k)
    | .unknown => some (stuck x)

theorem reduce_sound {read : T → Nat} {view : T → Head T} {base : T}
    {step : T → T → T} {stuck : T → T} {f : Nat → Nat → Nat}
    (tags : ∀ x, Describes read x (view x))
    (body : ∀ k v, read (step k v) = f (read k) (read v))
    (pending : ∀ k, read (stuck k) = primitive (read base) f (read k))
    (fuel : Nat) (x t : T) (ok : reduce view base step stuck fuel x = some t) :
    read t = primitive (read base) f (read x) := by
  induction fuel generalizing x t with
  | zero => cases ok
  | succ fuel ih =>
    have tag := tags x
    rw [reduce] at ok
    cases h : view x with
    | unknown =>
      rw [h] at ok
      cases ok
      exact pending x
    | zero =>
      rw [h] at tag ok
      cases ok
      change read x = 0 at tag
      rw [tag, primitive]
    | succ k =>
      rw [h] at tag ok
      change read x = Nat.succ (read k) at tag
      change (reduce view base step stuck fuel k).map (step k) = some t at ok
      cases hv : reduce view base step stuck fuel k with
      | none => rw [hv] at ok; cases ok
      | some v =>
        rw [hv] at ok
        cases ok
        rw [body, ih k v hv, tag, primitive]

structure Law (T : Type) where
  lhs : Expr T
  rhs : Expr T

def sides (q : Law T) (rs : Rules T) (x : T) : T × T :=
  (q.lhs rs x, q.rhs rs x)

def Proven (read : T → Nat) (q : Law T) : Prop :=
  ∀ rs, Valid read rs → ∀ x, read (q.lhs rs x) = read (q.rhs rs x)

/- At an explicit instance, arguments can themselves use prior rewrites. -/
def specialize (q : Law T) (arg : Expr T) : Law T :=
  ⟨fun rs x => q.lhs rs (arg rs x), fun rs x => q.rhs rs (arg rs x)⟩

theorem specialize_sound {read : T → Nat} {q : Law T} (h : Proven read q)
    (arg : Expr T) : Proven read (specialize q arg) :=
  fun rs ok x => h rs ok (arg rs x)

def install (x : T) (rs : Rules T) : List (Law T) → Rules T
  | [] => rs
  | q :: rest => install x (sides q rs x :: rs) rest

theorem extend {read : T → Nat} {rs : Rules T} (ok : Valid read rs)
    (a b : T) (eq : read a = read b) : Valid read ((a, b) :: rs) := by
  intro p hp
  cases hp with
  | head => exact eq
  | tail _ h => exact ok p h

theorem install_sound {read : T → Nat} {hints : List (Law T)}
    (known : ∀ q ∈ hints, Proven read q) (x : T) (rs : Rules T)
    (ok : Valid read rs) : Valid read (install x rs hints) := by
  induction hints generalizing rs with
  | nil => exact ok
  | cons q rest ih =>
    have eq := known q List.mem_cons_self rs ok x
    exact ih (fun p h => known p (List.mem_cons_of_mem _ h)) _
      (extend ok _ _ eq)

theorem start {read : T → Nat} {hints : List (Law T)}
    (known : ∀ q ∈ hints, Proven read q) (x : T) :
    Valid read (install x [] hints) :=
  install_sound known x [] (by intro p h; cases h)

def matchesLaw [DecidableEq T] (q : Law T) (rs : Rules T) (x : T) : Bool :=
  decide (q.lhs rs x = q.rhs rs x)

theorem matched [DecidableEq T] {q : Law T} {read : T → Nat}
    {f g : Nat → Nat} (l : Models read q.lhs f) (r : Models read q.rhs g)
    {rs : Rules T} (ok : Valid read rs) {x : T} (h : matchesLaw q rs x = true) :
    f (read x) = g (read x) := by
  have eq : q.lhs rs x = q.rhs rs x := of_decide_eq_true h
  exact (l rs ok x).symm.trans ((congrArg read eq).trans (r rs ok x))

/- A fresh symbol stands for the arbitrary argument in a direct proof
   and the predecessor in a step. Both runs begin with an empty table. -/
def direct [DecidableEq T] (q : Law T) (hints : List (Law T)) (x : T) : Bool :=
  matchesLaw q (install x [] hints) x

def byInduction [DecidableEq T] (q : Law T) (hints : List (Law T))
    (zero k next : T) : Bool :=
  let rs := install k [] hints
  direct q hints zero && matchesLaw q (sides q rs k :: rs) next

structure Interprets (q : Law T) (hints : List (Law T))
    (read : Nat → T → Nat) (f g : Nat → Nat) : Prop where
  left : ∀ n, Models (read n) q.lhs f
  right : ∀ n, Models (read n) q.rhs g
  known : ∀ n, ∀ h ∈ hints, Proven (read n) h

theorem reuse {read : T → Nat} {q : Law T} {f g : Nat → Nat}
    (l : Models read q.lhs f) (r : Models read q.rhs g)
    (proved : ∀ n, f n = g n) : Proven read q := by
  intro rs ok x
  rw [l rs ok, r rs ok, proved]

theorem direct_sound [DecidableEq T] {q : Law T} {hints : List (Law T)}
    {read : Nat → T → Nat} {f g : Nat → Nat}
    (spec : Interprets q hints read f g) {x : T} (symbol : ∀ n, read n x = n)
    (ok : direct q hints x = true) : ∀ n, f n = g n := by
  intro n
  have h := matched (spec.left n) (spec.right n) (start (spec.known n) x) ok
  rw [symbol] at h
  exact h

theorem both {a b : Bool} (ok : (a && b) = true) : a = true ∧ b = true := by
  cases a
  · cases ok
  · exact ⟨rfl, ok⟩

theorem induction_sound [DecidableEq T] {q : Law T} {hints : List (Law T)}
    {read : Nat → T → Nat} {f g : Nat → Nat}
    (spec : Interprets q hints read f g) {zero k next : T}
    (base : read 0 zero = 0) (pred : ∀ n, read n k = n)
    (succ : ∀ n, read n next = Nat.succ n)
    (ok : byInduction q hints zero k next = true) : ∀ n, f n = g n := by
  obtain ⟨h0, hs⟩ := both ok
  intro n
  induction n with
  | zero =>
    have h := matched (spec.left 0) (spec.right 0) (start (spec.known 0) zero) h0
    rw [base] at h
    exact h
  | succ n ih =>
    have valid := start (spec.known n) k
    let rs := install k [] hints
    have eq : read n (q.lhs rs k) = read n (q.rhs rs k) := by
      rw [spec.left n rs valid, spec.right n rs valid, pred, ih]
    have added := extend valid _ _ eq
    have h := matched (spec.left n) (spec.right n) added hs
    rw [succ] at h
    exact h

/- A concrete instance, with one symbol for the induction variable. -/
namespace Addition

inductive Node where
  | var
  | zero
  | succ (arg : Node)
  | call (x y : Node)
  deriving DecidableEq

def add (x y : Nat) := primitive y (fun _ v => Nat.succ v) x

def value (n : Nat) : Node → Nat
  | .var => n
  | .zero => 0
  | .succ t => Nat.succ (value n t)
  | .call a b => add (value n a) (value n b)

def view : Node → Head Node
  | .zero => .zero
  | .succ k => .succ k
  | .var => .unknown
  | .call _ _ => .unknown

theorem tag (n : Nat) (t : Node) : Describes (value n) t (view t) := by
  cases t with
  | zero | succ => rfl
  | var | call => exact True.intro

def attempt (rs : Rules Node) (x y : Node) : Option Node :=
  reduce view y (fun _ v => .succ (lookup rs v)) (fun t => .call t y) 2 x

/- A total expression can always retain an opaque call with its original
   meaning. The three calls in this proof all finish within two frames. -/
def op (rs : Rules Node) (x y : Node) : Node :=
  (attempt rs x y).getD (.call x y)

theorem within_budget (rs : Rules Node) (y : Node) :
    attempt rs .zero y = some y ∧
    attempt rs .var y = some (.call .var y) ∧
    attempt rs (.succ .var) y = some (.succ (lookup rs (.call .var y))) :=
  ⟨rfl, rfl, rfl⟩

theorem op_sound (n : Nat) (rs : Rules Node) (ok : Valid (value n) rs) (x y : Node) :
    value n (op rs x y) = add (value n x) (value n y) := by
  unfold op
  cases h : attempt rs x y with
  | none => rfl
  | some v =>
    exact reduce_sound (f := fun _ v => Nat.succ v) (step := fun _ v => .succ (lookup rs v))
      (stuck := fun t => .call t y) (base := y) (tag n)
      (fun _ t => congrArg Nat.succ (lookup_sound (value n) rs ok t))
      (fun _ => rfl) 2 x v h

def claim : Law Node := ⟨applyTwo op leaf (fixed .zero), leaf⟩

theorem checked : byInduction claim [] .zero .var (.succ .var) = true := rfl

theorem rejects_base :
    direct ⟨claim.lhs, applyOne (fun _ t => .succ t) leaf⟩ [] .zero = false := rfl

theorem rejects_step :
    let bad : Law Node := ⟨claim.lhs, fixed .zero⟩
    direct bad [] .zero = true ∧ byInduction bad [] .zero .var (.succ .var) = false :=
  ⟨rfl, rfl⟩

theorem right_zero : ∀ n, add n 0 = n := by
  have spec : Interprets claim [] value (fun x => add x 0) id := by
    constructor
    · intro n
      exact applyTwo_sound (op_sound n) (leaf_sound (value n)) (fixed_sound (value n) Node.zero)
    · exact fun n => leaf_sound (value n)
    · intro n q h
      cases h
  exact induction_sound spec rfl (fun _ => rfl) (fun _ => rfl) checked

end Addition
end NaturalProof
