import Std

/- Arithmetic model for the two entry layouts in src/wasm_stream.s.
   The emitter, host, engine and correspondence with the machine code
   still require independent validation. All quantities are bytes. -/
namespace WasmChunks

def limit := 512 * 1024 * 1024

/- A direct input is a task buffer. It cannot reach the passive tables
   or published output. The original and narrowed sums agree. -/
theorem directRegions (base capacity storage tables n out pages : Nat)
    (buffer : base + capacity ≤ storage)
    (storageLimit : storage + tables ≤ limit)
    (input : n ≤ capacity) (output : out ≤ limit)
    (available : storage + tables + out ≤ pages * 65536) :
    base + n ≤ storage ∧ base + n ≤ storage + tables ∧
    base + n ≤ pages * 65536 ∧
    (storage + tables + out) % 2^32 = storage + tables + out := by
  unfold limit at *
  have small : storage + tables + out < 2^32 := by omega
  rw [Nat.mod_eq_of_lt small]
  omega

/- In the reader layout the payload follows storage. Cursor updates
   conserve the endpoint of the readable region for every legal read. -/
theorem readerRegions (storage n out cursor left wanted pages : Nat)
    (storageLimit : storage ≤ limit) (input : n ≤ limit) (output : out ≤ limit)
    (available : storage + n + out ≤ pages * 65536)
    (remaining : cursor + left = storage + n) (valid : storage ≤ cursor) :
    let got := min left wanted
    storage ≤ cursor + got ∧ cursor + got ≤ storage + n ∧
    cursor + got + (left - got) = storage + n ∧
    cursor + got ≤ pages * 65536 ∧
    (storage + n + out) % 2^32 = storage + n + out := by
  unfold limit at *
  have small : storage + n + out < 2^32 := by omega
  rw [Nat.mod_eq_of_lt small]
  dsimp
  omega

/- A partition of the same bytes has the same count. The example
   accumulates into signed i64 and the pipe caps the total at 2^53 - 1. -/
theorem linecount (chunks : List (List UInt8)) :
    chunks.flatten.count 10 = (chunks.map (fun b => b.count 10)).sum := by
  induction chunks with
  | nil => simp
  | cons first rest ih => simp [List.count_append, ih]

theorem totalBound (prior hits n current : Nat) (a : hits ≤ prior)
    (b : current ≤ n) (size : prior + n < 2^53) : hits + current < 2^63 := by
  omega

/- Each library call in the staging area occupies five bytes. The final
   function index is below F_MAX = 2^17, so w_unsigned needs at most
   three groups. Model the continuation bit and the seven payload bits. -/
def indexBytes (n : Nat) : List Nat :=
  if n < 128 then [n]
  else if n / 128 < 128 then [128 + n % 128, n / 128]
  else [128 + n % 128, 128 + n / 128 % 128, n / 16384]

def decodeIndex : List Nat → Option Nat
  | [] => none
  | [b] => if b < 128 then some b else none
  | b :: c :: rest =>
    if 128 ≤ b ∧ b < 256 then
      (decodeIndex (c :: rest)).map fun n => b - 128 + 128 * n
    else none

theorem compactCall (n : Nat) (limit : n < 131072) :
    decodeIndex (indexBytes n) = some n ∧
    1 + (indexBytes n).length < 5 ∧
    (indexBytes n).length = (if n < 128 then 1 else if n < 16384 then 2 else 3) := by
  unfold indexBytes
  split
  · simp [decodeIndex, *]
  · split <;> simp [decodeIndex]
    · omega
    · refine ⟨⟨by omega, n / 128, ?_⟩, by omega⟩
      omega

/- Wasm conditions consume an i32. Extending it to an i64 word and
   wrapping back changes neither the branch test nor its inverse. -/
theorem condition (p : BitVec 32) :
    (p.zeroExtend 64).truncate 32 = p ∧ (p.zeroExtend 64 = 0 ↔ p = 0) := by
  bv_decide

end WasmChunks
