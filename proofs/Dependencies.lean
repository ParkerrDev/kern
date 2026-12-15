import Init

namespace Dependencies

/- Each block comes from two aligned transcripts with the same profile.
   An export has an identical name and signature on both sides. A proof
   includes its query metadata in the byte key. An opaque context change,
   a signature change or a framing mismatch requires a fresh suffix.
   The decoder is assumed to include every free name among the tokens it
   reports. Extra tokens are fine. V can model entire functions. -/
abbrev Bytes := List Nat
abbrev Env (V : Type) := Bytes → V
abbrev Dirty := Nat → Bool

structure Meaning (V : Type) where
  tokens : Bytes → List Bytes
  define : Bytes → List V → V
  prove : Bytes → List V → Prop

def fingerprint (name : Bytes) : Nat :=
  name.foldl (fun h b => (33*h+b)%65536) 0

/- The assembly uses wrapping 32-bit arithmetic and the low halfword.
   Retaining only the low 16 bits after each step gives the same slot. -/
theorem lowBits (h b : Nat) :
    ((33*h+b)%4294967296)%65536 = (33*(h%65536)+b)%65536 := by
  omega

theorem bitRange (name : Bytes) : fingerprint name < 8192*8 := by
  suffices ∀ n : Nat, n < 65536 →
      name.foldl (fun h b => (33*h+b)%65536) n < 65536 from this 0 (by decide)
  induction name with
  | nil => exact fun _ h => h
  | cons b ns ih =>
    intro n _
    exact ih _ (Nat.mod_lt _ (by decide))

def mark (d : Dirty) (n : Bytes) : Dirty :=
  fun i => if i = fingerprint n then true else d i

def clear (d : Dirty) (names : List Bytes) : Bool :=
  !(names.any fun n => d (fingerprint n))

theorem collision (d : Dirty) (x y : Bytes) (rest : List Bytes)
    (same : fingerprint y = fingerprint x) :
    clear (mark d x) (y :: rest) = false := by
  simp [clear, mark, same]

variable {V : Type}

def Agree (d : Dirty) (a b : Env V) :=
  ∀ n, d (fingerprint n) = false → a n = b n

def bind (a : Env V) (n : Bytes) (v : V) : Env V :=
  fun k => if k = n then v else a k

theorem visible {a b : Env V} {d : Dirty} (agree : Agree d a b)
    {ns : List Bytes} (clean : clear d ns = true) : ns.map a = ns.map b := by
  induction ns with
  | nil => rfl
  | cons n ns ih =>
    simp [clear] at clean
    have head := agree n clean.1
    have tail := ih (by simpa [clear] using clean.2)
    simp [head, tail]

theorem changed {a b : Env V} {d : Dirty} (agree : Agree d a b)
    (n : Bytes) (x y : V) : Agree (mark d n) (bind a n x) (bind b n y) := by
  intro k hk
  by_cases eq : fingerprint k = fingerprint n
  · simp [mark, eq] at hk
  · have ne : k ≠ n := fun h => eq (congrArg fingerprint h)
    simp [bind, ne, agree k (by simpa [mark, eq] using hk)]

theorem preserved {a b : Env V} {d : Dirty} (agree : Agree d a b)
    (n : Bytes) (v : V) : Agree d (bind a n v) (bind b n v) := by
  intro k hk
  simp [bind, agree k hk]

inductive Block where
  | publish (name prior next : Bytes)
  | check (prior next : Bytes)
  | restart

variable (m : Meaning V)

def value (a : Env V) (body : Bytes) := m.define body ((m.tokens body).map a)
def holds (a : Env V) (proof : Bytes) := m.prove proof ((m.tokens proof).map a)

def keep (d : Dirty) (x y : Bytes) :=
  decide (x = y) && clear d (m.tokens y)

def dirtyAfter (d : Dirty) (n x y : Bytes) :=
  if keep m d x y then d else mark d n

theorem propagate {a b : Env V} {d : Dirty} (agree : Agree d a b)
    (n x y : Bytes) :
    Agree (dirtyAfter m d n x y) (bind a n (value m a x)) (bind b n (value m b y)) := by
  unfold dirtyAfter
  split
  next h =>
    simp only [keep, Bool.and_eq_true, decide_eq_true_eq] at h
    rw [h.1, value, value, visible agree h.2]
    exact preserved agree n _
  next => exact changed agree n _ _

theorem localProof {a b : Env V} {d : Dirty} (agree : Agree d a b)
    {x y : Bytes} (reused : keep m d x y = true) (old : holds m a x) :
    holds m b y := by
  simp only [keep, Bool.and_eq_true, decide_eq_true_eq] at reused
  unfold holds at *
  rw [reused.1, visible agree reused.2] at old
  exact old

/- restart represents the entire unaligned suffix as one fresh check. -/
def valid (new : Bool) (a : Env V) : List Block → Prop
  | [] => True
  | .publish n x y :: bs =>
      valid new (bind a n (value m a (if new then y else x))) bs
  | .check x y :: bs => holds m a (if new then y else x) ∧ valid new a bs
  | .restart :: bs => valid new a bs

def fresh (d : Dirty) (a : Env V) : List Block → Prop
  | [] => True
  | .publish n x y :: bs =>
      fresh (dirtyAfter m d n x y) (bind a n (value m a y)) bs
  | .check x y :: bs =>
      (keep m d x y = false → holds m a y) ∧ fresh d a bs
  | .restart :: bs => valid m true a bs

theorem coverage (bs : List Block) (a b : Env V) (d : Dirty)
    (agree : Agree d a b) (prior : valid m false a bs) (checked : fresh m d b bs) :
    valid m true b bs := by
  induction bs generalizing d a b with
  | nil => trivial
  | cons block rest ih =>
    cases block with
    | restart => exact checked
    | publish n x y => exact ih _ _ _ (propagate m agree n x y) prior checked
    | check x y =>
      simp only [valid, fresh, Bool.false_eq_true, ite_false, ite_true] at prior checked ⊢
      refine ⟨?_, ih _ _ _ agree prior.2 checked.2⟩
      cases h : keep m d x y with
      | false => exact checked.1 h
      | true => exact localProof m agree h prior.1

theorem session (bs : List Block) (a : Env V) (prior : valid m false a bs)
    (checked : fresh m (fun _ => false) a bs) : valid m true a bs :=
  coverage m bs a a _ (fun _ _ => rfl) prior checked

end Dependencies
