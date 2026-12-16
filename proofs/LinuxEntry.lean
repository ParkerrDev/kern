import Init

/- Direct pure Linux images map offset zero at a page-aligned base.
   Model file offsets as naturals and loaded addresses as integers.
   Instruction meanings and a mapping without address wrap are assumed. -/
namespace LinuxEntry

def signed32 (n : Nat) : Int :=
  if n < 0x80000000 then n else (n : Int) - 0x100000000

def rel32 (next target : Nat) := 0x100000000 + target - next

theorem backward (next target : Nat) (earlier : target < next)
    (near : next - target ≤ 0x80000000) :
    rel32 next target < 0x100000000 ∧
    (next : Int) + signed32 (rel32 next target) = target := by
  unfold signed32 rel32
  split <;> omega

/- RIP is the address following LEA or CALL. The same module offset
   denotes the same instruction after replacing 32 header bytes by 176. -/
theorem x86 (base : Int) (entry start : Nat) (body : 32 ≤ start)
    (inside : 176 + start - 32 < entry) (bounded : entry < 0x7fffff00) :
    base + entry + 7 + signed32 (rel32 (entry+7) 0) = base ∧
    base + entry + 252 + signed32 (rel32 (entry+252) (176+start-32)) =
      base + 176 + ((start : Int) - 32) := by
  have h := (backward (entry+7) 0 (by omega) (by omega)).2
  have k := (backward (entry+252) (176+start-32) (by omega) (by omega)).2
  omega

/- Encode the negative page offset as immlo in bits 30:29 and immhi
   in bits 23:5. The instruction itself is at entry+4. -/
def adrp (pc : Nat) : Nat :=
  let imm := (0x200000 - pc / 4096) % 0x200000
  0x90000010 + (imm % 4) * 0x20000000 + (imm / 4) * 32

def immediate (insn : Nat) : Nat :=
  insn / 32 % 0x80000 * 4 + insn / 0x20000000 % 4

def signed21 (imm : Nat) : Int :=
  if imm < 0x100000 then imm else (imm : Int) - 0x200000

def pages (insn : Nat) : Int := signed21 (immediate insn)

theorem unpack (pc : Nat) :
    immediate (adrp pc) = (0x200000 - pc / 4096) % 0x200000 := by
  let imm := (0x200000 - pc / 4096) % 0x200000
  let lo := imm % 4
  let hi := imm / 4
  have limit : imm < 0x200000 := Nat.mod_lt _ (by decide)
  have low : lo < 4 := Nat.mod_lt _ (by decide)
  have high : hi < 0x80000 := by unfold hi; omega
  have bits : adrp pc = 0x90000010 + lo * 0x20000000 + hi * 32 := rfl
  have a : adrp pc / 0x20000000 = 4 + lo := by
    rw [bits]
    apply Nat.div_eq_of_lt_le <;> omega
  have b : adrp pc / 32 = hi + 0x80000 * (144 + 32 * lo) := by
    rw [bits]
    apply Nat.div_eq_of_lt_le <;> omega
  rw [immediate, a, b, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt high]
  have l : (4 + lo) % 4 = lo := by omega
  rw [l]
  change imm / 4 * 4 + imm % 4 = imm
  omega

theorem arm_page (pc : Nat) (near : pc / 4096 ≤ 0x100000) :
    adrp pc < 0x100000000 ∧ pages (adrp pc) = -((pc / 4096 : Nat) : Int) := by
  constructor
  · simp only [adrp]
    omega
  · rw [pages, unpack, signed21]
    split <;> omega

theorem arm (base entry start : Nat) (aligned : base % 4096 = 0)
    (near : (entry + 4) / 4096 ≤ 0x100000) (body : 32 ≤ start) :
    let loaded := ((base + entry + 4 : Nat) : Int) / 4096 * 4096 +
                  pages (adrp (entry + 4)) * 4096
    loaded = base ∧ loaded + ((176 + start - 32 : Nat) : Int) =
      (base : Int) + 176 + ((start : Int) - 32) := by
  rw [(arm_page _ near).2]
  dsimp
  omega

end LinuxEntry
