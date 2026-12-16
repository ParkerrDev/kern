package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	x := n
	v := 0
	for x > 1 {
		if x%2 == 0 {
			x /= 2
		} else {
			x = 3*x + 1
		}
		v++
	}
	return v
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
