package main

import (
	"fmt"
	"os"
	"strings"
)

func solve(s string) int {
	size := len(s)
	i := 1
	for i < size {
		if size-i >= 4 {
			hit := strings.Index(s[i:], s[:4])
			if hit < 0 {
				i = size - 3
			} else {
				i += hit
			}
		}
		if s[:size-i] == s[i:] {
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
