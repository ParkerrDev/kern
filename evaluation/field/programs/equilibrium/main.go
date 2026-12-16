package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	right := 0
	i := 0
	for i < size {
		right += int(s[i]) - 48
		i++
	}
	left := 0
	i = 0
	for i < size {
		x := int(s[i]) - 48
		right -= x
		if left == right {
			return i
		}
		left += x
		i++
	}
	return -1
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
