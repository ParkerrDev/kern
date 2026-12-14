import Init

/- Lights uses one fixed point update per idle event. Normalize the
   off target to zero. Reflection handles the on target at 160000.
   The units of position are ten-thousandths of a point. -/
namespace Lights

structure State where
  x : Int
  v : Int
deriving DecidableEq, Repr

def valid (s : State) : Prop :=
  0 ≤ s.x ∧ s.x ≤ 160000 ∧ -2000000 ≤ s.v ∧ s.v ≤ 2000000 ∧
  -640 ≤ 201*s.x + 8*s.v ∧ 201*s.x + 8*s.v ≤ 32160640

def px (x v : Int) : Int :=
  (933315589590*x + 10963062814*v).tdiv 1000000000000

def vel (x v : Int) : Int :=
  (382251948050*v - 6924869951690*x).tdiv 1000000000000

def off (s : State) : State := ⟨px s.x s.v, vel s.x s.v⟩

def flip (s : State) : State := ⟨160000-s.x, -s.v⟩

def tick (on : Bool) (s : State) : State :=
  let t := if on then 160000 else 0
  ⟨t + px (s.x-t) s.v, vel (s.x-t) s.v⟩

def run (on : Bool) : Nat → State → State
  | 0, s => s
  | n+1, s => run on n (tick on s)

theorem reflection (s : State) : tick true s = flip (off (flip s)) := by
  have p : 933315589590*(160000-s.x) + 10963062814*(-s.v) =
      -(933315589590*(s.x-160000) + 10963062814*s.v) := by omega
  have v : 382251948050*(-s.v) - 6924869951690*(160000-s.x) =
      -(382251948050*s.v - 6924869951690*(s.x-160000)) := by omega
  simp [tick, flip, off, px, vel, p, v, Int.neg_tdiv, Int.sub_neg]

theorem flip_valid (s : State) (h : valid s) : valid (flip s) := by
  simp [valid, flip] at *
  omega

theorem twice (s : State) : flip (flip s) = s := by
  simp [flip, show 160000 - (160000 - s.x) = s.x by omega]

theorem tick_off (s : State) : tick false s = off s := by
  simp [tick, off]

theorem rounding (a : Int) :
    -999999999999 ≤ 1000000000000 * a.tdiv 1000000000000 - a ∧
    1000000000000 * a.tdiv 1000000000000 - a ≤ 999999999999 := by
  have hi := Int.tdiv_mul_le a (b := 1000000000000) (by decide)
  have lo := Int.tdiv_mul_le (-a) (b := 1000000000000) (by decide)
  rw [Int.neg_tdiv] at lo
  simp only [show (1000000000000 : Int).natAbs - 1 = 999999999999 by decide] at *
  split at hi <;> split at lo <;> omega

theorem stays (s : State) (h : valid s) : valid (off s) := by
  have hr := rounding (933315589590*s.x + 10963062814*s.v)
  have hv := rounding (382251948050*s.v - 6924869951690*s.x)
  have hx : 0 ≤ px s.x s.v := by
    have a : (-999999999999 : Int).tdiv 1000000000000 = 0 := by decide
    rw [← a]
    apply Int.tdiv_le_tdiv (by decide)
    unfold valid at h
    omega
  simp only [off, valid, px, vel] at *
  omega

/- u = 25*x + v keeps the two components correlated. For x ≥ 0 the
   unrounded update has x' = 0.659239019240*x + 0.010963062814*u
   and u' = 0.656328518400*u - 0.000193171940*x. -/
def bound : Nat → Int × Int
  | 0 => (160000, 4020080)
  | n+1 =>
    let (x,u) := bound n
    ((659239019240*x + 10963062814*u) / 1000000000000,
     (656328518400*u + 999999999999) / 1000000000000)

def within (s : State) (b : Int × Int) : Prop :=
  s.x ≤ b.1 ∧ 25*s.x + s.v ≤ b.2

theorem nonnegative (n : Nat) : 0 ≤ (bound n).1 ∧ 0 ≤ (bound n).2 := by
  induction n with
  | zero => decide
  | succ n ih =>
    simp only [bound]
    omega

theorem tighten (s : State) (n : Nat) (h : valid s) (b : within s (bound n)) :
    within (off s) (bound (n+1)) := by
  have hv := rounding (382251948050*s.v - 6924869951690*s.x)
  have hn := stays s h
  have hb := nonnegative n
  have hp := Int.tdiv_mul_le (933315589590*s.x + 10963062814*s.v)
    (b := 1000000000000) (by decide)
  simp only [valid, within, bound, off, px, vel] at *
  split at hp
  · omega
  · have zero : (0 : Int).tdiv 1000000000000 = 0 := by decide
    have nonpos : (933315589590*s.x + 10963062814*s.v).tdiv 1000000000000 ≤ 0 := by
      exact Int.le_trans (Int.tdiv_le_tdiv (by decide) (show 933315589590*s.x +
        10963062814*s.v ≤ 0 by omega)) (Int.le_of_eq zero)
    have neg : (382251948050*s.v - 6924869951690*s.x).tdiv 1000000000000 ≤ 0 := by
      exact Int.le_trans (Int.tdiv_le_tdiv (by decide) (show 382251948050*s.v -
        6924869951690*s.x ≤ 0 by omega)) (Int.le_of_eq zero)
    omega

theorem trajectory (s : State) (h : valid s) (n : Nat) :
    valid (run false n s) ∧ within (run false n s) (bound n) := by
  induction n generalizing s with
  | zero =>
    simp only [run, bound, within, valid] at *
    omega
  | succ n ih =>
    have commute (k : Nat) (u : State) :
        run false (k+1) u = off (run false k u) := by
      induction k generalizing u with
      | zero => simp [run, tick_off]
      | succ k e => exact e (tick false u)
    rw [commute]
    exact ⟨stays _ (ih s h).1, tighten _ n (ih s h).1 (ih s h).2⟩

theorem bounds27 : bound 27 = (23,48) := by decide +kernel

/- Bound the last ten frames by rectangles. Both position coefficients
   are positive. Velocity decreases with position and increases with
   velocity, so two different corners give its extrema. -/
def closes : Nat → Int → Int → Int → Int → Bool
  | 0, l, r, b, t => l == 0 && r == 0 && b == 0 && t == 0
  | n+1, l, r, b, t =>
    closes n (px l b) (px r t) (vel r b) (vel l t)

theorem enclosed (n : Nat) (s : State) (l r b t : Int)
    (ok : closes n l r b t = true)
    (box : l ≤ s.x ∧ s.x ≤ r ∧ b ≤ s.v ∧ s.v ≤ t) :
    run false n s = ⟨0,0⟩ := by
  induction n generalizing s l r b t with
  | zero =>
    cases s
    simp [closes, run] at *
    omega
  | succ n ih =>
    rw [run, tick_off]
    apply ih _ (px l b) (px r t) (vel r b) (vel l t) ok
    simp only [off, px, vel]
    refine ⟨?_, ?_, ?_, ?_⟩ <;> apply Int.tdiv_le_tdiv (by decide) <;> omega

/- At 27 frames only 24 integer positions remain possible. Split the
   speed interval at the three largest positions to limit overestimation. -/
def cut (x : Int) : Int := if x = 21 then 14 else if x = 22 then 45 else 36

def check (x : Int) : Bool :=
  if x < 21 then closes 10 x x (-82-25*x) (48-25*x) else
    closes 10 x x (-82-25*x) (cut x-25*x) &&
    closes 10 x x (cut x+1-25*x) (48-25*x)

set_option maxHeartbeats 2000000 in
theorem last_boxes : (List.range 24).all (fun i => check i) = true := by
  decide +kernel

theorem last_ten (s : State) (h : valid s) (b : within s (23,48)) :
    run false 10 s = ⟨0,0⟩ := by
  simp only [valid, within] at *
  have good := List.all_eq_true.mp last_boxes s.x.toNat (List.mem_range.mpr (by omega))
  change check (s.x.toNat : Int) = true at good
  rw [Int.toNat_of_nonneg h.1] at good
  unfold check at good
  split at good
  · exact enclosed _ s _ _ _ _ good (by omega)
  · have both := Bool.and_eq_true_iff.mp good
    by_cases lo : 25*s.x + s.v ≤ cut s.x
    · exact enclosed _ s _ _ _ _ both.1 (by omega)
    · exact enclosed _ s _ _ _ _ both.2 (by omega)

theorem off_settles (s : State) (h : valid s) : run false 37 s = ⟨0,0⟩ := by
  have bounds := trajectory s h 27
  rw [bounds27] at bounds
  exact last_ten _ bounds.1 bounds.2

theorem reflect_run (s : State) (n : Nat) :
    run true n s = flip (run false n (flip s)) := by
  induction n generalizing s with
  | zero => simp [run, twice]
  | succ n ih => rw [run, ih, reflection, twice, run, tick_off]

theorem settles (on : Bool) (s : State) (h : valid s) :
    run on 37 s = ⟨if on then 160000 else 0, 0⟩ := by
  cases on
  · exact off_settles s h
  · rw [reflect_run, off_settles _ (flip_valid s h)]
    decide

theorem tick_valid (on : Bool) (s : State) (h : valid s) : valid (tick on s) := by
  cases on
  · rw [tick_off]
    exact stays s h
  · rw [reflection]
    exact flip_valid _ (stays _ (flip_valid s h))

/- An idle event advances the spring. A non-idle event may change
   the target and leaves position and velocity alone. -/
def events : List (Option Bool) → Bool → State → Bool × State
  | [], on, s => (on,s)
  | none :: more, on, s => events more on (tick on s)
  | some target :: more, _, s => events more target s

theorem after_events (es : List (Option Bool)) (on : Bool) (s : State)
    (h : valid s) (extra : Nat) :
    let p := events es on s
    valid p.2 ∧ run p.1 (37+extra) p.2 = ⟨if p.1 then 160000 else 0, 0⟩ := by
  induction es generalizing on s with
  | nil =>
    refine ⟨h, ?_⟩
    change run on (37+extra) s = _
    induction extra generalizing s with
    | zero => exact settles on s h
    | succ k ih => exact ih (tick on s) (tick_valid on s h)
  | cons e es ih =>
    cases e with
    | none => exact ih on (tick on s) (tick_valid on s h)
    | some target => exact ih target s h

theorem sharp :
    valid ⟨160000,0⟩ ∧ run false 36 ⟨160000,0⟩ = ⟨0,-1⟩ ∧
    run true 36 ⟨0,0⟩ = ⟨160000,1⟩ := by
  unfold valid
  decide +kernel

end Lights

#print axioms Lights.after_events
#print axioms Lights.stays
#print axioms Lights.settles
#print axioms Lights.sharp
