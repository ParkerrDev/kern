import Std

namespace Kern.Todo.Canvas

/- The title loop copies only nonzero bytes. A positive number follows the
   five-character prefix. The decimal loop first finds its highest place. -/
def place (n : Nat) : Nat → Nat → Nat
  | 0, p => p
  | k+1, p => if p ≤ n / 10 then place n k (10*p) else p

private theorem findPlace (n fuel i : Nat) (low : 10^i ≤ n) (high : n < 10^(i+fuel+1)) :
    ∃ k, i ≤ k ∧ k ≤ i+fuel ∧ place n fuel (10^i) = 10^k ∧ 10^k ≤ n ∧ n < 10^(k+1) := by
  induction fuel generalizing i with
  | zero => exact ⟨i, Nat.le_refl _, Nat.le_refl _, rfl, low, high⟩
  | succ fuel ih =>
    rw [place]
    split
    next h =>
      have more : 10^(i+1) ≤ n := by rw [Nat.pow_succ]; omega
      have upper : n < 10^(i+1+fuel+1) := by rw [show i+1+fuel+1 = i+(fuel+1)+1 by omega]; exact high
      obtain ⟨k, a, b, c, d, e⟩ := ih (i+1) more upper
      rw [Nat.pow_succ, Nat.mul_comm (10^i)] at c
      exact ⟨k, by omega, by omega, c, d, e⟩
    next h => exact ⟨i, Nat.le_refl _, by omega, rfl, low, by rw [Nat.pow_succ]; omega⟩

theorem place_bound (n : Nat) (positive : 0 < n) (fits : n < 2^32) :
    ∃ k, k ≤ 9 ∧ place n 10 1 = 10^k ∧ 10^k ≤ n ∧ n < 10^(k+1) := by
  obtain ⟨k, _, _, p, a, b⟩ := findPlace n 10 0 (by simpa) (by omega)
  by_cases h : k ≤ 9
  · exact ⟨k, h, p, a, b⟩
  · have := Nat.pow_le_pow_right (by decide : 0 < 10) (show 10 ≤ k by omega)
    omega

/- Starting at 10^k, each iteration writes the current quotient modulo
   ten, then drops one place. Reconstruct the integer in output order. -/
def digits (n : Nat) : Nat → Nat → List Nat
  | 0, _ => []
  | fuel+1, p =>
    if p = 0 then [] else (48 + (n/p)%10) :: digits n fuel (p/10)

def parse (s : Nat) : List Nat → Nat
  | [] => s
  | c::cs => parse (10*s + (c-48)) cs

theorem decimal (k n : Nat) :
    let out := digits n (k+1) (10^k)
    out.length = k+1 ∧ (∀ c ∈ out, 48 ≤ c ∧ c ≤ 57) ∧ parse (n/10^(k+1)) out = n := by
  induction k with
  | zero =>
    dsimp only
    rw [Nat.pow_zero, digits, ite_eq_right (by decide), digits, Nat.div_one, List.length_singleton]
    refine ⟨rfl, ?_, ?_⟩
    · intro x mem
      rw [List.mem_singleton] at mem
      omega
    · change 10*(n/10) + ((48+n%10)-48) = n
      omega
  | succ k ih =>
    have drop : 10^(k+1)/10 = 10^k := by rw [Nat.pow_succ, Nat.mul_div_cancel _ (by decide)]
    have next : 10*(n/10^(k+1+1)) + ((n/10^(k+1))%10) = n/10^(k+1) := by
      rw [Nat.pow_succ 10 (k+1), ← Nat.div_div_eq_div_mul]
      omega
    dsimp only at ih ⊢
    rw [digits, ite_eq_right (Nat.ne_of_gt (Nat.pow_pos (by decide))), drop, List.length_cons, ih.1]
    refine ⟨rfl, ?_, ?_⟩
    · intro c mem
      rcases List.mem_cons.mp mem with eq | rest
      · omega
      · exact ih.2.1 _ rest
    · change parse (10*(n/10^(k+1+1)) + (48+(n/10^(k+1))%10-48)) _ = n
      rw [Nat.add_sub_cancel_left, next]
      exact ih.2.2

theorem suffix (n : Nat) (positive : 0 < n) (fits : n < 2^32) :
    ∃ k, k < 10 ∧
      let out := digits n (k+1) (place n 10 1)
      out.length ≤ 10 ∧ (∀ c ∈ out, 48 ≤ c ∧ c ≤ 57) ∧ parse 0 out = n := by
  obtain ⟨k, small, p, _, big⟩ := place_bound n positive fits
  have facts := decimal k n
  dsimp only at facts
  rw [Nat.div_eq_of_lt big] at facts
  refine ⟨k, by omega, ?_⟩
  dsimp only
  rw [p]
  exact ⟨by rw [facts.1]; omega, facts.2⟩

theorem text_bounds (i title suffix : Nat) (index : i < 128) (plain : title ≤ 15)
    (number : suffix > 0 → title = 5) (limit : suffix ≤ 10) :
    title+suffix ≤ 15 ∧ 32+60*i+title+suffix ≤ 32+60*i+31 ∧ 32+60*i+31 < 7684 := by
  by_cases h : suffix > 0
  · have := number h; omega
  · omega

/- Truncating the signed color difference toward zero moves from the
   background towards the source, inclusive at both endpoints. -/
def mix (bg c a : Nat) : Nat :=
  if bg ≤ c then bg + (c-bg)*a/10000 else bg - (bg-c)*a/10000

theorem lane (bg c a : Nat) (b : bg ≤ 255) (s : c ≤ 255) (alpha : a ≤ 10000) :
    mix bg c a ≤ 255 ∧ mix bg c 0 = bg ∧ mix bg c 10000 = c := by
  have := Nat.mul_le_mul_left (c-bg) alpha
  have := Nat.mul_le_mul_left (bg-c) alpha
  unfold mix
  split <;> omega

theorem pack (b g r : Nat) (hb : b ≤ 255) (hg : g ≤ 255) (hr : r ≤ 255) :
    b+256*g+65536*r < 2^24 := by omega

/- Each live row contributes four commands plus at most one focus
   decoration. Slot pairs are disjoint. A footer focus excludes both. -/
def extras (focus : Int) (i : Nat) : Nat → Nat
  | 0 => 0
  | k+1 => (if focus = 2*i then 2 else if focus = 2*i+1 then 1 else 0) + extras focus (i+1) k

theorem outside (focus : Int) (i k : Nat) (miss : focus < 2*i ∨ 2*(i+k : Nat) ≤ focus) :
    extras focus i k = 0 := by
  induction k generalizing i with
  | zero => rfl
  | succ k ih =>
    rw [extras, ite_eq_right (by omega), ite_eq_right (by omega), ih (i+1) (by omega)]

theorem unique_focus (focus : Int) (i k : Nat) : extras focus i k ≤ 2 := by
  induction k generalizing i with
  | zero => simp [extras]
  | succ k ih =>
    rw [extras]
    split
    · rw [outside focus (i+1) k (by omega)]
      decide
    · split
      · rw [outside focus (i+1) k (by omega)]
        decide
      · simpa using ih (i+1)

theorem visible (offset i bar : Nat) (start : offset/40 ≤ i) (footer : bar ≤ 201)
    (within : 40+40*i+12 < offset+bar) :
    i < offset/40+5 ∧ offset < 40+40*i ∧ 40+40*i ≤ offset+188 := by omega

theorem list_bound (focus : Int) (first live exits n : Nat) (shown : live ≤ 5)
    (remaining : first+live ≤ n) (fading : exits ≤ 16) :
    let records := 2+4*exits+4*live+extras focus first live
    2 ≤ records ∧ records ≤ 88 ∧ (2*n ≤ focus → records ≤ 86) := by
  have := unique_focus focus first live
  dsimp only
  refine ⟨by omega, by omega, ?_⟩
  intro h
  rw [outside focus first live (by omega)]
  omega

theorem frame_bound (records bar footer : Nat) (low : 2 ≤ records) (high : records ≤ 88)
    (progress : bar ≤ 1) (line : footer ≤ 1) (exclusive : footer = 1 → records ≤ 86) :
    let total := 4+records+bar+footer
    6 ≤ total ∧ total ≤ 93 ∧ 4+60*total ≤ 5584 ∧ 4+60*total ≤ 7684 := by
  dsimp only
  by_cases h : footer = 1
  · have := exclusive h; omega
  · omega

end Kern.Todo.Canvas
#print axioms Kern.Todo.Canvas.place_bound
#print axioms Kern.Todo.Canvas.decimal
#print axioms Kern.Todo.Canvas.suffix
#print axioms Kern.Todo.Canvas.text_bounds
#print axioms Kern.Todo.Canvas.lane
#print axioms Kern.Todo.Canvas.pack
#print axioms Kern.Todo.Canvas.outside
#print axioms Kern.Todo.Canvas.unique_focus
#print axioms Kern.Todo.Canvas.visible
#print axioms Kern.Todo.Canvas.list_bound
#print axioms Kern.Todo.Canvas.frame_bound
