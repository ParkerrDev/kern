package main

import (
	"fmt"
	"os"
)

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		size := len(s)
		total += size
		i, j := 1, 1
		for j < size {
			left := i - 1
			right := j
			for left >= 0 && right < size && s[left] == s[right] {
				total++
				left--
				right++
			}
			next := i + 1
			i = j
			j = next
		}
	}
	fmt.Println(total)
}
