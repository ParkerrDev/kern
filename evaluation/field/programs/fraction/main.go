package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	a := n
	b := 997
	v := 0
	for b > 0 {
		v += a / b
		r := a % b
		a = b
		b = r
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
