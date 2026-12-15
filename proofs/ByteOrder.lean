import Slices
import ByteScan

/- Equal-length checked slices. The first lane is the low bit of a SIMD
   equality mask, but the high byte of a reversed scalar word. -/
namespace ByteOrder
open Slices

def bits : List Byte → List Byte → Nat
  | x::xs,y::ys => (if x=y then 1 else 0) + 2 * bits xs ys
  | _,_ => 0

def increment (xs ys : List Byte) := (bits xs ys + 1) % (2^xs.length)

def bsf : Nat → Nat → Nat
  | 0,_ => 0
  | n+1,x => if x%2=0 then 1 + bsf n (x/2) else 0

def first : List Byte → List Byte → Nat
  | x::xs,y::ys => if x=y then 1 + first xs ys else 0
  | _,_ => 0

theorem carries (x y : Byte) (xs ys : List Byte) :
    increment (x::xs) (y::ys) % 2 = (if x=y then 0 else 1) ∧
    (x=y → increment (x::xs) (y::ys) / 2 = increment xs ys) := by
  simp only [increment, bits, List.length_cons, Nat.pow_succ, Nat.mul_comm (2^xs.length) 2]
  rw [Nat.mod_mod_of_dvd _ (Nat.dvd_mul_right _ _), Nat.mod_mul_right_div_self]
  by_cases h : x=y
  · rw [ite_eq_left h,ite_eq_left h]
    have q (n : Nat) : (1+2*n+1)/2 = n+1 := by omega
    rw [q]
    exact ⟨by omega,fun _ => rfl⟩
  · simp [h]

theorem locate (xs ys : List Byte) (h : xs.length=ys.length) :
    bsf xs.length (increment xs ys) = first xs ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all [bsf, first]
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      obtain ⟨low,high⟩ := carries x y xs ys
      simp only [List.length_cons, bsf, first, low]
      by_cases e : x=y
      · rw [ite_eq_left e, ite_eq_left rfl, high e, ih ys (by simpa using h),ite_eq_left e]
      · simp [e]

theorem all_equal (xs ys : List Byte) (h : xs.length=ys.length) :
    increment xs ys = 0 ↔ xs=ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all [increment,bits]
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      obtain ⟨low,high⟩ := carries x y xs ys
      rw [List.cons.injEq, ← ih ys (by simpa using h)]
      by_cases e : x=y
      · rw [ite_eq_left e] at low
        specialize high e
        rw [and_iff_right e]
        omega
      · rw [ite_eq_right e] at low
        simp only [e,false_and,iff_false]
        omega

theorem order_at (xs ys : List Byte) (h : xs.length=ys.length) :
    let i := bsf xs.length (increment xs ys)
    lex (xs.drop i) (ys.drop i) = lex xs ys := by
  dsimp only
  rw [locate xs ys h]
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all [first]
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      by_cases e : x=y
      · rw [first,ite_eq_left e, Nat.add_comm 1,List.drop_succ_cons,List.drop_succ_cons,
            ih ys (by simpa using h),lex,ite_eq_left e]
      · simp [first,e]

def packed : List Byte → Nat
  | [] => 0
  | x::xs => x.toNat * 256^xs.length + packed xs

theorem pack_bound (xs : List Byte) : packed xs < 256^xs.length := by
  induction xs with
  | nil => decide
  | cons x xs ih =>
    have h : x.toNat+1 ≤ 256 := x.isLt
    have t := Nat.mul_le_mul_right (256^xs.length) h
    rw [Nat.add_mul,Nat.one_mul] at t
    rw [packed,List.length_cons,Nat.pow_succ,Nat.mul_comm _ 256]
    omega

theorem significant (x y : Byte) (xs ys : List Byte) (same : xs.length=ys.length)
    (less : x.toNat < y.toNat) : packed (x::xs) < packed (y::ys) := by
  have m := Nat.mul_le_mul_right (256^xs.length) (show x.toNat+1 ≤ y.toNat from less)
  rw [Nat.add_mul,Nat.one_mul] at m
  have bound := pack_bound xs
  rw [packed, packed, ← same]
  omega

def sign (a b : Nat) : Int := if a=b then 0 else if a<b then -1 else 1

theorem word_order (xs ys : List Byte) (h : xs.length=ys.length) :
    sign (packed xs) (packed ys) = lex xs ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all [sign,lex]
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      have same : xs.length = ys.length := by simpa using h
      rw [lex]
      by_cases e : x=y
      · subst y
        rw [ite_eq_left rfl, ← ih ys same, packed, packed, ← same]
        simp [sign]
      · rw [ite_eq_right e]
        by_cases lt : x.toNat < y.toNat
        · have p := significant x y xs ys same lt
          rw [sign,ite_eq_right (by omega),ite_eq_left p,ite_eq_left lt]
        · have ne : x.toNat ≠ y.toNat := fun q => e (BitVec.eq_of_toNat_eq q)
          have p := significant y x ys xs same.symm (by omega)
          rw [sign,ite_eq_right (by omega),ite_eq_right (by omega),ite_eq_right lt]

theorem selected (xs ys : List Byte) (h : xs.length=ys.length) (neq : xs ≠ ys) :
    let i := first xs ys
    ∃ x y, xs[i]? = some x ∧ ys[i]? = some y ∧ x ≠ y ∧
      lex xs ys = (if x.toNat < y.toNat then -1 else 1) := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      dsimp only
      rw [first,lex]
      by_cases e : x=y
      · subst y
        rw [ite_eq_left rfl,ite_eq_left rfl,Nat.add_comm 1]
        obtain ⟨a,b,l,r,diff,q⟩ := ih ys (by simpa using h) (by simpa using neq)
        exact ⟨a,b,by simpa using l,by simpa using r,diff,q⟩
      · rw [ite_eq_right e,ite_eq_right e]
        exact ⟨x,y,rfl,rfl,e,rfl⟩

def vector (xs ys : List Byte) : Int :=
  let m := increment xs ys
  if m=0 then 0 else
  let i := bsf xs.length m
  match xs[i]?,ys[i]? with
  | some x,some y => if x.toNat < y.toNat then -1 else 1
  | _,_ => 0

theorem self (xs : List Byte) : lex xs xs = 0 := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [lex,ih]

theorem vector_order (xs ys : List Byte) (h : xs.length=ys.length) :
    vector xs ys = lex xs ys := by
  unfold vector
  dsimp only
  rw [locate xs ys h]
  by_cases e : xs=ys
  · rw [ite_eq_left ((all_equal _ _ h).mpr e),e,self]
  · obtain ⟨x,y,l,r,_,order⟩ := selected xs ys h e
    rw [ite_eq_right (mt (all_equal _ _ h).mp e),l,r,order]

theorem unequal (xs ys left right : List Byte) (h : xs.length=ys.length) (ne : xs≠ys) :
    lex (xs++left) (ys++right) = lex xs ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      simp only [List.cons_append,lex]
      by_cases e : x=y
      · subst y
        rw [ite_eq_left rfl,ite_eq_left rfl]
        exact ih ys (by simpa using h) (by simpa using ne)
      · simp [e]

/- Model the ordered 16 or 32 byte comparisons, even when the first
   mismatching group contains different signs in different vectors. -/
def groups (width : Nat) : Nat → List Byte → List Byte → Int
  | 0,xs,ys => lex xs ys
  | k+1,xs,ys =>
    if increment (xs.take width) (ys.take width) = 0 then
      groups width k (xs.drop width) (ys.drop width)
    else vector (xs.take width) (ys.take width)

theorem ordered_groups (width k : Nat) (xs ys : List Byte) (h : xs.length=ys.length) :
    groups width k xs ys = lex xs ys := by
  induction k generalizing xs ys with
  | zero => rfl
  | succ k ih =>
    have same : (xs.take width).length = (ys.take width).length := by simp [h]
    rw [groups]
    split
    · next e =>
        rw [ih _ _ (by simp [h])]
        exact skip_blocks xs ys width ((all_equal _ _ same).mp e)
    · next d =>
        rw [vector_order _ _ same]
        have eq := unequal _ _ (xs.drop width) (ys.drop width) same (mt (all_equal _ _ same).mpr d)
        rw [List.take_append_drop,List.take_append_drop] at eq
        exact eq.symm

theorem earlier (xs ys : List Byte) (k cursor : Nat) (equal : xs.take cursor = ys.take cursor)
    (back : k ≤ cursor) : xs.take k = ys.take k := by
  have eq := congrArg (List.take k) equal
  simpa only [List.take_take, Nat.min_eq_left back] using eq

theorem aligned (xs ys : List Byte) (addr fuel : Nat) (h : xs.length=ys.length)
    (long : 256 ≤ xs.length) (equal : xs.take 64=ys.take 64) :
    let k := ByteScan.restart addr
    k+128 ≤ xs.length ∧ k+128 ≤ ys.length ∧
    groups 32 fuel (xs.drop k) (ys.drop k) = lex xs ys := by
  obtain ⟨_,le,_,room⟩ := ByteScan.first_group addr _ long
  dsimp only
  rw [ordered_groups _ _ _ _ (by simp [h]), skip_blocks _ _ _ (earlier _ _ _ _ equal le)]
  exact ⟨room,by omega,rfl⟩

theorem final_window (xs ys : List Byte) (width cursor : Nat) (h : xs.length=ys.length)
    (fits : width ≤ xs.length) (overlap : xs.length-width ≤ cursor)
    (equal : xs.take cursor = ys.take cursor) :
    let k := xs.length-width
    k+width = xs.length ∧ k+width = ys.length ∧
    groups 32 4 (xs.drop k) (ys.drop k) = lex xs ys := by
  dsimp only
  rw [ordered_groups _ _ _ _ (by simp [h]), skip_blocks _ _ _ (earlier _ _ _ _ equal overlap)]
  exact ⟨by omega,by omega,rfl⟩

/- The AND of the four vector masks is all ones exactly when a
   whole 128-byte block matches. x86_lane proves the per-byte test. -/
theorem wide_lanes (xs ys : List Byte) (a : xs.length = 128) (b : ys.length = 128) :
    (∀ i : Nat, i < 32 → (xs[i]? = ys[i]? ∧ xs[i+32]? = ys[i+32]?) ∧
      (xs[i+64]? = ys[i+64]? ∧ xs[i+96]? = ys[i+96]?)) ↔ xs=ys := by
  constructor
  · intro same
    apply List.ext_getElem (by omega)
    intro i l r
    have eq : xs[i]? = ys[i]? := by
      if h : i < 32 then exact (same i h).1.1
      else if k : i < 64 then
        simpa only [Nat.sub_add_cancel (by omega : 32 ≤ i)] using (same (i-32) (by omega)).1.2
      else if m : i < 96 then
        simpa only [Nat.sub_add_cancel (by omega : 64 ≤ i)] using (same (i-64) (by omega)).2.1
      else
        simpa only [Nat.sub_add_cancel (by omega : 96 ≤ i)] using (same (i-96) (by omega)).2.2
    simpa only [List.getElem?_eq_getElem l,List.getElem?_eq_getElem r,Option.some.injEq] using eq
  · rintro rfl
    simp

theorem two_words (xs ys : List Byte) (h : xs.length=ys.length) (fits : 8 ≤ xs.length)
    (short : xs.length ≤ 16) (equal : xs.take 8=ys.take 8) :
    let k := xs.length-8
    k+8=xs.length ∧ k+8=ys.length ∧
    sign (packed (xs.drop k)) (packed (ys.drop k)) = lex xs ys := by
  dsimp only
  have eq := earlier xs ys (xs.length-8) 8 equal (by omega)
  rw [word_order _ _ (by simp [h]),skip_blocks _ _ _ eq]
  exact ⟨by omega,by omega,rfl⟩


/- Two vector masks are ANDed across corresponding lanes. A successful
   filter certifies both vectors. A failure must be resolved in order. -/
theorem pair_lanes (xs ys : List Byte) (a : xs.length = 64) (b : ys.length = 64) :
    (∀ i : Nat, i < 32 → xs[i]? = ys[i]? ∧ xs[i+32]? = ys[i+32]?) ↔ xs = ys := by
  constructor
  · intro same
    apply List.ext_getElem (by omega)
    intro i l r
    have eq : xs[i]? = ys[i]? := by
      if h : i < 32 then exact (same i h).1
      else simpa only [Nat.sub_add_cancel (by omega : 32 ≤ i)] using
        (same (i-32) (by omega)).2
    simpa only [List.getElem?_eq_getElem l,List.getElem?_eq_getElem r,Option.some.injEq] using eq
  · rintro rfl
    simp

def suffix (xs ys : List Byte) :=
  groups 32 4 (xs.drop (xs.length-128)) (ys.drop (xs.length-128))

/- Check a prefix in 32-byte groups, continuing only on equality. -/
def probe (width : Nat) (xs ys : List Byte) (next : Int) :=
  if increment (xs.take width) (ys.take width) = 0 then next
  else groups 32 (width/32) (xs.take width) (ys.take width)

theorem probe_correct (width : Nat) (xs ys : List Byte) (h : xs.length = ys.length)
    (next : Int) (ok : xs.take width = ys.take width → next = lex xs ys) :
    probe width xs ys next = lex xs ys := by
  have same : (xs.take width).length = (ys.take width).length := by simp [h]
  unfold probe
  split
  · next eq => exact ok ((all_equal _ _ same).mp eq)
  · next ne =>
    rw [ordered_groups _ _ _ _ same]
    have differs := mt (all_equal _ _ same).mpr ne
    have eq := unequal _ _ (xs.drop width) (ys.drop width) same differs
    rw [List.take_append_drop,List.take_append_drop] at eq
    exact eq.symm

def edges (xs ys : List Byte) :=
  probe 128 xs ys (if xs.length ≤ 256 then suffix xs ys
    else probe 64 (xs.drop 128) (ys.drop 128) (suffix xs ys))

theorem windows (size : Nat) (lower : 128 < size) (upper : size ≤ 320) :
    128 ≤ size ∧ size-128+128 = size ∧
    (size ≤ 256 → size-128 ≤ 128) ∧
    (256 < size → 128+64 ≤ size ∧ 128 < size-128 ∧ size-128 ≤ 128+64) := by
  omega

theorem edges_correct (xs ys : List Byte) (h : xs.length = ys.length)
    (lower : 128 < xs.length) (upper : xs.length ≤ 320) : edges xs ys = lex xs ys := by
  obtain ⟨fits,_,short,bridge⟩ := windows xs.length lower upper
  apply probe_correct _ _ _ h
  intro head
  split
  · next small => exact (final_window xs ys 128 128 h fits (short small) head).2.2
  · next large =>
    rw [← skip_blocks xs ys 128 head]
    apply probe_correct _ _ _ (by simp [h])
    intro middle
    have both : xs.take (128+64) = ys.take (128+64) := by
      rw [List.take_add,List.take_add,head,middle]
    rw [skip_blocks xs ys 128 head]
    exact (final_window xs ys 128 192 h fits (bridge (by omega)).2.2 both).2.2

/- After matching 128 bytes, the aligned bulk loop may reread at most
   63 bytes. The first group fits, even for the least aligned base. -/
theorem bulk (xs ys : List Byte) (addr fuel : Nat) (h : xs.length=ys.length)
    (large : 320 < xs.length) (equal : xs.take 128=ys.take 128) :
    let k := 128 - (addr+128)%64
    65 ≤ k ∧ (addr+k)%64 = 0 ∧ k+128 ≤ xs.length ∧ k+128 ≤ ys.length ∧
    groups 32 fuel (xs.drop k) (ys.drop k) = lex xs ys := by
  dsimp only
  rw [ordered_groups _ _ _ _ (by simp [h]),
      skip_blocks _ _ _ (earlier _ _ _ _ equal (Nat.sub_le _ _))]
  exact ⟨by omega,by omega,by omega,by omega,rfl⟩

/- Unsigned comparison sets the borrow exactly when a is smaller.
   The greater-than bit minus the borrow includes the equal case. -/
theorem word_flags (a b : Nat) :
    (if b < a then (1 : Int) else 0) - (if a < b then 1 else 0) = sign a b := by
  unfold sign
  split <;> split <;> split <;> (try split) <;> omega

/- A two or three byte slice needs only its first byte and last pair.
   Four through seven bytes use a four-byte word at each end. -/
theorem short_words (xs ys : List Byte) (h : xs.length = ys.length)
    (fits : 2 ≤ xs.length) (short : xs.length < 8)
    (equal : xs.take (if xs.length < 4 then 1 else 4) =
             ys.take (if xs.length < 4 then 1 else 4)) :
    let w := if xs.length < 4 then 2 else 4
    let k := xs.length-w
    k+w=xs.length ∧ k+w=ys.length ∧
      sign (packed (xs.drop k)) (packed (ys.drop k)) = lex xs ys := by
  dsimp only
  have overlap : xs.length-(if xs.length < 4 then 2 else 4) ≤
      (if xs.length < 4 then 1 else 4) := by split <;> omega
  rw [word_order _ _ (by simp [h]),skip_blocks _ _ _ (earlier _ _ _ _ equal overlap)]
  split <;> exact ⟨by omega,by omega,rfl⟩

/- The right-hand operand starts at a multiple of sixteen. The alignment
   adjustment stays inside the equal prefix and leaves a full SSE2 group. -/
theorem narrow_restart (xs ys : List Byte) (addr fuel : Nat) (h : xs.length = ys.length)
    (long : 128 ≤ xs.length) (equal : xs.take 64 = ys.take 64) :
    let k := 64 - (addr+64)%16
    49 ≤ k ∧ (addr+k)%16 = 0 ∧ k+64 ≤ xs.length ∧ k+64 ≤ ys.length ∧
      groups 16 fuel (xs.drop k) (ys.drop k) = lex xs ys := by
  dsimp only
  rw [ordered_groups _ _ _ _ (by simp [h]),
      skip_blocks _ _ _ (earlier _ _ _ _ equal (Nat.sub_le _ _))]
  exact ⟨by omega,by omega,by omega,by omega,rfl⟩

/- The bulk loop admits groups only before the suffix. Once a complete
   group reaches its start, the final window covers all remaining bytes. -/
theorem bulk_suffix (xs ys : List Byte) (k : Nat) (h : xs.length = ys.length)
    (before : k < xs.length-128) (reaches : xs.length-128 ≤ k+128)
    (equal : xs.take (k+128) = ys.take (k+128)) :
    k+128 ≤ xs.length ∧ k+128 ≤ ys.length ∧
      groups 32 4 (xs.drop (xs.length-128)) (ys.drop (xs.length-128)) = lex xs ys := by
  exact ⟨by omega,by omega,(final_window xs ys 128 (k+128) h (by omega) reaches equal).2.2⟩

/- The first equal blocks select a final window that reaches both ends
   of the unchecked interval, even for a one-byte remainder. -/
theorem prefix_windows (n : Nat) (lo : 16 ≤ n) (hi : n ≤ 128) :
    let start := if n ≤ 32 then 16 else if n ≤ 64 then 32 else 64
    let width := if n ≤ 32 then 16 else if n ≤ 64 then 32 else if n ≤ 80 then 16 else 64
    start ≤ n ∧ width ≤ n ∧ n - width ≤ start ∧ width % 16 = 0 := by
  dsimp only
  split
  · omega
  · split
    · omega
    · split <;> omega

theorem residue_window (n left : Nat) (room : 128 ≤ n)
    (nonempty : 0 < left) (short : left < 64) :
    let width := if left ≤ 16 then 16 else if left ≤ 32 then 32 else 64
    width ≤ n ∧ n - width ≤ n - left ∧ width - left ≤ 31 ∧ width % 16 = 0 := by
  dsimp only
  split
  · omega
  · split <;> omega

theorem sse_suffix (xs ys : List Byte) (width cursor : Nat) (h : xs.length = ys.length)
    (fits : width ≤ xs.length) (blocks : width % 16 = 0)
    (reaches : xs.length - width ≤ cursor) (equal : xs.take cursor = ys.take cursor) :
    let k := xs.length - width
    k + 16*(width/16) = xs.length ∧ k + 16*(width/16) = ys.length ∧
      groups 16 (width/16) (xs.drop k) (ys.drop k) = lex xs ys := by
  dsimp only
  rw [ordered_groups _ _ _ _ (by simp [h]),
      skip_blocks _ _ _ (earlier _ _ _ _ equal reaches)]
  exact ⟨by omega,by omega,rfl⟩

/- R8 names the last start that fits three groups. After the last
   triple, a single group fits exactly when the cursor is at most
   R8 + 128. -/
theorem narrow_batch (n cursor : Nat) (room : 192 ≤ n)
    (fits : cursor ≤ n-192) :
    cursor + 192 ≤ n ∧
    (∀ i, i < 3 → cursor + i*64 + 64 ≤ n) ∧
    (cursor + 192 ≤ n-192 ↔ cursor + 384 ≤ n) ∧
    n-192+128 = n-64 ∧
    (n-192 < cursor+192 → n-(cursor+192) < 192) := by
  refine ⟨by omega, ?_, by omega, by omega, by omega⟩
  intro i hi
  omega

/- The right cursor is rounded down after the first 64 bytes.
   Exactly 21 triples fit inside the initial 4 KiB. Reusing the
   final equal group leaves a valid prefix for either CPU class. -/
theorem before_probe (addr n : Nat) (large : 131072 ≤ n) :
    let k := 64 - (addr+64)%16
    let stop := k + 21*192
    (∀ i, i < 21 → k + i*192 ≤ 4096-192) ∧
    4096-192 < stop ∧ 4081 ≤ stop ∧ stop ≤ 4096 ∧
    stop-64 + 64 = stop ∧ 4096 ≤ n-(stop-64) ∧
    (stop-64) + (n-(stop-64)) = n := by
  dsimp only
  refine ⟨?_, by omega, by omega, by omega, by omega, by omega, by omega⟩
  intro i hi
  omega

theorem probe_restart (xs ys : List Byte) (stop : Nat) (h : xs.length = ys.length)
    (lo : 64 ≤ stop) (hi : stop ≤ xs.length)
    (equal : xs.take stop = ys.take stop) :
    let start := stop - 64
    (xs.drop start).take 64 = (ys.drop start).take 64 ∧
    start + (xs.drop start).length = ys.length ∧
    lex (xs.drop start) (ys.drop start) = lex xs ys := by
  dsimp only
  have same := congrArg (List.drop (stop-64)) equal
  rw [List.drop_take,List.drop_take] at same
  have len : stop - (stop - 64) = 64 := by omega
  rw [len] at same
  exact ⟨same, by simp only [List.length_drop] <;> omega,
    skip_blocks _ _ _ (earlier _ _ _ _ equal (Nat.sub_le _ _))⟩

/- When the decision byte is zero, the screen compares one
   triple or 21 triples. R8 bounds the last legal triple start. -/
theorem screen_plan (addr n step : Nat)
    (plan : (step = 256 ∧ 384 ≤ n) ∨ (step = 4032 ∧ 131072 ≤ n)) :
    let lead := if step = 256 then 128 else 64
    let triples := if step = 256 then 1 else 21
    let first := lead - (addr + lead) % 16
    let stop := first + 192 * triples
    let bound := step - 128
    let narrow := step + 64 - (addr + step + 64) % 16
    let wide := step + 64 - (addr + step + 64) % 64
    (∀ i : Nat, first + 192*i ≤ bound ↔ i < triples) ∧
    first ≤ 128 ∧ bound + 128 = step ∧ step + (n-step) = n ∧
    step + 49 ≤ stop ∧ stop ≤ step + 64 ∧
    narrow = stop ∧ narrow + 64 ≤ n ∧
    step ≤ wide ∧ wide ≤ stop ∧
    (step = 256 → n-64-192 = n-step) ∧
    (step = 4032 → n-64-3968 = n-step ∧ 8192 ≤ n-step ∧ wide + 256 ≤ n) := by
  dsimp only
  rcases plan with ⟨rfl, _⟩ | ⟨rfl, _⟩ <;>
    simp only [↓reduceIte, show (4032 : Nat) ≠ 256 by decide] <;>
    refine ⟨fun i => by omega, ?_⟩
  all_goals repeat' first | apply And.intro | exact True.intro | (intro) | contradiction | omega

/- After a matching screen the next comparison can start at
   the shifted base or anywhere up to the first unchecked byte. -/
theorem screen_result (xs ys : List Byte) (step stop : Nat)
    (h : xs.length = ys.length) (known : step ≤ stop) (hi : stop ≤ xs.length)
    (equal : xs.take stop = ys.take stop) :
    step + (xs.drop step).length = ys.length ∧
    (∀ k : Nat, step ≤ k → k ≤ stop →
      lex (xs.drop k) (ys.drop k) = lex xs ys) := by
  refine ⟨by simp only [List.length_drop] <;> omega, ?_⟩
  intro k _ within
  exact skip_blocks _ _ _ (earlier _ _ _ _ equal within)

/- A nonmatching block is scanned again as four ordered vectors.
   Later blocks cannot override its first differing byte. -/
theorem narrow_retry (xs ys : List Byte) (k : Nat) (h : xs.length = ys.length)
    (equal : xs.take k = ys.take k)
    (diff : (xs.drop k).take 64 ≠ (ys.drop k).take 64) :
    groups 16 4 ((xs.drop k).take 64) ((ys.drop k).take 64) = lex xs ys := by
  have same : ((xs.drop k).take 64).length = ((ys.drop k).take 64).length := by simp [h]
  have first := unequal _ _ ((xs.drop k).drop 64) ((ys.drop k).drop 64) same diff
  rw [List.take_append_drop,List.take_append_drop,skip_blocks _ _ _ equal] at first
  rw [ordered_groups _ _ _ _ same, first]

/- Each half of the AVX group folds four independent 32-byte XORs.
   Testing the OR of the two halves catches a change in any bit. -/
def differences (a b c d x y z w : BitVec 256) :=
  ((a ^^^ x) ||| (b ^^^ y)) ||| ((c ^^^ z) ||| (d ^^^ w))

theorem all_bits (a b c d e f g h i j k l m n o p : BitVec 256) :
    differences e f g h m n o p ||| differences a b c d i j k l = 0#256 ↔
      ((e=m ∧ f=n) ∧ (g=o ∧ h=p)) ∧ ((a=i ∧ b=j) ∧ (c=k ∧ d=l)) := by
  simp only [differences,BitVec.or_eq_zero_iff,BitVec.xor_eq_zero_iff]

theorem avx_start (addr n : Nat) (large : 8192 ≤ n) :
    let k := ByteScan.restart addr
    k ≤ 64 ∧ (addr+k)%64 = 0 ∧ k + 128 ≤ n-128 := by
  obtain ⟨_,le,aligned,_⟩ := ByteScan.first_group addr n (by omega)
  exact ⟨le,aligned,by omega⟩

/- Both loop bounds are midpoints. Restore the first byte of the
   failing group or of the remainder and the final SSE2 group bound. -/
theorem avx_group (n mid : Nat) (left : 128 ≤ mid)
    (right : mid ≤ n-128) :
    (∀ i, i < 8 → mid-128 + i*32 + 32 ≤ n) ∧
    (mid+256 ≤ n-128 ↔ mid-128+512 ≤ n) ∧
    mid-128+64 ≤ n ∧ n-128+64 = n-64 ∧
    (n-128 < mid+256 → mid+256-128 ≤ n ∧ n-(mid+256-128) < 256) := by
  refine ⟨?_,by omega,by omega,by omega,by omega⟩
  intro i hi
  omega

theorem avx_retry (xs ys : List Byte) (k : Nat) (h : xs.length = ys.length)
    (equal : xs.take k = ys.take k)
    (diff : (xs.drop k).take 256 ≠ (ys.drop k).take 256) :
    groups 64 4 ((xs.drop k).take 256) ((ys.drop k).take 256) = lex xs ys := by
  have same : ((xs.drop k).take 256).length = ((ys.drop k).take 256).length := by simp [h]
  have first := unequal _ _ ((xs.drop k).drop 256) ((ys.drop k).drop 256) same diff
  rw [List.take_append_drop,List.take_append_drop,skip_blocks _ _ _ equal] at first
  rw [ordered_groups _ _ _ _ same, first]

/- Setting the last bit in an incremented equality mask chooses the last
   byte on equality. Earlier differences still win. -/
theorem sentinel (n x : Nat) :
    bsf (n+1) (x ||| 2^n) = min n (bsf (n+1) x) := by
  induction n generalizing x with
  | zero =>
    have h : (x ||| 1) % 2 = 1 := by
      rw [show 2 = 2^1 by decide,Nat.or_mod_two_pow]
      have : x % 2^1 = 0 ∨ x % 2^1 = 1 := by omega
      rcases this with e|e <;> rw [e] <;> decide
    simp [bsf,h]
  | succ n ih =>
    have low : (x ||| 2^(n+1)) % 2 = x % 2 := by
      simpa [Nat.pow_succ] using (@Nat.or_mod_two_pow x (2^(n+1)) 1)
    have high : (x ||| 2^(n+1)) / 2 = x/2 ||| 2^n := by
      rw [Nat.or_div_two,Nat.pow_succ,Nat.mul_div_cancel _ (by decide)]
    have step (v : Nat) : bsf (n+1+1) v = (if v%2=0 then 1 + bsf (n+1) (v/2) else 0) := by rw [bsf]
    rw [step,step,low,high,ih]
    split <;> omega

def pair (xs : List Byte) (width : Nat) :=
  xs.take width ++ xs.drop (xs.length-width)

theorem pair_order (xs ys : List Byte) (w : Nat) (h : xs.length = ys.length)
    (cover : xs.length ≤ 2*w) :
    lex (pair xs w) (pair ys w) = lex xs ys := by
  unfold pair
  rw [← h]
  by_cases e : xs.take w = ys.take w
  · rw [e,skip_equal,skip_blocks _ _ _ (earlier xs ys _ _ e (by omega))]
  · rw [unequal _ _ _ _ (by simp [h]) e]
    have t := unequal _ _ (xs.drop w) (ys.drop w) (by simp [h]) e
    rw [List.take_append_drop,List.take_append_drop] at t
    exact t.symm

def translate (n w i : Nat) := if i < w then i else n+i-2*w

theorem pair_address (xs : List Byte) (w i : Nat) (fits : w ≤ xs.length)
    (bound : i < 2*w) :
    translate xs.length w i < xs.length ∧
    (pair xs w)[i]? = xs[translate xs.length w i]? := by
  have size : (xs.take w).length = w := by simp [fits]
  unfold translate pair
  split
  · rw [List.getElem?_append_left (by omega),List.getElem?_take,ite_eq_left (by omega)]
    exact ⟨by omega,rfl⟩
  · rw [List.getElem?_append_right (by omega),List.getElem?_drop,size,
        show xs.length-w+(i-w)=xs.length+i-2*w by omega]
    exact ⟨by omega,rfl⟩

def laneSign (a b : Option Byte) : Int :=
  match a,b with
  | some x,some y => if x=y then 0 else if x.toNat < y.toNat then -1 else 1
  | _,_ => 0

theorem sentinel_order (xs ys : List Byte) (n : Nat) (a : xs.length=n+1)
    (b : ys.length=n+1) :
    let i := bsf (n+1) (increment xs ys ||| 2^n)
    i < n+1 ∧ laneSign xs[i]? ys[i]? = lex xs ys := by
  dsimp only
  have h := a.trans b.symm
  rw [sentinel,← a,locate xs ys h]
  by_cases e : xs=ys
  · rw [e,self]
    exact ⟨by omega,by cases ys[min n (first ys ys)]? <;> simp [laneSign]⟩
  · obtain ⟨x,y,l,r,ne,order⟩ := selected _ _ h e
    have bound : first xs ys < xs.length := (List.getElem?_eq_some_iff.mp l).choose
    rw [Nat.min_eq_right (by omega),l,r,order]
    exact ⟨bound,by simp [laneSign,ne]⟩

theorem pair_result (xs ys : List Byte) (w : Nat) (h : xs.length=ys.length)
    (pos : 0 < w) (fits : w ≤ xs.length) (cover : xs.length ≤ 2*w) :
    let i := bsf (2*w) (increment (pair xs w) (pair ys w) ||| 2^(2*w-1))
    let j := translate xs.length w i
    j < xs.length ∧ j < ys.length ∧ laneSign xs[j]? ys[j]? = lex xs ys := by
  have size (zs : List Byte) (room : w ≤ zs.length) : (pair zs w).length=2*w-1+1 := by
    simp [pair,room]
    omega
  have t := sentinel_order _ _ _ (size xs fits) (size ys (by omega))
  rw [show 2*w-1+1=2*w by omega] at t
  obtain ⟨bound,sign⟩ := t
  obtain ⟨left,l⟩ := pair_address xs w _ fits bound
  obtain ⟨right,r⟩ := pair_address ys w _ (by omega) bound
  rw [← h] at r right
  rw [l,r,pair_order _ _ _ h cover] at sign
  exact ⟨left,by simpa only [← h] using right,sign⟩

/- When both starts come from the same unchanged slot, the smaller
   extent is sufficient. Both original guards use range_guard. -/
theorem shared_extent (a b start count : Nat) :
    start + count ≤ min a b ↔ start + count ≤ a ∧ start + count ≤ b := by
  omega

theorem order_byte (xs ys : List Byte) (k : Int) (lo : 1 ≤ k) (hi : k ≤ 254) :
    let v := lex xs ys + k
    0 ≤ v ∧ v ≤ 255 ∧ ((BitVec.ofInt 32 v).toNat : Int) = v := by
  have bounds (a b : List Byte) : -1 ≤ lex a b ∧ lex a b ≤ 1 := by
    induction a generalizing b with
    | nil => cases b <;> simp [lex]
    | cons x a ih =>
      cases b with
      | nil => simp [lex]
      | cons y b =>
        specialize ih b
        rw [lex]
        split
        · exact ih
        · split <;> decide
  have := bounds xs ys
  dsimp only
  rw [BitVec.toNat_ofInt, Int.emod_eq_of_lt (by omega) (by omega)]
  omega

/- A positive stride spends at least one unit of the remaining input
   range per output. No assumption about the data or disjointness. -/
theorem stride_step (p last n step out a b cap : Nat)
    (live : p ≤ last) (fits : last+n ≤ min a b)
    (positive : 0 < step) (advance : last+step < 2^63)
    (space : last-p < cap-out) (small : cap < 2^63) :
    p+n ≤ a ∧ p+n ≤ b ∧ out < cap ∧ out+1 < 2^63 ∧
    p < p+step ∧ p+step < 2^63 ∧
    (p+step ≤ last → last-(p+step) < cap-(out+1) ∧ last-(p+step) < last-p) := by
  omega

/- Two end windows of the prefix each contain one or two full vectors.
   The last byte remains outside every window. -/
theorem prefix_width (n : Nat) (low : 17 ≤ n) (high : n ≤ 65) :
    let w := if n ≤ 33 then 16 else 32
    w ≤ n-1 ∧ n-1 ≤ 2*w ∧ n-1-w+w = n-1 ∧
    (33 < n → n-33+16 = n-17) := by
  dsimp only
  split <;> omega

theorem prefix_masks (a b : BitVec 16) :
    a &&& b = BitVec.allOnes 16 ↔
      a = BitVec.allOnes 16 ∧ b = BitVec.allOnes 16 := by
  exact BitVec.and_eq_allOnes_iff

theorem prefix_last (xs ys : List Byte) (x y : Byte) (w : Nat)
    (h : xs.length = ys.length) (cover : xs.length ≤ 2*w)
    (head : increment (xs.take w) (ys.take w) = 0)
    (tail : increment (xs.drop (xs.length-w)) (ys.drop (ys.length-w)) = 0) :
    lex (xs ++ [x]) (ys ++ [y]) = lex [x] [y] := by
  have left := (all_equal _ _ (by simp [h])).mp head
  have right := (all_equal _ _ (by simp [h])).mp tail
  rw [← h] at right
  have common := earlier xs ys (xs.length-w) w left (by omega)
  have same : xs = ys := by
    calc
      xs = xs.take (xs.length-w) ++ xs.drop (xs.length-w) := (List.take_append_drop ..).symm
      _ = ys.take (xs.length-w) ++ ys.drop (xs.length-w) := by rw [common,right]
      _ = ys := List.take_append_drop ..
  rw [same,skip_equal]

/- The low byte counts equal records. The next byte counts all records.
   The classification only chooses the implementation of the next call. -/
theorem sample_count (seen same flag : Nat) (partialRun : seen < 32)
    (bound : same ≤ seen) (bit : flag ≤ 1) :
    let v := 256*seen + same + 256 + flag
    v < 2^16 ∧ v/256 = seen+1 ∧ v%256 = same+flag ∧
    (seen+1 = 32 → (v%256 ≤ 20 ↔ 12 ≤ 32-(same+flag))) := by
  dsimp only
  omega

/- The current position is the next unprocessed record. Avoid
   multiplying the stride in the generated admission check. -/
theorem probe_remaining (pos last step : Nat) (active : pos ≤ last) :
    step ≤ (last-pos)/256 ↔ pos+256*step ≤ last := by
  omega

/- A mismatch after the first group reloads the full scan's counter.
   Include the retry itself in the common decrement. -/
theorem reverse_count (remaining reload : Nat) (late : Bool)
    (low : 0 < remaining) (high : remaining ≤ 33)
    (mode : reload = 33 ∨ reload = 9 ∨ reload = 3) :
    let next := (if late then reload else remaining)-1
    next ≤ 32 ∧ (next = 0 ↔ late = false ∧ remaining = 1) ∧
    (late = true → next = 32 ∨ next = 8 ∨ next = 2) := by
  cases late <;> simp <;> omega

/- One transition retries an unwritten record in full. Every other
   transition consumes one record, even when the next mode changes.
   With a nonempty input this rank decreases in both cases. -/
theorem retry_rank (records : Nat) (active : 0 < records) :
    2*records < 2*records+1 ∧ 2*(records-1)+1 < 2*records := by
  omega

/- Every iteration except the head starts with more than 64 bytes
   remaining. The final fixed window may repeat part of the suffix. -/
theorem reverse_range (n stop : Nat) (low : 128 ≤ n) (high : n ≤ 768)
    (active : 0 < stop) (within : stop ≤ n) :
    let base := stop-64
    base < stop ∧ base+64 ≤ n ∧ stop ≤ base+64 ∧ (n+63)/64 ≤ 12 ∧
    (64 < stop → 0 < base ∧ base+64 = stop) ∧ (stop ≤ 64 → base = 0) := by
  dsimp only
  omega

/- The sampled offset uses only the low 32 bits of both pointers.
   Addition can wrap at the end of a four GiB region. -/
theorem sample_offset (base vector lane width : Nat)
    (fits : width ≤ 1024) (valid : vector+lane < width) :
    let lo := base % (2^32)
    let cursor := (base+vector) % (2^32)
    ((cursor+lane) % (2^32) + 2^32 - lo) % (2^32) = vector+lane := by
  dsimp only
  omega

/- Every sample fits in the 64 bits of the sample mask. -/
theorem cursor_bin (width offset : Nat) (fits : width ≤ 1024)
    (valid : offset < width) :
    offset/16 < 64 ∧ (offset/16 < 2 ↔ offset < 32) ∧ (offset/16 < 4 ↔ offset < 64) ∧
    (12 ≤ offset/16 ↔ 192 ≤ offset) ∧ (20 ≤ offset/16 ↔ 320 ≤ offset) ∧
    (8 ≤ offset/16 ∧ offset/16 < 20 ↔ 128 ≤ offset ∧ offset < 320) := by
  omega

theorem reverse_seed (x y : Byte) :
    laneSign (some x) (some y) = lex [x] [y] := by
  simp [laneSign,lex]

/- In head-only mode an unequal mask yields a safe lane and
   decides the whole record. Equality requires a full scan. -/
theorem head_difference (xs ys : List Byte) (width : Nat) (h : xs.length=ys.length)
    (fits : width ≤ xs.length)
    (nonzero : increment (xs.take width) (ys.take width) ≠ 0) :
    let i := bsf width (increment (xs.take width) (ys.take width))
    i < width ∧ laneSign xs[i]? ys[i]? = lex xs ys := by
  dsimp only
  have size : (xs.take width).length = width := by simp [fits]
  have same : (xs.take width).length = (ys.take width).length := by simp [h]
  have diff := mt (all_equal _ _ same).mpr nonzero
  have atLane := locate _ _ same
  rw [size] at atLane
  rw [atLane]
  obtain ⟨x,y,l,r,ne,sign⟩ := selected _ _ same diff
  have firstIn : first (xs.take width) (ys.take width) < width :=
    by simpa only [size] using (List.getElem?_eq_some_iff.mp l).choose
  rw [List.getElem?_take,ite_eq_left firstIn] at l r
  have order := unequal _ _ (xs.drop width) (ys.drop width) same diff
  rw [List.take_append_drop,List.take_append_drop] at order
  exact ⟨firstIn,by simp [l,r,order,sign,laneSign,ne]⟩

/- Positions are relative to the new group start. An equal group
   preserves the answer for the known suffix. An unequal group can
   decide even when some of its bytes belong to that suffix. -/
theorem reverse_group (xs ys : List Byte) (skip j : Nat) (h : xs.length=ys.length)
    (fits : 64 ≤ xs.length) (joined : skip ≤ 64) (safe : j < xs.length)
    (old : laneSign xs[j]? ys[j]? = lex (xs.drop skip) (ys.drop skip)) :
    let mask := increment (xs.take 64) (ys.take 64)
    let i := if mask = 0 then j else bsf 64 mask
    i < xs.length ∧ laneSign xs[i]? ys[i]? = lex xs ys := by
  dsimp only
  have same : (xs.take 64).length = (ys.take 64).length := by simp [h]
  split
  · next zero =>
    have equal := (all_equal _ _ same).mp zero
    exact ⟨safe,old.trans (skip_blocks _ _ _ (earlier _ _ _ _ equal joined))⟩
  · next nonzero =>
    obtain ⟨bound,order⟩ := head_difference xs ys 64 h fits nonzero
    exact ⟨Nat.lt_of_lt_of_le bound fits,order⟩
/- The two short loads supply 24 real bytes. MOVQ zeroes the
   remaining eight positions on both sides. A common suffix cannot
   change the first mismatch of unequal prefixes. -/
theorem first_padded (xs ys pad : List Byte) (h : xs.length=ys.length)
    (ne : xs≠ys) : first (xs++pad) (ys++pad) = first xs ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp_all
  | cons x xs ih =>
    cases ys with
    | nil => simp at h
    | cons y ys =>
      simp only [List.cons_append,first]
      by_cases eq : x=y
      · subst y
        simp [ih ys (by simpa using h) (by simpa using ne)]
      · simp [eq]

theorem compact_equal (xs ys pad : List Byte) (h : xs.length=ys.length) :
    increment (xs.take 24 ++ pad) (ys.take 24 ++ pad) = 0 ↔ xs.take 24 = ys.take 24 := by
  rw [all_equal _ _ (by simp [h])]
  exact ⟨List.append_cancel_right,fun eq => by rw [eq]⟩

theorem compact_mask (xs ys pad : List Byte) (h : xs.length=ys.length)
    (size : pad.length=8) (fits : 24 ≤ xs.length)
    (nz : increment (xs.take 24 ++ pad) (ys.take 24 ++ pad) ≠ 0) :
    let i := bsf 32 (increment (xs.take 24 ++ pad) (ys.take 24 ++ pad))
    i < 24 ∧ laneSign xs[i]? ys[i]? = lex xs ys := by
  dsimp only
  have same : (xs.take 24).length = (ys.take 24).length := by simp [h]
  have ne := mt (compact_equal xs ys pad h).mpr nz
  have full := locate (xs.take 24 ++ pad) (ys.take 24 ++ pad) (by simp [same])
  have short := locate (xs.take 24) (ys.take 24) same
  have w : (xs.take 24).length = 24 := by simp [fits]
  rw [List.length_append,w,size,first_padded _ _ _ same ne] at full
  rw [w] at short
  rw [full,← short]
  exact head_difference xs ys 24 h fits (mt (all_equal _ _ same).mp ne)

/- The private counter can only reach the retry branch after all 32
   real outputs. Equal records use the low byte. -/
theorem sample_ready (seen same : Nat) (cap : seen ≤ 32) (bound : same ≤ seen) :
    (32*256 ≤ 256*seen+same ↔ seen=32) := by
  omega

/- Each hinted address is inside the logical input. Even a rejected
   lookahead cannot wrap before the unsigned limit test. -/
theorem hint_position (pos last step width capacity : Nat)
    (small : capacity < 2^32) (fits : last+width ≤ capacity)
    (active : pos ≤ last) (admit : 256*step ≤ last) (wide : 128 ≤ width) :
    pos+8*step < 2^64 ∧
    (pos+8*step ≤ last → pos+8*step < capacity ∧ pos+8*step+width ≤ capacity) := by
  omega

/- On an isolated wide miss the common output decrements 35 to 34.
   A successful head decrements, with zero reloaded to 32. -/
def budget : Nat → Nat
  | 0 => 35-1
  | k+1 => if budget k=1 then 32 else budget k-1

theorem wide_cooldown (k : Nat) :
    0 < budget k ∧ budget k ≤ 34 ∧
    (k ≤ 2 → budget k = 34-k) ∧ (budget k > 32 ↔ k < 2) := by
  induction k with
  | zero => decide
  | succ k ih =>
    rw [budget]
    split <;> omega

/- A backwards pass subtracts 64 while more than 64 bytes remain.
   The last group starts in [1,64], including exact multiples.
   An equal head already covers every earlier byte. -/
theorem suffix_range (width : Nat) (low : 128 ≤ width) (high : width ≤ 768) :
    let steps := (width-1)/64
    let start := width-64*steps
    1 ≤ steps ∧ steps ≤ 11 ∧ 1 ≤ start ∧ start ≤ 64 ∧ start+64 ≤ width ∧
    (∀ j, j < steps → 64 < width-64*j) := by
  dsimp only
  refine ⟨by omega,by omega,by omega,by omega,by omega,?_⟩
  intro j before
  omega

/- Reuse the answer for any suffix beginning inside or immediately
   after the equal head. The helper uses 64, the reverse pass can
   start earlier. The checked end stays the same in either case. -/
theorem suffix_order (xs ys : List Byte) (base skip : Nat)
    (same : xs.length=ys.length) (wide : 128 ≤ xs.length) (inside : skip ≤ 64)
    (zero : increment (xs.take 64) (ys.take 64) = 0) :
    base+skip+(xs.length-skip) = base+xs.length ∧
    64 ≤ xs.length-skip ∧
    lex (xs.drop skip) (ys.drop skip) = lex xs ys := by
  have equal := (all_equal _ _ (by simp [same])).mp zero
  exact ⟨by omega,by omega,skip_blocks _ _ _ (earlier _ _ _ _ equal inside)⟩

/- CMP AL,1 sets carry only for a zero order byte. SBB remembers
   equality without losing the sign bit that selects prefix mode. -/
theorem suffix_flag (answer : BitVec 8)
    (order : answer = 255 ∨ answer = 0 ∨ answer = 1) :
    let flag : BitVec 32 := -1 - (if answer < 1 then 1 else 0)
    flag.msb = true ∧ (flag = -2 ↔ answer = 0) := by
  rcases order with h|h|h <;> subst answer <;> decide

/- A second close miss below the helper threshold first charges
   the previous retry. A late difference restores a full countdown.
   Either way, this answer cannot itself expire the countdown. -/
theorem close_budget (width : Nat) (late : Bool) :
    let reload := if width < 256 then 9 else 3
    let next := (if late then reload else reload-1)-1
    1 ≤ next ∧ next ≤ 8 ∧ next = reload - (if late then 1 else 2) := by
  dsimp only
  by_cases h : width < 256 <;> cases late <;> simp [h]

/- The mask uses fewer bits than its destination register. Do not
   truncate the carry. When every byte agrees, the next bit is set. -/
theorem word_lane (xs ys : List Byte) (n : Nat) (same : xs.length=ys.length)
    (room : xs.length < n) :
    let i := bsf n (bits xs ys + 1)
    bits xs ys + 1 ≤ 2^xs.length ∧ i ≤ xs.length ∧ xs.take i = ys.take i ∧
    (∀ j, xs.take j = ys.take j → min j xs.length ≤ i) := by
  induction xs generalizing ys n with
  | nil =>
    cases ys <;> cases n <;> simp_all [bits, bsf]
  | cons x xs ih =>
    cases ys with
    | nil => simp at same
    | cons y ys =>
      cases n with
      | zero => omega
      | succ n =>
        simp only [List.length_cons] at same room
        obtain ⟨bound,limit,agree,unique⟩ := ih ys n (by omega) (by omega)
        simp only [bits, List.length_cons, Nat.pow_succ, bsf]
        by_cases eq : x=y
        · subst y
          have low (b : Nat) : (1+2*b+1)%2=0 := by omega
          have high (b : Nat) : (1+2*b+1)/2=b+1 := by omega
          simp only [ite_true,low,high,Nat.add_comm 1 (bsf _ _)]
          refine ⟨by omega,by omega,by simp [agree],?_⟩
          intro j
          cases j with
          | zero => simp
          | succ j =>
            simp only [List.take_succ_cons, List.cons.injEq, true_and]
            intro h
            have := unique j h
            omega
        · have low (b : Nat) : (0+2*b+1)%2≠0 := by omega
          simp only [ite_eq_right eq,ite_eq_right (low _)]
          refine ⟨by omega,by omega,rfl,?_⟩
          intro j
          cases j <;> simp [eq]

/- Hoist the lookahead calculation out of the compact loop.
   The entry check guarantees that subtraction cannot underflow. -/
theorem word_hint (pos last step width capacity : Nat)
    (small : capacity < 2^32) (fits : last+width ≤ capacity)
    (admit : 256*step ≤ last) (wide : 128 ≤ width) :
    16*step ≤ last ∧ 16*step < 2^32 ∧
    (pos ≤ last-16*step ↔ pos+16*step ≤ last) ∧
    (pos ≤ last-16*step → pos+16*step < capacity) := by
  omega

/- Both endpoints of the future 24-byte prefix must be in range.
   The original 256-stride admission bound dominates the lookahead. -/
theorem prefix_hints (pos last step width capacity lead : Nat) (within : lead ≤ 256)
    (small : capacity < 2^32) (fits : last+width ≤ capacity)
    (admit : 256*step ≤ last) (wide : 128 ≤ width) :
    let gap := lead*step
    gap ≤ last ∧ gap < 2^32 ∧
    (pos ≤ last-gap ↔ pos+gap ≤ last) ∧
    (pos ≤ last-gap → pos+gap < capacity ∧ pos+gap+23 < capacity) := by
  dsimp only
  have bounded := Nat.mul_le_mul_right step within
  omega

/- At any alignment, every potential word byte belongs to a line
   containing at least one endpoint. A hint need not fill the line. -/
theorem prefix_lines (start offset : Nat) (inside : offset < 24) :
    (start+offset)/64 = start/64 ∨ (start+offset)/64 = (start+23)/64 := by
  omega

/- A lookahead is a load even though its value selects only a hint.
   Bound both ends of that load, both optional endpoints, and the
   displacement narrowed by the conditional move. -/
theorem split_range (pos last step width capacity : Nat)
    (small : capacity < 2^32) (fits : last+width ≤ capacity)
    (admit : 256*step ≤ last) (wide : 128 ≤ width)
    (guard : pos ≤ last - 16*step) :
    pos + 5*step ≤ last ∧ pos + 5*step + 15 < capacity ∧
    pos + 5*step + 23 < capacity ∧ 5*step + 23 < 2^32 := by
  omega

theorem split_lines (start step : Nat) (fixed : step % 64 = 0) :
    (start+step) % 64 = start % 64 ∧
    ((start+23) % 64 < 8 ↔
      start / 64 = (start+15) / 64 ∧ start / 64 < (start+23) / 64) := by
  omega

/- PMOVMSKB supplies exactly 16 bits. Unsigned carry against the
   all-ones value selects the first line on a mismatch. -/
theorem split_mask (xs ys : List Byte) (x : xs.length = 16) (y : ys.length = 16) :
    bits xs ys < 65535 ↔ xs ≠ ys := by
  have bound := (word_lane xs ys 32 (x.trans y.symm) (by omega)).1
  rw [x] at bound
  change bits xs ys + 1 ≤ 65536 at bound
  have same := all_equal xs ys (x.trans y.symm)
  unfold increment at same
  rw [x] at same
  change (bits xs ys + 1) % 65536 = 0 ↔ xs = ys at same
  change _ ↔ ¬ xs = ys
  rw [← same]
  omega

theorem prefix_limit (pos step left rest lead : Nat)
    (shortTail : rest < step) :
    pos + lead*step ≤ pos + left*step + rest ↔ lead ≤ left := by
  constructor
  · intro fits
    by_cases h : lead ≤ left
    · exact h
    have small := Nat.mul_le_mul_right step (show left+1 ≤ lead by omega)
    rw [Nat.add_mul, Nat.one_mul] at small
    omega
  · intro far
    have large := Nat.mul_le_mul_right step far
    omega

/- AND with -8 selects one of three words. Every preceding byte
   matches. If the word agrees too, the whole 24-byte prefix agrees. -/
theorem word_select (xs ys : List Byte) (same : xs.length=ys.length)
    (fits : 24 ≤ xs.length) :
    let mask := bits (xs.take 16) (ys.take 16)
    let i := bsf 32 (mask+1)
    let k := ((BitVec.ofNat 32 i) &&& (-8 : BitVec 32)).toNat
    0 < mask+1 ∧ mask+1 < 2^32 ∧ (k=0 ∨ k=8 ∨ k=16) ∧
    k+8 ≤ xs.length ∧ k+8 ≤ ys.length ∧ xs.take k = ys.take k ∧
    ((xs.drop k).take 8 = (ys.drop k).take 8 ↔ xs.take 24 = ys.take 24) := by
  intro mask i k
  have len : (xs.take 16).length=16 := by simp [Nat.min_eq_left (show 16 ≤ xs.length by omega)]
  obtain ⟨bound,limit,agree,unique⟩ :=
    word_lane (xs.take 16) (ys.take 16) 32 (by simp [same]) (by omega)
  change mask+1 ≤ 2^(xs.take 16).length at bound
  change i ≤ (xs.take 16).length at limit
  rw [len] at bound limit
  have round : ∀ j : Fin 17, ((BitVec.ofNat 32 j.val) &&& (-8 : BitVec 32)).toNat =
      8*(j.val/8) := by decide
  have word : k = 8*(i/8) := round ⟨i,by omega⟩
  have eq : xs.take k = ys.take k := by
    have prior := earlier _ _ k _ agree (show k ≤ i by omega)
    simpa only [List.take_take,Nat.min_eq_left (show k ≤ 16 by omega)] using prior
  refine ⟨by omega,by omega,by omega,by omega,by omega,eq,?_⟩
  rw [List.take_drop,List.take_drop]
  constructor
  · intro h
    have both : xs.take (k+8)=ys.take (k+8) := by
      rw [List.take_add,List.take_add,eq,List.take_drop,List.take_drop,h]
    have len16 := unique (k+8) (by
      simp only [List.take_take]
      exact earlier _ _ _ _ both (Nat.min_le_left _ _))
    rw [len] at len16
    change min (k+8) 16 ≤ i at len16
    exact earlier _ _ _ _ both (by omega)
  · intro h
    rw [earlier xs ys (k+8) 24 h (by omega)]

/- A tied word falls back before the store. Otherwise its unsigned
   big-endian sign alone gives the order of the complete record. -/
theorem word_result (xs ys : List Byte) (same : xs.length=ys.length)
    (fits : 24 ≤ xs.length) :
    let i := bsf 32 (bits (xs.take 16) (ys.take 16)+1)
    let k := ((BitVec.ofNat 32 i) &&& (-8 : BitVec 32)).toNat
    let a := (xs.drop k).take 8
    let b := (ys.drop k).take 8
    let order := sign (packed a) (packed b)
    (order=0 ↔ xs.take 24=ys.take 24) ∧
    (order≠0 → order=lex xs ys) := by
  intro i k a b order
  obtain ⟨_,_,_,_,_,eq,tie⟩ := word_select xs ys same fits
  change a = b ↔ _ at tie
  have size : a.length=b.length := by simp [a,b,same]
  have code : order=lex a b := word_order a b size
  by_cases h : a=b
  · rw [code,h,self]
    simp [tie.mp h]
  · have prior := unequal a b ((xs.drop k).drop 8) ((ys.drop k).drop 8) size h
    unfold a b at prior
    rw [List.take_append_drop,List.take_append_drop,skip_blocks _ _ _ eq] at prior
    obtain ⟨_,_,_,_,_,signum⟩ := selected a b size h
    have nz : order ≠ 0 := by rw [code,signum]; split <;> decide
    exact ⟨iff_of_false nz (mt tie.mpr h),fun _ => code.trans prior.symm⟩

end ByteOrder
