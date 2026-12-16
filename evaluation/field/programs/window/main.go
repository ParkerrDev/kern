package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	best := 0
	i := 0
	for i < size {
		v += int(s[i]) - 48
		if i >= 5 {
			v -= int(s[i-5]) - 48
		}
		if (i >= 4) && (v > best) {
			best = v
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
