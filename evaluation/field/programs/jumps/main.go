package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	edge := 0
	reach := 0
	v := 0
	i := 0
	for i+1 < size {
		nextpos := i + int(s[i]) - 48
		if nextpos > reach {
			reach = nextpos
		}
		if i == edge {
			if reach == edge {
				return -1
			}
			v++
			edge = reach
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
