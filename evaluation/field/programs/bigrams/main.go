package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := 1
	for i < size {
		j := 1
		for (j < i) && ((int(s[i]) != int(s[j])) || (int(s[i-1]) != int(s[j-1]))) {
			j++
		}
		if j == i {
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
