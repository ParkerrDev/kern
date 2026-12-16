package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	quoted := 0
	v := 1
	i := 0
	for i < size {
		if int(s[i]) == 34 {
			quoted = 1 - quoted
		}
		if (int(s[i]) == 44) && (quoted == 0) {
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
