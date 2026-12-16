package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := size
	for i >= 2 {
		i -= 2
		d := int(s[i])
		v += d*2 + int(s[i+1]) - 144 - ((d-45)>>3)*9
	}
	if i == 1 {
		v += int(s[0]) - 48
	}
	return v % 10
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
