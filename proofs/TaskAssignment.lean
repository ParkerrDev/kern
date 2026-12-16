/- Project one delayed local from its declaration to the end of its scope.
   An initializer's reads precede its store. A missing else does nothing,
   a borrow projects to its body and return and fail both exit. Each guard
   may choose either path. The projection assumes correct name resolution
   and does not verify the parser, generated code or termination. -/
import Init

namespace TaskAssignment

/- Bit zero means a fresh binding can reach this point. Bit one means an
   initialized binding can. Zero represents a closed path, so a returning
   arm contributes no bits to a join. -/
structure Mask where
  freshBit : Bool
  writtenBit : Bool

def Mask.closed : Mask := ⟨false, false⟩
def Mask.fresh : Mask := ⟨true, false⟩
def Mask.written : Mask := ⟨false, true⟩

def join (a b : Mask) : Mask :=
  ⟨a.freshBit || b.freshBit, a.writtenBit || b.writtenBit⟩

def admits (m : Mask) (written : Bool) : Prop :=
  (if written then m.writtenBit else m.freshBit) = true

theorem join_exact (a b : Mask) (w : Bool) :
    admits (join a b) w ↔ admits a w ∨ admits b w := by
  have either (x y : Bool) : (x || y) = true ↔ x = true ∨ y = true := by
    cases x <;> cases y <;> decide
  cases w
  · exact either a.freshBit b.freshBit
  · exact either a.writtenBit b.writtenBit

inductive Code where
  | skip
  | read
  | write
  | exit
  | seq (first second : Code)
  | branch (yes no : Code)
  | loop (body : Code)
  | attempt (handler : Code)

/- The flag is true inside a loop entered after the declaration. A fresh
   declaration in the body begins its own analysis with the flag clear. -/
inductive Check : Bool → Code → Mask → Mask → Prop where
  | skip : Check f .skip i i
  | read : Check f .read .written .written
  | write : Check false .write .fresh .written
  | exit : Check f .exit i .closed
  | seq : Check f a i m → m ≠ .closed → Check f b m o → Check f (.seq a b) i o
  | branch : Check f a i x → Check f b i y → Check f (.branch a b) i (join x y)
  | loop : Check true body i x → Check f (.loop body) i i
  | attempt : Check f handler i .closed → Check f (.attempt handler) i i

inductive Result where
  | next (written : Bool)
  | exit
  | fault

/- The dynamic rules have no masks or loop restrictions. A read before
   initialization or a repeated write produces an observable fault. -/
inductive Run : Code → Bool → Result → Prop where
  | skip : Run .skip w (.next w)
  | read : Run .read true (.next true)
  | missing : Run .read false .fault
  | write : Run .write false (.next true)
  | repeated : Run .write true .fault
  | exit : Run .exit w .exit
  | seq : Run a w (.next v) → Run b v r → Run (.seq a b) w r
  | early : Run a w r → (∀ v, r ≠ .next v) → Run (.seq a b) w r
  | yes : Run a w r → Run (.branch a b) w r
  | no : Run b w r → Run (.branch a b) w r
  | zero : Run (.loop body) w (.next w)
  | more : Run body w (.next v) → Run (.loop body) v r → Run (.loop body) w r
  | leave : Run body w r → (∀ v, r ≠ .next v) → Run (.loop body) w r
  | success : Run (.attempt handler) w (.next w)
  | error : Run handler w r → Run (.attempt handler) w r

def Safe (m : Mask) : Result → Prop
  | .next v => admits m v
  | .exit => True
  | .fault => False

private theorem widen (safe : Safe i r) (sub : ∀ v, admits i v → admits o v) :
    Safe o r := by
  cases r with
  | next v => exact sub v safe
  | exit | fault => exact safe

private theorem stopped_safe (safe : Safe i r) (stopped : ∀ v, r ≠ .next v) :
    Safe o r := by
  cases r with
  | next v => exact False.elim (stopped v rfl)
  | exit | fault => exact safe

private theorem closed (h : admits .closed v) : False := by
  cases v <;> contradiction

theorem loop_invariant (path : Run code w r) (checked : Check true code i o)
    (next : r = .next v) : v = w := by
  induction path generalizing i o v with
  | skip | read | zero | success => cases next; rfl
  | missing | repeated | exit => cases next
  | write => cases checked
  | seq _ _ a b =>
    cases checked with
    | seq first _ second => exact (b second next).trans (a first rfl)
  | early _ stopped _ | leave _ stopped _ => exact False.elim (stopped _ next)
  | yes _ a => cases checked with | branch first _ => exact a first next
  | no _ b => cases checked with | branch _ second => exact b second next
  | more _ _ body rest =>
    cases checked with
    | loop h => exact (rest (.loop h) next).trans (body h rfl)
  | error _ handler => cases checked with | attempt h => exact handler h next

theorem sound (path : Run code w r) (checked : Check f code i o) (entry : admits i w) :
    Safe o r := by
  induction path generalizing f i o with
  | skip | zero | success => cases checked; exact entry
  | read | write => cases checked; rfl
  | missing | repeated => cases checked; contradiction
  | exit => trivial
  | seq _ _ a b =>
    cases checked with
    | seq first _ second => exact b second (a first entry)
  | early _ stopped a =>
    cases checked with
    | seq first _ _ => exact stopped_safe (a first entry) stopped
  | yes _ a =>
    cases checked with
    | branch first _ => exact widen (a first entry) fun v h => (join_exact _ _ v).mpr (.inl h)
  | no _ b =>
    cases checked with
    | branch _ second => exact widen (b second entry) fun v h => (join_exact _ _ v).mpr (.inr h)
  | more path _ _ rest =>
    cases checked with
    | loop h => exact rest (f := f) (.loop h) ((loop_invariant path h rfl).symm ▸ entry)
  | leave _ stopped body =>
    cases checked with
    | loop h => exact stopped_safe (body h entry) stopped
  | error _ handler =>
    cases checked with
    | attempt h => exact widen (handler h entry) fun _ a => False.elim (closed a)

theorem no_fault (checked : Check false code .fresh o) : ¬ Run code false .fault :=
  fun path => sound path checked rfl

theorem handler_exits (checked : Check f (.attempt handler) i o) (entry : admits i w) :
    ¬ Run handler w (.next v) := by
  cases checked with
  | attempt h => exact fun path => closed (v := v) (sound path h entry)

/- Each bit at the end of a checked statement has a witness. In particular,
   a mixed mask after a fresh declaration requires both kinds of path. -/
theorem reachable (checked : Check f code i o) (out : admits o v) :
    ∃ w, admits i w ∧ Run code w (.next v) := by
  induction checked generalizing v with
  | skip => exact ⟨v, out, .skip⟩
  | read => cases v <;> first | contradiction | exact ⟨true, rfl, .read⟩
  | write => cases v <;> first | contradiction | exact ⟨false, rfl, .write⟩
  | exit => exact False.elim (closed out)
  | seq _ _ _ first second =>
    obtain ⟨m, mid, next⟩ := second out
    obtain ⟨w, entry, prev⟩ := first mid
    exact ⟨w, entry, .seq prev next⟩
  | branch _ _ yes no =>
    cases (join_exact _ _ v).mp out with
    | inl left =>
      obtain ⟨w, entry, path⟩ := yes left
      exact ⟨w, entry, .yes path⟩
    | inr right =>
      obtain ⟨w, entry, path⟩ := no right
      exact ⟨w, entry, .no path⟩
  | loop => exact ⟨v, out, .zero⟩
  | attempt => exact ⟨v, out, .success⟩

/- Project the right side of an update to any checked code. It may
   branch, call a handler or stop. No continuing path makes an
   initialized let fresh again. -/
theorem fresh_source (checked : Check f code i o) (out : admits o false) :
    admits i false := by
  induction checked with
  | skip | loop | attempt => exact out
  | read | write | exit => contradiction
  | seq _ _ _ first second => exact first (second out)
  | branch _ _ yes no =>
    cases (join_exact _ _ false).mp out with
    | inl h => exact yes h
    | inr h => exact no h

theorem no_immutable_update (rhs : Code) :
    ¬ Check f (.seq .read (.seq rhs .write)) i o := by
  intro checked
  cases checked with
  | seq read _ tail =>
    cases read
    cases tail with
    | seq body _ store =>
      cases store
      have h := fresh_source body rfl
      contradiction

#print axioms fresh_source
#print axioms no_immutable_update
#print axioms join_exact
#print axioms loop_invariant
#print axioms reachable
#print axioms sound
#print axioms no_fault
#print axioms handler_exits

end TaskAssignment
