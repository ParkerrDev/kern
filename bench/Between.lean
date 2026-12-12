def main (args : List String) : IO UInt32 := do
  let [some a, some b, some c] := args.map String.toNat? | return 64
  IO.println (if a ≤ b ∧ b ≤ c then 1 else 0)
  return 0
