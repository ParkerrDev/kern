import Std

/- A packed word is an unsigned natural in little-endian byte order.
   An independent identity distinguishes even identical occurrences.
   The specification of a pass concatenates the input subsequences,
   in bucket order. The cursor theorem relates each store to this list. -/
namespace Radix

structure Row where
  word : Nat
  id : Nat

def key (w : Nat) (a : Row) := a.word % 256^w
def digit (w : Nat) (a : Row) := a.word / 256^w % 256
def bucket (w i : Nat) (xs : List Row) := xs.filter (fun a => digit w a == i)
def below (w i : Nat) (xs : List Row) := xs.filter (fun a => decide (digit w a < i))
def groups (w : Nat) (xs : List Row) : Nat → List Row
  | 0 => []
  | i+1 => groups w xs i ++ bucket w i xs

def radix (xs : List Row) : Nat → List Row
  | 0 => xs
  | w+1 => groups w (radix xs w) 256

variable {xs : List Row} {w i : Nat} {a b : Row}

theorem guard (dc sc at₁ at₂ n : Nat) :
    (at₁ ≤ dc ∧ at₂ ≤ sc ∧ n ≤ min (dc-at₁) (sc-at₂) / 8) ↔
    (at₁+8*n ≤ dc ∧ at₂+8*n ≤ sc) := by omega

theorem extend : key (w+1) a = key w a + 256^w * digit w a := by
  simp only [key, digit, Nat.pow_succ, Nat.mod_mul]

theorem digit_bound : digit w a < 256 := Nat.mod_lt _ (by decide)

theorem major (h : digit w a < digit w b) : key (w+1) a < key (w+1) b := by
  have lo : key w a < 256^w := Nat.mod_lt _ (Nat.pow_pos (by decide))
  have hi := Nat.mul_le_mul_left (256^w) h
  rw [Nat.mul_succ] at hi
  rw [extend,extend]
  omega

theorem separate (h : key (w+1) a = key (w+1) b) :
    digit w a = digit w b ∧ key w a = key w b := by
  have d : digit w a = digit w b := by
    rcases Nat.lt_trichotomy (digit w a) (digit w b) with l|e|g
    · exact False.elim (Nat.ne_of_lt (major l) h)
    · exact e
    · exact False.elim (Nat.ne_of_lt (major g) h.symm)
  rw [extend,extend,d] at h
  exact ⟨d,Nat.add_right_cancel h⟩

theorem partition (w i : Nat) (xs : List Row) :
    (below w i xs ++ bucket w i xs).Perm (below w (i+1) xs) := by
  have split := List.filter_append_perm (fun a => decide (digit w a < i)) (below w (i+1) xs)
  unfold below at *
  rw [List.filter_filter,List.filter_filter] at split
  have first : (fun a => decide (digit w a < i) && decide (digit w a < i+1)) =
      (fun a => decide (digit w a < i)) := by
    funext r
    apply Bool.eq_iff_iff.mpr
    simp
    omega
  have last : (fun a => !decide (digit w a < i) && decide (digit w a < i+1)) =
      (fun a => digit w a == i) := by
    funext r
    apply Bool.eq_iff_iff.mpr
    simp
    omega
  rw [first,last] at split
  exact split

theorem partial_perm (w : Nat) (xs : List Row) (i : Nat) :
    (groups w xs i).Perm (below w i xs) := by
  induction i with
  | zero => simp [groups,below]
  | succ i ih => exact (ih.append_right _).trans (partition w i xs)

theorem pass_perm (w : Nat) (xs : List Row) : (groups w xs 256).Perm xs := by
  have h := partial_perm w xs 256
  have all : below w 256 xs = xs :=
    List.filter_eq_self.mpr (fun _ _ => decide_eq_true digit_bound)
  rwa [all] at h

/- Prefix sums count all smaller digits. Advancing a bucket cursor
   for each earlier occurrence gives exactly the next output index. -/
theorem cursor (front back : List Row) (r : Row) (w n : Nat) (h : digit w r < n) :
    let ys := front ++ r::back
    ∃ l t, groups w ys n = l ++ r::t ∧
      l.length = (below w (digit w r) ys).length + (bucket w (digit w r) front).length := by
  intro ys
  induction n with
  | zero => omega
  | succ n ih =>
    rw [groups]
    by_cases e : digit w r = n
    · subst n
      refine ⟨groups w ys (digit w r) ++ bucket w (digit w r) front,
              bucket w (digit w r) back, ?_, ?_⟩
      · simp [ys,bucket]
      · rw [List.length_append,(partial_perm _ _ _).length_eq]
    · obtain ⟨l,t,q,j⟩ := ih (by omega)
      exact ⟨l,t ++ bucket w n ys,by simp [q],j⟩

theorem in_bounds (front back : List Row) (r : Row) (w : Nat)
    (size : (front ++ r::back).length * 8 ≤ 536870912) :
    let ys := front ++ r::back
    let pos := ((below w (digit w r) ys).length + (bucket w (digit w r) front).length) * 8
    pos + 8 ≤ ys.length * 8 ∧ pos + 8 < 2^32 := by
  intro ys pos
  obtain ⟨l,t,q,j⟩ := cursor front back r w 256 digit_bound
  have m := (pass_perm w ys).length_eq
  rw [q,List.length_append,List.length_cons] at m
  unfold pos
  change ys.length * 8 ≤ _ at size
  change l.length = (below w (digit w r) ys).length + _ at j
  omega

def Ordered (w : Nat) (xs : List Row) :=
  xs.Pairwise (fun x y => key w x ≤ key w y)

theorem pass_order (h : Ordered w xs) (n : Nat) :
    Ordered (w+1) (groups w xs n) := by
  induction n with
  | zero => exact List.Pairwise.nil
  | succ n ih =>
    rw [groups]
    refine List.pairwise_append.mpr ⟨ih, ?_, ?_⟩
    · have sorted : Ordered w (bucket w n xs) := h.filter _
      apply List.Pairwise.imp_of_mem _ sorted
      intro x y hx hy p
      simp [bucket] at hx hy
      rw [extend,extend,hx.2,hy.2]
      exact Nat.add_le_add_right p _
    · intro x hx y hy
      have earlier := (partial_perm w xs n).mem_iff.mp hx
      simp [below] at earlier
      simp [bucket] at hy
      exact Nat.le_of_lt (major (by omega))

/- Filtering by any property confined to one digit retains the full
   original subsequence, including the order of otherwise equal rows. -/
theorem pass_keep (p : Row → Bool) (h : ∀ x ∈ xs, p x → digit w x = i) (n : Nat) :
    (groups w xs n).filter p = if i < n then xs.filter p else [] := by
  induction n with
  | zero => simp [groups]
  | succ n ih =>
    rw [groups,List.filter_append,ih]
    by_cases eq : i = n
    · subst n
      have e : (bucket w i xs).filter p = xs.filter p := by
        unfold bucket
        rw [List.filter_filter]
        apply List.filter_congr
        intro x hx
        by_cases a : p x
        · simp [a,h x hx a]
        · simp [a]
      simp [e]
    · have e : (bucket w n xs).filter p = [] := by
        apply List.filter_eq_nil_iff.mpr
        intro x hx a
        simp [bucket] at hx
        exact eq ((h x hx.1 a).symm.trans hx.2)
      have lt : i < n+1 ↔ i < n := by omega
      simp only [e,List.append_nil,lt]

theorem skip (h : ∀ x ∈ xs, digit w x = i) (bound : i < 256) :
    groups w xs 256 = xs := by
  have q := pass_keep (w:=w) (i:=i) (fun _ => true) (fun x m _ => h x m) 256
  have keep (ys : List Row) : ys.filter (fun _ => true) = ys :=
    List.filter_eq_self.mpr (fun _ _ => rfl)
  rw [ite_eq_left bound,keep,keep] at q
  exact q

theorem permutation (xs : List Row) (w : Nat) : (radix xs w).Perm xs := by
  induction w with
  | zero => exact List.Perm.refl _
  | succ w ih => exact (pass_perm _ _).trans ih

theorem ordered (xs : List Row) (w : Nat) : Ordered w (radix xs w) := by
  induction w with
  | zero =>
    exact List.pairwise_of_forall (by intro a b; simp [key,Nat.mod_one])
  | succ w ih => exact pass_order ih _

theorem stable_filter (xs : List Row) (p : Row → Bool) (r : Row) (w : Nat)
    (h : ∀ x ∈ xs, p x → key w x = key w r) :
    (radix xs w).filter p = xs.filter p := by
  induction w with
  | zero => rfl
  | succ w ih =>
    have d : ∀ x ∈ radix xs w, p x → digit w x = digit w r := by
      intro x m hp
      exact (separate (h x ((permutation xs w).mem_iff.mp m) hp)).1
    rw [radix,pass_keep p d,ite_eq_left digit_bound]
    exact ih (fun x m hp => (separate (h x m hp)).2)

def Correct (w : Nat) (xs ys : List Row) :=
  ys.Perm xs ∧ Ordered w ys ∧ ∀ r : Row,
    ys.filter (fun a => key w a == key w r) = xs.filter (fun a => key w a == key w r)

theorem sort (xs : List Row) (w : Nat) : Correct w xs (radix xs w) := by
  refine ⟨permutation xs w,ordered xs w,?_⟩
  intro r
  exact stable_filter xs _ r w (fun _ _ h => beq_iff_eq.mp h)

theorem copy (h : Ordered w xs) : Correct w xs xs :=
  ⟨List.Perm.refl _,h,fun _ => rfl⟩

theorem reverse (h : xs.Pairwise (fun x y => key w x > key w y)) :
    Correct w xs xs.reverse := by
  refine ⟨List.reverse_perm _,List.pairwise_reverse.mpr (h.imp (fun t => Nat.le_of_lt t)),?_⟩
  intro r
  let p := fun a => key w a == key w r
  have d : (xs.filter p).Pairwise (fun _ _ => False) := by
    apply List.Pairwise.imp_of_mem _ (h.filter p)
    intro x y hx hy lt
    simp [p] at hx hy
    omega
  rw [List.filter_reverse]
  change (xs.filter p).reverse = _
  generalize xs.filter p = ys at *
  cases ys with
  | nil => rfl
  | cons x rest =>
    cases rest with
    | nil => rfl
    | cons y tail => exact False.elim ((List.pairwise_cons.mp d).1 y (by simp))

/- The native pass loop only reads one byte of the variation mask at
   a time. The choice of reference word does not affect soundness. -/
def part (w n : Nat) := (n >>> (8*w)) % 2^8
def changes (r : Row) : List Row → Nat
  | [] => 0
  | x::xs => (x.word ^^^ r.word) ||| changes r xs

theorem part_digit : part w a.word = digit w a := by
  rw [part, digit, Nat.shiftRight_eq_div_pow, Nat.pow_mul]

theorem part_or (w x y : Nat) :
    part w (x ||| y) = part w x ||| part w y := by
  apply Nat.eq_of_testBit_eq
  intro i
  simp only [part, Nat.testBit_mod_two_pow, Nat.testBit_shiftRight, Nat.testBit_or]
  cases decide (i < 8) <;> rfl

theorem part_xor (w x y : Nat) :
    part w (x ^^^ y) = part w x ^^^ part w y := by
  apply Nat.eq_of_testBit_eq
  intro i
  simp only [part, Nat.testBit_mod_two_pow, Nat.testBit_shiftRight, Nat.testBit_xor]
  cases decide (i < 8) <;> rfl

theorem constant_byte (r : Row) (w : Nat) (xs : List Row) :
    part w (changes r xs) = 0 ↔ ∀ x ∈ xs, digit w x = digit w r := by
  have cancel (x y : Nat) : x ^^^ y = 0 ↔ x = y := by
    constructor
    · intro h
      have q := congrArg (fun n => n ^^^ y) h
      simpa only [Nat.xor_assoc, Nat.xor_self, Nat.xor_zero, Nat.zero_xor] using q
    · rintro rfl
      exact Nat.xor_self _
  induction xs with
  | nil => simp [changes, part]
  | cons x xs ih =>
    rw [changes, part_or, Nat.or_eq_zero_iff, part_xor, cancel, part_digit, part_digit]
    simp only [List.mem_cons, forall_eq_or_imp]
    exact and_congr_right (fun _ => ih)

def selective (xs : List Row) (mask : Nat) : Nat → List Row
  | 0 => xs
  | w+1 =>
    let prior := selective xs mask w
    if part w mask = 0 then prior else groups w prior 256

theorem selective_sort (r : Row) (xs : List Row) (w : Nat) :
    selective xs (changes r xs) w = radix xs w := by
  induction w with
  | zero => rfl
  | succ w ih =>
    rw [selective, ih, radix]
    split
    · next h =>
        apply Eq.symm
        exact skip (i:=digit w r)
          (fun x hx => (constant_byte r w xs).mp h x ((permutation xs w).mem_iff.mp hx))
          digit_bound
    · rfl

theorem key_mask (x w total : Nat) (h : w < total) :
    part w (x &&& (2^(8*total)-1)) = part w x := by
  apply Nat.eq_of_testBit_eq
  intro i
  simp only [part, Nat.testBit_mod_two_pow, Nat.testBit_shiftRight, Nat.testBit_and,
             Nat.testBit_two_pow_sub_one]
  by_cases b : i < 8
  · have small : 8*w+i < 8*total := by omega
    simp [small]
  · simp [b]

theorem lanes (r : Row) (xs left right : List Row) (h : xs.Perm (left ++ right)) :
    changes r xs = changes r left ||| changes r right := by
  have perm {a b : List Row} (q : a.Perm b) : changes r a = changes r b := by
    induction q with
    | nil => rfl
    | cons _ _ ih => rw [changes,changes,ih]
    | swap x y l => rw [changes,changes,changes,changes,← Nat.or_assoc,Nat.or_comm (y.word ^^^ r.word),Nat.or_assoc]
    | trans _ _ ih jh => exact ih.trans jh
  rw [perm h]
  clear h
  induction left with
  | nil => simp [changes]
  | cons x l ih =>
    rw [List.cons_append, changes, changes, ih, Nat.or_assoc]

theorem masked (xs : List Row) (mask total w : Nat) (h : w ≤ total) :
    selective xs (mask &&& (2^(8*total)-1)) w = selective xs mask w := by
  induction w with
  | zero => rfl
  | succ w ih =>
    rw [selective, selective, key_mask mask w total h, ih (Nat.le_of_succ_le h)]

theorem fast_sort (r : Row) (xs left right : List Row) (w : Nat)
    (h : xs.Perm (left ++ right)) :
    Correct w xs (selective xs ((changes r left ||| changes r right) &&& (2^(8*w)-1)) w) := by
  rw [← lanes r xs left right h, masked xs _ w w (Nat.le_refl w), selective_sort]
  exact sort xs w
end Radix
