package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	best := 0
	i := 1
	for i < size {
		j := 0
		for (j < size) && (int(s[(i+j)%size]) == int(s[(best+j)%size])) {
			j++
		}
		if (j < size) && (int(s[(i+j)%size]) < int(s[(best+j)%size])) {
			best = i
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
