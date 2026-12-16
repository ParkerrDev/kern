package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	i := 2
	v := 0
	for i <= n {
		v = (v + 7) % i
		i++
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
