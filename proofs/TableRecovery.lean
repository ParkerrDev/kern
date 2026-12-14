import Std

/- Reflected IEEE CRC-32. All finite computations below reduce in the kernel. -/
namespace Kern.TableRecovery

abbrev State := BitVec 32
def high : State := 0x80000000
def poly : State := 0xedb88320

def step (x : State) : State :=
  (x >>> 1) ^^^ (if x.getLsbD 0 then poly else 0)

def back (x : State) : State :=
  (x <<< 1) ^^^ (if x.getLsbD 31 then 0xdb710641 else 0)

theorem linear (x y : State) : back (x ^^^ y) = back x ^^^ back y := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  simp only [back, BitVec.getLsbD_xor, BitVec.getLsbD_shiftLeft]
  cases x.getLsbD 31 <;> cases y.getLsbD 31 <;>
    by_cases h : i = 0 <;>
    cases x.getLsbD (i-1) <;> cases y.getLsbD (i-1) <;> simp [hi, h]

theorem restore_low (x : State) :
    back (x >>> 1) ^^^ (if x.getLsbD 0 then 1 else 0) = x := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  cases i with
  | zero => cases x.getLsbD 0 <;> simp [back, BitVec.getLsbD_of_ge]
  | succ j =>
    have hj : 1 + j = j+1 := by omega
    cases x.getLsbD 0 <;>
      simp [back, hi, hj, BitVec.getLsbD_of_ge]

theorem undo (x : State) : back (step x) = x := by
  rw [step, linear]
  apply Eq.trans _ (restore_low x)
  congr 1
  cases x.getLsbD 0 <;> decide

def walk (f : State → State) : Nat → State → State
  | 0, x => x
  | n+1, x => f (walk f n x)

theorem walk_add (f : State → State) (a b : Nat) (x : State) :
    walk f (a+b) x = walk f a (walk f b x) := by
  induction a with
  | zero => simp [walk]
  | succ a ih => rw [Nat.succ_add, walk, ih, walk]

theorem walk_next (f : State → State) (k : Nat) (x : State) :
    walk f k (f x) = f (walk f k x) := by
  induction k with
  | zero => rfl
  | succ k ih => rw [walk, ih, walk]

theorem walk_undo (n : Nat) (x : State) :
    walk back n (walk step n x) = x := by
  induction n with
  | zero => rfl
  | succ n ih => rw [walk, walk, ← walk_next back, undo, ih]

/- Multiplication by a polynomial in the inverse transition. -/
def mix : Nat → State → State → State
  | 0, _, _ => 0
  | n+1, x, y => back (mix n x (y >>> 1)) ^^^ if y.getLsbD 0 then x else 0

theorem mix_one (n : Nat) (y : State) (h : y.toNat < 2^n) :
    mix n 1 y = y := by
  induction n generalizing y with
  | zero =>
    rw [mix]
    apply BitVec.eq_of_toNat_eq
    simp at h ⊢
    omega
  | succ n ih =>
    rw [mix, ih, restore_low]
    rw [Nat.pow_succ] at h
    simp [Nat.shiftRight_eq_div_pow]
    omega

theorem mix_back (n : Nat) (x y : State) :
    mix n (back x) y = back (mix n x y) := by
  induction n generalizing y with
  | zero => simp [mix, show back 0#32 = 0#32 by decide]
  | succ n ih =>
    rw [mix, mix, linear, ih]
    cases y.getLsbD 0 <;> simp [show back 0#32 = 0#32 by decide]

theorem product (a : Nat) (y : State) :
    mix 32 (walk back a 1) y = walk back a y := by
  induction a with
  | zero => exact mix_one 32 y (BitVec.toNat_lt_twoPow_of_le (by decide))
  | succ a ih => rw [walk, mix_back, ih, walk]

def power : Nat → Nat → State
  | 0, _ => 1
  | n+1, k =>
    let x := power n (k/2)
    let sq := mix 32 x x
    if k % 2 = 1 then back sq else sq

theorem power_walk (n k : Nat) (h : k < 2^n) : power n k = walk back k 1 := by
  induction n generalizing k with
  | zero => have : k = 0 := by omega
            subst k
            rfl
  | succ n ih =>
    rw [Nat.pow_succ] at h
    simp only [power, ih (k/2) (by omega), product, ← walk_add]
    split
    · rw [← walk.eq_2 back]
      congr 1
      omega
    · congr 1
      omega

def returns (n : Nat) : Prop := walk back n 1 = 1

theorem multiple {n k : Nat} (hn : returns n) (d : n ∣ k) : returns k := by
  obtain ⟨a, rfl⟩ := d
  unfold returns at *
  induction a with
  | zero => simp [walk]
  | succ a ih => rw [Nat.mul_succ, walk_add, hn, ih]

theorem common {m n : Nat} (hm : returns m) (hn : returns n) :
    returns (m.gcd n) := by
  induction m, n using Nat.gcd.induction with
  | H0 n => simpa using hn
  | H1 m n _ ih =>
    rw [Nat.gcd_rec]
    apply ih _ hm
    have h := multiple hm (Nat.dvd_mul_right m (n/m))
    unfold returns at *
    rw [← Nat.div_add_mod n m, Nat.add_comm, walk_add, h] at hn
    exact hn

/- Trial division through the square root suffices. -/
def smallPrime (p bound : Nat) : Bool :=
  0 < p && p < bound*bound && (List.range bound).all (fun a => a < 2 || p % a != 0)

theorem factor {p a bound : Nat} (h : smallPrime p bound) (d : a ∣ p) (ne : a ≠ 1) : a = p := by
  simp only [smallPrime, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true,
    List.mem_range, Bool.or_eq_true, bne_iff_ne] at h
  have large : ∀ x, x ∣ p → x ≠ 1 → bound ≤ x := by
    intro x dx nx
    apply Nat.le_of_not_gt
    intro hx
    have t := h.2 x (by omega)
    have e := Nat.mod_eq_zero_of_dvd dx
    have : x ≠ 0 := by
      intro z
      subst x
      have zp := Nat.eq_zero_of_zero_dvd dx
      omega
    omega
  have ha := large a d ne
  obtain ⟨b, hb⟩ := d
  by_cases one : b = 1
  · simpa [one] using hb.symm
  have hl := large b ⟨a, hb.trans (Nat.mul_comm a b)⟩ one
  have := Nat.mul_le_mul ha hl
  omega

theorem required {p d k bound : Nat} (hp : smallPrime p bound) (hd : returns d)
    (m : returns (k*p)) (miss : ¬ returns k) : p ∣ d := by
  by_cases h : Nat.Coprime p d
  · have hg := common m hd
    rw [h.gcd_mul_right_cancel k] at hg
    exact False.elim (miss (multiple hg (Nat.gcd_dvd_left k d)))
  · have e := factor hp (Nat.gcd_dvd_left p d) h
    exact e ▸ Nat.gcd_dvd_right p d

set_option maxRecDepth 4096 in
set_option maxHeartbeats 4000000 in
theorem no_short_period (d : Nat) (hd : 0 < d) (h : returns d) : 286331153 ≤ d := by
  have full : returns 4294967295 := by
    unfold returns
    rw [← power_walk 32 _ (by decide)]
    decide +kernel
  have a : 17 ∣ d := by
    apply required (bound := 5) (k := 252645135) (by decide +kernel) h full
    unfold returns
    rw [← power_walk 32 _ (by decide)]
    decide +kernel
  have b : 257 ∣ d := by
    apply required (bound := 17) (k := 16711935) (by decide +kernel) h full
    unfold returns
    rw [← power_walk 32 _ (by decide)]
    decide +kernel
  have c : 65537 ∣ d := by
    apply required (bound := 257) (k := 65535) (by decide +kernel) h full
    unfold returns
    rw [← power_walk 32 _ (by decide)]
    decide +kernel
  have ab := Nat.Coprime.mul_dvd_of_dvd_of_dvd (by decide) a b
  exact Nat.le_of_dvd hd (Nat.Coprime.mul_dvd_of_dvd_of_dvd (by decide) ab c)

theorem step_linear (x y : State) : step (x ^^^ y) = step x ^^^ step y := by
  apply BitVec.eq_of_getLsbD_eq
  intro i _
  simp only [step, BitVec.getLsbD_xor, BitVec.getLsbD_ushiftRight]
  cases x.getLsbD 0 <;> cases y.getLsbD 0 <;>
    cases x.getLsbD (1+i) <;> cases y.getLsbD (1+i) <;> simp

theorem step_back (x : State) : step (back x) = x := by
  rw [back, step_linear]
  have e : step (x <<< 1) = (x <<< 1) >>> 1 := by simp [step]
  rw [e]
  have b : step (if x.getLsbD 31 then 0xdb710641 else 0) =
      (if x.getLsbD 31 then high else 0) := by cases x.getLsbD 31 <;> decide
  rw [b]
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  by_cases hi' : i = 31
  · subst i
    cases x.getLsbD 31 <;> simp [high, BitVec.getLsbD_of_ge]
  have e' : 1 + i < 32 := by omega
  have hh : high.getLsbD i = false := by
    change ((1 : State) <<< 31).getLsbD i = false
    have : i < 31 := by omega
    rw [BitVec.getLsbD_shiftLeft]
    simp [this]
  cases x.getLsbD 31 <;> simp [e', hh] <;> simp [hi]

theorem walk_reverse (n : Nat) (x : State) :
    walk step n (walk back n x) = x := by
  induction n with
  | zero => rfl
  | succ n ih => rw [walk, walk, ← walk_next step, step_back, ih]

/- Distances count down from the last bit of the stored checksum. -/
def syndrome (i : Nat) := walk step i high

theorem distinct {i j : Nat} (lt : i < j) (limit : j < 286331153)
    (h : syndrome i = syndrome j) : False := by
  unfold syndrome at h
  have same := congrArg (walk back j) h
  rw [walk_undo, show j = (j-i)+i by omega, walk_add, walk_undo] at same
  have hs : high = walk back 31 1 := by decide +kernel
  rw [hs, ← walk_add, Nat.add_comm, walk_add] at same
  have one := congrArg (walk step 31) same
  rw [walk_reverse, walk_reverse] at one
  have := no_short_period (j-i) (by omega) one
  omega

theorem unique {i j : Nat} (hi : i < 11276428*8) (hj : j < 11276428*8)
    (h : syndrome i = syndrome j) : i = j := by
  by_cases lt : i < j
  · exact False.elim (distinct lt (by omega) h)
  by_cases gt : j < i
  · exact False.elim (distinct gt (by omega) h.symm)
  omega

theorem nonzero (i : Nat) : syndrome i ≠ 0 := by
  have z : walk back i 0 = 0 := by
    induction i with
    | zero => rfl
    | succ i ih => rw [walk, ih]; decide
  intro h
  unfold syndrome at h
  have e := congrArg (walk back i) h
  rw [walk_undo, z] at e
  exact (by decide : high ≠ 0) e

private theorem cancel (x y z : State) : (x ^^^ z) ^^^ (y ^^^ z) = x ^^^ y := by
  rw [BitVec.xor_assoc, BitVec.xor_comm z, BitVec.xor_assoc, BitVec.xor_self,
    BitVec.xor_zero]

def feed (s : State) (b : Bool) : State := step (s ^^^ if b then 1 else 0)

def finish : List Bool → State → State
  | [], s => s ^^^ 0xffffffff
  | b::bs, s => finish bs (feed s b)

theorem suffix (bits : List Bool) (x y : State) :
    finish bits x ^^^ finish bits y = walk step bits.length (x ^^^ y) := by
  induction bits generalizing x y with
  | nil => exact cancel x y _
  | cons b bits ih =>
    rw [finish, finish, ih, feed, feed, ← step_linear, cancel, walk_next]
    rfl

/- Any common prefix has reached the same state s. The suffix need not
   end on a byte boundary. The stored checksum adds 32 to the distance. -/
theorem body_flip (s : State) (b : Bool) (bits : List Bool) :
    finish bits (feed s (!b)) ^^^ finish bits (feed s b) =
      syndrome (bits.length+32) := by
  rw [suffix, feed, feed, ← step_linear, syndrome, walk_add]
  congr 1
  have first : walk step 32 high = step 1 := by decide +kernel
  rw [first]
  cases b <;> simp [BitVec.xor_comm] <;> rw [← BitVec.xor_assoc, BitVec.xor_self, BitVec.zero_xor]

theorem checksum_flip (crc : State) (j : Nat) (h : j < 32) :
    crc ^^^ (crc ^^^ ((1 : State) <<< j)) = syndrome (31-j) := by
  rw [← BitVec.xor_assoc, BitVec.xor_self, BitVec.zero_xor]
  have bits : (List.range 32).all (fun i => ((1 : State) <<< i) == syndrome (31-i)) :=
    by decide +kernel
  exact eq_of_beq (List.all_eq_true.mp bits j (List.mem_range.mpr h))

theorem two_changes {i j : Nat} (hi : i < 11276428*8) (hj : j < 11276428*8)
    (diff : i ≠ j) : syndrome i ^^^ syndrome j ≠ 0#32 := by
  rw [Ne, BitVec.xor_eq_zero_iff]
  exact fun h => diff (unique hi hj h)

/- Searching successive blocks by inverse jumps and looking in the
   first block finds precisely the distance of the changed bit. -/
theorem match_iff (i base offset : Nat) (hi : i < 11276428*8)
    (hc : base+offset < 11276428*8) :
    walk back base (syndrome i) = syndrome offset ↔ i = base+offset := by
  constructor
  · intro equal
    apply unique hi hc
    unfold syndrome at *
    rw [walk_add, ← equal, walk_reverse]
  · intro e
    rw [e, syndrome, walk_add, walk_undo]
    rfl

theorem covered (i : Nat) (hi : i < 11276428*8) :
    let base := 4096 * (i/4096)
    let offset := i%4096
    base ≤ i ∧ offset < 4096 ∧ walk back base (syndrome i) = syndrome offset := by
  dsimp
  refine ⟨by omega, by omega, ?_⟩
  rw [match_iff _ _ _ hi (by omega)]
  omega

theorem jump_linear (n : Nat) (x y : State) :
    walk back n (x ^^^ y) = walk back n x ^^^ walk back n y := by
  induction n with
  | zero => rfl
  | succ n ih => rw [walk, ih, linear, walk, walk]

theorem jump_basis (n i : Nat) (hi : i < 32) :
    walk back n ((1 : State) <<< i) = walk back i (walk back n 1) := by
  have bits : (List.range 32).all (fun j => ((1 : State) <<< j) == walk back j 1) :=
    by decide +kernel
  have e := eq_of_beq (List.all_eq_true.mp bits i (List.mem_range.mpr hi))
  rw [e, ← walk_add, ← walk_add, Nat.add_comm]

/- Model the entire bit stream, including the four checksum bytes. -/
structure File where
  body : List Bool
  check : State

def size (file : File) := file.body.length + 32
def residual (file : File) := finish file.body 0xffffffff ^^^ file.check

def flip (file : File) (i : Nat) : File :=
  if i < 32 then {file with check := file.check ^^^ ((1 : State) <<< (31-i))}
  else {file with body := file.body.modify (size file - 1 - i) Bool.not}

private theorem double (xs : List Bool) (j : Nat) :
    (xs.modify j Bool.not).modify j Bool.not = xs := by
  induction xs generalizing j with
  | nil => simp
  | cons b xs ih =>
    cases j <;> simp [List.modify_cons, ih]

theorem restore (file : File) (i : Nat) : flip (flip file i) i = file := by
  by_cases h : i < 32
  · simp [flip, h, BitVec.xor_assoc]
  · simp [flip, h, size, double]

private theorem body_change (s : State) (xs : List Bool) (j : Nat) (h : j < xs.length) :
    finish (xs.modify j Bool.not) s ^^^ finish xs s =
      syndrome (xs.length - 1 - j + 32) := by
  induction xs generalizing s j with
  | nil => simp at h
  | cons b xs ih =>
    cases j with
    | zero => simpa [List.modify_cons, finish] using body_flip s b xs
    | succ j =>
      have lt : j < xs.length := by simpa using h
      simpa [List.modify_cons, finish, Nat.sub_sub, Nat.add_comm 1] using ih (feed s b) j lt

theorem impact (file : File) (i : Nat) (inside : i < size file) :
    residual (flip file i) ^^^ residual file = syndrome i := by
  unfold size at inside
  by_cases h : i < 32
  · have e := checksum_flip (residual file) (31-i) (by omega)
    rw [show 31-(31-i) = i by omega, BitVec.xor_comm (residual file)] at e
    simpa only [residual, flip, h, ite_true, BitVec.xor_assoc] using e
  · simp only [residual, flip, h, ite_false, size, cancel]
    rw [body_change _ _ _ (by omega)]
    congr 1
    omega

theorem reject_pair (file : File) (valid : residual file = 0#32)
    (limit : size file ≤ 11276428*8) {i j : Nat}
    (hi : i < size file) (hj : j < size file) (different : i ≠ j) :
    residual (flip (flip file i) j) ≠ 0#32 := by
  have e : size (flip file i) = size file := by
    unfold flip
    split <;> simp [size]
  have a := impact file i hi
  have b := impact (flip file i) j (by omega)
  rw [valid, BitVec.xor_zero] at a
  intro bad
  rw [bad, BitVec.zero_xor, a] at b
  exact different (unique (by omega) (by omega) b)

theorem exact_repair (file : File) (valid : residual file = 0#32)
    (limit : size file ≤ 11276428*8) (i base offset : Nat)
    (hi : i < size file) (hc : base+offset < size file)
    (found : walk back base (residual (flip file i)) = syndrome offset) :
    flip (flip file i) (base+offset) = file := by
  have a := impact file i hi
  rw [valid, BitVec.xor_zero] at a
  rw [a, match_iff _ _ _ (by omega) (by omega)] at found
  rw [← found, restore]

theorem recoverable (file : File) (valid : residual file = 0#32)
    (limit : size file ≤ 11276428*8) (i : Nat) (hi : i < size file) :
    let damaged := flip file i
    residual damaged ≠ 0 ∧
      ∃ q r : Nat, r < 4096 ∧ 4096*q+r < size file ∧
        walk back (4096*q) (residual damaged) = syndrome r ∧
        flip damaged (4096*q+r) = file := by
  have a := impact file i hi
  rw [valid, BitVec.xor_zero] at a
  have steps := covered i (by omega)
  dsimp at steps ⊢
  rw [a]
  refine ⟨nonzero i, i/4096, i%4096, steps.2.1, by omega, steps.2.2, ?_⟩
  rw [Nat.div_add_mod, restore]

end Kern.TableRecovery
