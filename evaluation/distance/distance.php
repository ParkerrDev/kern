<?php
function distance($x, $y) {
    if ($x === "" || $y === "") return strlen($x) + strlen($y);
    if (strlen($x) > strlen($y)) [$x, $y] = [$y, $x];
    $m = strlen($x);
    $row = range(0, $m);
    for ($i = 0; $i < strlen($y); ++$i) {
        $diag = $i;
        $left = $i + 1;
        for ($j = 1; $j <= $m; ++$j) {
            $above = $row[$j];
            $v = $diag + ($y[$i] !== $x[$j - 1]);
            if ($left < $v) $v = $left + 1;
            if ($above < $v) $v = $above + 1;
            $row[$j] = $left = $v;
            $diag = $above;
        }
    }
    return $row[$m];
}

for ($i = 1; $i < $argc; ++$i)
    for ($j = $i + 1; $j < $argc; ++$j)
        echo distance($argv[$i], $argv[$j]), "\n";
