package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	a := 0
	b := 1
	i := 0
	for i < size {
		v := 0
		if int(s[i]) != 48 {
			v = b
		}
		if (i > 0) && ((int(s[i-1]) == 49) || ((int(s[i-1]) == 50) && (int(s[i]) <= 54))) {
			v += a
		}
		a = b
		b = v % 1000003
		i++
	}
	return b
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
