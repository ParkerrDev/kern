package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	i := 1
	v := 0
	for i*i <= n {
		if n%i == 0 {
			v += i
			if i*i < n {
				v += n / i
			}
		}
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
