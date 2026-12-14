import Init

/- The frame recurrence and argument transfer in src/function.s. Arguments
   are evaluated before any store. The input list is in pop order, starting
   with the value still in the result register. Slots are measured in words
   relative to the saved frame pointer. Stack peaks are in bytes. -/
namespace TailCall

variable {α : Type}

def transfer (base : Nat) (frame : Nat → α) : List α → Nat → α
  | [] => frame
  | x :: xs => transfer (base+1) (fun i => if i = base then x else frame i) xs

theorem untouched (base : Nat) (frame : Nat → α) (args : List α) (i : Nat)
    (outside : i < base ∨ base + args.length ≤ i) :
    transfer base frame args i = frame i := by
  induction args generalizing base frame with
  | nil => rfl
  | cons a rest ih =>
    simp only [List.length_cons] at outside
    rw [transfer, ih _ _ (by omega), ite_eq_right (by omega)]

theorem copied (base : Nat) (frame : Nat → α) (args : List α)
    (i : Nat) (ok : i < args.length) :
    transfer base frame args (base+i) = args[i] := by
  induction args generalizing i base frame with
  | nil => simp at ok
  | cons a rest ih =>
    cases i with
    | zero =>
      rw [transfer, untouched _ _ _ _ (by omega)]
      simp
    | succ j =>
      simp only [List.length_cons] at ok
      rw [transfer, show base + j.succ = base + 1 + j by omega, ih _ _ _ (by omega)]
      rfl

theorem saved (frame : Nat → α) (args : List α) (slots : Nat)
    (fits : args.length ≤ slots) (i : Nat) (outside : i < 2 ∨ slots + 2 ≤ i) :
    transfer 2 frame args i = frame i :=
  untouched _ _ _ _ (by omega)

theorem arguments (frame : Nat → α) (values : List α) (i : Nat)
    (ok : i < values.length) :
    transfer 2 frame values.reverse (2+i) = values[values.length-1-i] := by
  rw [copied _ _ _ _ (by simp [ok]), List.getElem_reverse]

/- The AArch64 scaled displacement starts two slots above the frame.
   Adding the slot index must carry through bit 11. -/
theorem encoding (i : Nat) (ok : i < 32) :
    let instr := 0xf9000ba0 + i * 1024
    instr < 2^32 ∧ (instr / 1024 % 4096) * 8 = 16 + 8*i ∧ 16+8*i < 2^31 := by
  dsimp
  omega

def peak (own earlier last : Nat) (jump : Bool) : Nat :=
  if jump then max (own + earlier) last else own + max earlier last

/- Earlier and last are upper bounds of already checked callees.
   A nested call keeps the caller live. A jump restores both saved words
   before starting its target. -/
inductive Demand (own earlier last : Nat) (jump : Bool) : Nat → Prop where
  | localUse (n : Nat) (ok : n ≤ own) : Demand own earlier last jump n
  | nested (n m : Nat) (frame : n ≤ own) (callee : m ≤ earlier) :
      Demand own earlier last jump (n+m)
  | finalCall (n m : Nat) (frame : n ≤ own) (callee : m ≤ last) :
      Demand own earlier last jump (if jump then m else n+m)

theorem bound {own earlier last n : Nat} {jump : Bool}
    (use : Demand own earlier last jump n) : n ≤ peak own earlier last jump := by
  cases use <;> cases jump <;> simp [peak] <;> omega

theorem accepted {own earlier last n previous : Nat} {jump : Bool}
    (use : Demand own earlier last jump n)
    (ok : max previous (320 + peak own earlier last jump) ≤ 1048576) :
    previous ≤ 1048576 ∧ 320 + n ≤ 1048576 := by
  have := bound use
  omega

def chain : List Nat → Nat
  | [] => 0
  | own :: rest => peak own 0 (chain rest) true

theorem constant_stack (frames : List Nat) (budget : Nat) :
    chain frames ≤ budget ↔ ∀ f ∈ frames, f ≤ budget := by
  induction frames with
  | nil => simp [chain]
  | cons f fs ih => simp [chain, peak, Nat.max_le, ih]

#print axioms saved
#print axioms arguments
#print axioms encoding
#print axioms accepted
#print axioms constant_stack
end TailCall
