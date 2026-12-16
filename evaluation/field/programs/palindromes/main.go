package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := 0
	for i < 2*size {
		left := i / 2
		right := (i + 1) / 2
		for (left >= 0) && (right < size) && (int(s[left]) == int(s[right])) {
			v++
			left--
			right++
		}
		i++
	}
	return v
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
