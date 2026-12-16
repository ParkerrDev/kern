package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	x := n
	v := n
	p := 2
	for p*p <= x {
		if x%p == 0 {
			v -= v / p
			for x%p == 0 {
				x /= p
			}
		}
		p++
	}
	if x > 1 {
		v -= v / x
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
