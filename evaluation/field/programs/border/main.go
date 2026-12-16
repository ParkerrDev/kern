package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	k := size - 1
	for k > 0 {
		i := 0
		for (i < k) && (int(s[i]) == int(s[size-k+i])) {
			i++
		}
		if i == k {
			return k
		}
		k--
	}
	return 0
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
