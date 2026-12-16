import Init

namespace CallRegisters

abbrev Word := BitVec 64
abbrev Bank := Nat → Word

/- Slots below the watermark are the caller's register homes. The rest
   of the private frame holds spilled locals. The callee may replace
   every volatile register. It cannot write the caller's frame. -/
def transfer (n : Nat) (source dest : Bank) : Bank :=
  fun i => if i < n then source i else dest i

theorem restore (n i : Nat) (locals frame clobbered : Bank) (live : i < n) :
    transfer n (transfer n locals frame) clobbered i = locals i := by
  simp [transfer, live]

theorem untouched (n i : Nat) (locals frame : Bank) (spilled : n ≤ i) :
    transfer n locals frame i = frame i := by
  simp [transfer, Nat.not_lt.mpr spilled]

theorem nested (n i : Nat) (before frame inner outer : Bank) (live : i < n) :
    let first := transfer n (transfer n before frame) inner
    transfer n (transfer n first frame) outer i = before i := by
  simp [transfer, live]

theorem homes (n i bytes : Nat) (count : n ≤ bytes / 8) (limit : n ≤ 10)
    (live : i < n) : 8*(i+1) ≤ bytes ∧ 8*(i+1) ≤ 80 := by omega

theorem distinct (i j : Nat) (h : i ≠ j) : 8*(i+1) ≠ 8*(j+1) := by omega

/- A guard on an unsigned subscript excludes both signed extremes.
   The compiler forgets the certificate when updating the index. -/
theorem safeStep (i : Word) (cap : Nat) (size : cap ≤ 2^29) (valid : i.toNat < cap) :
    ¬ i.saddOverflow 1 ∧ ¬ i.ssubOverflow 1 := by
  simp [BitVec.saddOverflow, BitVec.ssubOverflow, BitVec.toInt_eq_toNat_cond]
  split <;> omega

theorem wider (i : Word) (a b : Nat) (small : a ≤ b) (ok : i.toNat < a) :
    i.toNat < b := Nat.lt_of_lt_of_le ok small

/- The completed RHS provides the observable trace even on failure.
   The saved-index code captures a value before running the RHS. -/
def store (i : Word) (cap : Nat) (rhs : List Nat × Option Word) :=
  (rhs.1, if i.toNat < cap then rhs.2 else none)

theorem delayed (n i cap : Nat) (locals frame clobbered : Bank) (live : i < n)
    (rhs : List Nat × Option Word) :
    store (transfer n (transfer n locals frame) clobbered i) cap rhs =
    store (locals i) cap rhs := by rw [restore n i locals frame clobbered live]

theorem rejected (i : Word) (cap : Nat) (bad : cap ≤ i.toNat)
    (rhs : List Nat × Option Word) : store i cap rhs = (rhs.1, none) := by
  simp [store, Nat.not_lt.mpr bad]

/- A successful guard makes the hardware's masked bit number exact. -/
theorem count (n : Word) (valid : n.toNat < 64) : n.toNat % 64 = n.toNat :=
  Nat.mod_eq_of_lt valid

theorem bitTest (v n : Word) (valid : n.toNat < 64) :
    ((v >>> n.toNat) &&& 1) =
      (if v.getLsbD (n.toNat % 64) then (1 : Word) else 0) := by
  rw [count n valid]
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  cases i with
  | zero => split <;> simp_all
  | succ i => split <;> simp [BitVec.getLsbD_ushiftRight]

/- The argv path uses the first six slots only. Successful calls may
   replace every volatile register. A trapping adapter has no successor.
   The entry stack uses slot nine in the extended x86 bank. -/
def afterIO (slots : Nat) (before frame scratch : Bank) (result : Option Word) :=
  result.map fun value =>
    (value, transfer (min slots 6) (transfer (min slots 6) before frame) scratch)

theorem ioSuccess (slots i : Nat) (before frame scratch : Bank) (value : Word)
    (live : i < slots) (bank : i < 6) :
    (afterIO slots before frame scratch (some value)).map (fun p => (p.1, p.2 i)) =
      some (value, before i) := by
  have h : i < min slots 6 := Nat.lt_min.mpr ⟨live, bank⟩
  simp [afterIO, transfer, h]

theorem ioTrap (slots : Nat) (before frame scratch : Bank) :
    afterIO slots before frame scratch none = none := rfl

theorem entryStack (slots : Nat) (before frame scratch : Bank) :
    transfer (min slots 6) (transfer (min slots 6) before frame) scratch 9 = scratch 9 := by
  apply untouched
  omega

end CallRegisters
