package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	a := 0
	b := 1
	i := 0
	for i < n {
		t := (a + b) % 1000003
		a = b
		b = t
		i++
	}
	return a
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
