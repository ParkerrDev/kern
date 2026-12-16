package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	parts := 0
	v := 0
	width := 0
	i := 0
	for i < size {
		if int(s[i]) == 46 {
			if width == 0 {
				return 0
			}
			parts++
			width = 0
			v = 0
		} else {
			if (width > 0) && (v == 0) {
				return 0
			}
			width++
			v = v*10 + int(s[i]) - 48
			if v > 255 {
				return 0
			}
		}
		i++
	}
	if (width > 0) && (parts == 3) {
		return 1
	}
	return 0
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
