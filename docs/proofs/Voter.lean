import WordStack
open Kern.WordReplay Kern.WordProof
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def source : Bytes := [115, 112, 101, 99, 40, 120, 44, 121, 44, 122, 41, 32, 61, 32, 111, 117, 116, 61, 61, 98, 111, 114, 40, 98, 105, 116, 40, 120, 44, 121, 41, 44, 98, 111, 114, 40, 98, 105, 116, 40, 120, 44, 122, 41, 44, 98, 105, 116, 40, 121, 44, 122, 41, 41, 41, 10]
def names : List Bytes := [[120], [121], [122]]
def rule : Term 3 := (.bor (.band (.arg 0) (.arg 1)) (.bor (.band (.arg 0) (.arg 2)) (.band (.arg 1) (.arg 2))))
def image0 : Bytes := [75, 80, 77, 49, 62, 0, 0, 0, 3, 0, 0, 0, 32, 0, 0, 0, 120, 0, 0, 0, 0, 0, 0, 0, 112, 1, 0, 0, 0, 0, 0, 0, 85, 72, 137, 229, 72, 129, 236, 0, 0, 0, 0, 72, 139, 133, 32, 0, 0, 0, 80, 72, 139, 133, 24, 0, 0, 0, 72, 137, 193, 88, 72, 33, 200, 80, 72, 139, 133, 16, 0, 0, 0, 80, 72, 139, 133, 32, 0, 0, 0, 80, 72, 139, 133, 24, 0, 0, 0, 72, 137, 193, 88, 72, 49, 200, 72, 137, 193, 88, 72, 33, 200, 72, 137, 193, 88, 72, 9, 200, 201, 195, 75, 82, 78, 49, 198, 122, 7, 253]
def body0 : Term 3 := (.bor (.band (.arg 0) (.arg 1)) (.band (.arg 2) (.bxor (.arg 0) (.arg 1))))
theorem checked0 : Certified .x86 image0 source names body0 rule := by
  apply certify
  · decide +kernel
  · decide +kernel
  · decide +kernel
#print axioms checked0
theorem stack0 : Slop.WordStack.Secured .x86 image0 source names body0 rule :=
  Slop.WordStack.certifyStack checked0 (by decide +kernel) (by decide +kernel)
#print axioms stack0
def image1 : Bytes := [75, 80, 77, 49, 183, 0, 0, 0, 3, 0, 0, 0, 32, 0, 0, 0, 192, 0, 0, 0, 0, 0, 0, 0, 112, 1, 0, 0, 0, 0, 0, 0, 157, 123, 191, 169, 253, 3, 28, 170, 2, 0, 128, 210, 156, 15, 2, 203, 130, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 98, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 138, 128, 143, 31, 248, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 130, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 98, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 202, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 138, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 170, 252, 3, 29, 170, 157, 123, 193, 168, 192, 3, 95, 214, 75, 82, 78, 49, 145, 132, 220, 148]
def body1 : Term 3 := (.bor (.band (.arg 0) (.arg 1)) (.band (.arg 2) (.bxor (.arg 0) (.arg 1))))
theorem checked1 : Certified .arm image1 source names body1 rule := by
  apply certify
  · decide +kernel
  · decide +kernel
  · decide +kernel
#print axioms checked1
theorem stack1 : Slop.WordStack.Secured .arm image1 source names body1 rule :=
  Slop.WordStack.certifyStack checked1 (by decide +kernel) (by decide +kernel)
#print axioms stack1
