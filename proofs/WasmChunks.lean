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

end WasmChunks
