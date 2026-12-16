package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := 0
	for i < size {
		v = (v*2 + int(s[i]) - 48) % 7
		i++
	}
	if v == 0 {
		return 1
	}
	return 0
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
