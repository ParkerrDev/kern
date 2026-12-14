import ArithmeticStack
open Kern.ArithmeticReplay
open Kern.WordReplay (Bytes)
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def source : Bytes := [115, 112, 101, 99, 40, 120, 41, 32, 61, 32, 123, 10, 32, 32, 108, 101, 116, 32, 104, 32, 61, 32, 52, 54, 49, 49, 54, 56, 54, 48, 49, 56, 52, 50, 55, 51, 56, 55, 57, 48, 52, 59, 10, 32, 32, 108, 101, 116, 32, 110, 32, 61, 32, 50, 42, 120, 43, 49, 59, 10, 32, 32, 111, 117, 116, 32, 61, 61, 32, 105, 102, 32, 120, 32, 60, 32, 45, 104, 32, 123, 32, 110, 43, 52, 42, 104, 32, 125, 32, 101, 108, 115, 101, 32, 123, 32, 105, 102, 32, 120, 32, 62, 61, 32, 104, 32, 123, 32, 110, 45, 52, 42, 104, 32, 125, 32, 101, 108, 115, 101, 32, 123, 32, 110, 32, 125, 32, 125, 10, 125, 10]
def names : List Bytes := [[120]]
def rule : Rule := (.bind [104] (.num 4611686018427387904) (.bind [110] (.add (.mul (.num 2) (.var 0)) (.num 1)) (.answer (.choose .lt (.var 0) (.neg (.var 1)) (.add (.var 2) (.mul (.num 4) (.var 1))) (.choose .ge (.var 0) (.var 1) (.sub (.var 2) (.mul (.num 4) (.var 1))) (.var 2))))))
attribute [local simp] rule runs pushes step write result eval fits meaningful defined
theorem specification : describes source names rule = true := by decide +kernel
def body0 : Code := (.step (.lit (4611686018427387904)) (.step (.store 0) (.step (.arg 0) (.step (.save) (.step (.load 0) (.step (.neg) (.step (.swap) (.step (.compare .lt) (.branch (.step (.arg 0) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.add) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.add) .done))))))))) (.step (.arg 0) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.compare .ge) (.branch (.step (.arg 0) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.sub) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.sub) .done))))))))) (.step (.arg 0) .done) .done)))))) (.step (.store 1) (.step (.load 1) (.step (.twice) (.step (.inc) .done)))))))))))))
theorem correct0 : Correct 1 2 body0 rule := by
  intro args a b domain ha hb
  have h0 := domain 0 (by decide)
  simp [body0] at *
  all_goals try simp [selectIf]
  all_goals repeat' split
  all_goals omega
def image0 : Bytes := [75, 80, 77, 49, 62, 0, 0, 0, 1, 0, 0, 0, 32, 0, 0, 0, 2, 1, 0, 0, 0, 0, 0, 0, 144, 1, 0, 0, 0, 0, 0, 0, 85, 72, 137, 229, 72, 129, 236, 16, 0, 0, 0, 72, 184, 0, 0, 0, 0, 0, 0, 0, 64, 72, 137, 133, 248, 255, 255, 255, 72, 139, 133, 16, 0, 0, 0, 80, 72, 139, 133, 248, 255, 255, 255, 72, 247, 216, 72, 137, 193, 88, 72, 57, 200, 15, 156, 192, 15, 182, 192, 72, 133, 192, 15, 132, 42, 0, 0, 0, 72, 139, 133, 16, 0, 0, 0, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 1, 200, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 1, 200, 233, 86, 0, 0, 0, 72, 139, 133, 16, 0, 0, 0, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 57, 200, 15, 157, 192, 15, 182, 192, 72, 133, 192, 15, 132, 42, 0, 0, 0, 72, 139, 133, 16, 0, 0, 0, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 41, 200, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 41, 200, 233, 7, 0, 0, 0, 72, 139, 133, 16, 0, 0, 0, 72, 137, 133, 240, 255, 255, 255, 72, 139, 133, 240, 255, 255, 255, 72, 1, 192, 72, 255, 192, 201, 195, 75, 82, 78, 49, 111, 104, 150, 158]
theorem checked0 : Certified .x86 image0 source names 2 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked0
theorem stack0 : Slop.ArithmeticStack.Secured .x86 image0 source names 2 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked0 (by decide +kernel)
#print axioms stack0
def image1 : Bytes := [75, 80, 77, 49, 183, 0, 0, 0, 1, 0, 0, 0, 32, 0, 0, 0, 144, 1, 0, 0, 0, 0, 0, 0, 144, 1, 0, 0, 0, 0, 0, 0, 157, 123, 191, 169, 253, 3, 28, 170, 66, 0, 128, 210, 156, 15, 2, 203, 0, 0, 128, 210, 0, 0, 160, 242, 0, 0, 192, 242, 0, 0, 232, 242, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 0, 249, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 224, 3, 0, 203, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 224, 167, 159, 154, 31, 0, 0, 241, 65, 0, 0, 84, 19, 0, 0, 20, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 139, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 139, 36, 0, 0, 20, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 224, 183, 159, 154, 31, 0, 0, 241, 65, 0, 0, 84, 19, 0, 0, 20, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 203, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 203, 4, 0, 0, 20, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 66, 0, 128, 210, 162, 15, 2, 203, 64, 0, 0, 249, 66, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 0, 0, 0, 139, 0, 4, 0, 145, 252, 3, 29, 170, 157, 123, 193, 168, 192, 3, 95, 214, 75, 82, 78, 49, 51, 231, 4, 150]
theorem checked1 : Certified .arm image1 source names 2 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked1
theorem stack1 : Slop.ArithmeticStack.Secured .arm image1 source names 2 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked1 (by decide +kernel)
#print axioms stack1
