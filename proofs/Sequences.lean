import Init

/- The step receives the head, the tail and the previous answer. Extra
   parameters stay fixed throughout recursion. Symbolic terms, elements
   and answers can have different types. -/
namespace SequenceProof

variable {T A B V : Type}

def fold (base : B) (step : A → List A → B → B) : List A → B
  | [] => base
  | a :: xs => step a xs (fold base step xs)

inductive View (T : Type) where
  | empty
  | cell (head tail : T)
  | stuck

def Describes (item : T → A) (items : T → List A) (x : T) : View T → Prop
  | .empty => items x = []
  | .cell h t => items x = item h :: items t
  | .stuck => True

def reduce (view : T → View T) (base : T) (step : T → T → T → T)
    (pending : T → T) : Nat → T → Option T
  | 0, _ => none
  | fuel + 1, x =>
    match view x with
    | .empty => some base
    | .cell h t => (reduce view base step pending fuel t).map (step h t)
    | .stuck => some (pending x)

theorem reduce_sound {item : T → A} {items : T → List A} {value : T → B}
    {view : T → View T} {base : T} {step : T → T → T → T} {pending : T → T}
    {f : A → List A → B → B} (tags : ∀ x, Describes item items x (view x))
    (body : ∀ h t v, value (step h t v) = f (item h) (items t) (value v))
    (blocked : ∀ x, value (pending x) = fold (value base) f (items x))
    (fuel : Nat) (x y : T) (ok : reduce view base step pending fuel x = some y) :
    value y = fold (value base) f (items x) := by
  induction fuel generalizing x y with
  | zero => cases ok
  | succ fuel ih =>
    have tag := tags x
    rw [reduce] at ok
    cases h : view x with
    | empty =>
      rw [h] at tag ok
      cases ok
      change items x = [] at tag
      rw [tag, fold]
    | stuck =>
      rw [h] at ok
      cases ok
      exact blocked x
    | cell a t =>
      rw [h] at tag ok
      change items x = item a :: items t at tag
      change (reduce view base step pending fuel t).map (step a t) = some y at ok
      cases e : reduce view base step pending fuel t with
      | none => rw [e] at ok; cases ok
      | some v =>
        rw [e] at ok
        cases ok
        rw [body, ih t v e, tag, fold]

/- A valuation interprets symbols at their assigned sorts. Only equality
   of interpretations matters here. Valid tables preserve every rewrite. -/
abbrev Rules (T : Type) := List (T × T)
abbrev Hint (T : Type) := Rules T → T × T
abbrev Claim (T : Type) := Rules T → T → T × T

def Valid (read : T → V) (rs : Rules T) : Prop :=
  ∀ p ∈ rs, read p.1 = read p.2

def lookup [DecidableEq T] (x : T) : Rules T → T
  | [] => x
  | (u, v) :: rs => if x = u then v else lookup x rs

theorem lookup_sound [DecidableEq T] (read : T → V) (x : T) (rs : Rules T)
    (ok : Valid read rs) : read (lookup x rs) = read x := by
  induction rs with
  | nil => rfl
  | cons p rest ih =>
    obtain ⟨u, v⟩ := p
    rw [lookup]
    split
    · subst x
      exact (ok (u, v) List.mem_cons_self).symm
    · exact ih (fun p h => ok p (List.mem_cons_of_mem _ h))

def Known (read : T → V) (hints : List (Hint T)) : Prop :=
  ∀ hint ∈ hints, ∀ rs, Valid read rs → read (hint rs).1 = read (hint rs).2

def install (rs : Rules T) : List (Hint T) → Rules T
  | [] => rs
  | hint :: rest => install (hint rs :: rs) rest

theorem extend {read : T → V} {rs : Rules T} (ok : Valid read rs)
    (p : T × T) (eq : read p.1 = read p.2) : Valid read (p :: rs) := by
  intro q h
  cases h with
  | head => exact eq
  | tail _ h => exact ok q h

theorem install_sound {read : T → V} {hints : List (Hint T)} (known : Known read hints)
    (rs : Rules T) (ok : Valid read rs) : Valid read (install rs hints) := by
  induction hints generalizing rs with
  | nil => exact ok
  | cons hint rest ih =>
    exact ih (fun q h => known q (List.mem_cons_of_mem _ h)) _
      (extend ok _ (known hint List.mem_cons_self rs ok))

def Fits (read : T → V) (q : Claim T) (term : Rules T → T) (l r : V) : Prop :=
  ∀ rs, Valid read rs →
    read (q rs (term rs)).1 = l ∧ read (q rs (term rs)).2 = r

def same [DecidableEq T] (p : T × T) : Bool := decide (p.1 = p.2)

theorem matched [DecidableEq T] {read : T → V} {q : Claim T} {term : Rules T → T}
    {l r : V} (fits : Fits read q term l r) {rs : Rules T} (ok : Valid read rs)
    (h : same (q rs (term rs)) = true) : l = r := by
  have eq : (q rs (term rs)).1 = (q rs (term rs)).2 := of_decide_eq_true h
  obtain ⟨a, b⟩ := fits rs ok
  exact a.symm.trans ((congrArg read eq).trans b)

/- The empty case has its own valuation, including for empty element
   sorts. Only the step may use head. Hints there see the tail equation. -/
def check [DecidableEq T] (q : Claim T) (empty tail : T) (cell : Rules T → T)
    (baseHints stepHints : List (Hint T)) : Bool :=
  let rs := install [q [] tail] stepHints
  same (q (install [] baseHints) empty) && same (q rs (cell rs))

theorem induction_sound [DecidableEq T] {q : Claim T} {empty tail : T} {cell : Rules T → T}
    {baseHints stepHints : List (Hint T)} {left right : List A → V}
    (base : T → V) (step : A → List A → T → V)
    (nilCase : Fits base q (fun _ => empty) (left []) (right []))
    (tailCase : ∀ a xs, Fits (step a xs) q (fun _ => tail) (left xs) (right xs))
    (cellCase : ∀ a xs, Fits (step a xs) q cell (left (a :: xs)) (right (a :: xs)))
    (baseOk : Known base baseHints) (stepOk : ∀ a xs, Known (step a xs) stepHints)
    (h : check q empty tail cell baseHints stepHints = true) :
    ∀ xs, left xs = right xs := by
  have both {u v : Bool} (ok : (u && v) = true) : u = true ∧ v = true := by
    cases u
    · cases ok
    · exact ⟨rfl, ok⟩
  obtain ⟨h₀, h₁⟩ := both h
  intro xs
  induction xs with
  | nil =>
    exact matched nilCase (install_sound baseOk [] (by intro p hp; cases hp)) h₀
  | cons a xs ih =>
    have start : Valid (step a xs) [] := by intro p hp; cases hp
    obtain ⟨l, r⟩ := tailCase a xs [] start
    have ok := extend start (q [] tail) (l.trans (ih.trans r.symm))
    exact matched (cellCase a xs) (install_sound (stepOk a xs) _ ok) h₁

theorem map_length (f : A → B) (xs : List A) :
    (fold [] (fun a _ ys => f a :: ys) xs).length = xs.length := by
  induction xs with
  | nil => rfl
  | cons a xs ih => exact congrArg Nat.succ ih

end SequenceProof
