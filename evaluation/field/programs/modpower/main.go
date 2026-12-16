package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	x := n
	b := 37
	v := 1
	for x > 0 {
		if x%2 == 1 {
			v = v * b % 1000003
		}
		b = b * b % 1000003
		x /= 2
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
