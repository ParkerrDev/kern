import Init

/- Fix any pixel. A frame either covers this pixel or leaves it alone.
   The paint operation can be any function of its previous value. -/
namespace Apng

inductive Disposal where
  | keep
  | background
  | previous

structure Frame (α : Type) where
  covers : Bool
  paint : α → α
  disposal : Disposal

structure Full (α : Type) where
  current : α
  snapshot : α

structure Patch (α : Type) where
  current : α
  saved : Option α

variable {α : Type} (clear : α)

def display (f : Frame α) (value : α) : α :=
  if f.covers then f.paint value else value

/- Model the pinned decoder saving the displayed image before clearing. -/
def fullStep (s : Full α) (f : Frame α) : Full α :=
  let value := display f s.current
  match f.disposal with
  | .keep => ⟨value, value⟩
  | .background => ⟨if f.covers then clear else value, value⟩
  | .previous => ⟨if f.covers then s.snapshot else value, s.snapshot⟩

/- Save only the last background rectangle. On Previous the intersection
   needs restoring. Pixels outside it keep their incoming value. -/
def patchStep (p : Patch α) (f : Frame α) : Patch α :=
  match f.disposal with
  | .keep => ⟨display f p.current, none⟩
  | .background =>
    if f.covers then ⟨clear, some (f.paint p.current)⟩ else ⟨p.current, none⟩
  | .previous =>
    ⟨if f.covers then p.saved.getD p.current else p.current, p.saved⟩

def represents (s : Full α) (p : Patch α) : Prop :=
  s.current = p.current ∧ s.snapshot = p.saved.getD p.current

theorem step (s : Full α) (p : Patch α) (f : Frame α) (h : represents s p) :
    represents (fullStep clear s f) (patchStep clear p f) := by
  obtain ⟨v, snap⟩ := h
  rcases f with ⟨covered, paint, disposal⟩
  cases covered <;> cases disposal <;>
    cases saved : p.saved <;>
    simp [represents, fullStep, patchStep, display, v, snap, saved]

theorem sequence (frames : List (Frame α)) (s : Full α) (p : Patch α)
    (h : represents s p) :
    represents (frames.foldl (fullStep clear) s) (frames.foldl (patchStep clear) p) := by
  induction frames generalizing s p with
  | nil => exact h
  | cons f tail ih => exact ih _ _ (step clear s p f h)

theorem selected (earlier : List (Frame α)) (f : Frame α) :
    display f (earlier.foldl (fullStep clear) ⟨clear, clear⟩).current =
    display f (earlier.foldl (patchStep clear) ⟨clear, none⟩).current := by
  exact congrArg (display f) (sequence clear earlier ⟨clear, clear⟩ ⟨clear, none⟩ ⟨rfl, rfl⟩).1

theorem intersection (i x w a b : Nat) :
    (max x a ≤ i ∧ i < min (x + w) (a + b)) ↔
    ((x ≤ i ∧ i < x + w) ∧ (a ≤ i ∧ i < a + b)) := by
  omega

end Apng

#print axioms Apng.step
#print axioms Apng.sequence
#print axioms Apng.selected
#print axioms Apng.intersection
