package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := 0
	for i < size {
		j := i
		total := 0
		for j < size {
			total += int(s[j]) - 53
			if total == 0 {
				v++
			}
			j++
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
