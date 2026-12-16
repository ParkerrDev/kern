package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	a := 0
	b := 0
	i := 0
	for i < size {
		t := a + int(s[i]) - 48
		a = b
		if t > b {
			b = t
		}
		i++
	}
	return b
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
