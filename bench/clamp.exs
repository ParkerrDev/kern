[x] = System.argv()
IO.puts(x |> String.to_integer() |> max(0) |> min(100))
