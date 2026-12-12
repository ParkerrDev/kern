def main (args : List String) : IO UInt32 := do
  let [some a, some b, some c] := args.map String.toNat? | return 64
  IO.println (max (min a b) (min (max a b) c))
  return 0
