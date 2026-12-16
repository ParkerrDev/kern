package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	i := 1
	for i < size {
		j := i
		for (j < size) && (int(s[j]) == int(s[j-i])) {
			j++
		}
		if j == size {
			return i
		}
		i++
	}
	return size
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
