import Init

namespace Seven

def mid (a b c : Int) := max (min a b) (min (max a b) c)

def middle (a b c d e f g : Int) :=
  let x := max (min (min a b) c) (min (min d e) f)
  let y := min (max (max a b) c) (max (max d e) f)
  let u := mid a b c
  let v := mid d e f
  mid g (max (min x y) (min u v)) (min (max x y) (max u v))

-- Thresholding maps min to AND and max to OR. Check all 128 Boolean
-- inputs once, then lift the result to every integer threshold.
def vote (a b c : Bool) := (a && b) || ((a || b) && c)

def select (a b c d e f g : Bool) :=
  let x := (a && b && c) || (d && e && f)
  let y := (a || b || c) && (d || e || f)
  let u := vote a b c
  let v := vote d e f
  vote g ((x && y) || (u && v)) ((x || y) && (u || v))

theorem majority : ∀ a b c d e f g : Bool,
    select a b c d e f g = decide (4 ≤ ([a,b,c,d,e,f,g].filter id).length) := by
  decide

def cut (t a : Int) := decide (t ≤ a)

theorem lower (t a b : Int) :
    cut t (min a b) = (cut t a && cut t b) := by
  simp [cut, Int.le_min]

theorem upper (t a b : Int) :
    cut t (max a b) = (cut t a || cut t b) := by
  apply Bool.eq_iff_iff.mpr
  simp only [cut, Bool.or_eq_true, decide_eq_true_eq]
  omega

theorem exactMajority (t a b c d e f g : Int) :
    t ≤ middle a b c d e f g ↔
    4 ≤ ([a,b,c,d,e,f,g].filter (fun n => decide (t ≤ n))).length := by
  have h := majority (decide (t ≤ a)) (decide (t ≤ b)) (decide (t ≤ c))
    (decide (t ≤ d)) (decide (t ≤ e)) (decide (t ≤ f)) (decide (t ≤ g))
  rw [← decide_eq_true_eq (p := t ≤ middle a b c d e f g)]
  change cut t (middle a b c d e f g) = true ↔ _
  simp only [middle, mid, lower, upper]
  unfold cut
  simp only [select, vote] at h
  rw [h, decide_eq_true_eq]
  change 4 ≤ (([a,b,c,d,e,f,g].map (cut t)).filter id).length ↔ _
  rw [List.filter_map, List.length_map]
  rfl

end Seven
