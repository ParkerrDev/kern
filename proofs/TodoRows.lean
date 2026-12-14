import ByteCopy
import Todo

/- Each 16-byte Row in state.kn consists of two little-endian u32 fields
   and an i64 timestamp. Model the timestamp as eight opaque bytes. -/
namespace Kern.Todo
open ByteCopy

abbrev Bytes := Fin 16 → BitVec 8

def record (m : Memory) (base i : Nat) : Bytes :=
  fun j => m (base + i * 16 + j.val)

def represents (b : Bytes) (r : Row) : Prop :=
  let id := (b 0).toNat + 256 * ((b 1).toNat + 256 * ((b 2).toNat + 256 * (b 3).toNat))
  let mark := (b 4).toNat + 256 * ((b 5).toNat + 256 * ((b 6).toNat + 256 * (b 7).toNat))
  id = r.key ∧ mark = r.checked.toNat

def stored (m : Memory) (base : Nat) (rows : List Row) : Prop :=
  ∀ i, i < rows.length → ∃ r, rows[i]? = some r ∧ represents (record m base i) r

/- The length argument n to remove_row is already the new count. -/
def shift (m : Memory) (base i n : Nat) :=
  move m (base + i * 16) (base + (i+1) * 16) ((n-i) * 16)

theorem shift_bytes (m : Memory) (base i n j : Nat) (inRange : j < n) :
    record (shift m base i n) base j = record m base (if j < i then j else j+1) := by
  funext k
  have hk := k.isLt
  simp only [record, shift, move]
  split <;> split <;> first | omega | rfl | congr 1 <;> omega

theorem shift_stored (m : Memory) (base : Nat) (xs ys : List Row) (r : Row)
    (before : stored m base (xs ++ r :: ys)) :
    stored (shift m base xs.length (xs ++ ys).length) base (xs ++ ys) := by
  intro j hj
  rw [shift_bytes _ _ _ _ _ hj]
  simp only [List.length_append] at hj
  split
  next h =>
    rw [List.getElem?_append_left h]
    have same := before j (by simp; omega)
    rwa [List.getElem?_append_left h] at same
  next h =>
    have same := before (j+1) (by simp; omega)
    rw [List.getElem?_append_right (by omega : xs.length ≤ j+1),
        show j+1-xs.length = j-xs.length+1 by omega, List.getElem?_cons_succ] at same
    rw [List.getElem?_append_right (by omega : xs.length ≤ j)]
    exact same

/- Every reachable removal fits the allocation. Any increasing schedule
   that reads each block before writing it implements the same list edit. -/
theorem remove_rows (m : Memory) (base : Nat) (xs ys : List Row) (k n d serial : Nat)
    (bit : Bool) (h : History initial ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩)
    (before : stored m base (xs ++ ⟨k, bit⟩ :: ys))
    (parts : List Nat) (size : parts.sum = (n - 1 - xs.length) * 16) :
    xs.length ≤ n-1 ∧ (xs.length+1)*16 + parts.sum ≤ 65536*16 ∧
    stored (low m (base + xs.length*16) (base + (xs.length+1)*16) parts) base (xs ++ ys) ∧
    Valid ⟨xs ++ ys, n-1, d - bit.toNat, serial⟩ := by
  have count := (all_histories h).count
  have cap : n ≤ 65536 := (all_histories h).capacity
  simp only [List.length_append, List.length_cons] at count
  refine ⟨by omega, by omega, ?_, all_histories (.step h (.remove xs ys k n d serial bit))⟩
  rw [increasing _ _ _ _ (by omega), size, show n - 1 = (xs ++ ys).length by simp; omega]
  exact shift_stored m base xs ys _ before

#print axioms shift_bytes
#print axioms shift_stored
#print axioms remove_rows
end Kern.Todo
