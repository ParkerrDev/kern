package main

import (
	"fmt"
	"os"
)

func distance(x, y string) int {
	if len(x) > len(y) {
		x, y = y, x
	}
	if len(x) == 0 {
		return len(y)
	}
	var row [1025]int
	for j := 0; j <= len(x); j++ {
		row[j] = j
	}
	for i := 0; i < len(y); i++ {
		diag, left := i, i+1
		for j := 1; j <= len(x); j++ {
			above := row[j]
			if x[j-1] != y[i] {
				diag++
			}
			left = min(diag, above+1, left+1)
			row[j], diag = left, above
		}
	}
	return row[len(x)]
}

func main() {
	for i, a := range os.Args[1:] {
		if len(a) > 1024 {
			os.Exit(2)
		}
		for _, b := range os.Args[i+2:] {
			fmt.Println(distance(a, b))
		}
	}
}
