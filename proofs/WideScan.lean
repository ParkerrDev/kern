import Init

namespace WideScan

/- Regions use offsets in the already validated slice. A group of four
   32-byte comparisons contributes at most four hits per byte lane. -/
def groups (n : Nat) := min 63 (n / 128)

theorem progress (n : Nat) (enough : 128 ≤ n) :
    0 < groups n ∧ 128 * groups n ≤ n ∧ n - 128 * groups n < n := by
  unfold groups
  constructor
  · omega
  constructor <;> omega

theorem lane (n a b : Nat) (left : a ≤ 2 * groups n) (right : b ≤ 2 * groups n) :
    a + b < 256 := by
  unfold groups at *
  omega

theorem stripe (n group vec byte : Nat) (g : group < groups n)
    (v : vec < 4) (b : byte < 32) : group * 128 + vec * 32 + byte < n := by
  unfold groups at *
  omega

theorem remainder (n : Nat) (last : n < 8064) : n - 128 * groups n < 128 := by
  unfold groups
  omega

/- The exclusive end of legal starts leaves exactly width bytes for
   the last candidate. The first, middle and last tests are necessary
   for a match. A successful mask can still require scalar verification. -/
def occurs (hay needle : Nat → UInt8) (start width : Nat) :=
  ∀ j, j < width → hay (start+j) = needle j

def passes (hay needle : Nat → UInt8) (start width : Nat) :=
  hay start = needle 0 ∧ hay (start + width/2) = needle (width/2) ∧
  hay (start + (width-1)) = needle (width-1)

theorem loads (n pos width lane index : Nat) (fits : width ≤ n)
    (window : pos+32 ≤ n-width+1) (l : lane < 32) (j : index < width) :
    pos+lane+index < n := by omega

theorem necessary {hay needle : Nat → UInt8} {pos width : Nat} (w : 0 < width)
    (hit : occurs hay needle pos width) : passes hay needle pos width := by
  exact ⟨hit 0 w, hit (width/2) (by omega), hit (width-1) (by omega)⟩

theorem short {hay needle : Nat → UInt8} {pos width : Nat} (tiny : width ≤ 3)
    (mask : passes hay needle pos width) : occurs hay needle pos width := by
  intro j valid
  rcases mask with ⟨first,middle,last⟩
  have cases : j = 0 ∨ j = width/2 ∨ j = width-1 := by omega
  rcases cases with h | h | h
  · rw [h, Nat.add_zero]
    exact first
  · rw [h]
    exact middle
  · rw [h]
    exact last

theorem skip {hay needle : Nat → UInt8} {pos width lanes : Nat} (w : 0 < width)
    (clear : ∀ j, j < lanes → ¬ passes hay needle (pos+j) width) :
    ∀ j, j < lanes → ¬ occurs hay needle (pos+j) width := by
  intro j earlier hit
  exact clear j earlier (necessary w hit)

theorem rebase (limit pos lane : Nat) (fits : pos+32 ≤ limit) (bit : lane < 32) :
    (limit-32)+16 = limit-16 ∧ pos+lane+1 ≤ limit := by
  constructor <;> omega

end WideScan
