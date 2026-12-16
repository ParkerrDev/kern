package main

import (
	"fmt"
	"os"
)

var mask, up, down [256]uint64

func solve(data string) int {
	n := len(data)
	m := n / 2
	for j := m; j < n; j++ {
		up[j] = 1
		down[j] = 0
	}
	i := 0
	for i < m {
		clear(mask[:])
		stop := i + 64
		if m < stop {
			stop = m
		}
		for i < stop {
			mask[data[i]] |= 1 << (i & 63)
			i++
		}
		k := (i - 1) & 63
		a, b := ^uint64(0), uint64(0)
		for j := m; j < n; j++ {
			y := down[j]
			x := mask[data[j]] | y | b
			h := (((x & a) + a) ^ a) | x
			p, q := b|^(h|a), a&h
			r := (p << 1) | up[j]
			a = (q << 1) | y | ^(x | r)
			b = r & x
			up[j] = (p >> k) & 1
			down[j] = (q >> k) & 1
		}
	}
	score := m
	for j := m; j < n; j++ {
		score += int(up[j]) - int(down[j])
	}
	return score
}

func main() {
	total := 0
	for _, s := range os.Args[1:] {
		if len(s) > 256 {
			os.Exit(2)
		}
		total += solve(s)
	}
	fmt.Println(total)
}
