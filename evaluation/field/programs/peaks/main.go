package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	v := 0
	i := 1
	for i+1 < size {
		if (int(s[i]) > int(s[i-1])) && (int(s[i]) > int(s[i+1])) {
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
