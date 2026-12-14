import Init

/- A specification holds on the entire input type. A real compiler input
   instantiates α with a tuple of the entry's unrestricted signed words. -/
namespace Specification

def fits (v : Int) : Prop := -9223372036854775808 ≤ v ∧ v ≤ 9223372036854775807

variable {α : Type} {main : α → Int} {relation : α → Int → Prop}

structure Checked (main : α → Int) (relation : α → Int → Prop) : Prop where
  range : ∀ x, fits (main x)
  allowed : ∀ x y, fits y → y = main x → relation x y
  forced : ∀ x y, fits y → relation x y → y = main x

theorem graph :
    Checked main relation ↔ ∀ x y, (fits y ∧ relation x y) ↔ y = main x := by
  constructor
  · intro h x y
    constructor
    · intro p
      exact h.forced x y p.1 p.2
    · intro e
      subst y
      exact ⟨h.range x, h.allowed x _ (h.range x) rfl⟩
  · intro h
    exact ⟨fun x => ((h x _).mpr rfl).1, fun x y _ e => ((h x y).mpr e).2,
      fun x y b r => (h x y).mp ⟨b, r⟩⟩

theorem total_unique (h : Checked main relation) (x : α) :
    ∃ y, (fits y ∧ relation x y) ∧ ∀ z, fits z → relation x z → z = y := by
  exact ⟨main x, (graph.mp h x _).mpr rfl, h.forced x⟩

theorem portable (left right : α → Int) (hl : Checked left relation)
    (hr : Checked right relation) (x : α) : left x = right x := by
  exact (graph.mp hr x _).mp ((graph.mp hl x _).mpr rfl)

theorem ambiguous {x : α} {v w : Int} (bv : fits v) (bw : fits w)
    (rv : relation x v) (rw : relation x w) (diff : v ≠ w) :
    ¬ Checked main relation := by
  intro h
  exact diff ((h.forced x v bv rv).trans (h.forced x w bw rw).symm)

end Specification
