import Init

namespace RegexSearch

abbrev Bytes := List UInt8
abbrev Language := Bytes → Prop

def cat (left right : Language) : Language :=
  fun xs => ∃ a b, xs = a ++ b ∧ left a ∧ right b

def occurs (p : Language) (row : Bytes) : Prop :=
  ∃ a b c, row = a ++ b ++ c ∧ p b

/-- A contiguous literal between two arbitrary fragments is necessary
    for a match. Empty fragments and repeated literals are allowed. -/
theorem required (left right : Language) (lit row : Bytes)
    (hit : occurs (cat left (cat (Eq lit) right)) row) :
    ∃ pre post, row = pre ++ lit ++ post := by
  obtain ⟨a, b, c, rfl, x, y, rfl, _, z, w, rfl, hz, _⟩ := hit
  subst z
  exact ⟨a ++ x, w ++ c, by simp only [List.append_assoc]⟩

/-- A filter may return extra candidates. Rechecking a candidate is
    essential when the literal alone does not imply a match. -/
theorem filter_rows (select candidate : Bytes → Bool)
    (needed : ∀ row, select row = true → candidate row = true) (rows : List Bytes) :
    (rows.filter candidate).filter select = rows.filter select := by
  induction rows with
  | nil => rfl
  | cons x xs ih =>
    cases h : select x with
    | false => cases hc : candidate x <;> simp [h, hc, ih]
    | true => simp [h, needed x h, ih]

/-- State includes the prior word and start bits. The byte alphabet
    includes the synthetic end marker. A cache miss recomputes a step. -/
abbrev Cache (S : Type) := S → Option UInt8 → Option S
variable {S : Type} (step : S → Option UInt8 → S)

def Sound (memo : Cache S) : Prop :=
  ∀ s c t, memo s c = some t → t = step s c

def lookup (memo : Cache S) (s : S) (c : Option UInt8) : S :=
  (memo s c).getD (step s c)

theorem lookup_ok (memo : Cache S) (valid : Sound step memo) (s : S) (c : Option UInt8) :
    lookup step memo s c = step s c := by
  unfold lookup
  cases h : memo s c with
  | none => rfl
  | some t => exact valid s c t h

def run (s : S) : Bytes → S
  | [] => step s none
  | x :: xs => run (step s (some x)) xs

/-- A time-indexed cache can stop admitting entries, evict entries or be
    empty at any step. A hit must have the correct full key and value. -/
def cached (memo : Nat → Cache S) (s : S) : Bytes → S
  | [] => lookup step (memo 0) s none
  | x :: xs => cached memo (lookup step (memo (xs.length+1)) s (some x)) xs

theorem cached_ok (memo : Nat → Cache S) (valid : ∀ n, Sound step (memo n)) (s : S) (row : Bytes) :
    cached step memo s row = run step s row := by
  induction row generalizing s with
  | nil => exact lookup_ok step _ (valid 0) s none
  | cons x xs ih =>
    rw [cached, lookup_ok step _ (valid _), ih, run]

end RegexSearch
