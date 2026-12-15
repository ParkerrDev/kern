import Init

namespace Incremental

/- Model the bytes after decoding the three u32 lengths and the packed
   (relative query end, polarity) pairs. Each balanced local scope restores
   the incoming solver state. Only the intervening global slices accumulate. -/
abbrev Words := List Nat
structure Block where
  globals : Words
  script : Words
  queries : Words
  deriving DecidableEq
abbrev Tape := List Block

def encode : Tape → Words
  | [] => []
  | b :: bs => b.globals.length :: b.script.length :: b.queries.length ::
      (b.globals ++ (b.script ++ (b.queries ++ encode bs)))

theorem cut {x y a b : Words} (size : x.length = y.length) (same : x ++ a = y ++ b) :
    x = y ∧ a = b := by
  have first := congrArg (List.take x.length) same
  have last := congrArg (List.drop x.length) same
  rw [List.take_left, size, List.take_left] at first
  rw [List.drop_left, size, List.drop_left] at last
  exact ⟨first, last⟩

theorem injective {a b : Tape} (same : encode a = encode b) : a = b := by
  induction a generalizing b with
  | nil => cases b <;> simp_all [encode]
  | cons x xs ih =>
    cases b with
    | nil => simp [encode] at same
    | cons y ys =>
      obtain ⟨g, s, q, data⟩ := (show x.globals.length = y.globals.length ∧
          x.script.length = y.script.length ∧ x.queries.length = y.queries.length ∧
          x.globals ++ (x.script ++ (x.queries ++ encode xs)) =
          y.globals ++ (y.script ++ (y.queries ++ encode ys)) from by
        simpa only [encode, List.cons.injEq] using same)
      obtain ⟨eg, d⟩ := cut g data
      obtain ⟨es, d⟩ := cut s d
      obtain ⟨eq, d⟩ := cut q d
      have tail := ih d
      cases x
      cases y
      simp_all

/- A job includes the entire active global context. The profile is a
   fixed-width prefix of that context. We never infer validity from a name. -/
abbrev Job := Words × Words × Words
def job (ctx : Words) (b : Block) : Job := (ctx ++ b.globals, b.script, b.queries)

def full (ctx : Words) : Tape → List Job
  | [] => []
  | b :: bs => job ctx b :: full (ctx ++ b.globals) bs

def pending (ctx : Words) (old cur : Tape) : List Job :=
  match old, cur with
  | _, [] => []
  | [], b :: bs => full ctx (b :: bs)
  | a :: as', b :: bs =>
    if a.globals ≠ b.globals then full ctx (b :: bs)
    else
      let rest := pending (ctx ++ b.globals) as' bs
      if a = b then rest else job ctx b :: rest

theorem coverage (ctx : Words) (old cur : Tape) (j : Job) (needed : j ∈ full ctx cur) :
    j ∈ full ctx old ∨ j ∈ pending ctx old cur := by
  induction cur generalizing ctx old with
  | nil => simp [full] at needed
  | cons b bs ih =>
    cases old with
    | nil => exact .inr (by simpa only [pending] using needed)
    | cons a rest =>
      by_cases g : a.globals = b.globals
      · simp only [pending, g, ne_eq, not_true_eq_false, ite_false]
        rcases List.mem_cons.mp needed with same | later
        · by_cases eq : a = b
          · subst a
            exact .inl (List.mem_cons.mpr (.inl same))
          · exact .inr (by simp [eq, same])
        · rcases ih (ctx ++ b.globals) rest later with prior | fresh
          · exact .inl (List.mem_cons.mpr (.inr (g.symm ▸ prior)))
          · exact .inr (by split <;> simp [fresh])
      · exact .inr (by simpa [pending, g] using needed)

def Valid (ok : Job → Prop) (jobs : List Job) := ∀ j ∈ jobs, ok j

theorem checked (ok : Job → Prop) (ctx : Words) (old cur : Tape)
    (earlier : Valid ok (full ctx old)) (fresh : Valid ok (pending ctx old cur)) :
    Valid ok (full ctx cur) := by
  intro j hj
  exact (coverage ctx old cur j hj).elim (earlier j) (fresh j)

theorem invalidation (ctx : Words) (old cur : Tape) (j : Job)
    (requested : j ∈ full ctx cur) (changed : j ∉ full ctx old) :
    j ∈ pending ctx old cur :=
  (coverage ctx old cur j requested).resolve_left changed

theorem unchanged (ctx : Words) (t : Tape) : pending ctx t t = [] := by
  induction t generalizing ctx with
  | nil => rfl
  | cons a rest ih => simp [pending, ih]

theorem global_change (ctx : Words) (a b : Block) (old cur : Tape)
    (changed : a.globals ≠ b.globals) :
    pending ctx (a :: old) (b :: cur) = full ctx (b :: cur) := by
  simp [pending, changed]

theorem one_bad_copy (ctx profile x y : Words) (old read : Tape)
    (lengths : ctx.length = profile.length)
    (intact : x = ctx ++ encode old ∨ y = ctx ++ encode old)
    (left : x = profile ++ encode read) (right : y = profile ++ encode read) :
    ctx = profile ∧ old = read := by
  have same := intact.elim (fun h => h.symm.trans left) (fun h => h.symm.trans right)
  obtain ⟨head, tail⟩ := cut lengths same
  exact ⟨head, injective tail⟩

theorem reuse (ok : Job → Prop) (ctx profile x y : Words) (old read cur : Tape)
    (lengths : ctx.length = profile.length)
    (intact : x = ctx ++ encode old ∨ y = ctx ++ encode old)
    (left : x = profile ++ encode read) (right : y = profile ++ encode read)
    (prior : Valid ok (full ctx old)) (fresh : Valid ok (pending profile read cur)) :
    Valid ok (full profile cur) := by
  obtain ⟨rfl, rfl⟩ := one_bad_copy ctx profile x y old read lengths intact left right
  exact checked ok ctx old cur prior fresh

end Incremental
