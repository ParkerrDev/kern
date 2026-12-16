package main

import (
	"fmt"
	"os"
)

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		size := len(s)
		i := 0
		for i < size {
			left := i - 1
			right := i
			for right < size && s[i] == s[right] {
				right++
				total += right - i
			}
			i = right
			for left >= 0 && right < size && s[left] == s[right] {
				total++
				left--
				right++
			}
		}
	}
	fmt.Println(total)
}
