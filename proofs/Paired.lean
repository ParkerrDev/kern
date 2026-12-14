import Init

namespace PairedProof

variable {A B R V T : Type}

/- The right argument may be a list with an element, or a natural
   whose successor has only a predecessor. Termination depends only
   on the left list. The stopping branch has no recursive result. -/
def splitList : List B → Option (B × List B)
  | [] => none
  | b :: ys => some (b, ys)

def splitNat : Nat → Option (Unit × Nat)
  | 0 => none
  | i+1 => some ((), i)

def paired (split : R → Option (B × R)) (empty : R → V)
    (stop : A → List A → V) (step : A → List A → B → R → V → V) :
    List A → R → V
  | [], r => empty r
  | a :: xs, r =>
    match split r with
    | none => stop a xs
    | some (b, rest) => step a xs b rest (paired split empty stop step xs rest)

inductive View (T : Type) where
  | empty
  | more (h t : T)
  | unknown

def Left (elem : T → A) (items : T → List A) (x : T) : View T → Prop
  | .empty => items x = []
  | .more h t => items x = elem h :: items t
  | .unknown => True

def Right (split : R → Option (B × R)) (elem : T → B) (read : T → R)
    (y : T) : View T → Prop
  | .empty => split (read y) = none
  | .more h t => split (read y) = some (elem h, read t)
  | .unknown => True

def reduce (left right : T → View T) (empty : T → T) (stop : T → T → T)
    (step : T → T → T → T → T → T) (stuck : T → T → T) :
    Nat → T → T → Option T
  | 0, _, _ => none
  | n+1, x, y =>
    match left x with
    | .unknown => some (stuck x y)
    | .empty => some (empty y)
    | .more a xs =>
      match right y with
      | .unknown => some (stuck x y)
      | .empty => some (stop a xs)
      | .more b ys =>
        (reduce left right empty stop step stuck n xs ys).map (step a xs b ys)

theorem reduce_sound {split : R → Option (B × R)}
    {f : R → V} {g : A → List A → V} {h : A → List A → B → R → V → V}
    {a : T → A} {as : T → List A} {b : T → B} {bs : T → R} {v : T → V}
    {left right : T → View T} {empty : T → T} {stop : T → T → T}
    {step : T → T → T → T → T → T} {stuck : T → T → T}
    (lhs : ∀ x, Left a as x (left x)) (rhs : ∀ y, Right split b bs y (right y))
    (base : ∀ y, v (empty y) = f (bs y))
    (endCase : ∀ i t, v (stop i t) = g (a i) (as t))
    (next : ∀ i t j r p, v (step i t j r p) = h (a i) (as t) (b j) (bs r) (v p))
    (pending : ∀ x y, v (stuck x y) = paired split f g h (as x) (bs y))
    (fuel : Nat) (x y z : T) (ok : reduce left right empty stop step stuck fuel x y = some z) :
    v z = paired split f g h (as x) (bs y) := by
  induction fuel generalizing x y z with
  | zero => cases ok
  | succ n ih =>
    have l := lhs x
    rw [reduce] at ok
    cases e : left x with
    | unknown =>
      rw [e] at ok
      cases ok
      exact pending x y
    | empty =>
      rw [e] at ok l
      cases ok
      change as x = [] at l
      rw [l, paired, base]
    | more i t =>
      rw [e] at ok l
      change as x = a i :: as t at l
      have r := rhs y
      cases d : right y with
      | unknown =>
        rw [d] at ok
        cases ok
        exact pending x y
      | empty =>
        rw [d] at ok r
        cases ok
        change split (bs y) = none at r
        rw [endCase, l, paired, r]
      | more j u =>
        rw [d] at ok r
        change split (bs y) = some (b j, bs u) at r
        change (reduce left right empty stop step stuck n t u).map (step i t j u) = some z at ok
        cases prev : reduce left right empty stop step stuck n t u with
        | none =>
          rw [prev] at ok
          cases ok
        | some p =>
          rw [prev] at ok
          cases ok
          rw [next, ih t u p prev, l, paired, r]

/- A case choice is one bit per split parameter. Branches are checked
   independently. The interpretation supplies fresh heads and tails.
   A predecessor assignment may vary with the choice of parameters. -/
def allCases : Nat → (List Bool → Bool) → Bool
  | 0, test => test []
  | n+1, test =>
    allCases n (fun bs => test (false :: bs)) &&
    allCases n (fun bs => test (true :: bs))

theorem passed {a b : Bool} (ok : (a && b) = true) : a = true ∧ b = true := by
  cases a with
  | false => cases ok
  | true => exact ⟨rfl, ok⟩

theorem covered {n : Nat} {test : List Bool → Bool} (ok : allCases n test = true)
    (bits : List Bool) (len : bits.length = n) : test bits = true := by
  induction n generalizing test bits with
  | zero =>
    cases bits with
    | nil => exact ok
    | cons => cases len
  | succ n ih =>
    rw [allCases] at ok
    have both := passed ok
    cases bits with
    | nil => cases len
    | cons b t =>
      have rest := Nat.succ.inj len
      cases b with
      | false => exact ih both.1 t rest
      | true => exact ih both.2 t rest

theorem split_induction {n : Nat} (bits : R → List Bool) (len : ∀ r, (bits r).length = n)
    (previous : R → R) (P : List A → R → Prop) (base step : List Bool → Bool)
    (empty : ∀ r, base (bits r) = true → P [] r)
    (next : ∀ a xs r, step (bits r) = true → P xs (previous r) → P (a :: xs) r)
    (ok : (allCases n base && allCases n step) = true) : ∀ xs r, P xs r := by
  have both := passed ok
  intro xs
  induction xs with
  | nil => exact fun r => empty r (covered both.1 _ (len r))
  | cons a xs ih =>
    intro r
    exact next a xs r (covered both.2 _ (len r)) (ih (previous r))

/- A chosen operand may replace an expression only if its Boolean
   value is preserved. Unknown, distinct operands remain symbolic. -/
def shortcut (identity : Bool) (same : Bool) (l r : Option Bool) (x y : Bool) : Bool :=
  if same then x
  else if l == some identity then y
  else if r == some identity then x
  else if l == some (!identity) then x
  else if r == some (!identity) then y
  else if identity then x && y else x || y

theorem shortcut_sound (identity same x y : Bool) (l r : Option Bool)
    (eq : same = true → x = y) (left : ∀ b, l = some b → x = b)
    (right : ∀ b, r = some b → y = b) :
    shortcut identity same l r x y = (if identity then x && y else x || y) := by
  cases same with
  | true =>
    rw [eq rfl]
    cases identity <;> cases y <;> rfl
  | false =>
    cases l with
    | none =>
      cases r with
      | none => cases identity <;> rfl
      | some b =>
        rw [right b rfl]
        cases identity <;> cases b <;> cases x <;> rfl
    | some a =>
      rw [left a rfl]
      cases r with
      | none => cases identity <;> cases a <;> cases y <;> rfl
      | some b =>
        rw [right b rfl]
        cases identity <;> cases a <;> cases b <;> rfl

theorem negate_twice (x : Bool) : (!(!x)) = x := by
  cases x <;> rfl

end PairedProof
