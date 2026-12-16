package main

import (
	"fmt"
	"os"
)

func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		if len(arg) > 256 {
			os.Exit(2)
		}
		var table [256]int
		n := len(arg)
		m, prev := n/2, 0
		for i := 0; i < m; i++ {
			diag := i
			prev = i + 1
			for j := m; j < n; j++ {
				old := table[j]
				if arg[j] == arg[i] {
					diag--
				}
				prev = min(prev, diag, old+1)
				table[j] = prev
				diag = old
			}
		}
		total += prev + n - m
	}
	fmt.Println(total)
}
