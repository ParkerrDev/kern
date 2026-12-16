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
		i := 0
		for i < 2*size {
			left := i/2 - 1
			right := (i + 1) / 2
			for left >= 0 && right < size && s[left] == s[right] {
				total++
				left--
				right++
			}
			i++
		}
	}
	fmt.Println(total)
}
