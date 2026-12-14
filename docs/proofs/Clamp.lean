import ArithmeticStack
open Kern.ArithmeticReplay
open Kern.WordReplay (Bytes)
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def source : Bytes := [115, 112, 101, 99, 40, 120, 41, 32, 61, 32, 111, 117, 116, 32, 61, 61, 32, 99, 108, 97, 109, 112, 40, 120, 44, 48, 44, 49, 48, 48, 41, 10]
def names : List Bytes := [[120]]
def rule : Rule := (.answer (.clamp (.var 0) (.num 0) (.num 100)))
attribute [local simp] rule runs pushes step write result eval fits meaningful defined
theorem specification : describes source names rule = true := by decide +kernel
def body0 : Code := (.step (.arg 0) (.step (.save) (.step (.lit (0)) (.step (.swap) (.step (.max) (.step (.save) (.step (.lit (100)) (.step (.swap) (.step (.min) .done)))))))))
theorem correct0 : Correct 1 0 body0 rule := by
  intro args a b domain ha hb
  have h0 := domain 0 (by decide)
  simp [body0] at *
  all_goals try simp [selectIf]
  all_goals repeat' split
  all_goals omega
def image0 : Bytes := [75, 80, 77, 49, 62, 0, 0, 0, 1, 0, 0, 0, 32, 0, 0, 0, 98, 0, 0, 0, 0, 0, 0, 0, 96, 1, 0, 0, 0, 0, 0, 0, 85, 72, 137, 229, 72, 129, 236, 0, 0, 0, 0, 72, 139, 133, 16, 0, 0, 0, 80, 72, 199, 192, 0, 0, 0, 0, 72, 137, 193, 88, 72, 57, 200, 72, 15, 76, 193, 80, 72, 199, 192, 100, 0, 0, 0, 72, 137, 193, 88, 72, 57, 200, 72, 15, 79, 193, 201, 195, 75, 82, 78, 49, 84, 34, 93, 68]
theorem checked0 : Certified .x86 image0 source names 0 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked0
theorem stack0 : Slop.ArithmeticStack.Secured .x86 image0 source names 0 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked0 (by decide +kernel)
#print axioms stack0
def image1 : Bytes := [75, 80, 77, 49, 183, 0, 0, 0, 1, 0, 0, 0, 32, 0, 0, 0, 128, 0, 0, 0, 0, 0, 0, 0, 96, 1, 0, 0, 0, 0, 0, 0, 157, 123, 191, 169, 253, 3, 28, 170, 2, 0, 128, 210, 156, 15, 2, 203, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 0, 0, 128, 210, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 0, 160, 129, 154, 128, 143, 31, 248, 128, 12, 128, 210, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 0, 208, 129, 154, 252, 3, 29, 170, 157, 123, 193, 168, 192, 3, 95, 214, 75, 82, 78, 49, 66, 43, 140, 38]
theorem checked1 : Certified .arm image1 source names 0 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked1
theorem stack1 : Slop.ArithmeticStack.Secured .arm image1 source names 0 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked1 (by decide +kernel)
#print axioms stack1
