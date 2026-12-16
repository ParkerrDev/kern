package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	limit := 6 * n + 5
	d := 12
	for d <= limit {
		d += d / 6
	}
	return 7*n + 5 - d
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
