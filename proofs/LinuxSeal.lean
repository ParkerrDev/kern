import LinuxEntry
import Checksum
import StreamCRC
import WordReplay

/- Pure Linux images carry a little-endian CRC32C after the last
   payload byte. The payload includes the verifier and the KRN1 tag.
   The payload length is an external bound from the linked addresses. -/
namespace LinuxSeal
open Kern.WordReplay (Bytes crcByte shiftCRC le)
open Kern.BridgeCRC

/- The replay checker uses unbounded naturals, whereas the portable
   verification loops operate on 32-bit registers. -/
theorem one (s : State) : (portableStep s).toNat = shiftCRC s.toNat := by
  rw [mask_step]
  unfold step shiftCRC
  rw [Nat.add_zero]
  split <;> rw [BitVec.toNat_xor, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]
  · rfl
  · rw [show (0 : State).toNat = 0 by decide, Nat.xor_zero]

theorem eight (s : State) (b : Nat) (ok : b < 256) :
    (shifts 8 (s ^^^ BitVec.ofNat 32 b)).toNat = crcByte s.toNat b := by
  have small : b < 2^32 := by omega
  simp only [shifts, one, BitVec.toNat_xor, BitVec.toNat_ofNat, Nat.mod_eq_of_lt small]
  rfl

def Valid (bs : Bytes) := ∀ b ∈ bs, b < 256

/- Keep the trailer in the same integer as the payload. No proof of
   agreement may assume that the four checksum bytes are zero. -/
def pack : Bytes → Nat → Nat
  | [], trailer => trailer
  | b :: bs, trailer => b + 256 * pack bs trailer

theorem trailer (bs : Bytes) (t : Nat) (ok : Valid bs) :
    pack bs t / 2^(8*bs.length) = t := by
  induction bs with
  | nil => simp [pack]
  | cons b bs ih =>
    have small := ok b (by simp)
    rw [List.length_cons, Nat.mul_succ, Nat.add_comm, Nat.pow_add, ← Nat.div_div_eq_div_mul]
    have read : pack (b::bs) t / 2^8 = pack bs t := by rw [pack]; omega
    rw [read, ih (fun x hx => ok x (by simp [hx]))]

theorem portable_fold (bs : Bytes) (s : State) (t : Nat) (ok : Valid bs) :
    (portable bs.length s (pack bs t)).toNat = bs.foldl crcByte s.toNat := by
  induction bs generalizing s with
  | nil => rfl
  | cons b bs ih =>
    have small := ok b (by simp)
    rw [List.length_cons, portable, pack, show (b + 256 * pack bs t) % 256 = b by omega,
        show (b + 256 * pack bs t) / 256 = pack bs t by omega,
        ih _ (fun x hx => ok x (by simp [hx])), eight _ _ small, List.foldl_cons]

def checksum (bs : Bytes) := bs.foldl crcByte 0xffffffff ^^^ 0xffffffff

theorem portable_exact (bs : Bytes) (t : Nat) (ok : Valid bs) :
    (~~~(portable bs.length 0xffffffff (pack bs t))).toNat = checksum bs := by
  rw [← BitVec.xor_allOnes, BitVec.toNat_xor, portable_fold _ _ _ ok]
  rfl

/- The current x86 fast path consumes two complete qwords in order
   per iteration. It leaves zero to fifteen individual bytes. -/
def pairs : Nat → State → Nat → State
  | 0, s, _ => s
  | k+1, s, x =>
    let a := bits 64 s (x % 2^64)
    let b := bits 64 a (x / 2^64 % 2^64)
    pairs k b (x / 2^128)

theorem pairs_bits (k : Nat) (s : State) (x : Nat) :
    pairs k s x = bits (128*k) s x := by
  induction k generalizing s x with
  | zero => simp [pairs, bits]
  | succ k ih =>
    rw [pairs, Nat.mul_succ, Nat.add_comm (128*k), split_bits, ih]
    rw [low_bits, low_bits, show 128 = 64+64 by rfl, split_bits 64 64]

def hardware (n : Nat) (s : State) (x : Nat) :=
  loads 8 (n%16) (pairs (n/16) s x) (x / 2^(128*(n/16)))

theorem hardware_exact (n : Nat) (s : State) (x : Nat) :
    hardware n s x = portable n s x := by
  unfold hardware
  rw [portable_crc, pairs_bits, loads_bits, loads_bits, ← split_bits]
  rw [show 128*(n/16) + 8*(n%16) = 8*n by omega]

/- Earlier x86 images consume one qword per iteration. ARM and the x86
   fallback both XOR a byte into the low lane and perform eight shifts. -/
inductive Path where
  | paired | archived | scalar

def run (n : Nat) (s : State) (x : Nat) : Path → State
  | .paired => hardware n s x
  | .archived => grouped n s x
  | .scalar => portable n s x

theorem same (n : Nat) (s : State) (x : Nat) (p : Path) :
    run n s x p = portable n s x := by
  cases p with
  | paired => exact hardware_exact n s x
  | archived => exact (same_crc n s x).trans (portable_crc n s x).symm
  | scalar => rfl

/- Record every byte address touched by the offset-based x86 loop.
   The arithmetic follows the actual carry and zero tests. Running out
   of iterations before the branch exits is a failed trace. -/
open Checksum (modulus counter)

def tailReads (stop : Nat) : Nat → Nat → Option (List Nat)
  | 0, off => if off = 0 then some [] else none
  | k+1, off =>
    if off = 0 then some [] else
    (tailReads stop k ((off+1) % modulus)).map ((stop+off) % modulus :: ·)

theorem tail_exact (stop n : Nat) (fits : stop < modulus) (within : n ≤ stop)
    (short : n < 16) :
    tailReads stop n ((modulus-n) % modulus) = some (List.range' (stop-n) n) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    obtain ⟨addr, next, _, _⟩ := Checksum.byte stop (n+1) fits within (by omega) short
    have nz := mt (Checksum.finished _ short).mp (by omega)
    rw [tailReads, ite_eq_right nz, next, addr, Nat.add_sub_cancel,
        ih (by omega) (by omega), List.range'_succ, show stop-(n+1)+1 = stop-n by omega]
    rfl

def pairReads (stop : Nat) : Nat → Nat → Option (List Nat)
  | n, off =>
    let sum := off + 16
    if modulus ≤ sum then
      tailReads stop n ((sum % modulus + modulus - 15) % modulus)
    else if 16 ≤ n then
      let lo := List.range' ((stop + sum - 15) % modulus) 8
      let hi := List.range' ((stop + sum - 7) % modulus) 8
      (pairReads stop (n-16) sum).map (lo ++ hi ++ ·)
    else none
termination_by n => n
decreasing_by omega

theorem reads_exact (stop n : Nat) (fits : stop < modulus) (within : n ≤ stop) :
    pairReads stop n (counter n) = some (List.range' (stop-n) n) := by
  rw [pairReads]
  dsimp only
  by_cases small : n < 16
  · rw [ite_eq_left ((Checksum.carry n).mpr small), Checksum.tail n small]
    exact tail_exact stop n fits within small
  · have full : 16 ≤ n := by omega
    obtain ⟨next, a, b, pos, _⟩ := Checksum.pair stop n fits within full
    rw [ite_eq_right (mt (Checksum.carry n).mp small), ite_eq_left full]
    rw [a, b, next, reads_exact stop (n-16) fits (by omega)]
    simp only [Option.map_some, List.range'_append_1]
    rw [← pos, List.range'_append_1, Nat.add_sub_of_le full]
termination_by n
decreasing_by omega

theorem addresses (base stop : Nat) (order : base ≤ stop) (fits : stop < modulus) :
    pairReads stop (stop-base) ((modulus + base - stop - 1) % modulus) =
      some (List.range' base (stop-base)) := by
  rw [Checksum.initial base stop order fits, reads_exact stop _ fits (by omega)]
  rw [show stop - (stop-base) = base by omega]

/- The checksum load immediately follows the payload. The equality
   below is an integrity decision, not a test of publisher identity. -/
def passes (p : Path) (n x : Nat) : Prop :=
  ~~~(run n 0xffffffff x p) = BitVec.ofNat 32 (x / 2^(8*n))

theorem decision (bs : Bytes) (t : State) (ok : Valid bs) (p : Path) :
    passes p bs.length (pack bs t.toNat) ↔ checksum bs = t.toNat := by
  unfold passes
  rw [same, trailer _ _ ok, BitVec.ofNat_toNat, BitVec.setWidth_eq, ← BitVec.toNat_inj,
      portable_exact _ _ ok]

theorem unique (bs : Bytes) (ok : Valid bs) (p : Path) :
    ∃ t : State, passes p bs.length (pack bs t.toNat) ∧
      ∀ u : State, passes p bs.length (pack bs u.toNat) → u = t := by
  have bound : checksum bs < 2^32 := by
    rw [← portable_exact _ 0 ok]
    exact BitVec.isLt _
  refine ⟨BitVec.ofNat 32 (checksum bs), ?_, ?_⟩
  · rw [decision _ _ ok, BitVec.toNat_ofNat, Nat.mod_eq_of_lt bound]
  · intro t good
    rw [decision _ _ ok] at good
    rw [good, BitVec.ofNat_toNat, BitVec.setWidth_eq]

theorem pack_append (a b : Bytes) (t : Nat) : pack (a ++ b) t = pack a (pack b t) := by
  induction a with
  | nil => rfl
  | cons x xs ih => simp only [List.cons_append, pack, ih]

theorem little (x : Nat) (small : x < 2^32) : pack (le 4 x) 0 = x := by
  change x/1%256 + 256*(x/256%256 + 256*(x/65536%256 + 256*(x/16777216%256 + 256*0))) = x
  omega

def withCRC (bs : Bytes) := bs ++ le 4 (checksum bs)

theorem sealed (bs : Bytes) (ok : Valid bs) (p : Path) :
    passes p bs.length (pack (withCRC bs) 0) := by
  have bound : checksum bs < 2^32 := by
    rw [← portable_exact _ 0 ok]
    exact BitVec.isLt _
  rw [withCRC, pack_append, little _ bound, passes, same, trailer _ _ ok, ← BitVec.toNat_inj,
      portable_exact _ _ ok, BitVec.toNat_ofNat, Nat.mod_eq_of_lt bound]

theorem equivalence (n x : Nat) (p : Path) : passes p n x ↔ accepts n x := by
  rw [passes, same, portable_decision]

/- Any changed window of at most 32 bits, including one straddling the
   trailer, fails on every path if the original stream was sealed. -/
theorem damaged (bs : Bytes) (ok : Valid bs) (p : Path) (k w lo hi a b : Nat)
    (original : pack (withCRC bs) 0 = lo + 2^k * (a + 2^w*hi))
    (start : lo < 2^k) (width : w ≤ 32) (fits : k+w ≤ 8*bs.length+32)
    (ha : a < 2^w) (hb : b < 2^w) (change : a ≠ b) :
    ¬ passes p bs.length (lo + 2^k * (b + 2^w*hi)) := by
  have good := sealed bs ok p
  rw [original, equivalence] at good
  rw [equivalence]
  exact fun bad => burst_detected _ _ _ _ _ _ _ start width fits ha hb change ⟨good, bad⟩

/- Match the code from entry to the arity load, including the fixup
   for the base. ARM also branches to the shared exit after formatting.
   CPU selection and the meanings of these instructions are assumed. -/
inductive Version where
  | x86 | oldX86 | arm

def pairedCode : Bytes := [
  0xb8,0xff,0xff,0xff,0xff,0x0f,0xba,0xe1,0x14,0x73,0x33,0x48,
  0x19,0xfe,0xeb,0x10,0xf2,0x48,0x0f,0x38,0xf1,0x44,0x37,0xf1,
  0xf2,0x48,0x0f,0x38,0xf1,0x44,0x37,0xf9,0x48,0x83,0xc6,0x10,
  0x73,0xea,0x48,0x83,0xee,0x0f,0x74,0x0b,0xf2,0x0f,0x38,0xf0,
  0x04,0x37,0x48,0xff,0xc6,0x75,0xf5,0x48,0x89,0xfe,0xf7,0xd0,
  0xeb,0x23]

def archivedCode : Bytes := [
  0x0f,0xba,0xe1,0x14,0x73,0x33,0xb8,0xff,0xff,0xff,0xff,0x48,
  0x89,0xf9,0x48,0x29,0xf1,0x48,0xc1,0xe9,0x03,0x74,0x0f,0xf2,
  0x48,0x0f,0x38,0xf1,0x06,0x48,0x83,0xc6,0x08,0x48,0xff,0xc9,
  0x75,0xf1,0x48,0x39,0xfe,0x73,0x0a,0xf2,0x0f,0x38,0xf0,0x06,
  0x48,0xff,0xc6,0xeb,0xf1,0xf7,0xd0,0xeb,0x28,0xb8,0xff,0xff,
  0xff,0xff]

def fallback : Bytes := [
  0x48,0x39,0xfe,0x73,0x1c,0x32,0x06,0x48,0xff,0xc6,0xb9,0x08,
  0x00,0x00,0x00,0xd1,0xe8,0x19,0xd2,0x81,0xe2,0x78,0x3b,0xf6,
  0x82,0x31,0xd0,0xff,0xc9,0x75,0xf0,0xeb,0xdf,0xf7,0xd0,0x3b,
  0x07,0x74,0x0c,0xbf,0x41,0x00,0x00,0x00,0xb8,0x3c,0x00,0x00,
  0x00,0x0f,0x05]

def x86End := 328
def armEnd := 0x10000b11

def x86 (entry : Nat) (fast : Bytes) : Bytes :=
  [0x48,0x8d,0x35] ++ le 4 (LinuxEntry.rel32 (entry+7) 0) ++
  [0x48,0x8d,0x3d] ++ le 4 x86End ++ [0x53,0xb8,0x01,0x00,0x00,0x00,0x0f,0xa2,0x5b] ++
  fast ++ fallback

def arm (entry : Nat) : Bytes :=
  [
   0x10ffffcf,LinuxEntry.adrp (entry+4),armEnd,0xaa1003e1,0x12800000,
   0x52876f04,0x72b05ec4,0x38401422,0x4a020000,0x52800103,
   0x12000002,0x4b0203e2,0x0a040042,0x4a400440,0x71000463,
   0x54ffff61,0xeb11003f,0x54fffec3,0x2a2003e0,0xb9400221,
   0x6b01001f,0x54000801,0xd2800820,0xd2800ba8,0xd4000001]
  |>.flatMap (le 4)

def expected (entry : Nat) : Version → Bytes
  | .x86 => x86 entry pairedCode
  | .oldX86 => x86 entry archivedCode
  | .arm => arm entry

def extent : Version → Nat
  | .x86 | .oldX86 => 342
  | .arm => 360

def block (entry : Nat) (bs : Bytes) : Version → Bytes
  | .x86 | .oldX86 => (bs.drop entry).take 136
  | .arm => (bs.drop entry).take 88 ++ (bs.drop (entry+340)).take 12

def linked (v : Version) (entry : Nat) (bs : Bytes) : Bool :=
  entry + extent v == bs.length && block entry bs v == expected entry v

/- RIP is just past the second LEA. ADR uses the address of the
   instruction itself and combines immhi with immlo. -/
def limit (entry : Nat) : Version → Nat
  | .x86 | .oldX86 => entry + 14 + x86End
  | .arm => entry + 8 + LinuxEntry.immediate armEnd

theorem endpoint (v : Version) (entry : Nat) (bs : Bytes) (matchCode : linked v entry bs) :
    limit entry v = bs.length := by
  have len := eq_of_beq (Bool.and_eq_true_iff.mp matchCode).1
  rw [← len]
  cases v <;> simp [extent, limit, LinuxEntry.immediate, armEnd, x86End]

def path (fast : Bool) : Version → Path
  | .x86 => if fast then .paired else .scalar
  | .oldX86 => if fast then .archived else .scalar
  | .arm => .scalar

theorem startup (v : Version) (entry base : Nat) (bs : Bytes) (t : State) (fast : Bool)
    (ok : Valid bs) (matchCode : linked v entry bs)
    (fits : base + bs.length + 4 ≤ modulus) :
    (passes (path fast v) (limit entry v) (pack bs t.toNat) ↔ checksum bs = t.toNat) ∧
    (v = .x86 → fast = true →
      let stop := base + limit entry v
      pairReads stop (stop-base) ((modulus + base - stop - 1) % modulus) =
        some (List.range' base bs.length)) := by
  rw [endpoint _ _ _ matchCode]
  refine ⟨decision bs t ok _, ?_⟩
  intro _ _
  simpa using addresses base (base+bs.length) (by omega) (by omega)

end LinuxSeal
#print axioms LinuxSeal.startup
#print axioms LinuxSeal.sealed
#print axioms LinuxSeal.unique
#print axioms LinuxSeal.damaged
