import Init

namespace Optimized

/- An indexed read checks the capacity immediately after evaluating the index.
   A byte cannot make a signed sum underflow. Above the signed maximum the
   unsigned word still exceeds every valid capacity. -/
theorem indexGuard (base byte cap : Int)
    (lo : -(2^63) ≤ base) (hi : base < 2^63)
    (small : 0 ≤ byte ∧ byte < 256) (limit : cap ≤ 2^29) :
    ((base + byte) % 2^64 < cap) ↔
    (-(2^63) ≤ base + byte ∧ base + byte < 2^63 ∧
      0 ≤ base + byte ∧ base + byte < cap) := by
  omega

theorem immediate (n : Int) (lo : -128 ≤ n) (hi : n < 128) :
    (BitVec.ofInt 8 n).toInt = n :=
  BitVec.toInt_ofInt_eq_self (by decide) lo hi

/- A task scalar occupies eight bytes in a mapping of at most 512 MiB.
   Both x86 addressing forms sign-extend the encoded displacement. -/
theorem globalSlot (base off size : Int) (lo : 0 ≤ off)
    (fit : off + 8 ≤ size) (limit : size ≤ 2^29) :
    let disp := if off < 128 then (BitVec.ofInt 8 off).toInt
                else (BitVec.ofInt 32 off).toInt
    base + disp = base + off ∧ base ≤ base + disp ∧
    base + disp + 8 ≤ base + size := by
  dsimp only
  split
  · rw [immediate _ (by omega) (by omega)]
    omega
  · rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]
    omega

/- Negative displacements are in bytes. Each short instruction encodes a
   signed word offset from its own address, including the lower endpoint. -/
theorem branch19 (pc target delta : Int) (eq : target = pc + 4 * delta)
    (back : target < pc) (near : pc - 1048576 ≤ target) :
    pc + 4 * (BitVec.ofInt 19 delta).toInt = target := by
  rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega), eq]

theorem branch14 (pc target delta : Int) (eq : target = pc + 4 * delta)
    (back : target < pc) (near : pc - 32768 ≤ target) :
    pc + 4 * (BitVec.ofInt 14 delta).toInt = target := by
  rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega), eq]

theorem invert (skip : Bool) (next handler : Nat) :
    (if skip then next else handler) = (if !skip then handler else next) := by
  cases skip <;> rfl

theorem double (x : BitVec 64) : x + x = x <<< 1 := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_add, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq, Nat.mul_two]

/- A memory operand can still need the old register while the expression
   computes a new one. Early assignment is valid only for distinct slots. -/
def put (s : Nat → BitVec 64) (i : Nat) (x : BitVec 64) :=
  fun k => if k = i then x else s k

theorem independent (s mem : Nat → BitVec 64) (src dst idx : Nat)
    (op : BitVec 64 → BitVec 64 → BitVec 64) (distinct : idx ≠ dst) :
    let tmp := put s dst (s src <<< 1)
    put tmp dst (op (tmp dst) (mem (tmp idx).toNat)) =
      put s dst (op (s src + s src) (mem (s idx).toNat)) := by
  funext i
  by_cases h : i = dst <;> simp [put, h, distinct, double]

/- For d = 2^k-1, the shift and mask give n = hi*(d+1)+lo.
   The unsigned guard hi < d makes a single subtraction sufficient. -/
theorem maskRemainder (hi lo d : Nat) (small : hi < d) (low : lo ≤ d)
    (width : d < 2^31) :
    hi + lo < 2^32 ∧
    (hi * (d + 1) + lo) % d = if hi + lo < d then hi + lo else hi + lo - d := by
  constructor
  · omega
  rw [Nat.mul_add, Nat.mul_one, Nat.add_assoc, Nat.add_comm (hi * d), Nat.add_mul_mod_self_right]
  split
  · exact Nat.mod_eq_of_lt (by omega)
  · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]

/- Both MOV and the shorter AND sign-extend the same 32-bit literal. -/
theorem signedMask (x : BitVec 64) (n : Int) (lo : -(2^31) ≤ n) (hi : n < 2^31) :
    x &&& BitVec.ofInt 64 (BitVec.ofInt 32 n).toInt = x &&& BitVec.ofInt 64 n := by
  rw [BitVec.toInt_ofInt_eq_self (by decide) lo hi]

/- The shift runs on the right scratch register. The binary operation
   still sees the original left value and the shifted right operand. -/
theorem pairedShift (s : Nat → BitVec 64) (src left right : Nat)
    (shift : BitVec 64 → BitVec 64) (op : BitVec 64 → BitVec 64 → BitVec 64)
    (distinct : left ≠ right) :
    let read := put s right (s src)
    let shifted := put read right (shift (read right))
    op (shifted left) (shifted right) = op (s left) (shift (s src)) := by
  simp [put,distinct]

/- Pushing left to right and popping into the argument registers
   in reverse order delivers the original values and restores the
   caller's stack. Values here have already been evaluated. -/
theorem sliceArguments (xs stack : List (BitVec 64)) :
    let pushed := xs.foldl (fun s x => x :: s) stack
    (pushed.take xs.length).reverse = xs ∧ pushed.drop xs.length = stack := by
  have writes (ys s : List (BitVec 64)) :
      ys.foldl (fun st x => x :: st) s = ys.reverse ++ s := by
    induction ys generalizing s with
    | nil => rfl
    | cons x ys ih => simp [ih]
  dsimp only
  rw [writes]
  have h : xs.reverse.length = xs.length := List.length_reverse
  rw [← h, List.take_left, List.drop_left, List.reverse_reverse]
  exact ⟨rfl,rfl⟩

/- A nonnegative signed 32-bit push agrees with a zero-extending
   register write. Negative arguments stay on the original path. -/
theorem sliceConstant (n : Nat) (limit : n < 2^31) :
    (BitVec.ofInt 32 n).toInt = ((BitVec.ofNat 32 n).toNat : Int) := by
  rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega),
      BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega)]

/- Both displacement forms name the same address, including -128. -/
theorem sliceSlot (base n : Int) (lo : -128 ≤ n) (hi : n < 128) :
    base + (BitVec.ofInt 8 n).toInt = base + (BitVec.ofInt 32 n).toInt := by
  rw [immediate n lo hi, BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]

/- The deferred store marker has bit 32 set above the untouched
   displacement. It is disjoint from zero and all signed mirror slots. -/
theorem frameTag (d : Int) (lo : -(2^31) ≤ d) (hi : d < 2^31) :
    let bits := BitVec.ofInt 32 d
    let tag := 2^32 + bits.toNat
    6 < tag ∧ tag < 2^33 ∧ (BitVec.ofNat 32 tag).toInt = d := by
  dsimp only
  have bound := (BitVec.ofInt 32 d).isLt
  have eq : BitVec.ofNat 32 (2^32 + (BitVec.ofInt 32 d).toNat) = BitVec.ofInt 32 d := by
    apply BitVec.eq_of_toNat_eq
    rw [BitVec.toNat_ofNat,Nat.add_mod_left,Nat.mod_eq_of_lt bound]
  rw [eq,BitVec.toInt_ofInt_eq_self (by decide) lo hi]
  omega

/- A completed right-hand side preserves its caller's frame slot.
   If it fails there is no destination check on either path. -/
def storeIndex (idx : BitVec 64) (cap : Nat) (rhs : Option (BitVec 64)) :=
  rhs.bind fun v => if idx.toNat < cap then some (idx,v) else none

theorem deferredIndex (before after : Int → BitVec 64) (base d : Int) (cap : Nat)
    (lo : -128 ≤ d) (hi : d < 128) (rhs : Option (BitVec 64))
    (stable : rhs ≠ none → before (base+d) = after (base+d)) :
    storeIndex (before (base+d)) cap rhs =
      storeIndex (after (base + (BitVec.ofInt 8 d).toInt)) cap rhs := by
  rw [immediate _ lo hi]
  cases rhs with
  | none => rfl
  | some v => rw [stable (by simp)]
end Optimized
