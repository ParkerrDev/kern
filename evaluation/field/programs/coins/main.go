package main

import (
	"fmt"
	"os"
	"strconv"
)

func solve(n int) int {
	var table [257]int
	table[0] = 0
	i := 1
	for i <= n {
		v := table[i-1] + 1
		if (i >= 4) && (table[i-4]+1 < v) {
			v = table[i-4] + 1
		}
		if (i >= 7) && (table[i-7]+1 < v) {
			v = table[i-7] + 1
		}
		table[i] = v
		i++
	}
	return table[n]
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		total += solve(n)
	}
	fmt.Println(total)
}
