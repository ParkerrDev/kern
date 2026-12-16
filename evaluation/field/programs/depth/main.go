package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	depth := 0
	best := 0
	i := 0
	for i < size {
		if int(s[i]) == 40 {
			depth++
		} else {
			depth--
		}
		if depth < 0 {
			return -1
		}
		if depth > best {
			best = depth
		}
		i++
	}
	if depth != 0 {
		return -1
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
