package main

import (
	"fmt"
	"os"
)

func solve(s string) int {
	size := len(s)
	if (size != 5) || (int(s[2]) != 58) {
		return -1
	}
	h := (int(s[0])-48)*10 + int(s[1]) - 48
	m := (int(s[3])-48)*10 + int(s[4]) - 48
	if (h >= 24) || (m >= 60) {
		return -1
	}
	return h*60 + m
}
func main() {
	total := 0
	for _, arg := range os.Args[1:] {
		total += solve(arg)
	}
	fmt.Println(total)
}
