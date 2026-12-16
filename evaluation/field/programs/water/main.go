package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	left := 0
	right := size - 1
	lo := 0
	hi := 0
	v := 0
	for left <= right {
		x := int(s[left])
		y := int(s[right])
		if x < y {
			if x > lo {
				lo = x
			}
			v += lo - x
			left++
		} else {
			if y > hi {
				hi = y
			}
			v += hi - y
			right--
		}
	}
	return v
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
