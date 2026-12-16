package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	var table [256]int
	half := size / 2
	if size < 2 {
		return size
	}
	j := half
	for j < size {
		table[j] = 0
		j++
	}
	i := 1
	for i <= half {
		diag := i - 1
		prev := i
		left := s[i-1]
		j = half
		for j < size {
			old := table[j]
			if s[j] == left {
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
	return table[size-1] + size - half
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
