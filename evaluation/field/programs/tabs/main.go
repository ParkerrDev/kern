package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	col := 0
	i := 0
	for i < size {
		if int(s[i]) == 9 {
			col += 8 - (col % 8)
		} else {
			col++
		}
		i++
	}
	return col
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
