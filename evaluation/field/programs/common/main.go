package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	half := size / 2
	best := 0
	i := 0
	for i < half {
		j := half
		for j < size {
			k := 0
			for (i+k < half) && (j+k < size) && (int(s[i+k]) == int(s[j+k])) {
				k++
			}
			if k > best {
				best = k
			}
			j++
		}
		i++
	}
	return best
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
