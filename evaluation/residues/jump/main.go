package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	limit := 6 * n
	d := 1
	for d <= limit {
		d += (d + 5) / 6
	}
	return 7*n - d
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
