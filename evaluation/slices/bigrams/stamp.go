package main

import (
	"fmt"
	"os"
)

var seen [65536]int

func main() {
	total := 0
	for pos := 1; pos < len(os.Args); pos++ {
		s := os.Args[pos]
		for i := 1; i < len(s); i++ {
			key := int(s[i-1])*256 + int(s[i])
			if seen[key] != pos {
				seen[key] = pos
				total++
			}
		}
	}
	fmt.Println(total)
}
