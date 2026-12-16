package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	var table [257]int
	best := 0
	i := 0
	for i < size {
		v := 1
		j := 0
		for j < i {
			if (int(s[j]) < int(s[i])) && (table[j] >= v) {
				v = table[j] + 1
			}
			j++
		}
		table[i] = v
		if v > best {
			best = v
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
