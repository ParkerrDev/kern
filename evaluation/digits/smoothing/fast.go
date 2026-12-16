package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	pair := 96
	i := 0
	for i < size-1 {
		next := int(s[i]) + int(s[i+1])
		v += i * ((pair + next - 192) >> 2)
		pair = next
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
