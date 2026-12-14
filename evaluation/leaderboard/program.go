package main

import (
	"fmt"
	"io"
	"os"
	"strconv"
)

func main() {
	mode, _ := strconv.Atoi(os.Args[1])
	seed, _ := strconv.Atoi(os.Args[2])
	sum := 0
	switch mode {
	case 0:
		sum = seed
	case 1:
		sum = seed
		for range 3000000 {
			sum = sum * 48271 % 2147483647
		}
	case 2:
		for i := 1; i <= 150000; i++ {
			a, b := i+seed, 360360
			for b != 0 {
				a, b = b, a%b
			}
			sum += a
		}
	case 3:
		n := 1000000 + seed
		data := make([]byte, n+1)
		for i := 2; i <= n; i++ {
			if data[i] != 0 {
				continue
			}
			sum++
			for j := i * i; j <= n; j += i {
				data[j] = 1
			}
		}
	case 4:
		data := make([]byte, 1048576)
		if _, err := io.ReadFull(os.Stdin, data); err != nil {
			os.Exit(1)
		}
		prev := seed
		for _, v := range data {
			d := int(v) - prev
			if d < 0 {
				d = -d
			}
			sum += d
			prev = int(v)
		}
	}
	fmt.Println(sum)
}
