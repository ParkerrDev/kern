import ArithmeticStack
open Kern.ArithmeticReplay
open Kern.WordReplay (Bytes)
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def source : Bytes := [115, 112, 101, 99, 40, 97, 44, 98, 44, 99, 41, 32, 61, 32, 111, 117, 116, 32, 61, 61, 32, 105, 110, 116, 40, 97, 60, 61, 98, 60, 61, 99, 41, 10]
def names : List Bytes := [[97], [98], [99]]
def rule : Rule := (.answer (.between (.var 0) (.var 1) (.var 2)))
attribute [local simp] rule runs pushes step write result eval fits meaningful defined
theorem specification : describes source names rule = true := by decide +kernel
def body0 : Code := (.step (.arg 0) (.step (.save) (.step (.arg 1) (.step (.swap) (.step (.compare .le) (.branch (.step (.middle) (.step (.save) (.step (.arg 2) (.step (.swap) (.step (.compare .le) .done))))) .done .done))))))
theorem correct0 : Correct 3 0 body0 rule := by
  intro args a b domain ha hb
  have h0 := domain 0 (by decide)
  have h1 := domain 1 (by decide)
  have h2 := domain 2 (by decide)
  simp [body0] at *
  all_goals try simp [selectIf]
  all_goals repeat' split
  all_goals omega
def image0 : Bytes := [75, 80, 77, 49, 62, 0, 0, 0, 3, 0, 0, 0, 32, 0, 0, 0, 114, 0, 0, 0, 0, 0, 0, 0, 96, 1, 0, 0, 0, 0, 0, 0, 85, 72, 137, 229, 72, 129, 236, 0, 0, 0, 0, 72, 139, 133, 32, 0, 0, 0, 80, 72, 139, 133, 24, 0, 0, 0, 72, 137, 193, 88, 72, 57, 200, 15, 158, 192, 15, 182, 192, 72, 133, 192, 15, 132, 24, 0, 0, 0, 72, 137, 200, 80, 72, 139, 133, 16, 0, 0, 0, 72, 137, 193, 88, 72, 57, 200, 15, 158, 192, 15, 182, 192, 201, 195, 75, 82, 78, 49, 118, 253, 196, 150]
theorem checked0 : Certified .x86 image0 source names 0 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked0
theorem stack0 : Slop.ArithmeticStack.Secured .x86 image0 source names 0 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked0 (by decide +kernel)
#print axioms stack0
def image1 : Bytes := [75, 80, 77, 49, 183, 0, 0, 0, 3, 0, 0, 0, 32, 0, 0, 0, 160, 0, 0, 0, 0, 0, 0, 0, 96, 1, 0, 0, 0, 0, 0, 0, 157, 123, 191, 169, 253, 3, 28, 170, 2, 0, 128, 210, 156, 15, 2, 203, 130, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 98, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 224, 199, 159, 154, 31, 0, 0, 241, 65, 0, 0, 84, 10, 0, 0, 20, 224, 3, 1, 170, 128, 143, 31, 248, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 224, 199, 159, 154, 252, 3, 29, 170, 157, 123, 193, 168, 192, 3, 95, 214, 75, 82, 78, 49, 64, 136, 106, 217]
theorem checked1 : Certified .arm image1 source names 0 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked1
theorem stack1 : Slop.ArithmeticStack.Secured .arm image1 source names 0 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked1 (by decide +kernel)
#print axioms stack1
