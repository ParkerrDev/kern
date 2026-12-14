import WordStack

/- Standard linked KPM1 entry. The host supplies aligned argument and
   result words distinct from the private stack. Addresses are word
   indices for data and byte offsets from the bridge for instructions. -/
namespace Slop.DesktopBridge
open Kern.WordProof (Env Word)
open Kern.WordReplay (Bytes CPU le)
open Slop.WordStack (Frame Caller Memory put prepare pushArgs)

variable {n : Nat}

def move : CPU → Bytes
  | .x86 => [0x41,0xff,0x34,0x24,0x49,0x83,0xc4,8]
  | .arm => [0x62,0x86,0x40,0xf8,0x82,0x8f,0x1f,0xf8]

def moves (cpu : CPU) : Nat → Bytes
  | 0 => []
  | n+1 => move cpu ++ moves cpu n

/- On x86 the load pushes directly to RSP. On ARM the post-indexed
   load advances X19 before X2 is pushed through X28. -/
def transfer (cpu : CPU) (src : Memory) :
    Nat → Bytes → Nat → Nat → Memory → Option Memory
  | 0, bs, _, _, m => if bs.isEmpty then some m else none
  | count+1, bs, i, sp, m => do
    guard (bs.take 8 == move cpu && i+1 < 2^61 && 0 < sp)
    transfer cpu src count (bs.drop 8) (i+1) (sp-1) (put m (sp-1) (src i))

def args (n : Nat) (src : Memory) (start : Nat) : Env n :=
  fun i => src (start+i.val)

theorem copy (cpu : CPU) (src : Memory) (count start sp : Nat) (m : Memory)
    (bounds : start + count < 2^61) (space : count ≤ sp) :
    transfer cpu src count (moves cpu count) start sp m =
      some (pushArgs (List.ofFn (args count src start)) sp m) := by
  induction count generalizing start sp m with
  | zero => simp [transfer, moves, pushArgs]
  | succ count ih =>
    have size : (move cpu).length = 8 := by cases cpu <;> rfl
    have take : (move cpu ++ moves cpu count).take 8 = move cpu := by
      rw [← size, List.take_left]
    have drop : (move cpu ++ moves cpu count).drop 8 = moves cpu count := by
      rw [← size, List.drop_left]
    have tail : (fun i : Fin count => args (count+1) src start i.succ) =
        args count src (start+1) := by
      funext i
      simp only [args, Fin.val_succ]
      congr 1
      omega
    simp only [moves, transfer, take, drop, List.ofFn_succ, tail, pushArgs]
    simp [guard, show start + 1 < 2^61 by omega, show 0 < sp by omega]
    exact ih (start+1) (sp-1) (put m (sp-1) (src start)) (by omega) (by omega)

def handoff (cpu : CPU) (bs : Bytes) (f : Frame n) (c : Caller)
    (src : Memory) (start : Nat) : Option Caller := do
  let m ← transfer cpu src n bs start (f.base+2+n) c.mem
  match cpu with
  | .x86 => return {c with mem := put m (f.base+1) c.link}
  | .arm => return {c with mem := m}

theorem ready (cpu : CPU) (f : Frame n) (c : Caller) (src : Memory) (start : Nat)
    (bounds : start + n < 2^61) :
    handoff cpu (moves cpu n) f c src start =
      some (prepare f cpu c (args n src start)) := by
  unfold handoff
  rw [copy cpu src n start _ _ bounds (by omega)]
  cases cpu <;> rfl

/- The code starts on a 16-byte boundary. The unreachable gap after
   RET aligns the following module. A checked word entry starts at 32. -/
def aligned (size : Nat) : Nat := (size+15)/16*16

def x86Start (size n : Nat) : Nat :=
  88 + (if size-4 < 128 then 0 else 3) + (if 8*n+11 < 128 then 0 else 4)

def headSize (cpu : CPU) (size n : Nat) : Nat :=
  match cpu with | .x86 => x86Start size n | .arm => 124

def callAt (cpu : CPU) (size n : Nat) : Nat := headSize cpu size n + 8*n

def payload (cpu : CPU) (size n : Nat) : Nat :=
  aligned (callAt cpu size n + match cpu with | .x86 => 27 | .arm => 32)

def x86Head (windows : Bool) (size n : Nat) : Bytes :=
  let call := callAt .x86 size n
  let inputs := if windows then [0x49,0x89,0xcc,0x49,0x89,0xd5]
                else [0x49,0x89,0xfc,0x49,0x89,0xf5]
  let endPtr := if size-4 < 128 then [0x48,0x8d,0x7e,size-4]
                else [0x48,0x8d,0xbe] ++ le 4 (size-4)
  let skip := if 8*n+11 < 128 then [0x75,8*n+11] else [0x0f,0x85] ++ le 4 (8*n+11)
  [0x55,0x53,0x56,0x57,0x41,0x54,0x41,0x55,0x41,0x56,0x41,0x57] ++ inputs ++
    [0x49,0x89,0xe6,0x4c,0x8d,0x3d] ++ le 4 (call+11-28) ++
    [0x48,0x8d,0x35] ++ le 4 (payload .x86 size n - 35) ++ endPtr ++
    [0xb8,0xff,0xff,0xff,0xff,0x48,0x39,0xfe,0x73,0x1c,0x32,6,0x48,0xff,0xc6,0xb9,8,0,0,0,
     0xd1,0xe8,0x19,0xd2,0x81,0xe2,0x78,0x3b,0xf6,0x82,0x31,0xd0,0xff,0xc9,0x75,0xf0,0xeb,
     0xdf,0xf7,0xd0,0x3b,7,0xb8,65,0,0,0] ++ skip

def armHead (size n : Nat) : Bytes :=
  let call := callAt .arm size n
  let count := size-4
  [0xa9bf7bfd,0xa9bf73fb,0xa9bf53f3,0xaa0003f3,0xaa0103f4,
   0x10000001 + (payload .arm size n - 20)/4*32,
   0x52800005 + (count%65536)*32,0x72a00005 + (count/65536)*32,
   0x8b050025,0x12800000,0x52876f04,0x72b05ec4,0x38401422,0x4a020000,0x52800103,
   0x12000002,0x4b0203e2,0x0a040042,0x4a400440,0x71000463,0x54ffff61,0xeb05003f,0x54fffec3,
   0x2a2003e0,0xb94000a1,0x6b01001f,0x52800820,0x54000001 + (call+16-108)/4*32,
   0x910003fc,0xd14403ff,0x1000001b + (call+12-120)/4*32].flatMap (le 4)

def store : CPU → Bytes
  | .x86 => [0x49,0x89,0x45,0,0x31,0xc0]
  | .arm => [0x80,2,0,0xf9,0,0,0x80,0x52]

def restore : CPU → Bytes
  | .x86 => [0x4c,0x89,0xf4,0x41,0x5f,0x41,0x5e,0x41,0x5d,0x41,0x5c,0x5f,0x5e,0x5b,0x5d,0xc3]
  | .arm => [0x914403ff,0xa8c153f3,0xa8c173fb,0xa8c17bfd,0xd65f03c0].flatMap (le 4)

def invoke (cpu : CPU) (size n : Nat) : Bytes :=
  let distance := payload cpu size n + 32 - callAt cpu size n
  match cpu with
  | .x86 => [0xe8] ++ le 4 (distance-5)
  | .arm => le 4 (0x94000000 + distance/4)

def bytes (cpu : CPU) (windows : Bool) (size n : Nat) : Bytes :=
  let head := match cpu with | .x86 => x86Head windows size n | .arm => armHead size n
  head ++ moves cpu n ++ invoke cpu size n ++ store cpu ++ restore cpu

def transfers (cpu : CPU) (size n : Nat) (raw : Bytes) : Bytes :=
  (raw.drop (headSize cpu size n)).take (8*n)

def output (cpu : CPU) (size n : Nat) (raw : Bytes) : Bytes :=
  let pc := callAt cpu size n + (invoke cpu size n).length
  (raw.drop pc).take (store cpu).length

def checks (cpu : CPU) (windows : Bool) (raw image : Bytes) (n distance : Nat) : Bool :=
  let size := image.length
  let machine := match cpu with | .x86 => 62 | .arm => 183
  n ≤ 8 && 40 < size && size ≤ 4096 &&
    image.take 24 == [75,80,77,49] ++ le 4 machine ++ le 4 n ++ le 4 32 ++ le 8 size &&
    distance == payload cpu size n && distance == aligned raw.length &&
    raw == bytes cpu windows size n &&
    transfers cpu size n raw == moves cpu n && output cpu size n raw == store cpu

/- A failure bypasses the store. The status is separate from the full
   64-bit result, including values with the high bit set. -/
def finish (cpu : CPU) (bs : Bytes) (dst : Nat) (m : Memory) (status : Nat) (v : Word) :
    Option (Nat × Memory) :=
  if status = 0 then
    if bs == store cpu then some (0,put m dst v) else none
  else some (status,m)

def Linked (cpu : CPU) (windows : Bool) (raw image : Bytes) (n distance : Nat) : Prop :=
  checks cpu windows raw image n distance = true ∧
  (∀ (f : Frame n) (c : Caller) (src : Memory) (start : Nat), start+n < 2^61 →
    handoff cpu (transfers cpu image.length n raw) f c src start =
      some (prepare f cpu c (args n src start))) ∧
  ∀ (dst : Nat) (m : Memory) (status : Nat) (v : Word),
    finish cpu (output cpu image.length n raw) dst m status v =
      some (status, if status = 0 then put m dst v else m)

theorem certify {cpu : CPU} {windows : Bool} {raw image : Bytes} {distance : Nat}
    (valid : checks cpu windows raw image n distance = true) :
    Linked cpu windows raw image n distance := by
  refine ⟨valid, ?_, ?_⟩
  · have eq := eq_of_beq (Bool.and_eq_true_iff.mp (Bool.and_eq_true_iff.mp valid).1).2
    rw [eq]
    exact ready cpu
  · have eq := eq_of_beq (Bool.and_eq_true_iff.mp valid).2
    intro dst m status v
    rw [eq]
    by_cases ok : status = 0 <;> simp [finish, ok]

end Slop.DesktopBridge
#print axioms Slop.DesktopBridge.certify
