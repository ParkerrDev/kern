package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	ends := 0
	best := 0
	i := 0
	for i < size {
		place := 1 << (s[i] - '0')
		if ends < place {
			best++
		}
		ends = (ends & (ends - place)) + place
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
