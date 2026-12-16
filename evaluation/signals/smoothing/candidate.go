package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	if len(s) < 2 {
		return 0
	}
	v := 0
	last := int(s[0])
	pair := 96
	for i := 1; i < len(s); i++ {
		x := int(s[i])
		next := last + x
		v += ((pair + next - 192) >> 2) * (i - 1)
		pair = next
		last = x
	}
	return v
}

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		total += solve(s)
	}
	fmt.Println(total)
}
