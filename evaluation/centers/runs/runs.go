package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	n := len(s)
	v := 0
	i := 0
	for i < n {
		c := s[i]
		r := i + 1
		for r < n && s[r] == c {
			r++
		}
		width := r - i
		v += width * (width + 1) / 2
		l := i - 1
		i = r
		for l >= 0 && r < n && s[l] == s[r] {
			v++
			l--
			r++
		}
	}
	return v
}

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		total += solve(s)
	}
	fmt.Println(total)
}
