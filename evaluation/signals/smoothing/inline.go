package main

import (
	"fmt"
	"os"
)

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		if len(s) < 2 {
			continue
		}
		last := int(s[0])
		pair := 96
		for i := 1; i < len(s); i++ {
			x := int(s[i])
			next := last + x
			total += ((pair + next - 192) >> 2) * (i - 1)
			pair = next
			last = x
		}
	}
	fmt.Println(total)
}
