package main

import (
	"fmt"
	"os"
	"strconv"
)

func main() {
	if len(os.Args) != 2 {
		os.Exit(64)
	}
	x, err := strconv.ParseInt(os.Args[1], 10, 64)
	if err != nil {
		os.Exit(64)
	}
	fmt.Println(min(max(x, 0), 100))
}
