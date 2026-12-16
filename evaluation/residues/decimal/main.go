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
			b = 0
		}
		if last >= 49 && last*10+x <= 554 {
			b += a
			b %= 1000003
		} else if x == 48 {
			return 0
		}
		a, last = v, x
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
