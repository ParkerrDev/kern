package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	a, b, last := 0, 1, 0
	for i := 0; i < len(s); i++ {
		x := int(s[i])
		v := b
		if x == 48 {
			if last < 49 || last > 50 {
				return 0
			}
			v = 0
		}
		if last == 49 || last == 50 && x <= 54 {
			v += a
		}
		if v >= 1000003 {
			v -= 1000003
		}
		a, b, last = b, v, x
	}
	return b
}
func main() {
	total := 0
	for _, s := range os.Args[1:] {
		total += solve(s)
	}
	fmt.Println(total)
}
