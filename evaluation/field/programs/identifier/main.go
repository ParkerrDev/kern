package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	if size == 0 {
		return 0
	}
	i := 0
	for i < size {
		x := int(s[i])
		if (x != 95) && ((x < 97) || (x > 122)) && ((i == 0) || (x < 48) || (x > 57)) {
			return 0
		}
		i++
	}
	return 1
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
