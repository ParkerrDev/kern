import SearchBridge

namespace UnicodeSearch

open SearchBridge

/-- One output key per decoded scalar. Any key in the pattern can be
    the anchor. Its spelling must be in the inverse class, and the
    surrounding keys must match on both sides at that very position. -/
theorem anchor_iff (fold : Nat → Nat) (pre post data : Codes) (key : Nat)
    (spellings : Codes) (exactClass : ∀ x, x ∈ spellings ↔ fold x = key) :
    (pre ++ key :: post) <:+: data.map fold ↔
      ∃ left c right, data = left ++ c :: right ∧ c ∈ spellings ∧
        pre <:+ left.map fold ∧ post <+: right.map fold := by
  constructor
  · rintro ⟨a, b, h⟩
    have split : data.map fold = (a ++ pre) ++ key :: (post ++ b) := by
      rw [← h]
      simp [List.append_assoc]
    obtain ⟨left, rest, eq, hl, hr⟩ := List.map_eq_append_iff.mp split
    obtain ⟨c, right, tail, hc, he⟩ := List.map_eq_cons_iff.mp hr
    exact ⟨left, c, right, by rw [eq, tail], (exactClass c).mpr hc,
      ⟨a, hl.symm⟩, ⟨b, he.symm⟩⟩
  · rintro ⟨left, c, right, rfl, hc, ⟨a, hl⟩, ⟨b, hr⟩⟩
    exact ⟨a, b, by simp [← hl, ← hr, (exactClass c).mp hc, List.append_assoc]⟩

/-- If a suffix matches, its next scalar starts with an accepted byte.
    The table may overestimate this set. Full comparison is still required. -/
theorem next_lead (fold lead : Nat → Nat) (accepted : Nat → Prop)
    (key : Nat) (tail rest : Codes)
    (complete : ∀ x, fold x = key → accepted (lead x))
    (found : (key :: tail) <+: rest.map fold) :
    ∃ c cs, rest = c :: cs ∧ accepted (lead c) := by
  obtain ⟨suffix, eq⟩ := found
  have h : rest.map fold = key :: (tail ++ suffix) := eq.symm
  obtain ⟨c, cs, r, hc, _⟩ := List.map_eq_cons_iff.mp h
  exact ⟨c, cs, r, complete c hc⟩

/-- Every spelling of an intervening single-byte class has width one.
    The next lead can be checked at the resulting byte offset. -/
theorem guard_offset (encode : Nat → Codes) (pre tail : Codes) (x : Nat)
    (fixed : ∀ y ∈ pre, (encode y).length = 1) :
    ((pre ++ x :: tail).flatMap encode).drop pre.length = (x :: tail).flatMap encode := by
  have len : (pre.flatMap encode).length = pre.length := by
    induction pre with
    | nil => rfl
    | cons a as ih =>
      have h := fixed a (by simp)
      have t := ih (fun y mem => fixed y (List.mem_cons_of_mem _ mem))
      simp [h, t, Nat.add_comm]
  rw [List.flatMap_append, ← len, List.drop_left]

/-- Preparing the entire failure table before scanning folded input
    agrees with substring membership on the resulting scalar keys. -/
theorem folded_iff (fold : Nat → Nat) (pattern data : Codes) (s : Cache)
    (warm : Warm (pattern.map fold) s) :
    (contains (pattern.map fold) (data.map fold)
      (prepare (pattern.map fold) s (pattern.map fold).length)).2 = true ↔
      pattern.map fold <:+: data.map fold := by
  have ok := (prepare_ok _ _ _ warm (Nat.le_refl _)).1
  rw [(contains_ok _ _ _ ok).2, ← infix_scan]

/-- When no spelling occurs, the first-key filter can advance over
    the full block at state zero. This also preserves failure links. -/
theorem skip_class (fold : Nat → Nat) (key : Nat) (tail block rest : Codes) (s : Cache)
    (miss : ∀ x ∈ block, fold x ≠ key) :
    walk (key :: tail) ((block ++ rest).map fold) s 0 =
      walk (key :: tail) (rest.map fold) s 0 := by
  rw [List.map_append]
  apply skip_run
  intro h
  obtain ⟨x, mem, eq⟩ := List.mem_map.mp h
  exact miss x mem eq

/-- Proper prefixes of patterns up to 16 MiB fit the low 24 bits. -/
theorem unpack (key link width : Nat) (proper : link < width)
    (fits : width ≤ 16777216) :
    (key * 16777216 + link) / 16777216 = key ∧
    (key * 16777216 + link) % 16777216 = link := by
  have small := Nat.lt_of_lt_of_le proper fits
  rw [Nat.mul_comm key, Nat.mul_add_div (by decide), Nat.mul_add_mod,
      Nat.div_eq_of_lt small, Nat.mod_eq_of_lt small, Nat.add_zero]
  exact ⟨rfl, rfl⟩

/-- Expanding a column writes the canonical byte into every prefix,
    then duplicates those prefixes for the optional second spelling. -/
def extend (prefixes : List Codes) (key : Nat) (other : Option Nat) : List Codes :=
  let step := fun b => prefixes.map (fun xs => xs ++ [b])
  match other with
  | none => step key
  | some b => step key ++ step b

theorem extend_iff (prefixes : List Codes) (key : Nat) (other : Option Nat) (out : Codes) :
    out ∈ extend prefixes key other ↔
    ∃ xs ∈ prefixes, ∃ b, (b = key ∨ other = some b) ∧ xs ++ [b] = out := by
  cases other with
  | none => simp [extend]
  | some alt =>
    simp only [extend, List.mem_append, List.mem_map, Option.some.injEq]
    constructor
    · rintro (⟨xs, mem, eq⟩ | ⟨xs, mem, eq⟩)
      · exact ⟨xs, mem, key, Or.inl rfl, eq⟩
      · exact ⟨xs, mem, alt, Or.inr rfl, eq⟩
    · rintro ⟨xs, mem, b, hb, eq⟩
      rcases hb with rfl | rfl
      · exact Or.inl ⟨xs, mem, eq⟩
      · exact Or.inr ⟨xs, mem, eq⟩

theorem extend_bound (prefixes : List Codes) (key : Nat) (other : Option Nat) :
    (extend prefixes key other).length ≤ prefixes.length * 2 := by
  cases other <;> simp [extend, Nat.mul_two]

/-- A true match contains every required triple, with all three raw
    bytes represented by their corresponding inverse classes. -/
theorem triple_hit (fold : Nat → Nat) (pre post data : Codes) (a b c : Nat)
    (hit : (pre ++ a :: b :: c :: post) <:+: data.map fold) :
    ∃ x y z, [x,y,z] <:+: data ∧ fold x = a ∧ fold y = b ∧ fold z = c := by
  obtain ⟨l,r,h⟩ := hit
  have eq : data.map fold = (l ++ pre) ++ a :: b :: c :: (post ++ r) := by
    rw [← h]
    simp [List.append_assoc]
  obtain ⟨left, rest, split, _, hr⟩ := List.map_eq_append_iff.mp eq
  obtain ⟨x, xs, hx, ha, hxs⟩ := List.map_eq_cons_iff.mp hr
  obtain ⟨y, ys, hy, hb, hys⟩ := List.map_eq_cons_iff.mp hxs
  obtain ⟨z, zs, hz, hc, _⟩ := List.map_eq_cons_iff.mp hys
  exact ⟨x, y, z, ⟨left, zs, by simp [split, hx, hy, hz]⟩, ha, hb, hc⟩

/-- Paying for the next verification preserves the block budget.
    The counter is shared across rows, including unsuccessful attempts. -/
theorem debit (attempts width left limit : Nat)
    (total : attempts * width + left = limit) (fits : width ≤ left) :
    (attempts + 1) * width + (left - width) = limit := by
  rw [Nat.add_mul, Nat.one_mul, Nat.add_assoc, Nat.add_sub_of_le fits, total]

end UnicodeSearch
