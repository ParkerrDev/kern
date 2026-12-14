import WordStack
open Kern.WordReplay Kern.WordProof
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000
def source : Bytes := [115, 112, 101, 99, 40, 97, 44, 98, 44, 109, 41, 32, 61, 32, 111, 117, 116, 61, 61, 98, 120, 111, 114, 40, 98, 44, 98, 105, 116, 40, 98, 120, 111, 114, 40, 97, 44, 98, 41, 44, 109, 41, 41, 10]
def names : List Bytes := [[97], [98], [109]]
def rule : Term 3 := (.bxor (.arg 1) (.band (.bxor (.arg 0) (.arg 1)) (.arg 2)))
def image0 : Bytes := [75, 80, 77, 49, 62, 0, 0, 0, 3, 0, 0, 0, 32, 0, 0, 0, 108, 0, 0, 0, 0, 0, 0, 0, 104, 1, 0, 0, 0, 0, 0, 0, 85, 72, 137, 229, 72, 129, 236, 0, 0, 0, 0, 72, 139, 133, 32, 0, 0, 0, 80, 72, 139, 133, 16, 0, 0, 0, 72, 137, 193, 88, 72, 33, 200, 80, 72, 139, 133, 24, 0, 0, 0, 80, 72, 139, 133, 16, 0, 0, 0, 72, 247, 208, 72, 137, 193, 88, 72, 33, 200, 72, 137, 193, 88, 72, 9, 200, 201, 195, 75, 82, 78, 49, 89, 80, 57, 236]
def body0 : Term 3 := (.bor (.band (.arg 0) (.arg 2)) (.band (.arg 1) (.bnot (.arg 2))))
theorem checked0 : Certified .x86 image0 source names body0 rule := by
  apply certify
  · decide +kernel
  · decide +kernel
  · decide +kernel
#print axioms checked0
theorem stack0 : Slop.WordStack.Secured .x86 image0 source names body0 rule :=
  Slop.WordStack.certifyStack checked0 (by decide +kernel) (by decide +kernel)
#print axioms stack0
def image1 : Bytes := [75, 80, 77, 49, 183, 0, 0, 0, 3, 0, 0, 0, 32, 0, 0, 0, 168, 0, 0, 0, 0, 0, 0, 0, 104, 1, 0, 0, 0, 0, 0, 0, 157, 123, 191, 169, 253, 3, 28, 170, 2, 0, 128, 210, 156, 15, 2, 203, 130, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 138, 128, 143, 31, 248, 98, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 128, 143, 31, 248, 66, 0, 128, 210, 162, 15, 2, 139, 64, 0, 64, 249, 224, 3, 32, 170, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 138, 225, 3, 0, 170, 128, 135, 64, 248, 0, 0, 1, 170, 252, 3, 29, 170, 157, 123, 193, 168, 192, 3, 95, 214, 75, 82, 78, 49, 110, 102, 76, 71]
def body1 : Term 3 := (.bor (.band (.arg 0) (.arg 2)) (.band (.arg 1) (.bnot (.arg 2))))
theorem checked1 : Certified .arm image1 source names body1 rule := by
  apply certify
  · decide +kernel
  · decide +kernel
  · decide +kernel
#print axioms checked1
theorem stack1 : Slop.WordStack.Secured .arm image1 source names body1 rule :=
  Slop.WordStack.certifyStack checked1 (by decide +kernel) (by decide +kernel)
#print axioms stack1
