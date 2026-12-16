package main

import (
	"fmt"
	"os"
)

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		for i := 1; i < len(s); i++ {
			d := int(s[i]) - int(s[i-1])
			if d < 0 {
				d = -d
			}
			total += d
		}
	}
	fmt.Println(total)
}
