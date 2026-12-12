def main (args : List String) : IO UInt32 := do
  let [s] := args | return 64
  let some x := s.toInt? | return 64
  IO.println (min 100 (max 0 x))
  return 0
