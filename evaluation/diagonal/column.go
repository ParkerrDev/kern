package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	var table [257]int
	half := size / 2
	width := size - half
	j := 0
	for j <= width {
		table[j] = 0
		j++
	}
	base := half - 1
	i := 1
	for i <= half {
		diag := i - 1
		prev := i
		left := s[i-1]
		j = 1
		for j <= width {
			old := table[j]
			if s[base+j] == left {
				diag--
			}
			if old+1 < diag {
				diag = old + 1
			}
			if diag < prev {
				prev = diag
			}
			table[j] = prev
			diag = old
			j++
		}
		i++
	}
	return table[width] + width
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
