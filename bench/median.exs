System.argv() |> Enum.map(&String.to_integer/1) |> Enum.sort() |> Enum.at(1) |> IO.puts()
