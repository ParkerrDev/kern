[a,b,c] = Enum.map(System.argv(), &String.to_integer/1)
IO.puts(if a <= b and b <= c, do: 1, else: 0)
