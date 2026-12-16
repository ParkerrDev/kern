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
		hit := strings.IndexByte(s[i:], s[0])
		if hit < 0 {
			i = size
		} else {
			i += hit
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
