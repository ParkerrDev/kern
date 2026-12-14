import Std

/- Model both implementations on the same input bytes. A four-bit index
   bounds each lookup to the 16 words in crc-nibble.inc. -/
namespace Checksum

abbrev Word := BitVec 32

def bit (s : Word) : Word :=
  (s >>> 1) ^^^ (if s.getLsbD 0 then 0x82f63b78 else 0)

def four (s : Word) := bit (bit (bit (bit s)))

def entry (i : BitVec 4) : Word :=
  if i == 0 then 0x00000000 else
  if i == 1 then 0x105ec76f else
  if i == 2 then 0x20bd8ede else
  if i == 3 then 0x30e349b1 else
  if i == 4 then 0x417b1dbc else
  if i == 5 then 0x5125dad3 else
  if i == 6 then 0x61c69362 else
  if i == 7 then 0x7198540d else
  if i == 8 then 0x82f63b78 else
  if i == 9 then 0x92a8fc17 else
  if i == 10 then 0xa24bb5a6 else
  if i == 11 then 0xb21572c9 else
  if i == 12 then 0xc38d26c4 else
  if i == 13 then 0xd3d3e1ab else
  if i == 14 then 0xe330a81a else
  0xf36e6f75

def nibble (s : Word) := (s >>> 4) ^^^ entry (s.truncate 4)

private theorem linear (s t : Word) : bit (s ^^^ t) = bit s ^^^ bit t := by
  apply BitVec.eq_of_getLsbD_eq
  intro n _
  cases hs : s[0] <;> cases ht : t[0] <;> simp [bit, hs, ht]
  all_goals cases t.getLsbD (1 + n) <;> cases (0x82f63b78#32).getLsbD n <;> decide

private theorem parts (s : Word) :
    s = (s >>> 4 <<< 4) ^^^ (s.truncate 4).zeroExtend 32 := by
  apply BitVec.eq_of_getLsbD_eq
  intro n hn
  by_cases h : n < 4
  · simp [BitVec.truncate, hn, h]
  · simp [BitVec.truncate, hn, h, show 4 + (n - 4) = n by omega]

private theorem down (s : Word) (k : Nat) (h : k < 4) :
    bit (s >>> 4 <<< (k+1)) = (s >>> 4 <<< k) := by
  apply BitVec.eq_of_getLsbD_eq
  intro n hn
  by_cases g : n < k
  · simp [bit, show 1+n<k+1 by omega, g]
  · simp [bit, hn, g, show ¬1+n<k+1 by omega, show 1+n-(k+1)=n-k by omega]
    intro top
    by_cases last : 1 + n < 32
    · exact last
    simp [BitVec.getLsbD_of_ge s (4 + (n - k)) (by omega)] at top

private theorem entries : ∀ i : BitVec 4, entry i = four (i.zeroExtend 32) := by decide

theorem nibble_eq (s : Word) : nibble s = four s := by
  have split : four s = four ((s >>> 4 <<< 4) ^^^ (s.truncate 4).zeroExtend 32) :=
    congrArg four (parts s)
  rw [split]
  simp only [nibble, entries, four, linear, down s 3 (by decide), down s 2 (by decide),
             down s 1 (by decide), down s 0 (by decide), BitVec.shiftLeft_zero]

def original (s : Word) (b : UInt8) := four (four (s ^^^ b.toBitVec.zeroExtend 32))
def revised (s : Word) (b : UInt8) := nibble (nibble (s ^^^ b.toBitVec.zeroExtend 32))

theorem byte_eq (s : Word) (b : UInt8) : revised s b = original s b := by
  simp only [revised, original, nibble_eq]

theorem same_result (bytes : List UInt8) :
    ~~~(bytes.foldl revised 0xffffffff) = ~~~(bytes.foldl original 0xffffffff) := by
  rw [show revised = original from funext fun s => funext (byte_eq s)]

end Checksum

#print axioms Checksum.same_result
