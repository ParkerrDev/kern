package main

import (
	"fmt"
	"os"
	"strings"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := 1
	for i < size {
		if !strings.Contains(s[:i], s[i-1:i+1]) {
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
