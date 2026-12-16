package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	lo := 0
	hi := n + 1
	for lo+1 < hi {
		mid := (lo + hi) / 2
		if mid*mid <= n {
			lo = mid
		} else {
			hi = mid
		}
	}
	return lo
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
