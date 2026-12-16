package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	sep := 44
	v := 1
	i := 0
	for i < size {
		c := int(s[i])
		if c == 34 {
			sep = -sep
		}
		if c == sep {
			v++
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
