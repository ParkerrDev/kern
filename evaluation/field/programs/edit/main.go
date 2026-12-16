package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	var table [257]int
	half := size / 2
	width := size - half
	j := 0
	for j <= width {
		table[j] = j
		j++
	}
	i := 1
	for i <= half {
		diag := table[0]
		table[0] = i
		j = 1
		for j <= width {
			old := table[j]
			v := diag
			if int(s[i-1]) != int(s[half+j-1]) {
				v++
			}
			if old+1 < v {
				v = old + 1
			}
			if table[j-1]+1 < v {
				v = table[j-1] + 1
			}
			table[j] = v
			diag = old
			j++
		}
		i++
	}
	return table[width]
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
