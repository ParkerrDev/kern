import Init

/- Finite abstraction for refutations in src/order.s. A slot is either a
   literal (including both signed endpoints) or an unbounded integer input.
   This models the order argument. It does not verify the assembly parser. -/
namespace OrderProof

def below (xs : List Int) (v : Int) : Nat :=
  (xs.filter (· < v)).length

theorem bounded (xs : List Int) (v : Int) : below xs v ≤ xs.length :=
  List.length_filter_le _ _

theorem mono (xs : List Int) {x y : Int} (h : x < y) : below xs x ≤ below xs y := by
  induction xs with
  | nil => exact Nat.le_refl _
  | cons a xs ih =>
    unfold below at *
    by_cases h₁ : a < x
    · simp [h₁, Int.lt_trans h₁ h, ih]
    · by_cases h₂ : a < y <;> simp [h₁, h₂] <;> omega

theorem strict (xs : List Int) {x y : Int} (mem : x ∈ xs) (h : x < y) :
    below xs x < below xs y := by
  induction xs with
  | nil => contradiction
  | cons a xs ih =>
    rcases List.mem_cons.mp mem with h₁ | h₁
    · subst a
      have := mono xs h
      simp [below, h] at *
      omega
    · specialize ih h₁
      unfold below at *
      by_cases h₂ : a < x
      · simp [h₂, Int.lt_trans h₂ h, ih]
      · by_cases h₃ : a < y <;> simp [h₂, h₃] <;> omega

theorem room (xs : List Int) {x : Int} (mem : x ∈ xs) : below xs x < xs.length :=
  Nat.lt_of_lt_of_le (strict xs mem (show x < x+1 by omega)) (bounded xs _)

/- Each digit either starts below every prior rank, ties a prior rank,
   or sits one step above it. The tail changes more slowly. -/
def choice (prior : List Nat) (step c : Nat) : Prop :=
  c = step ∨ ∃ a ∈ prior, c = a ∨ c = a + step

def trial (lits : List Nat) : Nat → List Nat → Prop
  | _, [] => True
  | step, c :: rest => trial lits (2*step) rest ∧ choice (rest ++ lits) step c

def literal (cs : List Int) (scale : Nat) (v : Int) :=
  (below cs v + 1) * scale

/- Even a sequence of insertions after the current maximum stays below
   the next unused literal rank. In the compiler the cap is 25 * 256. -/
theorem bounded_trial (lits xs : List Nat) (step cap : Nat)
    (floor : 2^xs.length * step ≤ cap)
    (limit : ∀ c ∈ lits, c + 2^xs.length * step ≤ cap)
    (run : trial lits step xs) : ∀ c ∈ xs, c + step ≤ cap := by
  induction xs generalizing step with
  | nil => simp
  | cons c xs ih =>
    rw [List.length_cons, Nat.pow_succ, Nat.mul_assoc] at limit floor
    have rest := ih (2*step) floor limit run.1
    have lower : 2*step ≤ 2^xs.length * (2*step) :=
      Nat.le_mul_of_pos_left _ (Nat.pow_pos (by decide))
    intro v mem
    rcases List.mem_cons.mp mem with rfl | mem
    · rcases run.2 with first | ⟨a, ma, loc⟩
      · omega
      rcases List.mem_append.mp ma with ma | ma
      · have := rest a ma
        omega
      have := limit a ma
      omega
    have := rest v mem
    omega

theorem machine_limit (cs : List Int) (xs : List Nat)
    (nc : cs.length ≤ 24) (nx : xs.length ≤ 8)
    (run : trial (cs.map (literal cs (2^xs.length))) 1 xs) :
    ∀ c ∈ xs, c + 1 ≤ 6400 := by
  have scale : 2^xs.length ≤ 256 := Nat.pow_le_pow_right (by decide) nx
  apply bounded_trial _ _ _ _ (by omega) _ run
  intro v mv
  obtain ⟨x, hx, rfl⟩ := List.mem_map.mp mv
  have rank := room cs hx
  have := Nat.mul_le_mul (show below cs x + 1 ≤ 24 by omega) scale
  unfold literal
  omega

def spaced (xs : List Int) (code : Int → Nat) (step : Nat) : Prop :=
  (∀ x ∈ xs, step ≤ code x) ∧
  (∀ x ∈ xs, ∀ y ∈ xs, x < y → code x + step ≤ code y)

theorem predecessor (xs : List Int) (x : Int) :
    (∀ a ∈ xs, x ≤ a) ∨ (∃ a ∈ xs, a < x ∧ ∀ b ∈ xs, b < x → b ≤ a) := by
  induction xs with
  | nil => exact .inl (by simp)
  | cons y ys ih =>
    simp only [List.mem_cons, forall_eq_or_imp]
    rcases ih with none | ⟨a, mem, lt, greatest⟩
    · by_cases h : x ≤ y
      · exact .inl ⟨h, none⟩
      exact .inr ⟨y, .inl rfl, by omega, fun _ => Int.le_refl _,
        fun b hb _ => by have := none b hb; omega⟩
    · by_cases h : a < y ∧ y < x
      · exact .inr ⟨y, .inl rfl, h.2, fun _ => Int.le_refl _,
          fun b hb l => by have := greatest b hb l; omega⟩
      exact .inr ⟨a, .inr mem, lt, by omega, greatest⟩

theorem extend {xs : List Int} {code : Int → Nat} {s : Nat}
    (h : spaced xs code (2*s)) (x : Int) :
    ∃ f, spaced (x :: xs) f s ∧ (∀ y ∈ xs, f y = code y) ∧
      choice (xs.map code) s (f x) := by
  by_cases seen : x ∈ xs
  · have mem (y : Int) (hy : y ∈ x :: xs) : y ∈ xs := by
      rcases List.mem_cons.mp hy with rfl | hy
      · exact seen
      exact hy
    refine ⟨code, ⟨?_, ?_⟩, fun _ _ => rfl, .inr ⟨_, List.mem_map_of_mem seen, .inl rfl⟩⟩
    · intro y hy
      have := h.1 y (mem y hy)
      omega
    intro a ha b hb lt
    have := h.2 a (mem a ha) b (mem b hb) lt
    omega
  have slot : ∃ c, choice (xs.map code) s c ∧ s ≤ c ∧
      (∀ b ∈ xs, b < x → code b + s ≤ c) ∧ (∀ b ∈ xs, x < b → c + s ≤ code b) := by
    rcases predecessor xs x with none | ⟨a, ma, lt, greatest⟩
    · refine ⟨s, .inl rfl, Nat.le_refl _, ?_, ?_⟩
      · intro b mb _
        have := none b mb
        omega
      intro b mb _
      have := h.1 b mb
      omega
    refine ⟨code a + s, .inr ⟨_, List.mem_map_of_mem ma, .inr rfl⟩, by omega, ?_, ?_⟩
    · intro b mb l
      rcases Int.lt_or_eq_of_le (greatest b mb l) with less | rfl
      · have := h.2 b mb a ma less
        omega
      exact Nat.le_refl _
    intro b mb l
    have := h.2 a ma b mb (Int.lt_trans lt l)
    omega
  obtain ⟨c, hc, low, left, right⟩ := slot
  let f (y : Int) := if y = x then c else code y
  have fx : f x = c := ite_eq_left rfl
  have old (y : Int) (m : y ∈ xs) : f y = code y :=
    ite_eq_right (fun (e : y = x) => seen (e ▸ m))
  refine ⟨f, ⟨?_, ?_⟩, old, fx.symm ▸ hc⟩
  · intro y my
    rcases List.mem_cons.mp my with rfl | my
    · exact fx.symm ▸ low
    rw [old y my]
    have := h.1 y my
    omega
  intro a ma b mb lt
  rcases List.mem_cons.mp ma with rfl | ha <;> rcases List.mem_cons.mp mb with rfl | hb
  · omega
  · rw [fx, old b hb]
    exact right b hb lt
  · rw [old a ha, fx]
    exact left a ha lt
  rw [old a ha, old b hb]
  have := h.2 a ha b hb lt
  omega

theorem covered (cs xs : List Int) (step : Nat) :
    ∃ code, spaced (xs ++ cs) code step ∧
      (∀ c ∈ cs, code c = literal cs (2^xs.length * step) c) ∧
      trial (cs.map code) step (xs.map code) := by
  induction xs generalizing step with
  | nil =>
    refine ⟨literal cs step, ⟨?_, ?_⟩, by simp, trivial⟩
    · intro x _
      simp only [literal, Nat.succ_mul]
      omega
    intro x hx y _ lt
    have bound := Nat.mul_le_mul_right step (Nat.succ_le_succ (strict cs hx lt))
    unfold literal
    rw [Nat.succ_mul (below cs x + 1)] at bound
    exact bound
  | cons x xs ih =>
    obtain ⟨code, h, lits, checked⟩ := ih (2*step)
    obtain ⟨f, good, old, hc⟩ := extend h x
    have keep (c : Int) (m : c ∈ cs) := old c (List.mem_append_right _ m)
    have tail (y : Int) (m : y ∈ xs) := old y (List.mem_append_left _ m)
    refine ⟨f, good, ?_, ?_⟩
    · intro c m
      rw [keep c m, lits c m, List.length_cons, Nat.pow_succ, Nat.mul_assoc]
    simp only [List.map_cons, trial, List.map_congr_left keep, List.map_congr_left tail]
    rw [List.map_append] at hc
    exact ⟨checked, hc⟩

/- Comparison and selection suffice for min, max and ordered branches.
   Negation and conjunction suffice for all Boolean combinations. -/
inductive Term (ι : Type) where
  | atom (i : ι)
  | select (left right yes no : Term ι)

inductive Formula (ι : Type) where
  | less (left right : Term ι)
  | neg (p : Formula ι)
  | conj (p q : Formula ι)

variable {ι : Type}

def value (env : ι → Int) : Term ι → Int
  | .atom i => env i
  | .select a b t e => if value env a < value env b then value env t else value env e

def holds (env : ι → Int) : Formula ι → Prop
  | .less a b => value env a < value env b
  | .neg p => ¬ holds env p
  | .conj p q => holds env p ∧ holds env q

/- A median uses only selections, so the finite refutation argument below
   also applies to nested medians. The native paths receive c, b, a. -/
def smaller (a b : Term ι) : Term ι := .select a b a b
def larger (a b : Term ι) : Term ι := .select a b b a
def middle (a b c : Term ι) : Term ι :=
  larger (smaller a b) (smaller (larger a b) c)

def median (a b c : Int) : Int := max (min a b) (min (max a b) c)

theorem middle_value (env : ι → Int) (a b c : Term ι) :
    value env (middle a b c) = median (value env a) (value env b) (value env c) := by
  have lo (p q : Term ι) : value env (smaller p q) = min (value env p) (value env q) := by
    simp only [smaller, value]
    split <;> omega
  have hi (p q : Term ι) : value env (larger p q) = max (value env p) (value env q) := by
    simp only [larger, value]
    split <;> omega
  simp only [middle, median, lo, hi]

/- One bit at a time, matching the unsigned masks in o_bounds. Input
   indices 0..7 give lower bounds, 8..15 upper bounds, 16 signed fit. -/
namespace Selection

def fact (env : Nat → Int) (i : Nat) (x : Int) : Prop :=
  if i < 8 then env i ≤ x
  else if i < 16 then x ≤ env (i-8)
  else -(2^63) ≤ x ∧ x < 2^63

def valid (env : Nat → Int) (mask : Nat) (x : Int) : Prop :=
  ∀ i < 17, mask.testBit i → fact env i x

def merge (a b selector : Nat) := (a &&& b) ||| ((a ||| b) &&& selector)

variable {env : Nat → Int} {a b c : Nat} {x y z : Int}

theorem branch (ha : valid env a x) (hb : valid env b y) (p : Bool) :
    valid env (a &&& b) (if p then x else y) := by
  intro i hi bit
  simp only [Nat.testBit_and, Bool.and_eq_true] at bit
  cases p
  · exact hb i hi bit.2
  · exact ha i hi bit.1

theorem extrema (ha : valid env a x) (hb : valid env b y) :
    valid env (merge a b 255) (max x y) ∧ valid env (merge a b 65280) (min x y) := by
  have low (i : Nat) (hi : i < 17) : (255 : Nat).testBit i = true ↔ i < 8 := by
    revert hi
    exact (by decide : ∀ j < 17, (255 : Nat).testBit j = true ↔ j < 8) i
  have high (i : Nat) (hi : i < 17) : (65280 : Nat).testBit i = true ↔ 8 ≤ i ∧ i < 16 := by
    revert hi
    exact (by decide : ∀ j < 17, (65280 : Nat).testBit j = true ↔ 8 ≤ j ∧ j < 16) i
  constructor <;> intro i hi bit <;>
    simp only [merge, Nat.testBit_or, Nat.testBit_and, Bool.or_eq_true,
      Bool.and_eq_true, low i hi, high i hi] at bit <;>
    rcases bit with ⟨h,k⟩ | ⟨h | h,k⟩
  all_goals
    first | have hx := ha i hi h | have hx := hb i hi h
    first | have hy := hb i hi k | have hy := k
    unfold fact at *
    by_cases h₁ : i < 8 <;> by_cases h₂ : i < 16 <;>
      simp only [h₁, h₂, ite_true, ite_false] at hx hy ⊢ <;> omega

theorem majority (ha : valid env a x) (hb : valid env b y) (hc : valid env c z) :
    valid env (merge a b c) (median x y z) := by
  intro i hi bit
  simp only [merge, Nat.testBit_or, Nat.testBit_and, Bool.or_eq_true, Bool.and_eq_true] at bit
  unfold median
  have pair : (fact env i x ∧ fact env i y) ∨
      ((fact env i x ∨ fact env i y) ∧ fact env i z) := by
    rcases bit with ⟨h,k⟩ | ⟨h | h,k⟩
    · exact .inl ⟨ha i hi h, hb i hi k⟩
    · exact .inr ⟨.inl (ha i hi h), hc i hi k⟩
    · exact .inr ⟨.inr (hb i hi h), hc i hi k⟩
  unfold fact at *
  by_cases h₁ : i < 8 <;> by_cases h₂ : i < 16 <;>
      simp only [h₁, h₂, ite_true, ite_false] at pair ⊢ <;> omega

theorem conflict (ha : valid env a x) (hb : valid env b y) (i : Nat) (hi : i < 8)
    (lower : a.testBit i) (upper : b.testBit (i+8)) : ¬ x < y := by
  have hx := ha i (by omega) lower
  have hy := hb (i+8) (by omega) upper
  simp [fact, hi, show ¬ i+8 < 8 by omega, show i+8 < 16 by omega] at hx hy
  omega

end Selection

/- The threshold pass tests an integer disequality using every Boolean
   input vector and only the distinct cuts induced by signed literals. -/
namespace Threshold

theorem assignment (n : Nat) (b : Nat → Bool) :
    ∃ row < 2^n, ∀ i < n, row.testBit i = b i := by
  induction n generalizing b with
  | zero => exact ⟨0, by decide, by simp⟩
  | succ n ih =>
    obtain ⟨r, hr, bits⟩ := ih (fun i => b (i+1))
    let k := if b 0 then 1 else 0
    have hk : k ≤ 1 := by unfold k; split <;> decide
    refine ⟨2*r+k, by rw [Nat.pow_succ]; omega, ?_⟩
    intro i hi
    cases i with
    | zero =>
      rw [Nat.testBit_zero]
      cases h : b 0 <;> simp [k, h, Nat.add_mod]
    | succ i =>
      rw [Nat.testBit_succ, show (2*r+k)/2 = r by omega]
      exact bits i (by omega)

def column (i : Nat) : Nat :=
  ([0xaaaaaaaaaaaaaaaa, 0xcccccccccccccccc, 0xf0f0f0f0f0f0f0f0,
    0xff00ff00ff00ff00, 0xffff0000ffff0000, 0xffffffff00000000] : List Nat)[i]?.getD 0

theorem columns : ∀ j < 64, ∀ i < 6,
    (column i).testBit j = j.testBit i := by decide

theorem lane (block j i : Nat) (hj : j < 64) :
    (64 * block + j).testBit i =
      if i < 6 then (column i).testBit j else (64 * block).testBit i := by
  have h := Nat.testBit_two_pow_mul_add block (show j < 2^6 from hj) i
  have z := Nat.testBit_two_pow_mul_add block (show 0 < 2^6 by decide) i
  by_cases small : i < 6
  · rw [ite_eq_left small, columns j hj i small]
    exact h.trans (ite_eq_left small)
  · rw [ite_eq_right small]
    exact (h.trans (ite_eq_right small)).trans (z.trans (ite_eq_right small)).symm

def cut (t : Option Int) (k : Int) : Bool :=
  match t with
  | none => false
  | some v => decide (v ≤ k)

theorem representative (cs : List Int) (t : Int) :
    ∃ c : Option Int, (c = none ∨ ∃ v ∈ cs, c = some v) ∧
      ∀ k ∈ cs, cut c k = decide (t ≤ k) := by
  by_cases h : ∃ x ∈ cs, t ≤ x
  · let xs := cs.filter (fun x => decide (t ≤ x))
    have ne : xs ≠ [] := by
      obtain ⟨x, hx, ht⟩ := h
      have : x ∈ xs := List.mem_filter.mpr ⟨hx, by simpa using ht⟩
      intro empty
      simp [empty] at this
    have mem := List.mem_filter.mp (List.min_mem ne)
    refine ⟨some (xs.min ne), .inr ⟨_, mem.1, rfl⟩, ?_⟩
    intro k hk
    have lower := of_decide_eq_true mem.2
    have least : t ≤ k → xs.min ne ≤ k := fun htk =>
      List.min_le_of_mem (List.mem_filter.mpr ⟨hk, by simpa using htk⟩)
    simp only [cut, decide_eq_decide]
    omega
  · refine ⟨none, .inl rfl, ?_⟩
    intro k hk
    have : ¬ t ≤ k := fun ht => h ⟨k, hk, ht⟩
    simp [cut, this]

inductive Guard where
  | lt | le | gt | ge | eq | ne
  | other (test : (Nat → Int) → Bool)

def Guard.eval (env : Nat → Int) (x y : Int) : Guard → Bool
  | .lt => decide (x < y)
  | .le => decide (x ≤ y)
  | .gt => decide (x > y)
  | .ge => decide (x ≥ y)
  | .eq => decide (x = y)
  | .ne => decide (x ≠ y)
  | .other test => test env

def Guard.direct : Guard → Prop
  | .other _ => False
  | _ => True

def Guard.pick (x y : Bool) : Guard → Bool
  | .lt | .le => y
  | .gt | .ge => x
  | .eq | .other _ => false
  | .ne => true

theorem blend (yes no guard : Bool) :
    (no ^^ ((yes ^^ no) && guard)) = (if guard then yes else no) := by
  cases yes <;> cases no <;> cases guard <;> decide

/- Each differing pair of operand bits determines the comparison.
   Matching bits say nothing about the order of distinct integers. -/
theorem separated (g : Guard) (env : Nat → Int) {x y t : Int} {u v : Bool}
    (hu : u = true ↔ t ≤ x) (hv : v = true ↔ t ≤ y) (direct : g.direct)
    (apart : u ≠ v) : g.pick u v = g.eval env x y := by
  cases u <;> cases v <;> cases g <;>
    simp_all [Guard.direct, Guard.pick, Guard.eval] <;> omega

inductive Expr (n : Nat) (cs : List Int) where
  | input (i : Fin n)
  | literal (k : Int) (mem : k ∈ cs)
  | lo (a b : Expr n cs)
  | hi (a b : Expr n cs)
  | mid (a b c : Expr n cs)
  | branch (g : Guard) (a b yes no : Expr n cs)

variable {n : Nat} {cs : List Int}

def eval (x : Nat → Int) : Expr n cs → Int
  | .input i => x i
  | .literal k _ => k
  | .lo a b => min (eval x a) (eval x b)
  | .hi a b => max (eval x a) (eval x b)
  | .mid a b c => median (eval x a) (eval x b) (eval x c)
  | .branch g a b y z =>
    if g.eval x (eval x a) (eval x b) then eval x y else eval x z

def bit (r : Nat) (t : Option Int) : Expr n cs → Bool
  | .input i => r.testBit i
  | .literal k _ => cut t k
  | .lo a b => bit r t a && bit r t b
  | .hi a b => bit r t a || bit r t b
  | .mid a b c => (bit r t a && bit r t b) || ((bit r t a || bit r t b) && bit r t c)
  | .branch g a b y z =>
    if g.pick (bit r t a) (bit r t b) then bit r t y else bit r t z

def approved (r : Nat) (t : Option Int) : Expr n cs → Prop
  | .input _ | .literal .. => True
  | .lo a b | .hi a b => approved r t a ∧ approved r t b
  | .mid a b d => approved r t a ∧ approved r t b ∧ approved r t d
  | .branch g a b y z =>
    approved r t a ∧ approved r t b ∧ approved r t y ∧ approved r t z ∧
      (bit r t y = bit r t z ∨ (g.direct ∧ bit r t a ≠ bit r t b))

theorem commute (x : Nat → Int) (t : Int) (r : Nat) (c : Option Int)
    (args : ∀ i < n, r.testBit i = decide (t ≤ x i))
    (lits : ∀ k ∈ cs, cut c k = decide (t ≤ k)) (e : Expr n cs)
    (ok : approved r c e) : bit r c e = true ↔ t ≤ eval x e := by
  induction e with
  | input i => simp [bit, eval, args i i.isLt]
  | literal k mem => simp [bit, eval, lits k mem]
  | lo a b ha hb | hi a b ha hb =>
    simp only [approved] at ok
    simp only [bit, eval, Bool.and_eq_true, Bool.or_eq_true, ha ok.1, hb ok.2]
    omega
  | mid a b d ha hb hd =>
    simp only [approved] at ok
    simp only [bit, eval, median, Bool.and_eq_true, Bool.or_eq_true,
      ha ok.1, hb ok.2.1, hd ok.2.2]
    omega
  | branch g a b y z ha hb hy hz =>
    simp only [approved] at ok
    obtain ⟨pa, pb, py, pz, choice⟩ := ok
    specialize hy py
    specialize hz pz
    simp only [bit, eval]
    rcases choice with same | ⟨direct, apart⟩
    · rw [same, ite_self]
      split <;> simp_all
    · rw [separated g x (ha pa) (hb pb) direct apart]
      split <;> assumption

theorem identity (a b : Expr n cs)
    (same : ∀ r < 2^n, ∀ c, (c = none ∨ ∃ v ∈ cs, c = some v) →
      approved r c a ∧ approved r c b ∧ bit r c a = bit r c b)
    (x : Nat → Int) : eval x a = eval x b := by
  have agree (t : Int) : t ≤ eval x a ↔ t ≤ eval x b := by
    obtain ⟨r, hr, args⟩ := assignment n (fun i => decide (t ≤ x i))
    obtain ⟨c, hc, lits⟩ := representative cs t
    obtain ⟨ha, hb, eq⟩ := same r hr c hc
    rw [← commute x t r c args lits a ha, ← commute x t r c args lits b hb, eq]
  exact Int.le_antisymm ((agree _).mp (Int.le_refl _)) ((agree _).mpr (Int.le_refl _))

/- When a threshold leaves a guard undecided, the checker compares
   normalized expression keys. The sign of a Boolean number records
   negation. Integer numbers always denote the original value. -/
namespace Matching

def relation (x y : Int) : Guard → Bool
  | .lt => decide (x < y)
  | .gt => decide (y < x)
  | .le => !(decide (y < x))
  | .ge => !(decide (x < y))
  | .eq => decide (x = y)
  | .ne => !(decide (x = y))
  | .other _ => false

theorem normalize (g : Guard) (env : Nat → Int) (x y : Int) (direct : g.direct) :
    relation x y g = g.eval env x y := by
  apply Bool.eq_iff_iff.mpr
  cases g <;> simp_all [Guard.direct, relation, Guard.eval] <;> omega

theorem commute (x y : Int) (a b : Bool) :
    min x y = min y x ∧ max x y = max y x ∧
    decide (x = y) = decide (y = x) ∧ decide (a = b) = decide (b = a) ∧
    (a && b) = (b && a) ∧ (a || b) = (b || a) := by
  cases a <;> cases b <;> simp [eq_comm] <;> omega

theorem repeated (x y : Int) (b : Bool) :
    min x x = x ∧ max x x = x ∧ (b && b) = b ∧ (b || b) = b ∧
    median x x y = x ∧ median x y x = x ∧ median y x x = x := by
  unfold median
  cases b <;> simp <;> omega

theorem contains (x y : Int) :
    min (min x y) x = min x y ∧ min (min x y) y = min x y ∧
    min x (min x y) = min x y ∧ min y (min x y) = min x y ∧
    max (max x y) x = max x y ∧ max (max x y) y = max x y ∧
    max x (max x y) = max x y ∧ max y (max x y) = max x y := by
  omega

theorem absorption (x y : Int) :
    min (max x y) x = x ∧ min (max x y) y = y ∧
    min x (max x y) = x ∧ min y (max x y) = y ∧
    max (min x y) x = x ∧ max (min x y) y = y ∧
    max x (min x y) = x ∧ max y (min x y) = y := by
  omega

theorem sameBranch {α : Type} (test : Bool) (x : α) :
    (if test then x else x) = x := by
  cases test <;> rfl

theorem swap {α : Type} (test negated : Bool) (yes no : α) :
    (if test ^^ negated then yes else no) =
    (if test then (if negated then no else yes) else (if negated then yes else no)) := by
  cases test <;> cases negated <;> rfl

/- Interpret each key using the values of its earlier operands. The
   assembly allocates a new number from the current instruction address.
   The model assumes fresh addresses and correct decoding of operands. -/
structure Key where
  op : Nat
  first : Int
  second : Int
  third : Int
  deriving DecidableEq

abbrev Table := List (Key × Nat)

def lookup (key : Key) : Table → Option Nat
  | [] => none
  | (k, id) :: rest => if key = k then some id else lookup key rest

variable {α : Type} {value : Key → α} {number : Nat → α}

def valid (value : Key → α) (number : Nat → α) (table : Table) : Prop :=
  ∀ k id, (k, id) ∈ table → value k = number id

theorem insert {table : Table} (ok : valid value number table) (k : Key) (id : Nat)
    (fresh : value k = number id) : valid value number ((k, id) :: table) := by
  intro q n mem
  rcases List.mem_cons.mp mem with pair | older
  · cases pair
    exact fresh
  · exact ok q n older

theorem reuse {table : Table} (ok : valid value number table) (k : Key) (id : Nat)
    (hit : lookup k table = some id) : value k = number id := by
  apply ok
  clear ok
  induction table with
  | nil => contradiction
  | cons entry rest ih =>
    obtain ⟨q, n⟩ := entry
    simp only [lookup] at hit
    split at hit
    · simp_all
    · exact List.mem_cons.mpr (.inr (ih hit))

theorem same {table : Table} (ok : valid value number table) (a b : Key) (id : Nat)
    (left : lookup a table = some id) (right : lookup b table = some id) :
    value a = value b :=
  (reuse ok a id left).trans (reuse ok b id right).symm

end Matching

end Threshold

theorem reverse_arguments (a b c : Int) : median c b a = median a b c := by
  unfold median
  omega

theorem median_monotone {a b c x y z : Int} (ax : a ≤ x) (by' : b ≤ y) (cz : c ≤ z) :
    median a b c ≤ median x y z := by
  unfold median
  omega

theorem extrema_exclude {a b k : Int} (ha : a ≠ k) (hb : b ≠ k) :
    min a b ≠ k ∧ max a b ≠ k := by
  omega

theorem selections_exclude {a b c k : Int} (ha : a ≠ k) (hb : b ≠ k) (hc : c ≠ k) :
    median a b c ≠ k ∧ min (max a b) c ≠ k := by
  unfold median
  obtain ⟨lo, hi⟩ := extrema_exclude ha hb
  have lower := (extrema_exclude hi hc).1
  exact ⟨(extrema_exclude lo lower).2, lower⟩

theorem one_outlier (a b c : Int) :
    min a b ≤ median a b c ∧ median a b c ≤ max a b := by
  unfold median
  omega

theorem clamp_contract (x lo hi : Int) (ordered : lo ≤ hi) :
    let y := min (max x lo) hi
    lo ≤ y ∧ y ≤ hi ∧ (y = x ↔ lo ≤ x ∧ x ≤ hi) ∧ y = median x lo hi := by
  unfold median
  omega

theorem boolean_integer (p : Bool) :
    let y : Int := if p then 1 else 0
    0 ≤ y ∧ y ≤ 1 ∧ (y = 1 ↔ p = true) := by
  cases p <;> decide

theorem invariant (env image : ι → Int)
    (same : ∀ i j, image i < image j ↔ env i < env j) (p : Formula ι) :
    holds image p ↔ holds env p := by
  have pair (t : Term ι) : ∃ i, value image t = image i ∧ value env t = env i := by
    induction t with
    | atom i => exact ⟨i, rfl, rfl⟩
    | select a b t e ha hb ht he =>
      obtain ⟨i, hi, hi'⟩ := ha
      obtain ⟨j, hj, hj'⟩ := hb
      simp only [value, hi, hi', hj, hj', same]
      split <;> assumption
  induction p with
  | less a b =>
    obtain ⟨i, hi, hi'⟩ := pair a
    obtain ⟨j, hj, hj'⟩ := pair b
    simp only [holds, hi, hi', hj, hj', same]
  | neg _ h => exact not_congr h
  | conj _ _ h k => exact and_congr h k

abbrev Slot (cs : List Int) (n : Nat) := Fin cs.length ⊕ Fin n

def original (cs : List Int) {n : Nat} (args : Fin n → Int) : Slot cs n → Int :=
  Sum.elim cs.get args

def abstractEnv (cs : List Int) {n : Nat} (args : Fin n → Nat) : Slot cs n → Int :=
  Sum.elim (fun i => ↑(literal cs (2^n) (cs.get i))) (fun i => ↑(args i))

/- A required truth value is a consequence of satisfying the assertions.
   Leave both sides of a true disjunction or false conjunction alone.
   A missing mark or an omitted edge can only lose a derivation. -/
namespace Bounds

inductive Required (query : Prop) : Prop → Prop where
  | root : Required query query
  | left {p q} : Required query (p ∧ q) → Required query p
  | right {p q} : Required query (p ∧ q) → Required query q
  | neither {p q} : Required query (¬ (p ∨ q)) → Required query (¬ p ∧ ¬ q)
  | failed {p q} : Required query (¬ (p → q)) → Required query (p ∧ ¬ q)
  | flip {p} : Required query (¬ ¬ p) → Required query p

theorem forced {query p : Prop} (h : Required query p) (model : query) : p := by
  induction h with
  | root => exact model
  | left _ ih => exact ih.1
  | right _ ih => exact ih.2
  | neither _ ih => exact ⟨fun hp => ih (.inl hp), fun hq => ih (.inr hq)⟩
  | failed _ ih => exact ⟨Classical.byContradiction fun hn => ih fun hp => (hn hp).elim,
                          fun hq => ih fun _ => hq⟩
  | flip _ ih => exact Classical.byContradiction ih

/- Each stored bound starts at a literal and follows required edges.
   The checked increment drops an edge if the result would overflow. -/
inductive Lower (query : Prop) : Int → Int → Prop where
  | literal (k : Int) : Lower query k k
  | weak {x y k} : Lower query x k → Required query (x ≤ y) → Lower query y k
  | strict {x y k} : Lower query x k → Required query (x < y) → Lower query y (k+1)
  | notWeak {x y k} : Lower query x k → Required query (¬ y ≤ x) → Lower query y (k+1)
  | notStrict {x y k} : Lower query x k → Required query (¬ y < x) → Lower query y k

theorem sound {query : Prop} {x k : Int} (h : Lower query x k) (model : query) :
    k ≤ x := by
  induction h with
  | literal => exact Int.le_refl _
  | weak _ edge ih | strict _ edge ih | notWeak _ edge ih | notStrict _ edge ih =>
    have := forced edge model
    omega

theorem contradiction {query : Prop} {hi k : Int} (h : Lower query hi k)
    (tooHigh : hi < k) : ¬ query :=
  fun model => Int.not_le_of_gt tooHigh (sound h model)

end Bounds

/- Each distinct interior rank consumes one integer. A tie cannot
   extend a strict chain. Only gaps with two literal endpoints count. -/
def rising {α : Type} (r : α → Int) (hi : α) : α → List α → Prop
  | lo, [] => r lo < r hi
  | lo, x :: rest => r lo < r x ∧ rising r hi x rest

theorem gap_bound {α : Type} (r v : α → Int)
    (same : ∀ i j, r i < r j ↔ v i < v j) (lo hi : α) (xs : List α)
    (chain : rising r hi lo xs) : (xs.length : Int) < v hi - v lo := by
  induction xs generalizing lo with
  | nil =>
    have := (same lo hi).mp chain
    simp only [List.length_nil]
    omega
  | cons x xs ih =>
    have first := (same lo x).mp chain.1
    have tail := ih x chain.2
    simp only [List.length_cons]
    omega

def respectsGaps (cs : List Int) {n : Nat} (r : Slot cs n → Int) : Prop :=
  ∀ (lo hi : Fin cs.length) (xs : List (Slot cs n)),
    rising r (.inl hi) (.inl lo) xs → (xs.length : Int) < cs.get hi - cs.get lo

theorem necessary (cs : List Int) {n : Nat} (env : Fin n → Int) (r : Slot cs n → Int)
    (same : ∀ i j, r i < r j ↔ original cs env i < original cs env j) :
    respectsGaps cs r := by
  intro lo hi xs chain
  exact gap_bound r (original cs env) same (.inl lo) (.inl hi) xs chain

theorem gap_capacity {lo hi : Int} (lower : -(2^63) ≤ lo)
    (upper : hi < 2^63) (ordered : lo < hi) :
    (hi - lo) % (2^64) - 1 = hi - lo - 1 ∧ 0 ≤ hi - lo - 1 := by
  omega

theorem refutation (cs : List Int) {n : Nat} (p : Formula (Slot cs n))
    (checked : ∀ args : Fin n → Nat, trial (cs.map (literal cs (2^n))) 1 (List.ofFn args) →
      respectsGaps cs (abstractEnv cs args) → ¬ holds (abstractEnv cs args) p) :
    ∀ env, ¬ holds (original cs env) p := by
  intro env counterexample
  let xs := List.ofFn env
  obtain ⟨code, h, lits, run⟩ := covered cs xs 1
  have len : xs.length = n := List.length_ofFn
  rw [len, Nat.mul_one] at lits
  rw [List.map_congr_left lits, List.map_ofFn] at run
  have slot (i : Slot cs n) : original cs env i ∈ xs ++ cs := by
    cases i with
    | inl k => exact List.mem_append_right _ (List.get_mem cs k)
    | inr k => exact List.mem_append_left _ (List.mem_ofFn.mpr ⟨k, rfl⟩)
  have image (i : Slot cs n) :
      abstractEnv cs (code ∘ env) i = ↑(code (original cs env i)) := by
    cases i with
    | inl k => exact congrArg Int.ofNat (lits _ (List.get_mem cs k)).symm
    | inr k => rfl
  have same : ∀ i j, abstractEnv cs (code ∘ env) i < abstractEnv cs (code ∘ env) j ↔
      original cs env i < original cs env j := by
    intro i j
    rw [image, image, Int.ofNat_lt]
    constructor
    · intro less
      rcases Int.lt_trichotomy (original cs env i) (original cs env j) with lt | eq | gt
      · exact lt
      · rw [eq] at less
        omega
      have := h.2 _ (slot j) _ (slot i) gt
      omega
    exact h.2 _ (slot i) _ (slot j)
  exact checked _ run (necessary cs env _ same) ((invariant _ _ same p).mpr counterexample)

/- Existential challenges use one interpretation throughout the formula.
   A total function of the first argument also defines a total function
   of any nonempty argument tuple by ignoring the remaining arguments. -/
def fits (v : Int) : Prop := -9223372036854775808 ≤ v ∧ v ≤ 9223372036854775807

inductive Witness where
  | fixed (v : Int) (bounded : fits v)
  | toggle

def evaluate : Witness → Int → Int
  | .fixed v _, _ => v
  | .toggle, x => if x = 0 then 1 else 0

/- In one trial the first complete argument tuple fixes the pivot.
   Equality on the entire tuple includes the empty tuple. -/
def matchTuple : List Int → List Int → Bool → Bool
  | [], [], same => same
  | a :: xs, b :: ys, same => matchTuple xs ys (same && a == b)
  | _, _, _ => false

theorem matchTuple_iff (xs ys : List Int) (same : Bool) :
    matchTuple xs ys same = true ↔ same = true ∧ xs = ys := by
  induction xs generalizing ys same with
  | nil => cases ys <;> simp [matchTuple]
  | cons a xs ih => cases ys <;> simp [matchTuple, ih, and_assoc]

def tupleValue {Args : Type} [DecidableEq Args] (pivot : Args)
    (polarity : Bool) (args : Args) : Int :=
  if args = pivot then (if polarity then 1 else 0) else (if polarity then 0 else 1)

def wrap (v : Int) : Int :=
  if -9223372036854775808 ≤ v ∧ v ≤ 9223372036854775807 then v else 0

theorem tuple_witness {Args : Type} [DecidableEq Args] (pivot : Args)
    (polarity : Bool) (challenge : (Args → Int) → Prop)
    (found : challenge (tupleValue pivot polarity)) :
    ∃ f : Args → Int, challenge (fun args => wrap (f args)) := by
  refine ⟨tupleValue pivot polarity, ?_⟩
  have unchanged (args : Args) :
      wrap (tupleValue pivot polarity args) = tupleValue pivot polarity args := by
    by_cases eq : args = pivot <;> cases polarity <;> simp [eq, tupleValue, wrap]
  simp only [unchanged]
  exact found

theorem witness {Args : Type} (first : Args → Int) (w : Witness)
    (challenge : (Args → Int) → Prop)
    (found : challenge (fun args => evaluate w (first args))) :
    ∃ f : Args → Int, challenge (fun args => wrap (f args)) := by
  refine ⟨fun args => evaluate w (first args), ?_⟩
  have unchanged (x : Int) : wrap (evaluate w x) = evaluate w x := by
    cases w with
    | fixed v bounded => exact ite_eq_left bounded
    | toggle => by_cases h : x = 0 <;> simp [evaluate, h, wrap]
  simp only [unchanged]
  exact found

end OrderProof
