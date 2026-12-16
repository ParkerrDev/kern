package main

import (
	"fmt"
	"os"
)

func main() {
	total := 0
	var count [2305]int
	for _, s := range os.Args[1:] {
		size := len(s)
		clear(count[:9*size+1])
		sum := 5 * size
		for i := 0; i < size; i++ {
			count[sum]++
			sum += int(s[i]) - 53
			total += count[sum]
		}
	}
	fmt.Println(total)
}
