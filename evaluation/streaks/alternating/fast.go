package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	best := 0
	run := 0
	var prev byte
	i := 0
	for i < size {
		x := s[i] & 1
		if prev == x {
			run = 0
		}
		run++
		if run > best {
			best = run
		}
		prev = x
		i++
	}
	return best
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
