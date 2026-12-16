import Init
namespace SharedSeed
def step (x v carry a b up down : Bool) :=
  let sum := (x && a) ^^ a ^^ carry
  let next := (x && a) || (carry && a)
  let h := (sum ^^ a) || x
  let p := b || !(h || a)
  let q := a && h
  let u := down || !(v || up)
  let w := up && v
  (next,p,q,u,w)
theorem shared : ∀ first same a b up down : Bool,
    (a && b) = false → (up && down) = false →
    let x := same || (first && down)
    let carry := !first && down
    step (x || b) (x || b) carry a b up down =
    step x (same || b) carry a b up down := by
  decide

-- The low six bits select the same lane as a stripe-local counter.
theorem lane (start i : Nat) (base : start = 0 ∨ start = 64)
    (live : start ≤ i) (inside : i < start + 64) :
    i &&& 63 = i - start ∧ i - start < 64 := by
  rw [show 63 = 2^6 - 1 by decide, Nat.and_two_pow_sub_one_eq_mod]
  change i % 64 = i - start ∧ i - start < 64
  omega

end SharedSeed
