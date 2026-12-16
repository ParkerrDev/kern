package main

import (
	"fmt"
	"os"
	"strconv"
)

func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		x, _ := strconv.Atoi(arg)
		for x > 1 {
			if x&1 != 0 {
				x = 3*x + 1
				total++
			}
			x >>= 1
			total++
		}
	}
	fmt.Println(total)
}
