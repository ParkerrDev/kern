package main

import (
	"fmt"
	"os"
	"strconv"
)

func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		n, _ := strconv.Atoi(arg)
		v := 0
		for i := 2; i <= n; i++ {
			v += 7
			for v >= i {
				v -= i
			}
		}
		total += v
	}
	fmt.Println(total)
}
