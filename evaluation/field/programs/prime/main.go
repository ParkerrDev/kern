package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	if n < 2 {
		return 0
	}
	p := 2
	for p*p <= n {
		if n%p == 0 {
			return 0
		}
		p++
	}
	return 1
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
