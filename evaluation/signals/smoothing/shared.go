package main

import (
	"fmt"
	"os"
)

var total int

func add(s string) {
	if len(s) < 2 {
		return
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

func main() {
	for _, s := range os.Args[1:] {
		add(s)
	}
	fmt.Println(total)
}
