package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	x := n
	v := 0
	for x > 0 {
		x /= 5
		v += x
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
