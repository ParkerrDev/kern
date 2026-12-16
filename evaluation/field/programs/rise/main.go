package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	low := 58
	best := 0
	i := 0
	for i < size {
		x := int(s[i])
		if x < low {
			low = x
		}
		if x-low > best {
			best = x - low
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
