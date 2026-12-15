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

end UnicodeSearch
