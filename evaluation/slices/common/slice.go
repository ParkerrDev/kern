package main

import (
	"fmt"
	"os"
	"strings"
)

func solve(s string) int {
	size := len(s)
	half := size / 2
	best := 0
	i := 0
	for i+best < half {
		if strings.Contains(s[half:], s[i:i+best+1]) {
			best++
		} else {
			i++
		}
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
