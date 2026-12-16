package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	run := 0
	best := 0
	i := 0
	for i < size {
		if (i > 0) && (int(s[i])%2 != int(s[i-1])%2) {
			run++
		} else {
			run = 1
		}
		if run > best {
			best = run
		}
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
