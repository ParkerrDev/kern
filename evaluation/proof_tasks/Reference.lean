import Tasks

namespace ProofTasks

theorem nat_add_zero : PT001 := by
  intro x
  induction x with
  | zero => rfl
  | succ n ih => exact congrArg Nat.succ ih

theorem nat_add_associativity : PT002 := by
  intro x y z
  induction x with
  | zero => rfl
  | succ n ih => exact congrArg Nat.succ ih

theorem plusRight (x y : Nat) : plus x (y+1) = (plus x y).succ := by
  induction x with
  | zero => rfl
  | succ n ih => exact congrArg Nat.succ ih

theorem nat_add_commutativity : PT003 := by
  intro x y
  induction x with
  | zero => exact (nat_add_zero y).symm
  | succ n ih => exact (congrArg Nat.succ ih).trans (plusRight y n).symm

theorem revLast {α : Type} (xs : List α) (a : α) :
    rev (join xs [a]) = a :: rev xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg (fun tail => join tail [x]) ih

theorem sequence_reverse_involution : PT004 := by
  intro α xs
  induction xs with
  | nil => rfl
  | cons x xs ih => exact (revLast (rev xs) x).trans (congrArg (List.cons x) ih)

theorem sequence_map_length : PT005 := by
  intro α β f xs
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg Nat.succ ih

theorem sequence_append_associativity : PT006 := by
  intro α xs ys zs
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg (List.cons x) ih

theorem finite_set_union_idempotence : PT007 := by
  intro xs
  induction xs with
  | nil => rfl
  | cons b tail ih =>
    cases b
    · exact congrArg (List.cons false) ih
    · exact congrArg (List.cons true) ih

theorem finite_set_membership : PT008 := by
  intro xs
  induction xs with
  | nil =>
    intro ys i
    constructor
    · exact Or.inr
    · intro h
      cases h with
      | inl impossible => cases i <;> cases impossible
      | inr h => exact h
  | cons a xs ih =>
    intro ys i
    cases ys with
    | nil =>
      constructor
      · exact Or.inl
      · intro h
        cases h with
        | inl h => exact h
        | inr impossible => cases i <;> cases impossible
    | cons b ys =>
      cases i with
      | zero =>
        have both : ∀ p q : Bool, (p || q) = true ↔ p = true ∨ q = true := by decide
        exact both a b
      | succ i => exact ih ys i

theorem insPerm (a : Nat) (xs : List Nat) : (ins a xs).Perm (a :: xs) := by
  induction xs with
  | nil => exact .refl _
  | cons b tail ih =>
    rw [ins]
    by_cases h : a ≤ b
    · rw [ite_eq_left h]
    · rw [ite_eq_right h]
      exact (.trans (.cons b ih) (.swap a b tail))

theorem weaken {a b : Nat} (h : a ≤ b) (xs) : lower b xs → lower a xs := by
  induction xs with
  | nil => exact fun _ => True.intro
  | cons c tail ih =>
    intro valid
    exact And.intro (Nat.le_trans h valid.1) (ih valid.2)

theorem lowerIns {a b : Nat} (h : a ≤ b) (xs) : lower a xs → lower a (ins b xs) := by
  induction xs with
  | nil => exact fun _ => And.intro h True.intro
  | cons c tail ih =>
    intro valid
    rw [ins]
    by_cases test : b ≤ c
    · rw [ite_eq_left test]
      exact And.intro h valid
    · rw [ite_eq_right test]
      exact And.intro valid.1 (ih valid.2)

theorem insOrdered (a : Nat) (xs) : ordered xs → ordered (ins a xs) := by
  induction xs with
  | nil => exact fun _ => And.intro True.intro True.intro
  | cons b tail ih =>
    intro valid
    rw [ins]
    by_cases h : a ≤ b
    · rw [ite_eq_left h]
      exact And.intro (And.intro h (weaken h tail valid.1)) valid
    · rw [ite_eq_right h]
      exact And.intro (lowerIns (Nat.le_of_not_ge h) tail valid.1) (ih valid.2)

theorem sort_permutation : PT009 := by
  intro xs
  induction xs with
  | nil => exact ⟨.refl [], True.intro⟩
  | cons a rest ih =>
    exact ⟨.trans (insPerm a (sorted rest)) (.cons a ih.1),
           insOrdered a (sorted rest) ih.2⟩

theorem fixed (xs) : ordered xs → sorted xs = xs := by
  induction xs with
  | nil => exact fun _ => rfl
  | cons a xs ih =>
    intro valid
    rw [sorted, ih valid.2]
    cases xs with
    | nil => rfl
    | cons b tail =>
      have h : a ≤ b := valid.1.1
      rw [ins, ite_eq_left h]

theorem sort_idempotence : PT010 := by
  intro xs
  exact fixed _ (sort_permutation xs).2

theorem sizes (n : Nat) : (halves n).1 + (halves n).2 = n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    change (halves n).2 + ((halves n).1 + 1) = n + 1
    rw [← Nat.add_assoc, Nat.add_comm (halves n).2, ih]

theorem balanced (n : Nat) :
    (halves n).1 ≤ (halves n).2 ∧ (halves n).2 ≤ (halves n).1 + 1 := by
  induction n with
  | zero => exact ⟨Nat.le_refl _, Nat.zero_le _⟩
  | succ n ih => exact ⟨ih.2, Nat.succ_le_succ ih.1⟩

theorem searchAux (f : Nat → Nat) (key : Nat) (mono : ∀ i j, i ≤ j → f i ≤ f j)
    (fuel lo len : Nat) (enough : len ≤ fuel) :
    search f key fuel lo len = true ↔ ∃ i, lo ≤ i ∧ i < lo + len ∧ f i = key := by
  induction fuel generalizing lo len with
  | zero =>
    have h := Nat.eq_zero_of_le_zero enough
    subst len
    constructor
    · intro bad
      cases bad
    · rintro ⟨i, hi, hi', _⟩
      exact False.elim (Nat.not_le_of_lt hi' hi)
  | succ fuel ih =>
    cases len with
    | zero =>
      constructor
      · intro bad
        cases bad
      · rintro ⟨i, hi, hi', _⟩
        exact False.elim (Nat.not_le_of_lt hi' hi)
    | succ n =>
      let l := (halves n).1
      let r := (halves n).2
      let p := lo + l
      have split : l + r = n := sizes n
      have lf : l ≤ fuel := Nat.le_trans (Nat.le_add_right l r)
        (split.symm ▸ Nat.le_of_succ_le_succ enough)
      have rf : r ≤ fuel := Nat.le_trans (Nat.le_add_left r l)
        (split.symm ▸ Nat.le_of_succ_le_succ enough)
      have lowerBound : lo ≤ p := Nat.le_add_right lo l
      have upper : p + 1 + r = lo + (n+1) := by
        change lo + l + 1 + r = lo + (n+1)
        rw [Nat.add_assoc (lo+l), Nat.add_comm 1 r, ← Nat.add_assoc,
            Nat.add_assoc lo l r, split, Nat.add_assoc]
      have upperBound : p < lo + (n+1) := upper ▸ Nat.le_add_right (p+1) r
      change (if f p = key then true else if key < f p then search f key fuel lo l
              else search f key fuel (p+1) r) = true ↔ _
      by_cases equal : f p = key
      · rw [ite_eq_left equal]
        exact ⟨fun _ => ⟨p, lowerBound, upperBound, equal⟩, fun _ => rfl⟩
      rw [ite_eq_right equal]
      by_cases small : key < f p
      · rw [ite_eq_left small]
        constructor
        · intro found
          obtain ⟨i, h₁, h₂, eq⟩ := (ih lo l lf).mp found
          exact ⟨i, h₁, Nat.lt_trans h₂ upperBound, eq⟩
        · rintro ⟨i, h₁, _, eq⟩
          apply (ih lo l lf).mpr
          have less : i < p := Nat.lt_of_not_ge fun h =>
            Nat.not_le_of_lt small (eq ▸ mono p i h)
          exact ⟨i, h₁, less, eq⟩
      rw [ite_eq_right small]
      constructor
      · intro found
        obtain ⟨i, h₁, h₂, eq⟩ := (ih (p+1) r rf).mp found
        exact ⟨i, Nat.le_trans lowerBound (Nat.le_of_lt h₁), upper ▸ h₂, eq⟩
      · rintro ⟨i, _, h₂, eq⟩
        apply (ih (p+1) r rf).mpr
        have large : f p < key := Nat.lt_of_le_of_ne (Nat.le_of_not_lt small) equal
        have more : p < i := Nat.lt_of_not_ge fun h =>
          Nat.not_le_of_lt large (eq ▸ mono i p h)
        exact ⟨i, more, upper.symm ▸ h₂, eq⟩

theorem binary_search_presence : PT011 := by
  intro values key lo len mono
  exact searchAux values key mono len lo len (Nat.le_refl len)

theorem subZero (x : Nat) :
    (∀ z, checkedSub x 0 = some z ↔ x = 0 + z) ∧ (checkedSub x 0 = none ↔ x < 0) := by
  rw [checkedSub]
  constructor
  · intro z
    rw [Nat.zero_add]
    exact ⟨Option.some.inj, congrArg some⟩
  · constructor
    · intro h
      cases h
    · exact fun h => False.elim (Nat.not_lt_zero _ h)

theorem checked_subtraction : PT012 := by
  intro x
  induction x with
  | zero =>
    intro y
    cases y with
    | zero => exact subZero 0
    | succ b =>
      constructor
      · intro z
        rw [Nat.succ_add, checkedSub]
        constructor <;> intro impossible <;> cases impossible
      · exact ⟨fun _ => Nat.zero_lt_succ b, fun _ => rfl⟩
  | succ a ih =>
    intro y
    cases y with
    | zero => exact subZero _
    | succ b =>
      constructor
      · intro z
        rw [checkedSub, Nat.succ_add]
        exact ⟨fun h => congrArg Nat.succ (((ih b).1 z).mp h),
               fun h => ((ih b).1 z).mpr (Nat.succ.inj h)⟩
      · exact ⟨fun h => Nat.succ_lt_succ ((ih b).2.mp h),
               fun h => (ih b).2.mpr (Nat.lt_of_succ_lt_succ h)⟩

theorem modular_add_equivalence : PT013 := by
  intro w xs
  induction xs with
  | nil => rfl
  | cons x rest ih =>
    rw [sumWords, BitVec.toNat_add, ih]
    rfl

theorem byte_copy_frame : PT014 := by
  intro src dst base n
  induction n with
  | zero =>
    exact ⟨fun j hj => False.elim (Nat.not_lt_zero j hj), fun _ _ => rfl⟩
  | succ n ih =>
    constructor
    · intro j hj
      rw [copy]
      dsimp only
      by_cases same : j = n
      · subst j
        rw [ite_eq_left rfl]
      · have smaller := Nat.lt_of_le_of_ne (Nat.le_of_lt_succ hj) same
        have different := Nat.ne_of_lt (Nat.add_lt_add_left smaller base)
        rw [ite_eq_right different]
        exact ih.1 j smaller
    · intro i outside
      rw [copy]
      dsimp only
      rw [ite_eq_right (outside n (Nat.lt_succ_self n))]
      exact ih.2 i (fun j hj => outside j (Nat.lt_succ_of_le (Nat.le_of_lt hj)))

theorem sum_loop_invariant : PT015 := by
  intro xs
  induction xs with
  | nil =>
    intro rest acc
    change sumLoop rest acc = acc + total rest
    induction rest generalizing acc with
    | nil => rfl
    | cons x rest ih =>
      rw [sumLoop, ih, Nat.add_assoc]
      rfl
  | cons x xs ih =>
    intro rest acc
    rw [join, sumLoop, ih, Nat.add_assoc acc x]
    rfl

theorem changeNat (b : Bool) (n : Nat) : ∃ m, change b (.ofNat n) = Int.ofNat m := by
  cases b with
  | true => exact ⟨n+1, rfl⟩
  | false =>
    cases n with
    | zero => exact ⟨0, rfl⟩
    | succ n =>
      refine ⟨n, ?_⟩
      change Int.subNatNat (n+1) 1 = _
      unfold Int.subNatNat
      have small : 1 - (n + 1) = 0 := (Nat.succ_sub_succ 0 n).trans (Nat.zero_sub n)
      rw [small]
      rfl

theorem counter_never_negative : PT016 := by
  intro steps
  induction steps with
  | nil => exact fun n => Int.natCast_nonneg n
  | cons b steps ih =>
    intro n
    obtain ⟨m, h⟩ := changeNat b n
    rw [counter, h]
    exact ih m

theorem authorization_transition : PT017 := by
  intro history
  constructor
  · induction history with
    | nil => intro bad; cases bad
    | cons op earlier ih =>
      cases op with
      | login valid =>
        cases valid with
        | false => intro bad; cases bad
        | true => exact fun _ => .initial _
      | revoke => intro bad; cases bad
      | read => exact fun allowed => .keep (ih allowed)
  · intro witness
    induction witness with
    | initial => rfl
    | keep _ ih => exact ih

theorem enqueueSize (q : List Nat) (x : Nat) : (join q [x]).length = q.length + 1 := by
  induction q with
  | nil => rfl
  | cons a q ih => exact congrArg Nat.succ ih

theorem queueCapacity (limit : Nat) (commands : List (Option Nat)) (q : List Nat)
    (valid : q.length ≤ limit) : (queue limit commands q).length ≤ limit := by
  induction commands generalizing q with
  | nil => exact valid
  | cons op rest ih =>
    apply ih
    cases op with
    | none =>
      cases q with
      | nil => exact Nat.zero_le _
      | cons a tail => exact Nat.le_trans (Nat.le_succ _) valid
    | some x =>
      rw [queueStep]
      by_cases space : q.length < limit
      · rw [ite_eq_left space, enqueueSize]
        exact space
      · rw [ite_eq_right space]
        exact valid

theorem bounded_queue_capacity : PT018 := by
  intro limit q valid
  constructor
  · exact fun commands => queueCapacity limit commands q valid
  · intro full x
    have blocked : ¬ q.length < limit := full.symm ▸ Nat.lt_irrefl limit
    rw [queueStep, ite_eq_right blocked]

theorem parser_serializer_roundtrip : PT019 := by
  intro data tail
  induction data with
  | nil => rfl
  | cons b rest ih =>
    rw [encode, join, join, decode, ih]

theorem prefix_decoder_progress : PT020 := by
  intro input
  induction input using decode.induct with
  | case1 => intro data tail bad; cases bad
  | case2 tail =>
    intro data rest found
    rw [decode] at found
    cases found
    exact ⟨rfl, Nat.lt_succ_self _⟩
  | case3 => intro data tail bad; cases bad
  | case4 b rest failed _ =>
    intro data tail found
    rw [decode, failed] at found
    cases found
  | case5 b rest data tail success ih =>
    intro out suffix found
    rw [decode, success] at found
    cases found
    obtain ⟨eq, less⟩ := ih data tail success
    exact ⟨congrArg (fun xs => true :: b :: xs) eq,
           Nat.lt_trans less (Nat.lt_succ_of_le (Nat.le_succ _))⟩

theorem clock (deadline early late : Nat) (before : early ≤ late) :
    deadline - late ≤ deadline - early := by
  induction before with
  | refl => exact Nat.le_refl _
  | step h ih =>
    rw [Nat.sub_succ]
    exact Nat.le_trans (Nat.pred_le _) ih

theorem monotone_timeout_bound : PT021 := by
  intro deadline early late h
  refine ⟨clock deadline early late h, ?_⟩
  intro limit
  have expired : deadline - deadline = 0 := by
    induction deadline with
    | zero => rfl
    | succ n ih => exact (Nat.succ_sub_succ n n).trans (ih (Nat.le_trans (Nat.le_succ _) limit))
  have le := clock deadline deadline late (Nat.le_trans limit h)
  exact Nat.eq_zero_of_le_zero (expired ▸ le)

theorem disjoint_parallel_write : PT022 := by
  intro a m b n x y mem separated i
  unfold paint
  by_cases ha : a ≤ i ∧ i < a + m
  · have hb : ¬(b ≤ i ∧ i < b + n) := by
      intro both
      cases separated with
      | inl left => exact Nat.not_le_of_lt ha.2 (Nat.le_trans left both.1)
      | inr right => exact Nat.not_le_of_lt both.2 (Nat.le_trans right ha.1)
    rw [ite_eq_right hb, ite_eq_right hb]
  · rw [ite_eq_right ha, ite_eq_right ha]

theorem parityJoin (xs ys : Bits) :
    parity (join xs ys) = if parity xs then !(parity ys) else parity ys := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    rw [join, parity, ih, parity]
    cases x <;> cases parity xs <;> cases parity ys <;> rfl

theorem fault_detection_code_property : PT023 := by
  constructor
  · intro data
    rw [parityJoin]
    cases parity data <;> rfl
  · intro pre bit post
    rw [parityJoin, parityJoin, parity, parity]
    cases bit <;> cases parity pre <;> cases parity post <;> decide

def validState (old new : Record) (s : Store) : Prop :=
  (s.active = old ∨ s.active = new) ∧
  (s.first = none ∨ s.first = some new.1) ∧ (s.second = none ∨ s.second = some new.2)

theorem stepValid (old new : Record) (s : Store) (event : Event)
    (inv : validState old new s) : validState old new (step new s event) := by
  cases event with
  | putFirst => exact ⟨inv.1, Or.inr rfl, inv.2.2⟩
  | putSecond => exact ⟨inv.1, inv.2.1, Or.inr rfl⟩
  | crash => exact ⟨inv.1, Or.inl rfl, Or.inl rfl⟩
  | commit =>
    cases s with
    | mk active first second =>
      change (_ ∨ _) ∧ (first = none ∨ first = some new.1) ∧
        (second = none ∨ second = some new.2) at inv
      rcases inv with ⟨visible, rfl | rfl, rfl | rfl⟩
      · exact ⟨visible, Or.inl rfl, Or.inl rfl⟩
      · exact ⟨visible, Or.inl rfl, Or.inr rfl⟩
      · exact ⟨visible, Or.inr rfl, Or.inl rfl⟩
      · exact ⟨Or.inr rfl, Or.inl rfl, Or.inl rfl⟩

theorem runValid (old new : Record) (events : List Event) (s : Store)
    (inv : validState old new s) : validState old new (run new events s) := by
  induction events generalizing s with
  | nil => exact inv
  | cons e rest ih => exact ih (step new s e) (stepValid old new s e inv)

theorem atomic_commit_state : PT024 := by
  intro old new
  constructor
  · intro events
    exact (runValid old new events ⟨old, none, none⟩
      ⟨Or.inl rfl, Or.inl rfl, Or.inl rfl⟩).1
  · rfl

end ProofTasks
