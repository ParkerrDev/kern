import ArithmeticStack
open Kern.ArithmeticReplay
open Kern.WordReplay (Bytes)
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def source : Bytes := [115, 112, 101, 99, 40, 99, 117, 114, 114, 101, 110, 116, 44, 112, 114, 101, 118, 105, 111, 117, 115, 41, 32, 61, 32, 123, 10, 32, 32, 108, 101, 116, 32, 104, 32, 61, 32, 49, 56, 52, 52, 54, 55, 52, 52, 48, 55, 51, 55, 48, 57, 53, 53, 49, 54, 49, 59, 10, 32, 32, 111, 117, 116, 32, 61, 61, 32, 51, 42, 99, 108, 97, 109, 112, 40, 99, 117, 114, 114, 101, 110, 116, 44, 45, 104, 44, 104, 41, 45, 50, 42, 99, 108, 97, 109, 112, 40, 112, 114, 101, 118, 105, 111, 117, 115, 44, 45, 104, 44, 104, 41, 10, 125, 10]
def names : List Bytes := [[99, 117, 114, 114, 101, 110, 116], [112, 114, 101, 118, 105, 111, 117, 115]]
def rule : Rule := (.bind [104] (.num 1844674407370955161) (.answer (.sub (.mul (.num 3) (.clamp (.var 0) (.neg (.var 2)) (.var 2))) (.mul (.num 2) (.clamp (.var 1) (.neg (.var 2)) (.var 2))))))
attribute [local simp] rule runs pushes step write result eval fits meaningful defined
theorem specification : describes source names rule = true := by decide +kernel
def body0 : Code := (.step (.lit (1844674407370955161)) (.step (.store 0) (.step (.arg 0) (.step (.save) (.step (.load 0) (.step (.neg) (.step (.swap) (.step (.max) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.min) (.step (.store 1) (.step (.arg 1) (.step (.save) (.step (.load 0) (.step (.neg) (.step (.swap) (.step (.max) (.step (.save) (.step (.load 0) (.step (.swap) (.step (.min) (.step (.store 2) (.step (.load 1) (.step (.save) (.step (.load 2) (.step (.swap) (.step (.sub) (.step (.store 3) (.step (.load 1) (.step (.save) (.step (.load 3) (.step (.save) (.step (.lit (2)) (.step (.swap) (.step (.mul) (.step (.swap) (.step (.add) .done)))))))))))))))))))))))))))))))))))))))
theorem correct0 : Correct 2 4 body0 rule := by
  intro args a b domain ha hb
  have h0 := domain 0 (by decide)
  have h1 := domain 1 (by decide)
  simp [body0] at *
  all_goals try simp [selectIf]
  all_goals repeat' split
  all_goals omega
def image0 : Bytes := [75, 80, 77, 49, 62, 0, 0, 0, 2, 0, 0, 0, 32, 0, 0, 0, 247, 0, 0, 0, 0, 0, 0, 0, 168, 1, 0, 0, 0, 0, 0, 0, 85, 72, 137, 229, 72, 129, 236, 32, 0, 0, 0, 72, 184, 153, 153, 153, 153, 153, 153, 153, 25, 72, 137, 133, 248, 255, 255, 255, 72, 139, 133, 24, 0, 0, 0, 80, 72, 139, 133, 248, 255, 255, 255, 72, 247, 216, 72, 137, 193, 88, 72, 57, 200, 72, 15, 76, 193, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 57, 200, 72, 15, 79, 193, 72, 137, 133, 240, 255, 255, 255, 72, 139, 133, 16, 0, 0, 0, 80, 72, 139, 133, 248, 255, 255, 255, 72, 247, 216, 72, 137, 193, 88, 72, 57, 200, 72, 15, 76, 193, 80, 72, 139, 133, 248, 255, 255, 255, 72, 137, 193, 88, 72, 57, 200, 72, 15, 79, 193, 72, 137, 133, 232, 255, 255, 255, 72, 139, 133, 240, 255, 255, 255, 80, 72, 139, 133, 232, 255, 255, 255, 72, 137, 193, 88, 72, 41, 200, 72, 137, 133, 224, 255, 255, 255, 72, 139, 133, 240, 255, 255, 255, 80, 72, 139, 133, 224, 255, 255, 255, 80, 72, 199, 192, 2, 0, 0, 0, 72, 137, 193, 88, 72, 15, 175, 193, 72, 137, 193, 88, 72, 1, 200, 201, 195, 75, 82, 78, 49, 24, 110, 147, 56]
theorem checked0 : Certified .x86 image0 source names 4 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked0
theorem stack0 : Slop.ArithmeticStack.Secured .x86 image0 source names 4 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked0 (by decide +kernel)
#print axioms stack0
def image1 : Bytes := [75, 80, 77, 49, 183, 0, 0, 0, 2, 0, 0, 0, 32, 0, 0, 0, 136, 1, 0, 0, 0, 0, 0, 0, 168, 1, 0, 0, 0, 0, 0, 0, 157, 123, 191, 169, 253, 3, 28, 170, 130, 0, 128, 210, 156, 15, 2, 203, 32, 51, 147, 210, 32, 51, 179, 242, 32, 51, 211, 242, 32, 51, 227, 242, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 0, 249, 98, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 224, 3, 0, 203, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 0, 160, 129, 154, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 0, 208, 129, 154, 66, 0, 128, 210, 162, 15, 2, 203, 64, 0, 0, 249, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 224, 3, 0, 203, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 0, 160, 129, 154, 128, 143, 31, 248, 34, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 31, 0, 1, 235, 0, 208, 129, 154, 98, 0, 128, 210, 162, 15, 2, 203, 64, 0, 0, 249, 66, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 128, 143, 31, 248, 98, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 203, 130, 0, 128, 210, 162, 15, 2, 203, 64, 0, 0, 249, 66, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 128, 143, 31, 248, 130, 0, 128, 210, 162, 15, 2, 203, 64, 0, 64, 249, 128, 143, 31, 248, 64, 0, 128, 210, 225, 3, 0, 170, 128, 135, 64, 248, 0, 124, 1, 155, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 139, 252, 3, 29, 170, 157, 123, 193, 168, 192, 3, 95, 214, 75, 82, 78, 49, 220, 91, 230, 68]
theorem checked1 : Certified .arm image1 source names 4 body0 rule :=
  ⟨by decide +kernel, specification, correct0⟩
#print axioms checked1
theorem stack1 : Slop.ArithmeticStack.Secured .arm image1 source names 4 body0 rule :=
  Slop.ArithmeticStack.certifyStack checked1 (by decide +kernel)
#print axioms stack1
