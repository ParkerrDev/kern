const kernData = {
  "launchSizes": {
    "BS-BUILD-0066": {
      "Clang": 112816,
      "Clang -O2": 30896,
      "Clang -fno-inline": 71856,
      "GCC": 100512,
      "GCC -O2": 34976,
      "GCC -fno-inline": 71840,
      "Kern": 17683,
      "Previous": 42514,
      "Rust": 493368,
      "Rust -O2": 371512
    },
    "BS-BUILD-0070": {
      "Clang": 1050800,
      "Clang -fno-inline": 612528,
      "GCC": 858272,
      "GCC -fno-inline": 612512,
      "Kern": 172088,
      "Previous": 420514,
      "Rust": 1357368
    },
    "BS-BUILD-0074": {
      "Clang": 10410160,
      "Clang -fno-inline": 6011056,
      "GCC": 8509600,
      "GCC -fno-inline": 6011040,
      "Kern": 1716148,
      "Previous": 4200514,
      "Rust": 9997368
    }
  },
  "process": {
    "ms": {
      "BS-BUILD-0066": [
        [
          "Kern",
          0.178
        ],
        [
          "Prior Kern",
          0.192
        ],
        [
          "GCC -O2",
          0.381
        ],
        [
          "Clang -O2",
          0.385
        ],
        [
          "Clang -fno-inline",
          0.388
        ],
        [
          "GCC -fno-inline",
          0.416
        ],
        [
          "Clang",
          0.426
        ],
        [
          "GCC",
          0.463
        ],
        [
          "Rust -O2",
          0.526
        ],
        [
          "Rust",
          0.64
        ]
      ],
      "BS-BUILD-0070": [
        [
          "Kern",
          0.215
        ],
        [
          "Prior Kern",
          0.311
        ],
        [
          "Clang -fno-inline",
          0.488
        ],
        [
          "GCC -fno-inline",
          0.826
        ],
        [
          "Clang",
          0.867
        ],
        [
          "GCC",
          1.259
        ],
        [
          "Rust",
          1.661
        ]
      ],
      "BS-BUILD-0074": [
        [
          "Kern",
          0.568
        ],
        [
          "Clang -fno-inline",
          1.294
        ],
        [
          "Prior Kern",
          3.456
        ],
        [
          "GCC -fno-inline",
          4.773
        ],
        [
          "Clang",
          6.193
        ],
        [
          "GCC",
          8.787
        ],
        [
          "Rust",
          11.597
        ]
      ]
    },
    "kib": {
      "BS-BUILD-0066": [
        [
          "Kern",
          548
        ],
        [
          "Prior Kern",
          548
        ],
        [
          "GCC",
          1812
        ],
        [
          "Clang -O2",
          1832
        ],
        [
          "GCC -O2",
          1836
        ],
        [
          "Clang",
          1844
        ],
        [
          "Clang -fno-inline",
          1868
        ],
        [
          "GCC -fno-inline",
          1868
        ],
        [
          "Rust -O2",
          2068
        ],
        [
          "Rust",
          2348
        ]
      ],
      "BS-BUILD-0070": [
        [
          "Kern",
          544
        ],
        [
          "Prior Kern",
          560
        ],
        [
          "Clang -fno-inline",
          2276
        ],
        [
          "GCC -fno-inline",
          2296
        ],
        [
          "GCC",
          2596
        ],
        [
          "Clang",
          2852
        ],
        [
          "Rust",
          3100
        ]
      ],
      "BS-BUILD-0074": [
        [
          "Kern",
          1548
        ],
        [
          "Prior Kern",
          4104
        ],
        [
          "Clang -fno-inline",
          5108
        ],
        [
          "GCC -fno-inline",
          5124
        ],
        [
          "GCC",
          8656
        ],
        [
          "Clang",
          11360
        ],
        [
          "Rust",
          11660
        ]
      ]
    },
    "build_ms": {
      "BS-BUILD-0066": [
        [
          "Kern",
          1.626
        ],
        [
          "Prior Kern",
          1.64
        ]
      ],
      "BS-BUILD-0070": [
        [
          "Kern",
          13.715
        ],
        [
          "Prior Kern",
          13.817
        ]
      ],
      "BS-BUILD-0074": [
        [
          "Kern",
          139.374
        ],
        [
          "Prior Kern",
          141.224
        ]
      ]
    }
  },
  "scale": {
    "fast": [
      [
        "lfetch",
        10.058,
        9.496
      ],
      [
        "lfind",
        1.998,
        1.725
      ],
      [
        "lgrep",
        1.737,
        1.601
      ],
      [
        "lls",
        1.676,
        1.542
      ]
    ],
    "optimized": [
      [
        "lfetch",
        9.878,
        9.483
      ],
      [
        "lfind",
        1.997,
        1.709
      ],
      [
        "lgrep",
        1.729,
        1.525
      ],
      [
        "lls",
        1.629,
        1.544
      ]
    ],
    "BS-BUILD-0066": [
      [
        "Kern",
        2.051
      ],
      [
        "Prior Kern",
        2.97
      ],
      [
        "Clang",
        84.262
      ],
      [
        "Rust",
        134.08
      ],
      [
        "GCC",
        248.396
      ]
    ],
    "BS-BUILD-0070": [
      [
        "Kern",
        8.397
      ],
      [
        "Prior Kern",
        18.714
      ],
      [
        "Clang",
        519.664
      ],
      [
        "Rust",
        849.312
      ],
      [
        "GCC",
        2285.263
      ]
    ],
    "BS-BUILD-0074": [
      [
        "Kern",
        87.601
      ],
      [
        "Clang",
        5010.573
      ],
      [
        "Rust",
        8163.823
      ],
      [
        "GCC",
        23456.936
      ]
    ]
  },
  "scaleSizes": {
    "BS-BUILD-0066": {
      "Clang": 112816,
      "GCC": 100512,
      "Kern": 77448,
      "Previous": 82443,
      "Rust": 493368
    },
    "BS-BUILD-0070": {
      "Clang": 1050800,
      "GCC": 858272,
      "Kern": 770448,
      "Previous": 820443,
      "Rust": 1357368
    },
    "BS-BUILD-0074": {
      "Clang": 10410160,
      "GCC": 8509600,
      "Kern": 7700448,
      "Rust": 9997368
    },
    "lfetch/fast": {
      "Kern": 40870,
      "Previous": 40870
    },
    "lfetch/optimized": {
      "Kern": 39534,
      "Previous": 39534
    },
    "lfind/fast": {
      "Kern": 37820,
      "Previous": 37820
    },
    "lfind/optimized": {
      "Kern": 36865,
      "Previous": 36865
    },
    "lgrep/fast": {
      "Kern": 21880,
      "Previous": 21880
    },
    "lgrep/optimized": {
      "Kern": 21436,
      "Previous": 21436
    },
    "lls/fast": {
      "Kern": 17478,
      "Previous": 17478
    },
    "lls/optimized": {
      "Kern": 17142,
      "Previous": 17142
    }
  },
  "orders": {
    "empty": {
      "rows": [
        [
          "Full clamp",
          9.573,
          0.878
        ],
        [
          "Clamp",
          9.188,
          0.426
        ],
        [
          "Median",
          10.025,
          0.49
        ],
        [
          "Between",
          8.976,
          0.534
        ]
      ],
      "rust": 114.311
    },
    "existing": {
      "rows": [
        [
          "Full clamp",
          9.591,
          0.953
        ],
        [
          "Clamp",
          9.973,
          0.475
        ],
        [
          "Median",
          9.877,
          0.559
        ],
        [
          "Between",
          9.297,
          0.633
        ]
      ],
      "rust": 113.821
    }
  },
  "induction": {
    "results": [
      [
        "Kern",
        0.826472,
        115,
        0.63,
        556
      ],
      [
        "Lean",
        242.112715,
        310,
        257.885,
        492788
      ],
      [
        "Bend",
        175.564968,
        542,
        482.733,
        115104
      ]
    ],
    "checks": [
      {
        "rhs": "x",
        "code": "nat {\n  rec plus(x,y) = y | succ(prev)\n  law right_zero(x) =\n    plus(x,0) == x by x\n}",
        "error": null
      },
      {
        "rhs": "succ(x)",
        "code": "nat {\n  rec plus(x,y) = y | succ(prev)\n  law right_zero(x) =\n    plus(x,0) == succ(x) by x\n}",
        "error": "E55"
      },
      {
        "rhs": "0",
        "code": "nat {\n  rec plus(x,y) = y | succ(prev)\n  law right_zero(x) =\n    plus(x,0) == 0 by x\n}",
        "error": "E56"
      }
    ]
  },
  "sets": {
    "results": [
      [
        "Kern",
        0.517009,
        111,
        0.371,
        532
      ],
      [
        "Lean",
        142.419818,
        426,
        152.952,
        494672
      ],
      [
        "Bend",
        99.456186,
        451,
        286.482,
        115244
      ]
    ],
    "checks": [
      {
        "rhs": "xs",
        "code": "seq {\n  zip union(xs:[bool],ys:[bool]) =\n    ys | cons(head,xs)\n    | cons(head || peer,prev)\n  law same(xs:[bool]) =\n    union(xs,xs) == xs by xs\n}",
        "error": null
      },
      {
        "rhs": "cons(true,xs)",
        "code": "seq {\n  zip union(xs:[bool],ys:[bool]) =\n    ys | cons(head,xs)\n    | cons(head || peer,prev)\n  law same(xs:[bool]) =\n    union(xs,xs) == cons(true,xs) by xs\n}",
        "error": "E55"
      },
      {
        "rhs": "nil(bool)",
        "code": "seq {\n  zip union(xs:[bool],ys:[bool]) =\n    ys | cons(head,xs)\n    | cons(head || peer,prev)\n  law same(xs:[bool]) =\n    union(xs,xs) == nil(bool) by xs\n}",
        "error": "E56"
      }
    ]
  },
  "sequences": {
    "results": [
      [
        "Kern",
        0.696149,
        186,
        0.529,
        532
      ],
      [
        "Lean",
        236.284855,
        449,
        261.96,
        493644
      ],
      [
        "Bend",
        194.258409,
        1300,
        529.584,
        124424
      ]
    ],
    "checks": [
      {
        "rhs": "len(xs)",
        "code": "seq {\n  rec map(xs:[A],f:A>B) =\n    nil(B) | cons(f(head),prev)\n  law size(xs:[A],f:A>B) =\n    len(map(xs,f)) == len(xs) by xs\n}",
        "error": null
      },
      {
        "rhs": "1",
        "code": "seq {\n  rec map(xs:[A],f:A>B) =\n    nil(B) | cons(f(head),prev)\n  law size(xs:[A],f:A>B) =\n    len(map(xs,f)) == 1 by xs\n}",
        "error": "E55"
      },
      {
        "rhs": "0",
        "code": "seq {\n  rec map(xs:[A],f:A>B) =\n    nil(B) | cons(f(head),prev)\n  law size(xs:[A],f:A>B) =\n    len(map(xs,f)) == 0 by xs\n}",
        "error": "E56"
      }
    ]
  },
  "sessions": {
    "pair": [
      [
        "lfetch",
        22.686,
        14.843
      ],
      [
        "clamp",
        19.846,
        10.718
      ],
      [
        "sum",
        20.931,
        11.523
      ],
      [
        "lfind",
        3.222,
        3.619
      ],
      [
        "lgrep",
        2.657,
        2.912
      ],
      [
        "lls",
        2.452,
        2.787
      ]
    ],
    "check": [
      [
        "lfetch",
        11.23,
        12.034
      ],
      [
        "clamp",
        9.907,
        9.924
      ],
      [
        "sum",
        10.453,
        10.543
      ],
      [
        "lfind",
        1.468,
        1.524
      ],
      [
        "lgrep",
        1.17,
        1.18
      ],
      [
        "lls",
        1.082,
        1.121
      ]
    ],
    "build": [
      [
        "lfetch",
        11.539,
        2.652
      ],
      [
        "clamp",
        9.115,
        0.426
      ],
      [
        "sum",
        10.212,
        0.478
      ],
      [
        "lfind",
        1.762,
        1.787
      ],
      [
        "lgrep",
        1.457,
        1.375
      ],
      [
        "lls",
        1.356,
        1.286
      ]
    ]
  },
  "incremental": {
    "edit": [
      [
        "No edit",
        0.917,
        0.802
      ],
      [
        "Output buffer",
        34.185,
        0.919
      ],
      [
        "Tie rule",
        34.0,
        10.479
      ],
      [
        "Extra law",
        34.998,
        11.301
      ],
      [
        "Slot formula",
        34.145,
        30.969
      ],
      [
        "Pair selection",
        33.877,
        33.687
      ],
      [
        "False law",
        41.725,
        19.051
      ]
    ],
    "combined": [
      [
        "No edit",
        34.38,
        34.542
      ],
      [
        "Output buffer",
        67.893,
        35.073
      ],
      [
        "Tie rule",
        67.344,
        43.807
      ],
      [
        "Extra law",
        68.306,
        44.931
      ],
      [
        "Slot formula",
        67.889,
        64.168
      ],
      [
        "Pair selection",
        67.241,
        67.314
      ],
      [
        "False law",
        74.178,
        52.647
      ]
    ]
  },
  "dependencies": {
    "recheck": [
      [
        "No edit",
        0.789,
        0.784
      ],
      [
        "Output buffer",
        0.878,
        0.796
      ],
      [
        "Tie rule",
        11.161,
        11.42
      ],
      [
        "Extra law",
        12.311,
        12.068
      ],
      [
        "Slot formula",
        32.001,
        31.998
      ],
      [
        "Pair selection",
        35.337,
        12.587
      ],
      [
        "False law",
        21.862,
        21.805
      ],
      [
        "Row count",
        218.506,
        228.471
      ],
      [
        "Progress bar",
        283.533,
        202.373
      ],
      [
        "Stale click",
        430.075,
        434.643
      ]
    ],
    "total": [
      [
        "No edit",
        35.686,
        35.799
      ],
      [
        "Output buffer",
        36.487,
        35.966
      ],
      [
        "Tie rule",
        46.22,
        46.646
      ],
      [
        "Extra law",
        47.667,
        47.362
      ],
      [
        "Slot formula",
        67.076,
        67.302
      ],
      [
        "Pair selection",
        70.429,
        48.273
      ],
      [
        "False law",
        56.932,
        57.161
      ],
      [
        "Row count",
        419.722,
        431.025
      ],
      [
        "Progress bar",
        487.498,
        405.881
      ],
      [
        "Stale click",
        633.658,
        638.083
      ]
    ]
  },
  "dispatch": {
    "recheck": [
      [
        "No edit",
        0.804,
        0.802
      ],
      [
        "Output buffer",
        0.783,
        0.833
      ],
      [
        "Tie rule",
        10.986,
        10.953
      ],
      [
        "Extra law",
        11.993,
        11.435
      ],
      [
        "Slot formula",
        31.847,
        31.777
      ],
      [
        "Pair selection",
        11.8,
        12.039
      ],
      [
        "False law",
        20.813,
        20.118
      ],
      [
        "Row count",
        231.208,
        31.389
      ],
      [
        "Progress bar",
        203.623,
        18.383
      ],
      [
        "Stale click",
        434.769,
        29.66
      ]
    ],
    "total": [
      [
        "No edit",
        35.669,
        35.636
      ],
      [
        "Output buffer",
        35.9,
        35.882
      ],
      [
        "Tie rule",
        45.738,
        45.941
      ],
      [
        "Extra law",
        47.117,
        46.732
      ],
      [
        "Slot formula",
        66.93,
        66.469
      ],
      [
        "Pair selection",
        47.035,
        46.739
      ],
      [
        "False law",
        54.909,
        55.339
      ],
      [
        "Row count",
        435.978,
        235.089
      ],
      [
        "Progress bar",
        407.088,
        221.04
      ],
      [
        "Stale click",
        635.226,
        233.573
      ]
    ]
  },
  "checks": [
    {
      "cap": 99,
      "rule": "range",
      "source": "fn main(x) = clamp(x,0,99)",
      "path": "examples/ceiling.laws.kn",
      "error": null,
      "law": "never outside(x) = main(x)<0 || main(x)>100",
      "x": 101,
      "output": 99,
      "alternative": null
    },
    {
      "cap": 99,
      "rule": "loose",
      "source": "fn main(x) = clamp(x,0,99)",
      "path": "bench/compact/clamp.loose.kn",
      "error": "E69",
      "law": "spec(x) = 0<=out<=clamp(x,0,100)",
      "x": 1,
      "output": 1,
      "alternative": 0
    },
    {
      "cap": 99,
      "rule": "exact",
      "source": "fn main(x) = clamp(x,0,99)",
      "path": "examples/specs/clamp.kn",
      "error": "E34",
      "law": "spec(x) = out == clamp(x,0,100)",
      "x": 100,
      "output": 99,
      "alternative": null
    },
    {
      "cap": 100,
      "rule": "range",
      "source": "fn main(x) = clamp(x,0,100)",
      "path": "examples/ceiling.laws.kn",
      "error": null,
      "law": "never outside(x) = main(x)<0 || main(x)>100",
      "x": 101,
      "output": 100,
      "alternative": null
    },
    {
      "cap": 100,
      "rule": "loose",
      "source": "fn main(x) = clamp(x,0,100)",
      "path": "bench/compact/clamp.loose.kn",
      "error": "E69",
      "law": "spec(x) = 0<=out<=clamp(x,0,100)",
      "x": 100,
      "output": 100,
      "alternative": 0
    },
    {
      "cap": 100,
      "rule": "exact",
      "source": "fn main(x) = clamp(x,0,100)",
      "path": "examples/specs/clamp.kn",
      "error": null,
      "law": "spec(x) = out == clamp(x,0,100)",
      "x": 101,
      "output": 100,
      "alternative": null
    },
    {
      "cap": 101,
      "rule": "range",
      "source": "fn main(x) = clamp(x,0,101)",
      "path": "examples/ceiling.laws.kn",
      "error": "E35",
      "law": "never outside(x) = main(x)<0 || main(x)>100",
      "x": 101,
      "output": 101,
      "alternative": null
    },
    {
      "cap": 101,
      "rule": "loose",
      "source": "fn main(x) = clamp(x,0,101)",
      "path": "bench/compact/clamp.loose.kn",
      "error": "E34",
      "law": "spec(x) = 0<=out<=clamp(x,0,100)",
      "x": 101,
      "output": 101,
      "alternative": null
    },
    {
      "cap": 101,
      "rule": "exact",
      "source": "fn main(x) = clamp(x,0,101)",
      "path": "examples/specs/clamp.kn",
      "error": "E34",
      "law": "spec(x) = out == clamp(x,0,100)",
      "x": 101,
      "output": 101,
      "alternative": null
    }
  ],
  "wordChecks": [
    {
      "mask": "0",
      "value": "42",
      "code": "E35"
    },
    {
      "mask": "1",
      "value": "43",
      "code": null
    },
    {
      "mask": "5",
      "value": "47",
      "code": null
    },
    {
      "mask": "-9223372036854775808",
      "value": "-9223372036854775766",
      "code": null
    }
  ],
  "metrics": {
    "Kern": {
      "program": 12.666666666666666,
      "task": 50.333333333333336,
      "result": 50.333333333333336,
      "clamp": 12,
      "median": 12,
      "between": 14,
      "bytes": 580,
      "build": 0.365314,
      "process": 223.224,
      "rss": 16
    },
    "C": {
      "program": 100.66666666666667,
      "task": 138.33333333333334,
      "result": 138.33333333333334,
      "clamp": 112,
      "median": 109,
      "between": 81,
      "bytes": 14496,
      "build": 36.077991,
      "process": 467.71500000000003,
      "rss": 1988
    },
    "C++": {
      "program": 105.33333333333333,
      "task": 143.0,
      "result": 143.0,
      "clamp": 126,
      "median": 103,
      "between": 87,
      "bytes": 14480,
      "build": 224.521989,
      "process": 1033.6555,
      "rss": 4212
    },
    "Rust": {
      "program": 121.0,
      "task": 158.66666666666666,
      "result": 158.66666666666666,
      "clamp": 98,
      "median": 131,
      "between": 134,
      "bytes": 371592,
      "build": 149.929275,
      "process": 591.983,
      "rss": 2356
    },
    "Strict": {
      "program": 40.666666666666664,
      "task": 78.33333333333333,
      "result": 78.33333333333333,
      "clamp": 43,
      "median": 36,
      "between": 43,
      "bytes": 648,
      "build": 10.477134,
      "process": 228.029,
      "rss": 16
    },
    "Bend": {
      "program": 217.33333333333334,
      "task": 255.0,
      "result": 255.0,
      "clamp": 255,
      "median": 198,
      "between": 199,
      "bytes": 50064,
      "build": 722.068529,
      "process": 624.3645,
      "rss": 2500
    },
    "Go": {
      "program": 87.66666666666667,
      "task": 125.33333333333333,
      "result": 125.33333333333333,
      "clamp": 80,
      "median": 86,
      "between": 97,
      "bytes": 1601698,
      "build": 85.275972,
      "process": 844.2605000000001,
      "rss": 2024
    },
    "Lean": {
      "program": 62.0,
      "task": 99.66666666666667,
      "result": 99.66666666666667,
      "clamp": 59,
      "median": 63,
      "between": 64,
      "bytes": 4484400,
      "build": 419.860402,
      "process": 2272.4445,
      "rss": 9316
    },
    "Swift": {
      "program": 39.333333333333336,
      "task": 77.0,
      "result": 77.0,
      "clamp": 44,
      "median": 23,
      "between": 51,
      "bytes": 22368,
      "build": 386.793791,
      "process": 2495.2015,
      "rss": 9696
    },
    "Zig": {
      "program": 149.33333333333334,
      "task": 187.0,
      "result": 187.0,
      "clamp": 130,
      "median": 162,
      "between": 156,
      "bytes": 6008,
      "build": 101.36443,
      "process": 540.7909999999999,
      "rss": 2176
    },
    "Zero": {
      "program": 172.0,
      "task": 209.66666666666666,
      "result": 209.66666666666666,
      "clamp": 116,
      "median": 231,
      "between": 169,
      "bytes": 36296,
      "build": 34.815537,
      "process": 437.172,
      "rss": 1676
    },
    "Python": {
      "program": 21.333333333333332,
      "task": 59.0,
      "result": 59.0,
      "clamp": 22,
      "median": 17,
      "between": 25,
      "bytes": null,
      "build": null,
      "process": 9777.749,
      "rss": 9896
    },
    "Ruby": {
      "program": 20.0,
      "task": 57.666666666666664,
      "result": 57.666666666666664,
      "clamp": 19,
      "median": 12,
      "between": 29,
      "bytes": null,
      "build": null,
      "process": 35692.003500000006,
      "rss": 13564
    },
    "Lua": {
      "program": 30.333333333333332,
      "task": 68.0,
      "result": 68.0,
      "clamp": 24,
      "median": 30,
      "between": 37,
      "bytes": null,
      "build": null,
      "process": 654.4314999999999,
      "rss": 2692
    },
    "ASM x86-64": {
      "program": 194.0,
      "task": 231.66666666666666,
      "result": 231.66666666666666,
      "clamp": 138,
      "median": 243,
      "between": 201
    },
    "Cobalt": {
      "program": 156.0,
      "task": 193.66666666666666,
      "result": 193.66666666666666,
      "clamp": 149,
      "median": 191,
      "between": 128
    },
    "D": {
      "program": 31.666666666666668,
      "task": 69.33333333333333,
      "result": 69.33333333333333,
      "clamp": 29,
      "median": 31,
      "between": 35
    },
    "Dart": {
      "program": 30.666666666666668,
      "task": 68.33333333333333,
      "result": 68.33333333333333,
      "clamp": 24,
      "median": 25,
      "between": 43
    },
    "Elixir": {
      "program": 30.666666666666668,
      "task": 68.33333333333333,
      "result": 68.33333333333333,
      "clamp": 25,
      "median": 28,
      "between": 39
    },
    "Haskell": {
      "program": 34.666666666666664,
      "task": 72.33333333333333,
      "result": 72.33333333333333,
      "clamp": 32,
      "median": 34,
      "between": 38
    },
    "HolyC": {
      "program": 73.33333333333333,
      "task": 111.0,
      "result": 111.0,
      "clamp": 63,
      "median": 98,
      "between": 59
    },
    "Julia": {
      "program": 13.0,
      "task": 50.666666666666664,
      "result": 50.666666666666664,
      "clamp": 16,
      "median": 11,
      "between": 12
    },
    "Mojo": {
      "program": 49.0,
      "task": 86.66666666666667,
      "result": 86.66666666666667,
      "clamp": 27,
      "median": 60,
      "between": 60
    },
    "R": {
      "program": 21.666666666666668,
      "task": 59.333333333333336,
      "result": 59.333333333333336,
      "clamp": 24,
      "median": 19,
      "between": 22
    }
  },
  "matched": {
    "clamp": {
      "Kern": {
        "process": 158.111,
        "rss": 16,
        "build": 0.236113,
        "bytes": 580
      },
      "Strict": {
        "process": 161.094,
        "rss": 16,
        "build": 0.251745,
        "bytes": 580
      },
      "C": {
        "process": 363.775,
        "rss": 1984,
        "build": 23.243426,
        "bytes": 14496
      },
      "Clang": {
        "process": 386.499,
        "rss": 1988,
        "build": 33.077779,
        "bytes": 14512
      },
      "C++": {
        "process": 834.286,
        "rss": 4204,
        "build": 153.151327,
        "bytes": 14480
      },
      "Rust": {
        "process": 497.234,
        "rss": 2352,
        "build": 99.232312,
        "bytes": 371592
      },
      "Go": {
        "process": 677.57,
        "rss": 2036,
        "build": 57.951093,
        "bytes": 1601698
      },
      "ASM x86-64": {
        "process": 345.198,
        "rss": 1988,
        "build": 9.08091,
        "bytes": 14480
      },
      "Python": {
        "process": 7973.522,
        "rss": 10056
      },
      "Ruby": {
        "process": 24048.118,
        "rss": 13344
      },
      "Lua": {
        "process": 504.545,
        "rss": 2676
      }
    },
    "median": {
      "Kern": {
        "process": 159.431,
        "rss": 16,
        "build": 0.22385,
        "bytes": 588
      },
      "Strict": {
        "process": 152.824,
        "rss": 20,
        "build": 0.260551,
        "bytes": 588
      },
      "C": {
        "process": 363.645,
        "rss": 1988,
        "build": 22.911339,
        "bytes": 14480
      },
      "Clang": {
        "process": 387.047,
        "rss": 1988,
        "build": 32.442151,
        "bytes": 14496
      },
      "C++": {
        "process": 841.063,
        "rss": 4212,
        "build": 127.413626,
        "bytes": 14480
      },
      "Rust": {
        "process": 496.388,
        "rss": 2356,
        "build": 99.801845,
        "bytes": 371376
      },
      "Go": {
        "process": 683.13,
        "rss": 2036,
        "build": 56.368415,
        "bytes": 1601698
      },
      "ASM x86-64": {
        "process": 347.107,
        "rss": 1988,
        "build": 8.976518,
        "bytes": 14480
      },
      "Python": {
        "process": 8066.387,
        "rss": 10052
      },
      "Ruby": {
        "process": 24017.395,
        "rss": 13352
      },
      "Lua": {
        "process": 490.847,
        "rss": 2680
      }
    },
    "between": {
      "Kern": {
        "process": 157.813,
        "rss": 16,
        "build": 0.242374,
        "bytes": 596
      },
      "Strict": {
        "process": 156.187,
        "rss": 16,
        "build": 0.321007,
        "bytes": 596
      },
      "C": {
        "process": 361.024,
        "rss": 1988,
        "build": 22.757649,
        "bytes": 14480
      },
      "Clang": {
        "process": 388.618,
        "rss": 1988,
        "build": 32.867936,
        "bytes": 14496
      },
      "C++": {
        "process": 833.792,
        "rss": 4208,
        "build": 46.333916,
        "bytes": 14480
      },
      "Rust": {
        "process": 495.005,
        "rss": 2352,
        "build": 98.517011,
        "bytes": 371376
      },
      "Go": {
        "process": 681.046,
        "rss": 2040,
        "build": 57.296519,
        "bytes": 1601698
      },
      "ASM x86-64": {
        "process": 355.059,
        "rss": 1988,
        "build": 8.960063,
        "bytes": 14480
      },
      "Python": {
        "process": 7632.569,
        "rss": 9996
      },
      "Ruby": {
        "process": 23712.693,
        "rss": 13344
      },
      "Lua": {
        "process": 492.837,
        "rss": 2684
      }
    }
  },
  "strictBuilds": {
    "between/C": [
      69.92,
      66.87,
      72.72
    ],
    "between/Clang": [
      101.35,
      97.23,
      105.82
    ],
    "between/Rust": [
      302.91,
      290.01,
      315.66
    ],
    "clamp/C": [
      89.77,
      78.66,
      98.52
    ],
    "clamp/Clang": [
      126.69,
      112.47,
      137.87
    ],
    "clamp/Rust": [
      374.68,
      329.16,
      409.37
    ],
    "median/C": [
      84.66,
      79.8,
      89.44
    ],
    "median/Clang": [
      121.14,
      114.43,
      127.8
    ],
    "median/Rust": [
      362.78,
      342.59,
      383.17
    ]
  },
  "utilities": {
    "literal": {
      "Kern": {
        "wall": 15.803482500000001,
        "cpu": 43.4405,
        "pss": 2649,
        "rss": 6744,
        "processes": 17,
        "bytes": 21436
      },
      "Blood": {
        "wall": 27.3658175,
        "cpu": 24.7215,
        "pss": 6501,
        "rss": 8260,
        "processes": 1,
        "bytes": 3116040
      },
      "Blood -j1": {
        "wall": 27.171906,
        "cpu": 24.4155,
        "pss": 6501,
        "rss": 8284,
        "processes": 1,
        "bytes": 3116040
      },
      "Rust": {
        "wall": 19.1908075,
        "cpu": 55.281,
        "pss": 12127,
        "rss": 14236,
        "processes": 1,
        "bytes": 4268912
      },
      "Rust -j1": {
        "wall": 39.665048999999996,
        "cpu": 39.3225,
        "pss": 6083,
        "rss": 8120,
        "processes": 1,
        "bytes": 4268912
      },
      "Kern -j1": {
        "wall": 25.097807,
        "cpu": 24.6945,
        "pss": 416,
        "rss": 416,
        "processes": 1,
        "bytes": 21436
      }
    },
    "matching": {
      "Kern": {
        "wall": 5.6982515,
        "cpu": 26.3815,
        "pss": 1368,
        "rss": 5480,
        "processes": 17,
        "bytes": 21436
      },
      "Blood": {
        "wall": 15.811284,
        "cpu": 15.4565,
        "pss": 4465,
        "rss": 6260,
        "processes": 1,
        "bytes": 3116040
      },
      "Blood -j1": {
        "wall": 15.952889500000001,
        "cpu": 15.548,
        "pss": 4473,
        "rss": 6320,
        "processes": 1,
        "bytes": 3116040
      },
      "Rust": {
        "wall": 12.6845395,
        "cpu": 41.434,
        "pss": 5759,
        "rss": 9544,
        "processes": 1,
        "bytes": 4268912
      },
      "Rust -j1": {
        "wall": 32.2503405,
        "cpu": 31.7935,
        "pss": 6067,
        "rss": 8092,
        "processes": 1,
        "bytes": 4268912
      },
      "Kern -j1": {
        "wall": 13.269179000000001,
        "cpu": 12.9545,
        "pss": 352,
        "rss": 352,
        "processes": 1,
        "bytes": 21436
      }
    },
    "lines": {
      "Kern": {
        "wall": 11.765378,
        "cpu": 43.9855,
        "pss": 786,
        "rss": 5116,
        "processes": 17,
        "bytes": 21436
      },
      "Blood": {
        "wall": 32.8889775,
        "cpu": 32.266,
        "pss": 6260,
        "rss": 8040,
        "processes": 1,
        "bytes": 3116040
      },
      "Blood -j1": {
        "wall": 29.8314775,
        "cpu": 29.0775,
        "pss": 6288,
        "rss": 8024,
        "processes": 1,
        "bytes": 3116040
      },
      "Rust": {
        "wall": 16.7198065,
        "cpu": 71.213,
        "pss": 7268,
        "rss": 9524,
        "processes": 1,
        "bytes": 4268912
      },
      "Rust -j1": {
        "wall": 52.7119565,
        "cpu": 51.982,
        "pss": 6139,
        "rss": 8164,
        "processes": 1,
        "bytes": 4268912
      },
      "Kern -j1": {
        "wall": 28.6764995,
        "cpu": 27.81,
        "pss": 348,
        "rss": 348,
        "processes": 1,
        "bytes": 21436
      }
    },
    "alternatives": {
      "Kern": {
        "wall": 12.178302500000001,
        "cpu": 47.78,
        "pss": 2118,
        "rss": 6268,
        "processes": 17,
        "bytes": 21436
      },
      "Blood": {
        "wall": 31.6751665,
        "cpu": 30.4885,
        "pss": 6045,
        "rss": 7832,
        "processes": 1,
        "bytes": 3116040
      },
      "Blood -j1": {
        "wall": 32.479101,
        "cpu": 30.8825,
        "pss": 5933,
        "rss": 7712,
        "processes": 1,
        "bytes": 3116040
      },
      "Rust": {
        "wall": 14.698136,
        "cpu": 55.833,
        "pss": 6118,
        "rss": 9828,
        "processes": 1,
        "bytes": 4268912
      },
      "Rust -j1": {
        "wall": 40.4152365,
        "cpu": 40.0,
        "pss": 6207,
        "rss": 8240,
        "processes": 1,
        "bytes": 4268912
      },
      "Kern -j1": {
        "wall": 29.483462,
        "cpu": 29.0755,
        "pss": 368,
        "rss": 368,
        "processes": 1,
        "bytes": 21436
      }
    },
    "files": {
      "Kern": {
        "wall": 2.416808,
        "cpu": 8.8965,
        "pss": 656,
        "rss": 1564,
        "processes": 9,
        "bytes": 36865
      },
      "Blood": {
        "wall": 2.594233,
        "cpu": 12.379,
        "pss": 1886,
        "rss": 6124,
        "processes": 1,
        "bytes": 3116040
      },
      "Blood -j1": {
        "wall": 6.9145565,
        "cpu": 6.4645,
        "pss": 3129,
        "rss": 4980,
        "processes": 1,
        "bytes": 3116040
      },
      "Rust": {
        "wall": 4.933662,
        "cpu": 14.3375,
        "pss": 3028,
        "rss": 6572,
        "processes": 1,
        "bytes": 4268912
      },
      "Rust -j1": {
        "wall": 6.409732,
        "cpu": 6.2845,
        "pss": 3213,
        "rss": 5092,
        "processes": 1,
        "bytes": 4268912
      },
      "Kern -j1": {
        "wall": 4.8547365,
        "cpu": 4.765,
        "pss": 128,
        "rss": 128,
        "processes": 1,
        "bytes": 36865
      }
    },
    "paths": {
      "Kern": {
        "wall": 59.853737,
        "cpu": 804.6675,
        "pss": 1133,
        "rss": 2236,
        "processes": 17,
        "bytes": 36865
      },
      "Blood": {
        "wall": 76.6075095,
        "cpu": 1452.645,
        "pss": 16597,
        "rss": 18628,
        "processes": 1,
        "bytes": 1743888
      },
      "Blood -j1": {
        "wall": 269.642686,
        "cpu": 254.097,
        "pss": 2052,
        "rss": 3876,
        "processes": 1,
        "bytes": 1743888
      },
      "Rust": {
        "wall": 70.303719,
        "cpu": 1524.526,
        "pss": 38175,
        "rss": 41896,
        "processes": 1,
        "bytes": 3615848
      },
      "Rust -j1": {
        "wall": 413.3505105,
        "cpu": 812.577,
        "pss": 5944,
        "rss": 9780,
        "processes": 1,
        "bytes": 3615848
      },
      "Kern -j1": {
        "wall": 259.4157365,
        "cpu": 258.062,
        "pss": 132,
        "rss": 132,
        "processes": 1,
        "bytes": 36865
      }
    },
    "jpg": {
      "Kern": {
        "wall": 58.152202,
        "cpu": 747.0695,
        "pss": 1148,
        "rss": 2372,
        "processes": 17,
        "bytes": 36865
      },
      "Blood": {
        "wall": 76.17309399999999,
        "cpu": 1511.425,
        "pss": 13662,
        "rss": 15712,
        "processes": 1,
        "bytes": 1743888
      },
      "Blood -j1": {
        "wall": 224.7423755,
        "cpu": 223.473,
        "pss": 2053,
        "rss": 3900,
        "processes": 1,
        "bytes": 1743888
      },
      "Rust": {
        "wall": 68.818471,
        "cpu": 1615.5135,
        "pss": 26572,
        "rss": 30408,
        "processes": 1,
        "bytes": 3615848
      },
      "Rust -j1": {
        "wall": 358.89183,
        "cpu": 362.244,
        "pss": 6398,
        "rss": 10236,
        "processes": 1,
        "bytes": 3615848
      },
      "Kern -j1": {
        "wall": 253.2954295,
        "cpu": 252.2375,
        "pss": 136,
        "rss": 136,
        "processes": 1,
        "bytes": 36865
      }
    },
    "links": {
      "Kern": {
        "wall": 61.652198999999996,
        "cpu": 792.648,
        "pss": 1127,
        "rss": 2168,
        "processes": 17,
        "bytes": 36865
      },
      "Blood": {
        "wall": 84.943366,
        "cpu": 1563.6085,
        "pss": 13249,
        "rss": 15260,
        "processes": 1,
        "bytes": 1743888
      },
      "Blood -j1": {
        "wall": 238.241354,
        "cpu": 227.4815,
        "pss": 1965,
        "rss": 3788,
        "processes": 1,
        "bytes": 1743888
      },
      "Rust": {
        "wall": 79.400234,
        "cpu": 1626.123,
        "pss": 22471,
        "rss": 26248,
        "processes": 1,
        "bytes": 3615848
      },
      "Rust -j1": {
        "wall": 374.628876,
        "cpu": 365.43,
        "pss": 5298,
        "rss": 9136,
        "processes": 1,
        "bytes": 3615848
      },
      "Kern -j1": {
        "wall": 270.320532,
        "cpu": 259.5195,
        "pss": 132,
        "rss": 132,
        "processes": 1,
        "bytes": 36865
      }
    }
  },
  "cpuPrograms": [
    [
      "Kern",
      1106,
      9888,
      1287
    ],
    [
      "Previous Kern",
      1106,
      9608,
      1287
    ],
    [
      "Rust",
      2444,
      516088,
      null
    ],
    [
      "C (GCC)",
      1829,
      16664,
      null
    ],
    [
      "C (Clang)",
      1829,
      16680,
      null
    ]
  ],
  "patternPrograms": [
    [
      "Kern",
      1106,
      9608,
      1287
    ],
    [
      "Previous Kern",
      1106,
      8932,
      1287
    ],
    [
      "Rust",
      2444,
      516088,
      null
    ],
    [
      "C (GCC)",
      1829,
      16664,
      null
    ],
    [
      "C (Clang)",
      1829,
      16680,
      null
    ]
  ],
  "cpu": {
    "cpu-process/Previous/64": [
      [
        "Scan",
        295.494,
        299.827,
        0.9719616104693793,
        0.721304796753456,
        1.265335853217143
      ],
      [
        "Copy",
        285.385,
        306.454,
        1.0634152034950788,
        0.891743588122257,
        1.2720274789601622
      ],
      [
        "Compare",
        303.749,
        299.787,
        0.9874463887828206,
        0.8328986417481423,
        1.1976536050852358
      ],
      [
        "Parse",
        308.818,
        316.473,
        0.9649927648905101,
        0.7785070079889501,
        1.1964327817655873
      ],
      [
        "Checked sum",
        314.172,
        260.707,
        0.9240945827203283,
        0.7666361179977503,
        1.1151821033337823
      ],
      [
        "Modular sum",
        302.255,
        279.575,
        0.9833148062114193,
        0.7739173750664992,
        1.2338434770680096
      ],
      [
        "Stable sort",
        259.118,
        264.558,
        0.9636137960805751,
        0.7542352388095637,
        1.2170156091709814
      ],
      [
        "Map lookup",
        295.798,
        341.328,
        1.0385322556760668,
        0.8302475672995594,
        1.2688463484692447
      ]
    ],
    "cpu-process/Previous/4096": [
      [
        "Scan",
        327.026,
        292.964,
        0.9794001135217182,
        0.8044166791848312,
        1.1770997941107715
      ],
      [
        "Copy",
        313.341,
        318.735,
        1.0173927568615864,
        0.8409739738279849,
        1.216775141288052
      ],
      [
        "Compare",
        313.911,
        321.187,
        0.9957594497666916,
        0.8569255883392205,
        1.1924762887588287
      ],
      [
        "Parse",
        301.736,
        291.708,
        0.9717996853616446,
        0.7655906772802837,
        1.1956801150280445
      ],
      [
        "Checked sum",
        314.92,
        269.688,
        0.9299821065923687,
        0.7373338504414042,
        1.1398285178981555
      ],
      [
        "Modular sum",
        316.015,
        297.856,
        0.9602162106382657,
        0.7937875722286702,
        1.1576950675513633
      ],
      [
        "Stable sort",
        332.553,
        311.745,
        0.9404776918674631,
        0.7520855705900207,
        1.1409182177835546
      ],
      [
        "Map lookup",
        306.207,
        322.708,
        1.0350372730236288,
        0.8345086448626572,
        1.2502375188902515
      ]
    ],
    "cpu-process/Previous/1048576": [
      [
        "Scan",
        1248.68,
        1225.053,
        0.9997801579516924,
        0.9161139233505565,
        1.0896772627808478
      ],
      [
        "Copy",
        3357.569,
        3253.755,
        0.9989263896477939,
        0.9098514010292019,
        1.0980618042279822
      ],
      [
        "Compare",
        2098.567,
        2097.434,
        1.0082488555866593,
        0.9226552382965875,
        1.0977318493569597
      ],
      [
        "Parse",
        2024.653,
        1936.654,
        0.9558685443025331,
        0.883144184717667,
        1.0443422082250875
      ],
      [
        "Checked sum",
        1292.312,
        1252.19,
        0.9538649509878978,
        0.8616915889222023,
        1.0519063417882641
      ],
      [
        "Modular sum",
        1276.491,
        1260.388,
        0.9995407163851976,
        0.9213230977528352,
        1.085129186423465
      ],
      [
        "Stable sort",
        2041.859,
        2127.617,
        1.0294375182207425,
        0.8897604383013571,
        1.1881148751880197
      ],
      [
        "Map lookup",
        2756.83,
        2614.777,
        0.933699446839416,
        0.7780518076992641,
        1.0670345562645716
      ]
    ],
    "cpu-process/Rust/64": [
      [
        "Scan",
        646.077,
        299.827,
        0.47416447756398206,
        0.400352404321679,
        0.5996564274880393
      ],
      [
        "Copy",
        626.866,
        306.454,
        0.5002621136105206,
        0.42959115248113494,
        0.5770005918864503
      ],
      [
        "Compare",
        643.267,
        299.787,
        0.4449701045456656,
        0.3807575327414383,
        0.5092172822011585
      ],
      [
        "Parse",
        653.539,
        316.473,
        0.5073462139204753,
        0.430234769626746,
        0.6020769008586453
      ],
      [
        "Checked sum",
        568.517,
        260.707,
        0.4681594292180769,
        0.4068720266296833,
        0.5631655682644559
      ],
      [
        "Modular sum",
        590.021,
        279.575,
        0.48599581728007385,
        0.4111367941921846,
        0.5896886045899389
      ],
      [
        "Stable sort",
        584.729,
        264.558,
        0.47670656593480715,
        0.4025253290291172,
        0.5584032794938361
      ],
      [
        "Map lookup",
        608.992,
        341.328,
        0.5045521346551982,
        0.3923894479079262,
        0.6358287683067925
      ]
    ],
    "cpu-process/Rust/4096": [
      [
        "Scan",
        634.157,
        292.964,
        0.4769845131187947,
        0.4017830967750711,
        0.5568236994673287
      ],
      [
        "Copy",
        666.476,
        318.735,
        0.5010867018009416,
        0.3989966479227297,
        0.6375493444468399
      ],
      [
        "Compare",
        659.894,
        321.187,
        0.46811217950053696,
        0.3727142799310595,
        0.5617908445596526
      ],
      [
        "Parse",
        626.934,
        291.708,
        0.4755874509570307,
        0.3884676767019427,
        0.592652855443717
      ],
      [
        "Checked sum",
        640.623,
        269.688,
        0.4434532205771165,
        0.3790984328632927,
        0.514846331098067
      ],
      [
        "Modular sum",
        641.38,
        297.856,
        0.4734429971235156,
        0.3881212314939013,
        0.5927886006622929
      ],
      [
        "Stable sort",
        656.484,
        311.745,
        0.4678746891803151,
        0.40997851879429187,
        0.5329410822628701
      ],
      [
        "Map lookup",
        624.932,
        322.708,
        0.5045315670825608,
        0.4213276484795032,
        0.6023167547636932
      ]
    ],
    "cpu-process/Rust/1048576": [
      [
        "Scan",
        1949.706,
        1225.053,
        0.6198151317154973,
        0.5267529856198538,
        0.7111672963584682
      ],
      [
        "Copy",
        3453.359,
        3253.755,
        0.9276154464034226,
        0.8214325421092445,
        1.0406115284866928
      ],
      [
        "Compare",
        2436.903,
        2097.434,
        0.8897394239139218,
        0.8165695706706368,
        0.9827391669361131
      ],
      [
        "Parse",
        3369.543,
        1936.654,
        0.5929820307996192,
        0.5197211575272314,
        0.6793950744891153
      ],
      [
        "Checked sum",
        1674.818,
        1252.19,
        0.7535426386841746,
        0.6619303554678349,
        0.8536921839694049
      ],
      [
        "Modular sum",
        1564.598,
        1260.388,
        0.7955716789593023,
        0.7175828667637081,
        0.8708989431115166
      ],
      [
        "Stable sort",
        3569.906,
        2127.617,
        0.5771600411588418,
        0.5170647946010264,
        0.6364438949245201
      ],
      [
        "Map lookup",
        2932.715,
        2614.777,
        0.9042523443907632,
        0.8121338294502304,
        1.022133253455262
      ]
    ],
    "cpu-process/GCC/64": [
      [
        "Scan",
        411.859,
        299.827,
        0.7169705752927147,
        0.5708793324585688,
        0.8749328408225185
      ],
      [
        "Copy",
        438.07,
        306.454,
        0.6982710449616766,
        0.5976753571886125,
        0.832537431988392
      ],
      [
        "Compare",
        395.434,
        299.787,
        0.6927567799090727,
        0.5722578606244377,
        0.8222638873379787
      ],
      [
        "Parse",
        422.223,
        316.473,
        0.7716208327009371,
        0.6690068624748216,
        0.8929943224554403
      ],
      [
        "Checked sum",
        383.328,
        260.707,
        0.7072668564000925,
        0.5901026316672925,
        0.8353911689795422
      ],
      [
        "Modular sum",
        415.396,
        279.575,
        0.6695452322968124,
        0.5464264304415433,
        0.8029146298261474
      ],
      [
        "Stable sort",
        420.63,
        264.558,
        0.683253600607415,
        0.5632463273077988,
        0.8175389940057143
      ],
      [
        "Map lookup",
        433.088,
        341.328,
        0.7130188355235549,
        0.5887058173404773,
        0.8804439581956676
      ]
    ],
    "cpu-process/GCC/4096": [
      [
        "Scan",
        453.454,
        292.964,
        0.675009333095688,
        0.5641052179674015,
        0.8177592143685813
      ],
      [
        "Copy",
        455.313,
        318.735,
        0.723391888100412,
        0.5916106491205818,
        0.8933896806176267
      ],
      [
        "Compare",
        425.815,
        321.187,
        0.7332366136543794,
        0.6405905290494114,
        0.8402808283228416
      ],
      [
        "Parse",
        417.143,
        291.708,
        0.69313263139636,
        0.5885375204609516,
        0.810660542670872
      ],
      [
        "Checked sum",
        418.862,
        269.688,
        0.6456225194446039,
        0.5327047789339531,
        0.7718904738830683
      ],
      [
        "Modular sum",
        420.449,
        297.856,
        0.6726469120019511,
        0.5843718372327302,
        0.7536019362508164
      ],
      [
        "Stable sort",
        453.668,
        311.745,
        0.6915652462976318,
        0.592931414801552,
        0.8120506450047079
      ],
      [
        "Map lookup",
        400.547,
        322.708,
        0.7618631189359842,
        0.643282137228973,
        0.9179717458134755
      ]
    ],
    "cpu-process/GCC/1048576": [
      [
        "Scan",
        1357.462,
        1225.053,
        0.9023453087797442,
        0.81846710437012,
        0.9917209505560923
      ],
      [
        "Copy",
        3155.16,
        3253.755,
        0.9711917714734275,
        0.8558836996343547,
        1.0970305529323108
      ],
      [
        "Compare",
        2259.808,
        2097.434,
        0.9294430143134225,
        0.8464880155231059,
        1.0221984256207437
      ],
      [
        "Parse",
        2582.031,
        1936.654,
        0.7368092825628739,
        0.6582206954736359,
        0.820499095544742
      ],
      [
        "Checked sum",
        1404.976,
        1252.19,
        0.8805562998071612,
        0.774764029402284,
        0.9820391843106039
      ],
      [
        "Modular sum",
        1419.458,
        1260.388,
        0.8880731700470679,
        0.820424950274897,
        0.9539515579858945
      ],
      [
        "Stable sort",
        2401.179,
        2127.617,
        0.855137255632717,
        0.770851914579537,
        0.9514977736127839
      ],
      [
        "Map lookup",
        2945.139,
        2614.777,
        0.9016631892209849,
        0.7737389032829124,
        1.0366819791771569
      ]
    ],
    "cpu-process/Clang/64": [
      [
        "Scan",
        389.442,
        299.827,
        0.7243223355746856,
        0.5530533703971439,
        0.877751824319862
      ],
      [
        "Copy",
        409.565,
        306.454,
        0.698783657722471,
        0.594117105393076,
        0.8047163211488967
      ],
      [
        "Compare",
        436.662,
        299.787,
        0.6684949353941029,
        0.5464448264600208,
        0.8139800691883485
      ],
      [
        "Parse",
        449.139,
        316.473,
        0.7158367730782904,
        0.577429864893346,
        0.8684009402226318
      ],
      [
        "Checked sum",
        371.459,
        260.707,
        0.7168913073403741,
        0.5602947142753123,
        0.8806144995720041
      ],
      [
        "Modular sum",
        421.823,
        279.575,
        0.6711025456314162,
        0.5715911671724107,
        0.8202061651201644
      ],
      [
        "Stable sort",
        392.932,
        264.558,
        0.6721573649227951,
        0.5596704399004608,
        0.8447934440209036
      ],
      [
        "Map lookup",
        452.644,
        341.328,
        0.7240314183522171,
        0.5742833094776839,
        0.9349467235417194
      ]
    ],
    "cpu-process/Clang/4096": [
      [
        "Scan",
        460.256,
        292.964,
        0.6669482425670753,
        0.5634697961839094,
        0.8077976377061113
      ],
      [
        "Copy",
        429.323,
        318.735,
        0.7640026170026689,
        0.631187028135835,
        0.9298587926316803
      ],
      [
        "Compare",
        431.485,
        321.187,
        0.6862844025106358,
        0.5461908589771985,
        0.8430500470065007
      ],
      [
        "Parse",
        409.831,
        291.708,
        0.6967770378184285,
        0.5495846984624658,
        0.8821987286021865
      ],
      [
        "Checked sum",
        441.265,
        269.688,
        0.666647252539198,
        0.560108052891088,
        0.7979265676787787
      ],
      [
        "Modular sum",
        416.305,
        297.856,
        0.6793156401393743,
        0.5494649941241955,
        0.8215846132912793
      ],
      [
        "Stable sort",
        428.99,
        311.745,
        0.7047901874848036,
        0.5903451819939183,
        0.8297412759753839
      ],
      [
        "Map lookup",
        421.213,
        322.708,
        0.7531843868805091,
        0.6387726131067891,
        0.8961170520642345
      ]
    ],
    "cpu-process/Clang/1048576": [
      [
        "Scan",
        1377.461,
        1225.053,
        0.8715437459806389,
        0.7663012688360783,
        0.9575670920091427
      ],
      [
        "Copy",
        3570.405,
        3253.755,
        0.9391563742356464,
        0.8305935794383301,
        1.0737300859891667
      ],
      [
        "Compare",
        2271.388,
        2097.434,
        0.9508310419286417,
        0.8527478851180347,
        1.0723216178473642
      ],
      [
        "Parse",
        2769.351,
        1936.654,
        0.7058233305423879,
        0.634362563725217,
        0.7850291044835801
      ],
      [
        "Checked sum",
        1391.21,
        1252.19,
        0.8850705772143677,
        0.7742642333869159,
        0.9898290674718274
      ],
      [
        "Modular sum",
        1350.808,
        1260.388,
        0.9079162592514928,
        0.814149252508624,
        1.000336315887782
      ],
      [
        "Stable sort",
        2574.465,
        2127.617,
        0.794159983201794,
        0.7135200467351908,
        0.897487236195636
      ],
      [
        "Map lookup",
        2882.629,
        2614.777,
        0.8857416372399727,
        0.7724996198852446,
        0.9925196773601567
      ]
    ],
    "cpu-prepared/Previous/64": [
      [
        "Scan",
        13.986,
        15.649,
        1.4105570427368894,
        0.4462870738581528,
        4.0177919146862795
      ],
      [
        "Copy",
        13.556,
        17.326,
        1.2227747150676183,
        0.39018907880827364,
        3.532136450049072
      ],
      [
        "Compare",
        13.131,
        14.449,
        1.464343975250807,
        0.6631686742100805,
        3.1570957022432964
      ],
      [
        "Parse",
        14.271,
        92.711,
        1.9728602724876017,
        0.6187508551424749,
        5.375836306569778
      ],
      [
        "Checked sum",
        13.429,
        65.665,
        2.022288346945318,
        0.6464078965726519,
        5.771163634291436
      ],
      [
        "Modular sum",
        12.975,
        13.211,
        0.7571749045743132,
        0.23663542406637667,
        2.4782823319347513
      ],
      [
        "Stable sort",
        14.278,
        16.105,
        1.0807624953701478,
        0.3886386591934366,
        3.3647449205522735
      ],
      [
        "Map lookup",
        17.664,
        15.959,
        0.8815641445881104,
        0.3911665152477867,
        2.0702389841583106
      ]
    ],
    "cpu-prepared/Previous/4096": [
      [
        "Scan",
        31.59,
        14.94,
        0.802003996112611,
        0.2787802501926844,
        2.3761150095684935
      ],
      [
        "Copy",
        81.464,
        20.788,
        0.8951569612271488,
        0.34646170768368223,
        1.9929309621682427
      ],
      [
        "Compare",
        13.527,
        14.302,
        1.2499708863066024,
        0.4390611775209997,
        3.2851217368585743
      ],
      [
        "Parse",
        17.105,
        17.056,
        1.1102962243888868,
        0.42247073894406956,
        3.232135184394086
      ],
      [
        "Checked sum",
        19.943,
        13.109,
        0.489881462091807,
        0.19137868005280712,
        1.3095968872216355
      ],
      [
        "Modular sum",
        13.293,
        15.442,
        1.839862178412178,
        0.593017553695067,
        5.039495278347401
      ],
      [
        "Stable sort",
        21.444,
        18.597,
        0.9511464280119266,
        0.3925313305075017,
        2.456509363116526
      ],
      [
        "Map lookup",
        77.413,
        34.91,
        0.9012531508321809,
        0.4036698416318867,
        2.0257389696906927
      ]
    ],
    "cpu-prepared/Previous/1048576": [
      [
        "Scan",
        78.824,
        32.913,
        0.8711622306198131,
        0.450444913234931,
        1.7359496571638129
      ],
      [
        "Copy",
        876.99,
        773.473,
        0.940150118915634,
        0.7894565840879391,
        1.1311405105750143
      ],
      [
        "Compare",
        113.71,
        84.288,
        0.9257190898442894,
        0.5792594219912763,
        1.4506378136671036
      ],
      [
        "Parse",
        582.722,
        622.697,
        1.0648972635558762,
        0.8652255632119831,
        1.292683223338015
      ],
      [
        "Checked sum",
        88.501,
        70.208,
        0.9115997814203706,
        0.5108067372034482,
        1.5945252781517847
      ],
      [
        "Modular sum",
        120.035,
        81.691,
        0.6888306060736742,
        0.38434129710707604,
        1.1887122317007062
      ],
      [
        "Stable sort",
        635.745,
        642.517,
        0.9819903886552032,
        0.8060158384149964,
        1.1962293992705484
      ],
      [
        "Map lookup",
        1442.899,
        1443.724,
        1.0098309991405687,
        0.8357185933254795,
        1.2503847981013307
      ]
    ],
    "cpu-prepared/Rust/64": [
      [
        "Scan",
        12.725,
        15.649,
        1.2832599085696788,
        0.4637812937369689,
        3.7276831660937426
      ],
      [
        "Copy",
        12.41,
        17.326,
        1.3351003797254934,
        0.4985018576837649,
        3.1709101391997243
      ],
      [
        "Compare",
        11.635,
        14.449,
        1.379443338912916,
        0.534016726743389,
        4.058408860066554
      ],
      [
        "Parse",
        14.934,
        92.711,
        1.4262866245085646,
        0.6131723205372129,
        3.2971077521524927
      ],
      [
        "Checked sum",
        74.124,
        65.665,
        1.201537456844558,
        0.41314106299851877,
        3.384548889991308
      ],
      [
        "Modular sum",
        14.386,
        13.211,
        0.7624904563166423,
        0.2619493951209341,
        2.4596357488845118
      ],
      [
        "Stable sort",
        50.052,
        16.105,
        0.871887416551067,
        0.3172824203784086,
        2.2583138308317463
      ],
      [
        "Map lookup",
        20.65,
        15.959,
        0.7755075118690162,
        0.3203202560554742,
        1.7724949483224226
      ]
    ],
    "cpu-prepared/Rust/4096": [
      [
        "Scan",
        17.014,
        14.94,
        0.9019008451996768,
        0.2540762672348183,
        2.7770324318637947
      ],
      [
        "Copy",
        86.764,
        20.788,
        0.889469444724037,
        0.39022754772246954,
        2.3035985931475205
      ],
      [
        "Compare",
        16.948,
        14.302,
        0.9249535714553657,
        0.35298881275720156,
        2.5212886830010492
      ],
      [
        "Parse",
        19.269,
        17.056,
        1.163089839946716,
        0.3696213745266127,
        2.647376645860257
      ],
      [
        "Checked sum",
        11.878,
        13.109,
        0.8807558780834994,
        0.36912527636553444,
        1.9775994199183906
      ],
      [
        "Modular sum",
        12.883,
        15.442,
        1.5483980686756293,
        0.5883292957052,
        3.6753535913873496
      ],
      [
        "Stable sort",
        22.096,
        18.597,
        0.8060846638715923,
        0.34042939208136197,
        1.9203085864002933
      ],
      [
        "Map lookup",
        27.705,
        34.91,
        1.0475413575215036,
        0.4755898867876648,
        2.6071480115453567
      ]
    ],
    "cpu-prepared/Rust/1048576": [
      [
        "Scan",
        416.61,
        32.913,
        0.14262580644053066,
        0.09348086244969879,
        0.21751615477690162
      ],
      [
        "Copy",
        905.798,
        773.473,
        0.8790860250275079,
        0.7530608338787361,
        1.0493455036621417
      ],
      [
        "Compare",
        116.41,
        84.288,
        0.9864048501468484,
        0.5578214211907464,
        1.7218686458405734
      ],
      [
        "Parse",
        1886.245,
        622.697,
        0.3437981720913588,
        0.2920727864771315,
        0.40870749237857507
      ],
      [
        "Checked sum",
        90.903,
        70.208,
        0.8366930055098024,
        0.4772576952264816,
        1.5322998764661495
      ],
      [
        "Modular sum",
        51.593,
        81.691,
        1.0121204386365583,
        0.6079206214673702,
        1.7635792886875645
      ],
      [
        "Stable sort",
        1775.539,
        642.517,
        0.33506002622100883,
        0.27646497444235635,
        0.3861654869281583
      ],
      [
        "Map lookup",
        1341.269,
        1443.724,
        1.0468044393238494,
        0.847479304083318,
        1.2448369939180273
      ]
    ],
    "cpu-prepared/GCC/64": [
      [
        "Scan",
        45.507,
        15.649,
        0.8419542531222686,
        0.3588903930415754,
        2.088746283041293
      ],
      [
        "Copy",
        17.217,
        17.326,
        0.9394429695322997,
        0.37405895119615823,
        2.5747162813163147
      ],
      [
        "Compare",
        13.763,
        14.449,
        1.0577458034799323,
        0.3312804640383534,
        3.381413908552342
      ],
      [
        "Parse",
        23.822,
        92.711,
        1.066376688906733,
        0.33458196650355104,
        3.286808662332079
      ],
      [
        "Checked sum",
        25.0,
        65.665,
        1.1623372891784938,
        0.372868476977178,
        3.170672218815355
      ],
      [
        "Modular sum",
        41.022,
        13.211,
        0.5417689097895693,
        0.1733695584083593,
        1.7254339106967096
      ],
      [
        "Stable sort",
        17.032,
        16.105,
        1.0069393153133233,
        0.3742285395285049,
        2.612446518867099
      ],
      [
        "Map lookup",
        77.98,
        15.959,
        0.5751840738225696,
        0.2411509860852317,
        1.458805361722651
      ]
    ],
    "cpu-prepared/GCC/4096": [
      [
        "Scan",
        97.554,
        14.94,
        0.5650056281401595,
        0.2161015633439602,
        1.5107067543888313
      ],
      [
        "Copy",
        76.885,
        20.788,
        0.8086596640223754,
        0.3431290247180476,
        2.0684195053192465
      ],
      [
        "Compare",
        15.387,
        14.302,
        1.429406758545292,
        0.5835073203124873,
        3.639472142918066
      ],
      [
        "Parse",
        70.736,
        17.056,
        0.7483127934700596,
        0.34866944985299986,
        1.7498912840766863
      ],
      [
        "Checked sum",
        21.134,
        13.109,
        0.48303335182112556,
        0.2426711707785768,
        1.0698362784341937
      ],
      [
        "Modular sum",
        63.955,
        15.442,
        0.8187267096736531,
        0.2580406114836223,
        2.379456567898826
      ],
      [
        "Stable sort",
        86.697,
        18.597,
        0.6793897981470209,
        0.3273500466643527,
        1.4145306094180696
      ],
      [
        "Map lookup",
        26.249,
        34.91,
        0.932065164031116,
        0.48212040681635926,
        1.7490627952613513
      ]
    ],
    "cpu-prepared/GCC/1048576": [
      [
        "Scan",
        103.959,
        32.913,
        0.7635240123101668,
        0.377578294531409,
        1.4421138350787945
      ],
      [
        "Copy",
        871.262,
        773.473,
        0.9194547180575205,
        0.7595099820570531,
        1.1272759070193539
      ],
      [
        "Compare",
        62.388,
        84.288,
        1.0533416307224932,
        0.6620811908409368,
        1.6375009776925515
      ],
      [
        "Parse",
        1379.684,
        622.697,
        0.47192990912342636,
        0.3920489927445107,
        0.5676694939855423
      ],
      [
        "Checked sum",
        134.28,
        70.208,
        0.6645257221816177,
        0.4333363383480022,
        1.0197156623080597
      ],
      [
        "Modular sum",
        72.6,
        81.691,
        0.7635547688189696,
        0.43742878106529925,
        1.326065845484263
      ],
      [
        "Stable sort",
        861.653,
        642.517,
        0.6698045559486823,
        0.565113405634686,
        0.7770090988523264
      ],
      [
        "Map lookup",
        1545.87,
        1443.724,
        0.9196326469754632,
        0.7579343573195862,
        1.1014099535473778
      ]
    ],
    "cpu-prepared/Clang/64": [
      [
        "Scan",
        15.414,
        15.649,
        1.163353215475907,
        0.4139852187235055,
        3.4044801185882574
      ],
      [
        "Copy",
        14.575,
        17.326,
        1.0875132965545256,
        0.436382393626108,
        2.5813460585903383
      ],
      [
        "Compare",
        13.99,
        14.449,
        1.414096923282708,
        0.6978559171273051,
        2.7536351351266863
      ],
      [
        "Parse",
        16.098,
        92.711,
        1.5507516209090324,
        0.5113265342456602,
        4.3902616708394815
      ],
      [
        "Checked sum",
        32.158,
        65.665,
        1.2069710011310995,
        0.3171654196386008,
        3.802700518029223
      ],
      [
        "Modular sum",
        13.798,
        13.211,
        1.004671039902228,
        0.3820702370567394,
        2.480226280842163
      ],
      [
        "Stable sort",
        17.699,
        16.105,
        0.9630365946148429,
        0.31462048723590486,
        3.1354977566949556
      ],
      [
        "Map lookup",
        107.533,
        15.959,
        0.40626352004271254,
        0.20033236909745258,
        0.8505709484030758
      ]
    ],
    "cpu-prepared/Clang/4096": [
      [
        "Scan",
        85.631,
        14.94,
        0.6990696725008958,
        0.2155640295061542,
        1.9907622910461467
      ],
      [
        "Copy",
        90.817,
        20.788,
        0.7814274169407962,
        0.3561945585242541,
        1.8895410999316713
      ],
      [
        "Compare",
        14.141,
        14.302,
        1.4273044171609293,
        0.5439991936171127,
        3.6967367048948505
      ],
      [
        "Parse",
        71.452,
        17.056,
        0.8461384409921807,
        0.34660719137016544,
        2.142523371401528
      ],
      [
        "Checked sum",
        15.918,
        13.109,
        0.5590031387529943,
        0.23796059567831435,
        1.3066049912893027
      ],
      [
        "Modular sum",
        17.633,
        15.442,
        0.9686984547223916,
        0.3679725220444029,
        2.621172632632378
      ],
      [
        "Stable sort",
        18.19,
        18.597,
        0.8066271375051071,
        0.2867028441402657,
        2.008547531804972
      ],
      [
        "Map lookup",
        92.096,
        34.91,
        0.6935095773290977,
        0.3082730312414796,
        1.5594237908899906
      ]
    ],
    "cpu-prepared/Clang/1048576": [
      [
        "Scan",
        44.662,
        32.913,
        0.9192403665523172,
        0.4694153772116052,
        1.6904986019242851
      ],
      [
        "Copy",
        841.694,
        773.473,
        0.9297113607603178,
        0.7664746156988334,
        1.1142619077331952
      ],
      [
        "Compare",
        59.751,
        84.288,
        1.0799281655226094,
        0.7181918365785862,
        1.6324493587521358
      ],
      [
        "Parse",
        1352.041,
        622.697,
        0.47922481135636913,
        0.3989744811554037,
        0.579575945185024
      ],
      [
        "Checked sum",
        85.172,
        70.208,
        0.8416516691282315,
        0.5385085572229287,
        1.3511702265356484
      ],
      [
        "Modular sum",
        109.828,
        81.691,
        0.802353150974679,
        0.4218376587455872,
        1.385118083290277
      ],
      [
        "Stable sort",
        1002.421,
        642.517,
        0.5940400706505948,
        0.49421095633410045,
        0.7029849689195442
      ],
      [
        "Map lookup",
        1248.148,
        1443.724,
        1.1063439369597607,
        0.8896993199277341,
        1.3279885360148365
      ]
    ]
  },
  "decimal": {
    "cpu-process/Previous": [
      [
        "Short",
        966.56,
        1008.868,
        1.0619893740775965,
        0.9830703201469816,
        1.165402309561081
      ],
      [
        "Counter",
        1055.766,
        1009.25,
        0.9778591336527942,
        0.914423095065466,
        1.0610163654594722
      ],
      [
        "Mixed widths",
        1449.742,
        1495.092,
        1.006642923151363,
        0.9198600462358623,
        1.0808094154409609
      ],
      [
        "Full range",
        1961.538,
        1881.206,
        0.9672381636282206,
        0.9020186897273025,
        1.0476887589213237
      ],
      [
        "Near limits",
        1908.966,
        1842.391,
        0.9802968915784466,
        0.9163545757454138,
        1.0520627721020763
      ]
    ],
    "cpu-process/Rust": [
      [
        "Short",
        1600.907,
        1008.868,
        0.6237959921239784,
        0.5775213960378488,
        0.6870421732689399
      ],
      [
        "Counter",
        1490.095,
        1009.25,
        0.6694570772251421,
        0.6083392393147927,
        0.7458077011937532
      ],
      [
        "Mixed widths",
        2681.787,
        1495.092,
        0.576973308557065,
        0.5280127732172097,
        0.6371673107137453
      ],
      [
        "Full range",
        3438.997,
        1881.206,
        0.5629556358392487,
        0.5165874776454985,
        0.6148474879438182
      ],
      [
        "Near limits",
        3095.604,
        1842.391,
        0.5989456765846758,
        0.5584937176605791,
        0.6439748145975149
      ]
    ],
    "cpu-process/GCC": [
      [
        "Short",
        1159.653,
        1008.868,
        0.8596837864511517,
        0.7925561908721487,
        0.9321655538468882
      ],
      [
        "Counter",
        1271.136,
        1009.25,
        0.821045778525804,
        0.7490185122994318,
        0.9125142358353894
      ],
      [
        "Mixed widths",
        1958.839,
        1495.092,
        0.7663007828355699,
        0.7191975055954046,
        0.8176578988710276
      ],
      [
        "Full range",
        2355.868,
        1881.206,
        0.8095438678863228,
        0.7514802151035742,
        0.8777877251008652
      ],
      [
        "Near limits",
        2360.176,
        1842.391,
        0.7854286415273558,
        0.7266149410797303,
        0.8478622154404223
      ]
    ],
    "cpu-process/Clang": [
      [
        "Short",
        1109.65,
        1008.868,
        0.894524017076666,
        0.8378009051448592,
        0.953392664089608
      ],
      [
        "Counter",
        1229.704,
        1009.25,
        0.8272099985797031,
        0.7723092616243585,
        0.8812018002227072
      ],
      [
        "Mixed widths",
        2013.339,
        1495.092,
        0.754269750226218,
        0.7006852024779313,
        0.8155872608988515
      ],
      [
        "Full range",
        2399.415,
        1881.206,
        0.8199913841812739,
        0.7473638088131004,
        0.9039462763617359
      ],
      [
        "Near limits",
        2337.529,
        1842.391,
        0.7828936494321463,
        0.7382588051413101,
        0.8360570011469685
      ]
    ],
    "cpu-prepared/Previous": [
      [
        "Short",
        374.73,
        395.354,
        1.111206732795058,
        0.9608136427983074,
        1.3400218684205043
      ],
      [
        "Counter",
        392.746,
        373.614,
        0.9646251414792882,
        0.8315409917596285,
        1.1232644487391452
      ],
      [
        "Mixed widths",
        671.104,
        650.597,
        0.9372091966367425,
        0.829712380293272,
        1.0319382278095086
      ],
      [
        "Full range",
        753.191,
        755.602,
        1.0057708153476541,
        0.9012266887240341,
        1.1316690956141924
      ],
      [
        "Near limits",
        672.41,
        642.503,
        0.9573068649157901,
        0.8132943631511143,
        1.1242896922350252
      ]
    ],
    "cpu-prepared/Rust": [
      [
        "Short",
        736.179,
        395.354,
        0.5515528446267445,
        0.49665019180605363,
        0.6141841092400123
      ],
      [
        "Counter",
        630.932,
        373.614,
        0.6410918934596658,
        0.540188660494395,
        0.7784435253585421
      ],
      [
        "Mixed widths",
        1585.884,
        650.597,
        0.43615948414508476,
        0.3751295400179345,
        0.5001119790329694
      ],
      [
        "Full range",
        1999.628,
        755.602,
        0.4067657272225453,
        0.352280332641958,
        0.4653512396577233
      ],
      [
        "Near limits",
        1745.55,
        642.503,
        0.37661784578656193,
        0.33254847015395855,
        0.42851850629837235
      ]
    ],
    "cpu-prepared/GCC": [
      [
        "Short",
        480.067,
        395.354,
        0.85602324605208,
        0.7586091753396803,
        0.9965900010876926
      ],
      [
        "Counter",
        504.421,
        373.614,
        0.8177278849836493,
        0.6971886719871485,
        0.9747355454186558
      ],
      [
        "Mixed widths",
        977.693,
        650.597,
        0.6642543352461864,
        0.5787320378397706,
        0.7579522817035959
      ],
      [
        "Full range",
        1099.629,
        755.602,
        0.7345025085136927,
        0.6115883928251605,
        0.8845299142180001
      ],
      [
        "Near limits",
        1075.757,
        642.503,
        0.5935950524354001,
        0.50625309649936,
        0.707062348379765
      ]
    ],
    "cpu-prepared/Clang": [
      [
        "Short",
        471.097,
        395.354,
        0.8337770079443111,
        0.7603496661027207,
        0.9151728943768437
      ],
      [
        "Counter",
        543.657,
        373.614,
        0.7131365322761047,
        0.6069632134462495,
        0.8610412572849012
      ],
      [
        "Mixed widths",
        1088.68,
        650.597,
        0.6204054315910845,
        0.5529696222379408,
        0.696699813233207
      ],
      [
        "Full range",
        1090.416,
        755.602,
        0.7407633130668949,
        0.6315638311156435,
        0.8785408561823813
      ],
      [
        "Near limits",
        1066.113,
        642.503,
        0.5838889228969864,
        0.5091763583464356,
        0.6583941008995194
      ]
    ]
  },
  "queries": {
    "cpu-process/Previous": [
      [
        "All hits",
        2806.46,
        2712.69,
        1.0065872200883654,
        0.9094230486233734,
        1.1200719722556312
      ],
      [
        "All misses",
        2652.768,
        2425.781,
        0.9542283986840402,
        0.8775279507680193,
        1.0349626253446809
      ],
      [
        "Mixed",
        2817.901,
        2817.476,
        1.0006395350760389,
        0.8941286314790134,
        1.1178926226708918
      ],
      [
        "Replacements",
        2609.185,
        2646.184,
        1.0257221306165507,
        0.9554952463467569,
        1.1097656092368837
      ],
      [
        "Collisions",
        4878.628,
        4993.403,
        1.012957276038705,
        0.8829330322931807,
        1.1707894858102585
      ]
    ],
    "cpu-process/Rust": [
      [
        "All hits",
        2765.229,
        2712.69,
        0.9685323305102851,
        0.874082020470798,
        1.067265290380243
      ],
      [
        "All misses",
        3041.217,
        2425.781,
        0.8135573207373671,
        0.7580938323700523,
        0.8789979221766989
      ],
      [
        "Mixed",
        3514.827,
        2817.476,
        0.7868293525738227,
        0.7114043927527561,
        0.8603743241597056
      ],
      [
        "Replacements",
        3455.014,
        2646.184,
        0.790670323822543,
        0.7102280541858299,
        0.877820436651328
      ],
      [
        "Collisions",
        4942.849,
        4993.403,
        0.9911366450177851,
        0.8822778094181376,
        1.1110821108441151
      ]
    ],
    "cpu-process/GCC": [
      [
        "All hits",
        2681.393,
        2712.69,
        0.9856137765437889,
        0.8994015678469902,
        1.0778709393553318
      ],
      [
        "All misses",
        2782.323,
        2425.781,
        0.8756340319791648,
        0.8047179810524993,
        0.9531515253657455
      ],
      [
        "Mixed",
        3388.053,
        2817.476,
        0.8173350310339108,
        0.7292325120953419,
        0.9207650014168446
      ],
      [
        "Replacements",
        3186.332,
        2646.184,
        0.8214081703895781,
        0.7326173507393556,
        0.9189120024793122
      ],
      [
        "Collisions",
        4174.407,
        4993.403,
        1.0513462989635478,
        0.9372804658570209,
        1.1782104161267766
      ]
    ],
    "cpu-process/Clang": [
      [
        "All hits",
        2912.389,
        2712.69,
        0.9664628685102674,
        0.87815224471474,
        1.0718751545202025
      ],
      [
        "All misses",
        2708.289,
        2425.781,
        0.9054608429782515,
        0.825257229915632,
        0.988191295759483
      ],
      [
        "Mixed",
        3219.428,
        2817.476,
        0.8610882735439778,
        0.7720009857693148,
        0.94754128996926
      ],
      [
        "Replacements",
        3247.854,
        2646.184,
        0.827410122373135,
        0.7490297633952652,
        0.9149895772774069
      ],
      [
        "Collisions",
        3985.639,
        4993.403,
        1.0787617146566293,
        0.9432544536434377,
        1.2406109291604932
      ]
    ],
    "cpu-prepared/Previous": [
      [
        "All hits",
        1316.601,
        1413.677,
        1.0595365388010236,
        0.8879223666296602,
        1.281624284471997
      ],
      [
        "All misses",
        938.592,
        963.715,
        1.0343278935030291,
        0.8747650906197681,
        1.1970595606701842
      ],
      [
        "Mixed",
        1569.363,
        1482.005,
        0.9048719417210956,
        0.7739683660065084,
        1.0597864311161487
      ],
      [
        "Replacements",
        1580.044,
        1591.08,
        1.0069560461143086,
        0.8701473423779521,
        1.17495611324723
      ],
      [
        "Collisions",
        3037.689,
        3160.786,
        0.9720247297684441,
        0.8021830018784026,
        1.194941226783018
      ]
    ],
    "cpu-prepared/Rust": [
      [
        "All hits",
        1329.828,
        1413.677,
        1.043508130469627,
        0.8735114286054709,
        1.2084883698105462
      ],
      [
        "All misses",
        1309.155,
        963.715,
        0.7076217643394821,
        0.6233399988970695,
        0.805077979866713
      ],
      [
        "Mixed",
        1754.694,
        1482.005,
        0.7381029592368803,
        0.6347135674362204,
        0.8566027314209952
      ],
      [
        "Replacements",
        2065.318,
        1591.08,
        0.7467494671067461,
        0.6590629400898319,
        0.8405377165991834
      ],
      [
        "Collisions",
        3013.942,
        3160.786,
        0.9869638131879376,
        0.8221041987672111,
        1.1845652707538843
      ]
    ],
    "cpu-prepared/GCC": [
      [
        "All hits",
        1506.766,
        1413.677,
        0.9496596093587422,
        0.7822822762318137,
        1.1467905143705983
      ],
      [
        "All misses",
        1573.281,
        963.715,
        0.5994082149753082,
        0.5247110223102477,
        0.6850221480922677
      ],
      [
        "Mixed",
        2150.218,
        1482.005,
        0.6368997320324301,
        0.5366920265665688,
        0.7430332165303495
      ],
      [
        "Replacements",
        1917.934,
        1591.08,
        0.7609233960836281,
        0.6476934755942778,
        0.8841529519046689
      ],
      [
        "Collisions",
        3202.831,
        3160.786,
        0.9532097901083265,
        0.8071084747475403,
        1.1540865360710877
      ]
    ],
    "cpu-prepared/Clang": [
      [
        "All hits",
        1352.004,
        1413.677,
        1.0710053994367525,
        0.8816800223727269,
        1.2838135321725055
      ],
      [
        "All misses",
        1350.784,
        963.715,
        0.6714763091552673,
        0.5740494160822156,
        0.7744416727101728
      ],
      [
        "Mixed",
        1729.031,
        1482.005,
        0.8039424799302376,
        0.6823085224963695,
        0.9374688363877804
      ],
      [
        "Replacements",
        1862.707,
        1591.08,
        0.8322830319819342,
        0.7178059100772969,
        0.9598740694935165
      ],
      [
        "Collisions",
        3336.013,
        3160.786,
        0.9751047621628438,
        0.8047886201193507,
        1.2116442979907749
      ]
    ]
  },
  "sorting": {
    "cpu-process/Previous": [
      [
        "Shuffled",
        3708.17,
        3839.273,
        1.0028739444437311,
        0.9031685249067919,
        1.108378533122871
      ],
      [
        "Two bytes vary",
        2765.872,
        2850.806,
        1.0460570347276748,
        0.9406963505777941,
        1.2106665250558153
      ],
      [
        "Two keys",
        3214.107,
        3214.8,
        1.0122017612177947,
        0.9254364874973467,
        1.1148451380123565
      ],
      [
        "All equal",
        1940.382,
        1886.073,
        0.9692009197210775,
        0.864982442941137,
        1.0972793696234096
      ],
      [
        "Ascending",
        1983.735,
        2035.471,
        1.008596272185636,
        0.9092917879836117,
        1.094441678826321
      ],
      [
        "Descending",
        1953.276,
        1898.505,
        0.9918128468560345,
        0.8869714223261703,
        1.1087108901350136
      ],
      [
        "Reverse with ties",
        3028.093,
        3018.356,
        1.0079731680521398,
        0.9116757786377591,
        1.101628727465097
      ]
    ],
    "cpu-process/Rust": [
      [
        "Shuffled",
        4452.057,
        3839.273,
        0.8105830865380046,
        0.7200122082616196,
        0.9059360555389517
      ],
      [
        "Two bytes vary",
        4029.57,
        2850.806,
        0.7115347961931379,
        0.6462298437759423,
        0.8041913191662764
      ],
      [
        "Two keys",
        4438.38,
        3214.8,
        0.7700500148287799,
        0.6992695603661985,
        0.8541544346792188
      ],
      [
        "All equal",
        3421.038,
        1886.073,
        0.5547000643880703,
        0.49036068742385996,
        0.6174167263671483
      ],
      [
        "Ascending",
        4707.93,
        2035.471,
        0.4142837000991938,
        0.38933850672125164,
        0.44693911214750387
      ],
      [
        "Descending",
        4402.644,
        1898.505,
        0.4095061722851656,
        0.3685212611404107,
        0.45587694112657784
      ],
      [
        "Reverse with ties",
        3504.522,
        3018.356,
        0.8132197473919576,
        0.7060080316663848,
        0.9150249750746634
      ]
    ],
    "cpu-process/GCC": [
      [
        "Shuffled",
        3694.513,
        3839.273,
        0.9763463919750989,
        0.8820156725721338,
        1.0824875495250132
      ],
      [
        "Two bytes vary",
        3252.888,
        2850.806,
        0.8508794792218356,
        0.7451762947325216,
        1.0117730524332502
      ],
      [
        "Two keys",
        3970.562,
        3214.8,
        0.8651497012810906,
        0.7860199284720223,
        0.9631674605515972
      ],
      [
        "All equal",
        2543.814,
        1886.073,
        0.7607031238469539,
        0.6725239936813733,
        0.8454703143369009
      ],
      [
        "Ascending",
        4241.234,
        2035.471,
        0.4848837700684867,
        0.4287952433573713,
        0.5311670817300004
      ],
      [
        "Descending",
        4189.466,
        1898.505,
        0.4536951327890761,
        0.40547594056421554,
        0.5012660650185029
      ],
      [
        "Reverse with ties",
        3470.347,
        3018.356,
        0.9030234934320459,
        0.8116619907033287,
        1.008880985654698
      ]
    ],
    "cpu-process/Clang": [
      [
        "Shuffled",
        4054.002,
        3839.273,
        0.9077145250680331,
        0.8158547907758898,
        0.9990650877424376
      ],
      [
        "Two bytes vary",
        3596.543,
        2850.806,
        0.8090895230223809,
        0.7358928897400473,
        0.9242200456800137
      ],
      [
        "Two keys",
        3371.36,
        3214.8,
        0.9951943823922581,
        0.9249389128556644,
        1.0738018274078558
      ],
      [
        "All equal",
        2469.222,
        1886.073,
        0.7653859650042686,
        0.6838650923589203,
        0.8444766689418883
      ],
      [
        "Ascending",
        4129.384,
        2035.471,
        0.4769314204693474,
        0.43603962940812163,
        0.5178988262869512
      ],
      [
        "Descending",
        4079.804,
        1898.505,
        0.459428428413612,
        0.40944650493076945,
        0.5128402916723064
      ],
      [
        "Reverse with ties",
        3325.201,
        3018.356,
        0.9441271276632849,
        0.8490424483182616,
        1.0555300453082799
      ]
    ],
    "cpu-prepared/Previous": [
      [
        "Shuffled",
        2400.248,
        2343.441,
        0.9282480940069404,
        0.8106903885305782,
        1.0343836084485516
      ],
      [
        "Two bytes vary",
        1462.344,
        1476.661,
        1.0021983483412782,
        0.8944456079072572,
        1.117101051203499
      ],
      [
        "Two keys",
        1960.807,
        1871.606,
        0.9807421425794342,
        0.8733849854746581,
        1.1070535815975249
      ],
      [
        "All equal",
        523.223,
        523.232,
        0.9971470334176943,
        0.8136889976943973,
        1.2099080074411008
      ],
      [
        "Ascending",
        517.227,
        529.972,
        1.012549458272856,
        0.8184869237850764,
        1.2663365220108862
      ],
      [
        "Descending",
        520.166,
        511.249,
        1.0322628774622018,
        0.8490201601628221,
        1.2646094333988658
      ],
      [
        "Reverse with ties",
        1614.621,
        1574.541,
        0.9498472297015815,
        0.8591062262720895,
        1.047036018755641
      ]
    ],
    "cpu-prepared/Rust": [
      [
        "Shuffled",
        3029.63,
        2343.441,
        0.7197412692211751,
        0.6329125689151942,
        0.8069004132086206
      ],
      [
        "Two bytes vary",
        2358.824,
        1476.661,
        0.6015039430322989,
        0.5481183952417936,
        0.6559727177308184
      ],
      [
        "Two keys",
        2515.812,
        1871.606,
        0.7224087373698905,
        0.6368768412767829,
        0.8126993662447785
      ],
      [
        "All equal",
        1753.91,
        523.232,
        0.2720167590890633,
        0.22796084036514133,
        0.31229326367954335
      ],
      [
        "Ascending",
        2941.87,
        529.972,
        0.15902658070929054,
        0.12767627769612483,
        0.1954341273071186
      ],
      [
        "Descending",
        3189.997,
        511.249,
        0.14813721756725462,
        0.12134852512500725,
        0.17713844964589895
      ],
      [
        "Reverse with ties",
        2262.313,
        1574.541,
        0.6784928094577325,
        0.5934002974347699,
        0.7813624730756458
      ]
    ],
    "cpu-prepared/GCC": [
      [
        "Shuffled",
        2719.325,
        2343.441,
        0.8531717982350673,
        0.7788262260031871,
        0.9370344829892414
      ],
      [
        "Two bytes vary",
        1908.371,
        1476.661,
        0.759389595686348,
        0.6888341957901233,
        0.8415467090235513
      ],
      [
        "Two keys",
        2202.529,
        1871.606,
        0.8514567366143242,
        0.7668910900919467,
        0.9521317442253906
      ],
      [
        "All equal",
        1066.286,
        523.232,
        0.4860971947037852,
        0.372375681202604,
        0.6270925852476045
      ],
      [
        "Ascending",
        2598.091,
        529.972,
        0.18573428088519497,
        0.15665897469245402,
        0.21703771645352074
      ],
      [
        "Descending",
        2661.397,
        511.249,
        0.1803793415765741,
        0.1478355606730829,
        0.2145680069293303
      ],
      [
        "Reverse with ties",
        1843.44,
        1574.541,
        0.8546180257565202,
        0.753088131482343,
        0.9622571740278487
      ]
    ],
    "cpu-prepared/Clang": [
      [
        "Shuffled",
        2622.272,
        2343.441,
        0.86770740712898,
        0.7671816539098694,
        0.9666784356348918
      ],
      [
        "Two bytes vary",
        1931.771,
        1476.661,
        0.747689298729173,
        0.6629646120900422,
        0.8258820916883939
      ],
      [
        "Two keys",
        1862.757,
        1871.606,
        0.9951474420399188,
        0.9046483985851342,
        1.0852661452967782
      ],
      [
        "All equal",
        959.985,
        523.232,
        0.4838230534053065,
        0.4142076559528498,
        0.5575458395300056
      ],
      [
        "Ascending",
        2443.467,
        529.972,
        0.1911141489519444,
        0.16296533847178235,
        0.22478795021736414
      ],
      [
        "Descending",
        2582.743,
        511.249,
        0.17984149159481483,
        0.14781751811567465,
        0.21325228402666457
      ],
      [
        "Reverse with ties",
        1720.809,
        1574.541,
        0.890472808881489,
        0.8132992599619733,
        0.9767842681399073
      ]
    ]
  },
  "scans": {
    "scan-Previous": [
      [
        "64 B \u00b7 early",
        1.5986480712890625,
        1.3715171813964844,
        0.8634149815425436,
        0.8542250689868298,
        0.8846711911564671
      ],
      [
        "64 B \u00b7 last",
        3.1276283264160156,
        2.0349693298339844,
        0.6542031118477086,
        0.6442399268013481,
        0.6643025986947467
      ],
      [
        "64 B \u00b7 absent",
        3.3606491088867188,
        2.2821044921875,
        0.6787199175964852,
        0.671128329558889,
        0.6866438641575255
      ],
      [
        "4 KiB \u00b7 early",
        1.6075286865234375,
        1.3709220886230469,
        0.856097789934575,
        0.8528059232270747,
        0.8595913820048229
      ],
      [
        "4 KiB \u00b7 last",
        45.575439453125,
        27.6904296875,
        0.6217217058319688,
        0.6002067510629272,
        0.6432428943494202
      ],
      [
        "4 KiB \u00b7 absent",
        44.818115234375,
        27.311767578125,
        0.610532760470264,
        0.5851299034054924,
        0.636273170855825
      ],
      [
        "64 KiB \u00b7 early",
        1.6081352233886719,
        1.3708915710449219,
        0.853436993132764,
        0.8383302862284775,
        0.8680827358670884
      ],
      [
        "64 KiB \u00b7 last",
        933.453125,
        490.5390625,
        0.5383916593745622,
        0.5220796416255803,
        0.563737915198414
      ],
      [
        "64 KiB \u00b7 absent",
        933.28125,
        489.22265625,
        0.539461298194199,
        0.5212303721666062,
        0.5654317472418907
      ],
      [
        "1 MiB \u00b7 early",
        1.6038703918457031,
        1.3729362487792969,
        0.852135976213022,
        0.8364050481551626,
        0.866525037215788
      ],
      [
        "1 MiB \u00b7 last",
        10204.8125,
        7819.5,
        0.7727357847117718,
        0.7567449671207799,
        0.7994257511286685
      ],
      [
        "1 MiB \u00b7 absent",
        10271.875,
        7835.0,
        0.7805396270708636,
        0.7549592650456114,
        0.8251683612531249
      ]
    ],
    "scan-libc": [
      [
        "64 B \u00b7 early",
        2.286651611328125,
        1.3715171813964844,
        0.6049970117675942,
        0.5988607887851225,
        0.6193963991694843
      ],
      [
        "64 B \u00b7 last",
        3.0133590698242188,
        2.0349693298339844,
        0.6721955160286911,
        0.6588108906124608,
        0.6832923238196984
      ],
      [
        "64 B \u00b7 absent",
        3.1398773193359375,
        2.2821044921875,
        0.7228509450658264,
        0.6980529794517839,
        0.746824322840946
      ],
      [
        "4 KiB \u00b7 early",
        2.287872314453125,
        1.3709220886230469,
        0.601069982182746,
        0.5973273948548794,
        0.6046812498555979
      ],
      [
        "4 KiB \u00b7 last",
        27.42724609375,
        27.6904296875,
        1.0017695674340101,
        0.9635894829166678,
        1.0375568950720686
      ],
      [
        "4 KiB \u00b7 absent",
        27.419921875,
        27.311767578125,
        0.996583383288663,
        0.9585742147552077,
        1.0346642426704415
      ],
      [
        "64 KiB \u00b7 early",
        2.295055389404297,
        1.3708915710449219,
        0.6012045615722768,
        0.5933274588042577,
        0.6101167680250786
      ],
      [
        "64 KiB \u00b7 last",
        546.27734375,
        490.5390625,
        0.9110815900731879,
        0.8918784031294471,
        0.9392880003033378
      ],
      [
        "64 KiB \u00b7 absent",
        546.04296875,
        489.22265625,
        0.8972584037094294,
        0.8674311891615776,
        0.9284389739061889
      ],
      [
        "1 MiB \u00b7 early",
        2.286205291748047,
        1.3729362487792969,
        0.6011312452863745,
        0.5940640664476359,
        0.6087523469889093
      ],
      [
        "1 MiB \u00b7 last",
        8947.25,
        7819.5,
        0.8707132853341251,
        0.8416462598479927,
        0.9052925959231878
      ],
      [
        "1 MiB \u00b7 absent",
        8965.9375,
        7835.0,
        0.8970285960853661,
        0.8709206396919533,
        0.9415658578173758
      ]
    ]
  },
  "comparisons": {
    "compare-Previous/early": [
      [
        "8 B",
        2.2423095703125,
        2.0594406127929688,
        0.9559650930318475,
        0.8915837283033073,
        1.043596799950066
      ],
      [
        "16 B",
        1.5910987854003906,
        1.5645408630371094,
        1.0096906008413378,
        0.9717114322182158,
        1.0663694285782848
      ],
      [
        "31 B",
        1.6015357971191406,
        1.6007537841796875,
        1.01280652513717,
        0.985561592381823,
        1.0478824294143345
      ],
      [
        "64 B",
        1.6083297729492188,
        1.6008338928222656,
        0.9969870256781723,
        0.9436087180889253,
        1.0525881981862137
      ],
      [
        "256 B",
        1.6083602905273438,
        1.6002540588378906,
        1.0044983133790923,
        0.9625894456340509,
        1.051320786242316
      ],
      [
        "4,093 B",
        1.6097640991210938,
        1.5840187072753906,
        0.9849665887202528,
        0.9488213751741672,
        1.0190746512697808
      ],
      [
        "4 KiB",
        1.5795669555664062,
        1.5995826721191406,
        1.0177637956985606,
        0.9897361425162844,
        1.0549968509820642
      ],
      [
        "64 KiB",
        1.5777740478515625,
        1.5947303771972656,
        0.9976967291088595,
        0.9721196397301317,
        1.015990687734661
      ],
      [
        "1 MiB",
        1.6008071899414062,
        1.6030197143554688,
        0.9954365435028869,
        0.9653402411185817,
        1.01552474356005
      ]
    ],
    "compare-Previous/middle": [
      [
        "8 B",
        2.220733642578125,
        2.168811798095703,
        0.9854152609025711,
        0.9148997216803728,
        1.086155258196178
      ],
      [
        "16 B",
        1.5891609191894531,
        1.5745925903320312,
        0.9899092898664088,
        0.9457086589868006,
        1.0110601490438649
      ],
      [
        "31 B",
        1.6237640380859375,
        1.6026458740234375,
        0.9574701377463876,
        0.8745977957773174,
        1.0097550536276787
      ],
      [
        "64 B",
        2.2473983764648438,
        2.335865020751953,
        1.0184826157551097,
        0.9671251678669042,
        1.0581454263355592
      ],
      [
        "256 B",
        4.244818558230909,
        3.278246594723022,
        0.782829530414265,
        0.7602113660275832,
        0.8082787318165322
      ],
      [
        "4,093 B",
        25.413128355295267,
        26.303257686676428,
        1.0317369892967396,
        1.0046295606564577,
        1.0547159027197672
      ],
      [
        "4 KiB",
        24.743221787982414,
        25.64490718124084,
        1.0318416202360308,
        1.0097492163369697,
        1.0499865608101677
      ],
      [
        "64 KiB",
        526.622678396872,
        520.5806451612904,
        0.9922446207155109,
        0.9709688020912458,
        1.0195111713269414
      ],
      [
        "1 MiB",
        8253.396825396825,
        8294.603174603175,
        1.0284916620018458,
        0.9737355752589409,
        1.128612368571122
      ]
    ],
    "compare-Previous/last": [
      [
        "8 B",
        2.1553688049316406,
        2.116504669189453,
        0.983058813553117,
        0.9243528221508908,
        1.0442340195679098
      ],
      [
        "16 B",
        1.5984458923339844,
        1.6012649536132812,
        1.0129799520612108,
        0.9913734501697388,
        1.0472806542141715
      ],
      [
        "31 B",
        2.2850112915039062,
        2.332408905029297,
        1.0221069912106755,
        0.9532293057819297,
        1.0960660975247927
      ],
      [
        "64 B",
        2.4638900756835938,
        2.5129661560058594,
        1.0320037821820511,
        1.0033456018402258,
        1.067517770500575
      ],
      [
        "256 B",
        5.177482604980469,
        4.516929626464844,
        0.8630281974523285,
        0.8332388900856034,
        0.8860954802331411
      ],
      [
        "4,093 B",
        47.867894608441084,
        48.73261771163698,
        1.0085131382847359,
        0.9892461189197237,
        1.027660922761549
      ],
      [
        "4 KiB",
        49.8050537109375,
        50.5302734375,
        1.0210713228727424,
        1.0009355635596573,
        1.0462530689406422
      ],
      [
        "64 KiB",
        1028.037109375,
        1036.123046875,
        1.0064083707285314,
        0.9853025172063282,
        1.0227884202596493
      ],
      [
        "1 MiB",
        22581.75,
        22502.15625,
        1.010904747031748,
        0.9593902959176085,
        1.05957165371605
      ]
    ],
    "compare-Previous/equal": [
      [
        "8 B",
        1.8280754089355469,
        1.8271064758300781,
        0.9968539752400412,
        0.9657284467469628,
        1.0222731263258438
      ],
      [
        "16 B",
        1.8362770080566406,
        1.8290023803710938,
        0.9940358874417315,
        0.9319420739207048,
        1.0795656906059476
      ],
      [
        "31 B",
        2.125274658203125,
        2.1014785766601562,
        1.0140603530882837,
        0.9660259088013798,
        1.0822339206278695
      ],
      [
        "64 B",
        2.355152130126953,
        2.466564178466797,
        1.0498623417058546,
        1.026446643311785,
        1.0774539282454931
      ],
      [
        "256 B",
        4.8823385237551795,
        4.3063702024341115,
        0.8997977852508389,
        0.8716731135558525,
        0.9299299752939699
      ],
      [
        "4,093 B",
        48.519521717911175,
        49.257198633479746,
        1.0328001506226392,
        0.9953067546156112,
        1.1005092469502973
      ],
      [
        "4 KiB",
        49.06422466422467,
        49.64212454212454,
        1.0126287620820085,
        0.9902539019906627,
        1.0357286883184675
      ],
      [
        "64 KiB",
        1035.9236790606653,
        1035.6594911937377,
        1.0065734119179477,
        0.9872668169803265,
        1.0230467306785236
      ],
      [
        "1 MiB",
        22345.58064516129,
        21958.709677419356,
        0.9776239028200161,
        0.9231160890767062,
        1.0234353889013512
      ]
    ],
    "compare-libc/early": [
      [
        "8 B",
        2.747264862060547,
        2.0594406127929688,
        0.737843671481047,
        0.6708694153431777,
        0.7928670262361912
      ],
      [
        "16 B",
        2.7768478393554688,
        1.5645408630371094,
        0.5678173275660379,
        0.5398621889262867,
        0.5972311360055648
      ],
      [
        "31 B",
        2.8017501831054688,
        1.6007537841796875,
        0.5678151314704806,
        0.5446027204257627,
        0.595132911851862
      ],
      [
        "64 B",
        2.801849365234375,
        1.6008338928222656,
        0.5718008665483831,
        0.5437908213271123,
        0.6052187134848972
      ],
      [
        "256 B",
        2.8715667724609375,
        1.6002540588378906,
        0.5620478768309265,
        0.5373961654426627,
        0.5941837134578748
      ],
      [
        "4,093 B",
        2.8267898559570312,
        1.5840187072753906,
        0.5523567496095104,
        0.5097682713916516,
        0.5807007957724856
      ],
      [
        "4 KiB",
        2.8181381225585938,
        1.5995826721191406,
        0.5662667326951418,
        0.5286543452369937,
        0.6182609138461951
      ],
      [
        "64 KiB",
        2.880817413330078,
        1.5947303771972656,
        0.5710460513435026,
        0.5487477427863231,
        0.5940040620155657
      ],
      [
        "1 MiB",
        2.778045654296875,
        1.6030197143554688,
        0.5716417077748615,
        0.543808082238618,
        0.5976050894495977
      ]
    ],
    "compare-libc/middle": [
      [
        "8 B",
        2.7477951049804688,
        2.168811798095703,
        0.773732201636973,
        0.7327897043427256,
        0.826461890570742
      ],
      [
        "16 B",
        2.8026657104492188,
        1.5745925903320312,
        0.5649880765217676,
        0.543341857121607,
        0.5837161171298958
      ],
      [
        "31 B",
        2.878265380859375,
        1.6026458740234375,
        0.5562679883518088,
        0.5091399050182462,
        0.5838215007323082
      ],
      [
        "64 B",
        2.976451873779297,
        2.335865020751953,
        0.7612906531559516,
        0.7028650098306364,
        0.8058090200480724
      ],
      [
        "256 B",
        4.6233607959678755,
        3.278246594723022,
        0.7069393924975619,
        0.6659287404862947,
        0.7371937825225294
      ],
      [
        "4,093 B",
        26.424658369936555,
        26.303257686676428,
        0.9898028716153702,
        0.9670467092170671,
        1.0135828614174627
      ],
      [
        "4 KiB",
        26.10332193453835,
        25.64490718124084,
        0.9953773110812255,
        0.9775668500114335,
        1.0086081004506615
      ],
      [
        "64 KiB",
        582.3880742913001,
        520.5806451612904,
        0.9044338725035495,
        0.8867755250199507,
        0.926822712785686
      ],
      [
        "1 MiB",
        9159.333333333334,
        8294.603174603175,
        0.9401544592085066,
        0.8935245933019421,
        1.0400840364869288
      ]
    ],
    "compare-libc/last": [
      [
        "8 B",
        2.753406524658203,
        2.116504669189453,
        0.7523466340662495,
        0.7099316131470361,
        0.7926923633202323
      ],
      [
        "16 B",
        2.8498802185058594,
        1.6012649536132812,
        0.5595256430693994,
        0.5341552517965809,
        0.5877586101023305
      ],
      [
        "31 B",
        2.749645233154297,
        2.332408905029297,
        0.8348674060987107,
        0.7909792914629646,
        0.8749140217859123
      ],
      [
        "64 B",
        2.929229736328125,
        2.5129661560058594,
        0.854196977154036,
        0.8075019286724129,
        0.9016305726252258
      ],
      [
        "256 B",
        4.6244964599609375,
        4.516929626464844,
        0.9784994187266839,
        0.9537717367308707,
        1.0020083251298388
      ],
      [
        "4,093 B",
        46.53317882410344,
        48.73261771163698,
        1.0250407659048957,
        1.0071954619322272,
        1.0414112572606768
      ],
      [
        "4 KiB",
        49.2532958984375,
        50.5302734375,
        1.0274950114989707,
        1.004796074373896,
        1.0516131348248132
      ],
      [
        "64 KiB",
        1132.8203125,
        1036.123046875,
        0.9113980822314693,
        0.8980575641293048,
        0.9237390178472414
      ],
      [
        "1 MiB",
        23324.1875,
        22502.15625,
        0.9501561669394148,
        0.8896227561535996,
        0.9978746280835071
      ]
    ],
    "compare-libc/equal": [
      [
        "8 B",
        2.535259246826172,
        1.8271064758300781,
        0.7121393818432842,
        0.6855901248030812,
        0.7388600058505239
      ],
      [
        "16 B",
        2.498504638671875,
        1.8290023803710938,
        0.7497551337375373,
        0.7125203091563048,
        0.8079256072699764
      ],
      [
        "31 B",
        2.5471572875976562,
        2.1014785766601562,
        0.8391632495298965,
        0.7970550805368884,
        0.890155051486166
      ],
      [
        "64 B",
        2.677692413330078,
        2.466564178466797,
        0.8974174714188118,
        0.8552404273577854,
        0.9367315353183622
      ],
      [
        "256 B",
        4.635595621969808,
        4.3063702024341115,
        0.9601540434128948,
        0.9373754760208359,
        0.9900890952848272
      ],
      [
        "4,093 B",
        48.21827720839434,
        49.257198633479746,
        1.0270152959891161,
        0.998121491570959,
        1.0549579486312177
      ],
      [
        "4 KiB",
        48.64627594627595,
        49.64212454212454,
        1.007369676533256,
        0.9801763489072681,
        1.0315333142345129
      ],
      [
        "64 KiB",
        1134.5127201565558,
        1035.6594911937377,
        0.9119444391258165,
        0.9005677938111936,
        0.9255462565704562
      ],
      [
        "1 MiB",
        23296.483870967742,
        21958.709677419356,
        0.9254380299395911,
        0.894498790686626,
        0.9581838427939653
      ]
    ]
  },
  "limits": {
    "literal": {
      "-j1": {
        "wall": 27.628615,
        "cpu": 27.225
      },
      "-j2": {
        "wall": 28.694522,
        "cpu": 31.9645
      },
      "-j4": {
        "wall": 27.9309875,
        "cpu": 35.6235
      },
      "-j6": {
        "wall": 27.235829,
        "cpu": 38.173
      },
      "-j8": {
        "wall": 23.453964999999997,
        "cpu": 42.089
      },
      "-j10": {
        "wall": 20.485474,
        "cpu": 43.665
      },
      "-j12": {
        "wall": 22.4433335,
        "cpu": 43.743
      },
      "-j16": {
        "wall": 19.365920000000003,
        "cpu": 44.648
      }
    },
    "matching": {
      "-j1": {
        "wall": 12.8847225,
        "cpu": 12.5325
      },
      "-j2": {
        "wall": 10.549091,
        "cpu": 17.1735
      },
      "-j4": {
        "wall": 7.4100195,
        "cpu": 18.792
      },
      "-j6": {
        "wall": 6.653207,
        "cpu": 20.9235
      },
      "-j8": {
        "wall": 6.053102,
        "cpu": 21.6005
      },
      "-j10": {
        "wall": 5.839290500000001,
        "cpu": 23.248
      },
      "-j12": {
        "wall": 5.945092,
        "cpu": 24.6465
      },
      "-j16": {
        "wall": 5.7085550000000005,
        "cpu": 26.86
      }
    },
    "lines": {
      "-j1": {
        "wall": 28.895291,
        "cpu": 28.408
      },
      "-j2": {
        "wall": 21.522519000000003,
        "cpu": 32.2765
      },
      "-j4": {
        "wall": 16.0766125,
        "cpu": 35.682
      },
      "-j6": {
        "wall": 15.066922000000002,
        "cpu": 39.308
      },
      "-j8": {
        "wall": 11.925982999999999,
        "cpu": 43.1685
      },
      "-j10": {
        "wall": 11.181549,
        "cpu": 42.8995
      },
      "-j12": {
        "wall": 11.2088265,
        "cpu": 43.4265
      },
      "-j16": {
        "wall": 11.3971085,
        "cpu": 46.3425
      }
    },
    "alternatives": {
      "-j1": {
        "wall": 30.6976005,
        "cpu": 30.2505
      },
      "-j2": {
        "wall": 23.9464355,
        "cpu": 35.5615
      },
      "-j4": {
        "wall": 21.0330065,
        "cpu": 40.2005
      },
      "-j6": {
        "wall": 17.036887,
        "cpu": 41.9665
      },
      "-j8": {
        "wall": 13.278012,
        "cpu": 47.4165
      },
      "-j10": {
        "wall": 12.686870500000001,
        "cpu": 46.3715
      },
      "-j12": {
        "wall": 13.157688499999999,
        "cpu": 48.621
      },
      "-j16": {
        "wall": 12.1030055,
        "cpu": 47.3865
      }
    },
    "files": {
      "-j1": {
        "wall": 5.283473,
        "cpu": 5.174
      },
      "-j2": {
        "wall": 4.1783035,
        "cpu": 5.8255
      },
      "-j4": {
        "wall": 3.406254,
        "cpu": 6.437
      },
      "-j6": {
        "wall": 3.0186035,
        "cpu": 6.712
      },
      "-j8": {
        "wall": 3.237279,
        "cpu": 7.2595
      },
      "-j10": {
        "wall": 3.182085,
        "cpu": 7.4855
      },
      "-j12": {
        "wall": 3.2761050000000003,
        "cpu": 7.7605
      },
      "-j16": {
        "wall": 3.311772,
        "cpu": 8.287
      }
    },
    "paths": {
      "-j1": {
        "wall": 242.21182950000002,
        "cpu": 241.1615
      },
      "-j2": {
        "wall": 135.4185315,
        "cpu": 272.3425
      },
      "-j4": {
        "wall": 79.2642915,
        "cpu": 311.429
      },
      "-j6": {
        "wall": 66.4062495,
        "cpu": 361.9375
      },
      "-j8": {
        "wall": 62.4957785,
        "cpu": 421.7955
      },
      "-j10": {
        "wall": 58.2578585,
        "cpu": 487.066
      },
      "-j12": {
        "wall": 56.895412,
        "cpu": 549.3965
      },
      "-j16": {
        "wall": 54.0425065,
        "cpu": 702.7585
      }
    },
    "jpg": {
      "-j1": {
        "wall": 241.3012745,
        "cpu": 240.365
      },
      "-j2": {
        "wall": 134.0218115,
        "cpu": 264.087
      },
      "-j4": {
        "wall": 79.969379,
        "cpu": 305.81
      },
      "-j6": {
        "wall": 64.35993350000001,
        "cpu": 352.4115
      },
      "-j8": {
        "wall": 62.2150325,
        "cpu": 405.5205
      },
      "-j10": {
        "wall": 58.780129,
        "cpu": 477.9325
      },
      "-j12": {
        "wall": 56.607251500000004,
        "cpu": 548.4405
      },
      "-j16": {
        "wall": 55.8739625,
        "cpu": 708.9725
      }
    },
    "links": {
      "-j1": {
        "wall": 237.82725349999998,
        "cpu": 236.9845
      },
      "-j2": {
        "wall": 133.3087835,
        "cpu": 263.0695
      },
      "-j4": {
        "wall": 79.43506,
        "cpu": 302.477
      },
      "-j6": {
        "wall": 62.609285,
        "cpu": 336.4575
      },
      "-j8": {
        "wall": 61.120838,
        "cpu": 396.447
      },
      "-j10": {
        "wall": 57.614789,
        "cpu": 462.978
      },
      "-j12": {
        "wall": 56.3864235,
        "cpu": 520.5615
      },
      "-j16": {
        "wall": 55.0328195,
        "cpu": 685.183
      }
    }
  },
  "walks": {
    "walk-wall": [
      [
        "Library",
        4.516059,
        3.546537,
        0.7691706222787398,
        0.7200737127664858,
        0.8255733363490136
      ],
      [
        "Skew",
        2.964003,
        3.12576,
        1.0156220234301017,
        0.9487231638154134,
        1.0788927428333166
      ],
      [
        "Single",
        2.712012,
        2.829298,
        0.9855491677738117,
        0.9256145400064647,
        1.0452333452410816
      ],
      [
        "Balanced",
        3.065195,
        3.108864,
        1.0309215088631831,
        0.9962388188714976,
        1.0700394197133472
      ],
      [
        "Flat",
        2.232469,
        2.148904,
        0.8628155661319099,
        0.8036623988127609,
        0.9208326200003774
      ],
      [
        "Broad",
        3.073061,
        3.074375,
        1.007804997320691,
        0.9545360447770191,
        1.0710730525283847
      ]
    ],
    "walk-cpu": [
      [
        "Library",
        11.733,
        13.002,
        1.1238725959866083,
        1.0595350668944619,
        1.2020328647357263
      ],
      [
        "Skew",
        14.196,
        13.344,
        0.9473791269414665,
        0.9096741661442891,
        0.9891727081328803
      ],
      [
        "Single",
        11.55,
        11.498,
        1.0202500093550555,
        0.9582578673073486,
        1.0778871327264077
      ],
      [
        "Balanced",
        11.504,
        12.143,
        1.047864715938956,
        1.0106698724038377,
        1.0834496237676674
      ],
      [
        "Flat",
        5.881,
        4.603,
        0.7427207590157728,
        0.7126658040846078,
        0.7739759933220483
      ],
      [
        "Broad",
        18.346,
        18.476,
        1.0168927146426252,
        0.9800955364516721,
        1.055502937571395
      ]
    ]
  },
  "pairedTimes": {
    "literal": {
      "tools": {
        "Kern -j1": [
          0.6214773427468372,
          0.5735062933315512,
          0.6628030646127587
        ],
        "Blood": [
          0.5718689515609496,
          0.5336648692160921,
          0.6097331492525186
        ],
        "Rust": [
          0.8429507973553351,
          0.79561884429464,
          0.9127945743614134
        ]
      },
      "limits": {
        "-j1": [
          0.6432357492668554,
          0.5653646608233607,
          0.717899014688079
        ],
        "-j8": [
          0.8065868645444846,
          0.7414509936384652,
          0.8766504529102997
        ],
        "-j12": [
          0.8177058728067929,
          0.7427708280374358,
          0.8980336863440257
        ]
      }
    },
    "matching": {
      "tools": {
        "Kern -j1": [
          0.41265077507615433,
          0.3773245965795634,
          0.4487499172750609
        ],
        "Blood": [
          0.3512985899821483,
          0.3149644682145418,
          0.38219492469917266
        ],
        "Rust": [
          0.4564217883064484,
          0.4216886108561437,
          0.4942758289874185
        ]
      },
      "limits": {
        "-j1": [
          0.4355187894494571,
          0.40276381200019495,
          0.4711850739409104
        ],
        "-j8": [
          0.9462689418114277,
          0.8455894107784472,
          1.0475517988997916
        ],
        "-j12": [
          0.9533436103233793,
          0.8641093329093993,
          1.05027082515014
        ]
      }
    },
    "lines": {
      "tools": {
        "Kern -j1": [
          0.3948114757846424,
          0.3492997900078365,
          0.4423902695007526
        ],
        "Blood": [
          0.3647724012184909,
          0.3226450552771735,
          0.40939842323063413
        ],
        "Rust": [
          0.7218625260397997,
          0.6748473670785456,
          0.7738742397683125
        ]
      },
      "limits": {
        "-j1": [
          0.3961411226692494,
          0.3673574764458237,
          0.42776403866877444
        ],
        "-j8": [
          0.9411683251560451,
          0.8750945815583608,
          1.0197271851637708
        ],
        "-j12": [
          1.0438069478667689,
          0.9593738252010343,
          1.147970396261313
        ]
      }
    },
    "alternatives": {
      "tools": {
        "Kern -j1": [
          0.4130352666098592,
          0.373331487509252,
          0.4496511535278933
        ],
        "Blood": [
          0.37323398836187327,
          0.3318092871852658,
          0.4165062385879148
        ],
        "Rust": [
          0.8175431919670485,
          0.7516557271501132,
          0.8766990528051852
        ]
      },
      "limits": {
        "-j1": [
          0.40610991521809414,
          0.37950391422634666,
          0.43664901566377734
        ],
        "-j8": [
          0.9249154515857799,
          0.8345355686101257,
          1.0221033017456913
        ],
        "-j12": [
          0.9463797729664842,
          0.8497735971252003,
          1.0633556863016038
        ]
      }
    },
    "files": {
      "tools": {
        "Kern -j1": [
          0.49300305999557076,
          0.438329739872025,
          0.5571803117325325
        ],
        "Blood": [
          0.9430934366757942,
          0.8749048028157019,
          1.02184904137165
        ],
        "Rust": [
          0.48803922646359726,
          0.4477902478575188,
          0.5337911091851859
        ]
      },
      "limits": {
        "-j1": [
          0.6494893754283755,
          0.5793569728659022,
          0.7284925130065268
        ],
        "-j8": [
          1.013745552029141,
          0.9298980716430506,
          1.111256597872408
        ],
        "-j12": [
          0.9950520440724416,
          0.9104705705148093,
          1.1027071411058567
        ]
      }
    },
    "paths": {
      "tools": {
        "Kern -j1": [
          0.23082960524798904,
          0.21940267038376074,
          0.24213506780444838
        ],
        "Blood": [
          0.7736433734713211,
          0.7412107982934372,
          0.8063094283010682
        ],
        "Rust": [
          0.8561733065197042,
          0.8307505530221178,
          0.8894983565423986
        ]
      },
      "limits": {
        "-j1": [
          0.22366946544835456,
          0.21878884507821814,
          0.22866677915018746
        ],
        "-j8": [
          0.8595626570792584,
          0.82881502970764,
          0.8941279680591238
        ],
        "-j12": [
          0.9545318994593078,
          0.92378767415193,
          0.9830368678604776
        ]
      }
    },
    "jpg": {
      "tools": {
        "Kern -j1": [
          0.23143908543699165,
          0.2186288192748363,
          0.2456382655378082
        ],
        "Blood": [
          0.7766209465211142,
          0.7355049059396059,
          0.8211355223785198
        ],
        "Rust": [
          0.8562840455019366,
          0.8097349851867267,
          0.9033861739050383
        ]
      },
      "limits": {
        "-j1": [
          0.233610832259094,
          0.22577680810481712,
          0.2403096574562971
        ],
        "-j8": [
          0.8837302778776317,
          0.8382221721680193,
          0.9229187284554344
        ],
        "-j12": [
          0.9937790235088636,
          0.963362745117075,
          1.0289082691179279
        ]
      }
    },
    "links": {
      "tools": {
        "Kern -j1": [
          0.23641712274655197,
          0.21795401856615698,
          0.2639155883281065
        ],
        "Blood": [
          0.7121171498158985,
          0.616607163715617,
          0.8148478604111301
        ],
        "Rust": [
          0.7949606680549008,
          0.6879063871827811,
          0.9003854116298119
        ]
      },
      "limits": {
        "-j1": [
          0.23134843863680135,
          0.22517229697482813,
          0.23831811067317846
        ],
        "-j8": [
          0.8937866402874164,
          0.8536398957726301,
          0.9290795182501723
        ],
        "-j12": [
          0.980645934412478,
          0.949843952132828,
          1.0146611719727612
        ]
      }
    }
  },
  "clampStudy": {
    "revision": "01bd4902ff8982d2f8c758c2f9fffe61312505b6",
    "finished": "2026-12-17T00:23:54.816534+00:00",
    "risks": [
      "cpu_pressure_over_5pct",
      "cpu_throttle_counter_increased",
      "gpu_throttle_observed"
    ]
  },
  "tokenizers": {
    "cl100k_base": {
      "Kern": {
        "clamp": 12,
        "median": 12,
        "between": 14,
        "program": 12.666666666666666,
        "task": 50.333333333333336,
        "result": 50.333333333333336
      },
      "C": {
        "clamp": 111,
        "median": 109,
        "between": 81,
        "program": 100.33333333333333,
        "task": 138.0,
        "result": 138.0
      },
      "C++": {
        "clamp": 125,
        "median": 102,
        "between": 87,
        "program": 104.66666666666667,
        "task": 142.33333333333334,
        "result": 142.33333333333334
      },
      "Rust": {
        "clamp": 96,
        "median": 130,
        "between": 133,
        "program": 119.66666666666667,
        "task": 157.33333333333334,
        "result": 157.33333333333334
      },
      "Strict": {
        "clamp": 43,
        "median": 36,
        "between": 43,
        "program": 40.666666666666664,
        "task": 78.33333333333333,
        "result": 78.33333333333333
      },
      "Bend": {
        "clamp": 254,
        "median": 197,
        "between": 198,
        "program": 216.33333333333334,
        "task": 254.0,
        "result": 254.0
      },
      "Go": {
        "clamp": 80,
        "median": 86,
        "between": 97,
        "program": 87.66666666666667,
        "task": 125.33333333333333,
        "result": 125.33333333333333
      },
      "Lean": {
        "clamp": 58,
        "median": 63,
        "between": 63,
        "program": 61.333333333333336,
        "task": 99.0,
        "result": 99.0
      },
      "Swift": {
        "clamp": 42,
        "median": 22,
        "between": 50,
        "program": 38.0,
        "task": 75.66666666666667,
        "result": 75.66666666666667
      },
      "Zig": {
        "clamp": 130,
        "median": 162,
        "between": 156,
        "program": 149.33333333333334,
        "task": 187.0,
        "result": 187.0
      },
      "Zero": {
        "clamp": 115,
        "median": 231,
        "between": 169,
        "program": 171.66666666666666,
        "task": 209.33333333333334,
        "result": 209.33333333333334
      },
      "Python": {
        "clamp": 22,
        "median": 17,
        "between": 25,
        "program": 21.333333333333332,
        "task": 59.0,
        "result": 59.0
      },
      "Ruby": {
        "clamp": 18,
        "median": 12,
        "between": 28,
        "program": 19.333333333333332,
        "task": 57.0,
        "result": 57.0
      },
      "Lua": {
        "clamp": 25,
        "median": 30,
        "between": 37,
        "program": 30.666666666666668,
        "task": 68.33333333333333,
        "result": 68.33333333333333
      },
      "ASM x86-64": {
        "clamp": 138,
        "median": 243,
        "between": 201,
        "program": 194.0,
        "task": 231.66666666666666,
        "result": 231.66666666666666
      },
      "Cobalt": {
        "clamp": 146,
        "median": 188,
        "between": 125,
        "program": 153.0,
        "task": 190.66666666666666,
        "result": 190.66666666666666
      },
      "D": {
        "clamp": 28,
        "median": 30,
        "between": 34,
        "program": 30.666666666666668,
        "task": 68.33333333333333,
        "result": 68.33333333333333
      },
      "Dart": {
        "clamp": 23,
        "median": 24,
        "between": 42,
        "program": 29.666666666666668,
        "task": 67.33333333333333,
        "result": 67.33333333333333
      },
      "Elixir": {
        "clamp": 24,
        "median": 27,
        "between": 38,
        "program": 29.666666666666668,
        "task": 67.33333333333333,
        "result": 67.33333333333333
      },
      "Haskell": {
        "clamp": 32,
        "median": 34,
        "between": 38,
        "program": 34.666666666666664,
        "task": 72.33333333333333,
        "result": 72.33333333333333
      },
      "HolyC": {
        "clamp": 63,
        "median": 98,
        "between": 59,
        "program": 73.33333333333333,
        "task": 111.0,
        "result": 111.0
      },
      "Julia": {
        "clamp": 16,
        "median": 10,
        "between": 11,
        "program": 12.333333333333334,
        "task": 50.0,
        "result": 50.0
      },
      "Mojo": {
        "clamp": 27,
        "median": 60,
        "between": 60,
        "program": 49.0,
        "task": 86.66666666666667,
        "result": 86.66666666666667
      },
      "R": {
        "clamp": 25,
        "median": 19,
        "between": 22,
        "program": 22.0,
        "task": 59.666666666666664,
        "result": 59.666666666666664
      }
    },
    "p50k_base": {
      "Kern": {
        "clamp": 15,
        "median": 19,
        "between": 21,
        "program": 18.333333333333332,
        "task": 54.333333333333336,
        "result": 54.333333333333336
      },
      "C": {
        "clamp": 135,
        "median": 137,
        "between": 108,
        "program": 126.66666666666667,
        "task": 162.66666666666666,
        "result": 162.66666666666666
      },
      "C++": {
        "clamp": 157,
        "median": 136,
        "between": 114,
        "program": 135.66666666666666,
        "task": 171.66666666666666,
        "result": 171.66666666666666
      },
      "Rust": {
        "clamp": 124,
        "median": 167,
        "between": 165,
        "program": 152.0,
        "task": 188.0,
        "result": 188.0
      },
      "Strict": {
        "clamp": 48,
        "median": 57,
        "between": 58,
        "program": 54.333333333333336,
        "task": 90.33333333333333,
        "result": 90.33333333333333
      },
      "Bend": {
        "clamp": 319,
        "median": 252,
        "between": 257,
        "program": 276.0,
        "task": 312.0,
        "result": 312.0
      },
      "Go": {
        "clamp": 118,
        "median": 141,
        "between": 156,
        "program": 138.33333333333334,
        "task": 174.33333333333334,
        "result": 174.33333333333334
      },
      "Lean": {
        "clamp": 58,
        "median": 66,
        "between": 65,
        "program": 63.0,
        "task": 99.0,
        "result": 99.0
      },
      "Swift": {
        "clamp": 54,
        "median": 33,
        "between": 57,
        "program": 48.0,
        "task": 84.0,
        "result": 84.0
      },
      "Zig": {
        "clamp": 154,
        "median": 191,
        "between": 183,
        "program": 176.0,
        "task": 212.0,
        "result": 212.0
      },
      "Zero": {
        "clamp": 159,
        "median": 313,
        "between": 227,
        "program": 233.0,
        "task": 269.0,
        "result": 269.0
      },
      "Python": {
        "clamp": 28,
        "median": 24,
        "between": 33,
        "program": 28.333333333333332,
        "task": 64.33333333333333,
        "result": 64.33333333333333
      },
      "Ruby": {
        "clamp": 22,
        "median": 17,
        "between": 33,
        "program": 24.0,
        "task": 60.0,
        "result": 60.0
      },
      "Lua": {
        "clamp": 33,
        "median": 41,
        "between": 44,
        "program": 39.333333333333336,
        "task": 75.33333333333333,
        "result": 75.33333333333333
      },
      "ASM x86-64": {
        "clamp": 164,
        "median": 275,
        "between": 235,
        "program": 224.66666666666666,
        "task": 260.6666666666667,
        "result": 260.6666666666667
      },
      "Cobalt": {
        "clamp": 165,
        "median": 219,
        "between": 150,
        "program": 178.0,
        "task": 214.0,
        "result": 214.0
      },
      "D": {
        "clamp": 35,
        "median": 39,
        "between": 41,
        "program": 38.333333333333336,
        "task": 74.33333333333333,
        "result": 74.33333333333333
      },
      "Dart": {
        "clamp": 32,
        "median": 34,
        "between": 51,
        "program": 39.0,
        "task": 75.0,
        "result": 75.0
      },
      "Elixir": {
        "clamp": 37,
        "median": 44,
        "between": 51,
        "program": 44.0,
        "task": 80.0,
        "result": 80.0
      },
      "Haskell": {
        "clamp": 32,
        "median": 38,
        "between": 45,
        "program": 38.333333333333336,
        "task": 74.33333333333333,
        "result": 74.33333333333333
      },
      "HolyC": {
        "clamp": 73,
        "median": 119,
        "between": 77,
        "program": 89.66666666666667,
        "task": 125.66666666666667,
        "result": 125.66666666666667
      },
      "Julia": {
        "clamp": 19,
        "median": 15,
        "between": 15,
        "program": 16.333333333333332,
        "task": 52.333333333333336,
        "result": 52.333333333333336
      },
      "Mojo": {
        "clamp": 36,
        "median": 78,
        "between": 72,
        "program": 62.0,
        "task": 98.0,
        "result": 98.0
      },
      "R": {
        "clamp": 33,
        "median": 28,
        "between": 34,
        "program": 31.666666666666668,
        "task": 67.66666666666667,
        "result": 67.66666666666667
      }
    }
  },
  "desktop": {
    "sizes": {
      "clamp": {
        "x86_64-windows": 2560,
        "x86_64-macos": 12992,
        "x86_64-linux": 580,
        "aarch64-windows": 2560,
        "aarch64-macos": 50144,
        "aarch64-linux": 636
      },
      "interval": {
        "x86_64-windows": 2560,
        "x86_64-macos": 12992,
        "x86_64-linux": 596,
        "aarch64-windows": 2560,
        "aarch64-macos": 50144,
        "aarch64-linux": 668
      },
      "median": {
        "x86_64-windows": 3072,
        "x86_64-macos": 12992,
        "x86_64-linux": 865,
        "aarch64-windows": 3072,
        "aarch64-macos": 50144,
        "aarch64-linux": 1000
      },
      "odd": {
        "x86_64-windows": 3072,
        "x86_64-macos": 12992,
        "x86_64-linux": 740,
        "aarch64-windows": 3072,
        "aarch64-macos": 50144,
        "aarch64-linux": 908
      },
      "lights": {
        "x86_64-windows": 9216,
        "x86_64-macos": 21248,
        "x86_64-linux": 7188,
        "aarch64-windows": 12288,
        "aarch64-macos": 50144,
        "aarch64-linux": 10148
      },
      "vote-bits": {
        "x86_64-windows": 2560,
        "x86_64-macos": 12992,
        "x86_64-linux": 602,
        "aarch64-windows": 3072,
        "aarch64-macos": 50144,
        "aarch64-linux": 700
      },
      "mask": {
        "x86_64-windows": 2560,
        "x86_64-macos": 12992,
        "x86_64-linux": 590,
        "aarch64-windows": 3072,
        "aarch64-macos": 50144,
        "aarch64-linux": 676
      },
      "application": {
        "aarch64-linux": 75328,
        "aarch64-macos": 112144,
        "aarch64-windows": 20992,
        "x86_64-linux": 36912,
        "x86_64-macos": 68432,
        "x86_64-windows": 20480
      },
      "todo": {
        "aarch64-linux": 75160,
        "aarch64-macos": 126512,
        "aarch64-windows": 37888,
        "x86_64-linux": 53088,
        "x86_64-macos": 82912,
        "x86_64-windows": 34304
      }
    },
    "travel": [
      0,
      10670,
      32775,
      57239,
      79859,
      99032,
      114468,
      126480,
      135603,
      142408,
      147413,
      151053,
      153676,
      155552,
      156885,
      157827,
      158489,
      158953,
      159277,
      159502,
      159658,
      159766,
      159840,
      159891,
      159926,
      159950,
      159967,
      159978,
      159986,
      159991,
      159995,
      159997,
      159999,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000,
      160000
    ],
    "velocity": [
      0,
      1107979,
      1457617,
      1438193,
      1261358,
      1037122,
      818637,
      628228,
      472263,
      349469,
      255407,
      184793,
      132594,
      94477,
      66915,
      47149,
      33070,
      23104,
      16081,
      11153,
      7711,
      5315,
      3652,
      2503,
      1711,
      1166,
      791,
      530,
      354,
      232,
      151,
      92,
      55,
      27,
      10,
      3,
      1,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0
    ],
    "timings": {
      "application": [
        {
          "scalar": 1210.5863125,
          "fast": 35.340375,
          "speedup": 34.26240964981615
        },
        {
          "scalar": 1980.26096875,
          "fast": 12.0256875,
          "speedup": 164.65517838762423
        }
      ],
      "todo": [
        {
          "scalar": 2021.6108125,
          "fast": 49.4685625,
          "speedup": 40.8786856922573
        },
        {
          "scalar": 3229.2600625,
          "fast": 13.673125,
          "speedup": 236.18423929236508
        }
      ]
    }
  },
  "forms": {
    "encodings": [
      "o200k_base",
      "cl100k_base",
      "p50k_base"
    ],
    "cases": {
      "table": {
        "single": {
          "Kern": [
            3,
            3,
            3
          ],
          "CSV": [
            3,
            3,
            3
          ],
          "JSON": [
            6,
            6,
            7
          ],
          "JSON rows": [
            7,
            7,
            7
          ],
          "JSONL": [
            5,
            5,
            5
          ],
          "TOON": [
            9,
            9,
            9
          ],
          "Kern named": [
            6,
            6,
            7
          ]
        },
        "prices": {
          "Kern": [
            14,
            14,
            12
          ],
          "CSV": [
            15,
            15,
            17
          ],
          "JSON": [
            29,
            26,
            31
          ],
          "JSON rows": [
            22,
            20,
            23
          ],
          "JSONL": [
            30,
            27,
            33
          ],
          "TOON": [
            22,
            22,
            24
          ],
          "Kern named": [
            18,
            18,
            16
          ]
        },
        "indices": {
          "Kern": [
            201,
            201,
            201
          ],
          "CSV": [
            201,
            201,
            201
          ],
          "JSON": [
            402,
            402,
            403
          ],
          "JSON rows": [
            205,
            205,
            205
          ],
          "JSONL": [
            500,
            500,
            599
          ],
          "TOON": [
            405,
            405,
            306
          ],
          "Kern named": [
            205,
            205,
            205
          ]
        },
        "wide": {
          "Kern": [
            352,
            352,
            228
          ],
          "CSV": [
            383,
            383,
            383
          ],
          "JSON": [
            770,
            770,
            771
          ],
          "JSON rows": [
            387,
            387,
            387
          ],
          "JSONL": [
            772,
            772,
            775
          ],
          "TOON": [
            395,
            395,
            392
          ],
          "Kern named": [
            356,
            356,
            232
          ]
        },
        "dense": {
          "Kern": [
            1066,
            1066,
            839
          ],
          "CSV": [
            1066,
            1066,
            1073
          ],
          "JSON": [
            2305,
            2050,
            2051
          ],
          "JSON rows": [
            1076,
            1043,
            1077
          ],
          "JSONL": [
            2367,
            2112,
            2175
          ],
          "TOON": [
            1164,
            1164,
            1142
          ],
          "Kern named": [
            1070,
            1070,
            843
          ]
        },
        "missing": {
          "Kern": [
            124,
            124,
            110
          ],
          "CSV": [
            108,
            108,
            113
          ],
          "JSON": [
            299,
            295,
            296
          ],
          "JSON rows": [
            130,
            130,
            158
          ],
          "JSONL": [
            321,
            317,
            340
          ],
          "TOON": [
            177,
            177,
            183
          ],
          "Kern named": [
            128,
            128,
            114
          ]
        },
        "limits": {
          "Kern": [
            45,
            45,
            57
          ],
          "CSV": [
            45,
            45,
            53
          ],
          "JSON": [
            67,
            65,
            73
          ],
          "JSON rows": [
            53,
            53,
            64
          ],
          "JSONL": [
            69,
            67,
            79
          ],
          "TOON": [
            60,
            60,
            70
          ],
          "Kern named": [
            48,
            48,
            60
          ]
        },
        "unicode": {
          "Kern": [
            35,
            44,
            52
          ],
          "CSV": [
            27,
            37,
            41
          ],
          "JSON": [
            43,
            53,
            57
          ],
          "JSON rows": [
            34,
            40,
            49
          ],
          "JSONL": [
            44,
            54,
            61
          ],
          "TOON": [
            31,
            44,
            50
          ],
          "Kern named": [
            38,
            47,
            55
          ]
        },
        "quoting": {
          "Kern": [
            38,
            38,
            45
          ],
          "CSV": [
            33,
            33,
            41
          ],
          "JSON": [
            63,
            63,
            65
          ],
          "JSON rows": [
            47,
            47,
            50
          ],
          "JSONL": [
            65,
            65,
            73
          ],
          "TOON": [
            55,
            55,
            57
          ],
          "Kern named": [
            40,
            40,
            48
          ]
        },
        "text": {
          "Kern": [
            31,
            29,
            39
          ],
          "CSV": [
            24,
            23,
            26
          ],
          "JSON": [
            47,
            46,
            46
          ],
          "JSON rows": [
            37,
            27,
            39
          ],
          "JSONL": [
            54,
            53,
            63
          ],
          "TOON": [
            44,
            44,
            54
          ],
          "Kern named": [
            34,
            32,
            42
          ]
        },
        "grouped": {
          "Kern": [
            163,
            163,
            131
          ],
          "CSV": [
            197,
            197,
            198
          ],
          "JSON": [
            386,
            386,
            419
          ],
          "JSON rows": [
            232,
            231,
            233
          ],
          "JSONL": [
            416,
            416,
            479
          ],
          "TOON": [
            233,
            233,
            235
          ],
          "Kern named": [
            167,
            167,
            135
          ]
        },
        "alternating": {
          "Kern": [
            152,
            152,
            131
          ],
          "CSV": [
            197,
            197,
            198
          ],
          "JSON": [
            386,
            386,
            419
          ],
          "JSON rows": [
            232,
            231,
            233
          ],
          "JSONL": [
            416,
            416,
            479
          ],
          "TOON": [
            233,
            233,
            235
          ],
          "Kern named": [
            156,
            156,
            135
          ]
        }
      },
      "icon": {
        "add": {
          "Kern": [
            11,
            11,
            11
          ],
          "SVG": [
            69,
            68,
            75
          ],
          "Kern named": [
            15,
            15,
            15
          ],
          "SVGO": [
            70,
            69,
            77
          ]
        },
        "archive": {
          "Kern": [
            25,
            25,
            25
          ],
          "SVG": [
            84,
            83,
            89
          ],
          "Kern named": [
            29,
            29,
            29
          ],
          "SVGO": [
            84,
            83,
            89
          ]
        },
        "bookmark": {
          "Kern": [
            14,
            14,
            15
          ],
          "SVG": [
            49,
            48,
            50
          ],
          "Kern named": [
            18,
            18,
            19
          ],
          "SVGO": [
            50,
            49,
            53
          ]
        },
        "check": {
          "Kern": [
            6,
            6,
            7
          ],
          "SVG": [
            69,
            68,
            72
          ],
          "Kern named": [
            10,
            10,
            11
          ],
          "SVGO": [
            69,
            68,
            73
          ]
        },
        "cloud": {
          "Kern": [
            18,
            18,
            22
          ],
          "SVG": [
            98,
            97,
            88
          ],
          "Kern named": [
            22,
            22,
            26
          ],
          "SVGO": [
            99,
            98,
            95
          ]
        },
        "code": {
          "Kern": [
            15,
            15,
            19
          ],
          "SVG": [
            89,
            88,
            84
          ],
          "Kern named": [
            19,
            19,
            23
          ],
          "SVGO": [
            90,
            89,
            89
          ]
        },
        "compass": {
          "Kern": [
            13,
            13,
            15
          ],
          "SVG": [
            88,
            86,
            90
          ],
          "Kern named": [
            17,
            17,
            19
          ],
          "SVGO": [
            88,
            86,
            93
          ]
        },
        "cube": {
          "Kern": [
            23,
            24,
            25
          ],
          "SVG": [
            95,
            95,
            92
          ],
          "Kern named": [
            27,
            28,
            29
          ],
          "SVGO": [
            97,
            97,
            98
          ]
        },
        "document": {
          "Kern": [
            30,
            31,
            31
          ],
          "SVG": [
            91,
            91,
            95
          ],
          "Kern named": [
            34,
            35,
            35
          ],
          "SVGO": [
            92,
            92,
            96
          ]
        },
        "download": {
          "Kern": [
            20,
            20,
            21
          ],
          "SVG": [
            85,
            84,
            86
          ],
          "Kern named": [
            24,
            24,
            25
          ],
          "SVGO": [
            87,
            86,
            90
          ]
        },
        "eye": {
          "Kern": [
            17,
            17,
            19
          ],
          "SVG": [
            92,
            90,
            93
          ],
          "Kern named": [
            21,
            21,
            23
          ],
          "SVGO": [
            92,
            90,
            96
          ]
        },
        "filter": {
          "Kern": [
            17,
            17,
            17
          ],
          "SVG": [
            76,
            75,
            81
          ],
          "Kern named": [
            21,
            21,
            21
          ],
          "SVGO": [
            79,
            78,
            84
          ]
        },
        "fit": {
          "Kern": [
            29,
            29,
            29
          ],
          "SVG": [
            89,
            88,
            93
          ],
          "Kern named": [
            33,
            33,
            33
          ],
          "SVGO": [
            92,
            91,
            96
          ]
        },
        "folder": {
          "Kern": [
            16,
            16,
            16
          ],
          "SVG": [
            74,
            73,
            80
          ],
          "Kern named": [
            20,
            20,
            20
          ],
          "SVGO": [
            74,
            73,
            80
          ]
        },
        "heart": {
          "Kern": [
            26,
            26,
            30
          ],
          "SVG": [
            91,
            90,
            72
          ],
          "Kern named": [
            30,
            30,
            34
          ],
          "SVGO": [
            91,
            90,
            80
          ]
        },
        "hexagon": {
          "Kern": [
            15,
            15,
            16
          ],
          "SVG": [
            53,
            52,
            52
          ],
          "Kern named": [
            19,
            19,
            20
          ],
          "SVGO": [
            53,
            52,
            54
          ]
        },
        "home": {
          "Kern": [
            19,
            19,
            20
          ],
          "SVG": [
            82,
            81,
            85
          ],
          "Kern named": [
            23,
            23,
            24
          ],
          "SVGO": [
            84,
            83,
            88
          ]
        },
        "layers": {
          "Kern": [
            18,
            19,
            23
          ],
          "SVG": [
            97,
            97,
            89
          ],
          "Kern named": [
            22,
            23,
            27
          ],
          "SVGO": [
            97,
            97,
            94
          ]
        },
        "lightning": {
          "Kern": [
            15,
            15,
            16
          ],
          "SVG": [
            53,
            52,
            52
          ],
          "Kern named": [
            19,
            19,
            20
          ],
          "SVGO": [
            55,
            54,
            55
          ]
        },
        "lock": {
          "Kern": [
            25,
            25,
            27
          ],
          "SVG": [
            105,
            103,
            108
          ],
          "Kern named": [
            29,
            29,
            31
          ],
          "SVGO": [
            106,
            104,
            111
          ]
        },
        "more": {
          "Kern": [
            17,
            17,
            19
          ],
          "SVG": [
            69,
            66,
            76
          ],
          "Kern named": [
            21,
            21,
            23
          ],
          "SVGO": [
            69,
            66,
            76
          ]
        },
        "pause": {
          "Kern": [
            21,
            22,
            22
          ],
          "SVG": [
            53,
            53,
            57
          ],
          "Kern named": [
            25,
            26,
            26
          ],
          "SVGO": [
            54,
            54,
            58
          ]
        },
        "pin": {
          "Kern": [
            23,
            23,
            24
          ],
          "SVG": [
            104,
            102,
            101
          ],
          "Kern named": [
            27,
            27,
            28
          ],
          "SVGO": [
            105,
            103,
            106
          ]
        },
        "play": {
          "Kern": [
            7,
            7,
            9
          ],
          "SVG": [
            45,
            44,
            45
          ],
          "Kern named": [
            11,
            11,
            13
          ],
          "SVGO": [
            45,
            44,
            46
          ]
        },
        "search": {
          "Kern": [
            10,
            10,
            10
          ],
          "SVG": [
            79,
            77,
            85
          ],
          "Kern named": [
            14,
            14,
            14
          ],
          "SVGO": [
            79,
            77,
            85
          ]
        },
        "send": {
          "Kern": [
            13,
            14,
            15
          ],
          "SVG": [
            79,
            79,
            80
          ],
          "Kern named": [
            17,
            18,
            19
          ],
          "SVGO": [
            79,
            79,
            82
          ]
        },
        "signal": {
          "Kern": [
            21,
            21,
            22
          ],
          "SVG": [
            95,
            93,
            96
          ],
          "Kern named": [
            25,
            25,
            26
          ],
          "SVGO": [
            95,
            93,
            98
          ]
        },
        "stop": {
          "Kern": [
            7,
            7,
            8
          ],
          "SVG": [
            49,
            48,
            55
          ],
          "Kern named": [
            11,
            11,
            12
          ],
          "SVGO": [
            49,
            48,
            55
          ]
        },
        "sun": {
          "Kern": [
            42,
            42,
            45
          ],
          "SVG": [
            127,
            125,
            120
          ],
          "Kern named": [
            46,
            46,
            49
          ],
          "SVGO": [
            129,
            127,
            126
          ]
        },
        "toggle": {
          "Kern": [
            21,
            21,
            21
          ],
          "SVG": [
            74,
            72,
            81
          ],
          "Kern named": [
            24,
            24,
            25
          ],
          "SVGO": [
            74,
            72,
            81
          ]
        },
        "trend": {
          "Kern": [
            19,
            19,
            20
          ],
          "SVG": [
            81,
            80,
            81
          ],
          "Kern named": [
            22,
            22,
            24
          ],
          "SVGO": [
            82,
            81,
            84
          ]
        },
        "volume": {
          "Kern": [
            30,
            31,
            30
          ],
          "SVG": [
            99,
            99,
            97
          ],
          "Kern named": [
            34,
            35,
            34
          ],
          "SVGO": [
            100,
            100,
            101
          ]
        }
      },
      "solid": {
        "brick": {
          "Kern": [
            7,
            7,
            4
          ],
          "OBJ": [
            159,
            159,
            99
          ],
          "Kern named": [
            11,
            11,
            8
          ]
        },
        "channel": {
          "Kern": [
            36,
            36,
            19
          ],
          "OBJ": [
            351,
            351,
            219
          ],
          "Kern named": [
            40,
            40,
            23
          ]
        },
        "cross": {
          "Kern": [
            52,
            52,
            27
          ],
          "OBJ": [
            543,
            543,
            339
          ],
          "Kern named": [
            56,
            56,
            31
          ]
        },
        "cube": {
          "Kern": [
            3,
            3,
            2
          ],
          "OBJ": [
            159,
            159,
            99
          ],
          "Kern named": [
            7,
            7,
            6
          ]
        },
        "diamond": {
          "Kern": [
            32,
            32,
            21
          ],
          "OBJ": [
            159,
            159,
            107
          ],
          "Kern named": [
            36,
            36,
            25
          ]
        },
        "house": {
          "Kern": [
            24,
            24,
            13
          ],
          "OBJ": [
            207,
            207,
            129
          ],
          "Kern named": [
            28,
            28,
            17
          ]
        },
        "octagon": {
          "Kern": [
            36,
            36,
            19
          ],
          "OBJ": [
            351,
            351,
            219
          ],
          "Kern named": [
            40,
            40,
            23
          ]
        },
        "slant": {
          "Kern": [
            19,
            19,
            14
          ],
          "OBJ": [
            159,
            159,
            105
          ],
          "Kern named": [
            23,
            23,
            18
          ]
        },
        "stairs": {
          "Kern": [
            36,
            36,
            19
          ],
          "OBJ": [
            351,
            351,
            219
          ],
          "Kern named": [
            40,
            40,
            23
          ]
        },
        "wedge": {
          "Kern": [
            13,
            13,
            9
          ],
          "OBJ": [
            111,
            111,
            71
          ],
          "Kern named": [
            17,
            17,
            13
          ]
        }
      },
      "path": {
        "chevrons": {
          "Kern": [
            25,
            25,
            29
          ],
          "G-code": [
            65,
            65,
            65
          ],
          "Kern named": [
            29,
            29,
            33
          ]
        },
        "coil": {
          "Kern": [
            24,
            24,
            29
          ],
          "G-code": [
            56,
            56,
            56
          ],
          "Kern named": [
            28,
            28,
            33
          ]
        },
        "cross": {
          "Kern": [
            17,
            17,
            14
          ],
          "G-code": [
            30,
            30,
            30
          ],
          "Kern named": [
            21,
            21,
            18
          ]
        },
        "grid": {
          "Kern": [
            77,
            77,
            67
          ],
          "G-code": [
            124,
            124,
            124
          ],
          "Kern named": [
            81,
            81,
            71
          ]
        },
        "pulse": {
          "Kern": [
            49,
            49,
            44
          ],
          "G-code": [
            79,
            79,
            79
          ],
          "Kern named": [
            53,
            53,
            48
          ]
        },
        "ribbon": {
          "Kern": [
            35,
            36,
            42
          ],
          "G-code": [
            97,
            97,
            97
          ],
          "Kern named": [
            39,
            40,
            46
          ]
        },
        "square": {
          "Kern": [
            9,
            9,
            8
          ],
          "G-code": [
            25,
            25,
            25
          ],
          "Kern named": [
            13,
            13,
            12
          ]
        },
        "star": {
          "Kern": [
            20,
            20,
            23
          ],
          "G-code": [
            61,
            61,
            61
          ],
          "Kern named": [
            24,
            24,
            27
          ]
        },
        "terraces": {
          "Kern": [
            32,
            32,
            32
          ],
          "G-code": [
            55,
            55,
            55
          ],
          "Kern named": [
            36,
            36,
            36
          ]
        },
        "triangle": {
          "Kern": [
            10,
            10,
            10
          ],
          "G-code": [
            28,
            28,
            28
          ],
          "Kern named": [
            14,
            14,
            14
          ]
        },
        "wave": {
          "Kern": [
            40,
            41,
            37
          ],
          "G-code": [
            74,
            74,
            74
          ],
          "Kern named": [
            44,
            45,
            41
          ]
        },
        "wireframe": {
          "Kern": [
            52,
            52,
            45
          ],
          "G-code": [
            70,
            70,
            70
          ],
          "Kern named": [
            56,
            56,
            49
          ]
        }
      }
    },
    "icons": {
      "add": {
        "body": "!M0412H20M1204V20",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M4 12H20M12 4V20\"/></svg>"
      },
      "archive": {
        "body": "!M0408V20H20V08M0912H15M0204H22V08H02Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M4 8V20H20V8M9 12H15M2 4H22V8H2Z\"/></svg>"
      },
      "bookmark": {
        "body": "f!M0503H19V21L12160521Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><path d=\"M5 3H19V21L12 16 5 21Z\"/></svg>"
      },
      "check": {
        "body": "!M031209182106",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 12 9 18 21 6\"/></svg>"
      },
      "cloud": {
        "body": "!M0719C011901100610070218031811231123191819Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M7 19C1 19 1 10 6 10 7 2 18 3 18 11 23 11 23 19 18 19Z\"/></svg>"
      },
      "code": {
        "body": "!M070702120717M170722121717M14041020",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M7 7 2 12 7 17M17 7 22 12 17 17M14 4 10 20\"/></svg>"
      },
      "compass": {
        "body": "!O121210|!P0816101016081414",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M8 16 10 10 16 8 14 14Z\"/></svg>"
      },
      "cube": {
        "body": "!M12022107V17L12220317V07ZM030712122107M1212V22",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 2 21 7V17L12 22 3 17V7ZM3 7 12 12 21 7M12 12V22\"/></svg>"
      },
      "document": {
        "body": "!M0502H14L1907V22H05ZM1402V07H19M0912H15M0916H13",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M5 2H14L19 7V22H5ZM14 2V7H19M9 12H15M9 16H13\"/></svg>"
      },
      "download": {
        "body": "!M1203V15M071012151710M0316V20H21V16",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 3V15M7 10 12 15 17 10M3 16V20H21V16\"/></svg>"
      },
      "eye": {
        "body": "!M0212Q1200221212240212Z|!O121203",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M2 12Q12 0 22 12 12 24 2 12Z\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/></svg>"
      },
      "filter": {
        "body": "!M0304H21L1412V18L1021V12Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 4H21L14 12V18L10 21V12Z\"/></svg>"
      },
      "fit": {
        "body": "!M0309V03H09M1503H21V09M2115V21H15M0921H03V15",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 9V3H9M15 3H21V9M21 15V21H15M9 21H3V15\"/></svg>"
      },
      "folder": {
        "body": "!M0304H09L1207H21V19H03Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 4H9L12 7H21V19H3Z\"/></svg>"
      },
      "heart": {
        "body": "fae304a!M1221C112002140209020309021207150222032209221413201221Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"#ae304a\"><path d=\"M12 21C11 20 2 14 2 9 2 3 9 2 12 7 15 2 22 3 22 9 22 14 13 20 12 21Z\"/></svg>"
      },
      "hexagon": {
        "body": "f!M02120703H17L22121721H07Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><path d=\"M2 12 7 3H17L22 12 17 21H7Z\"/></svg>"
      },
      "home": {
        "body": "!M031112032111V21H15V14H09V21H03Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 11 12 3 21 11V21H15V14H9V21H3Z\"/></svg>"
      },
      "layers": {
        "body": "!M0208120322081213ZM021212172212M021612212216",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M2 8 12 3 22 8 12 13ZM2 12 12 17 22 12M2 16 12 21 22 16\"/></svg>"
      },
      "lightning": {
        "body": "f!M14010414H10L09232009H14Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><path d=\"M14 1 4 14H10L9 23 20 9H14Z\"/></svg>"
      },
      "lock": {
        "body": "!R0410161102|!M0710V07C070117011707V10M1215V17",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect x=\"4\" y=\"10\" width=\"16\" height=\"11\" rx=\"2\"/><path d=\"M7 10V7C7 1 17 1 17 7V10M12 15V17\"/></svg>"
      },
      "more": {
        "body": "f!O041202|f!O121202|f!O201202",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><circle cx=\"4\" cy=\"12\" r=\"2\"/><circle cx=\"12\" cy=\"12\" r=\"2\"/><circle cx=\"20\" cy=\"12\" r=\"2\"/></svg>"
      },
      "pause": {
        "body": "f!M0504H10V20H05ZM1404H19V20H14Z",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><path d=\"M5 4H10V20H5ZM14 4H19V20H14Z\"/></svg>"
      },
      "pin": {
        "body": "!M1222Q04150410C040020002010Q20151222Z|!O121003",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M12 22Q4 15 4 10C4 0 20 0 20 10Q20 15 12 22Z\"/><circle cx=\"12\" cy=\"10\" r=\"3\"/></svg>"
      },
      "play": {
        "body": "f!P060321120621",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><path d=\"M6 3 21 12 6 21Z\"/></svg>"
      },
      "search": {
        "body": "!O101007|!M15152121",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"10\" cy=\"10\" r=\"7\"/><path d=\"M15 15 21 21\"/></svg>"
      },
      "send": {
        "body": "!M0203221202210612ZM0612H15",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M2 3 22 12 2 21 6 12ZM6 12H15\"/></svg>"
      },
      "signal": {
        "body": "!M0415Q12072015M0111Q12002311|f!O121802",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><path d=\"M4 15Q12 7 20 15M1 11Q12 0 23 11\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><circle cx=\"12\" cy=\"18\" r=\"2\"/></svg>"
      },
      "stop": {
        "body": "f!R0404161603",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\"><rect x=\"4\" y=\"4\" width=\"16\" height=\"16\" rx=\"3\"/></svg>"
      },
      "sun": {
        "body": "!O121205|!M1202V04M2012H22M1220V22M0212H04M05050606M18061905M18181919M05190618",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"12\" cy=\"12\" r=\"5\"/><path d=\"M12 2V4M20 12H22M12 20V22M2 12H4M5 5 6 6M18 6 19 5M18 18 19 19M5 19 6 18\"/></svg>"
      },
      "toggle": {
        "body": "@32 20f1858d0!R0101301809|ffff!O221006",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 32 20\"><rect x=\"1\" y=\"1\" width=\"30\" height=\"18\" rx=\"9\" fill=\"#1858d0\"/><circle cx=\"22\" cy=\"10\" r=\"6\" fill=\"#fff\"/></svg>"
      },
      "trend": {
        "body": "@32 20!M0316110817142902M2202H29V09",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 32 20\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 16 11 8 17 14 29 2M22 2H29V9\"/></svg>"
      },
      "volume": {
        "body": "!M0309H07L1304V20L0715H03ZM1709Q20121715M2006Q24122018",
        "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#000\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M3 9H7L13 4V20L7 15H3ZM17 9Q20 12 17 15M20 6Q24 12 20 18\"/></svg>"
      }
    },
    "integerQueries": {
      "all": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Return all rows.",
        "scores": {
          "Kern": [
            2,
            2,
            2,
            31,
            31,
            33
          ],
          "Kern named": [
            6,
            5,
            6,
            35,
            34,
            37
          ],
          "SQLite": [
            8,
            8,
            8,
            37,
            37,
            39
          ]
        },
        "source": {
          "Kern": "t *",
          "Kern named": "query q{t *}",
          "SQLite": "select * from t order by rowid"
        }
      },
      "size": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Count all rows.",
        "scores": {
          "Kern": [
            3,
            3,
            3,
            32,
            32,
            34
          ],
          "Kern named": [
            6,
            6,
            7,
            35,
            35,
            38
          ],
          "SQLite": [
            5,
            5,
            6,
            34,
            34,
            37
          ]
        },
        "source": {
          "Kern": "t count()",
          "Kern named": "query q{t count()}",
          "SQLite": "select count(*) from t"
        }
      },
      "sort": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Sort by quantity descending then department ascending.",
        "scores": {
          "Kern": [
            6,
            6,
            8,
            39,
            39,
            43
          ],
          "Kern named": [
            10,
            10,
            12,
            43,
            43,
            47
          ],
          "SQLite": [
            12,
            12,
            15,
            45,
            45,
            50
          ]
        },
        "source": {
          "Kern": "t * -qty +dept",
          "Kern named": "query q{t * -qty +dept}",
          "SQLite": "select * from t order by qty desc,dept,rowid"
        }
      },
      "range": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Return id and qty for quantities from -2 through 3, highest quantity first.",
        "scores": {
          "Kern": [
            14,
            14,
            18,
            56,
            56,
            62
          ],
          "Kern named": [
            18,
            18,
            22,
            60,
            60,
            66
          ],
          "SQLite": [
            20,
            20,
            23,
            62,
            62,
            67
          ]
        },
        "source": {
          "Kern": "t ?qty>=-2 ?qty<4 id qty -qty",
          "Kern named": "query q{t ?qty>=-2 ?qty<4 id qty -qty}",
          "SQLite": "select id,qty from t where qty between -2 and 3 order by qty desc,rowid"
        }
      },
      "exclude": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Return qty and dept outside department -1 where id is at most 10.",
        "scores": {
          "Kern": [
            11,
            11,
            16,
            52,
            52,
            60
          ],
          "Kern named": [
            15,
            15,
            20,
            56,
            56,
            64
          ],
          "SQLite": [
            18,
            18,
            23,
            59,
            59,
            67
          ]
        },
        "source": {
          "Kern": "t ?dept!=-1 ?id<=10 qty dept",
          "Kern named": "query q{t ?dept!=-1 ?id<=10 qty dept}",
          "SQLite": "select qty,dept from t where dept!=-1 and id<=10 order by rowid"
        }
      },
      "match": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Return department 2 rows with id above 3.",
        "scores": {
          "Kern": [
            10,
            10,
            11,
            46,
            46,
            47
          ],
          "Kern named": [
            14,
            13,
            15,
            50,
            49,
            51
          ],
          "SQLite": [
            16,
            16,
            17,
            52,
            52,
            53
          ]
        },
        "source": {
          "Kern": "t ?id>3 ?dept=2 *",
          "Kern named": "query q{t ?id>3 ?dept=2 *}",
          "SQLite": "select * from t where id>3 and dept=2 order by rowid"
        }
      },
      "counts": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Count rows and present quantities where id is negative.",
        "scores": {
          "Kern": [
            11,
            11,
            12,
            46,
            46,
            49
          ],
          "Kern named": [
            14,
            14,
            15,
            49,
            49,
            52
          ],
          "SQLite": [
            14,
            14,
            15,
            49,
            49,
            52
          ]
        },
        "source": {
          "Kern": "t ?id<0 count() count(qty)",
          "Kern named": "query q{t ?id<0 count() count(qty)}",
          "SQLite": "select count(*),count(qty) from t where id<0"
        }
      },
      "summary": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Return the sum, minimum, maximum and count of quantities, then row count.",
        "scores": {
          "Kern": [
            19,
            19,
            23,
            60,
            60,
            66
          ],
          "Kern named": [
            22,
            22,
            27,
            63,
            63,
            70
          ],
          "SQLite": [
            21,
            21,
            26,
            62,
            62,
            69
          ]
        },
        "source": {
          "Kern": "t sum(qty) min(qty) max(qty) count(qty) count()",
          "Kern named": "query q{t sum(qty) min(qty) max(qty) count(qty) count()}",
          "SQLite": "select sum(qty),min(qty),max(qty),count(qty),count(*) from t"
        }
      },
      "departments": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Return each department, total quantity and row count, highest total first.",
        "scores": {
          "Kern": [
            11,
            11,
            15,
            50,
            50,
            56
          ],
          "Kern named": [
            15,
            15,
            19,
            54,
            54,
            60
          ],
          "SQLite": [
            22,
            22,
            28,
            61,
            61,
            69
          ]
        },
        "source": {
          "Kern": "t dept sum(qty) count() -sum_qty",
          "Kern named": "query q{t dept sum(qty) count() -sum_qty}",
          "SQLite": "select dept,sum(qty),count(*) from t group by dept order by 2 desc,min(rowid)"
        }
      },
      "groups": {
        "brief": "Table t has integer columns id, dept, qty. Return values in source order unless sorted. Break ties by first occurrence. Group by department and quantity. Return minimum id, dept, qty, maximum id and row count. Order by count descending, dept ascending then qty descending.",
        "scores": {
          "Kern": [
            17,
            17,
            23,
            73,
            73,
            85
          ],
          "Kern named": [
            21,
            21,
            27,
            77,
            77,
            89
          ],
          "SQLite": [
            29,
            29,
            36,
            85,
            85,
            98
          ]
        },
        "source": {
          "Kern": "t min(id) dept qty max(id) count() -count +dept -qty",
          "Kern named": "query q{t min(id) dept qty max(id) count() -count +dept -qty}",
          "SQLite": "select min(id),dept,qty,max(id),count(*) from t group by dept,qty order by 5 desc,2,3 desc"
        }
      }
    },
    "storage": {
      "single": {
        "rows": 1,
        "columns": 1,
        "scores": {
          "Kern text": [
            4,
            7214
          ],
          "KTB1": [
            14,
            8306
          ],
          "KTB1 zstd": [
            23,
            11009
          ],
          "Parquet": [
            288,
            36711
          ],
          "Feather": [
            466,
            17135
          ],
          "ORC": [
            197,
            22542
          ],
          "Avro": [
            147,
            14949
          ],
          "Pickle": [
            26,
            4364
          ],
          "Parquet zstd": [
            306,
            36846
          ],
          "Feather zstd": [
            514,
            18753
          ],
          "ORC zstd": [
            216,
            23269
          ],
          "Avro deflate": [
            152,
            17333
          ]
        },
        "paired": [
          7169.5,
          4393.5
        ]
      },
      "prices": {
        "rows": 3,
        "columns": 2,
        "scores": {
          "Kern text": [
            35,
            14944
          ],
          "KTB1": [
            42,
            12300
          ],
          "KTB1 zstd": [
            51,
            15727
          ],
          "Parquet": [
            498,
            58679
          ],
          "Feather": [
            690,
            23503
          ],
          "ORC": [
            347,
            33968
          ],
          "Avro": [
            205,
            20561
          ],
          "Pickle": [
            67,
            5738
          ],
          "Parquet zstd": [
            530,
            57068
          ],
          "Feather zstd": [
            770,
            27923
          ],
          "ORC zstd": [
            377,
            30296
          ],
          "Avro deflate": [
            210,
            26159
          ]
        },
        "paired": [
          16734.5,
          7493.0
        ]
      },
      "indices": {
        "rows": 100,
        "columns": 1,
        "scores": {
          "Kern text": [
            295,
            95710
          ],
          "KTB1": [
            20,
            10493
          ],
          "KTB1 zstd": [
            29,
            13495
          ],
          "Parquet": [
            1190,
            54147
          ],
          "Feather": [
            1274,
            34223
          ],
          "ORC": [
            208,
            36968
          ],
          "Avro": [
            288,
            68630
          ],
          "Pickle": [
            427,
            18178
          ],
          "Parquet zstd": [
            546,
            56612
          ],
          "Feather zstd": [
            658,
            35008
          ],
          "ORC zstd": [
            227,
            39735
          ],
          "Avro deflate": [
            296,
            68243
          ]
        },
        "paired": [
          142053.5,
          6529.0
        ]
      },
      "wide": {
        "rows": 4,
        "columns": 32,
        "scores": {
          "Kern text": [
            743,
            109349
          ],
          "KTB1": [
            480,
            52044
          ],
          "KTB1 zstd": [
            195,
            63199
          ],
          "Parquet": [
            8064,
            331112
          ],
          "Feather": [
            6458,
            95303
          ],
          "ORC": [
            3404,
            172701
          ],
          "Avro": [
            1578,
            69953
          ],
          "Pickle": [
            694,
            18928
          ],
          "Parquet zstd": [
            8288,
            393230
          ],
          "Feather zstd": [
            6738,
            134227
          ],
          "ORC zstd": [
            1969,
            217273
          ],
          "Avro deflate": [
            1586,
            64626
          ]
        },
        "paired": [
          222771.0,
          45506.0
        ]
      },
      "dense": {
        "rows": 64,
        "columns": 8,
        "scores": {
          "Kern text": [
            1714,
            386289
          ],
          "KTB1": [
            546,
            34640
          ],
          "KTB1 zstd": [
            189,
            38893
          ],
          "Parquet": [
            6204,
            158618
          ],
          "Feather": [
            5562,
            83590
          ],
          "ORC": [
            1327,
            101634
          ],
          "Avro": [
            877,
            146518
          ],
          "Pickle": [
            2033,
            46307
          ],
          "Parquet zstd": [
            3648,
            196695
          ],
          "Feather zstd": [
            3058,
            107474
          ],
          "ORC zstd": [
            1154,
            120496
          ],
          "Avro deflate": [
            617,
            154508
          ]
        },
        "paired": [
          775544.0,
          26773.5
        ]
      },
      "missing": {
        "rows": 24,
        "columns": 3,
        "scores": {
          "Kern text": [
            201,
            60304
          ],
          "KTB1": [
            45,
            18570
          ],
          "KTB1 zstd": [
            54,
            26058
          ],
          "Parquet": [
            1084,
            66091
          ],
          "Feather": [
            1370,
            30555
          ],
          "ORC": [
            427,
            42533
          ],
          "Avro": [
            339,
            51159
          ],
          "Pickle": [
            225,
            11647
          ],
          "Parquet zstd": [
            920,
            81722
          ],
          "Feather zstd": [
            1058,
            39445
          ],
          "ORC zstd": [
            446,
            51356
          ],
          "Avro deflate": [
            327,
            54004
          ]
        },
        "paired": [
          82877.5,
          14892.0
        ]
      },
      "limits": {
        "rows": 5,
        "columns": 2,
        "scores": {
          "Kern text": [
            105,
            20407
          ],
          "KTB1": [
            85,
            17163
          ],
          "KTB1 zstd": [
            79,
            21731
          ],
          "Parquet": [
            568,
            62725
          ],
          "Feather": [
            738,
            28693
          ],
          "ORC": [
            476,
            30516
          ],
          "Avro": [
            248,
            26390
          ],
          "Pickle": [
            124,
            6410
          ],
          "Parquet zstd": [
            583,
            62644
          ],
          "Feather zstd": [
            802,
            29745
          ],
          "ORC zstd": [
            499,
            44142
          ],
          "Avro deflate": [
            231,
            27826
          ]
        },
        "paired": [
          26827.0,
          12134.5
        ]
      },
      "unicode": {
        "rows": 4,
        "columns": 2,
        "scores": {
          "Kern text": [
            87,
            17226
          ],
          "KTB1": [
            84,
            14366
          ],
          "KTB1 zstd": [
            93,
            15098
          ],
          "Parquet": [
            490,
            55867
          ],
          "Feather": [
            730,
            20798
          ],
          "ORC": [
            423,
            33492
          ],
          "Avro": [
            249,
            22865
          ],
          "Pickle": [
            119,
            7772
          ],
          "Parquet zstd": [
            526,
            56394
          ],
          "Feather zstd": [
            818,
            29357
          ],
          "ORC zstd": [
            455,
            37834
          ],
          "Avro deflate": [
            258,
            25571
          ]
        },
        "paired": [
          18453.0,
          7492.0
        ]
      },
      "quoting": {
        "rows": 6,
        "columns": 2,
        "scores": {
          "Kern text": [
            81,
            19946
          ],
          "KTB1": [
            68,
            15311
          ],
          "KTB1 zstd": [
            77,
            16296
          ],
          "Parquet": [
            573,
            59034
          ],
          "Feather": [
            738,
            24879
          ],
          "ORC": [
            391,
            36118
          ],
          "Avro": [
            234,
            25426
          ],
          "Pickle": [
            112,
            6756
          ],
          "Parquet zstd": [
            586,
            65542
          ],
          "Feather zstd": [
            794,
            30262
          ],
          "ORC zstd": [
            422,
            35709
          ],
          "Avro deflate": [
            237,
            29877
          ]
        },
        "paired": [
          27357.5,
          8946.5
        ]
      },
      "text": {
        "rows": 10,
        "columns": 1,
        "scores": {
          "Kern text": [
            54,
            16352
          ],
          "KTB1": [
            50,
            13826
          ],
          "KTB1 zstd": [
            59,
            14391
          ],
          "Parquet": [
            297,
            38263
          ],
          "Feather": [
            530,
            20539
          ],
          "ORC": [
            240,
            24251
          ],
          "Avro": [
            185,
            24495
          ],
          "Pickle": [
            100,
            6000
          ],
          "Parquet zstd": [
            316,
            43556
          ],
          "Feather zstd": [
            586,
            22950
          ],
          "ORC zstd": [
            263,
            28175
          ],
          "Avro deflate": [
            190,
            26819
          ]
        },
        "paired": [
          18810.5,
          6961.5
        ]
      },
      "grouped": {
        "rows": 32,
        "columns": 3,
        "scores": {
          "Kern text": [
            238,
            70415
          ],
          "KTB1": [
            122,
            22088
          ],
          "KTB1 zstd": [
            83,
            27520
          ],
          "Parquet": [
            792,
            77903
          ],
          "Feather": [
            1578,
            37565
          ],
          "ORC": [
            758,
            47243
          ],
          "Avro": [
            584,
            58159
          ],
          "Pickle": [
            322,
            15146
          ],
          "Parquet zstd": [
            764,
            83295
          ],
          "Feather zstd": [
            1130,
            45491
          ],
          "ORC zstd": [
            564,
            58406
          ],
          "Avro deflate": [
            319,
            61596
          ]
        },
        "paired": [
          92727.0,
          16279.5
        ]
      },
      "alternating": {
        "rows": 32,
        "columns": 3,
        "scores": {
          "Kern text": [
            352,
            73179
          ],
          "KTB1": [
            147,
            19457
          ],
          "KTB1 zstd": [
            108,
            27726
          ],
          "Parquet": [
            793,
            79303
          ],
          "Feather": [
            1578,
            37835
          ],
          "ORC": [
            758,
            51662
          ],
          "Avro": [
            584,
            56271
          ],
          "Pickle": [
            322,
            15564
          ],
          "Parquet zstd": [
            765,
            89953
          ],
          "Feather zstd": [
            1130,
            46803
          ],
          "ORC zstd": [
            565,
            61713
          ],
          "Avro deflate": [
            320,
            62209
          ]
        },
        "paired": [
          91513.0,
          14761.0
        ]
      },
      "limits64": {
        "rows": 3,
        "columns": 3,
        "scores": {
          "Kern text": [
            78,
            21434
          ],
          "KTB1": [
            59,
            20886
          ],
          "KTB1 zstd": [
            62,
            23104
          ],
          "Parquet": [
            597,
            75103
          ],
          "Feather": [
            866,
            28264
          ],
          "ORC": [
            504,
            39002
          ],
          "Avro": [
            262,
            24219
          ],
          "Pickle": [
            84,
            6652
          ],
          "Parquet zstd": [
            646,
            75521
          ],
          "Feather zstd": [
            978,
            33266
          ],
          "ORC zstd": [
            504,
            48471
          ],
          "Avro deflate": [
            255,
            32124
          ]
        },
        "paired": [
          20941.5,
          11903.5
        ]
      },
      "empty": {
        "rows": 0,
        "columns": 2,
        "scores": {
          "Kern text": [
            7,
            4479
          ],
          "KTB1": [
            20,
            6564
          ],
          "KTB1 zstd": [
            29,
            9003
          ],
          "Parquet": [
            211,
            32071
          ],
          "Feather": [
            398,
            13704
          ],
          "ORC": [
            115,
            12325
          ],
          "Avro": [
            163,
            13964
          ],
          "Pickle": [
            29,
            3219
          ],
          "Parquet zstd": [
            229,
            32662
          ],
          "Feather zstd": [
            398,
            14197
          ],
          "ORC zstd": [
            107,
            10741
          ],
          "Avro deflate": [
            166,
            12845
          ]
        },
        "paired": [
          3536.0,
          3227.5
        ]
      },
      "series": {
        "rows": 4096,
        "columns": 4,
        "scores": {
          "Kern text": [
            95018,
            10351825
          ],
          "KTB1": [
            7846,
            1268735
          ],
          "KTB1 zstd": [
            181,
            1276641
          ],
          "Parquet": [
            43657,
            1780460
          ],
          "Feather": [
            133898,
            1571856
          ],
          "ORC": [
            29091,
            1700935
          ],
          "Avro": [
            62657,
            5434391
          ],
          "Pickle": [
            61026,
            1411892
          ],
          "Parquet zstd": [
            12635,
            1801402
          ],
          "Feather zstd": [
            20154,
            1734028
          ],
          "ORC zstd": [
            1049,
            1692798
          ],
          "Avro deflate": [
            16810,
            5555680
          ]
        },
        "paired": [
          19891818.5,
          1309887.5
        ]
      },
      "random64": {
        "rows": 4096,
        "columns": 4,
        "scores": {
          "Kern text": [
            334062,
            14598454
          ],
          "KTB1": [
            131095,
            370148
          ],
          "KTB1 zstd": [
            131110,
            436210
          ],
          "Parquet": [
            156617,
            1895978
          ],
          "Feather": [
            131962,
            1770268
          ],
          "ORC": [
            131807,
            1794886
          ],
          "Avro": [
            155977,
            5926257
          ],
          "Pickle": [
            176118,
            1873430
          ],
          "Parquet zstd": [
            156697,
            1876455
          ],
          "Feather zstd": [
            132082,
            1815248
          ],
          "ORC zstd": [
            131753,
            1856352
          ],
          "Avro deflate": [
            142204,
            6386954
          ]
        },
        "paired": [
          24413654.5,
          421920.0
        ]
      },
      "labels": {
        "rows": 4096,
        "columns": 3,
        "scores": {
          "Kern text": [
            89492,
            7525953
          ],
          "KTB1": [
            55622,
            2434990
          ],
          "KTB1 zstd": [
            2996,
            2403518
          ],
          "Parquet": [
            69434,
            1954436
          ],
          "Feather": [
            141466,
            1692039
          ],
          "ORC": [
            91981,
            1808829
          ],
          "Avro": [
            107248,
            5648408
          ],
          "Pickle": [
            110014,
            1579240
          ],
          "Parquet zstd": [
            10342,
            1987128
          ],
          "Feather zstd": [
            31514,
            1762426
          ],
          "ORC zstd": [
            3391,
            1895736
          ],
          "Avro deflate": [
            17786,
            5765698
          ]
        },
        "paired": [
          12237733.5,
          2815463.0
        ]
      },
      "desktop": {
        "rows": 30,
        "columns": 7,
        "scores": {
          "Kern text": [
            6946,
            148652
          ],
          "KTB1": [
            3528,
            70313
          ],
          "KTB1 zstd": [
            2088,
            83347
          ],
          "Parquet": [
            5967,
            130793
          ],
          "Feather": [
            10730,
            56437
          ],
          "ORC": [
            10915,
            85858
          ],
          "Avro": [
            9055,
            93839
          ],
          "Pickle": [
            9104,
            29745
          ],
          "Parquet zstd": [
            4529,
            156636
          ],
          "Feather zstd": [
            3954,
            82296
          ],
          "ORC zstd": [
            3872,
            112580
          ],
          "Avro deflate": [
            2618,
            109880
          ]
        },
        "paired": [
          289676.5,
          75587.5
        ]
      },
      "tokens": {
        "rows": 246,
        "columns": 8,
        "scores": {
          "Kern text": [
            22522,
            1257233
          ],
          "KTB1": [
            18723,
            438684
          ],
          "KTB1 zstd": [
            11316,
            455663
          ],
          "Parquet": [
            24743,
            359922
          ],
          "Feather": [
            33098,
            219992
          ],
          "ORC": [
            22623,
            272452
          ],
          "Avro": [
            22749,
            551584
          ],
          "Pickle": [
            25563,
            181338
          ],
          "Parquet zstd": [
            13019,
            367157
          ],
          "Feather zstd": [
            13666,
            269816
          ],
          "ORC zstd": [
            10958,
            321269
          ],
          "Avro deflate": [
            12992,
            657228
          ]
        },
        "paired": [
          2947057.5,
          531238.0
        ]
      }
    },
    "storedQueries": [
      {
        "case": "series",
        "query": "data ?site=north sum(temp)",
        "scores": {
          "previous": [
            21841649.5,
            799868
          ],
          "full": [
            2642468.0,
            782288
          ],
          "projected": [
            2081911.0,
            72506
          ]
        }
      },
      {
        "case": "series",
        "query": "data *",
        "scores": {
          "previous": [
            43805055.0,
            1030597
          ],
          "full": [
            4055464.5,
            1013131
          ],
          "projected": [
            3919909.0,
            784939
          ]
        }
      },
      {
        "case": "random64",
        "query": "data min(b) max(b)",
        "scores": {
          "previous": [
            26528344.5,
            1109308
          ],
          "full": [
            2367488.0,
            1108348
          ],
          "projected": [
            1924540.5,
            183437
          ]
        }
      },
      {
        "case": "labels",
        "query": "data region count() -count",
        "scores": {
          "previous": [
            14626310.0,
            804052
          ],
          "full": [
            4691247.0,
            804180
          ],
          "projected": [
            4235596.5,
            637784
          ]
        }
      },
      {
        "case": "desktop",
        "query": "data program sum(bytes) -sum_bytes",
        "scores": {
          "previous": [
            361262.0,
            19420
          ],
          "full": [
            120340.5,
            19084
          ],
          "projected": [
            123067.5,
            12609
          ]
        }
      },
      {
        "case": "tokens",
        "query": "data ?format=Kern kind sum(o200k_base)",
        "scores": {
          "previous": [
            3161069.5,
            100721
          ],
          "full": [
            691102.0,
            100817
          ],
          "projected": [
            681943.5,
            60478
          ]
        }
      },
      {
        "case": "full",
        "query": "data ?id>=64000 max(a)",
        "scores": {
          "previous": [
            369691485.0,
            17651275
          ],
          "full": [
            19682047.0,
            17497587
          ],
          "projected": [
            13439989.5,
            5470295
          ]
        }
      },
      {
        "case": "full",
        "query": "data count()",
        "scores": {
          "previous": [
            382418861.5,
            17651275
          ],
          "full": [
            8879108.5,
            17497587
          ],
          "projected": [
            275707.0,
            3827
          ]
        }
      }
    ],
    "recovery": [
      {
        "id": "ids",
        "bytes": 17,
        "counts": {
          "ok": 101,
          "corrected": 136,
          "refused": 9180
        },
        "times": [
          [
            17748,
            24518,
            26659.5
          ],
          [
            22843,
            30236,
            30110
          ]
        ]
      },
      {
        "id": "sales",
        "bytes": 46,
        "counts": {
          "ok": 101,
          "corrected": 368,
          "refused": 67528
        },
        "times": [
          [
            36172,
            49006,
            52562.0
          ],
          [
            40338,
            56622,
            58617
          ]
        ]
      },
      {
        "id": "tags",
        "bytes": 33,
        "counts": {
          "ok": 101,
          "corrected": 264,
          "refused": 34716
        },
        "times": [
          [
            40226,
            53527,
            53082.5
          ],
          [
            46432,
            58382,
            67224
          ]
        ]
      },
      {
        "id": "page",
        "bytes": 4096,
        "counts": {
          "ok": 101,
          "corrected": 32768
        },
        "times": [
          [
            18469,
            31053,
            40051.0
          ],
          [
            20209,
            34753,
            46406
          ]
        ]
      }
    ]
  },
  "cli": {
    "sum": {
      "Kern": {
        "wall": 26.657038,
        "cpu": 26.347,
        "rss": 11040
      },
      "Blood": {
        "wall": 24.355785,
        "cpu": 24.036,
        "rss": 3312
      },
      "C": {
        "wall": 87.867974,
        "cpu": 87.389,
        "rss": 2324
      }
    },
    "first": {
      "Kern": {
        "wall": 22.853394,
        "cpu": 22.016,
        "rss": 14880
      },
      "Blood": {
        "wall": 24.168443,
        "cpu": 23.685,
        "rss": 3320
      },
      "C": {
        "wall": 68.826603,
        "cpu": 68.172,
        "rss": 2308
      }
    },
    "count": {
      "Kern": {
        "wall": 18.820311,
        "cpu": 18.618,
        "rss": 11280
      },
      "Blood": {
        "wall": 23.515442,
        "cpu": 23.242,
        "rss": 3372
      },
      "C": {
        "wall": 84.572968,
        "cpu": 83.285,
        "rss": 2528
      }
    },
    "regex": {
      "Kern": {
        "wall": 22.498722,
        "cpu": 21.966,
        "rss": 13440
      },
      "Blood": {
        "wall": 121.585184,
        "cpu": 121.243,
        "rss": 3172
      },
      "C": {
        "wall": 63.175474,
        "cpu": 62.645,
        "rss": 2308
      }
    },
    "status404": {
      "Kern": {
        "wall": 22.151394,
        "cpu": 21.292,
        "rss": 13200
      },
      "Blood": {
        "wall": 15.93042,
        "cpu": 15.601,
        "rss": 3088
      },
      "C": {
        "wall": 88.056148,
        "cpu": 87.613,
        "rss": 2292
      }
    },
    "name": {
      "Kern": {
        "wall": 16.487653,
        "cpu": 15.783,
        "rss": 24240
      },
      "Blood": {
        "wall": 21.596773,
        "cpu": 20.026,
        "rss": 3668
      },
      "C": {
        "wall": 284.712598,
        "cpu": 283.913,
        "rss": 3088
      }
    },
    "sorted": {
      "Kern": {
        "wall": 16.703037,
        "cpu": 16.007,
        "rss": 24240
      },
      "Blood": {
        "wall": 21.9494,
        "cpu": 19.117,
        "rss": 3544
      },
      "C": {
        "wall": 282.238162,
        "cpu": 280.269,
        "rss": 3148
      }
    },
    "project": {
      "Kern": {
        "wall": 32.930377,
        "cpu": 31.483,
        "rss": 26880
      },
      "Blood": {
        "wall": 33.279124,
        "cpu": 31.687,
        "rss": 3756
      },
      "C": {
        "wall": 473.596115,
        "cpu": 471.878,
        "rss": 3268
      }
    },
    "compact": {
      "Kern": {
        "wall": 65.447859,
        "cpu": 62.631,
        "rss": 40080
      },
      "Blood": {
        "wall": 39.434163,
        "cpu": 36.862,
        "rss": 3700
      },
      "C": {
        "wall": 471.089124,
        "cpu": 469.476,
        "rss": 3268
      }
    },
    "entries": {
      "Kern": {
        "wall": 0.877594,
        "cpu": 0.668,
        "rss": 764
      },
      "Blood": {
        "wall": 3.256114,
        "cpu": 3.155,
        "rss": 7264
      },
      "C": {
        "wall": 9.297594,
        "cpu": 9.108,
        "rss": 8144
      }
    },
    "apparent": {
      "Kern": {
        "wall": 4.795277,
        "cpu": 4.644,
        "rss": 764
      },
      "Blood": {
        "wall": 2.545053,
        "cpu": 18.902,
        "rss": 3892
      },
      "C": {
        "wall": 5.000942,
        "cpu": 4.91,
        "rss": 1536
      },
      "Go": {
        "wall": 8.179992,
        "cpu": 32.916,
        "rss": 22080
      },
      "dust": {
        "wall": 15.947268,
        "cpu": 28.596,
        "rss": 4072
      },
      "diskus": {
        "wall": 6.140727,
        "cpu": 108.818,
        "rss": 4292
      },
      "dua": {
        "wall": 3.852772,
        "cpu": 38.261,
        "rss": 5464
      }
    },
    "default": {
      "Kern": {
        "wall": 54.89942,
        "cpu": 730.54,
        "rss": 756
      },
      "Blood": {
        "wall": 72.4866,
        "cpu": 1297.334,
        "rss": 15212
      },
      "Rust": {
        "wall": 62.598021,
        "cpu": 1496.845,
        "rss": 36992
      }
    },
    "unrestricted": {
      "Kern": {
        "wall": 55.286142,
        "cpu": 699.893,
        "rss": 760
      },
      "Blood": {
        "wall": 74.357589,
        "cpu": 1307.964,
        "rss": 14668
      },
      "Rust": {
        "wall": 65.666179,
        "cpu": 1560.48,
        "rss": 34152
      }
    },
    "suffix": {
      "Kern": {
        "wall": 57.994432,
        "cpu": 716.078,
        "rss": 764
      },
      "Blood": {
        "wall": 74.940192,
        "cpu": 1473.925,
        "rss": 12988
      },
      "Rust": {
        "wall": 63.900143,
        "cpu": 1595.815,
        "rss": 27432
      }
    },
    "empty": {
      "Kern": {
        "wall": 409.4816,
        "cpu": 407.205,
        "rss": 552
      },
      "Blood": {
        "wall": 74.583595,
        "cpu": 1408.598,
        "rss": 12276
      },
      "Rust": {
        "wall": 64.603824,
        "cpu": 1593.49,
        "rss": 25300
      }
    },
    "compressed": {
      "Kern": {
        "wall": 11.853143,
        "cpu": 14.076,
        "rss": 3380
      },
      "Blood": {
        "wall": 13.907254,
        "cpu": 13.623,
        "rss": 5312
      },
      "Rust": {
        "wall": 8.625797,
        "cpu": 61.516,
        "rss": 6716
      }
    }
  },
  "blood": {
    "literal": {
      "SlopLang": {
        "wall": 37.016053,
        "cpu": 39.575,
        "rss": 836
      },
      "Blood": {
        "wall": 40.275456,
        "cpu": 39.676,
        "rss": 9052
      }
    },
    "matching": {
      "SlopLang": {
        "wall": 12.760338,
        "cpu": 21.028,
        "rss": 832
      },
      "Blood": {
        "wall": 26.470451,
        "cpu": 26.939,
        "rss": 6956
      }
    },
    "lines": {
      "SlopLang": {
        "wall": 22.917074,
        "cpu": 34.346,
        "rss": 1044
      },
      "Blood": {
        "wall": 34.577751,
        "cpu": 34.985,
        "rss": 8944
      }
    },
    "alternatives": {
      "SlopLang": {
        "wall": 28.233459,
        "cpu": 41.458,
        "rss": 836
      },
      "Blood": {
        "wall": 41.511333,
        "cpu": 41.444,
        "rss": 8724
      }
    },
    "files": {
      "SlopLang": {
        "wall": 4.449346,
        "cpu": 6.156,
        "rss": 756
      },
      "Blood": {
        "wall": 4.494575,
        "cpu": 7.507,
        "rss": 4992
      }
    },
    "paths": {
      "SlopLang": {
        "wall": 264.650982,
        "cpu": 451.792,
        "rss": 552
      },
      "Blood": {
        "wall": 237.468374,
        "cpu": 458.653,
        "rss": 4836
      }
    },
    "jpg": {
      "SlopLang": {
        "wall": 213.566752,
        "cpu": 418.939,
        "rss": 544
      },
      "Blood": {
        "wall": 219.908742,
        "cpu": 434.161,
        "rss": 4844
      }
    },
    "links": {
      "SlopLang": {
        "wall": 221.46446,
        "cpu": 426.113,
        "rss": 760
      },
      "Blood": {
        "wall": 225.641199,
        "cpu": 444.464,
        "rss": 4656
      }
    },
    "default": {
      "SlopLang": {
        "wall": 275.180262,
        "cpu": 483.533,
        "rss": 752
      },
      "Blood": {
        "wall": 256.998176,
        "cpu": 473.045,
        "rss": 4580
      }
    },
    "unrestricted": {
      "SlopLang": {
        "wall": 273.728854,
        "cpu": 451.235,
        "rss": 548
      },
      "Blood": {
        "wall": 249.455246,
        "cpu": 459.578,
        "rss": 4600
      }
    },
    "suffix": {
      "SlopLang": {
        "wall": 276.477771,
        "cpu": 497.475,
        "rss": 520
      },
      "Blood": {
        "wall": 235.118754,
        "cpu": 463.994,
        "rss": 4796
      }
    },
    "empty": {
      "SlopLang": {
        "wall": 347.848276,
        "cpu": 639.799,
        "rss": 752
      },
      "Blood": {
        "wall": 344.160484,
        "cpu": 666.73,
        "rss": 4664
      },
      "Previous": {
        "wall": 705.477217,
        "cpu": 701.63,
        "rss": 540
      }
    },
    "apparent": {
      "SlopLang": {
        "wall": 7.763556,
        "cpu": 7.668,
        "rss": 752
      },
      "Blood": {
        "wall": 5.888445,
        "cpu": 10.619,
        "rss": 3568
      }
    },
    "compressed": {
      "SlopLang": {
        "wall": 15.350109,
        "cpu": 17.825,
        "rss": 3376
      },
      "Blood": {
        "wall": 19.868185,
        "cpu": 19.464,
        "rss": 5636
      }
    },
    "sum": {
      "SlopLang": {
        "wall": 23.113502,
        "cpu": 22.796,
        "rss": 554.0
      },
      "Blood": {
        "wall": 41.353451500000006,
        "cpu": 40.763999999999996,
        "rss": 3370.0
      }
    },
    "first": {
      "SlopLang": {
        "wall": 18.544544000000002,
        "cpu": 16.5095,
        "rss": 756.0
      },
      "Blood": {
        "wall": 35.556481,
        "cpu": 33.819500000000005,
        "rss": 3392.0
      }
    },
    "count": {
      "SlopLang": {
        "wall": 18.8707875,
        "cpu": 18.528,
        "rss": 556.0
      },
      "Blood": {
        "wall": 42.4465285,
        "cpu": 42.1305,
        "rss": 3554.0
      }
    },
    "regex": {
      "SlopLang": {
        "wall": 23.986193,
        "cpu": 22.134,
        "rss": 762.0
      },
      "Blood": {
        "wall": 179.171544,
        "cpu": 175.725,
        "rss": 3508.0
      }
    },
    "status404": {
      "SlopLang": {
        "wall": 23.3524315,
        "cpu": 21.399,
        "rss": 656.0
      },
      "Blood": {
        "wall": 31.729428,
        "cpu": 30.6145,
        "rss": 3384.0
      }
    },
    "name": {
      "SlopLang": {
        "wall": 18.730136,
        "cpu": 15.859,
        "rss": 556.0
      },
      "Blood": {
        "wall": 35.0832305,
        "cpu": 33.431,
        "rss": 3956.0
      }
    },
    "sorted": {
      "SlopLang": {
        "wall": 19.0146255,
        "cpu": 16.2005,
        "rss": 552.0
      },
      "Blood": {
        "wall": 35.0871025,
        "cpu": 33.3425,
        "rss": 3950.0
      }
    },
    "project": {
      "SlopLang": {
        "wall": 35.7844805,
        "cpu": 32.313500000000005,
        "rss": 552.0
      },
      "Blood": {
        "wall": 54.694044500000004,
        "cpu": 51.572500000000005,
        "rss": 4006.0
      }
    },
    "compact": {
      "SlopLang": {
        "wall": 58.277578500000004,
        "cpu": 51.1785,
        "rss": 552.0
      },
      "Blood": {
        "wall": 69.62167199999999,
        "cpu": 61.6755,
        "rss": 3910.0
      }
    },
    "entries": {
      "SlopLang": {
        "wall": 0.601135,
        "cpu": 0.475,
        "rss": 550.0
      },
      "Blood": {
        "wall": 3.9453484999999997,
        "cpu": 3.715,
        "rss": 7444.0
      }
    }
  },
  "bloodFollowups": {
    "listing-paths": {
      "SlopLang": {
        "wall": 213.089408,
        "cpu": 410.14250000000004,
        "rss": 752.0
      },
      "Blood": {
        "wall": 230.46886899999998,
        "cpu": 442.957,
        "rss": 4866.0
      },
      "Previous": {
        "wall": 229.866872,
        "cpu": 423.9475,
        "rss": 552.0
      }
    },
    "listing-jpg": {
      "SlopLang": {
        "wall": 215.1329735,
        "cpu": 416.866,
        "rss": 552.0
      },
      "Blood": {
        "wall": 218.1930705,
        "cpu": 427.51649999999995,
        "rss": 4796.0
      },
      "Previous": {
        "wall": 217.09925850000002,
        "cpu": 419.52599999999995,
        "rss": 752.0
      }
    },
    "listing-links": {
      "SlopLang": {
        "wall": 204.754012,
        "cpu": 402.238,
        "rss": 756.0
      },
      "Blood": {
        "wall": 217.63387,
        "cpu": 428.29449999999997,
        "rss": 4598.0
      },
      "Previous": {
        "wall": 203.408276,
        "cpu": 400.236,
        "rss": 540.0
      }
    },
    "listing-default": {
      "SlopLang": {
        "wall": 213.93260850000001,
        "cpu": 416.514,
        "rss": 756.0
      },
      "Blood": {
        "wall": 241.590486,
        "cpu": 449.70050000000003,
        "rss": 4842.0
      },
      "Previous": {
        "wall": 234.9695165,
        "cpu": 433.4735,
        "rss": 654.0
      }
    },
    "listing-unrestricted": {
      "SlopLang": {
        "wall": 214.499935,
        "cpu": 409.8045,
        "rss": 548.0
      },
      "Blood": {
        "wall": 232.0041415,
        "cpu": 442.455,
        "rss": 4612.0
      },
      "Previous": {
        "wall": 227.631935,
        "cpu": 420.8895,
        "rss": 552.0
      }
    },
    "listing-suffix": {
      "SlopLang": {
        "wall": 219.712919,
        "cpu": 426.3705,
        "rss": 752.0
      },
      "Blood": {
        "wall": 232.8634545,
        "cpu": 456.1165,
        "rss": 4802.0
      },
      "Previous": {
        "wall": 219.0924005,
        "cpu": 430.677,
        "rss": 754.0
      }
    },
    "listing-empty": {
      "SlopLang": {
        "wall": 326.1864655,
        "cpu": 639.0475,
        "rss": 756.0
      },
      "Blood": {
        "wall": 337.4179735,
        "cpu": 657.0654999999999,
        "rss": 4628.0
      },
      "Previous": {
        "wall": 340.98704799999996,
        "cpu": 634.4214999999999,
        "rss": 652.0
      }
    },
    "suffix": {
      "SlopLang": {
        "wall": 253.966375,
        "cpu": 481.351,
        "rss": 542.0
      },
      "Blood": {
        "wall": 267.1210765,
        "cpu": 493.595,
        "rss": 4828.0
      },
      "Previous": {
        "wall": 276.41211250000003,
        "cpu": 536.352,
        "rss": 548.0
      }
    },
    "apparent": {
      "SlopLang": {
        "wall": 4.4685179999999995,
        "cpu": 8.389500000000002,
        "rss": 548.0
      },
      "Previous": {
        "wall": 8.0068295,
        "cpu": 7.842499999999999,
        "rss": 756.0
      },
      "Blood": {
        "wall": 5.9046325,
        "cpu": 10.693000000000001,
        "rss": 3472.0
      },
      "Blood-2": {
        "wall": 5.8906455,
        "cpu": 10.6255,
        "rss": 3452.0
      },
      "Blood-1": {
        "wall": 9.428453000000001,
        "cpu": 9.27,
        "rss": 3592.0
      },
      "Blood-JSON": {
        "wall": 6.0327915,
        "cpu": 10.8645,
        "rss": 3436.0
      }
    }
  },
  "bloodListing": {
    "listing-paths": {
      "count": 395600,
      "rounds": 30,
      "sooner": 22,
      "wall": [
        0.8739415284122258,
        0.9856839604068826
      ],
      "cpu": [
        0.9175546737579146,
        0.9427617684801415
      ],
      "rss": [
        0.11870765892789709,
        0.14792760246157907
      ]
    },
    "listing-jpg": {
      "count": 16000,
      "rounds": 30,
      "sooner": 19,
      "wall": [
        0.9624280797753486,
        1.036174276483217
      ],
      "cpu": [
        0.9712932182523077,
        0.9968052674255579
      ],
      "rss": [
        0.11720682545171464,
        0.14447490464108367
      ]
    },
    "listing-links": {
      "count": 4000,
      "rounds": 30,
      "sooner": 21,
      "wall": [
        0.8605363682599568,
        1.006048323771232
      ],
      "cpu": [
        0.905676059576001,
        0.9524712941159641
      ],
      "rss": [
        0.12816095598952482,
        0.1582555617779333
      ]
    },
    "listing-default": {
      "count": 385040,
      "rounds": 30,
      "sooner": 25,
      "wall": [
        0.8437802490397333,
        0.9571429523819878
      ],
      "cpu": [
        0.9052374154948345,
        0.9369123677153254
      ],
      "rss": [
        0.11952577780871586,
        0.15131623772535568
      ]
    },
    "listing-unrestricted": {
      "count": 395600,
      "rounds": 30,
      "sooner": 24,
      "wall": [
        0.8758126739044857,
        0.9753231669298439
      ],
      "cpu": [
        0.916002803180019,
        0.94725794389893
      ],
      "rss": [
        0.12027832667975892,
        0.14701769467247164
      ]
    },
    "listing-suffix": {
      "count": 13680,
      "rounds": 30,
      "sooner": 20,
      "wall": [
        0.8899752264404184,
        1.018542023626312
      ],
      "cpu": [
        0.9310885575427295,
        0.9563511136771856
      ],
      "rss": [
        0.1226789810406952,
        0.15237623989206192
      ]
    },
    "listing-empty": {
      "count": 16400,
      "rounds": 30,
      "sooner": 22,
      "wall": [
        0.9255013378024699,
        1.0271342855407546
      ],
      "cpu": [
        0.9495989880538421,
        0.9752266431229905
      ],
      "rss": [
        0.1289091707014999,
        0.15764170729644608
      ]
    }
  },
  "bloodTail": {
    "scores": {
      "jpg": {
        "SlopLang": {
          "wall": 209.3985445,
          "cpu": 412.8035,
          "rss": 654.0
        },
        "Blood": {
          "wall": 221.7603765,
          "cpu": 435.092,
          "rss": 4802.0
        },
        "Previous": {
          "wall": 215.105591,
          "cpu": 423.23900000000003,
          "rss": 552.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 205.1339415,
          "cpu": 403.924,
          "rss": 552.0
        },
        "Blood": {
          "wall": 221.1694525,
          "cpu": 431.7825,
          "rss": 4628.0
        },
        "Previous": {
          "wall": 204.79619150000002,
          "cpu": 405.252,
          "rss": 752.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 215.9126115,
          "cpu": 424.154,
          "rss": 754.0
        },
        "Blood": {
          "wall": 233.7594165,
          "cpu": 461.11199999999997,
          "rss": 4828.0
        },
        "Previous": {
          "wall": 219.69536349999998,
          "cpu": 432.2185,
          "rss": 550.0
        }
      }
    },
    "detail": {
      "jpg": {
        "count": 16000,
        "rounds": 60,
        "sooner": 45,
        "wall": [
          0.9199242941767611,
          0.9853336746143837
        ],
        "cpu": [
          0.9422225169311356,
          0.9555958136816641
        ],
        "rss": [
          0.12533266417230943,
          0.14325099777124037
        ]
      },
      "links": {
        "count": 4000,
        "rounds": 60,
        "sooner": 50,
        "wall": [
          0.8925246680526449,
          0.9516034205178943
        ],
        "cpu": [
          0.9310610412694328,
          0.9454625692027391
        ],
        "rss": [
          0.12690301763782694,
          0.14740507124850225
        ]
      },
      "suffix": {
        "count": 13680,
        "rounds": 60,
        "sooner": 44,
        "wall": [
          0.9035297878549272,
          0.965076904418723
        ],
        "cpu": [
          0.9160336038901652,
          0.9236509937430716
        ],
        "rss": [
          0.12383227151993104,
          0.14274590942203247
        ]
      }
    }
  },
  "bloodJoint": {
    "scores": {
      "literal": {
        "SlopLang": {
          "wall": 35.100652999999994,
          "cpu": 37.884,
          "rss": 922.0
        },
        "Blood": {
          "wall": 40.9159265,
          "cpu": 40.1405,
          "rss": 9026.0
        }
      },
      "matching": {
        "SlopLang": {
          "wall": 12.027143500000001,
          "cpu": 20.337,
          "rss": 934.0
        },
        "Blood": {
          "wall": 25.684707,
          "cpu": 26.5175,
          "rss": 7064.0
        }
      },
      "lines": {
        "SlopLang": {
          "wall": 21.321443000000002,
          "cpu": 32.1445,
          "rss": 1016.0
        },
        "Blood": {
          "wall": 35.2099195,
          "cpu": 36.192499999999995,
          "rss": 8954.0
        }
      },
      "alternatives": {
        "SlopLang": {
          "wall": 25.450185,
          "cpu": 38.061499999999995,
          "rss": 832.0
        },
        "Blood": {
          "wall": 41.469708999999995,
          "cpu": 42.217,
          "rss": 8700.0
        }
      },
      "files": {
        "SlopLang": {
          "wall": 3.696341,
          "cpu": 6.105,
          "rss": 756.0
        },
        "Blood": {
          "wall": 4.459528499999999,
          "cpu": 7.449,
          "rss": 4952.0
        }
      },
      "paths": {
        "SlopLang": {
          "wall": 214.3688495,
          "cpu": 416.51,
          "rss": 754.0
        },
        "Blood": {
          "wall": 233.985848,
          "cpu": 448.4665,
          "rss": 4790.0
        }
      },
      "jpg": {
        "SlopLang": {
          "wall": 213.984037,
          "cpu": 423.0825,
          "rss": 752.0
        },
        "Blood": {
          "wall": 220.1348575,
          "cpu": 434.22950000000003,
          "rss": 4862.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 205.4107495,
          "cpu": 403.9385,
          "rss": 554.0
        },
        "Blood": {
          "wall": 220.163439,
          "cpu": 434.17650000000003,
          "rss": 4640.0
        }
      },
      "default": {
        "SlopLang": {
          "wall": 216.373909,
          "cpu": 420.7745,
          "rss": 552.0
        },
        "Blood": {
          "wall": 238.9622705,
          "cpu": 453.8845,
          "rss": 4832.0
        }
      },
      "unrestricted": {
        "SlopLang": {
          "wall": 214.63424700000002,
          "cpu": 415.5565,
          "rss": 752.0
        },
        "Blood": {
          "wall": 234.273227,
          "cpu": 446.9385,
          "rss": 4628.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 218.81947200000002,
          "cpu": 430.271,
          "rss": 544.0
        },
        "Blood": {
          "wall": 232.697641,
          "cpu": 460.701,
          "rss": 4864.0
        }
      },
      "empty": {
        "SlopLang": {
          "wall": 316.849618,
          "cpu": 621.889,
          "rss": 752.0
        },
        "Blood": {
          "wall": 345.3726375,
          "cpu": 657.921,
          "rss": 4636.0
        }
      },
      "apparent": {
        "SlopLang": {
          "wall": 4.2421855,
          "cpu": 7.5634999999999994,
          "rss": 756.0
        },
        "Blood": {
          "wall": 5.8311155,
          "cpu": 10.5015,
          "rss": 3448.0
        }
      },
      "compressed": {
        "SlopLang": {
          "wall": 14.2150345,
          "cpu": 16.646,
          "rss": 3380.0
        },
        "Blood": {
          "wall": 19.420139,
          "cpu": 19.112000000000002,
          "rss": 5624.0
        }
      },
      "sum": {
        "SlopLang": {
          "wall": 20.30099,
          "cpu": 20.1285,
          "rss": 752.0
        },
        "Blood": {
          "wall": 36.7239,
          "cpu": 36.5145,
          "rss": 3390.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 15.6853745,
          "cpu": 15.509,
          "rss": 758.0
        },
        "Blood": {
          "wall": 31.626227,
          "cpu": 31.448999999999998,
          "rss": 3384.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 17.1420375,
          "cpu": 17.0045,
          "rss": 754.0
        },
        "Blood": {
          "wall": 38.278732500000004,
          "cpu": 38.051,
          "rss": 3542.0
        }
      },
      "regex": {
        "SlopLang": {
          "wall": 20.139879,
          "cpu": 19.9725,
          "rss": 758.0
        },
        "Blood": {
          "wall": 160.767539,
          "cpu": 159.9885,
          "rss": 3562.0
        }
      },
      "status404": {
        "SlopLang": {
          "wall": 19.821768499999997,
          "cpu": 19.673000000000002,
          "rss": 552.0
        },
        "Blood": {
          "wall": 28.268264,
          "cpu": 28.081,
          "rss": 3408.0
        }
      },
      "name": {
        "SlopLang": {
          "wall": 14.295894,
          "cpu": 14.007,
          "rss": 652.0
        },
        "Blood": {
          "wall": 32.6409605,
          "cpu": 31.118000000000002,
          "rss": 3824.0
        }
      },
      "sorted": {
        "SlopLang": {
          "wall": 14.087836,
          "cpu": 13.85,
          "rss": 550.0
        },
        "Blood": {
          "wall": 32.555223,
          "cpu": 31.134,
          "rss": 3812.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 29.7550205,
          "cpu": 29.5135,
          "rss": 652.0
        },
        "Blood": {
          "wall": 49.4946535,
          "cpu": 47.787,
          "rss": 4026.0
        }
      },
      "compact": {
        "SlopLang": {
          "wall": 48.0391995,
          "cpu": 47.736000000000004,
          "rss": 552.0
        },
        "Blood": {
          "wall": 64.388995,
          "cpu": 60.785,
          "rss": 3798.0
        }
      },
      "entries": {
        "SlopLang": {
          "wall": 0.5168280000000001,
          "cpu": 0.421,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.632525,
          "cpu": 3.5205,
          "rss": 7440.0
        }
      }
    },
    "detail": {
      "literal": {
        "count": 92382,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8496859673346837,
          0.8875499365587065
        ],
        "cpu": [
          0.938513966077798,
          0.9569027457681277
        ],
        "rss": [
          0.09414561325873558,
          0.10958664816865389
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "matching": {
        "count": 2551,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.45849793523365684,
          0.5290845277110656
        ],
        "cpu": [
          0.7468833839059067,
          0.7772495602382574
        ],
        "rss": [
          0.12216748568016783,
          0.14167596019611914
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "lines": {
        "count": 3725,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5959234995034813,
          0.6964866465723174
        ],
        "cpu": [
          0.8759092812911735,
          0.8964631283494731
        ],
        "rss": [
          0.09666175623926064,
          0.11152901056610899
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "alternatives": {
        "count": 11594,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6069621299577062,
          0.6298372369037601
        ],
        "cpu": [
          0.8948002861428196,
          0.9103049306545548
        ],
        "rss": [
          0.0973501687685062,
          0.1126951874515278
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "files": {
        "count": 3725,
        "rounds": 30,
        "sooner": 25,
        "wall": [
          0.7353453889697706,
          0.9249265410793287
        ],
        "cpu": [
          0.7448166540640582,
          0.8465052696889208
        ],
        "rss": [
          0.11755938591234921,
          0.14538952294353202
        ],
        "tool": "lfind",
        "peer": "bgrep"
      },
      "paths": {
        "count": 395600,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8772149121444143,
          0.9413101266228858
        ],
        "cpu": [
          0.9205854354672415,
          0.9345113779018515
        ],
        "rss": [
          0.12389598517004492,
          0.15337752580276018
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "jpg": {
        "count": 16000,
        "rounds": 30,
        "sooner": 22,
        "wall": [
          0.9362431640945869,
          1.0440661220673824
        ],
        "cpu": [
          0.9673878663856257,
          0.9801563673107963
        ],
        "rss": [
          0.12346284278998661,
          0.15350896108503528
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "links": {
        "count": 4000,
        "rounds": 30,
        "sooner": 24,
        "wall": [
          0.9038700023772276,
          1.0051144999623394
        ],
        "cpu": [
          0.924077458056197,
          0.9404054765596347
        ],
        "rss": [
          0.12248100180510521,
          0.15189415513663285
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "default": {
        "count": 385040,
        "rounds": 30,
        "sooner": 24,
        "wall": [
          0.8685391748835406,
          0.957936712467142
        ],
        "cpu": [
          0.9178455520027227,
          0.9289479894266763
        ],
        "rss": [
          0.11366872192845909,
          0.14040548622498175
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "unrestricted": {
        "count": 395600,
        "rounds": 30,
        "sooner": 23,
        "wall": [
          0.844925190077372,
          0.9826060202820218
        ],
        "cpu": [
          0.9233859407833684,
          0.9402691682967841
        ],
        "rss": [
          0.12551674192744688,
          0.1562834627344762
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "suffix": {
        "count": 13680,
        "rounds": 30,
        "sooner": 24,
        "wall": [
          0.9069447459148597,
          1.0067258195968563
        ],
        "cpu": [
          0.9294552898447367,
          0.9434447803210533
        ],
        "rss": [
          0.11410200288277422,
          0.1408151329312901
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "empty": {
        "count": 16400,
        "rounds": 30,
        "sooner": 21,
        "wall": [
          0.8846479100879098,
          0.9889082198177566
        ],
        "cpu": [
          0.9428480179123174,
          0.9560050192364451
        ],
        "rss": [
          0.12475070199421498,
          0.15552374988562054
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "apparent": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.654620258490011,
          0.8025606467105755
        ],
        "cpu": [
          0.6891383693734929,
          0.8369442550686879
        ],
        "rss": [
          0.16730523339660558,
          0.20834585912397655
        ],
        "tool": "usage",
        "peer": "bdu",
        "bytes": 73000241
      },
      "compressed": {
        "count": 11960,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7220250557254326,
          0.7859128932361921
        ],
        "cpu": [
          0.8546349432482965,
          0.8751710975843844
        ],
        "rss": [
          0.5859291983529212,
          0.6050192209064945
        ],
        "tool": "zstd + lgrep",
        "peer": "bgrep"
      },
      "sum": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5470403237539693,
          0.5584020388793546
        ],
        "cpu": [
          0.54556025678677,
          0.5567491310561538
        ],
        "rss": [
          0.1701261902897655,
          0.2156986401561342
        ],
        "tool": "stream",
        "peer": "bawk"
      },
      "first": {
        "count": 1000000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4906060717464814,
          0.5187653858931631
        ],
        "cpu": [
          0.485775922554465,
          0.49656992911479925
        ],
        "rss": [
          0.1712895618605812,
          0.21354602679751505
        ],
        "tool": "stream",
        "peer": "bawk"
      },
      "count": {
        "count": 997,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.43183466210859334,
          0.4497073489191248
        ],
        "cpu": [
          0.430231479243046,
          0.44813929815476883
        ],
        "rss": [
          0.16477785870236844,
          0.20366248678543683
        ],
        "tool": "stream",
        "peer": "bawk"
      },
      "regex": {
        "count": 200000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.12170563761909564,
          0.1269380599848228
        ],
        "cpu": [
          0.12127410290344277,
          0.12499572217796541
        ],
        "rss": [
          0.16794573710484564,
          0.2102044730479841
        ],
        "tool": "stream",
        "peer": "bawk"
      },
      "status404": {
        "count": 200000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6974716506414859,
          0.710481569916727
        ],
        "cpu": [
          0.6965556431233978,
          0.7086114022422944
        ],
        "rss": [
          0.16746230733299403,
          0.20455146597291066
        ],
        "tool": "stream",
        "peer": "bawk"
      },
      "name": {
        "count": 235000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4240601571043785,
          0.4609451310877334
        ],
        "cpu": [
          0.4377798034945291,
          0.4620957363351902
        ],
        "rss": [
          0.14947258204024125,
          0.18571233536788478
        ],
        "tool": "stream",
        "peer": "bjq"
      },
      "sorted": {
        "count": 235000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4187737744168974,
          0.46501362677913405
        ],
        "cpu": [
          0.4344483641490641,
          0.4543321687234195
        ],
        "rss": [
          0.14384598043891045,
          0.1830564685223675
        ],
        "tool": "stream",
        "peer": "bjq"
      },
      "project": {
        "count": 156666,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5873961705743665,
          0.6183309104983061
        ],
        "cpu": [
          0.6044910157324267,
          0.626678941120457
        ],
        "rss": [
          0.1430911895647764,
          0.17822669052122375
        ],
        "tool": "stream",
        "peer": "bjq"
      },
      "compact": {
        "count": 235000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7432696929411551,
          0.7543356290394512
        ],
        "cpu": [
          0.7821454342129751,
          0.7879926444159746
        ],
        "rss": [
          0.1481621053593079,
          0.184436663250245
        ],
        "tool": "stream",
        "peer": "bjq"
      },
      "entries": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.13329056770585693,
          0.1476655544656523
        ],
        "cpu": [
          0.11685479735908379,
          0.12674728162614185
        ],
        "rss": [
          0.08052100791034832,
          0.09735908807869972
        ],
        "tool": "stream",
        "peer": "bjq"
      }
    }
  },
  "bloodPrevious": {
    "scores": {
      "literal": {
        "SlopLang": {
          "wall": 35.7133495,
          "cpu": 38.32899999999999,
          "rss": 930.0
        },
        "Blood": {
          "wall": 41.187488,
          "cpu": 40.3395,
          "rss": 9064.0
        }
      },
      "matching": {
        "SlopLang": {
          "wall": 12.2392055,
          "cpu": 20.854,
          "rss": 1032.0
        },
        "Blood": {
          "wall": 26.0586925,
          "cpu": 26.834,
          "rss": 7046.0
        }
      },
      "lines": {
        "SlopLang": {
          "wall": 21.711793999999998,
          "cpu": 32.682,
          "rss": 840.0
        },
        "Blood": {
          "wall": 35.456796,
          "cpu": 36.3475,
          "rss": 8960.0
        }
      },
      "alternatives": {
        "SlopLang": {
          "wall": 26.0907365,
          "cpu": 38.954499999999996,
          "rss": 1022.0
        },
        "Blood": {
          "wall": 41.401454,
          "cpu": 42.352000000000004,
          "rss": 8712.0
        }
      },
      "files": {
        "SlopLang": {
          "wall": 3.7786435000000003,
          "cpu": 5.9905,
          "rss": 756.0
        },
        "Blood": {
          "wall": 4.597322,
          "cpu": 7.605,
          "rss": 4964.0
        }
      },
      "paths": {
        "SlopLang": {
          "wall": 237.4356325,
          "cpu": 421.877,
          "rss": 760.0
        },
        "Blood": {
          "wall": 238.0537235,
          "cpu": 444.4845,
          "rss": 4838.0
        }
      },
      "jpg": {
        "SlopLang": {
          "wall": 210.601292,
          "cpu": 412.21000000000004,
          "rss": 754.0
        },
        "Blood": {
          "wall": 224.90912350000002,
          "cpu": 431.5915,
          "rss": 4856.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 206.3141935,
          "cpu": 397.81,
          "rss": 752.0
        },
        "Blood": {
          "wall": 226.080555,
          "cpu": 427.3555,
          "rss": 4634.0
        }
      },
      "default": {
        "SlopLang": {
          "wall": 235.0929885,
          "cpu": 426.706,
          "rss": 754.0
        },
        "Blood": {
          "wall": 242.4542865,
          "cpu": 454.8705,
          "rss": 4852.0
        }
      },
      "unrestricted": {
        "SlopLang": {
          "wall": 238.9933885,
          "cpu": 419.95799999999997,
          "rss": 552.0
        },
        "Blood": {
          "wall": 235.253178,
          "cpu": 444.571,
          "rss": 4630.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 219.53330599999998,
          "cpu": 419.4785,
          "rss": 752.0
        },
        "Blood": {
          "wall": 236.04819750000001,
          "cpu": 459.3415,
          "rss": 4864.0
        }
      },
      "empty": {
        "SlopLang": {
          "wall": 337.073667,
          "cpu": 651.815,
          "rss": 550.0
        },
        "Blood": {
          "wall": 361.048114,
          "cpu": 670.828,
          "rss": 4624.0
        }
      },
      "apparent": {
        "SlopLang": {
          "wall": 4.4626425,
          "cpu": 8.244499999999999,
          "rss": 552.0
        },
        "Blood": {
          "wall": 5.8025175,
          "cpu": 10.4655,
          "rss": 3518.0
        }
      },
      "compressed": {
        "SlopLang": {
          "wall": 7.032,
          "cpu": 13.155,
          "rss": 552.0
        },
        "Blood": {
          "wall": 19.968509,
          "cpu": 19.607,
          "rss": 5624.0
        }
      },
      "sum": {
        "SlopLang": {
          "wall": 22.698851,
          "cpu": 22.502,
          "rss": 752.0
        },
        "Blood": {
          "wall": 37.525659,
          "cpu": 37.2775,
          "rss": 3384.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 23.621916,
          "cpu": 22.124499999999998,
          "rss": 548.0
        },
        "Blood": {
          "wall": 32.963707,
          "cpu": 32.574,
          "rss": 3388.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 28.589109,
          "cpu": 28.33,
          "rss": 654.0
        },
        "Blood": {
          "wall": 39.909702499999995,
          "cpu": 39.644000000000005,
          "rss": 3596.0
        }
      },
      "regex": {
        "SlopLang": {
          "wall": 28.557676,
          "cpu": 27.173000000000002,
          "rss": 760.0
        },
        "Blood": {
          "wall": 164.6473115,
          "cpu": 164.053,
          "rss": 3560.0
        }
      },
      "status404": {
        "SlopLang": {
          "wall": 10.3283345,
          "cpu": 9.5445,
          "rss": 752.0
        },
        "Blood": {
          "wall": 29.53801,
          "cpu": 29.2215,
          "rss": 3394.0
        }
      },
      "name": {
        "SlopLang": {
          "wall": 30.517798,
          "cpu": 28.956000000000003,
          "rss": 552.0
        },
        "Blood": {
          "wall": 33.7900095,
          "cpu": 32.064,
          "rss": 3774.0
        }
      },
      "sorted": {
        "SlopLang": {
          "wall": 30.621101000000003,
          "cpu": 28.764499999999998,
          "rss": 752.0
        },
        "Blood": {
          "wall": 33.6560215,
          "cpu": 32.073,
          "rss": 3764.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 47.3671805,
          "cpu": 44.544,
          "rss": 546.0
        },
        "Blood": {
          "wall": 50.7210965,
          "cpu": 48.8915,
          "rss": 3944.0
        }
      },
      "compact": {
        "SlopLang": {
          "wall": 31.0494635,
          "cpu": 30.5305,
          "rss": 544.0
        },
        "Blood": {
          "wall": 66.69216499999999,
          "cpu": 62.421499999999995,
          "rss": 3724.0
        }
      },
      "entries": {
        "SlopLang": {
          "wall": 1.1262485,
          "cpu": 1.025,
          "rss": 752.0
        },
        "Blood": {
          "wall": 3.685421,
          "cpu": 3.5685000000000002,
          "rss": 7416.0
        }
      }
    },
    "detail": {
      "literal": {
        "count": 92382,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.8582982564051485,
          0.8922518937289233
        ],
        "cpu": [
          0.9372809675745677,
          0.9615752190496829
        ],
        "rss": [
          0.09538998386802594,
          0.10616929959785261
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "matching": {
        "count": 2551,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.47071873690310945,
          0.5210805551593254
        ],
        "cpu": [
          0.7717222862168907,
          0.798167041805543
        ],
        "rss": [
          0.12539041565849982,
          0.13914770488654782
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "lines": {
        "count": 3725,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.6074230588654116,
          0.6622427437437407
        ],
        "cpu": [
          0.8847360695799524,
          0.9160843779947823
        ],
        "rss": [
          0.09740453504238376,
          0.10853369308747467
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "alternatives": {
        "count": 11594,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.6236711434280592,
          0.657360076492574
        ],
        "cpu": [
          0.9110664340238275,
          0.9331981097743955
        ],
        "rss": [
          0.10108143673511795,
          0.11268691333211739
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "files": {
        "count": 3725,
        "rounds": 60,
        "sooner": 56,
        "wall": [
          0.7701048827196705,
          0.8691194035728194
        ],
        "cpu": [
          0.7764982136246668,
          0.8089239225843264
        ],
        "rss": [
          0.1200912451296454,
          0.13950735770986122
        ],
        "tool": "lfind",
        "peer": "bgrep"
      },
      "paths": {
        "count": 395600,
        "rounds": 60,
        "sooner": 36,
        "wall": [
          0.9482281268895265,
          1.0482143447484262
        ],
        "cpu": [
          0.939865372206605,
          0.9626681346729233
        ],
        "rss": [
          0.13245905346503303,
          0.15208413950110306
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "jpg": {
        "count": 16000,
        "rounds": 60,
        "sooner": 41,
        "wall": [
          0.9082158963354633,
          0.9998672099910616
        ],
        "cpu": [
          0.9376517253522133,
          0.9699429130238607
        ],
        "rss": [
          0.12473630790906756,
          0.1462742282590483
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "links": {
        "count": 4000,
        "rounds": 60,
        "sooner": 51,
        "wall": [
          0.8726665755748227,
          0.955960532158676
        ],
        "cpu": [
          0.911544402419553,
          0.9410006781323744
        ],
        "rss": [
          0.12767615431889606,
          0.15009090099422653
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "default": {
        "count": 385040,
        "rounds": 60,
        "sooner": 42,
        "wall": [
          0.9331124268342259,
          1.0260795745424747
        ],
        "cpu": [
          0.9258635604512548,
          0.9471748788945014
        ],
        "rss": [
          0.12411962687065146,
          0.1444053787829664
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "unrestricted": {
        "count": 395600,
        "rounds": 60,
        "sooner": 33,
        "wall": [
          0.9547500339623309,
          1.0576871566658277
        ],
        "cpu": [
          0.9341434485090186,
          0.9611462603644708
        ],
        "rss": [
          0.12422909800892942,
          0.14757999901668287
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "suffix": {
        "count": 13680,
        "rounds": 60,
        "sooner": 45,
        "wall": [
          0.9047470851718512,
          0.9716509918310671
        ],
        "cpu": [
          0.9091439832224044,
          0.9364411364699311
        ],
        "rss": [
          0.1227993914200617,
          0.14337762988174624
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "empty": {
        "count": 16400,
        "rounds": 60,
        "sooner": 41,
        "wall": [
          0.9159585397512291,
          0.9843661019483759
        ],
        "cpu": [
          0.9504326337056068,
          0.9777420548496202
        ],
        "rss": [
          0.12565596338442367,
          0.1456672717397285
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "apparent": {
        "count": 1,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.7420899385049897,
          0.8065776671092743
        ],
        "cpu": [
          0.7765646768475644,
          0.8151645798967404
        ],
        "rss": [
          0.1657501730924897,
          0.19445393149592488
        ],
        "tool": "ldu",
        "peer": "bdu",
        "bytes": 73000241
      },
      "compressed": {
        "count": 11960,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3454558107832377,
          0.3948955548154358
        ],
        "cpu": [
          0.6512142116784554,
          0.6789332979270263
        ],
        "rss": [
          0.10132780581653196,
          0.11851734568130111
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "sum": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5976458354600064,
          0.6138155802468332
        ],
        "cpu": [
          0.5962711935286147,
          0.6124309667017087
        ],
        "rss": [
          0.17627670364702602,
          0.20534847231063327
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "first": {
        "count": 1000000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.7004829333340472,
          0.7318202260098323
        ],
        "cpu": [
          0.6697584803447955,
          0.6958311492371125
        ],
        "rss": [
          0.16814103739581523,
          0.19584394250501053
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "count": {
        "count": 997,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.7088321191413766,
          0.7443342913368644
        ],
        "cpu": [
          0.7073371865842998,
          0.7381245711860085
        ],
        "rss": [
          0.16569840980488942,
          0.19383410235855164
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "regex": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.17252539866739253,
          0.1793917190737182
        ],
        "cpu": [
          0.16423669431059612,
          0.17094441252170056
        ],
        "rss": [
          0.1774494641239821,
          0.20608471626123978
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "status404": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3407768001954475,
          0.3609445579800302
        ],
        "cpu": [
          0.3191842997815425,
          0.33479209401261806
        ],
        "rss": [
          0.17452605778047836,
          0.2032101982604212
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "name": {
        "count": 235000,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.8915306980975304,
          0.9234110577992772
        ],
        "cpu": [
          0.892361854807377,
          0.9230016119161998
        ],
        "rss": [
          0.1508290709934514,
          0.17730202526007213
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "sorted": {
        "count": 235000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.8843405601055854,
          0.916338000040596
        ],
        "cpu": [
          0.8841875902420048,
          0.9093119585405229
        ],
        "rss": [
          0.1581586314791382,
          0.18455743219097398
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "project": {
        "count": 156666,
        "rounds": 60,
        "sooner": 57,
        "wall": [
          0.9043569262401205,
          0.9390580357185138
        ],
        "cpu": [
          0.8946315574224799,
          0.9239883058281361
        ],
        "rss": [
          0.14667317022565174,
          0.17184771339665708
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "compact": {
        "count": 235000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.45477836382929115,
          0.4854204879866801
        ],
        "cpu": [
          0.47707227275114356,
          0.5078058626437286
        ],
        "rss": [
          0.15087812662523872,
          0.17436250157887542
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "entries": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.2929141146726163,
          0.30969140574095555
        ],
        "cpu": [
          0.27934598364393703,
          0.2941704710186658
        ],
        "rss": [
          0.09851898774330689,
          0.10103556632809893
        ],
        "tool": "ljson",
        "peer": "bjq"
      }
    }
  },
  "bloodLookup": {
    "scores": {
      "literal": {
        "SlopLang": {
          "wall": 35.5088585,
          "cpu": 37.895,
          "rss": 832.0
        },
        "Blood": {
          "wall": 40.523646,
          "cpu": 40.0315,
          "rss": 9132.0
        }
      },
      "matching": {
        "SlopLang": {
          "wall": 12.0431445,
          "cpu": 20.5715,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 26.0585325,
          "cpu": 26.8765,
          "rss": 7026.0
        }
      },
      "lines": {
        "SlopLang": {
          "wall": 20.957197999999998,
          "cpu": 32.242000000000004,
          "rss": 1034.0
        },
        "Blood": {
          "wall": 34.8234175,
          "cpu": 35.888,
          "rss": 8982.0
        }
      },
      "alternatives": {
        "SlopLang": {
          "wall": 26.049505,
          "cpu": 38.6895,
          "rss": 936.0
        },
        "Blood": {
          "wall": 40.958828,
          "cpu": 42.016,
          "rss": 8700.0
        }
      },
      "files": {
        "SlopLang": {
          "wall": 3.5811585,
          "cpu": 5.7275,
          "rss": 554.0
        },
        "Blood": {
          "wall": 4.562651000000001,
          "cpu": 7.7015,
          "rss": 4952.0
        }
      },
      "paths": {
        "SlopLang": {
          "wall": 218.89262250000002,
          "cpu": 398.257,
          "rss": 552.0
        },
        "Blood": {
          "wall": 244.18992450000002,
          "cpu": 455.9385,
          "rss": 4804.0
        }
      },
      "jpg": {
        "SlopLang": {
          "wall": 198.76056949999997,
          "cpu": 381.3935,
          "rss": 654.0
        },
        "Blood": {
          "wall": 230.376679,
          "cpu": 439.687,
          "rss": 4814.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 190.102233,
          "cpu": 373.7135,
          "rss": 548.0
        },
        "Blood": {
          "wall": 229.9586325,
          "cpu": 438.61749999999995,
          "rss": 4622.0
        }
      },
      "default": {
        "SlopLang": {
          "wall": 224.49751450000002,
          "cpu": 402.068,
          "rss": 652.0
        },
        "Blood": {
          "wall": 246.122917,
          "cpu": 467.225,
          "rss": 4862.0
        }
      },
      "unrestricted": {
        "SlopLang": {
          "wall": 220.41184099999998,
          "cpu": 398.20950000000005,
          "rss": 548.0
        },
        "Blood": {
          "wall": 240.933663,
          "cpu": 455.698,
          "rss": 4644.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 209.419286,
          "cpu": 396.7065,
          "rss": 756.0
        },
        "Blood": {
          "wall": 245.3844585,
          "cpu": 470.6885,
          "rss": 4828.0
        }
      },
      "empty": {
        "SlopLang": {
          "wall": 338.30077400000005,
          "cpu": 642.3455,
          "rss": 752.0
        },
        "Blood": {
          "wall": 348.91634999999997,
          "cpu": 669.481,
          "rss": 4620.0
        }
      },
      "apparent": {
        "SlopLang": {
          "wall": 4.4950685,
          "cpu": 8.4485,
          "rss": 554.0
        },
        "Blood": {
          "wall": 5.9121965,
          "cpu": 10.647,
          "rss": 3452.0
        }
      },
      "compressed": {
        "SlopLang": {
          "wall": 7.1797775,
          "cpu": 13.432500000000001,
          "rss": 552.0
        },
        "Blood": {
          "wall": 20.352099,
          "cpu": 20.0085,
          "rss": 5604.0
        }
      },
      "sum": {
        "SlopLang": {
          "wall": 23.3719815,
          "cpu": 23.153,
          "rss": 752.0
        },
        "Blood": {
          "wall": 38.640125999999995,
          "cpu": 38.4175,
          "rss": 3368.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 24.380909000000003,
          "cpu": 22.750500000000002,
          "rss": 552.0
        },
        "Blood": {
          "wall": 33.540777,
          "cpu": 33.325,
          "rss": 3398.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 29.11099,
          "cpu": 28.942500000000003,
          "rss": 652.0
        },
        "Blood": {
          "wall": 41.1597505,
          "cpu": 40.8955,
          "rss": 3574.0
        }
      },
      "regex": {
        "SlopLang": {
          "wall": 29.293802499999998,
          "cpu": 27.939,
          "rss": 752.0
        },
        "Blood": {
          "wall": 168.98467549999998,
          "cpu": 168.3065,
          "rss": 3568.0
        }
      },
      "status404": {
        "SlopLang": {
          "wall": 10.400056500000002,
          "cpu": 9.6805,
          "rss": 654.0
        },
        "Blood": {
          "wall": 30.119843000000003,
          "cpu": 29.6495,
          "rss": 3392.0
        }
      },
      "name": {
        "SlopLang": {
          "wall": 31.130889000000003,
          "cpu": 29.5785,
          "rss": 552.0
        },
        "Blood": {
          "wall": 34.071683500000006,
          "cpu": 32.6835,
          "rss": 3780.0
        }
      },
      "sorted": {
        "SlopLang": {
          "wall": 31.116878,
          "cpu": 29.468,
          "rss": 754.0
        },
        "Blood": {
          "wall": 34.03408,
          "cpu": 32.706500000000005,
          "rss": 3918.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 48.194201,
          "cpu": 45.308499999999995,
          "rss": 756.0
        },
        "Blood": {
          "wall": 51.745199,
          "cpu": 50.212500000000006,
          "rss": 3918.0
        }
      },
      "compact": {
        "SlopLang": {
          "wall": 31.390770500000002,
          "cpu": 30.988500000000002,
          "rss": 548.0
        },
        "Blood": {
          "wall": 67.265635,
          "cpu": 63.3215,
          "rss": 3710.0
        }
      },
      "entries": {
        "SlopLang": {
          "wall": 1.1395415,
          "cpu": 1.0525,
          "rss": 720.0
        },
        "Blood": {
          "wall": 3.7501845,
          "cpu": 3.6254999999999997,
          "rss": 7424.0
        }
      }
    },
    "detail": {
      "literal": {
        "count": 92382,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.8511802129439725,
          0.8912607745643081
        ],
        "cpu": [
          0.9302796674891857,
          0.9593786866523614
        ],
        "rss": [
          0.09361598377910355,
          0.10336072273763428
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "matching": {
        "count": 2551,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.46059874554588925,
          0.5085018186019714
        ],
        "cpu": [
          0.7607973526479368,
          0.779687098970834
        ],
        "rss": [
          0.12720795879455257,
          0.14294706588255085
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "lines": {
        "count": 3725,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5960013711053592,
          0.6239236630372794
        ],
        "cpu": [
          0.8846078005482532,
          0.9091231942227883
        ],
        "rss": [
          0.0989735395412595,
          0.11058337269680879
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "alternatives": {
        "count": 11594,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.6256830330939004,
          0.6513874235532165
        ],
        "cpu": [
          0.915054248003631,
          0.9365606514303528
        ],
        "rss": [
          0.10065822545621882,
          0.11271001577789454
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "files": {
        "count": 3725,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.7411947208745757,
          0.8438927090977302
        ],
        "cpu": [
          0.7061726403658023,
          0.7645059338084466
        ],
        "rss": [
          0.11711520165616099,
          0.13808754978958931
        ],
        "tool": "lfind",
        "peer": "bgrep"
      },
      "paths": {
        "count": 395600,
        "rounds": 60,
        "sooner": 46,
        "wall": [
          0.8685705843237036,
          0.9699390354896409
        ],
        "cpu": [
          0.8563626546552057,
          0.8807774283632891
        ],
        "rss": [
          0.12445654003774485,
          0.14470202241688512
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "jpg": {
        "count": 16000,
        "rounds": 60,
        "sooner": 53,
        "wall": [
          0.8393472424210713,
          0.9179116132761663
        ],
        "cpu": [
          0.8513018061186293,
          0.8767607965060382
        ],
        "rss": [
          0.12469500659045564,
          0.14620561965738624
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "links": {
        "count": 4000,
        "rounds": 60,
        "sooner": 56,
        "wall": [
          0.8087964781217754,
          0.8819728696738696
        ],
        "cpu": [
          0.8426090023973509,
          0.8606822784743245
        ],
        "rss": [
          0.12240020290826746,
          0.1410765588670701
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "default": {
        "count": 385040,
        "rounds": 60,
        "sooner": 49,
        "wall": [
          0.8566087392600003,
          0.9491592360994561
        ],
        "cpu": [
          0.8492097805990834,
          0.8716111962899112
        ],
        "rss": [
          0.12125519467050799,
          0.14262321347699744
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "unrestricted": {
        "count": 395600,
        "rounds": 60,
        "sooner": 46,
        "wall": [
          0.8849477486661265,
          0.9646304852722937
        ],
        "cpu": [
          0.8625778022743431,
          0.8813115599470529
        ],
        "rss": [
          0.12282526314564547,
          0.14186363078508699
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "suffix": {
        "count": 13680,
        "rounds": 60,
        "sooner": 56,
        "wall": [
          0.7989115939154923,
          0.8921753261011182
        ],
        "cpu": [
          0.8377499785568123,
          0.8615796437842148
        ],
        "rss": [
          0.12575742046216073,
          0.1483199431777883
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "empty": {
        "count": 16400,
        "rounds": 60,
        "sooner": 38,
        "wall": [
          0.9341909709718103,
          1.0049832549916002
        ],
        "cpu": [
          0.9484577027677003,
          0.9743534563039548
        ],
        "rss": [
          0.12845802892682923,
          0.14899473233553467
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "apparent": {
        "count": 1,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.7310869565353075,
          0.8204891687434561
        ],
        "cpu": [
          0.7561625333032914,
          0.8193042530129472
        ],
        "rss": [
          0.16897784445816985,
          0.1960989137013267
        ],
        "tool": "ldu",
        "peer": "bdu",
        "bytes": 73000241
      },
      "compressed": {
        "count": 11960,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3446877626927605,
          0.3879945655007168
        ],
        "cpu": [
          0.653125230366558,
          0.6732894953527642
        ],
        "rss": [
          0.10137912785787098,
          0.1185120120253001
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "sum": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5951308215102357,
          0.6071730960185164
        ],
        "cpu": [
          0.5926427729563426,
          0.6056965484598225
        ],
        "rss": [
          0.18079059413812656,
          0.21271270936685402
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "first": {
        "count": 1000000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.7012300802485004,
          0.7400409098435945
        ],
        "cpu": [
          0.6692725465535012,
          0.7016327439443802
        ],
        "rss": [
          0.16878816899484872,
          0.19660338695432142
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "count": {
        "count": 997,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.7031615264511324,
          0.7346033330460854
        ],
        "cpu": [
          0.7044686377797545,
          0.7347361156551281
        ],
        "rss": [
          0.16721640125398168,
          0.195320425448153
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "regex": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.17023907957664597,
          0.17718022852240076
        ],
        "cpu": [
          0.163450480785981,
          0.16976205588950688
        ],
        "rss": [
          0.168941183404033,
          0.19757046153998334
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "status404": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.34260142019042833,
          0.35243332312672765
        ],
        "cpu": [
          0.3223559312155715,
          0.32957623700524347
        ],
        "rss": [
          0.17450149827473532,
          0.20420379578948042
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "name": {
        "count": 235000,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.899961834269598,
          0.9227343455703261
        ],
        "cpu": [
          0.8944907474362755,
          0.9137188954834636
        ],
        "rss": [
          0.1524870091433988,
          0.17957178100637727
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "sorted": {
        "count": 235000,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.8965069244198688,
          0.9239669982169103
        ],
        "cpu": [
          0.8933907851972812,
          0.9144556529202355
        ],
        "rss": [
          0.15558551926879935,
          0.18089533213066358
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "project": {
        "count": 156666,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.9076729782474326,
          0.9362829160569827
        ],
        "cpu": [
          0.8898318833775368,
          0.9157985328016511
        ],
        "rss": [
          0.1556653181378597,
          0.18023026042967263
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "compact": {
        "count": 235000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.4603479306087422,
          0.4799521956529569
        ],
        "cpu": [
          0.48050590766594414,
          0.4948883862576639
        ],
        "rss": [
          0.15657545913854362,
          0.18300733710802577
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "entries": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.29503109846803527,
          0.30898221157638167
        ],
        "cpu": [
          0.2822147372075047,
          0.29442586403724436
        ],
        "rss": [
          0.09773558917581181,
          0.10065404305401739
        ],
        "tool": "ljson",
        "peer": "bjq"
      }
    }
  },
  "bloodTyped": {
    "scores": {
      "literal": {
        "SlopLang": {
          "wall": 36.327434,
          "cpu": 38.8455,
          "rss": 930.0
        },
        "Blood": {
          "wall": 41.971571,
          "cpu": 41.1405,
          "rss": 9118.0
        }
      },
      "matching": {
        "SlopLang": {
          "wall": 12.3345315,
          "cpu": 20.9785,
          "rss": 832.0
        },
        "Blood": {
          "wall": 26.502426,
          "cpu": 27.215000000000003,
          "rss": 7008.0
        }
      },
      "lines": {
        "SlopLang": {
          "wall": 22.0414525,
          "cpu": 32.9965,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 36.3346435,
          "cpu": 37.296,
          "rss": 8966.0
        }
      },
      "alternatives": {
        "SlopLang": {
          "wall": 26.271165500000002,
          "cpu": 39.005,
          "rss": 1034.0
        },
        "Blood": {
          "wall": 42.4440605,
          "cpu": 43.5765,
          "rss": 8728.0
        }
      },
      "files": {
        "SlopLang": {
          "wall": 3.691,
          "cpu": 5.778499999999999,
          "rss": 756.0
        },
        "Blood": {
          "wall": 4.588775500000001,
          "cpu": 7.766,
          "rss": 4930.0
        }
      },
      "paths": {
        "SlopLang": {
          "wall": 221.610453,
          "cpu": 401.14,
          "rss": 752.0
        },
        "Blood": {
          "wall": 256.1606705,
          "cpu": 460.86350000000004,
          "rss": 4848.0
        }
      },
      "jpg": {
        "SlopLang": {
          "wall": 203.231922,
          "cpu": 386.087,
          "rss": 752.0
        },
        "Blood": {
          "wall": 231.294677,
          "cpu": 439.3315,
          "rss": 4840.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 191.418336,
          "cpu": 375.85400000000004,
          "rss": 752.0
        },
        "Blood": {
          "wall": 232.37217650000002,
          "cpu": 441.13599999999997,
          "rss": 4618.0
        }
      },
      "default": {
        "SlopLang": {
          "wall": 231.09018350000002,
          "cpu": 403.0485,
          "rss": 552.0
        },
        "Blood": {
          "wall": 252.33952349999998,
          "cpu": 473.0385,
          "rss": 4852.0
        }
      },
      "unrestricted": {
        "SlopLang": {
          "wall": 221.8436285,
          "cpu": 395.87350000000004,
          "rss": 756.0
        },
        "Blood": {
          "wall": 251.509524,
          "cpu": 461.67949999999996,
          "rss": 4630.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 208.468435,
          "cpu": 402.8625,
          "rss": 756.0
        },
        "Blood": {
          "wall": 251.420147,
          "cpu": 473.6685,
          "rss": 4824.0
        }
      },
      "empty": {
        "SlopLang": {
          "wall": 321.5596375,
          "cpu": 629.6569999999999,
          "rss": 552.0
        },
        "Blood": {
          "wall": 358.288791,
          "cpu": 683.2155,
          "rss": 4634.0
        }
      },
      "apparent": {
        "SlopLang": {
          "wall": 4.4745845,
          "cpu": 8.37,
          "rss": 752.0
        },
        "Blood": {
          "wall": 5.906363499999999,
          "cpu": 10.5715,
          "rss": 3472.0
        }
      },
      "compressed": {
        "SlopLang": {
          "wall": 7.278391,
          "cpu": 13.6745,
          "rss": 756.0
        },
        "Blood": {
          "wall": 20.8571035,
          "cpu": 20.5395,
          "rss": 5628.0
        }
      },
      "sum": {
        "SlopLang": {
          "wall": 24.535735,
          "cpu": 24.310499999999998,
          "rss": 548.0
        },
        "Blood": {
          "wall": 39.293127,
          "cpu": 39.034,
          "rss": 3380.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 24.682978,
          "cpu": 23.0565,
          "rss": 548.0
        },
        "Blood": {
          "wall": 34.18349,
          "cpu": 33.7625,
          "rss": 3390.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 31.453464,
          "cpu": 31.2535,
          "rss": 552.0
        },
        "Blood": {
          "wall": 41.0002245,
          "cpu": 40.735,
          "rss": 3528.0
        }
      },
      "regex": {
        "SlopLang": {
          "wall": 29.9603965,
          "cpu": 28.8395,
          "rss": 752.0
        },
        "Blood": {
          "wall": 169.27974899999998,
          "cpu": 168.69400000000002,
          "rss": 3604.0
        }
      },
      "status404": {
        "SlopLang": {
          "wall": 10.6700475,
          "cpu": 9.8235,
          "rss": 752.0
        },
        "Blood": {
          "wall": 30.138128000000002,
          "cpu": 29.8595,
          "rss": 3392.0
        }
      },
      "name": {
        "SlopLang": {
          "wall": 32.4323035,
          "cpu": 30.880000000000003,
          "rss": 752.0
        },
        "Blood": {
          "wall": 34.870558,
          "cpu": 33.168,
          "rss": 3762.0
        }
      },
      "sorted": {
        "SlopLang": {
          "wall": 32.718236000000005,
          "cpu": 31.083,
          "rss": 548.0
        },
        "Blood": {
          "wall": 34.836707000000004,
          "cpu": 33.644,
          "rss": 3762.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 50.293035,
          "cpu": 47.278999999999996,
          "rss": 652.0
        },
        "Blood": {
          "wall": 52.9368955,
          "cpu": 51.139,
          "rss": 3946.0
        }
      },
      "compact": {
        "SlopLang": {
          "wall": 32.0002545,
          "cpu": 30.935000000000002,
          "rss": 752.0
        },
        "Blood": {
          "wall": 68.2935675,
          "cpu": 63.944500000000005,
          "rss": 3738.0
        }
      },
      "entries": {
        "SlopLang": {
          "wall": 1.1854879999999999,
          "cpu": 1.096,
          "rss": 720.0
        },
        "Blood": {
          "wall": 3.7711695,
          "cpu": 3.65,
          "rss": 7366.0
        }
      }
    },
    "detail": {
      "literal": {
        "count": 92382,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.851042732335627,
          0.8792508875014975
        ],
        "cpu": [
          0.9288503784494501,
          0.9593247834794164
        ],
        "rss": [
          0.09564248339434679,
          0.10674768873646083
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "matching": {
        "count": 2551,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.464271653742592,
          0.5118028071716069
        ],
        "cpu": [
          0.7581745833484915,
          0.7816403842856895
        ],
        "rss": [
          0.12406149228740553,
          0.13806797529891635
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "lines": {
        "count": 3725,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5932888483483784,
          0.6493531853321374
        ],
        "cpu": [
          0.8652805401795184,
          0.8972032970667215
        ],
        "rss": [
          0.10000828405166821,
          0.11120684588097472
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "alternatives": {
        "count": 11594,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.6089435052061235,
          0.6513791739943928
        ],
        "cpu": [
          0.8879977456722904,
          0.9192884424377317
        ],
        "rss": [
          0.101321465125398,
          0.1132856370150871
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "files": {
        "count": 3725,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.7401278951783941,
          0.8174677505096938
        ],
        "cpu": [
          0.7254945243676818,
          0.7645597218891831
        ],
        "rss": [
          0.12139247725390076,
          0.14196013910169766
        ],
        "tool": "lfind",
        "peer": "bgrep"
      },
      "paths": {
        "count": 395600,
        "rounds": 60,
        "sooner": 51,
        "wall": [
          0.8280455534033937,
          0.9191462985410516
        ],
        "cpu": [
          0.8578871687106124,
          0.8906694409433614
        ],
        "rss": [
          0.1235723570628655,
          0.1449277903383825
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "jpg": {
        "count": 16000,
        "rounds": 60,
        "sooner": 53,
        "wall": [
          0.8502063046758904,
          0.9211684454473796
        ],
        "cpu": [
          0.8573121848288449,
          0.891196445556088
        ],
        "rss": [
          0.12469613394517483,
          0.14466491612654528
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "links": {
        "count": 4000,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.8052439604623698,
          0.8765777419122792
        ],
        "cpu": [
          0.8326550015834011,
          0.8636964714094785
        ],
        "rss": [
          0.13060914598938228,
          0.15338762157479352
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "default": {
        "count": 385040,
        "rounds": 60,
        "sooner": 45,
        "wall": [
          0.8655181216371184,
          0.9861703822012474
        ],
        "cpu": [
          0.8407660340125502,
          0.8748611406151768
        ],
        "rss": [
          0.12053711169276132,
          0.14161164589131933
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "unrestricted": {
        "count": 395600,
        "rounds": 60,
        "sooner": 50,
        "wall": [
          0.8579116857283342,
          0.9401947674833426
        ],
        "cpu": [
          0.8485798451156482,
          0.8801264451068084
        ],
        "rss": [
          0.13029204312966938,
          0.15287260289746435
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "suffix": {
        "count": 13680,
        "rounds": 60,
        "sooner": 57,
        "wall": [
          0.7997264662810353,
          0.8761575355492296
        ],
        "cpu": [
          0.8284658488483829,
          0.8601731472497769
        ],
        "rss": [
          0.12652234457075065,
          0.14775888160885461
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "empty": {
        "count": 16400,
        "rounds": 60,
        "sooner": 48,
        "wall": [
          0.8495349462915931,
          0.9426359724031005
        ],
        "cpu": [
          0.8975332894133214,
          0.9335394735363032
        ],
        "rss": [
          0.12444788632861825,
          0.14626154453760498
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "apparent": {
        "count": 1,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.7386911597843797,
          0.8015140611040465
        ],
        "cpu": [
          0.7713241079676278,
          0.8136982010182445
        ],
        "rss": [
          0.17051591198024227,
          0.20081209951050996
        ],
        "tool": "ldu",
        "peer": "bdu",
        "bytes": 73000241
      },
      "compressed": {
        "count": 11960,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3442745336235737,
          0.37979238528257736
        ],
        "cpu": [
          0.655788141988909,
          0.6799008169281446
        ],
        "rss": [
          0.10725940620947615,
          0.12538805343145515
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "sum": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.6118086810348242,
          0.6394779447643869
        ],
        "cpu": [
          0.6115893920339814,
          0.6374877429705347
        ],
        "rss": [
          0.16924732014438001,
          0.2007058498125449
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "first": {
        "count": 1000000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.6942060081836903,
          0.7307537689258795
        ],
        "cpu": [
          0.6677884492769016,
          0.6957876047970822
        ],
        "rss": [
          0.17035806151431124,
          0.20090092735401957
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "count": {
        "count": 997,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.757704155839519,
          0.7894149734237016
        ],
        "cpu": [
          0.7571712831249928,
          0.7898065387050653
        ],
        "rss": [
          0.16747068687937583,
          0.1953059138566716
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "regex": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.17266766037725126,
          0.17932799908184205
        ],
        "cpu": [
          0.16549573780779797,
          0.17217176659657296
        ],
        "rss": [
          0.16720899627621322,
          0.19518283720077367
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "status404": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.33855843661623364,
          0.3630594261505074
        ],
        "cpu": [
          0.3178593526666865,
          0.3374702630510706
        ],
        "rss": [
          0.17400093284618845,
          0.2041388540535748
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "name": {
        "count": 235000,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.9106936227670149,
          0.9532007611920844
        ],
        "cpu": [
          0.9142901674228081,
          0.9508447366993525
        ],
        "rss": [
          0.1572295230751037,
          0.182881156004823
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "sorted": {
        "count": 235000,
        "rounds": 60,
        "sooner": 52,
        "wall": [
          0.9145082035399392,
          0.9612264347300455
        ],
        "cpu": [
          0.9116349442325942,
          0.953435554252679
        ],
        "rss": [
          0.15070852442454027,
          0.17629273950423027
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "project": {
        "count": 156666,
        "rounds": 60,
        "sooner": 51,
        "wall": [
          0.931187826596368,
          0.9782647559343863
        ],
        "cpu": [
          0.9126984067879418,
          0.9580598711653662
        ],
        "rss": [
          0.15060527607595806,
          0.17672995061717783
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "compact": {
        "count": 235000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.4588262184208305,
          0.4833966296635347
        ],
        "cpu": [
          0.47380818278358694,
          0.49266828388744943
        ],
        "rss": [
          0.16047799921828268,
          0.1860143727470169
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "entries": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.306226182207171,
          0.3265679305981824
        ],
        "cpu": [
          0.29158749462319233,
          0.30308699084587404
        ],
        "rss": [
          0.09853944219275015,
          0.10118776677126025
        ],
        "tool": "ljson",
        "peer": "bjq"
      }
    }
  },
  "bloodUtilities": {
    "scores": {
      "literal": {
        "SlopLang": {
          "wall": 46.636756500000004,
          "cpu": 45.524,
          "rss": 840.0
        },
        "Blood": {
          "wall": 53.650671,
          "cpu": 50.334,
          "rss": 9076.0
        }
      },
      "matching": {
        "SlopLang": {
          "wall": 18.298583,
          "cpu": 25.622500000000002,
          "rss": 834.0
        },
        "Blood": {
          "wall": 33.6655755,
          "cpu": 33.6245,
          "rss": 6870.0
        }
      },
      "lines": {
        "SlopLang": {
          "wall": 28.568986000000002,
          "cpu": 38.879999999999995,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 44.768784999999994,
          "cpu": 45.5685,
          "rss": 8986.0
        }
      },
      "alternatives": {
        "SlopLang": {
          "wall": 34.939265,
          "cpu": 46.9985,
          "rss": 832.0
        },
        "Blood": {
          "wall": 53.068194500000004,
          "cpu": 53.157,
          "rss": 8718.0
        }
      },
      "files": {
        "SlopLang": {
          "wall": 5.407913000000001,
          "cpu": 7.3004999999999995,
          "rss": 756.0
        },
        "Blood": {
          "wall": 7.015006,
          "cpu": 9.7575,
          "rss": 4932.0
        }
      },
      "paths": {
        "SlopLang": {
          "wall": 314.31336250000004,
          "cpu": 487.683,
          "rss": 552.0
        },
        "Blood": {
          "wall": 372.2646585,
          "cpu": 555.6275,
          "rss": 4848.0
        }
      },
      "jpg": {
        "SlopLang": {
          "wall": 282.834013,
          "cpu": 481.12649999999996,
          "rss": 756.0
        },
        "Blood": {
          "wall": 321.2042245,
          "cpu": 554.0830000000001,
          "rss": 4836.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 265.91466349999996,
          "cpu": 463.4175,
          "rss": 554.0
        },
        "Blood": {
          "wall": 316.34770749999996,
          "cpu": 545.9115,
          "rss": 4630.0
        }
      },
      "default": {
        "SlopLang": {
          "wall": 321.247653,
          "cpu": 489.738,
          "rss": 554.0
        },
        "Blood": {
          "wall": 388.9385795,
          "cpu": 565.4875,
          "rss": 4846.0
        }
      },
      "unrestricted": {
        "SlopLang": {
          "wall": 333.595779,
          "cpu": 498.977,
          "rss": 552.0
        },
        "Blood": {
          "wall": 365.1033595,
          "cpu": 572.5485,
          "rss": 4656.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 282.09102700000005,
          "cpu": 490.7845,
          "rss": 760.0
        },
        "Blood": {
          "wall": 337.7853275,
          "cpu": 595.3425,
          "rss": 4834.0
        }
      },
      "empty": {
        "SlopLang": {
          "wall": 445.828346,
          "cpu": 789.1665,
          "rss": 556.0
        },
        "Blood": {
          "wall": 476.57460649999996,
          "cpu": 863.4155000000001,
          "rss": 4786.0
        }
      },
      "apparent": {
        "SlopLang": {
          "wall": 6.5972115,
          "cpu": 10.8215,
          "rss": 654.0
        },
        "Blood": {
          "wall": 8.807842,
          "cpu": 13.5515,
          "rss": 3540.0
        }
      },
      "compressed": {
        "SlopLang": {
          "wall": 10.907316,
          "cpu": 16.5405,
          "rss": 552.0
        },
        "Blood": {
          "wall": 26.84465,
          "cpu": 25.9595,
          "rss": 5626.0
        }
      },
      "sum": {
        "SlopLang": {
          "wall": 26.5529425,
          "cpu": 26.0995,
          "rss": 552.0
        },
        "Blood": {
          "wall": 49.72605849999999,
          "cpu": 49.078,
          "rss": 3380.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 27.2188835,
          "cpu": 25.264499999999998,
          "rss": 756.0
        },
        "Blood": {
          "wall": 43.711878999999996,
          "cpu": 41.5,
          "rss": 3378.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 41.811268999999996,
          "cpu": 41.513,
          "rss": 754.0
        },
        "Blood": {
          "wall": 50.6411305,
          "cpu": 49.899,
          "rss": 3584.0
        }
      },
      "regex": {
        "SlopLang": {
          "wall": 33.0432435,
          "cpu": 31.467,
          "rss": 548.0
        },
        "Blood": {
          "wall": 213.995723,
          "cpu": 212.0525,
          "rss": 3432.0
        }
      },
      "status404": {
        "SlopLang": {
          "wall": 14.027365,
          "cpu": 12.587,
          "rss": 548.0
        },
        "Blood": {
          "wall": 39.830281,
          "cpu": 38.349000000000004,
          "rss": 3372.0
        }
      },
      "name": {
        "SlopLang": {
          "wall": 36.992108,
          "cpu": 34.9725,
          "rss": 552.0
        },
        "Blood": {
          "wall": 43.718582,
          "cpu": 41.1555,
          "rss": 3858.0
        }
      },
      "sorted": {
        "SlopLang": {
          "wall": 37.715015,
          "cpu": 35.3575,
          "rss": 550.0
        },
        "Blood": {
          "wall": 43.258008000000004,
          "cpu": 40.9955,
          "rss": 3872.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 55.914666999999994,
          "cpu": 52.832,
          "rss": 654.0
        },
        "Blood": {
          "wall": 65.754497,
          "cpu": 62.3665,
          "rss": 3928.0
        }
      },
      "compact": {
        "SlopLang": {
          "wall": 42.072915,
          "cpu": 37.1445,
          "rss": 760.0
        },
        "Blood": {
          "wall": 88.86861999999999,
          "cpu": 78.958,
          "rss": 3740.0
        }
      },
      "entries": {
        "SlopLang": {
          "wall": 1.5042465,
          "cpu": 1.334,
          "rss": 736.0
        },
        "Blood": {
          "wall": 4.9021930000000005,
          "cpu": 4.638999999999999,
          "rss": 7484.0
        }
      }
    },
    "detail": {
      "literal": {
        "count": 92382,
        "rounds": 60,
        "sooner": 53,
        "wall": [
          0.8269746696817293,
          0.91492647260583
        ],
        "cpu": [
          0.885731151147254,
          0.9362348182880686
        ],
        "rss": [
          0.09649976318582638,
          0.10720332289687029
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "matching": {
        "count": 2551,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5116349418135827,
          0.6035808026415018
        ],
        "cpu": [
          0.7513112135606709,
          0.7757189329516553
        ],
        "rss": [
          0.12624471313070096,
          0.1396705038027034
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "lines": {
        "count": 3725,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5944538958125896,
          0.6630597588287067
        ],
        "cpu": [
          0.8457656983205016,
          0.8751245769640544
        ],
        "rss": [
          0.10465668673335962,
          0.11421205900697408
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "alternatives": {
        "count": 11594,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.6396769586992881,
          0.7260189267415514
        ],
        "cpu": [
          0.8751858474071186,
          0.9027278938013422
        ],
        "rss": [
          0.09836892958384656,
          0.10899315115271259
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "files": {
        "count": 3725,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.6807505975663721,
          0.8117151749800049
        ],
        "cpu": [
          0.7336380644750642,
          0.7680535516463983
        ],
        "rss": [
          0.12138028306898825,
          0.1431597089989504
        ],
        "tool": "lfind",
        "peer": "bgrep"
      },
      "paths": {
        "count": 395600,
        "rounds": 60,
        "sooner": 46,
        "wall": [
          0.8001528856130896,
          0.9517837970904843
        ],
        "cpu": [
          0.8577898412895427,
          0.903565772144721
        ],
        "rss": [
          0.11832065940718596,
          0.1395586399266669
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "jpg": {
        "count": 16000,
        "rounds": 60,
        "sooner": 47,
        "wall": [
          0.8196290504930089,
          0.9315253967156096
        ],
        "cpu": [
          0.8541286525426035,
          0.8850524820816641
        ],
        "rss": [
          0.1264744097707828,
          0.14865510586776962
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "links": {
        "count": 4000,
        "rounds": 60,
        "sooner": 53,
        "wall": [
          0.7924742278377107,
          0.9066074229387053
        ],
        "cpu": [
          0.8266601721424652,
          0.8666263817810851
        ],
        "rss": [
          0.12662722454030353,
          0.14799086751271334
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "default": {
        "count": 385040,
        "rounds": 60,
        "sooner": 46,
        "wall": [
          0.7964658739379488,
          0.9375792787994829
        ],
        "cpu": [
          0.8568402499094531,
          0.8937988635933686
        ],
        "rss": [
          0.12204815201601193,
          0.14343916057010136
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "unrestricted": {
        "count": 395600,
        "rounds": 60,
        "sooner": 40,
        "wall": [
          0.8546023707699684,
          1.0098108867338633
        ],
        "cpu": [
          0.855451639326376,
          0.8927411384214783
        ],
        "rss": [
          0.12323900256226522,
          0.14540205961657351
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "suffix": {
        "count": 13680,
        "rounds": 60,
        "sooner": 55,
        "wall": [
          0.8201604025093806,
          0.9144356872211663
        ],
        "cpu": [
          0.8326466484835341,
          0.8639081091727899
        ],
        "rss": [
          0.12798776442768442,
          0.14791707430023207
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "empty": {
        "count": 16400,
        "rounds": 60,
        "sooner": 40,
        "wall": [
          0.8667921278900061,
          0.992297441900247
        ],
        "cpu": [
          0.8756522257923252,
          0.9250627939240861
        ],
        "rss": [
          0.12469116614038142,
          0.14514444457423248
        ],
        "tool": "lfind",
        "peer": "bfd"
      },
      "apparent": {
        "count": 1,
        "rounds": 60,
        "sooner": 54,
        "wall": [
          0.7033675726247591,
          0.8569507095699258
        ],
        "cpu": [
          0.7839444938663997,
          0.8239883626570783
        ],
        "rss": [
          0.16641546681869207,
          0.19627143447966228
        ],
        "tool": "ldu",
        "peer": "bdu",
        "bytes": 73000241
      },
      "compressed": {
        "count": 11960,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3762906126638689,
          0.46907261738949757
        ],
        "cpu": [
          0.6218319749131492,
          0.6470844565931194
        ],
        "rss": [
          0.10133856700271428,
          0.11948728668297257
        ],
        "tool": "lgrep",
        "peer": "bgrep"
      },
      "sum": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.49917398622678805,
          0.5434948425156061
        ],
        "cpu": [
          0.5071739186737448,
          0.5402835957653583
        ],
        "rss": [
          0.17482617248245672,
          0.20299822747937132
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "first": {
        "count": 1000000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.5899739717672732,
          0.6459532142954083
        ],
        "cpu": [
          0.5932535478437732,
          0.6239928910334509
        ],
        "rss": [
          0.17893692775250714,
          0.21163467257981547
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "count": {
        "count": 997,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.7978788492999886,
          0.8547250117164557
        ],
        "cpu": [
          0.8002064520116754,
          0.8390744226908282
        ],
        "rss": [
          0.168944981882802,
          0.1976906085916839
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "regex": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.14818845157454888,
          0.15662275325503033
        ],
        "cpu": [
          0.14538608677117124,
          0.15163232280552877
        ],
        "rss": [
          0.16113233162079205,
          0.1873139926073333
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "status404": {
        "count": 200000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3322872002209273,
          0.358533674945009
        ],
        "cpu": [
          0.3195175989880595,
          0.33366781307657173
        ],
        "rss": [
          0.1725310278031479,
          0.20354545916467703
        ],
        "tool": "lfields",
        "peer": "bawk"
      },
      "name": {
        "count": 235000,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.8266020751116009,
          0.8758911224966963
        ],
        "cpu": [
          0.8350738955467559,
          0.8783016749044038
        ],
        "rss": [
          0.15349622268222024,
          0.17752089967175314
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "sorted": {
        "count": 235000,
        "rounds": 60,
        "sooner": 57,
        "wall": [
          0.8563026515636094,
          0.9349977804418176
        ],
        "cpu": [
          0.8558239864183066,
          0.8921379967299885
        ],
        "rss": [
          0.15122248921438333,
          0.1781066303796096
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "project": {
        "count": 156666,
        "rounds": 60,
        "sooner": 57,
        "wall": [
          0.8283413183898709,
          0.8823631411595547
        ],
        "cpu": [
          0.8301778696660759,
          0.8656654649721303
        ],
        "rss": [
          0.15043290097872983,
          0.17518709370866656
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "compact": {
        "count": 235000,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.4640810724342529,
          0.5106978470435295
        ],
        "cpu": [
          0.46046572361493787,
          0.48002855711950154
        ],
        "rss": [
          0.16542586910890053,
          0.19114790726545186
        ],
        "tool": "ljson",
        "peer": "bjq"
      },
      "entries": {
        "count": 1,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.3000441602152357,
          0.32138935171904204
        ],
        "cpu": [
          0.28553367904481697,
          0.2990504676462836
        ],
        "rss": [
          0.09806947335045878,
          0.1012704753323636
        ],
        "tool": "ljson",
        "peer": "bjq"
      }
    }
  },
  "bloodRevision": "01bd4902",
  "bloodHost": {
    "risks": [
      "cpu_pressure_over_5pct",
      "cpu_throttle_counter_increased",
      "gpu_throttle_observed",
      "io_pressure_over_5pct",
      "observer_over_10pct_of_one_core"
    ],
    "samples": 531,
    "acceptance": "NOT_RUN",
    "review": "review_conditions",
    "started": "2026-12-17T00:18:31.403344+00:00",
    "finished": "2026-12-17T00:27:20.180409+00:00"
  },
  "bloodThresholds": {
    "scores": {
      "two-late": {
        "SlopLang": {
          "wall": 9.8785925,
          "cpu": 9.660499999999999,
          "rss": 556.0
        },
        "Blood": {
          "wall": 15.408054499999999,
          "cpu": 15.1705,
          "rss": 3384.0
        },
        "Previous": {
          "wall": 10.389241,
          "cpu": 10.175,
          "rss": 554.0
        }
      },
      "two-early": {
        "SlopLang": {
          "wall": 8.522281,
          "cpu": 8.3245,
          "rss": 556.0
        },
        "Blood": {
          "wall": 14.096658,
          "cpu": 13.849,
          "rss": 3396.0
        },
        "Previous": {
          "wall": 9.247876999999999,
          "cpu": 9.0145,
          "rss": 656.0
        }
      },
      "four-late": {
        "SlopLang": {
          "wall": 12.126228,
          "cpu": 11.889,
          "rss": 556.0
        },
        "Blood": {
          "wall": 20.3344595,
          "cpu": 19.994500000000002,
          "rss": 3398.0
        },
        "Previous": {
          "wall": 12.857001499999999,
          "cpu": 12.600999999999999,
          "rss": 756.0
        }
      },
      "four-early": {
        "SlopLang": {
          "wall": 11.816379,
          "cpu": 11.5595,
          "rss": 756.0
        },
        "Blood": {
          "wall": 17.003278,
          "cpu": 16.6875,
          "rss": 3428.0
        },
        "Previous": {
          "wall": 12.353797499999999,
          "cpu": 12.076,
          "rss": 760.0
        }
      },
      "twelve-late": {
        "SlopLang": {
          "wall": 14.796314500000001,
          "cpu": 14.52,
          "rss": 554.0
        },
        "Blood": {
          "wall": 39.459194,
          "cpu": 39.102000000000004,
          "rss": 3388.0
        },
        "Previous": {
          "wall": 15.701616999999999,
          "cpu": 15.452,
          "rss": 556.0
        }
      },
      "twelve-early": {
        "SlopLang": {
          "wall": 15.095193,
          "cpu": 14.832,
          "rss": 554.0
        },
        "Blood": {
          "wall": 27.431477,
          "cpu": 27.0895,
          "rss": 3382.0
        },
        "Previous": {
          "wall": 15.444399,
          "cpu": 15.151,
          "rss": 544.0
        }
      },
      "same": {
        "SlopLang": {
          "wall": 13.531743500000001,
          "cpu": 13.274999999999999,
          "rss": 554.0
        },
        "Blood": {
          "wall": 39.7967345,
          "cpu": 39.4595,
          "rss": 3424.0
        },
        "Previous": {
          "wall": 13.888873499999999,
          "cpu": 13.628499999999999,
          "rss": 760.0
        }
      },
      "ordered": {
        "SlopLang": {
          "wall": 18.0829755,
          "cpu": 17.8395,
          "rss": 756.0
        },
        "Blood": {
          "wall": 41.0623935,
          "cpu": 40.7115,
          "rss": 3416.0
        },
        "Previous": {
          "wall": 18.813758,
          "cpu": 18.531,
          "rss": 756.0
        }
      },
      "reversed": {
        "SlopLang": {
          "wall": 18.061521499999998,
          "cpu": 17.7955,
          "rss": 758.0
        },
        "Blood": {
          "wall": 42.857428999999996,
          "cpu": 42.515,
          "rss": 3388.0
        },
        "Previous": {
          "wall": 19.281537,
          "cpu": 18.94,
          "rss": 758.0
        }
      },
      "repeated": {
        "SlopLang": {
          "wall": 13.018357,
          "cpu": 12.7655,
          "rss": 554.0
        },
        "Blood": {
          "wall": 23.576102499999998,
          "cpu": 23.2525,
          "rss": 3400.0
        },
        "Previous": {
          "wall": 13.87034,
          "cpu": 13.643,
          "rss": 556.0
        }
      },
      "above": {
        "SlopLang": {
          "wall": 15.4263275,
          "cpu": 14.9485,
          "rss": 758.0
        },
        "Blood": {
          "wall": 21.4015935,
          "cpu": 21.139499999999998,
          "rss": 3388.0
        },
        "Previous": {
          "wall": 17.6024715,
          "cpu": 16.8645,
          "rss": 556.0
        }
      },
      "forward": {
        "SlopLang": {
          "wall": 13.5749,
          "cpu": 13.1005,
          "rss": 760.0
        },
        "Blood": {
          "wall": 14.901792499999999,
          "cpu": 14.501000000000001,
          "rss": 3394.0
        },
        "Previous": {
          "wall": 15.8765385,
          "cpu": 15.277999999999999,
          "rss": 758.0
        }
      },
      "fractions": {
        "SlopLang": {
          "wall": 11.6384545,
          "cpu": 11.114999999999998,
          "rss": 554.0
        },
        "Blood": {
          "wall": 18.329511,
          "cpu": 18.0765,
          "rss": 3496.0
        },
        "Previous": {
          "wall": 12.1158305,
          "cpu": 11.611,
          "rss": 654.0
        }
      },
      "ascending": {
        "SlopLang": {
          "wall": 11.160062,
          "cpu": 10.633,
          "rss": 756.0
        },
        "Blood": {
          "wall": 20.3859565,
          "cpu": 20.082,
          "rss": 3592.0
        },
        "Previous": {
          "wall": 12.412203,
          "cpu": 11.9055,
          "rss": 756.0
        }
      },
      "negative": {
        "SlopLang": {
          "wall": 8.567637000000001,
          "cpu": 7.9305,
          "rss": 556.0
        },
        "Blood": {
          "wall": 26.533237,
          "cpu": 26.171,
          "rss": 3610.0
        },
        "Previous": {
          "wall": 11.876039,
          "cpu": 10.907,
          "rss": 552.0
        }
      },
      "mean": {
        "SlopLang": {
          "wall": 17.8825675,
          "cpu": 17.6405,
          "rss": 756.0
        },
        "Blood": {
          "wall": 29.7100785,
          "cpu": 29.406,
          "rss": 3410.0
        },
        "Previous": {
          "wall": 18.5699135,
          "cpu": 18.2755,
          "rss": 756.0
        }
      },
      "sparse": {
        "SlopLang": {
          "wall": 7.512321,
          "cpu": 7.324,
          "rss": 556.0
        },
        "Blood": {
          "wall": 11.748785999999999,
          "cpu": 11.512,
          "rss": 3398.0
        },
        "Previous": {
          "wall": 7.3226645,
          "cpu": 7.1425,
          "rss": 656.0
        }
      },
      "dense": {
        "SlopLang": {
          "wall": 9.7368785,
          "cpu": 9.507,
          "rss": 758.0
        },
        "Blood": {
          "wall": 19.305148,
          "cpu": 19.036,
          "rss": 3376.0
        },
        "Previous": {
          "wall": 9.7568235,
          "cpu": 9.530999999999999,
          "rss": 656.0
        }
      },
      "interior": {
        "SlopLang": {
          "wall": 7.66539,
          "cpu": 7.4559999999999995,
          "rss": 756.0
        },
        "Blood": {
          "wall": 8.7936245,
          "cpu": 8.5945,
          "rss": 3384.0
        },
        "Previous": {
          "wall": 7.634442,
          "cpu": 7.4305,
          "rss": 756.0
        }
      },
      "rotated": {
        "SlopLang": {
          "wall": 8.1417105,
          "cpu": 7.9254999999999995,
          "rss": 756.0
        },
        "Blood": {
          "wall": 13.321208500000001,
          "cpu": 13.025500000000001,
          "rss": 3390.0
        },
        "Previous": {
          "wall": 8.238412,
          "cpu": 8.0095,
          "rss": 554.0
        }
      },
      "single": {
        "SlopLang": {
          "wall": 9.01097,
          "cpu": 8.3705,
          "rss": 656.0
        },
        "Blood": {
          "wall": 12.147682,
          "cpu": 11.912500000000001,
          "rss": 3378.0
        },
        "Previous": {
          "wall": 14.6622015,
          "cpu": 14.066500000000001,
          "rss": 556.0
        }
      },
      "late": {
        "SlopLang": {
          "wall": 16.516993,
          "cpu": 15.498,
          "rss": 556.0
        },
        "Blood": {
          "wall": 39.8617345,
          "cpu": 39.1755,
          "rss": 3390.0
        },
        "Previous": {
          "wall": 44.8568525,
          "cpu": 43.32,
          "rss": 756.0
        }
      },
      "narrow": {
        "SlopLang": {
          "wall": 8.468149,
          "cpu": 8.1305,
          "rss": 758.0
        },
        "Blood": {
          "wall": 11.911353,
          "cpu": 11.671,
          "rss": 3376.0
        },
        "Previous": {
          "wall": 9.533845,
          "cpu": 9.2065,
          "rss": 756.0
        }
      },
      "broad": {
        "SlopLang": {
          "wall": 13.4355735,
          "cpu": 12.1085,
          "rss": 556.0
        },
        "Blood": {
          "wall": 20.323698,
          "cpu": 19.878,
          "rss": 3584.0
        },
        "Previous": {
          "wall": 13.5617065,
          "cpu": 12.2235,
          "rss": 758.0
        }
      },
      "stronger": {
        "SlopLang": {
          "wall": 15.67265,
          "cpu": 15.349,
          "rss": 658.0
        },
        "Blood": {
          "wall": 51.245911,
          "cpu": 50.832,
          "rss": 3570.0
        },
        "Previous": {
          "wall": 27.3322815,
          "cpu": 26.866999999999997,
          "rss": 556.0
        }
      },
      "weaker": {
        "SlopLang": {
          "wall": 13.402762,
          "cpu": 13.006,
          "rss": 760.0
        },
        "Blood": {
          "wall": 34.221481999999995,
          "cpu": 33.86,
          "rss": 3598.0
        },
        "Previous": {
          "wall": 25.573030000000003,
          "cpu": 25.1245,
          "rss": 756.0
        }
      },
      "apart": {
        "SlopLang": {
          "wall": 23.245157499999998,
          "cpu": 22.791,
          "rss": 758.0
        },
        "Blood": {
          "wall": 48.155853,
          "cpu": 47.7655,
          "rss": 3596.0
        },
        "Previous": {
          "wall": 26.6336495,
          "cpu": 26.154,
          "rss": 554.0
        }
      },
      "run": {
        "SlopLang": {
          "wall": 8.650885500000001,
          "cpu": 7.9715,
          "rss": 760.0
        },
        "Blood": {
          "wall": 26.028499500000002,
          "cpu": 25.703000000000003,
          "rss": 3574.0
        },
        "Previous": {
          "wall": 17.85178,
          "cpu": 16.9465,
          "rss": 758.0
        }
      }
    },
    "detail": {
      "two-late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6299273063684486,
          0.6648687730249285
        ],
        "cpu": [
          0.6268057872991138,
          0.6632764981475797
        ],
        "rss": [
          0.16810282408280985,
          0.21273196280735662
        ],
        "rows": 393216,
        "bytes": 2663856
      },
      "two-early": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5914386884885056,
          0.6184004258174383
        ],
        "cpu": [
          0.5880863073360783,
          0.6147808158854002
        ],
        "rss": [
          0.16474966025117266,
          0.20571799761328263
        ],
        "rows": 393216,
        "bytes": 2663856
      },
      "four-late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5700199390956046,
          0.6104283887548008
        ],
        "cpu": [
          0.5697775123798864,
          0.6080836222682913
        ],
        "rss": [
          0.16364544453256805,
          0.2075342348719137
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "four-early": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6716971179938261,
          0.7097378180543038
        ],
        "cpu": [
          0.6703677698345317,
          0.706564811474321
        ],
        "rss": [
          0.1687480854490092,
          0.21373371707039313
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "twelve-late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3635468187367652,
          0.39102321527792183
        ],
        "cpu": [
          0.3606163985258365,
          0.38862825054659056
        ],
        "rss": [
          0.16248993859148086,
          0.20988032338244283
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "twelve-early": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5223182651830838,
          0.576013213743559
        ],
        "cpu": [
          0.5161721247417739,
          0.5741679205873574
        ],
        "rss": [
          0.16684691747514774,
          0.2151511079305148
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "same": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3185801453645512,
          0.3483354873213112
        ],
        "cpu": [
          0.31417526572705035,
          0.34327696208402897
        ],
        "rss": [
          0.16309395879395236,
          0.20743877569747038
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "ordered": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.42491356327358143,
          0.4474320304258738
        ],
        "cpu": [
          0.42316540785697565,
          0.44554816884608045
        ],
        "rss": [
          0.1695606444965441,
          0.20864387960114364
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "reversed": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3882365454368807,
          0.4436858653897226
        ],
        "cpu": [
          0.3903756945462232,
          0.43841113027727263
        ],
        "rss": [
          0.17395998747409405,
          0.21540201315866642
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "repeated": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5124006894427765,
          0.5896556386342712
        ],
        "cpu": [
          0.5195508349102105,
          0.5854584959978308
        ],
        "rss": [
          0.16060263844843164,
          0.2010282351597744
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "above": {
        "count": 93120,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6974755712837856,
          0.7675010321804445
        ],
        "cpu": [
          0.6791212857962545,
          0.7359751508882899
        ],
        "rss": [
          0.1704477082844343,
          0.21605498754305805
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "forward": {
        "count": 93120,
        "rounds": 30,
        "sooner": 26,
        "wall": [
          0.8618288669616897,
          0.9711178858019849
        ],
        "cpu": [
          0.8758492339513909,
          0.9422874488303169
        ],
        "rss": [
          0.1711839407242246,
          0.21401477622499235
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "fractions": {
        "count": 31163,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6103066453203649,
          0.6493949606273791
        ],
        "cpu": [
          0.5936246934631488,
          0.6262023557164954
        ],
        "rss": [
          0.15896880212578454,
          0.20376774109770318
        ],
        "rows": 131072,
        "bytes": 4920810
      },
      "ascending": {
        "count": 31163,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5135920358897264,
          0.5635541217224701
        ],
        "cpu": [
          0.5168390604795525,
          0.5489691848030547
        ],
        "rss": [
          0.16196644022052817,
          0.20284404088184818
        ],
        "rows": 131072,
        "bytes": 4920810
      },
      "negative": {
        "count": 75981,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.30988663497192637,
          0.33837001412078827
        ],
        "cpu": [
          0.28576337221674464,
          0.3078586284058258
        ],
        "rss": [
          0.15955272469411727,
          0.20307458828606792
        ],
        "rows": 131072,
        "bytes": 4920810
      },
      "mean": {
        "count": 173,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5631761934924112,
          0.6213520182399112
        ],
        "cpu": [
          0.5612055731097667,
          0.6161568262468532
        ],
        "rss": [
          0.17005857284570522,
          0.2078564635808184
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "sparse": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6159811961787504,
          0.6545353827184686
        ],
        "cpu": [
          0.6127278622531933,
          0.6517790011524952
        ],
        "rss": [
          0.16355452355937833,
          0.21060491569988593
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "dense": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.46906403886884407,
          0.5179624966884592
        ],
        "cpu": [
          0.466073039867377,
          0.5155208274288273
        ],
        "rss": [
          0.16881765714790004,
          0.21540431465384702
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "interior": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7252341279713023,
          0.8942941321322244
        ],
        "cpu": [
          0.8024414822928079,
          0.8904967075126804
        ],
        "rss": [
          0.17084659554004092,
          0.22035615809630207
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "rotated": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5795120560412437,
          0.6294418439578819
        ],
        "cpu": [
          0.5905739033152739,
          0.6248897815268659
        ],
        "rss": [
          0.17211562798993169,
          0.21732968416706586
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "single": {
        "count": 93120,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7258702404044143,
          0.8027444858290267
        ],
        "cpu": [
          0.6995029846903666,
          0.7786156666552915
        ],
        "rss": [
          0.16778855331189935,
          0.21250290990688409
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "late": {
        "count": 93216,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3946010369538164,
          0.44268404593797867
        ],
        "cpu": [
          0.37830693825322426,
          0.4183848070761682
        ],
        "rss": [
          0.16777411525280353,
          0.20650956159236308
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "narrow": {
        "count": 1170,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6947911164538977,
          0.7489463436736268
        ],
        "cpu": [
          0.6853463518747659,
          0.7410971969392838
        ],
        "rss": [
          0.1769413315480781,
          0.2195473577706222
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "broad": {
        "count": 47770,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.63597768786468,
          0.6830577696195754
        ],
        "cpu": [
          0.5875263369043356,
          0.6404281112071483
        ],
        "rss": [
          0.1603636523312184,
          0.20048717823031198
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "stronger": {
        "count": 9024,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2892124560774883,
          0.32246841272518095
        ],
        "cpu": [
          0.2840734591938971,
          0.3183488206146099
        ],
        "rss": [
          0.16634759375980002,
          0.20490867769552373
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "weaker": {
        "count": 20304,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3806449221926491,
          0.422486333626743
        ],
        "cpu": [
          0.37362076334564365,
          0.41256454682454125
        ],
        "rss": [
          0.16377193509568516,
          0.20469028316649096
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "apart": {
        "count": 9024,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4586885871152559,
          0.5053918580302135
        ],
        "cpu": [
          0.4516934273274984,
          0.4980528972754874
        ],
        "rss": [
          0.16430341953387853,
          0.2061388887865834
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "run": {
        "count": 57689,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3188175948721338,
          0.33977486923182754
        ],
        "cpu": [
          0.3029345322033631,
          0.31966104909763843
        ],
        "rss": [
          0.16666849581361398,
          0.20950759842373842
        ],
        "rows": 131072,
        "bytes": 4920810
      }
    }
  },
  "bloodFieldPairs": {
    "scores": {
      "two-late": {
        "SlopLang": {
          "wall": 10.859446,
          "cpu": 10.591999999999999,
          "rss": 556.0
        },
        "Blood": {
          "wall": 15.6610035,
          "cpu": 15.3705,
          "rss": 3386.0
        },
        "Previous": {
          "wall": 16.9918625,
          "cpu": 16.514499999999998,
          "rss": 556.0
        },
        "Scan": {
          "wall": 11.3397305,
          "cpu": 11.0185,
          "rss": 654.0
        }
      },
      "two-early": {
        "SlopLang": {
          "wall": 9.9572155,
          "cpu": 9.5735,
          "rss": 556.0
        },
        "Blood": {
          "wall": 15.3923215,
          "cpu": 15.0785,
          "rss": 3370.0
        },
        "Previous": {
          "wall": 11.501248499999999,
          "cpu": 11.312,
          "rss": 548.0
        },
        "Scan": {
          "wall": 10.0053935,
          "cpu": 9.728,
          "rss": 656.0
        }
      },
      "four-late": {
        "SlopLang": {
          "wall": 14.014026000000001,
          "cpu": 13.733,
          "rss": 762.0
        },
        "Blood": {
          "wall": 21.720109,
          "cpu": 21.347,
          "rss": 3376.0
        },
        "Previous": {
          "wall": 25.1980205,
          "cpu": 24.8375,
          "rss": 656.0
        },
        "Scan": {
          "wall": 14.648005999999999,
          "cpu": 14.3295,
          "rss": 760.0
        }
      },
      "four-early": {
        "SlopLang": {
          "wall": 12.8680165,
          "cpu": 12.6165,
          "rss": 552.0
        },
        "Blood": {
          "wall": 18.0488285,
          "cpu": 17.7185,
          "rss": 3402.0
        },
        "Previous": {
          "wall": 15.764441999999999,
          "cpu": 15.453,
          "rss": 556.0
        },
        "Scan": {
          "wall": 13.235331,
          "cpu": 12.953,
          "rss": 550.0
        }
      },
      "twelve-late": {
        "SlopLang": {
          "wall": 16.3000275,
          "cpu": 16.0235,
          "rss": 764.0
        },
        "Blood": {
          "wall": 42.501526999999996,
          "cpu": 42.1035,
          "rss": 3390.0
        },
        "Previous": {
          "wall": 45.880194,
          "cpu": 45.453500000000005,
          "rss": 760.0
        },
        "Scan": {
          "wall": 16.208081,
          "cpu": 15.7945,
          "rss": 554.0
        }
      },
      "twelve-early": {
        "SlopLang": {
          "wall": 15.264108499999999,
          "cpu": 14.925,
          "rss": 552.0
        },
        "Blood": {
          "wall": 27.147418000000002,
          "cpu": 26.8395,
          "rss": 3394.0
        },
        "Previous": {
          "wall": 18.498763,
          "cpu": 18.142,
          "rss": 756.0
        },
        "Scan": {
          "wall": 15.617915,
          "cpu": 15.327,
          "rss": 762.0
        }
      },
      "same": {
        "SlopLang": {
          "wall": 14.1106485,
          "cpu": 13.889,
          "rss": 556.0
        },
        "Blood": {
          "wall": 42.8705175,
          "cpu": 42.394499999999994,
          "rss": 3400.0
        },
        "Previous": {
          "wall": 45.269611,
          "cpu": 44.827,
          "rss": 534.0
        },
        "Scan": {
          "wall": 14.31628,
          "cpu": 13.988,
          "rss": 546.0
        }
      },
      "ordered": {
        "SlopLang": {
          "wall": 19.034841999999998,
          "cpu": 18.715,
          "rss": 656.0
        },
        "Blood": {
          "wall": 42.9719805,
          "cpu": 42.538,
          "rss": 3376.0
        },
        "Previous": {
          "wall": 19.647123999999998,
          "cpu": 19.268,
          "rss": 756.0
        },
        "Scan": {
          "wall": 19.594042,
          "cpu": 19.2565,
          "rss": 762.0
        }
      },
      "reversed": {
        "SlopLang": {
          "wall": 19.947618499999997,
          "cpu": 19.615000000000002,
          "rss": 554.0
        },
        "Blood": {
          "wall": 44.484989,
          "cpu": 44.041,
          "rss": 3394.0
        },
        "Previous": {
          "wall": 47.998245,
          "cpu": 47.5845,
          "rss": 756.0
        },
        "Scan": {
          "wall": 20.4580495,
          "cpu": 20.106,
          "rss": 762.0
        }
      },
      "repeated": {
        "SlopLang": {
          "wall": 13.9649785,
          "cpu": 13.747,
          "rss": 656.0
        },
        "Blood": {
          "wall": 24.333275999999998,
          "cpu": 23.5465,
          "rss": 3412.0
        },
        "Previous": {
          "wall": 26.8077135,
          "cpu": 26.3855,
          "rss": 556.0
        },
        "Scan": {
          "wall": 14.9227305,
          "cpu": 14.6845,
          "rss": 554.0
        }
      },
      "above": {
        "SlopLang": {
          "wall": 19.080265500000003,
          "cpu": 16.9585,
          "rss": 552.0
        },
        "Blood": {
          "wall": 24.0071845,
          "cpu": 22.296,
          "rss": 3384.0
        },
        "Previous": {
          "wall": 31.584171500000004,
          "cpu": 29.252000000000002,
          "rss": 554.0
        },
        "Scan": {
          "wall": 23.200685999999997,
          "cpu": 21.3435,
          "rss": 550.0
        }
      },
      "forward": {
        "SlopLang": {
          "wall": 18.0526335,
          "cpu": 16.0955,
          "rss": 550.0
        },
        "Blood": {
          "wall": 17.0988955,
          "cpu": 15.0305,
          "rss": 3392.0
        },
        "Previous": {
          "wall": 21.4510915,
          "cpu": 19.6545,
          "rss": 556.0
        },
        "Scan": {
          "wall": 20.5947195,
          "cpu": 19.240499999999997,
          "rss": 762.0
        }
      },
      "fractions": {
        "SlopLang": {
          "wall": 13.2281105,
          "cpu": 12.233,
          "rss": 762.0
        },
        "Blood": {
          "wall": 20.970906499999998,
          "cpu": 19.5425,
          "rss": 3590.0
        },
        "Previous": {
          "wall": 15.6316585,
          "cpu": 13.764,
          "rss": 760.0
        },
        "Scan": {
          "wall": 12.5870685,
          "cpu": 11.5175,
          "rss": 756.0
        }
      },
      "ascending": {
        "SlopLang": {
          "wall": 13.32264,
          "cpu": 12.3045,
          "rss": 556.0
        },
        "Blood": {
          "wall": 21.669318,
          "cpu": 20.299,
          "rss": 3594.0
        },
        "Previous": {
          "wall": 12.967804000000001,
          "cpu": 11.838999999999999,
          "rss": 756.0
        },
        "Scan": {
          "wall": 13.358795,
          "cpu": 12.3325,
          "rss": 758.0
        }
      },
      "negative": {
        "SlopLang": {
          "wall": 14.303118,
          "cpu": 12.128499999999999,
          "rss": 760.0
        },
        "Blood": {
          "wall": 32.3861355,
          "cpu": 29.141,
          "rss": 3596.0
        },
        "Previous": {
          "wall": 16.1530835,
          "cpu": 13.8935,
          "rss": 556.0
        },
        "Scan": {
          "wall": 14.4242735,
          "cpu": 11.936,
          "rss": 762.0
        }
      },
      "mean": {
        "SlopLang": {
          "wall": 19.884153,
          "cpu": 19.555,
          "rss": 554.0
        },
        "Blood": {
          "wall": 31.961917999999997,
          "cpu": 31.526000000000003,
          "rss": 3606.0
        },
        "Previous": {
          "wall": 29.822221,
          "cpu": 29.37,
          "rss": 756.0
        },
        "Scan": {
          "wall": 20.838299499999998,
          "cpu": 20.447,
          "rss": 550.0
        }
      },
      "sparse": {
        "SlopLang": {
          "wall": 7.330516,
          "cpu": 7.112,
          "rss": 548.0
        },
        "Blood": {
          "wall": 12.1170795,
          "cpu": 11.846,
          "rss": 3394.0
        },
        "Previous": {
          "wall": 18.987447500000002,
          "cpu": 18.674500000000002,
          "rss": 756.0
        },
        "Scan": {
          "wall": 7.401572,
          "cpu": 7.106,
          "rss": 756.0
        }
      },
      "dense": {
        "SlopLang": {
          "wall": 10.507616500000001,
          "cpu": 10.2575,
          "rss": 760.0
        },
        "Blood": {
          "wall": 21.2174185,
          "cpu": 20.9565,
          "rss": 3374.0
        },
        "Previous": {
          "wall": 17.5196045,
          "cpu": 17.168999999999997,
          "rss": 544.0
        },
        "Scan": {
          "wall": 9.999785,
          "cpu": 9.7515,
          "rss": 760.0
        }
      },
      "interior": {
        "SlopLang": {
          "wall": 7.9840205,
          "cpu": 7.7225,
          "rss": 556.0
        },
        "Blood": {
          "wall": 8.8365905,
          "cpu": 8.568,
          "rss": 3394.0
        },
        "Previous": {
          "wall": 8.4758775,
          "cpu": 8.219000000000001,
          "rss": 760.0
        },
        "Scan": {
          "wall": 8.152336,
          "cpu": 7.955,
          "rss": 556.0
        }
      },
      "rotated": {
        "SlopLang": {
          "wall": 8.3062235,
          "cpu": 8.035,
          "rss": 762.0
        },
        "Blood": {
          "wall": 13.259094999999999,
          "cpu": 13.0085,
          "rss": 3386.0
        },
        "Previous": {
          "wall": 18.333239,
          "cpu": 17.963,
          "rss": 656.0
        },
        "Scan": {
          "wall": 8.446275,
          "cpu": 7.999499999999999,
          "rss": 756.0
        }
      }
    },
    "detail": {
      "two-late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6740893264909679,
          0.7207026341924015
        ],
        "cpu": [
          0.6663284950768219,
          0.7212699345436364
        ],
        "rss": [
          0.16644282229659335,
          0.20973646027793705
        ],
        "rows": 393216,
        "bytes": 2663856
      },
      "two-early": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6184004792147358,
          0.6952815740163897
        ],
        "cpu": [
          0.615414653566005,
          0.6889651185079535
        ],
        "rss": [
          0.16660096598317525,
          0.21054375392892
        ],
        "rows": 393216,
        "bytes": 2663856
      },
      "four-late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5618877537578809,
          0.6813094575462921
        ],
        "cpu": [
          0.5677529224490245,
          0.6787185515470966
        ],
        "rss": [
          0.1713381452264856,
          0.22164354172004588
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "four-early": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6874599315349932,
          0.7428710598004571
        ],
        "cpu": [
          0.6841897364300483,
          0.7404878232775554
        ],
        "rss": [
          0.16189978741999006,
          0.21021818437526954
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "twelve-late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3587276796734623,
          0.41127289584132865
        ],
        "cpu": [
          0.36073354389291057,
          0.40982745465220227
        ],
        "rss": [
          0.17814551680460264,
          0.22516446990299588
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "twelve-early": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5530359391837515,
          0.5942294402473085
        ],
        "cpu": [
          0.5521726106208583,
          0.5907515097414902
        ],
        "rss": [
          0.16431793777779127,
          0.209415240738547
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "same": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.29889293437153946,
          0.36722803867448095
        ],
        "cpu": [
          0.28359464631837156,
          0.3621875468756068
        ],
        "rss": [
          0.16505731023228443,
          0.20815241265913328
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "ordered": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.41497594900211515,
          0.48057222707507674
        ],
        "cpu": [
          0.4173166849408557,
          0.4818259284111474
        ],
        "rss": [
          0.16757982143214142,
          0.2153177791711093
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "reversed": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.42955345516871984,
          0.4657863019411977
        ],
        "cpu": [
          0.4295197343706646,
          0.46518534670670236
        ],
        "rss": [
          0.1634069655609463,
          0.21084545035963329
        ],
        "rows": 393216,
        "bytes": 15982992
      },
      "repeated": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5628902348947126,
          0.6182976190830933
        ],
        "cpu": [
          0.5630504261300131,
          0.6144851664046709
        ],
        "rss": [
          0.16463828190336519,
          0.2129142295931123
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "above": {
        "count": 93120,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7297612134151514,
          0.8307375678358759
        ],
        "cpu": [
          0.7430279184584164,
          0.8077306933679177
        ],
        "rss": [
          0.16597330748036146,
          0.2062966060005776
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "forward": {
        "count": 93120,
        "rounds": 30,
        "sooner": 9,
        "wall": [
          0.9684347692715212,
          1.1231376165020508
        ],
        "cpu": [
          1.0028537943005515,
          1.135467062403172
        ],
        "rss": [
          0.16421509473522297,
          0.2061667469604818
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "fractions": {
        "count": 31163,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5749163885721568,
          0.680013919813476
        ],
        "cpu": [
          0.5994178403352908,
          0.6658864825899092
        ],
        "rss": [
          0.1734010838652577,
          0.21536411033804473
        ],
        "rows": 131072,
        "bytes": 4920810
      },
      "ascending": {
        "count": 31163,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5894945441047875,
          0.6285557701257964
        ],
        "cpu": [
          0.574796050526085,
          0.6115661455749513
        ],
        "rss": [
          0.1577579240885116,
          0.2006675590476833
        ],
        "rows": 131072,
        "bytes": 4920810
      },
      "negative": {
        "count": 75981,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.4306495417964536,
          0.5688388149919136
        ],
        "cpu": [
          0.40079188146625394,
          0.4454266633277828
        ],
        "rss": [
          0.17511270177956634,
          0.21284645372434938
        ],
        "rows": 131072,
        "bytes": 4920810
      },
      "mean": {
        "count": 173,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5864909811470909,
          0.6351493506823693
        ],
        "cpu": [
          0.5848280854768926,
          0.6326403748767807
        ],
        "rss": [
          0.15791843858061255,
          0.2015191872430684
        ],
        "rows": 393216,
        "bytes": 5327520
      },
      "sparse": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5975242777249998,
          0.6416605830073215
        ],
        "cpu": [
          0.5939050576933306,
          0.6414775589838879
        ],
        "rss": [
          0.15669411213806508,
          0.19579086495374343
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "dense": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4806234359176346,
          0.5181465719669253
        ],
        "cpu": [
          0.4777707710601313,
          0.5148601605342297
        ],
        "rss": [
          0.17488524544546477,
          0.21613694736703118
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "interior": {
        "count": 1,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8720623670530125,
          0.9440049012603599
        ],
        "cpu": [
          0.8675593065449336,
          0.9408853729908422
        ],
        "rss": [
          0.1680687589958134,
          0.2086001415964564
        ],
        "rows": 98304,
        "bytes": 12184634
      },
      "rotated": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.605923967657334,
          0.6593753169058487
        ],
        "cpu": [
          0.6053166167571299,
          0.654127202446735
        ],
        "rss": [
          0.18362643843790208,
          0.22481092673587122
        ],
        "rows": 98304,
        "bytes": 12184634
      }
    }
  },
  "bloodWords": {
    "scores": {
      "first": {
        "SlopLang": {
          "wall": 7.0128195,
          "cpu": 6.2945,
          "rss": 554.0
        },
        "Blood": {
          "wall": 8.830972,
          "cpu": 8.472,
          "rss": 3382.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 19.0815215,
          "cpu": 17.6055,
          "rss": 554.0
        },
        "Blood": {
          "wall": 21.5132325,
          "cpu": 21.069,
          "rss": 3394.0
        }
      },
      "bytes": {
        "SlopLang": {
          "wall": 8.073924,
          "cpu": 7.8095,
          "rss": 656.0
        },
        "Blood": {
          "wall": 9.404286,
          "cpu": 9.1295,
          "rss": 3384.0
        }
      },
      "status": {
        "SlopLang": {
          "wall": 9.7347055,
          "cpu": 8.93,
          "rss": 554.0
        },
        "Blood": {
          "wall": 34.85733449999999,
          "cpu": 34.5625,
          "rss": 3592.0
        }
      },
      "filter": {
        "SlopLang": {
          "wall": 2.935271,
          "cpu": 2.6965,
          "rss": 548.0
        },
        "Blood": {
          "wall": 6.5520914999999995,
          "cpu": 6.359,
          "rss": 3384.0
        }
      },
      "errors": {
        "SlopLang": {
          "wall": 10.4923605,
          "cpu": 10.2605,
          "rss": 552.0
        },
        "Blood": {
          "wall": 11.5166085,
          "cpu": 11.3135,
          "rss": 3386.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 8.212368000000001,
          "cpu": 7.9795,
          "rss": 544.0
        },
        "Blood": {
          "wall": 10.476480500000001,
          "cpu": 10.245999999999999,
          "rss": 3590.0
        }
      },
      "missing": {
        "SlopLang": {
          "wall": 5.4522785,
          "cpu": 5.1385000000000005,
          "rss": 656.0
        },
        "Blood": {
          "wall": 7.5312755,
          "cpu": 7.373,
          "rss": 3380.0
        }
      },
      "ragged": {
        "SlopLang": {
          "wall": 9.5296775,
          "cpu": 8.967500000000001,
          "rss": 554.0
        },
        "Blood": {
          "wall": 15.053577,
          "cpu": 14.8195,
          "rss": 3374.0
        }
      },
      "late": {
        "SlopLang": {
          "wall": 13.503682,
          "cpu": 13.239999999999998,
          "rss": 556.0
        },
        "Blood": {
          "wall": 18.519168999999998,
          "cpu": 18.249000000000002,
          "rss": 3424.0
        }
      },
      "reverse": {
        "SlopLang": {
          "wall": 15.666258500000001,
          "cpu": 15.052,
          "rss": 656.0
        },
        "Blood": {
          "wall": 21.2099635,
          "cpu": 20.9585,
          "rss": 3400.0
        }
      },
      "pair": {
        "SlopLang": {
          "wall": 13.716858,
          "cpu": 13.5235,
          "rss": 556.0
        },
        "Blood": {
          "wall": 15.834162,
          "cpu": 15.576,
          "rss": 3380.0
        }
      },
      "sparse": {
        "SlopLang": {
          "wall": 6.0252955,
          "cpu": 5.817,
          "rss": 764.0
        },
        "Blood": {
          "wall": 25.6412775,
          "cpu": 25.405,
          "rss": 3384.0
        }
      },
      "payload": {
        "SlopLang": {
          "wall": 8.3053195,
          "cpu": 8.1045,
          "rss": 756.0
        },
        "Blood": {
          "wall": 25.524794,
          "cpu": 25.275,
          "rss": 3624.0
        }
      },
      "tail": {
        "SlopLang": {
          "wall": 8.828727,
          "cpu": 8.5145,
          "rss": 556.0
        },
        "Blood": {
          "wall": 25.346011500000003,
          "cpu": 24.911,
          "rss": 3372.0
        }
      }
    },
    "detail": {
      "first": {
        "count": 180000,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7725036335472715,
          0.875949117116678
        ],
        "cpu": [
          0.7308080051591886,
          0.7493166125759154
        ],
        "rss": [
          0.1691455593310386,
          0.20707277542930716
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "project": {
        "count": 180000,
        "rounds": 30,
        "sooner": 27,
        "wall": [
          0.8557425255516148,
          0.9382892865867155
        ],
        "cpu": [
          0.8186847589097482,
          0.8691368364942275
        ],
        "rss": [
          0.1636213381233053,
          0.2033021910733575
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "bytes": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8267256818646299,
          0.9725956689208625
        ],
        "cpu": [
          0.841979125985124,
          0.8707925249287437
        ],
        "rss": [
          0.1683028988699019,
          0.2139346961398751
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "status": {
        "count": 32727,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.27392757185457467,
          0.3228785781974862
        ],
        "cpu": [
          0.2542630675217859,
          0.26656684395989294
        ],
        "rss": [
          0.1626086268481649,
          0.19777196163007887
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "filter": {
        "count": 4390,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.42065859053993765,
          0.46229810590506737
        ],
        "cpu": [
          0.40743631016606957,
          0.4412924728288909
        ],
        "rss": [
          0.1623412939743835,
          0.20041141508370366
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "errors": {
        "count": 1,
        "rounds": 30,
        "sooner": 27,
        "wall": [
          0.8919093177614619,
          0.9524140217561695
        ],
        "cpu": [
          0.8885989714679975,
          0.9359217035653818
        ],
        "rss": [
          0.16612889298231845,
          0.20596642548599453
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "count": {
        "count": 157,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7687329990189575,
          0.870725240011672
        ],
        "cpu": [
          0.7609265748912126,
          0.8062211513474257
        ],
        "rss": [
          0.15641377970456807,
          0.19336625467471322
        ],
        "rows": 180000,
        "bytes": 13228570
      },
      "missing": {
        "count": 43637,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7094992312095401,
          0.7860473643717694
        ],
        "cpu": [
          0.6865057411674638,
          0.7531265238222857
        ],
        "rss": [
          0.17184795197852698,
          0.2121507171049451
        ],
        "rows": 120000,
        "bytes": 6256668
      },
      "ragged": {
        "count": 120000,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6262953185013213,
          0.7075659338050243
        ],
        "cpu": [
          0.5937671435510916,
          0.6341132607682595
        ],
        "rss": [
          0.1666491258708238,
          0.20705186289436994
        ],
        "rows": 120000,
        "bytes": 6256668
      },
      "late": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6888819504797423,
          0.7474100182193973
        ],
        "cpu": [
          0.696256032394085,
          0.7487647692836927
        ],
        "rss": [
          0.1656385729916949,
          0.20337945613289465
        ],
        "rows": 45000,
        "bytes": 19252746
      },
      "reverse": {
        "count": 45000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.693913318320027,
          0.7498492985617
        ],
        "cpu": [
          0.6904314075478317,
          0.7330761457865106
        ],
        "rss": [
          0.16817379026015628,
          0.20667604888648297
        ],
        "rows": 45000,
        "bytes": 19252746
      },
      "pair": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8469691247391267,
          0.902469919657686
        ],
        "cpu": [
          0.8407064701960654,
          0.891577330227927
        ],
        "rss": [
          0.17027607462775576,
          0.21171934745961257
        ],
        "rows": 45000,
        "bytes": 19252746
      },
      "sparse": {
        "count": 9,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.22786925070192474,
          0.28917779458718806
        ],
        "cpu": [
          0.22331917079653474,
          0.23618502814091327
        ],
        "rss": [
          0.18125910656381575,
          0.22190029812537745
        ],
        "rows": 8192,
        "bytes": 33807098
      },
      "payload": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2943570958825676,
          0.3321983412153749
        ],
        "cpu": [
          0.31046836177021536,
          0.33053721107334444
        ],
        "rss": [
          0.164211409795372,
          0.20390554492998594
        ],
        "rows": 8192,
        "bytes": 33807098
      },
      "tail": {
        "count": 8192,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3380035473451494,
          0.36457557813721975
        ],
        "cpu": [
          0.33605664572393457,
          0.3568092522104607
        ],
        "rss": [
          0.169554303474162,
          0.20905435760526342
        ],
        "rows": 8192,
        "bytes": 33807098
      }
    }
  },
  "bloodFields": {
    "scores": {
      "sum": {
        "SlopLang": {
          "wall": 26.024952,
          "cpu": 25.7965,
          "rss": 656.0
        },
        "Blood": {
          "wall": 47.485037000000005,
          "cpu": 47.1405,
          "rss": 3316.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 30.391064999999998,
          "cpu": 28.0015,
          "rss": 556.0
        },
        "Blood": {
          "wall": 45.2892145,
          "cpu": 44.705,
          "rss": 3400.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 31.199714,
          "cpu": 30.982,
          "rss": 756.0
        },
        "Blood": {
          "wall": 53.9776495,
          "cpu": 53.4915,
          "rss": 3824.0
        }
      },
      "mask": {
        "SlopLang": {
          "wall": 33.306941,
          "cpu": 31.0575,
          "rss": 758.0
        },
        "Blood": {
          "wall": 183.8383705,
          "cpu": 183.2885,
          "rss": 3546.0
        }
      },
      "literal": {
        "SlopLang": {
          "wall": 21.565875,
          "cpu": 19.5165,
          "rss": 556.0
        },
        "Blood": {
          "wall": 41.2666995,
          "cpu": 40.879999999999995,
          "rss": 3362.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 89.97834900000001,
          "cpu": 85.11250000000001,
          "rss": 760.0
        },
        "Blood": {
          "wall": 119.505115,
          "cpu": 117.1905,
          "rss": 3400.0
        }
      },
      "replace": {
        "SlopLang": {
          "wall": 39.1813585,
          "cpu": 33.052,
          "rss": 760.0
        },
        "Blood": {
          "wall": 49.7322525,
          "cpu": 48.5475,
          "rss": 3388.0
        }
      },
      "errors": {
        "SlopLang": {
          "wall": 43.229225,
          "cpu": 39.777,
          "rss": 552.0
        },
        "Blood": {
          "wall": 80.328555,
          "cpu": 79.85900000000001,
          "rss": 3394.0
        }
      },
      "times": {
        "SlopLang": {
          "wall": 89.140155,
          "cpu": 88.77099999999999,
          "rss": 556.0
        },
        "Blood": {
          "wall": 105.48476,
          "cpu": 105.0675,
          "rss": 3388.0
        }
      },
      "large": {
        "SlopLang": {
          "wall": 439.839998,
          "cpu": 438.6105,
          "rss": 554.0
        },
        "Blood": {
          "wall": 520.4431480000001,
          "cpu": 518.6165000000001,
          "rss": 3400.0
        }
      }
    },
    "detail": {
      "sum": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5355735021900673,
          0.5513662200156262
        ],
        "cpu": [
          0.533965969770088,
          0.5501179910826995
        ],
        "rss": [
          0.17638560827101513,
          0.2135502481161482
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "first": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6542532903513291,
          0.7115700665940669
        ],
        "cpu": [
          0.6205572861305485,
          0.6515972148154561
        ],
        "rss": [
          0.16554241556470736,
          0.20303001412356805
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "count": {
        "count": 2039,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5706019862762512,
          0.593779675629817
        ],
        "cpu": [
          0.5693609790710448,
          0.5938897377789112
        ],
        "rss": [
          0.15375948542367018,
          0.1899611258500863
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "mask": {
        "count": 190882,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.18075956249509345,
          0.19872285075997048
        ],
        "cpu": [
          0.16787824813621147,
          0.1757621989642295
        ],
        "rss": [
          0.16647782213214884,
          0.20360901176826948
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "literal": {
        "count": 190882,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.512943167306894,
          0.5552146404379298
        ],
        "cpu": [
          0.4700434695715375,
          0.479895809660133
        ],
        "rss": [
          0.17114357059679342,
          0.21018763391797268
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "project": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7157977208837185,
          0.7731885414086533
        ],
        "cpu": [
          0.6906054336901283,
          0.7336170899914632
        ],
        "rss": [
          0.17843204750662736,
          0.21397038580539846
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "replace": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.6646160386109823,
          0.8461286157795499
        ],
        "cpu": [
          0.6443976547058378,
          0.6901462812384008
        ],
        "rss": [
          0.17769623284603334,
          0.212862010036235
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "errors": {
        "count": 64093,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5183530583114387,
          0.5396541365003382
        ],
        "cpu": [
          0.4874848789690104,
          0.5020020830699484
        ],
        "rss": [
          0.1668719919529145,
          0.20383612691349623
        ],
        "rows": 2626866,
        "bytes": 230686720
      },
      "times": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8350689204111416,
          0.8733652208460265
        ],
        "cpu": [
          0.8345990033527397,
          0.8732027613620564
        ],
        "rss": [
          0.1660397889469879,
          0.2041483473131741
        ],
        "rows": 2626866,
        "bytes": 230686720
      },
      "large": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8399030513907537,
          0.862308718975162
        ],
        "cpu": [
          0.8396457009974098,
          0.861616379871861
        ],
        "rss": [
          0.16777279485723448,
          0.20325460578282134
        ],
        "rows": 12890265,
        "bytes": 1132000000
      }
    }
  },
  "bloodQueries": {
    "scores": {
      "length": {
        "SlopLang": {
          "wall": 25.423280499999997,
          "cpu": 25.2085,
          "rss": 656.0
        },
        "Blood": {
          "wall": 30.076676,
          "cpu": 29.8125,
          "rss": 3976.0
        }
      },
      "errors": {
        "SlopLang": {
          "wall": 27.6036345,
          "cpu": 27.351,
          "rss": 550.0
        },
        "Blood": {
          "wall": 33.750446,
          "cpu": 33.431,
          "rss": 4026.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 25.439230000000002,
          "cpu": 25.194499999999998,
          "rss": 554.0
        },
        "Blood": {
          "wall": 30.1952675,
          "cpu": 29.907,
          "rss": 3996.0
        }
      },
      "last": {
        "SlopLang": {
          "wall": 25.79461,
          "cpu": 25.5635,
          "rss": 554.0
        },
        "Blood": {
          "wall": 31.2136415,
          "cpu": 30.894,
          "rss": 4050.0
        }
      },
      "sum": {
        "SlopLang": {
          "wall": 27.072756,
          "cpu": 26.811,
          "rss": 756.0
        },
        "Blood": {
          "wall": 42.231094999999996,
          "cpu": 41.9195,
          "rss": 12210.0
        }
      },
      "name": {
        "SlopLang": {
          "wall": 31.1779275,
          "cpu": 29.566,
          "rss": 556.0
        },
        "Blood": {
          "wall": 38.2577445,
          "cpu": 36.161500000000004,
          "rss": 4038.0
        }
      },
      "select": {
        "SlopLang": {
          "wall": 38.194124,
          "cpu": 35.867000000000004,
          "rss": 554.0
        },
        "Blood": {
          "wall": 48.662088499999996,
          "cpu": 45.102999999999994,
          "rss": 4246.0
        }
      },
      "samples": {
        "SlopLang": {
          "wall": 3.607313,
          "cpu": 3.5084999999999997,
          "rss": 762.0
        },
        "Blood": {
          "wall": 4.525865,
          "cpu": 4.4094999999999995,
          "rss": 3952.0
        }
      },
      "freeze": {
        "SlopLang": {
          "wall": 4.66976,
          "cpu": 4.548500000000001,
          "rss": 762.0
        },
        "Blood": {
          "wall": 6.3836445,
          "cpu": 6.271,
          "rss": 4144.0
        }
      },
      "begin": {
        "SlopLang": {
          "wall": 3.6487155,
          "cpu": 3.5,
          "rss": 760.0
        },
        "Blood": {
          "wall": 4.6023945,
          "cpu": 4.4515,
          "rss": 3978.0
        }
      },
      "end": {
        "SlopLang": {
          "wall": 4.0278279999999995,
          "cpu": 3.9145000000000003,
          "rss": 556.0
        },
        "Blood": {
          "wall": 4.870977,
          "cpu": 4.7445,
          "rss": 3972.0
        }
      },
      "total": {
        "SlopLang": {
          "wall": 4.645854,
          "cpu": 4.528,
          "rss": 756.0
        },
        "Blood": {
          "wall": 9.6687385,
          "cpu": 9.4765,
          "rss": 7624.0
        }
      }
    },
    "detail": {
      "length": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.829391243308143,
          0.8650823146022912
        ],
        "cpu": [
          0.8372953657664074,
          0.8667211067749196
        ],
        "rss": [
          0.14681409501547205,
          0.1796042868443705
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "errors": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8128863116446373,
          0.8372483035320459
        ],
        "cpu": [
          0.8105298451118297,
          0.8329380373832922
        ],
        "rss": [
          0.1386852507742909,
          0.1685620407447525
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "first": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8326028199193889,
          0.8537896144945006
        ],
        "cpu": [
          0.8308814879297203,
          0.8525538341694823
        ],
        "rss": [
          0.1410798788416853,
          0.17390686364086055
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "last": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8026009567847516,
          0.8384648643666224
        ],
        "cpu": [
          0.807392579907573,
          0.8388555726255835
        ],
        "rss": [
          0.1390518732080737,
          0.17202950128417605
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "sum": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5882105789126543,
          0.6464309851357468
        ],
        "cpu": [
          0.631411663128472,
          0.6454486471141497
        ],
        "rss": [
          0.04782912499670719,
          0.0583732881111477
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "name": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7738369855841754,
          0.8165947790830905
        ],
        "cpu": [
          0.8096430876139484,
          0.821061397912846
        ],
        "rss": [
          0.13908358362396192,
          0.17064140690177318
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "select": {
        "count": 46152,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7725053359706048,
          0.7980331850699529
        ],
        "cpu": [
          0.7796661982152622,
          0.8047171174100343
        ],
        "rss": [
          0.1348674156626468,
          0.16634901930041027
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "samples": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7809700767331944,
          0.825473873977171
        ],
        "cpu": [
          0.7790225645874529,
          0.8102116470067149
        ],
        "rss": [
          0.15075522613136463,
          0.18293774627770185
        ],
        "rows": 65536,
        "bytes": 2358473
      },
      "freeze": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7190857450942423,
          0.7400657200589742
        ],
        "cpu": [
          0.7180753511473945,
          0.7350666308021713
        ],
        "rss": [
          0.1452968700631412,
          0.17758465205144697
        ],
        "rows": 65536,
        "bytes": 2358473
      },
      "begin": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6725770064890833,
          0.8069419608894282
        ],
        "cpu": [
          0.7794156823311569,
          0.8031467018008186
        ],
        "rss": [
          0.14361875283769926,
          0.1777685469127156
        ],
        "rows": 65536,
        "bytes": 2358473
      },
      "end": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8083017880808693,
          0.8411355581498412
        ],
        "cpu": [
          0.8093976886778875,
          0.8364311004070247
        ],
        "rss": [
          0.14350884023196464,
          0.1749323521756356
        ],
        "rows": 65536,
        "bytes": 2358473
      },
      "total": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.46735271869220324,
          0.49194442932078836
        ],
        "cpu": [
          0.4624806287000708,
          0.4857220304746781
        ],
        "rss": [
          0.07769278052264704,
          0.09571923927107413
        ],
        "rows": 65536,
        "bytes": 2358473
      }
    }
  },
  "bloodUpdates": {
    "scores": {
      "duration": {
        "SlopLang": {
          "wall": 63.706351,
          "cpu": 63.272499999999994,
          "rss": 764.0
        },
        "Blood": {
          "wall": 218.55106,
          "cpu": 210.42450000000002,
          "rss": 4152.0
        },
        "jq": {
          "wall": 1302.5717,
          "cpu": 1299.17,
          "rss": 3342.0
        }
      },
      "guest": {
        "SlopLang": {
          "wall": 62.4433655,
          "cpu": 60.572500000000005,
          "rss": 760.0
        },
        "Blood": {
          "wall": 225.5222415,
          "cpu": 215.0565,
          "rss": 4090.0
        },
        "jq": {
          "wall": 1378.5284005,
          "cpu": 1375.066,
          "rss": 3342.0
        }
      },
      "trace": {
        "SlopLang": {
          "wall": 60.6696395,
          "cpu": 59.825500000000005,
          "rss": 554.0
        },
        "Blood": {
          "wall": 396.38163199999997,
          "cpu": 378.74850000000004,
          "rss": 4148.0
        },
        "jq": {
          "wall": 791.58735,
          "cpu": 788.1555000000001,
          "rss": 3352.0
        }
      },
      "double": {
        "SlopLang": {
          "wall": 11.4082,
          "cpu": 10.620999999999999,
          "rss": 552.0
        },
        "Blood": {
          "wall": 53.4658755,
          "cpu": 51.295500000000004,
          "rss": 4156.0
        },
        "jq": {
          "wall": 362.93523749999997,
          "cpu": 361.812,
          "rss": 3346.0
        }
      },
      "offset": {
        "SlopLang": {
          "wall": 11.0293165,
          "cpu": 10.803999999999998,
          "rss": 756.0
        },
        "Blood": {
          "wall": 44.510728,
          "cpu": 42.4075,
          "rss": 4096.0
        },
        "jq": {
          "wall": 363.97942049999995,
          "cpu": 362.1945,
          "rss": 3330.0
        }
      },
      "kind": {
        "SlopLang": {
          "wall": 2.79283,
          "cpu": 2.6875,
          "rss": 556.0
        },
        "Blood": {
          "wall": 10.290489,
          "cpu": 9.892,
          "rss": 4070.0
        },
        "jq": {
          "wall": 34.25745,
          "cpu": 33.7225,
          "rss": 3346.0
        }
      },
      "label": {
        "SlopLang": {
          "wall": 2.894309,
          "cpu": 2.7394999999999996,
          "rss": 764.0
        },
        "Blood": {
          "wall": 13.463618499999999,
          "cpu": 13.0365,
          "rss": 4158.0
        },
        "jq": {
          "wall": 59.2012165,
          "cpu": 58.91,
          "rss": 3348.0
        }
      },
      "append": {
        "SlopLang": {
          "wall": 2.813713,
          "cpu": 2.7035,
          "rss": 656.0
        },
        "Blood": {
          "wall": 13.4734735,
          "cpu": 13.04,
          "rss": 4148.0
        },
        "jq": {
          "wall": 59.864745,
          "cpu": 59.563,
          "rss": 3352.0
        }
      },
      "remove": {
        "SlopLang": {
          "wall": 2.7208495,
          "cpu": 2.594,
          "rss": 760.0
        },
        "Blood": {
          "wall": 21.448133,
          "cpu": 20.892000000000003,
          "rss": 4150.0
        },
        "jq": {
          "wall": 32.622769500000004,
          "cpu": 32.351,
          "rss": 3346.0
        }
      }
    },
    "detail": {
      "duration": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.28951199506019104,
          0.30637347870388393
        ],
        "cpu": [
          0.2973938060864061,
          0.3082606407499267
        ],
        "rss": [
          0.1463676110612645,
          0.18019621587348977
        ],
        "rows": 150000,
        "bytes": 22705322,
        "query": ".ms |= . + 7"
      },
      "guest": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.26728661907076284,
          0.2908372383281249
        ],
        "cpu": [
          0.2749357471929878,
          0.29649165885292805
        ],
        "rss": [
          0.1471014408758159,
          0.18062255969170876
        ],
        "rows": 150000,
        "bytes": 22705322,
        "query": ".user.name //= \"guest\""
      },
      "trace": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.15158714113636215,
          0.1672585508328958
        ],
        "cpu": [
          0.15643771617910399,
          0.16531463282777573
        ],
        "rss": [
          0.13891028645469375,
          0.17017622329368232
        ],
        "rows": 150000,
        "bytes": 22705322,
        "query": "del(.trace)"
      },
      "double": {
        "count": 65536,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.20918466321949925,
          0.22244277781599597
        ],
        "cpu": [
          0.20316539611336948,
          0.20918206554856478
        ],
        "rss": [
          0.13225354765873648,
          0.16222209408529267
        ],
        "rows": 65536,
        "bytes": 2358473,
        "query": ".temp |= . * 2"
      },
      "offset": {
        "count": 65536,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.23508765161496542,
          0.25650514474163966
        ],
        "cpu": [
          0.24383761355938052,
          0.26115539381578684
        ],
        "rss": [
          0.1480535450657232,
          0.1793738215985315
        ],
        "rows": 65536,
        "bytes": 2358473,
        "query": ".seq |= . - 123456"
      },
      "kind": {
        "count": 8193,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.26346141831643355,
          0.27721477092960845
        ],
        "cpu": [
          0.2639364458454734,
          0.27603609246890765
        ],
        "rss": [
          0.13994646586795842,
          0.1717620084084577
        ],
        "rows": 8193,
        "bytes": 580665,
        "query": ".meta.kind = \"event\""
      },
      "label": {
        "count": 8193,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1986626278714137,
          0.25221479312031914
        ],
        "cpu": [
          0.2041188567724239,
          0.21324685607010196
        ],
        "rss": [
          0.14793540930886354,
          0.17916871164231102
        ],
        "rows": 8193,
        "bytes": 580665,
        "query": ".meta.title |= . + \"!\""
      },
      "append": {
        "count": 8193,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.19981255490089453,
          0.2380710177589575
        ],
        "cpu": [
          0.19905679554977698,
          0.20886225840708428
        ],
        "rss": [
          0.13899594501895107,
          0.17146050716200076
        ],
        "rows": 8193,
        "bytes": 580665,
        "query": ".meta.tags |= . + [1,2]"
      },
      "remove": {
        "count": 8193,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.11988641219059444,
          0.14122008596224137
        ],
        "cpu": [
          0.12122183149190237,
          0.12563705352043497
        ],
        "rss": [
          0.1453794104777082,
          0.17902212015961316
        ],
        "rows": 8193,
        "bytes": 580665,
        "query": "del(.meta.title)"
      }
    }
  },
  "bloodCompound": {
    "scores": {
      "requests": {
        "SlopLang": {
          "wall": 169.038566,
          "cpu": 162.216,
          "rss": 37200.0
        },
        "Blood": {
          "wall": 706.9473725,
          "cpu": 700.7725,
          "rss": 256944.0
        },
        "jq": {
          "wall": 1689.0689725,
          "cpu": 1682.9569999999999,
          "rss": 256018.0
        }
      },
      "routes": {
        "SlopLang": {
          "wall": 110.398284,
          "cpu": 109.779,
          "rss": 36960.0
        },
        "Blood": {
          "wall": 1335.2367884999999,
          "cpu": 1330.062,
          "rss": 959162.0
        },
        "jq": {
          "wall": 1257.7339885000001,
          "cpu": 1253.797,
          "rss": 256072.0
        }
      },
      "accounts": {
        "SlopLang": {
          "wall": 129.17215249999998,
          "cpu": 126.369,
          "rss": 37680.0
        },
        "Blood": {
          "wall": 560.9393600000001,
          "cpu": 555.7774999999999,
          "rss": 249746.0
        },
        "jq": {
          "wall": 1149.7084125000001,
          "cpu": 1146.2565,
          "rss": 256056.0
        }
      },
      "readings": {
        "SlopLang": {
          "wall": 18.3560445,
          "cpu": 17.357999999999997,
          "rss": 7680.0
        },
        "Blood": {
          "wall": 162.39767999999998,
          "cpu": 160.8805,
          "rss": 59230.0
        },
        "jq": {
          "wall": 347.20820749999996,
          "cpu": 341.94550000000004,
          "rss": 58668.0
        }
      },
      "frequencies": {
        "SlopLang": {
          "wall": 19.819471,
          "cpu": 18.755000000000003,
          "rss": 7680.0
        },
        "Blood": {
          "wall": 496.8239965,
          "cpu": 494.56600000000003,
          "rss": 336090.0
        },
        "jq": {
          "wall": 512.4671695,
          "cpu": 510.2945,
          "rss": 94254.0
        }
      },
      "buckets": {
        "SlopLang": {
          "wall": 7.271694,
          "cpu": 6.936999999999999,
          "rss": 1680.0
        },
        "Blood": {
          "wall": 18.678362,
          "cpu": 18.236,
          "rss": 14720.0
        },
        "jq": {
          "wall": 49.482794,
          "cpu": 48.9555,
          "rss": 12686.0
        }
      },
      "ordered": {
        "SlopLang": {
          "wall": 7.0120425,
          "cpu": 6.6595,
          "rss": 1680.0
        },
        "Blood": {
          "wall": 18.756905500000002,
          "cpu": 18.058500000000002,
          "rss": 14520.0
        },
        "jq": {
          "wall": 50.805701,
          "cpu": 50.421499999999995,
          "rss": 12636.0
        }
      },
      "leaders": {
        "SlopLang": {
          "wall": 6.0535735,
          "cpu": 5.837999999999999,
          "rss": 1440.0
        },
        "Blood": {
          "wall": 16.8277245,
          "cpu": 16.506,
          "rss": 13754.0
        },
        "jq": {
          "wall": 45.0620025,
          "cpu": 44.706,
          "rss": 12628.0
        }
      },
      "totals": {
        "SlopLang": {
          "wall": 5.6472795,
          "cpu": 5.5329999999999995,
          "rss": 1440.0
        },
        "Blood": {
          "wall": 40.582747999999995,
          "cpu": 40.215500000000006,
          "rss": 41140.0
        },
        "jq": {
          "wall": 42.714719,
          "cpu": 42.400999999999996,
          "rss": 12636.0
        }
      }
    },
    "detail": {
      "requests": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.23840719937270663,
          0.25185031691683035
        ],
        "cpu": [
          0.2315015275030407,
          0.24399686960504732
        ],
        "rss": [
          0.14472944748390465,
          0.14479674236926446
        ],
        "rows": 150000,
        "bytes": 22705322,
        "elements": 35,
        "query": "group_by([.status,.method])",
        "jq": "group_by(.status,.method)"
      },
      "routes": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.07997812804365373,
          0.08728144530888886
        ],
        "cpu": [
          0.08010639188651024,
          0.08672958610358456
        ],
        "rss": [
          0.03853211015987046,
          0.0385348151847485
        ],
        "rows": 150000,
        "bytes": 22705322,
        "elements": 35,
        "query": "group_by([.method,.status]) | map({key: (.[0] | [.method,.status]), count: length})",
        "jq": "group_by(.method,.status) | map({key: [.[0].method,.[0].status], count: length})"
      },
      "accounts": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.22260031779456643,
          0.24009524471169758
        ],
        "cpu": [
          0.21918051032245728,
          0.23539695841217673
        ],
        "rss": [
          0.15086144915302174,
          0.15090463781598226
        ],
        "rows": 150000,
        "bytes": 22705322,
        "elements": 24665,
        "query": "unique_by([.user.name,.status])",
        "jq": "unique_by(.user.name,.status)"
      },
      "readings": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.10647365372925431,
          0.11930871889696476
        ],
        "cpu": [
          0.10109174051664693,
          0.11286304393111156
        ],
        "rss": [
          0.12942480659187064,
          0.1297711440495188
        ],
        "rows": 65536,
        "bytes": 2358473,
        "elements": 65536,
        "query": "sort_by([.zone,.temp])",
        "jq": "sort_by(.zone,.temp)"
      },
      "frequencies": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.03874588963934824,
          0.043199081154223495
        ],
        "cpu": [
          0.03651886243551002,
          0.041046317984338755
        ],
        "rss": [
          0.022846771892551392,
          0.022855466553536086
        ],
        "rows": 65536,
        "bytes": 2358473,
        "elements": 59203,
        "query": "group_by([.temp,.zone]) | map({key: (.[0] | [.temp,.zone]), count: length})",
        "jq": "group_by(.temp,.zone) | map({key: [.[0].temp,.[0].zone], count: length})"
      },
      "buckets": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3664646859032694,
          0.39236466749653137
        ],
        "cpu": [
          0.35959776076843014,
          0.38193043391850023
        ],
        "rss": [
          0.11375304583713394,
          0.11478821170759271
        ],
        "rows": 8193,
        "bytes": 510776,
        "elements": 489,
        "query": "group_by([.k,.site.rank,.flag])",
        "jq": "group_by(.k,.site.rank,.flag)"
      },
      "ordered": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.36751102281739795,
          0.4268857763481578
        ],
        "cpu": [
          0.3567713860994628,
          0.37410425395493385
        ],
        "rss": [
          0.11549652372729358,
          0.11639897146769897
        ],
        "rows": 8193,
        "bytes": 510776,
        "elements": 8193,
        "query": "sort_by([.site.rank,.flag,.k])",
        "jq": "sort_by(.site.rank,.flag,.k)"
      },
      "leaders": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3387113215278363,
          0.401187478772108
        ],
        "cpu": [
          0.3353409021531798,
          0.3810891726299567
        ],
        "rss": [
          0.10452202664205881,
          0.10543896134036228
        ],
        "rows": 8193,
        "bytes": 510776,
        "elements": 489,
        "query": "unique_by([.flag,.k,.site.rank])",
        "jq": "unique_by(.flag,.k,.site.rank)"
      },
      "totals": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.13792297365598463,
          0.14869462526215899
        ],
        "cpu": [
          0.13613543322713045,
          0.14602802284357586
        ],
        "rss": [
          0.034966436766658754,
          0.035055224579075395
        ],
        "rows": 8193,
        "bytes": 510776,
        "elements": 489,
        "query": "group_by([.k,.site.rank,.flag]) | map({key: (.[0] | [.k,.site.rank,.flag]), count: length})",
        "jq": "group_by(.k,.site.rank,.flag) | map({key: [.[0].k,.[0].site.rank,.[0].flag], count: length})"
      }
    }
  },
  "bloodGroups": {
    "scores": {
      "status": {
        "SlopLang": {
          "wall": 87.3120785,
          "cpu": 82.3085,
          "rss": 29520.0
        },
        "Blood": {
          "wall": 481.81678850000003,
          "cpu": 475.9485,
          "rss": 235770.0
        },
        "jq": {
          "wall": 1269.4776865,
          "cpu": 1264.993,
          "rss": 251744.0
        }
      },
      "methods": {
        "SlopLang": {
          "wall": 68.5381735,
          "cpu": 68.161,
          "rss": 32160.0
        },
        "Blood": {
          "wall": 930.4091579999999,
          "cpu": 926.6165,
          "rss": 961046.0
        },
        "jq": {
          "wall": 892.2850965,
          "cpu": 889.808,
          "rss": 251700.0
        }
      },
      "users": {
        "SlopLang": {
          "wall": 59.010037999999994,
          "cpu": 56.6235,
          "rss": 29760.0
        },
        "Blood": {
          "wall": 383.469335,
          "cpu": 379.73400000000004,
          "rss": 207054.0
        },
        "jq": {
          "wall": 971.0744540000001,
          "cpu": 967.6875,
          "rss": 251696.0
        }
      },
      "temperature": {
        "SlopLang": {
          "wall": 14.1318725,
          "cpu": 13.128,
          "rss": 5520.0
        },
        "Blood": {
          "wall": 112.2679005,
          "cpu": 110.9345,
          "rss": 42188.0
        },
        "jq": {
          "wall": 285.57032549999997,
          "cpu": 284.52549999999997,
          "rss": 56434.0
        }
      },
      "zones": {
        "SlopLang": {
          "wall": 7.2523395,
          "cpu": 7.102,
          "rss": 5280.0
        },
        "Blood": {
          "wall": 164.9485565,
          "cpu": 164.2475,
          "rss": 156360.0
        },
        "jq": {
          "wall": 218.057154,
          "cpu": 217.2875,
          "rss": 56272.0
        }
      },
      "mixed": {
        "SlopLang": {
          "wall": 3.775395,
          "cpu": 3.5505,
          "rss": 960.0
        },
        "Blood": {
          "wall": 10.672903000000002,
          "cpu": 10.336500000000001,
          "rss": 11126.0
        },
        "jq": {
          "wall": 31.755656000000002,
          "cpu": 31.461,
          "rss": 11484.0
        }
      },
      "sort": {
        "SlopLang": {
          "wall": 3.678103,
          "cpu": 3.5005,
          "rss": 960.0
        },
        "Blood": {
          "wall": 10.538456,
          "cpu": 10.299,
          "rss": 11144.0
        },
        "jq": {
          "wall": 31.524496,
          "cpu": 31.274,
          "rss": 11502.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 2.6831,
          "cpu": 2.5685000000000002,
          "rss": 764.0
        },
        "Blood": {
          "wall": 9.056506500000001,
          "cpu": 8.9055,
          "rss": 10888.0
        },
        "jq": {
          "wall": 25.2646395,
          "cpu": 25.022,
          "rss": 11438.0
        }
      },
      "counts": {
        "SlopLang": {
          "wall": 2.6906005,
          "cpu": 2.582,
          "rss": 756.0
        },
        "Blood": {
          "wall": 25.8865495,
          "cpu": 25.5745,
          "rss": 33952.0
        },
        "jq": {
          "wall": 25.703200000000002,
          "cpu": 25.4285,
          "rss": 11484.0
        }
      }
    },
    "detail": {
      "status": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1794210621910434,
          0.1901560445969979
        ],
        "cpu": [
          0.17150429269733805,
          0.17749333607746598
        ],
        "rss": [
          0.12462722989428936,
          0.12513617846977246
        ],
        "rows": 150000,
        "bytes": 22705322,
        "elements": 7,
        "query": "group_by(.status)"
      },
      "methods": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.07301083831765286,
          0.08302004203540249
        ],
        "cpu": [
          0.07283664490811018,
          0.07542038929424698
        ],
        "rss": [
          0.0334615286054807,
          0.03346399370362405
        ],
        "rows": 150000,
        "bytes": 22705322,
        "elements": 5,
        "query": "group_by(.method) | map({key: .[0].method, count: length})"
      },
      "users": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.15224640290541014,
          0.1574098788270174
        ],
        "cpu": [
          0.14667332184859397,
          0.1512849028077813
        ],
        "rss": [
          0.143684836698855,
          0.1437664641854231
        ],
        "rows": 150000,
        "bytes": 22705322,
        "elements": 56781,
        "query": "unique_by(.user.id)"
      },
      "temperature": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1240582459254711,
          0.13722705395939974
        ],
        "cpu": [
          0.11634873847019489,
          0.12448285464049716
        ],
        "rss": [
          0.13051902322820086,
          0.13094365511110267
        ],
        "rows": 65536,
        "bytes": 2358473,
        "elements": 65536,
        "query": "sort_by(.temp)"
      },
      "zones": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.04227239378803586,
          0.04890116557150962
        ],
        "cpu": [
          0.04123774370511347,
          0.04378829416564388
        ],
        "rss": [
          0.033763880682606405,
          0.03379244538033618
        ],
        "rows": 65536,
        "bytes": 2358473,
        "elements": 73,
        "query": "group_by(.zone) | map({key: .[0].zone, count: length})"
      },
      "mixed": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.32911320330970467,
          0.36355151874658365
        ],
        "cpu": [
          0.33573599885860705,
          0.35181572682627416
        ],
        "rss": [
          0.08604628885956006,
          0.08718104532306688
        ],
        "rows": 8193,
        "bytes": 371064,
        "elements": 17,
        "query": "group_by(.k)"
      },
      "sort": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3409013394129195,
          0.3858174033381425
        ],
        "cpu": [
          0.3336148223642703,
          0.34748716962469783
        ],
        "rss": [
          0.08546390873704945,
          0.08715166869482548
        ],
        "rows": 8193,
        "bytes": 371064,
        "elements": 8193,
        "query": "sort_by(.k)"
      },
      "first": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.289198778727506,
          0.3197173318125177
        ],
        "cpu": [
          0.28275132793932334,
          0.30951085600144046
        ],
        "rss": [
          0.06754573322033888,
          0.07048462207974332
        ],
        "rows": 8193,
        "bytes": 371064,
        "elements": 17,
        "query": "unique_by(.k)"
      },
      "counts": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1023490161166023,
          0.12177354272999187
        ],
        "cpu": [
          0.09889595019762404,
          0.10463909630798099
        ],
        "rss": [
          0.021516819508557786,
          0.022255557306202108
        ],
        "rows": 8193,
        "bytes": 371064,
        "elements": 17,
        "query": "group_by(.k) | map({key: .[0].k, count: length})"
      }
    }
  },
  "bloodObjects": {
    "scores": {
      "name": {
        "SlopLang": {
          "wall": 30.3680005,
          "cpu": 29.463,
          "rss": 548.0
        },
        "Blood": {
          "wall": 37.07674,
          "cpu": 35.927,
          "rss": 4024.0
        },
        "Previous": {
          "wall": 30.721348499999998,
          "cpu": 29.7125,
          "rss": 554.0
        }
      },
      "ordered": {
        "SlopLang": {
          "wall": 30.6969585,
          "cpu": 30.1505,
          "rss": 760.0
        },
        "Blood": {
          "wall": 37.363634000000005,
          "cpu": 36.5255,
          "rss": 4024.0
        },
        "Previous": {
          "wall": 30.682159,
          "cpu": 29.7265,
          "rss": 550.0
        }
      },
      "select": {
        "SlopLang": {
          "wall": 37.08361549999999,
          "cpu": 35.700500000000005,
          "rss": 546.0
        },
        "Blood": {
          "wall": 45.952774,
          "cpu": 43.9985,
          "rss": 4218.0
        },
        "Previous": {
          "wall": 37.0281725,
          "cpu": 36.238,
          "rss": 760.0
        }
      },
      "compact": {
        "SlopLang": {
          "wall": 38.1382605,
          "cpu": 37.528999999999996,
          "rss": 556.0
        },
        "Blood": {
          "wall": 65.8322025,
          "cpu": 60.492999999999995,
          "rss": 3988.0
        },
        "Previous": {
          "wall": 43.227819,
          "cpu": 42.067499999999995,
          "rss": 756.0
        }
      },
      "entries": {
        "SlopLang": {
          "wall": 1.1740665,
          "cpu": 1.08,
          "rss": 738.0
        },
        "Blood": {
          "wall": 3.6805019999999997,
          "cpu": 3.5645,
          "rss": 7420.0
        },
        "Previous": {
          "wall": 1.1492535,
          "cpu": 1.0594999999999999,
          "rss": 720.0
        }
      },
      "sorted": {
        "SlopLang": {
          "wall": 55.813877500000004,
          "cpu": 54.2715,
          "rss": 756.0
        },
        "Blood": {
          "wall": 226.0661255,
          "cpu": 217.4155,
          "rss": 3972.0
        },
        "Previous": {
          "wall": 67.154964,
          "cpu": 66.10499999999999,
          "rss": 548.0
        }
      },
      "repeat": {
        "SlopLang": {
          "wall": 2.635811,
          "cpu": 2.4935,
          "rss": 1200.0
        },
        "Blood": {
          "wall": 9.624524000000001,
          "cpu": 9.3205,
          "rss": 12576.0
        },
        "Previous": {
          "wall": 157.197221,
          "cpu": 156.49200000000002,
          "rss": 1200.0
        }
      }
    },
    "detail": {
      "name": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8050419532730341,
          0.8428895835899146
        ],
        "cpu": [
          0.8076536379354845,
          0.8352136949327446
        ],
        "rss": [
          0.13572551735291707,
          0.16740834446094502
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "ordered": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7995169429624684,
          0.8473812605634803
        ],
        "cpu": [
          0.7959208819998522,
          0.8443104081362585
        ],
        "rss": [
          0.14923726421909272,
          0.1835465370284475
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "select": {
        "count": 46152,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7838449961424276,
          0.8130541122513537
        ],
        "cpu": [
          0.790217248704023,
          0.8160903531174049
        ],
        "rss": [
          0.1287788837518993,
          0.15511330949589844
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "compact": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5254536216162455,
          0.6032413319051677
        ],
        "cpu": [
          0.5946497015271952,
          0.6356876110331119
        ],
        "rss": [
          0.14510184295912598,
          0.17641066418879245
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "entries": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3044532322106403,
          0.32793336395153805
        ],
        "cpu": [
          0.2913373356910101,
          0.3102668807258599
        ],
        "rss": [
          0.09754899482586059,
          0.10131693994294415
        ],
        "rows": 5000,
        "bytes": 142781
      },
      "sorted": {
        "count": 150000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.24001336202213497,
          0.2604770201486743
        ],
        "cpu": [
          0.24456027288425938,
          0.2635194199296164
        ],
        "rss": [
          0.1481839053588053,
          0.18001326884664376
        ],
        "rows": 150000,
        "bytes": 22705322
      },
      "repeat": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2707459160286012,
          0.2857897169297632
        ],
        "cpu": [
          0.2626734759270975,
          0.2746402897915869
        ],
        "rss": [
          0.09532399010488687,
          0.09647762269316296
        ],
        "rows": 5000,
        "bytes": 433619
      }
    }
  },
  "bloodAwk": {
    "scores": {
      "sum": {
        "SlopLang": {
          "wall": 26.1450155,
          "cpu": 25.8845,
          "rss": 764.0
        },
        "Blood": {
          "wall": 47.838243000000006,
          "cpu": 47.522499999999994,
          "rss": 3318.0
        }
      },
      "first": {
        "SlopLang": {
          "wall": 30.9346715,
          "cpu": 29.011000000000003,
          "rss": 556.0
        },
        "Blood": {
          "wall": 45.355588,
          "cpu": 44.9875,
          "rss": 3402.0
        }
      },
      "count": {
        "SlopLang": {
          "wall": 32.521373999999994,
          "cpu": 32.2765,
          "rss": 756.0
        },
        "Blood": {
          "wall": 54.31209,
          "cpu": 54.0075,
          "rss": 3808.0
        }
      },
      "mask": {
        "SlopLang": {
          "wall": 34.290589999999995,
          "cpu": 31.9435,
          "rss": 552.0
        },
        "Blood": {
          "wall": 182.399338,
          "cpu": 181.2725,
          "rss": 3598.0
        }
      },
      "literal": {
        "SlopLang": {
          "wall": 22.0374285,
          "cpu": 19.9065,
          "rss": 548.0
        },
        "Blood": {
          "wall": 41.457302999999996,
          "cpu": 41.117000000000004,
          "rss": 3392.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 94.4558375,
          "cpu": 89.593,
          "rss": 756.0
        },
        "Blood": {
          "wall": 117.9512815,
          "cpu": 117.52799999999999,
          "rss": 3370.0
        }
      },
      "printf": {
        "SlopLang": {
          "wall": 123.484104,
          "cpu": 118.0805,
          "rss": 658.0
        },
        "Blood": {
          "wall": 551.5894940000001,
          "cpu": 549.7065,
          "rss": 3448.0
        }
      },
      "freq": {
        "SlopLang": {
          "wall": 132.9441665,
          "cpu": 132.48399999999998,
          "rss": 764.0
        },
        "Blood": {
          "wall": 223.054234,
          "cpu": 222.40449999999998,
          "rss": 4020.0
        }
      },
      "replace": {
        "SlopLang": {
          "wall": 40.026991499999994,
          "cpu": 33.6145,
          "rss": 656.0
        },
        "Blood": {
          "wall": 49.804922000000005,
          "cpu": 48.7115,
          "rss": 3384.0
        }
      },
      "csv": {
        "SlopLang": {
          "wall": 36.0432665,
          "cpu": 35.803,
          "rss": 758.0
        },
        "Blood": {
          "wall": 48.3706655,
          "cpu": 48.081,
          "rss": 3356.0
        }
      },
      "sum2": {
        "SlopLang": {
          "wall": 36.646418,
          "cpu": 36.333,
          "rss": 656.0
        },
        "Blood": {
          "wall": 45.322813999999994,
          "cpu": 45.0535,
          "rss": 3404.0
        }
      },
      "filter": {
        "SlopLang": {
          "wall": 70.7069825,
          "cpu": 66.833,
          "rss": 556.0
        },
        "Blood": {
          "wall": 84.0606645,
          "cpu": 82.795,
          "rss": 3398.0
        }
      },
      "select": {
        "SlopLang": {
          "wall": 38.9300935,
          "cpu": 36.784,
          "rss": 756.0
        },
        "Blood": {
          "wall": 71.03192,
          "cpu": 70.5575,
          "rss": 3378.0
        }
      },
      "groupby": {
        "SlopLang": {
          "wall": 44.8098745,
          "cpu": 44.5205,
          "rss": 552.0
        },
        "Blood": {
          "wall": 59.083121500000004,
          "cpu": 58.7775,
          "rss": 3514.0
        }
      },
      "complex": {
        "SlopLang": {
          "wall": 64.870356,
          "cpu": 64.598,
          "rss": 656.0
        },
        "Blood": {
          "wall": 97.75756050000001,
          "cpu": 97.40100000000001,
          "rss": 3582.0
        }
      },
      "stat": {
        "SlopLang": {
          "wall": 82.3694345,
          "cpu": 81.747,
          "rss": 554.0
        },
        "Blood": {
          "wall": 348.962361,
          "cpu": 348.101,
          "rss": 3624.0
        }
      },
      "loop": {
        "SlopLang": {
          "wall": 0.1606595,
          "cpu": 0.107,
          "rss": 756.0
        },
        "Blood": {
          "wall": 0.5797555000000001,
          "cpu": 0.521,
          "rss": 3168.0
        }
      },
      "mandel": {
        "SlopLang": {
          "wall": 54.7354175,
          "cpu": 54.4485,
          "rss": 762.0
        },
        "Blood": {
          "wall": 167.556625,
          "cpu": 167.05700000000002,
          "rss": 3604.0
        }
      }
    },
    "detail": {
      "sum": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5374933595635562,
          0.6075140278093755
        ],
        "cpu": [
          0.5350113188967529,
          0.5593495227477485
        ],
        "rss": [
          0.1837285534963598,
          0.22616345090556889
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "first": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6704034542855839,
          0.7012396972724596
        ],
        "cpu": [
          0.6297688065032194,
          0.6471122776899841
        ],
        "rss": [
          0.16893341975826756,
          0.20715608476289138
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "count": {
        "count": 2039,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5777427507870623,
          0.6110330027071967
        ],
        "cpu": [
          0.5757657436668631,
          0.6097832967862787
        ],
        "rss": [
          0.1554336748734922,
          0.1926709244963147
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "mask": {
        "count": 190882,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1835290981795544,
          0.2013531529052174
        ],
        "cpu": [
          0.17252692202315412,
          0.17777478910512173
        ],
        "rss": [
          0.1629528871679421,
          0.19968236633449893
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "literal": {
        "count": 190882,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5163461941377501,
          0.5667977067561158
        ],
        "cpu": [
          0.4678086659350864,
          0.48772674415317746
        ],
        "rss": [
          0.16115527332828558,
          0.20133072085095952
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "project": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7804156175985832,
          0.8447450080743093
        ],
        "cpu": [
          0.7456187322132009,
          0.7719142963755654
        ],
        "rss": [
          0.17567534977699206,
          0.21583316152558385
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "printf": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.21873705792328282,
          0.2290965174638738
        ],
        "cpu": [
          0.21044410228837543,
          0.21918665052224082
        ],
        "rss": [
          0.1665059069975986,
          0.20607994181717057
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "freq": {
        "count": 4094,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5816810426662379,
          0.6107813284417922
        ],
        "cpu": [
          0.5828285775443935,
          0.6108333543318021
        ],
        "rss": [
          0.1535449999953359,
          0.18640307192918487
        ],
        "rows": 570610,
        "bytes": 59768832
      },
      "replace": {
        "count": 1049852,
        "rounds": 30,
        "sooner": 26,
        "wall": [
          0.7285081784834304,
          0.9549669516529462
        ],
        "cpu": [
          0.6778565823518866,
          0.7034246371182639
        ],
        "rss": [
          0.17021182983125074,
          0.20927664982316188
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "csv": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7385382408222055,
          0.7594800753089713
        ],
        "cpu": [
          0.7378971634526371,
          0.7589504348081705
        ],
        "rss": [
          0.1768009803001352,
          0.216805216312395
        ],
        "rows": 1049852,
        "bytes": 59768832
      },
      "sum2": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7978506155559186,
          0.8442898061399114
        ],
        "cpu": [
          0.7979058701849335,
          0.8380241475777677
        ],
        "rss": [
          0.16577750333324637,
          0.21140962548289313
        ],
        "rows": 772508,
        "bytes": 59768832
      },
      "filter": {
        "count": 303140,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7961583601904685,
          0.877750728950482
        ],
        "cpu": [
          0.759286581220901,
          0.8332659738831039
        ],
        "rss": [
          0.16604153304841515,
          0.2058084937968331
        ],
        "rows": 772508,
        "bytes": 59768832
      },
      "select": {
        "count": 772508,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.536172941058752,
          0.5821226754568553
        ],
        "cpu": [
          0.5112690897611111,
          0.5372900646316902
        ],
        "rss": [
          0.1719537834249757,
          0.21157885342205962
        ],
        "rows": 772508,
        "bytes": 59768832
      },
      "groupby": {
        "count": 233,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7365498236542481,
          0.7664729536474341
        ],
        "cpu": [
          0.7351067970688979,
          0.7667544686997695
        ],
        "rss": [
          0.1610329179840926,
          0.19866254798079536
        ],
        "rows": 772508,
        "bytes": 59768832
      },
      "complex": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6323670810708222,
          0.6891634569365871
        ],
        "cpu": [
          0.6286738459048319,
          0.6877779499854547
        ],
        "rss": [
          0.1612187415135838,
          0.203285030503461
        ],
        "rows": 772508,
        "bytes": 59768832
      },
      "stat": {
        "count": 3,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.22601857923960275,
          0.23718938622391555
        ],
        "cpu": [
          0.2260976981429501,
          0.23656517576015132
        ],
        "rss": [
          0.15749618939839155,
          0.19501094123347293
        ],
        "rows": 772509,
        "bytes": 59768896
      },
      "loop": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.26412769120318136,
          0.45150650803596076
        ],
        "cpu": [
          0.19666737239132137,
          0.21764627645638215
        ],
        "rss": [
          0.18283551266393636,
          0.22593147376926273
        ],
        "rows": 0,
        "bytes": 0
      },
      "mandel": {
        "count": 300,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.32122320892113326,
          0.33209874184380683
        ],
        "cpu": [
          0.32080910339657515,
          0.3315919424814864
        ],
        "rss": [
          0.16401595610593878,
          0.20521511484477942
        ],
        "rows": 0,
        "bytes": 0
      }
    }
  },
  "bloodSettled": {
    "scores": {
      "source-auto": {
        "SlopLang": {
          "wall": 4.8650505,
          "cpu": 8.7485,
          "rss": 552.0
        },
        "Blood": {
          "wall": 5.7805015,
          "cpu": 10.3015,
          "rss": 3532.0
        },
        "Previous": {
          "wall": 5.160309,
          "cpu": 8.6845,
          "rss": 752.0
        }
      },
      "source-one": {
        "SlopLang": {
          "wall": 7.970559,
          "cpu": 7.743,
          "rss": 756.0
        },
        "Blood": {
          "wall": 9.477374000000001,
          "cpu": 9.1165,
          "rss": 3576.0
        },
        "Previous": {
          "wall": 8.029654,
          "cpu": 7.879,
          "rss": 556.0
        }
      },
      "source-disk": {
        "SlopLang": {
          "wall": 5.2230545,
          "cpu": 9.297,
          "rss": 552.0
        },
        "Blood": {
          "wall": 6.068727,
          "cpu": 10.684000000000001,
          "rss": 3566.0
        },
        "Previous": {
          "wall": 5.237103,
          "cpu": 9.203,
          "rss": 548.0
        }
      },
      "source-deep": {
        "SlopLang": {
          "wall": 5.949528,
          "cpu": 9.812,
          "rss": 756.0
        },
        "Blood": {
          "wall": 7.9740895,
          "cpu": 13.280999999999999,
          "rss": 3832.0
        },
        "Previous": {
          "wall": 5.861912,
          "cpu": 9.9165,
          "rss": 546.0
        }
      },
      "source-level": {
        "SlopLang": {
          "wall": 7.829045499999999,
          "cpu": 7.711,
          "rss": 554.0
        },
        "Blood": {
          "wall": 9.044509999999999,
          "cpu": 8.9105,
          "rss": 3560.0
        },
        "Previous": {
          "wall": 8.012287,
          "cpu": 7.8260000000000005,
          "rss": 656.0
        }
      },
      "mixed-bytes": {
        "SlopLang": {
          "wall": 2.6227085,
          "cpu": 4.407500000000001,
          "rss": 652.0
        },
        "Blood": {
          "wall": 3.7468985,
          "cpu": 5.822,
          "rss": 3498.0
        },
        "Previous": {
          "wall": 2.6937930000000003,
          "cpu": 4.5845,
          "rss": 652.0
        }
      },
      "mixed-disk": {
        "SlopLang": {
          "wall": 3.788348,
          "cpu": 3.6225,
          "rss": 556.0
        },
        "Blood": {
          "wall": 4.8724715,
          "cpu": 4.7165,
          "rss": 3810.0
        },
        "Previous": {
          "wall": 3.9172275,
          "cpu": 3.8165,
          "rss": 552.0
        }
      },
      "mixed-links": {
        "SlopLang": {
          "wall": 2.704335,
          "cpu": 4.444,
          "rss": 552.0
        },
        "Blood": {
          "wall": 3.8936585,
          "cpu": 6.3065,
          "rss": 3546.0
        },
        "Previous": {
          "wall": 2.7030745,
          "cpu": 4.365,
          "rss": 756.0
        }
      },
      "big-bytes": {
        "SlopLang": {
          "wall": 369.00178900000003,
          "cpu": 709.8085,
          "rss": 4320.0,
          "sumrss": 8368.0,
          "pss": 8249.5
        },
        "Blood": {
          "wall": 469.284202,
          "cpu": 828.6615,
          "rss": 63506.0,
          "sumrss": 59052.0,
          "pss": 57019.0
        },
        "Previous": {
          "wall": 393.1195645,
          "cpu": 720.1904999999999,
          "rss": 14640.0
        }
      },
      "big-disk": {
        "SlopLang": {
          "wall": 366.70669350000003,
          "cpu": 711.6334999999999,
          "rss": 4320.0,
          "sumrss": 8712.0,
          "pss": 8600.5
        },
        "Blood": {
          "wall": 473.856413,
          "cpu": 820.761,
          "rss": 63592.0,
          "sumrss": 58074.0,
          "pss": 56069.0
        },
        "Previous": {
          "wall": 392.67582100000004,
          "cpu": 720.6785,
          "rss": 14640.0
        }
      },
      "big-level": {
        "SlopLang": {
          "wall": 383.30332999999996,
          "cpu": 710.877,
          "rss": 4320.0,
          "sumrss": 8332.0,
          "pss": 8216.0
        },
        "Blood": {
          "wall": 468.4397365,
          "cpu": 822.4145,
          "rss": 55540.0,
          "sumrss": 59232.0,
          "pss": 57253.0
        },
        "Previous": {
          "wall": 405.41889249999997,
          "cpu": 722.2335,
          "rss": 14640.0
        }
      },
      "big-one": {
        "SlopLang": {
          "wall": 680.907053,
          "cpu": 677.0525,
          "rss": 7920.0,
          "sumrss": 7976.0,
          "pss": 7976.0
        },
        "Blood": {
          "wall": 770.6231170000001,
          "cpu": 768.1305,
          "rss": 51352.0,
          "sumrss": 51522.0,
          "pss": 49677.0
        },
        "Previous": {
          "wall": 682.059514,
          "cpu": 680.2135000000001,
          "rss": 7920.0
        }
      }
    },
    "detail": {
      "source-auto": {
        "count": 20,
        "rounds": 60,
        "sooner": 50,
        "wall": [
          0.82459376727903,
          0.9566676313515281
        ],
        "cpu": [
          0.8190276911953173,
          0.8709794848180449
        ],
        "rss": [
          0.16765841617112937,
          0.19482965365438218
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 2
      },
      "source-one": {
        "count": 20,
        "rounds": 60,
        "sooner": 56,
        "wall": [
          0.8298760331638487,
          0.903953538728751
        ],
        "cpu": [
          0.8278920649139287,
          0.887098424212904
        ],
        "rss": [
          0.17462889694379075,
          0.2034025019505273
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 1
      },
      "source-disk": {
        "count": 64,
        "rounds": 60,
        "sooner": 50,
        "wall": [
          0.8146228706651676,
          0.9667996696401996
        ],
        "cpu": [
          0.8265230924934744,
          0.8880083832882308
        ],
        "rss": [
          0.16691946650543377,
          0.19374950636704866
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 2
      },
      "source-deep": {
        "count": 256,
        "rounds": 60,
        "sooner": 51,
        "wall": [
          0.7017983593207666,
          0.8433160811466364
        ],
        "cpu": [
          0.7074056130431161,
          0.7492365166663306
        ],
        "rss": [
          0.15591734331139812,
          0.18282406060539338
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 2
      },
      "source-level": {
        "count": 12,
        "rounds": 60,
        "sooner": 55,
        "wall": [
          0.8335536882357368,
          0.9117400303607132
        ],
        "cpu": [
          0.8291432427221781,
          0.8934647727676701
        ],
        "rss": [
          0.16775053919344265,
          0.19438700865134168
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 1
      },
      "mixed-bytes": {
        "count": 20,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.6716018426573565,
          0.7581225167077059
        ],
        "cpu": [
          0.7310422889936643,
          0.7827858878004466
        ],
        "rss": [
          0.1658416626559265,
          0.19635682354500814
        ],
        "rows": 4430,
        "bytes": 34374128824,
        "cpus": 2
      },
      "mixed-disk": {
        "count": 16,
        "rounds": 60,
        "sooner": 55,
        "wall": [
          0.769078927403562,
          0.8958895305185676
        ],
        "cpu": [
          0.7520670854122666,
          0.8308164752753191
        ],
        "rss": [
          0.15519663462999078,
          0.17803715533225492
        ],
        "rows": 4430,
        "bytes": 34374128824,
        "cpus": 1
      },
      "mixed-links": {
        "count": 100,
        "rounds": 60,
        "sooner": 55,
        "wall": [
          0.6558321099932414,
          0.7756697607658426
        ],
        "cpu": [
          0.6582352664114299,
          0.7240370718470613
        ],
        "rss": [
          0.16304972599975454,
          0.1933923750450776
        ],
        "rows": 4430,
        "bytes": 34374128824,
        "cpus": 2
      },
      "big-bytes": {
        "count": 20,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.7740380771648854,
          0.8512715364405208
        ],
        "cpu": [
          0.846315547395671,
          0.8643478500989991
        ],
        "rss": [
          0.06899310602357699,
          0.0732436505326457
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.137258432842473,
          0.14930903399998752
        ],
        "pss": [
          0.14013054641253972,
          0.15276134007515654
        ],
        "cpus": 2
      },
      "big-disk": {
        "count": 20,
        "rounds": 60,
        "sooner": 59,
        "wall": [
          0.757837655545567,
          0.8185591739907031
        ],
        "cpu": [
          0.8535530581405851,
          0.8703684229672308
        ],
        "rss": [
          0.06905002724839783,
          0.0729471143069696
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.13752712254823177,
          0.1500501696926129
        ],
        "pss": [
          0.14009096967171017,
          0.15347010323745328
        ],
        "cpus": 2
      },
      "big-level": {
        "count": 32,
        "rounds": 60,
        "sooner": 58,
        "wall": [
          0.7871032572877337,
          0.8589229377846612
        ],
        "cpu": [
          0.8472055029794541,
          0.8692443337553912
        ],
        "rss": [
          0.07444932657502726,
          0.07783874115294197
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.13489041808345414,
          0.14479736633904197
        ],
        "pss": [
          0.1375751308518058,
          0.1478930677168616
        ],
        "cpus": 2
      },
      "big-one": {
        "count": 20,
        "rounds": 60,
        "sooner": 60,
        "wall": [
          0.8721508414254772,
          0.9004868915691254
        ],
        "cpu": [
          0.8719367655757418,
          0.9000638460207159
        ],
        "rss": [
          0.15395220602043638,
          0.1544074289843316
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.154864468530037,
          0.1553122627891659
        ],
        "pss": [
          0.16060394293914598,
          0.16106762880073267
        ],
        "cpus": 1
      }
    },
    "transfers": {
      "source-auto": {
        "SlopLang": 7098,
        "Previous": 77018
      },
      "source-disk": {
        "SlopLang": 20938,
        "Previous": 83962
      },
      "source-deep": {
        "SlopLang": 115672,
        "Previous": 115672
      },
      "mixed-bytes": {
        "SlopLang": 13379,
        "Previous": 13379
      },
      "mixed-links": {
        "SlopLang": 12924,
        "Previous": 12924
      },
      "big-bytes": {
        "SlopLang": 933668,
        "Previous": 7042314
      },
      "big-disk": {
        "SlopLang": 933662,
        "Previous": 7042308
      },
      "big-level": {
        "SlopLang": 932836,
        "Previous": 7039994
      }
    }
  },
  "bloodRanked": {
    "scores": {
      "source-auto": {
        "SlopLang": {
          "wall": 5.043084,
          "cpu": 9.248000000000001,
          "rss": 546.0
        },
        "Blood": {
          "wall": 5.8085474999999995,
          "cpu": 10.354,
          "rss": 3440.0
        }
      },
      "source-one": {
        "SlopLang": {
          "wall": 8.2673795,
          "cpu": 8.064499999999999,
          "rss": 756.0
        },
        "Blood": {
          "wall": 9.3820135,
          "cpu": 9.161999999999999,
          "rss": 3592.0
        }
      },
      "source-disk": {
        "SlopLang": {
          "wall": 5.298698,
          "cpu": 9.448,
          "rss": 544.0
        },
        "Blood": {
          "wall": 6.1623635,
          "cpu": 10.855,
          "rss": 3474.0
        }
      },
      "source-deep": {
        "SlopLang": {
          "wall": 5.9462285,
          "cpu": 10.1565,
          "rss": 756.0
        },
        "Blood": {
          "wall": 8.1664645,
          "cpu": 13.652000000000001,
          "rss": 3732.0
        }
      },
      "source-level": {
        "SlopLang": {
          "wall": 8.214352,
          "cpu": 8.087499999999999,
          "rss": 552.0
        },
        "Blood": {
          "wall": 9.366815500000001,
          "cpu": 9.169,
          "rss": 3544.0
        }
      },
      "mixed-bytes": {
        "SlopLang": {
          "wall": 2.805796,
          "cpu": 4.6240000000000006,
          "rss": 652.0
        },
        "Blood": {
          "wall": 3.7525905,
          "cpu": 5.909,
          "rss": 3564.0
        }
      },
      "mixed-disk": {
        "SlopLang": {
          "wall": 4.0775,
          "cpu": 3.9635,
          "rss": 764.0
        },
        "Blood": {
          "wall": 5.019118499999999,
          "cpu": 4.879,
          "rss": 3818.0
        }
      },
      "mixed-links": {
        "SlopLang": {
          "wall": 2.788505,
          "cpu": 4.6375,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.9510674999999997,
          "cpu": 6.390000000000001,
          "rss": 3448.0
        }
      },
      "big-bytes": {
        "SlopLang": {
          "wall": 374.1010375,
          "cpu": 721.436,
          "rss": 14640.0,
          "sumrss": 14854.0,
          "pss": 14854.0
        },
        "Blood": {
          "wall": 474.590771,
          "cpu": 825.6435,
          "rss": 63478.0,
          "sumrss": 58010.0,
          "pss": 55985.0
        }
      },
      "big-disk": {
        "SlopLang": {
          "wall": 371.6190975,
          "cpu": 721.812,
          "rss": 14640.0,
          "sumrss": 14832.0,
          "pss": 14832.0
        },
        "Blood": {
          "wall": 466.08075699999995,
          "cpu": 831.8009999999999,
          "rss": 63510.0,
          "sumrss": 63688.0,
          "pss": 61699.0
        }
      },
      "big-level": {
        "SlopLang": {
          "wall": 377.01585850000004,
          "cpu": 725.4825000000001,
          "rss": 14640.0,
          "sumrss": 13798.0,
          "pss": 13798.0
        },
        "Blood": {
          "wall": 474.3938655,
          "cpu": 825.626,
          "rss": 55626.0,
          "sumrss": 58080.0,
          "pss": 56057.5
        }
      },
      "big-one": {
        "SlopLang": {
          "wall": 687.5497835,
          "cpu": 685.526,
          "rss": 7920.0,
          "sumrss": 7972.0,
          "pss": 7972.0
        },
        "Blood": {
          "wall": 775.5575625,
          "cpu": 773.525,
          "rss": 51402.0,
          "sumrss": 51492.0,
          "pss": 49706.5
        }
      }
    },
    "detail": {
      "source-auto": {
        "count": 20,
        "rounds": 30,
        "sooner": 25,
        "wall": [
          0.849883535253906,
          0.9965906024389959
        ],
        "cpu": [
          0.8587799992203132,
          0.927074575162132
        ],
        "rss": [
          0.16041899612066784,
          0.1973823354760165
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 2
      },
      "source-one": {
        "count": 20,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8502021462520023,
          0.9177840764198294
        ],
        "cpu": [
          0.837909856383628,
          0.8959178253870826
        ],
        "rss": [
          0.16353986278292015,
          0.20285544302966452
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 1
      },
      "source-disk": {
        "count": 64,
        "rounds": 30,
        "sooner": 24,
        "wall": [
          0.7983115103063615,
          1.0094913875099378
        ],
        "cpu": [
          0.852710701266059,
          0.9113771087085981
        ],
        "rss": [
          0.1568396328065886,
          0.1955479254157478
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 2
      },
      "source-deep": {
        "count": 256,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.6837131887516534,
          0.8427118386743788
        ],
        "cpu": [
          0.719794026095379,
          0.7759345105008972
        ],
        "rss": [
          0.1589815295996139,
          0.19151507755911237
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 2
      },
      "source-level": {
        "count": 12,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8602636836835373,
          0.9158645450301053
        ],
        "cpu": [
          0.8605362395847537,
          0.9119163318394072
        ],
        "rss": [
          0.15919001641346664,
          0.1951439688807903
        ],
        "rows": 4694,
        "bytes": 73000241,
        "cpus": 1
      },
      "mixed-bytes": {
        "count": 20,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7186636821177051,
          0.8574361600149525
        ],
        "cpu": [
          0.7435787182857394,
          0.8455357640476976
        ],
        "rss": [
          0.16254184644838082,
          0.20126089642516976
        ],
        "rows": 4430,
        "bytes": 34374128824,
        "cpus": 2
      },
      "mixed-disk": {
        "count": 16,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7355404904890632,
          0.8437144934366974
        ],
        "cpu": [
          0.7392846398929541,
          0.8423857131516779
        ],
        "rss": [
          0.16397435980263092,
          0.19824912607727901
        ],
        "rows": 4430,
        "bytes": 34374128824,
        "cpus": 1
      },
      "mixed-links": {
        "count": 100,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.6533187333636842,
          0.788385144702195
        ],
        "cpu": [
          0.6747812603046627,
          0.7609011357522482
        ],
        "rss": [
          0.16981361607237064,
          0.21128524529583204
        ],
        "rows": 4430,
        "bytes": 34374128824,
        "cpus": 2
      },
      "big-bytes": {
        "count": 20,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.7840210576499494,
          0.8873681539795428
        ],
        "cpu": [
          0.8635565211448767,
          0.8847739244841457
        ],
        "rss": [
          0.23388778517839617,
          0.25299569249214776
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.23182191556928197,
          0.2503176749245949
        ],
        "pss": [
          0.23949742906562616,
          0.25958653916985897
        ],
        "cpus": 2
      },
      "big-disk": {
        "count": 20,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7767089839687948,
          0.8664528441543734
        ],
        "cpu": [
          0.8559119132030165,
          0.8777272019684722
        ],
        "rss": [
          0.23181065107006232,
          0.24894887689940945
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.22407811589658172,
          0.24508677599359927
        ],
        "pss": [
          0.23173527961483983,
          0.25407545686788785
        ],
        "cpus": 2
      },
      "big-level": {
        "count": 32,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7909260221095014,
          0.8794608214444004
        ],
        "cpu": [
          0.8585248854287821,
          0.8833351080577713
        ],
        "rss": [
          0.25017737114820665,
          0.2646391431052425
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.22254350185214414,
          0.24487837846147767
        ],
        "pss": [
          0.23016622741461487,
          0.25477470315153994
        ],
        "cpus": 2
      },
      "big-one": {
        "count": 20,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8697105783041809,
          0.8934294800526561
        ],
        "cpu": [
          0.871154213247122,
          0.8929833063997485
        ],
        "rss": [
          0.15386176534418955,
          0.15432462635006522
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.1549066878895553,
          0.1553611859579772
        ],
        "pss": [
          0.16059173186945538,
          0.1610089019591582
        ],
        "cpus": 1
      }
    }
  },
  "bloodBranches": {
    "scores": {
      "source-root": {
        "SlopLang": {
          "wall": 4.809839500000001,
          "cpu": 8.8765,
          "rss": 756.0
        },
        "Blood": {
          "wall": 6.098681,
          "cpu": 10.834,
          "rss": 3546.0
        }
      },
      "source-disk": {
        "SlopLang": {
          "wall": 4.9673300000000005,
          "cpu": 9.1415,
          "rss": 550.0
        },
        "Blood": {
          "wall": 6.128775,
          "cpu": 10.8,
          "rss": 3542.0
        }
      },
      "source-all": {
        "SlopLang": {
          "wall": 4.834188,
          "cpu": 8.834,
          "rss": 754.0
        },
        "Blood": {
          "wall": 6.1901205,
          "cpu": 10.945,
          "rss": 3426.0
        }
      },
      "mixed-bytes": {
        "SlopLang": {
          "wall": 2.591597,
          "cpu": 4.374499999999999,
          "rss": 652.0
        },
        "Blood": {
          "wall": 3.839073,
          "cpu": 6.058999999999999,
          "rss": 3556.0
        }
      },
      "mixed-disk": {
        "SlopLang": {
          "wall": 2.609647,
          "cpu": 4.373,
          "rss": 752.0
        },
        "Blood": {
          "wall": 3.6262809999999996,
          "cpu": 5.552,
          "rss": 3564.0
        }
      },
      "mixed-links": {
        "SlopLang": {
          "wall": 2.4458365,
          "cpu": 4.17,
          "rss": 756.0
        },
        "Blood": {
          "wall": 3.2801109999999998,
          "cpu": 5.3294999999999995,
          "rss": 3472.0
        }
      },
      "big-bytes": {
        "SlopLang": {
          "wall": 346.4975965,
          "cpu": 665.877,
          "rss": 12000.0,
          "sumrss": 10764.0,
          "pss": 10764.0
        },
        "Blood": {
          "wall": 482.1892095,
          "cpu": 848.697,
          "rss": 55680.0,
          "sumrss": 61496.0,
          "pss": 59465.0
        }
      },
      "big-disk": {
        "SlopLang": {
          "wall": 374.11292749999996,
          "cpu": 726.6434999999999,
          "rss": 12000.0,
          "sumrss": 10220.0,
          "pss": 10220.0
        },
        "Blood": {
          "wall": 499.966856,
          "cpu": 854.5640000000001,
          "rss": 55700.0,
          "sumrss": 58896.0,
          "pss": 56879.0
        }
      },
      "big-links": {
        "SlopLang": {
          "wall": 340.2955055,
          "cpu": 649.6635,
          "rss": 11040.0,
          "sumrss": 9806.0,
          "pss": 9806.0
        },
        "Blood": {
          "wall": 392.4350045,
          "cpu": 749.373,
          "rss": 16550.0,
          "sumrss": 16594.0,
          "pss": 14559.0
        }
      },
      "big-all": {
        "SlopLang": {
          "wall": 346.5767475,
          "cpu": 672.9985,
          "rss": 12000.0,
          "sumrss": 12308.0,
          "pss": 12308.0
        },
        "Blood": {
          "wall": 509.4524615,
          "cpu": 868.2695,
          "rss": 63808.0,
          "sumrss": 58152.0,
          "pss": 56105.0
        }
      }
    },
    "detail": {
      "source-root": {
        "count": 26,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7601592852840514,
          0.8547552421385983
        ],
        "cpu": [
          0.7953961665981204,
          0.8318579087486181
        ],
        "rss": [
          0.16545791495999157,
          0.20271665728643545
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-disk": {
        "count": 557,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.7510648114620297,
          0.8747789421695138
        ],
        "cpu": [
          0.8289288897669247,
          0.8786853891538372
        ],
        "rss": [
          0.16221090106375943,
          0.1993054309961902
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-all": {
        "count": 969,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7610328246917949,
          0.8310571849238733
        ],
        "cpu": [
          0.7864635741461676,
          0.826524500891338
        ],
        "rss": [
          0.16730137139206386,
          0.20669970711272642
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "mixed-bytes": {
        "count": 70,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6548626295906376,
          0.7430661008059868
        ],
        "cpu": [
          0.6984172563351723,
          0.7500747649984086
        ],
        "rss": [
          0.1648107845068067,
          0.20076077111014526
        ],
        "rows": 4430,
        "bytes": 34374128824
      },
      "mixed-disk": {
        "count": 70,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6821917368875925,
          0.7919901238276874
        ],
        "cpu": [
          0.7537923104177044,
          0.8039930263202888
        ],
        "rss": [
          0.16687952155118208,
          0.20426343129579938
        ],
        "rows": 4430,
        "bytes": 34374128824
      },
      "mixed-links": {
        "count": 70,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.6834538666432706,
          0.8013299221093451
        ],
        "cpu": [
          0.7491789625468434,
          0.7979805892721213
        ],
        "rss": [
          0.1726061336107572,
          0.20841111618943073
        ],
        "rows": 4430,
        "bytes": 34374128824
      },
      "big-bytes": {
        "count": 2161,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.710754468476785,
          0.7977133557354905
        ],
        "cpu": [
          0.7746257218990563,
          0.7965473293261133
        ],
        "rss": [
          0.2022940856680132,
          0.21514392188797585
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.1632047464198231,
          0.18603796268465783
        ],
        "pss": [
          0.16890839798404,
          0.1925510624991967
        ]
      },
      "big-disk": {
        "count": 81,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.74840907671946,
          0.8433578401492341
        ],
        "cpu": [
          0.8385980014303515,
          0.8677217721455542
        ],
        "rss": [
          0.2036436067107346,
          0.21567014549902688
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.16222701811513893,
          0.18831997292496977
        ],
        "pss": [
          0.16883503246536521,
          0.19509685960460754
        ]
      },
      "big-links": {
        "count": 2161,
        "rounds": 30,
        "sooner": 24,
        "wall": [
          0.8374911954537994,
          0.9443499428787215
        ],
        "cpu": [
          0.8521379797023906,
          0.8818053653277075
        ],
        "rss": [
          0.6429991331800265,
          0.6808681258383554
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.519320784174942,
          0.6264451848943188
        ],
        "pss": [
          0.5928211334170036,
          0.716348145050161
        ]
      },
      "big-all": {
        "count": 77601,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6577772530071212,
          0.7334376779612232
        ],
        "cpu": [
          0.7562887289632818,
          0.7815721680935522
        ],
        "rss": [
          0.18903375342927842,
          0.20390976471700545
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.19991088752338937,
          0.21308437705397335
        ],
        "pss": [
          0.20656921099487027,
          0.22128088893526182
        ]
      }
    }
  },
  "bloodSubtrees": {
    "scores": {
      "source-root": {
        "SlopLang": {
          "wall": 8.2669015,
          "cpu": 8.065999999999999,
          "rss": 764.0
        },
        "Blood": {
          "wall": 9.766991,
          "cpu": 9.6275,
          "rss": 3572.0
        }
      },
      "source-disk": {
        "SlopLang": {
          "wall": 8.605529,
          "cpu": 8.395,
          "rss": 554.0
        },
        "Blood": {
          "wall": 10.0910425,
          "cpu": 9.910499999999999,
          "rss": 3518.0
        }
      },
      "source-all": {
        "SlopLang": {
          "wall": 8.168304500000001,
          "cpu": 7.9335,
          "rss": 758.0
        },
        "Blood": {
          "wall": 10.000383,
          "cpu": 9.7985,
          "rss": 3460.0
        }
      },
      "mixed-bytes": {
        "SlopLang": {
          "wall": 3.893019,
          "cpu": 3.795,
          "rss": 656.0
        },
        "Blood": {
          "wall": 5.542745,
          "cpu": 5.4085,
          "rss": 3834.0
        }
      },
      "mixed-disk": {
        "SlopLang": {
          "wall": 4.074427,
          "cpu": 3.939,
          "rss": 552.0
        },
        "Blood": {
          "wall": 5.1404145,
          "cpu": 5.0245,
          "rss": 3812.0
        }
      },
      "mixed-links": {
        "SlopLang": {
          "wall": 3.830556,
          "cpu": 3.7355,
          "rss": 548.0
        },
        "Blood": {
          "wall": 4.983581,
          "cpu": 4.8065,
          "rss": 3574.0
        }
      },
      "big-bytes": {
        "SlopLang": {
          "wall": 632.002832,
          "cpu": 629.9625000000001,
          "rss": 6480.0
        },
        "Blood": {
          "wall": 811.5830344999999,
          "cpu": 808.0405000000001,
          "rss": 51380.0
        }
      },
      "big-disk": {
        "SlopLang": {
          "wall": 695.418576,
          "cpu": 692.6279999999999,
          "rss": 6480.0
        },
        "Blood": {
          "wall": 812.3867805,
          "cpu": 809.7584999999999,
          "rss": 51378.0
        }
      },
      "big-links": {
        "SlopLang": {
          "wall": 615.7295145,
          "cpu": 613.527,
          "rss": 6000.0
        },
        "Blood": {
          "wall": 704.7993610000001,
          "cpu": 701.15,
          "rss": 14060.0
        }
      },
      "big-all": {
        "SlopLang": {
          "wall": 632.098787,
          "cpu": 628.4425,
          "rss": 6720.0
        },
        "Blood": {
          "wall": 820.362737,
          "cpu": 816.7165,
          "rss": 51374.0
        }
      }
    },
    "detail": {
      "source-root": {
        "count": 26,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7876700208229076,
          0.8537406777180707
        ],
        "cpu": [
          0.7829237086431243,
          0.8510748550806437
        ],
        "rss": [
          0.17215087990293215,
          0.2106309319116907
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-disk": {
        "count": 557,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8414361405106997,
          0.930425704692838
        ],
        "cpu": [
          0.8329065823220494,
          0.8949879045199217
        ],
        "rss": [
          0.16439838166584017,
          0.200703008251539
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-all": {
        "count": 969,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7984618795294209,
          0.8583001754171372
        ],
        "cpu": [
          0.7962419869780951,
          0.8551335404166301
        ],
        "rss": [
          0.1709928358678355,
          0.20992436978763654
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "mixed-bytes": {
        "count": 70,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6606384453993188,
          0.7518821672102071
        ],
        "cpu": [
          0.6567113752764835,
          0.747643285369875
        ],
        "rss": [
          0.1512686605891018,
          0.18581266044727124
        ],
        "rows": 4430,
        "bytes": 34374128824
      },
      "mixed-disk": {
        "count": 70,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.7192876481584283,
          0.879931514619101
        ],
        "cpu": [
          0.7232488286541331,
          0.8022330781103582
        ],
        "rss": [
          0.15004263916013497,
          0.1822274059822808
        ],
        "rows": 4430,
        "bytes": 34374128824
      },
      "mixed-links": {
        "count": 70,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7025492445095431,
          0.8416187064456581
        ],
        "cpu": [
          0.7452394697351,
          0.8455164288808532
        ],
        "rss": [
          0.15802720717521357,
          0.19037305636107937
        ],
        "rows": 4430,
        "bytes": 34374128824
      },
      "big-bytes": {
        "count": 2161,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7711856409924955,
          0.8080585091677107
        ],
        "cpu": [
          0.7717652760379152,
          0.8078970554268474
        ],
        "rss": [
          0.12587811669808302,
          0.1262782264277228
        ],
        "rows": 395601,
        "bytes": 73055441
      },
      "big-disk": {
        "count": 81,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8376680742624402,
          0.8792216273369412
        ],
        "cpu": [
          0.8380726718115996,
          0.8773290406849301
        ],
        "rss": [
          0.12582912125196202,
          0.12625219234431215
        ],
        "rows": 395601,
        "bytes": 73055441
      },
      "big-links": {
        "count": 2161,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8676172341370134,
          0.9114000079018308
        ],
        "cpu": [
          0.8689362955221459,
          0.9106235851896816
        ],
        "rss": [
          0.4248451017341958,
          0.42961022541800825
        ],
        "rows": 395601,
        "bytes": 73055441
      },
      "big-all": {
        "count": 77601,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7617309458640388,
          0.8003811092720464
        ],
        "cpu": [
          0.7609591385596732,
          0.7971846875594448
        ],
        "rss": [
          0.13048226449767958,
          0.13101115493602608
        ],
        "rows": 395601,
        "bytes": 73055441
      }
    }
  },
  "bloodSpace": {
    "scores": {
      "source-disk-1": {
        "SlopLang": {
          "wall": 8.042518999999999,
          "cpu": 7.893,
          "rss": 760.0
        },
        "Blood": {
          "wall": 9.2876935,
          "cpu": 9.1525,
          "rss": 3586.0
        }
      },
      "source-disk-2": {
        "SlopLang": {
          "wall": 4.6538695,
          "cpu": 8.7265,
          "rss": 548.0
        },
        "Blood": {
          "wall": 5.80661,
          "cpu": 10.336500000000001,
          "rss": 3456.0
        }
      },
      "source-bytes-1": {
        "SlopLang": {
          "wall": 7.836348,
          "cpu": 7.6419999999999995,
          "rss": 756.0
        },
        "Blood": {
          "wall": 9.421496,
          "cpu": 9.25,
          "rss": 3558.0
        }
      },
      "source-bytes-2": {
        "SlopLang": {
          "wall": 4.550797,
          "cpu": 8.2575,
          "rss": 758.0
        },
        "Blood": {
          "wall": 5.9250805,
          "cpu": 10.5165,
          "rss": 3446.0
        }
      },
      "source-local-1": {
        "SlopLang": {
          "wall": 7.939226,
          "cpu": 7.8095,
          "rss": 552.0
        },
        "Blood": {
          "wall": 9.219136500000001,
          "cpu": 9.064,
          "rss": 3564.0
        }
      },
      "source-local-2": {
        "SlopLang": {
          "wall": 4.572496,
          "cpu": 8.597000000000001,
          "rss": 552.0
        },
        "Blood": {
          "wall": 5.880853999999999,
          "cpu": 10.515,
          "rss": 3438.0
        }
      },
      "mixed-disk-1": {
        "SlopLang": {
          "wall": 3.9059030000000003,
          "cpu": 3.8005,
          "rss": 760.0
        },
        "Blood": {
          "wall": 4.619948,
          "cpu": 4.512499999999999,
          "rss": 3802.0
        }
      },
      "mixed-disk-2": {
        "SlopLang": {
          "wall": 2.3718975,
          "cpu": 3.9930000000000003,
          "rss": 548.0
        },
        "Blood": {
          "wall": 3.3379185,
          "cpu": 5.0095,
          "rss": 3808.0
        }
      },
      "mixed-bytes-1": {
        "SlopLang": {
          "wall": 3.7558654999999996,
          "cpu": 3.641,
          "rss": 556.0
        },
        "Blood": {
          "wall": 5.123239,
          "cpu": 4.992,
          "rss": 3820.0
        }
      },
      "mixed-bytes-2": {
        "SlopLang": {
          "wall": 2.1889715,
          "cpu": 3.594,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.7414285,
          "cpu": 5.8395,
          "rss": 3752.0
        }
      },
      "mixed-local-1": {
        "SlopLang": {
          "wall": 3.5476655,
          "cpu": 3.4450000000000003,
          "rss": 548.0
        },
        "Blood": {
          "wall": 4.5740525000000005,
          "cpu": 4.439500000000001,
          "rss": 3808.0
        }
      },
      "mixed-local-2": {
        "SlopLang": {
          "wall": 2.2703975,
          "cpu": 3.8625,
          "rss": 542.0
        },
        "Blood": {
          "wall": 3.3930605,
          "cpu": 4.9085,
          "rss": 3714.0
        }
      }
    },
    "detail": {
      "source-disk-1": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8337400988357873,
          0.9137040228336146
        ],
        "cpu": [
          0.8268525988844239,
          0.8882137613251724
        ],
        "rss": [
          0.16973792043700905,
          0.20841546656491292
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-disk-2": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7765574468527329,
          0.8414353224183788
        ],
        "cpu": [
          0.8044842785633748,
          0.8611508320074804
        ],
        "rss": [
          0.16094072697323114,
          0.19593027937728036
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-bytes-1": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7950473947769002,
          0.856413372447972
        ],
        "cpu": [
          0.7951455825073801,
          0.8522464016179871
        ],
        "rss": [
          0.16596408539918217,
          0.2064465653283206
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-bytes-2": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.716736714556926,
          0.8392918587743383
        ],
        "cpu": [
          0.7603340522468868,
          0.8196619503024668
        ],
        "rss": [
          0.17416823334467066,
          0.21482362007044492
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-local-1": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7997695519113002,
          0.8904989914568214
        ],
        "cpu": [
          0.8149189552566476,
          0.8934630413877815
        ],
        "rss": [
          0.16459996897463533,
          0.19945430967554942
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "source-local-2": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7329898033314356,
          0.8163725189735858
        ],
        "cpu": [
          0.7883019975326006,
          0.8572866963455769
        ],
        "rss": [
          0.1639132929951949,
          0.2004132341966125
        ],
        "rows": 4694,
        "bytes": 73000241
      },
      "mixed-disk-1": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7638683063026404,
          0.8809081463566653
        ],
        "cpu": [
          0.7630463854191868,
          0.8748903064630242
        ],
        "rss": [
          0.15681380213873236,
          0.19337999963841204
        ],
        "rows": 4418,
        "bytes": 34374128657
      },
      "mixed-disk-2": {
        "count": 1,
        "rounds": 30,
        "sooner": 27,
        "wall": [
          0.651330947830592,
          0.8309176906649276
        ],
        "cpu": [
          0.7180714388955783,
          0.83205403164335
        ],
        "rss": [
          0.14893102184490778,
          0.18411017555598738
        ],
        "rows": 4418,
        "bytes": 34374128657
      },
      "mixed-bytes-1": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6816919434771788,
          0.7625180459801619
        ],
        "cpu": [
          0.6770552964207214,
          0.7606021173068993
        ],
        "rss": [
          0.15225858945221085,
          0.18827192909571763
        ],
        "rows": 4418,
        "bytes": 34374128657
      },
      "mixed-bytes-2": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5718314876890724,
          0.6493345867261086
        ],
        "cpu": [
          0.6171780277270746,
          0.7072782525834945
        ],
        "rss": [
          0.16033392304827518,
          0.19772072089715734
        ],
        "rows": 4418,
        "bytes": 34374128657
      },
      "mixed-local-1": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.756860624756104,
          0.8509632281072544
        ],
        "cpu": [
          0.760057374748635,
          0.8497292711348268
        ],
        "rss": [
          0.1458941800404707,
          0.1767652397279114
        ],
        "rows": 4418,
        "bytes": 34374128657
      },
      "mixed-local-2": {
        "count": 1,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6616327168271084,
          0.7984680990866945
        ],
        "cpu": [
          0.7196837197671243,
          0.8059983715923096
        ],
        "rss": [
          0.14752441377317324,
          0.18246712293712392
        ],
        "rows": 4418,
        "bytes": 34374128657
      }
    }
  },
  "bloodScale": {
    "scores": {
      "disk1": {
        "SlopLang": {
          "wall": 601.9485585,
          "cpu": 598.894,
          "rss": 960.0,
          "sumrss": 1180.0,
          "pss": 1162.0
        },
        "Blood": {
          "wall": 756.7396965,
          "cpu": 753.7155,
          "rss": 51338.0,
          "sumrss": 51520.0,
          "pss": 49720.0
        }
      },
      "disk2": {
        "SlopLang": {
          "wall": 340.75914,
          "cpu": 623.6795,
          "rss": 960.0,
          "sumrss": 2428.0,
          "pss": 1262.0
        },
        "Blood": {
          "wall": 467.201556,
          "cpu": 817.5029999999999,
          "rss": 63524.0,
          "sumrss": 63610.0,
          "pss": 61632.5
        }
      },
      "bytes1": {
        "SlopLang": {
          "wall": 582.243291,
          "cpu": 579.298,
          "rss": 960.0,
          "sumrss": 1184.0,
          "pss": 1164.0
        },
        "Blood": {
          "wall": 750.8658539999999,
          "cpu": 748.4984999999999,
          "rss": 51430.0,
          "sumrss": 51490.0,
          "pss": 49674.0
        }
      },
      "bytes2": {
        "SlopLang": {
          "wall": 308.51244399999996,
          "cpu": 606.1310000000001,
          "rss": 960.0,
          "sumrss": 2424.0,
          "pss": 1262.0
        },
        "Blood": {
          "wall": 464.521861,
          "cpu": 816.6245,
          "rss": 63844.0,
          "sumrss": 63900.0,
          "pss": 61920.5
        }
      }
    },
    "detail": {
      "disk1": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.780711654893036,
          0.8163704952207037
        ],
        "cpu": [
          0.7799369100202891,
          0.816606873729256
        ],
        "rss": [
          0.018660773966721104,
          0.01872294735656917
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.02287290705854949,
          0.023000202180903824
        ],
        "pss": [
          0.023368359427411643,
          0.02345351973433768
        ]
      },
      "disk2": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6921515231257751,
          0.7695042656147574
        ],
        "cpu": [
          0.7530569020239458,
          0.8010522740919978
        ],
        "rss": [
          0.015364740230137189,
          0.016474615396078057
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.038493651928635055,
          0.04130649407001948
        ],
        "pss": [
          0.02092413999233401,
          0.02350370188607109
        ]
      },
      "bytes1": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7479402710883826,
          0.7762192408860269
        ],
        "cpu": [
          0.7485106880781911,
          0.7763819677119698
        ],
        "rss": [
          0.018639453246107503,
          0.01871271078474476
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.022916522298040934,
          0.023027041917831878
        ],
        "pss": [
          0.02338921961578623,
          0.02345881511464034
        ]
      },
      "bytes2": {
        "count": 1,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6592538357427492,
          0.7064607411386921
        ],
        "cpu": [
          0.734948634107505,
          0.7644898634671184
        ],
        "rss": [
          0.015186398287018975,
          0.016004028290520417
        ],
        "rows": 395601,
        "bytes": 73055441,
        "sumrss": [
          0.03806013435875538,
          0.04078240532705902
        ],
        "pss": [
          0.020454545521737474,
          0.02187167615616384
        ]
      }
    }
  },
  "bloodRegex": {
    "scores": {
      "fn": {
        "SlopLang": {
          "wall": 43.2332695,
          "cpu": 42.024,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 53.299105,
          "cpu": 51.072,
          "rss": 8072.0
        },
        "ripgrep": {
          "wall": 68.889371,
          "cpu": 68.447,
          "rss": 7812.0
        }
      },
      "trait": {
        "SlopLang": {
          "wall": 38.409769,
          "cpu": 37.8525,
          "rss": 1026.0
        },
        "Blood": {
          "wall": 45.918886,
          "cpu": 45.26649999999999,
          "rss": 8530.0
        },
        "ripgrep": {
          "wall": 60.154019000000005,
          "cpu": 59.783,
          "rss": 7806.0
        }
      },
      "derive": {
        "SlopLang": {
          "wall": 29.966423,
          "cpu": 29.64,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 44.080684500000004,
          "cpu": 43.439499999999995,
          "rss": 8332.0
        },
        "ripgrep": {
          "wall": 61.24644,
          "cpu": 60.819500000000005,
          "rss": 7824.0
        }
      },
      "result": {
        "SlopLang": {
          "wall": 33.897740999999996,
          "cpu": 33.5645,
          "rss": 836.0
        },
        "Blood": {
          "wall": 38.940766499999995,
          "cpu": 38.176500000000004,
          "rss": 8266.0
        },
        "ripgrep": {
          "wall": 59.9682315,
          "cpu": 59.57,
          "rss": 7822.0
        }
      },
      "comment": {
        "SlopLang": {
          "wall": 77.913266,
          "cpu": 76.8925,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 517.6992190000001,
          "cpu": 511.94800000000004,
          "rss": 8536.0
        },
        "ripgrep": {
          "wall": 92.23719750000001,
          "cpu": 91.166,
          "rss": 7836.0
        }
      },
      "impl": {
        "SlopLang": {
          "wall": 30.7256725,
          "cpu": 30.489,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 48.78186,
          "cpu": 47.813500000000005,
          "rss": 8068.0
        },
        "ripgrep": {
          "wall": 59.657987500000004,
          "cpu": 58.835499999999996,
          "rss": 7818.0
        }
      },
      "constant": {
        "SlopLang": {
          "wall": 41.760405500000005,
          "cpu": 40.316500000000005,
          "rss": 832.0
        },
        "Blood": {
          "wall": 52.783734,
          "cpu": 50.179,
          "rss": 8316.0
        },
        "ripgrep": {
          "wall": 70.4327405,
          "cpu": 69.6065,
          "rss": 7812.0
        }
      },
      "unsafe": {
        "SlopLang": {
          "wall": 37.887304,
          "cpu": 37.6185,
          "rss": 1042.0
        },
        "Blood": {
          "wall": 42.2310585,
          "cpu": 40.9045,
          "rss": 8072.0
        },
        "ripgrep": {
          "wall": 60.914202,
          "cpu": 60.085,
          "rss": 7812.0
        }
      }
    },
    "detail": {
      "fn": {
        "count": 49855,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.762499600096175,
          0.8472455699342254
        ],
        "cpu": [
          0.8013889833468009,
          0.836778476522034
        ],
        "rss": [
          0.11002165321116807,
          0.12631032746586984
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "trait": {
        "count": 3743,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8080738308803064,
          0.8574857156160968
        ],
        "cpu": [
          0.8169197014965308,
          0.8630690067090264
        ],
        "rss": [
          0.10256834781927515,
          0.11840569455568282
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "derive": {
        "count": 3090,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6512262469763335,
          0.6914331670239398
        ],
        "cpu": [
          0.6548241461559314,
          0.6935954212470501
        ],
        "rss": [
          0.10704264730018936,
          0.12228746454979277
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "result": {
        "count": 3789,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8602946213400527,
          0.9050313618539078
        ],
        "cpu": [
          0.8690370181690399,
          0.9116651996053349
        ],
        "rss": [
          0.10279975678622758,
          0.11925439548865147
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "comment": {
        "count": 52411,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1479727624113575,
          0.16083495929945904
        ],
        "cpu": [
          0.14853532173792822,
          0.16208427151461038
        ],
        "rss": [
          0.10218771541528895,
          0.11742062033589547
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "impl": {
        "count": 5295,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6272571806529317,
          0.646796507709409
        ],
        "cpu": [
          0.6304245923921772,
          0.6528882246544412
        ],
        "rss": [
          0.10829244501191645,
          0.12468575966828695
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "constant": {
        "count": 53683,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7426571208309252,
          0.8107073867794008
        ],
        "cpu": [
          0.7778639431661841,
          0.8145290846585055
        ],
        "rss": [
          0.10143109363491731,
          0.11787444503063094
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "unsafe": {
        "count": 12242,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8883367460634383,
          0.9396983179233527
        ],
        "cpu": [
          0.9092119204606871,
          0.9560789514729628
        ],
        "rss": [
          0.10833975314809213,
          0.12448759176337419
        ],
        "rows": 2118903,
        "bytes": 73000241
      }
    }
  },
  "bloodCodec": {
    "scores": {
      "numbered": {
        "SlopLang": {
          "wall": 12.389199999999999,
          "cpu": 12.1775,
          "rss": 552.0
        },
        "Blood": {
          "wall": 19.401576,
          "cpu": 19.032,
          "rss": 5622.0
        },
        "ripgrep": {
          "wall": 48.489447999999996,
          "cpu": 47.4765,
          "rss": 5692.0
        },
        "Previous": {
          "wall": 25.9548615,
          "cpu": 25.7225,
          "rss": 756.0
        }
      },
      "joined": {
        "SlopLang": {
          "wall": 13.9320515,
          "cpu": 13.76,
          "rss": 4560.0
        },
        "Blood": {
          "wall": 21.379872,
          "cpu": 21.0075,
          "rss": 9214.0
        },
        "ripgrep": {
          "wall": 18.684398,
          "cpu": 18.456000000000003,
          "rss": 6420.0
        },
        "Previous": {
          "wall": 30.8917,
          "cpu": 30.645,
          "rss": 4800.0
        }
      },
      "source": {
        "SlopLang": {
          "wall": 4.0206,
          "cpu": 3.9105,
          "rss": 2400.0
        },
        "Blood": {
          "wall": 4.4189799999999995,
          "cpu": 4.266,
          "rss": 7072.0
        },
        "ripgrep": {
          "wall": 5.920503999999999,
          "cpu": 5.77,
          "rss": 5764.0
        },
        "Previous": {
          "wall": 6.4716355,
          "cpu": 6.361000000000001,
          "rss": 2400.0
        }
      },
      "shards": {
        "SlopLang": {
          "wall": 4.391788999999999,
          "cpu": 4.291499999999999,
          "rss": 556.0
        },
        "Blood": {
          "wall": 7.242875,
          "cpu": 7.0055,
          "rss": 4920.0
        },
        "ripgrep": {
          "wall": 28.9630735,
          "cpu": 28.19,
          "rss": 5708.0
        },
        "Previous": {
          "wall": 7.463506000000001,
          "cpu": 7.313000000000001,
          "rss": 760.0
        }
      },
      "repeated": {
        "SlopLang": {
          "wall": 3.21813,
          "cpu": 3.1325000000000003,
          "rss": 4320.0
        },
        "Blood": {
          "wall": 4.1923414999999995,
          "cpu": 4.068,
          "rss": 9010.0
        },
        "ripgrep": {
          "wall": 5.7482735,
          "cpu": 5.5809999999999995,
          "rss": 5692.0
        },
        "Previous": {
          "wall": 4.3166795,
          "cpu": 4.195,
          "rss": 4320.0
        }
      },
      "literals": {
        "SlopLang": {
          "wall": 3.8149435,
          "cpu": 3.7185,
          "rss": 2400.0
        },
        "Blood": {
          "wall": 4.559258,
          "cpu": 4.431,
          "rss": 7296.0
        },
        "ripgrep": {
          "wall": 6.3228694999999995,
          "cpu": 6.182,
          "rss": 6438.0
        },
        "Previous": {
          "wall": 6.0412435,
          "cpu": 5.9025,
          "rss": 2400.0
        }
      }
    },
    "detail": {
      "numbered": {
        "count": 11960,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6236109972721371,
          0.6555643965832719
        ],
        "cpu": [
          0.6325814190833012,
          0.6451701613589086
        ],
        "rss": [
          0.10026959328067553,
          0.12317092695755207
        ],
        "rows": 800000,
        "bytes": 12934670,
        "pattern": "fn "
      },
      "joined": {
        "count": 11960,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6443017779816248,
          0.710757705010005
        ],
        "cpu": [
          0.6450344575298493,
          0.660528471287882
        ],
        "rss": [
          0.48913180109043614,
          0.49917164149170185
        ],
        "rows": 800000,
        "bytes": 12934670,
        "pattern": "fn "
      },
      "source": {
        "count": 3037,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8952046758808326,
          0.9348188198965711
        ],
        "cpu": [
          0.9035081622746328,
          0.931548886366748
        ],
        "rss": [
          0.3354328208015631,
          0.3437822899459562
        ],
        "rows": 61150,
        "bytes": 2127985,
        "pattern": "fn "
      },
      "shards": {
        "count": 3037,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5998963156208404,
          0.6181364809147094
        ],
        "cpu": [
          0.6032485188814914,
          0.6162537971336749
        ],
        "rss": [
          0.11321064974716405,
          0.14201667766291465
        ],
        "rows": 61150,
        "bytes": 2127985,
        "pattern": "fn "
      },
      "repeated": {
        "count": 4096,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6736870733801011,
          0.7854800155040831
        ],
        "cpu": [
          0.7399886799709673,
          0.78519134943012
        ],
        "rss": [
          0.4722596747367972,
          0.48141378143823016
        ],
        "rows": 409600,
        "bytes": 6942720,
        "pattern": "fn "
      },
      "literals": {
        "count": 256,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7837175326430191,
          0.8564230564896663
        ],
        "cpu": [
          0.8148385459351217,
          0.8533228663237244
        ],
        "rss": [
          0.326607086963314,
          0.33298992312125303
        ],
        "rows": 16384,
        "bytes": 2114304,
        "pattern": "fn "
      }
    }
  },
  "bloodZstandard": {
    "scores": {
      "numbered": {
        "SlopLang": {
          "wall": 27.279844500000003,
          "cpu": 27.046999999999997,
          "rss": 756.0
        },
        "Blood": {
          "wall": 20.155346,
          "cpu": 19.781,
          "rss": 5612.0
        },
        "ripgrep": {
          "wall": 50.819019499999996,
          "cpu": 49.729,
          "rss": 5712.0
        },
        "Previous": {
          "wall": 16.3477915,
          "cpu": 16.0925,
          "rss": 3382.0
        }
      },
      "joined": {
        "SlopLang": {
          "wall": 32.418639,
          "cpu": 32.167,
          "rss": 4800.0
        },
        "Blood": {
          "wall": 22.4418375,
          "cpu": 22.116999999999997,
          "rss": 9240.0
        },
        "ripgrep": {
          "wall": 19.7514845,
          "cpu": 19.5195,
          "rss": 6408.0
        },
        "Previous": {
          "wall": 19.731882499999998,
          "cpu": 19.500500000000002,
          "rss": 6408.0
        }
      },
      "source": {
        "SlopLang": {
          "wall": 6.856356,
          "cpu": 6.723,
          "rss": 2400.0
        },
        "Blood": {
          "wall": 4.68715,
          "cpu": 4.524,
          "rss": 7010.0
        },
        "ripgrep": {
          "wall": 6.280467,
          "cpu": 6.143000000000001,
          "rss": 5850.0
        },
        "Previous": {
          "wall": 6.2081479999999996,
          "cpu": 6.074,
          "rss": 5714.0
        }
      },
      "shards": {
        "SlopLang": {
          "wall": 7.850599,
          "cpu": 7.6899999999999995,
          "rss": 556.0
        },
        "Blood": {
          "wall": 7.510975500000001,
          "cpu": 7.3015,
          "rss": 4890.0
        },
        "ripgrep": {
          "wall": 30.3253925,
          "cpu": 29.526,
          "rss": 5706.0
        },
        "Previous": {
          "wall": 5.5075725,
          "cpu": 5.3325,
          "rss": 3384.0
        }
      },
      "repeated": {
        "SlopLang": {
          "wall": 4.6395675,
          "cpu": 4.519,
          "rss": 4320.0
        },
        "Blood": {
          "wall": 4.533547,
          "cpu": 4.417,
          "rss": 8986.0
        },
        "ripgrep": {
          "wall": 6.0897845,
          "cpu": 5.931,
          "rss": 5694.0
        },
        "Previous": {
          "wall": 6.099201,
          "cpu": 5.955,
          "rss": 4900.0
        }
      },
      "literals": {
        "SlopLang": {
          "wall": 6.358226,
          "cpu": 6.202,
          "rss": 2400.0
        },
        "Blood": {
          "wall": 4.8963425,
          "cpu": 4.7785,
          "rss": 7306.0
        },
        "ripgrep": {
          "wall": 6.70933,
          "cpu": 6.5495,
          "rss": 6412.0
        },
        "Previous": {
          "wall": 6.761381,
          "cpu": 6.6,
          "rss": 6508.0
        }
      }
    },
    "detail": {
      "numbered": {
        "count": 11960,
        "rounds": 30,
        "sooner": 2,
        "wall": [
          1.2404238683566942,
          1.3971051775869172
        ],
        "cpu": [
          1.2715518754964539,
          1.3920690093584407
        ],
        "rss": [
          0.10494756780801856,
          0.1283705441071904
        ],
        "rows": 800000,
        "bytes": 12934670,
        "pattern": "fn "
      },
      "joined": {
        "count": 11960,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.4243566019336826,
          1.4759346280653654
        ],
        "cpu": [
          1.4355214288845888,
          1.4866914214185742
        ],
        "rss": [
          0.5146182245969028,
          0.5256747215349796
        ],
        "rows": 800000,
        "bytes": 12934670,
        "pattern": "fn "
      },
      "source": {
        "count": 3037,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.4152192249872646,
          1.4790137521892874
        ],
        "cpu": [
          1.4348672251394654,
          1.5033649696101796
        ],
        "rss": [
          0.3356771444176889,
          0.3461142360644151
        ],
        "rows": 61150,
        "bytes": 2127985,
        "pattern": "fn "
      },
      "shards": {
        "count": 3037,
        "rounds": 30,
        "sooner": 1,
        "wall": [
          1.0310783833261794,
          1.140977651718471
        ],
        "cpu": [
          1.0383690897591014,
          1.0591242310028974
        ],
        "rss": [
          0.11496301968122201,
          0.1414468918372601
        ],
        "rows": 61150,
        "bytes": 2127985,
        "pattern": "fn "
      },
      "repeated": {
        "count": 4096,
        "rounds": 30,
        "sooner": 11,
        "wall": [
          0.9791224654423724,
          1.1608830937959025
        ],
        "cpu": [
          0.9740029858118336,
          1.0402981481104945
        ],
        "rss": [
          0.4762698443173755,
          0.4858748860154975
        ],
        "rows": 409600,
        "bytes": 6942720,
        "pattern": "fn "
      },
      "literals": {
        "count": 256,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.2932410017384555,
          1.4250915909419064
        ],
        "cpu": [
          1.295811669289422,
          1.3619347664380297
        ],
        "rss": [
          0.32345919068158363,
          0.3325059874502194
        ],
        "rows": 16384,
        "bytes": 2114304,
        "pattern": "fn "
      }
    }
  },
  "bloodChoices": {
    "scores": {
      "todos": {
        "SlopLang": {
          "wall": 34.529798,
          "cpu": 34.186499999999995,
          "rss": 836.0
        },
        "Blood": {
          "wall": 38.703437,
          "cpu": 38.179,
          "rss": 7564.0
        },
        "ripgrep": {
          "wall": 66.9837325,
          "cpu": 66.65350000000001,
          "rss": 7786.0
        },
        "Previous": {
          "wall": 327.1580385,
          "cpu": 326.264,
          "rss": 840.0
        }
      },
      "errors": {
        "SlopLang": {
          "wall": 37.034555,
          "cpu": 36.756,
          "rss": 836.0
        },
        "Blood": {
          "wall": 42.7713215,
          "cpu": 42.067,
          "rss": 7806.0
        },
        "ripgrep": {
          "wall": 67.10010700000001,
          "cpu": 66.756,
          "rss": 7696.0
        },
        "Previous": {
          "wall": 328.412745,
          "cpu": 327.4475,
          "rss": 828.0
        }
      },
      "abi": {
        "SlopLang": {
          "wall": 28.440622,
          "cpu": 28.216,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 39.637407499999995,
          "cpu": 39.036,
          "rss": 7834.0
        },
        "ripgrep": {
          "wall": 54.3841555,
          "cpu": 54.001,
          "rss": 7824.0
        },
        "Previous": {
          "wall": 28.515165,
          "cpu": 28.262,
          "rss": 836.0
        }
      },
      "bounds": {
        "SlopLang": {
          "wall": 33.6032675,
          "cpu": 33.3035,
          "rss": 1046.0
        },
        "Blood": {
          "wall": 39.980204,
          "cpu": 38.0455,
          "rss": 8282.0
        },
        "ripgrep": {
          "wall": 69.97846949999999,
          "cpu": 69.6485,
          "rss": 7836.0
        },
        "Previous": {
          "wall": 327.517498,
          "cpu": 326.6095,
          "rss": 938.0
        }
      },
      "types": {
        "SlopLang": {
          "wall": 64.27585049999999,
          "cpu": 63.9585,
          "rss": 832.0
        },
        "Blood": {
          "wall": 76.98967350000001,
          "cpu": 71.2735,
          "rss": 8970.0
        },
        "ripgrep": {
          "wall": 143.26669399999997,
          "cpu": 142.541,
          "rss": 7862.0
        },
        "Previous": {
          "wall": 331.2768355,
          "cpu": 329.354,
          "rss": 832.0
        }
      },
      "test": {
        "SlopLang": {
          "wall": 37.082175,
          "cpu": 36.827,
          "rss": 938.0
        },
        "Blood": {
          "wall": 44.886511999999996,
          "cpu": 44.112,
          "rss": 8058.0
        },
        "ripgrep": {
          "wall": 58.279429,
          "cpu": 57.8635,
          "rss": 7812.0
        },
        "Previous": {
          "wall": 38.045739499999996,
          "cpu": 37.769,
          "rss": 834.0
        }
      },
      "fields": {
        "SlopLang": {
          "wall": 36.972578,
          "cpu": 36.7175,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 43.663067,
          "cpu": 42.921499999999995,
          "rss": 8528.0
        },
        "ripgrep": {
          "wall": 57.6771385,
          "cpu": 57.2485,
          "rss": 7818.0
        },
        "Previous": {
          "wall": 36.828743,
          "cpu": 36.553,
          "rss": 840.0
        }
      },
      "docs": {
        "SlopLang": {
          "wall": 41.799675,
          "cpu": 41.5075,
          "rss": 834.0
        },
        "Blood": {
          "wall": 92.45978550000001,
          "cpu": 86.4225,
          "rss": 8548.0
        },
        "ripgrep": {
          "wall": 83.4536245,
          "cpu": 83.082,
          "rss": 7830.0
        },
        "Previous": {
          "wall": 322.372594,
          "cpu": 321.48900000000003,
          "rss": 832.0
        }
      },
      "results": {
        "SlopLang": {
          "wall": 39.3025155,
          "cpu": 39.0065,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 44.5693675,
          "cpu": 42.6425,
          "rss": 8036.0
        },
        "ripgrep": {
          "wall": 67.08340050000001,
          "cpu": 66.643,
          "rss": 7838.0
        },
        "Previous": {
          "wall": 181.1206065,
          "cpu": 179.72449999999998,
          "rss": 924.0
        }
      },
      "imports": {
        "SlopLang": {
          "wall": 34.058318,
          "cpu": 33.813500000000005,
          "rss": 1016.0
        },
        "Blood": {
          "wall": 41.732647,
          "cpu": 41.129000000000005,
          "rss": 8514.0
        },
        "ripgrep": {
          "wall": 69.1958975,
          "cpu": 68.8275,
          "rss": 7848.0
        },
        "Previous": {
          "wall": 334.551921,
          "cpu": 333.56,
          "rss": 1042.0
        }
      },
      "suffix": {
        "SlopLang": {
          "wall": 35.550065000000004,
          "cpu": 35.284,
          "rss": 836.0
        },
        "Blood": {
          "wall": 41.738061,
          "cpu": 40.385000000000005,
          "rss": 8088.0
        },
        "ripgrep": {
          "wall": 68.95522600000001,
          "cpu": 68.57149999999999,
          "rss": 7872.0
        },
        "Previous": {
          "wall": 54.8634275,
          "cpu": 54.5185,
          "rss": 1044.0
        }
      },
      "links": {
        "SlopLang": {
          "wall": 30.773645000000002,
          "cpu": 30.542,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 37.006641,
          "cpu": 36.032,
          "rss": 8144.0
        },
        "ripgrep": {
          "wall": 68.94673800000001,
          "cpu": 68.5305,
          "rss": 7860.0
        },
        "Previous": {
          "wall": 30.748509499999997,
          "cpu": 30.4645,
          "rss": 1044.0
        }
      }
    },
    "detail": {
      "todos": {
        "count": 1368,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8780875727679014,
          0.9052118909088386
        ],
        "cpu": [
          0.8782804689908243,
          0.9036448260585259
        ],
        "rss": [
          0.11235703204787371,
          0.1313141952965202
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "TODO|FIXME|HACK"
      },
      "errors": {
        "count": 2590,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8463394159440729,
          0.8723005039991463
        ],
        "cpu": [
          0.8539995479978032,
          0.8781690185349864
        ],
        "rss": [
          0.1083447332215638,
          0.12619693240640883
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "panic!|unreachable!|unimplemented!|todo!"
      },
      "abi": {
        "count": 2153,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7036919003928502,
          0.7339159405990345
        ],
        "cpu": [
          0.7078559679899465,
          0.7372863836100344
        ],
        "rss": [
          0.10993341077285256,
          0.12894685305606682
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "extern \"(C|system|Rust)\""
      },
      "bounds": {
        "count": 14939,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8217662597282029,
          0.8680929492645251
        ],
        "cpu": [
          0.8531638217492686,
          0.8842901210860085
        ],
        "rss": [
          0.11009987686117377,
          0.12634777146213558
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(usize|isize)\\b"
      },
      "types": {
        "count": 78859,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.806459468907611,
          0.8630391639147801
        ],
        "cpu": [
          0.8546331549885559,
          0.9164194839950747
        ],
        "rss": [
          0.09260843525784651,
          0.10796916835624067
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(u|i)(8|16|32|64|128)\\b"
      },
      "test": {
        "count": 6382,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8198691572373484,
          0.8329863922480042
        ],
        "cpu": [
          0.8247206537158732,
          0.8382555842334638
        ],
        "rss": [
          0.105543369482135,
          0.12269055395144303
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "#\\[(test|bench|ignore|should_panic)\\]"
      },
      "fields": {
        "count": 3743,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8374118867886648,
          0.8601558989676963
        ],
        "cpu": [
          0.8477481865039176,
          0.8698798885587878
        ],
        "rss": [
          0.10207002643408691,
          0.11830650237169876
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "pub (struct|enum|trait) [A-Z]\\w+"
      },
      "docs": {
        "count": 62896,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.45176612880854367,
          0.5045588393775169
        ],
        "cpu": [
          0.4763469444523464,
          0.4857990112334245
        ],
        "rss": [
          0.09873372126125579,
          0.11501640537144876
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "^[ \\t]*(///|//!) [A-Z]"
      },
      "results": {
        "count": 21184,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8797062567256179,
          0.9252664829432857
        ],
        "cpu": [
          0.9096488786954876,
          0.9494218434707239
        ],
        "rss": [
          0.10837426916161622,
          0.1263774719744303
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(Ok|Err|Some|None)\\("
      },
      "imports": {
        "count": 2672,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8096031407164985,
          0.8242814088950114
        ],
        "cpu": [
          0.8138809676527767,
          0.8288626694647226
        ],
        "rss": [
          0.10118863249430933,
          0.11833683081933541
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(use|mod) [a-z_]+;"
      },
      "suffix": {
        "count": 10500,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8469013660348327,
          0.862951573584774
        ],
        "cpu": [
          0.8707846087477216,
          0.8849603688500441
        ],
        "rss": [
          0.10202420602308832,
          0.11834012798572488
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\.(unwrap|expect|clone)\\("
      },
      "links": {
        "count": 4515,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.816905757481294,
          0.8415438548221563
        ],
        "cpu": [
          0.8324818964823311,
          0.8535694621259469
        ],
        "rss": [
          0.10670993032187402,
          0.12413112101026277
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "https?://(github\\.com|doc\\.rust-lang\\.org|crates\\.io)/"
      }
    }
  },
  "bloodRecursive": {
    "scores": {
      "files": {
        "SlopLang": {
          "wall": 6.1182605,
          "cpu": 5.9384999999999994,
          "rss": 756.0
        },
        "Blood": {
          "wall": 8.6978855,
          "cpu": 8.3665,
          "rss": 4956.0
        },
        "ripgrep": {
          "wall": 13.489627500000001,
          "cpu": 13.261,
          "rss": 5124.0
        }
      },
      "hidden": {
        "SlopLang": {
          "wall": 6.327102,
          "cpu": 6.123,
          "rss": 656.0
        },
        "Blood": {
          "wall": 8.668966000000001,
          "cpu": 8.347,
          "rss": 4854.0
        },
        "ripgrep": {
          "wall": 8.6875435,
          "cpu": 8.530000000000001,
          "rss": 4920.0
        }
      },
      "lit": {
        "SlopLang": {
          "wall": 32.336338999999995,
          "cpu": 31.945,
          "rss": 554.0
        },
        "Blood": {
          "wall": 34.682219,
          "cpu": 34.2685,
          "rss": 5214.0
        },
        "ripgrep": {
          "wall": 41.6393915,
          "cpu": 41.277,
          "rss": 5624.0
        }
      },
      "listing": {
        "SlopLang": {
          "wall": 25.628873499999997,
          "cpu": 25.365000000000002,
          "rss": 760.0
        },
        "Blood": {
          "wall": 29.6861335,
          "cpu": 29.333,
          "rss": 4962.0
        },
        "ripgrep": {
          "wall": 40.46857850000001,
          "cpu": 40.08,
          "rss": 5466.0
        }
      },
      "numbered": {
        "SlopLang": {
          "wall": 33.4861965,
          "cpu": 33.17700000000001,
          "rss": 756.0
        },
        "Blood": {
          "wall": 39.009192,
          "cpu": 38.1465,
          "rss": 5556.0
        },
        "ripgrep": {
          "wall": 47.685877500000004,
          "cpu": 47.299499999999995,
          "rss": 5612.0
        }
      },
      "function": {
        "SlopLang": {
          "wall": 44.9235925,
          "cpu": 44.569,
          "rss": 546.0
        },
        "Blood": {
          "wall": 52.9375475,
          "cpu": 50.0415,
          "rss": 5848.0
        },
        "ripgrep": {
          "wall": 52.743525500000004,
          "cpu": 52.073,
          "rss": 5942.0
        }
      },
      "ref": {
        "SlopLang": {
          "wall": 33.9830855,
          "cpu": 33.5645,
          "rss": 756.0
        },
        "Blood": {
          "wall": 37.765958,
          "cpu": 37.413,
          "rss": 5412.0
        },
        "ripgrep": {
          "wall": 438.3334135,
          "cpu": 436.98,
          "rss": 5716.0
        }
      },
      "context": {
        "SlopLang": {
          "wall": 35.400380999999996,
          "cpu": 35.1095,
          "rss": 556.0
        },
        "Blood": {
          "wall": 39.0534085,
          "cpu": 37.5705,
          "rss": 5668.0
        },
        "ripgrep": {
          "wall": 212.89122700000001,
          "cpu": 211.89249999999998,
          "rss": 5706.0
        }
      },
      "project": {
        "SlopLang": {
          "wall": 3.5467395,
          "cpu": 3.399,
          "rss": 758.0
        },
        "Blood": {
          "wall": 4.380955500000001,
          "cpu": 4.2135,
          "rss": 4934.0
        },
        "ripgrep": {
          "wall": 8.1558985,
          "cpu": 7.9995,
          "rss": 5656.0
        }
      },
      "projectall": {
        "SlopLang": {
          "wall": 6.3058575,
          "cpu": 6.127,
          "rss": 656.0
        },
        "Blood": {
          "wall": 8.622720000000001,
          "cpu": 8.398,
          "rss": 4896.0
        },
        "ripgrep": {
          "wall": 8.8286645,
          "cpu": 8.646999999999998,
          "rss": 4900.0
        }
      },
      "projectlit": {
        "SlopLang": {
          "wall": 11.605823000000001,
          "cpu": 11.418,
          "rss": 764.0
        },
        "Blood": {
          "wall": 13.138967999999998,
          "cpu": 12.894,
          "rss": 5044.0
        },
        "ripgrep": {
          "wall": 18.360383499999998,
          "cpu": 18.0375,
          "rss": 5918.0
        }
      },
      "projectfn": {
        "SlopLang": {
          "wall": 15.5848195,
          "cpu": 15.29,
          "rss": 554.0
        },
        "Blood": {
          "wall": 18.517404,
          "cpu": 17.7795,
          "rss": 5616.0
        },
        "ripgrep": {
          "wall": 22.376282,
          "cpu": 22.098,
          "rss": 5942.0
        }
      },
      "rust": {
        "SlopLang": {
          "wall": 6.474318,
          "cpu": 6.25,
          "rss": 760.0
        },
        "Blood": {
          "wall": 8.8477245,
          "cpu": 8.568,
          "rss": 5000.0
        },
        "ripgrep": {
          "wall": 13.978632000000001,
          "cpu": 13.749,
          "rss": 5110.0
        }
      },
      "modules": {
        "SlopLang": {
          "wall": 9.4527555,
          "cpu": 9.251000000000001,
          "rss": 552.0
        },
        "Blood": {
          "wall": 11.596546499999999,
          "cpu": 11.368500000000001,
          "rss": 5054.0
        },
        "ripgrep": {
          "wall": 17.206253,
          "cpu": 16.92,
          "rss": 5652.0
        }
      },
      "filter": {
        "SlopLang": {
          "wall": 26.5597675,
          "cpu": 26.282,
          "rss": 756.0
        },
        "Blood": {
          "wall": 29.924689,
          "cpu": 29.621000000000002,
          "rss": 5344.0
        },
        "ripgrep": {
          "wall": 36.24796,
          "cpu": 35.826499999999996,
          "rss": 5922.0
        }
      },
      "select": {
        "SlopLang": {
          "wall": 4.8527450000000005,
          "cpu": 4.707,
          "rss": 764.0
        },
        "Blood": {
          "wall": 6.70036,
          "cpu": 6.4375,
          "rss": 5362.0
        },
        "ripgrep": {
          "wall": 9.8457595,
          "cpu": 9.653500000000001,
          "rss": 5916.0
        }
      }
    },
    "detail": {
      "files": {
        "count": 3623,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6718697480854956,
          0.7244477816655889
        ],
        "cpu": [
          0.6765467938106213,
          0.7248568984595284
        ],
        "rss": [
          0.11631038786553073,
          0.1458796676362188
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "--files tree",
        "unit": "paths"
      },
      "hidden": {
        "count": 3725,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.683596459092865,
          0.7708395656872049
        ],
        "cpu": [
          0.6975805583656257,
          0.7495930815671009
        ],
        "rss": [
          0.11872662492513925,
          0.14834116102085654
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "--files --hidden --no-ignore tree",
        "unit": "paths"
      },
      "lit": {
        "count": 292,
        "rounds": 30,
        "sooner": 27,
        "wall": [
          0.9147540942016279,
          0.9676762158764626
        ],
        "cpu": [
          0.9125820781782853,
          0.9557652312011526
        ],
        "rss": [
          0.10842607496924467,
          0.13294874079243674
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-F TODO tree",
        "unit": "matching lines"
      },
      "listing": {
        "count": 1305,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8474594607269144,
          0.8783215548974017
        ],
        "cpu": [
          0.8474766456049381,
          0.8776901506502786
        ],
        "rss": [
          0.11414470343813295,
          0.14413163239870241
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-Fl unsafe tree",
        "unit": "paths"
      },
      "numbered": {
        "count": 5521,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8359332225629501,
          0.8649267678569449
        ],
        "cpu": [
          0.8505511072617722,
          0.8796009976795622
        ],
        "rss": [
          0.10543829194686495,
          0.13190620061029973
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-Fn 'pub struct ' tree",
        "unit": "matching lines"
      },
      "function": {
        "count": 49855,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8342458786391868,
          0.8580119850512824
        ],
        "cpu": [
          0.8800603731079665,
          0.9019294832635334
        ],
        "rss": [
          0.09421882585995665,
          0.11749235864688942
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-E 'fn [a-z_]+\\(' tree",
        "unit": "matching lines"
      },
      "ref": {
        "count": 242,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.88086966378157,
          0.9784534725234495
        ],
        "cpu": [
          0.8765959944954481,
          0.9135810090036325
        ],
        "rss": [
          0.10829085240661603,
          0.13720580906970273
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-P '(\\w+) == \\1' tree",
        "unit": "matching lines"
      },
      "context": {
        "count": 11184,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8921469415818629,
          0.934861026300285
        ],
        "cpu": [
          0.9129077899392547,
          0.9574283058414947
        ],
        "rss": [
          0.0993036340282919,
          0.12394604345146347
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-P '(?<=fn )\\w+(?=\\(&self\\b)' tree",
        "unit": "matching lines"
      },
      "project": {
        "count": 1606,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7726864530925306,
          0.8376218073835413
        ],
        "cpu": [
          0.7793209005597445,
          0.8328175181643194
        ],
        "rss": [
          0.1174563773710687,
          0.14655517754179692
        ],
        "rows": 2118919,
        "bytes": 73000436,
        "pattern": "--files project",
        "unit": "paths"
      },
      "projectall": {
        "count": 3734,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7117844962879721,
          0.7582077981379153
        ],
        "cpu": [
          0.713958284472733,
          0.75697830707668
        ],
        "rss": [
          0.1185932650068066,
          0.14860426718764616
        ],
        "rows": 2118919,
        "bytes": 73000436,
        "pattern": "--files --hidden --no-ignore project",
        "unit": "paths"
      },
      "projectlit": {
        "count": 17,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8760194510723613,
          0.9139756550919751
        ],
        "cpu": [
          0.8781303079398691,
          0.9137555367077101
        ],
        "rss": [
          0.11739490508245597,
          0.14551521478241897
        ],
        "rows": 2118919,
        "bytes": 73000436,
        "pattern": "-F TODO project",
        "unit": "matching lines"
      },
      "projectfn": {
        "count": 20194,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8056667227337486,
          0.8550136431890607
        ],
        "cpu": [
          0.821756859370373,
          0.8707862359597667
        ],
        "rss": [
          0.09932567355558468,
          0.12293741626849554
        ],
        "rows": 2118919,
        "bytes": 73000436,
        "pattern": "-E 'fn [a-z_]+\\(' project",
        "unit": "matching lines"
      },
      "rust": {
        "count": 3076,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.715877422627541,
          0.7531155074213947
        ],
        "cpu": [
          0.7164252206037129,
          0.7507387442968809
        ],
        "rss": [
          0.11835578848533047,
          0.14941004909676328
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "--files -g '*.rs' tree",
        "unit": "paths"
      },
      "modules": {
        "count": 8,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7962338374163916,
          0.8343246049492914
        ],
        "cpu": [
          0.7927581079248102,
          0.8325309737951807
        ],
        "rss": [
          0.10928898651849199,
          0.1366720771727098
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-g '**/mod.rs' -F TODO tree",
        "unit": "matching lines"
      },
      "filter": {
        "count": 274,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8627739483323432,
          0.9065419491281179
        ],
        "cpu": [
          0.8629946335748876,
          0.9088298520612301
        ],
        "rss": [
          0.11327940293192626,
          0.13766135791335868
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "-g '*.rs' -g '!**/tests/**' -F TODO tree",
        "unit": "matching lines"
      },
      "select": {
        "count": 2511,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6988586281178018,
          0.7483224579132276
        ],
        "cpu": [
          0.7060663824557746,
          0.7522181302689885
        ],
        "rss": [
          0.11229206501063468,
          0.13930706284922886
        ],
        "rows": 2118919,
        "bytes": 73000436,
        "pattern": "-g 'project/src/**/mod.rs' -F 'fn ' project",
        "unit": "matching lines"
      }
    }
  },
  "bloodAnnotations": {
    "scores": {
      "ja": {
        "SlopLang": {
          "wall": 7.7770885,
          "cpu": 7.636,
          "rss": 556.0
        },
        "Blood": {
          "wall": 10.9895995,
          "cpu": 10.8295,
          "rss": 4762.0
        },
        "ripgrep": {
          "wall": 8.0773175,
          "cpu": 7.8995,
          "rss": 6634.0
        },
        "Previous": {
          "wall": 7.9120574999999995,
          "cpu": 7.742,
          "rss": 758.0
        }
      },
      "ko": {
        "SlopLang": {
          "wall": 9.620499,
          "cpu": 9.433,
          "rss": 758.0
        },
        "Blood": {
          "wall": 10.7751635,
          "cpu": 10.6155,
          "rss": 4738.0
        },
        "ripgrep": {
          "wall": 7.4290020000000005,
          "cpu": 7.259499999999999,
          "rss": 6644.0
        },
        "Previous": {
          "wall": 9.645696000000001,
          "cpu": 9.475000000000001,
          "rss": 756.0
        }
      },
      "zh": {
        "SlopLang": {
          "wall": 7.4368739999999995,
          "cpu": 7.2825,
          "rss": 550.0
        },
        "Blood": {
          "wall": 11.0616585,
          "cpu": 10.847000000000001,
          "rss": 4740.0
        },
        "ripgrep": {
          "wall": 7.775945500000001,
          "cpu": 7.5515,
          "rss": 6468.0
        },
        "Previous": {
          "wall": 7.4124615,
          "cpu": 7.2645,
          "rss": 764.0
        }
      },
      "hi": {
        "SlopLang": {
          "wall": 311.2731025,
          "cpu": 310.29549999999995,
          "rss": 548.0
        },
        "Blood": {
          "wall": 14.071386,
          "cpu": 13.8305,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 10.527996,
          "cpu": 10.3145,
          "rss": 7608.0
        },
        "Previous": {
          "wall": 315.9880065,
          "cpu": 314.9855,
          "rss": 656.0
        }
      },
      "th": {
        "SlopLang": {
          "wall": 144.350873,
          "cpu": 143.816,
          "rss": 550.0
        },
        "Blood": {
          "wall": 13.445316,
          "cpu": 13.181000000000001,
          "rss": 4770.0
        },
        "ripgrep": {
          "wall": 6.1649785,
          "cpu": 5.987500000000001,
          "rss": 6892.0
        },
        "Previous": {
          "wall": 149.944827,
          "cpu": 148.72050000000002,
          "rss": 556.0
        }
      },
      "ta": {
        "SlopLang": {
          "wall": 326.1478955,
          "cpu": 324.97249999999997,
          "rss": 658.0
        },
        "Blood": {
          "wall": 17.1546235,
          "cpu": 16.923000000000002,
          "rss": 4690.0
        },
        "ripgrep": {
          "wall": 7.8259445,
          "cpu": 7.645,
          "rss": 7362.0
        },
        "Previous": {
          "wall": 334.649065,
          "cpu": 333.478,
          "rss": 544.0
        }
      },
      "ka": {
        "SlopLang": {
          "wall": 96.24720500000001,
          "cpu": 95.843,
          "rss": 548.0
        },
        "Blood": {
          "wall": 87.94703899999999,
          "cpu": 87.556,
          "rss": 4732.0
        },
        "ripgrep": {
          "wall": 13.168232,
          "cpu": 12.9605,
          "rss": 7610.0
        },
        "Previous": {
          "wall": 98.5441255,
          "cpu": 98.1205,
          "rss": 764.0
        }
      },
      "el": {
        "SlopLang": {
          "wall": 11.424434,
          "cpu": 11.135,
          "rss": 552.0
        },
        "Blood": {
          "wall": 88.7440355,
          "cpu": 88.295,
          "rss": 4788.0
        },
        "ripgrep": {
          "wall": 14.479072500000001,
          "cpu": 14.21,
          "rss": 7474.0
        },
        "Previous": {
          "wall": 11.1648955,
          "cpu": 10.905000000000001,
          "rss": 720.0
        }
      },
      "ar": {
        "SlopLang": {
          "wall": 5.9364535,
          "cpu": 5.804,
          "rss": 556.0
        },
        "Blood": {
          "wall": 11.922562,
          "cpu": 11.711,
          "rss": 4748.0
        },
        "ripgrep": {
          "wall": 5.9252025,
          "cpu": 5.785,
          "rss": 6438.0
        },
        "Previous": {
          "wall": 5.5907575000000005,
          "cpu": 5.4495000000000005,
          "rss": 756.0
        }
      },
      "ru": {
        "SlopLang": {
          "wall": 9.840114,
          "cpu": 9.6265,
          "rss": 764.0
        },
        "Blood": {
          "wall": 120.1167285,
          "cpu": 119.642,
          "rss": 4686.0
        },
        "ripgrep": {
          "wall": 14.554345999999999,
          "cpu": 14.344000000000001,
          "rss": 7482.0
        },
        "Previous": {
          "wall": 9.5650945,
          "cpu": 9.399000000000001,
          "rss": 720.0
        }
      },
      "fr": {
        "SlopLang": {
          "wall": 5.0209405,
          "cpu": 4.895,
          "rss": 756.0
        },
        "Blood": {
          "wall": 39.775262999999995,
          "cpu": 39.4565,
          "rss": 4740.0
        },
        "ripgrep": {
          "wall": 11.6600775,
          "cpu": 11.468,
          "rss": 6820.0
        },
        "Previous": {
          "wall": 5.4474455,
          "cpu": 5.3175,
          "rss": 758.0
        }
      },
      "en": {
        "SlopLang": {
          "wall": 5.0166375,
          "cpu": 4.849,
          "rss": 756.0
        },
        "Blood": {
          "wall": 34.176942999999994,
          "cpu": 33.8965,
          "rss": 4752.0
        },
        "ripgrep": {
          "wall": 13.270271000000001,
          "cpu": 13.055499999999999,
          "rss": 6848.0
        },
        "Previous": {
          "wall": 5.364404,
          "cpu": 5.202,
          "rss": 720.0
        }
      },
      "small": {
        "SlopLang": {
          "wall": 4.117156,
          "cpu": 4.0165,
          "rss": 756.0
        },
        "Blood": {
          "wall": 5.912463000000001,
          "cpu": 5.7815,
          "rss": 4678.0
        },
        "ripgrep": {
          "wall": 5.5634345,
          "cpu": 5.4175,
          "rss": 6184.0
        },
        "Previous": {
          "wall": 4.190237,
          "cpu": 3.999,
          "rss": 756.0
        }
      },
      "mixed": {
        "SlopLang": {
          "wall": 300.414062,
          "cpu": 299.21500000000003,
          "rss": 758.0
        },
        "Blood": {
          "wall": 179.8211005,
          "cpu": 179.1955,
          "rss": 9344.0
        },
        "ripgrep": {
          "wall": 75.1807395,
          "cpu": 74.73750000000001,
          "rss": 15296.0
        },
        "Previous": {
          "wall": 307.295749,
          "cpu": 306.2505,
          "rss": 960.0
        }
      },
      "symbols": {
        "SlopLang": {
          "wall": 17.472464000000002,
          "cpu": 17.258,
          "rss": 758.0
        },
        "Blood": {
          "wall": 22.25954,
          "cpu": 21.8235,
          "rss": 4950.0
        },
        "ripgrep": {
          "wall": 7.112201499999999,
          "cpu": 6.9575,
          "rss": 5920.0
        },
        "Previous": {
          "wall": 17.3587975,
          "cpu": 17.1475,
          "rss": 764.0
        }
      },
      "exclude": {
        "SlopLang": {
          "wall": 97.32727349999999,
          "cpu": 96.28399999999999,
          "rss": 534.0
        },
        "Blood": {
          "wall": 50.56906,
          "cpu": 48.355000000000004,
          "rss": 5016.0
        },
        "ripgrep": {
          "wall": 16.317866000000002,
          "cpu": 15.828,
          "rss": 8242.0
        },
        "Previous": {
          "wall": 99.07180249999999,
          "cpu": 97.93299999999999,
          "rss": 554.0
        }
      }
    },
    "detail": {
      "ja": {
        "count": 857,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6803548718094914,
          0.7385890329086857
        ],
        "cpu": [
          0.6853895024189729,
          0.7355417898588017
        ],
        "rss": [
          0.11919049168439529,
          0.1472628305846881
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ko": {
        "count": 239,
        "rounds": 30,
        "sooner": 27,
        "wall": [
          0.853515274173247,
          0.9861187632948198
        ],
        "cpu": [
          0.8551132283792561,
          0.9444206465909093
        ],
        "rss": [
          0.12150435158231972,
          0.1560632908650335
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "zh": {
        "count": 190,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6402548282690078,
          0.7092906031540571
        ],
        "cpu": [
          0.6376013751428357,
          0.7106889108287894
        ],
        "rss": [
          0.11681636708645415,
          0.1454845722226267
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "hi": {
        "count": 205,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          20.872372579849944,
          22.91091655597789
        ],
        "cpu": [
          21.116165861870137,
          23.189080281027625
        ],
        "rss": [
          0.11426178122402836,
          0.14307326146180196
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "th": {
        "count": 184,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          10.433282058969986,
          11.276801402667642
        ],
        "cpu": [
          10.572898592408283,
          11.403901492743495
        ],
        "rss": [
          0.11632486933375223,
          0.1459577585746037
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ta": {
        "count": 144,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          17.586304660507263,
          19.837354473006506
        ],
        "cpu": [
          18.695734399153295,
          20.07562885074833
        ],
        "rss": [
          0.1209888958751194,
          0.1519087159253011
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ka": {
        "count": 166,
        "rounds": 30,
        "sooner": 2,
        "wall": [
          1.0558933342598291,
          1.144843326859801
        ],
        "cpu": [
          1.0633007860726376,
          1.1485698267754068
        ],
        "rss": [
          0.11520065395720894,
          0.14088474284472138
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "el": {
        "count": 208,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1233892558329211,
          0.14251370929228052
        ],
        "cpu": [
          0.12092684762711013,
          0.1336695230986774
        ],
        "rss": [
          0.11254672873113147,
          0.14705542559170662
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ar": {
        "count": 191,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.46974422890340284,
          0.5228599539437024
        ],
        "cpu": [
          0.4703236014376237,
          0.5205220699970773
        ],
        "rss": [
          0.11874808805817628,
          0.15008977740048082
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ru": {
        "count": 249,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.08039461213126392,
          0.08777434914148956
        ],
        "cpu": [
          0.07944081333652658,
          0.08669833439189573
        ],
        "rss": [
          0.12687601840712012,
          0.15864021628855127
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "fr": {
        "count": 171,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.12089749628466782,
          0.13572332009966417
        ],
        "cpu": [
          0.1190543525612786,
          0.13300394899684073
        ],
        "rss": [
          0.12126322335256673,
          0.15198290165336575
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "en": {
        "count": 159,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.14104796295462724,
          0.1531709405231387
        ],
        "cpu": [
          0.13798043627341725,
          0.14895921357855094
        ],
        "rss": [
          0.12120422674055334,
          0.1527081290197018
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "small": {
        "count": 154,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6546582492189513,
          0.7069612599848313
        ],
        "cpu": [
          0.6483715203442776,
          0.7062514960812144
        ],
        "rss": [
          0.12353818607827095,
          0.1550773163096635
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 32,
        "inverted": false
      },
      "mixed": {
        "count": 693,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.594655186214976,
          1.7134479177557533
        ],
        "cpu": [
          1.5943882001316239,
          1.7157564810581305
        ],
        "rss": [
          0.07794565745301871,
          0.08172245249329613
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 256,
        "inverted": false
      },
      "symbols": {
        "count": 4678,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7412807705164158,
          0.8356071556679525
        ],
        "cpu": [
          0.7391751379861444,
          0.8194347436304138
        ],
        "rss": [
          0.12052955405236487,
          0.15022700675287717
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 128,
        "inverted": false
      },
      "exclude": {
        "count": 46607,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.7865027427742657,
          2.0195460130099767
        ],
        "cpu": [
          1.8655175398029036,
          2.0863008038016697
        ],
        "rss": [
          0.11040612654555401,
          0.13857322232638594
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": true,
        "unit": "returned lines"
      }
    }
  },
  "bloodGlyphs": {
    "scores": {
      "ja": {
        "SlopLang": {
          "wall": 5.8531935,
          "cpu": 5.676500000000001,
          "rss": 554.0
        },
        "Blood": {
          "wall": 11.4794925,
          "cpu": 11.242,
          "rss": 4750.0
        },
        "ripgrep": {
          "wall": 8.445815,
          "cpu": 8.241,
          "rss": 6622.0
        },
        "Previous": {
          "wall": 8.1905155,
          "cpu": 7.968999999999999,
          "rss": 556.0
        }
      },
      "ko": {
        "SlopLang": {
          "wall": 5.3631025,
          "cpu": 5.1915,
          "rss": 550.0
        },
        "Blood": {
          "wall": 11.011983,
          "cpu": 10.799,
          "rss": 4820.0
        },
        "ripgrep": {
          "wall": 7.8692855,
          "cpu": 7.707,
          "rss": 6644.0
        },
        "Previous": {
          "wall": 10.058734,
          "cpu": 9.8725,
          "rss": 756.0
        }
      },
      "zh": {
        "SlopLang": {
          "wall": 5.097318,
          "cpu": 4.948,
          "rss": 550.0
        },
        "Blood": {
          "wall": 11.598704999999999,
          "cpu": 11.283999999999999,
          "rss": 4730.0
        },
        "ripgrep": {
          "wall": 8.1881535,
          "cpu": 7.935499999999999,
          "rss": 6412.0
        },
        "Previous": {
          "wall": 7.8532115000000005,
          "cpu": 7.6274999999999995,
          "rss": 756.0
        }
      },
      "hi": {
        "SlopLang": {
          "wall": 6.6461524999999995,
          "cpu": 6.4995,
          "rss": 556.0
        },
        "Blood": {
          "wall": 14.092967999999999,
          "cpu": 13.8595,
          "rss": 4724.0
        },
        "ripgrep": {
          "wall": 11.2041125,
          "cpu": 10.983,
          "rss": 7610.0
        },
        "Previous": {
          "wall": 318.061479,
          "cpu": 317.04600000000005,
          "rss": 762.0
        }
      },
      "th": {
        "SlopLang": {
          "wall": 6.423877,
          "cpu": 6.2855,
          "rss": 548.0
        },
        "Blood": {
          "wall": 13.808945,
          "cpu": 13.581,
          "rss": 4710.0
        },
        "ripgrep": {
          "wall": 6.518859,
          "cpu": 6.326499999999999,
          "rss": 6888.0
        },
        "Previous": {
          "wall": 150.253333,
          "cpu": 149.6095,
          "rss": 758.0
        }
      },
      "ta": {
        "SlopLang": {
          "wall": 8.0628975,
          "cpu": 7.8675,
          "rss": 554.0
        },
        "Blood": {
          "wall": 17.6665875,
          "cpu": 17.453,
          "rss": 4744.0
        },
        "ripgrep": {
          "wall": 8.1097725,
          "cpu": 7.912,
          "rss": 7350.0
        },
        "Previous": {
          "wall": 331.16007950000005,
          "cpu": 330.169,
          "rss": 764.0
        }
      },
      "ka": {
        "SlopLang": {
          "wall": 6.912782,
          "cpu": 6.776,
          "rss": 756.0
        },
        "Blood": {
          "wall": 91.5669765,
          "cpu": 90.962,
          "rss": 4764.0
        },
        "ripgrep": {
          "wall": 13.6072475,
          "cpu": 13.3235,
          "rss": 7620.0
        },
        "Previous": {
          "wall": 100.72570350000001,
          "cpu": 100.212,
          "rss": 556.0
        }
      },
      "el": {
        "SlopLang": {
          "wall": 10.726654499999999,
          "cpu": 10.5275,
          "rss": 556.0
        },
        "Blood": {
          "wall": 91.669971,
          "cpu": 91.26050000000001,
          "rss": 4712.0
        },
        "ripgrep": {
          "wall": 15.022686,
          "cpu": 14.7525,
          "rss": 7502.0
        },
        "Previous": {
          "wall": 11.664635,
          "cpu": 11.456,
          "rss": 756.0
        }
      },
      "ar": {
        "SlopLang": {
          "wall": 5.710382,
          "cpu": 5.5745000000000005,
          "rss": 656.0
        },
        "Blood": {
          "wall": 12.092865,
          "cpu": 11.765,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 6.1301085,
          "cpu": 5.968999999999999,
          "rss": 6432.0
        },
        "Previous": {
          "wall": 6.1493325,
          "cpu": 6.0225,
          "rss": 762.0
        }
      },
      "ru": {
        "SlopLang": {
          "wall": 9.6256345,
          "cpu": 9.436,
          "rss": 764.0
        },
        "Blood": {
          "wall": 121.661429,
          "cpu": 121.1645,
          "rss": 4678.0
        },
        "ripgrep": {
          "wall": 14.920071499999999,
          "cpu": 14.6275,
          "rss": 7492.0
        },
        "Previous": {
          "wall": 10.1581305,
          "cpu": 10.0215,
          "rss": 756.0
        }
      },
      "fr": {
        "SlopLang": {
          "wall": 5.3304504999999995,
          "cpu": 5.1579999999999995,
          "rss": 756.0
        },
        "Blood": {
          "wall": 41.447494,
          "cpu": 41.093,
          "rss": 4716.0
        },
        "ripgrep": {
          "wall": 12.106272,
          "cpu": 11.898499999999999,
          "rss": 6872.0
        },
        "Previous": {
          "wall": 5.249498,
          "cpu": 5.125,
          "rss": 552.0
        }
      },
      "en": {
        "SlopLang": {
          "wall": 5.1454465,
          "cpu": 5.0095,
          "rss": 760.0
        },
        "Blood": {
          "wall": 35.8316335,
          "cpu": 35.3605,
          "rss": 4742.0
        },
        "ripgrep": {
          "wall": 13.831123999999999,
          "cpu": 13.57,
          "rss": 6832.0
        },
        "Previous": {
          "wall": 5.0990695,
          "cpu": 4.9455,
          "rss": 656.0
        }
      },
      "small": {
        "SlopLang": {
          "wall": 4.32297,
          "cpu": 4.2115,
          "rss": 556.0
        },
        "Blood": {
          "wall": 6.346075,
          "cpu": 6.152,
          "rss": 4730.0
        },
        "ripgrep": {
          "wall": 5.816437,
          "cpu": 5.665,
          "rss": 6190.0
        },
        "Previous": {
          "wall": 4.3733255,
          "cpu": 4.247,
          "rss": 550.0
        }
      },
      "mixed": {
        "SlopLang": {
          "wall": 13.672950499999999,
          "cpu": 13.4225,
          "rss": 554.0
        },
        "Blood": {
          "wall": 185.85778399999998,
          "cpu": 185.166,
          "rss": 9316.0
        },
        "ripgrep": {
          "wall": 76.96611150000001,
          "cpu": 76.54050000000001,
          "rss": 15292.0
        },
        "Previous": {
          "wall": 309.635628,
          "cpu": 308.7265,
          "rss": 758.0
        }
      },
      "symbols": {
        "SlopLang": {
          "wall": 6.9324625,
          "cpu": 6.7485,
          "rss": 760.0
        },
        "Blood": {
          "wall": 23.331782500000003,
          "cpu": 22.8285,
          "rss": 4992.0
        },
        "ripgrep": {
          "wall": 7.7547035,
          "cpu": 7.567,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 18.5419835,
          "cpu": 18.3035,
          "rss": 552.0
        }
      },
      "exclude": {
        "SlopLang": {
          "wall": 10.4249935,
          "cpu": 10.0225,
          "rss": 756.0
        },
        "Blood": {
          "wall": 51.5573105,
          "cpu": 49.4825,
          "rss": 5120.0
        },
        "ripgrep": {
          "wall": 16.646134,
          "cpu": 16.35,
          "rss": 8250.0
        },
        "Previous": {
          "wall": 100.1387305,
          "cpu": 98.64949999999999,
          "rss": 758.0
        }
      }
    },
    "detail": {
      "ja": {
        "count": 857,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.47127267062440653,
          0.5445493690115502
        ],
        "cpu": [
          0.4655031327661005,
          0.5295395078140729
        ],
        "rss": [
          0.11634333405260358,
          0.14949743991405212
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ko": {
        "count": 239,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.43433994400017073,
          0.5015528306809
        ],
        "cpu": [
          0.4582788912063692,
          0.4995332996039792
        ],
        "rss": [
          0.11504312893437564,
          0.14160493939240407
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "zh": {
        "count": 190,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4087794888138802,
          0.46068970585195435
        ],
        "cpu": [
          0.40884324615937284,
          0.45172803139849077
        ],
        "rss": [
          0.11520010892540719,
          0.14121533658632227
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "hi": {
        "count": 205,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4645466591011902,
          0.4989133095130019
        ],
        "cpu": [
          0.4588847109752028,
          0.49568923280394495
        ],
        "rss": [
          0.11685082505555086,
          0.14643228639092412
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "th": {
        "count": 184,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.45287903225702403,
          0.49883616433414185
        ],
        "cpu": [
          0.44893470096053384,
          0.49605093959432445
        ],
        "rss": [
          0.11369689369024509,
          0.13926454128849217
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ta": {
        "count": 144,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4450886544422,
          0.4735163834700046
        ],
        "cpu": [
          0.4417562793005064,
          0.4686736752373658
        ],
        "rss": [
          0.11647753580147029,
          0.14782911068246726
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ka": {
        "count": 166,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.06945732680747392,
          0.07962021733516396
        ],
        "cpu": [
          0.06788076607012074,
          0.07797969732467402
        ],
        "rss": [
          0.12096380040278182,
          0.15197550961707632
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "el": {
        "count": 208,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.11115846674984446,
          0.12262896809208551
        ],
        "cpu": [
          0.10900631248181177,
          0.1209885320466625
        ],
        "rss": [
          0.11883248438662286,
          0.14607579554896008
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ar": {
        "count": 191,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.45592498177716295,
          0.4892917125876658
        ],
        "cpu": [
          0.4582730431133897,
          0.48345227879860514
        ],
        "rss": [
          0.11870005202568842,
          0.15040040122699821
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "ru": {
        "count": 249,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.07317458159097197,
          0.08200256501313564
        ],
        "cpu": [
          0.07218212581185372,
          0.0805926696590503
        ],
        "rss": [
          0.12702831655145103,
          0.1570510182472278
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "fr": {
        "count": 171,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.12846204590517968,
          0.13494549885830975
        ],
        "cpu": [
          0.12630234326831113,
          0.13236977649635012
        ],
        "rss": [
          0.12231256506790474,
          0.1535961851175578
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "en": {
        "count": 159,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.13562938958899998,
          0.15108795996103497
        ],
        "cpu": [
          0.1396119909976368,
          0.14914821207376075
        ],
        "rss": [
          0.12037894476085212,
          0.15457078043541372
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": false
      },
      "small": {
        "count": 154,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6499364512008077,
          0.7883486568863424
        ],
        "cpu": [
          0.6463156944457586,
          0.7915286454961971
        ],
        "rss": [
          0.11792126033537757,
          0.14747874894126614
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 32,
        "inverted": false
      },
      "mixed": {
        "count": 693,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.07083540729328879,
          0.07521121978599012
        ],
        "cpu": [
          0.07031902391644436,
          0.0746093610809004
        ],
        "rss": [
          0.059570481763846786,
          0.07267959592051372
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 256,
        "inverted": false
      },
      "symbols": {
        "count": 4678,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2853623564150858,
          0.30840987183318447
        ],
        "cpu": [
          0.2838361866355973,
          0.3092984650483801
        ],
        "rss": [
          0.11858447887703193,
          0.14577033721319088
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 128,
        "inverted": false
      },
      "exclude": {
        "count": 46607,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1939302967144277,
          0.21656966611026282
        ],
        "cpu": [
          0.19249730394526007,
          0.2091700943597012
        ],
        "rss": [
          0.11587534987354932,
          0.14631554153546195
        ],
        "rows": 46752,
        "bytes": 3451283,
        "patterns": 64,
        "inverted": true,
        "unit": "returned lines"
      }
    }
  },
  "bloodPacked": {
    "scores": {
      "codes64": {
        "SlopLang": {
          "wall": 3.1299935000000003,
          "cpu": 3.0105,
          "rss": 764.0
        },
        "Blood": {
          "wall": 4.0970455,
          "cpu": 3.9245,
          "rss": 4672.0
        },
        "ripgrep": {
          "wall": 5.4554434999999994,
          "cpu": 5.332,
          "rss": 5908.0
        },
        "Previous": {
          "wall": 2.994561,
          "cpu": 2.879,
          "rss": 720.0
        }
      },
      "codes512": {
        "SlopLang": {
          "wall": 4.348699,
          "cpu": 4.184,
          "rss": 760.0
        },
        "Blood": {
          "wall": 10.261006,
          "cpu": 10.0505,
          "rss": 6362.0
        },
        "ripgrep": {
          "wall": 91.0355875,
          "cpu": 90.4405,
          "rss": 6850.0
        },
        "Previous": {
          "wall": 4.3685375,
          "cpu": 4.2325,
          "rss": 960.0
        }
      },
      "codes1024": {
        "SlopLang": {
          "wall": 5.610804,
          "cpu": 5.4765,
          "rss": 762.0
        },
        "Blood": {
          "wall": 11.8884885,
          "cpu": 11.5485,
          "rss": 7998.0
        },
        "ripgrep": {
          "wall": 282.2447975,
          "cpu": 281.24350000000004,
          "rss": 8864.0
        },
        "Previous": {
          "wall": 5.7406555,
          "cpu": 5.590999999999999,
          "rss": 960.0
        }
      },
      "codes4096": {
        "SlopLang": {
          "wall": 10.4954895,
          "cpu": 10.326,
          "rss": 960.0
        },
        "Blood": {
          "wall": 15.476363,
          "cpu": 14.982,
          "rss": 9952.0
        },
        "ripgrep": {
          "wall": 2489.6649585,
          "cpu": 2483.4365,
          "rss": 36426.0
        },
        "Previous": {
          "wall": 11.1734995,
          "cpu": 10.942,
          "rss": 1440.0
        }
      },
      "names64": {
        "SlopLang": {
          "wall": 3.709324,
          "cpu": 3.591,
          "rss": 556.0
        },
        "Blood": {
          "wall": 4.2832135000000005,
          "cpu": 4.168,
          "rss": 4682.0
        },
        "ripgrep": {
          "wall": 11.886939,
          "cpu": 11.638,
          "rss": 7262.0
        },
        "Previous": {
          "wall": 3.6036919999999997,
          "cpu": 3.4909999999999997,
          "rss": 764.0
        }
      },
      "names256": {
        "SlopLang": {
          "wall": 5.777379,
          "cpu": 5.6635,
          "rss": 654.0
        },
        "Blood": {
          "wall": 13.454817,
          "cpu": 13.228,
          "rss": 9010.0
        },
        "ripgrep": {
          "wall": 53.8123125,
          "cpu": 53.3965,
          "rss": 10474.0
        },
        "Previous": {
          "wall": 5.880031499999999,
          "cpu": 5.7490000000000006,
          "rss": 960.0
        }
      },
      "latin": {
        "SlopLang": {
          "wall": 1.466369,
          "cpu": 1.3755,
          "rss": 656.0
        },
        "Blood": {
          "wall": 7.063658,
          "cpu": 6.888999999999999,
          "rss": 4778.0
        },
        "ripgrep": {
          "wall": 9.534181499999999,
          "cpu": 9.353,
          "rss": 6574.0
        },
        "Previous": {
          "wall": 1.814689,
          "cpu": 1.713,
          "rss": 738.0
        }
      },
      "east": {
        "SlopLang": {
          "wall": 1.845723,
          "cpu": 1.7685,
          "rss": 654.0
        },
        "Blood": {
          "wall": 3.3368665,
          "cpu": 3.1935000000000002,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 5.298397,
          "cpu": 5.1265,
          "rss": 6652.0
        },
        "Previous": {
          "wall": 1.9089195,
          "cpu": 1.7845,
          "rss": 556.0
        }
      },
      "cyrillic": {
        "SlopLang": {
          "wall": 2.042805,
          "cpu": 1.9195,
          "rss": 656.0
        },
        "Blood": {
          "wall": 22.267625,
          "cpu": 21.948999999999998,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 7.295578,
          "cpu": 7.1065000000000005,
          "rss": 6580.0
        },
        "Previous": {
          "wall": 2.0644925,
          "cpu": 1.952,
          "rss": 720.0
        }
      },
      "rtl": {
        "SlopLang": {
          "wall": 1.5082200000000001,
          "cpu": 1.428,
          "rss": 756.0
        },
        "Blood": {
          "wall": 3.6820595000000003,
          "cpu": 3.5895,
          "rss": 4734.0
        },
        "ripgrep": {
          "wall": 6.5553075,
          "cpu": 6.385,
          "rss": 6396.0
        },
        "Previous": {
          "wall": 1.552339,
          "cpu": 1.4725000000000001,
          "rss": 756.0
        }
      },
      "mixed": {
        "SlopLang": {
          "wall": 14.562598,
          "cpu": 14.329,
          "rss": 548.0
        },
        "Blood": {
          "wall": 32.3575875,
          "cpu": 32.0685,
          "rss": 8838.0
        },
        "ripgrep": {
          "wall": 53.06731,
          "cpu": 52.708,
          "rss": 11408.0
        },
        "Previous": {
          "wall": 15.2441885,
          "cpu": 15.016,
          "rss": 960.0
        }
      },
      "exclude": {
        "SlopLang": {
          "wall": 4.475936,
          "cpu": 4.343500000000001,
          "rss": 762.0
        },
        "Blood": {
          "wall": 8.5594825,
          "cpu": 8.1905,
          "rss": 5052.0
        },
        "ripgrep": {
          "wall": 8.410104,
          "cpu": 8.2485,
          "rss": 7584.0
        },
        "Previous": {
          "wall": 4.5987279999999995,
          "cpu": 4.485,
          "rss": 720.0
        }
      },
      "flags16": {
        "SlopLang": {
          "wall": 0.5574859999999999,
          "cpu": 0.4875,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.0321,
          "cpu": 0.9335,
          "rss": 4702.0
        },
        "ripgrep": {
          "wall": 2.9572849999999997,
          "cpu": 2.8245,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.5535030000000001,
          "cpu": 0.4745,
          "rss": 760.0
        }
      },
      "flags17": {
        "SlopLang": {
          "wall": 0.5768880000000001,
          "cpu": 0.502,
          "rss": 550.0
        },
        "Blood": {
          "wall": 1.0144035,
          "cpu": 0.9235,
          "rss": 4678.0
        },
        "ripgrep": {
          "wall": 3.102783,
          "cpu": 2.949,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 0.576747,
          "cpu": 0.5,
          "rss": 556.0
        }
      },
      "flags32": {
        "SlopLang": {
          "wall": 0.731669,
          "cpu": 0.6555,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.092661,
          "cpu": 0.983,
          "rss": 4728.0
        },
        "ripgrep": {
          "wall": 3.9215475,
          "cpu": 3.7955,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 0.721643,
          "cpu": 0.657,
          "rss": 552.0
        }
      },
      "flags64": {
        "SlopLang": {
          "wall": 0.862177,
          "cpu": 0.7705,
          "rss": 758.0
        },
        "Blood": {
          "wall": 1.1715339999999999,
          "cpu": 1.0705,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 4.8186565,
          "cpu": 4.6685,
          "rss": 6174.0
        },
        "Previous": {
          "wall": 0.9680645,
          "cpu": 0.9065000000000001,
          "rss": 758.0
        }
      },
      "words16": {
        "SlopLang": {
          "wall": 0.7627625,
          "cpu": 0.6835,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.0589605,
          "cpu": 0.9904999999999999,
          "rss": 4726.0
        },
        "ripgrep": {
          "wall": 4.4471825,
          "cpu": 4.2765,
          "rss": 5912.0
        },
        "Previous": {
          "wall": 0.745444,
          "cpu": 0.6665000000000001,
          "rss": 764.0
        }
      },
      "words17": {
        "SlopLang": {
          "wall": 0.677735,
          "cpu": 0.598,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.10717,
          "cpu": 1.0154999999999998,
          "rss": 4682.0
        },
        "ripgrep": {
          "wall": 4.523312,
          "cpu": 4.3934999999999995,
          "rss": 5910.0
        },
        "Previous": {
          "wall": 0.6668075,
          "cpu": 0.5894999999999999,
          "rss": 556.0
        }
      },
      "words32": {
        "SlopLang": {
          "wall": 0.988178,
          "cpu": 0.911,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.3167179999999998,
          "cpu": 1.2155,
          "rss": 4726.0
        },
        "ripgrep": {
          "wall": 8.673636,
          "cpu": 8.4975,
          "rss": 5886.0
        },
        "Previous": {
          "wall": 0.980754,
          "cpu": 0.9035,
          "rss": 554.0
        }
      },
      "words64": {
        "SlopLang": {
          "wall": 0.942499,
          "cpu": 0.849,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.64593,
          "cpu": 1.4885000000000002,
          "rss": 4968.0
        },
        "ripgrep": {
          "wall": 14.1827805,
          "cpu": 13.8695,
          "rss": 6124.0
        },
        "Previous": {
          "wall": 1.2236115,
          "cpu": 1.116,
          "rss": 720.0
        }
      },
      "ids17": {
        "SlopLang": {
          "wall": 0.5297894999999999,
          "cpu": 0.4715,
          "rss": 548.0
        },
        "Blood": {
          "wall": 1.5704075,
          "cpu": 1.4449999999999998,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 2.5247005,
          "cpu": 2.4154999999999998,
          "rss": 5928.0
        },
        "Previous": {
          "wall": 0.5289550000000001,
          "cpu": 0.463,
          "rss": 556.0
        }
      },
      "ids64": {
        "SlopLang": {
          "wall": 0.7432655,
          "cpu": 0.669,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.2531135,
          "cpu": 3.1035000000000004,
          "rss": 4700.0
        },
        "ripgrep": {
          "wall": 3.8307219999999997,
          "cpu": 3.673,
          "rss": 6176.0
        },
        "Previous": {
          "wall": 0.8416239999999999,
          "cpu": 0.7635000000000001,
          "rss": 720.0
        }
      },
      "ids256": {
        "SlopLang": {
          "wall": 1.0230755,
          "cpu": 0.9355,
          "rss": 556.0
        },
        "Blood": {
          "wall": 10.151475,
          "cpu": 9.9765,
          "rss": 5644.0
        },
        "ripgrep": {
          "wall": 8.5873965,
          "cpu": 8.404,
          "rss": 6872.0
        },
        "Previous": {
          "wall": 1.174376,
          "cpu": 1.11,
          "rss": 960.0
        }
      },
      "syntax": {
        "SlopLang": {
          "wall": 0.8792694999999999,
          "cpu": 0.7855000000000001,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.2165195,
          "cpu": 1.1085,
          "rss": 4740.0
        },
        "ripgrep": {
          "wall": 5.483096,
          "cpu": 5.291,
          "rss": 5904.0
        },
        "Previous": {
          "wall": 0.8866080000000001,
          "cpu": 0.7905,
          "rss": 758.0
        }
      },
      "layout": {
        "SlopLang": {
          "wall": 0.988543,
          "cpu": 0.8935,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.50987,
          "cpu": 1.416,
          "rss": 4816.0
        },
        "ripgrep": {
          "wall": 12.6655095,
          "cpu": 12.350000000000001,
          "rss": 6142.0
        },
        "Previous": {
          "wall": 1.1186639999999999,
          "cpu": 1.0285,
          "rss": 764.0
        }
      },
      "extensions": {
        "SlopLang": {
          "wall": 0.801226,
          "cpu": 0.725,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.0723445,
          "cpu": 0.983,
          "rss": 4682.0
        },
        "ripgrep": {
          "wall": 2.7599785,
          "cpu": 2.6095,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.7947295,
          "cpu": 0.7144999999999999,
          "rss": 556.0
        }
      },
      "scripts": {
        "SlopLang": {
          "wall": 0.972369,
          "cpu": 0.875,
          "rss": 556.0
        },
        "Blood": {
          "wall": 2.3522245,
          "cpu": 2.2195,
          "rss": 5172.0
        },
        "ripgrep": {
          "wall": 4.9976695,
          "cpu": 4.8375,
          "rss": 6040.0
        },
        "Previous": {
          "wall": 0.9632085,
          "cpu": 0.872,
          "rss": 656.0
        }
      },
      "tasks": {
        "SlopLang": {
          "wall": 0.8156615,
          "cpu": 0.7344999999999999,
          "rss": 756.0
        },
        "Blood": {
          "wall": 5.6359405,
          "cpu": 5.4879999999999995,
          "rss": 4978.0
        },
        "ripgrep": {
          "wall": 4.2675149999999995,
          "cpu": 4.099,
          "rss": 6244.0
        },
        "Previous": {
          "wall": 0.9993795000000001,
          "cpu": 0.9125000000000001,
          "rss": 756.0
        }
      },
      "actions": {
        "SlopLang": {
          "wall": 2.224375,
          "cpu": 2.1205,
          "rss": 656.0
        },
        "Blood": {
          "wall": 2.9835909999999997,
          "cpu": 2.788,
          "rss": 4748.0
        },
        "ripgrep": {
          "wall": 17.925787,
          "cpu": 17.5835,
          "rss": 6166.0
        },
        "Previous": {
          "wall": 3.020969,
          "cpu": 2.9,
          "rss": 756.0
        }
      },
      "geometry": {
        "SlopLang": {
          "wall": 2.2765234999999997,
          "cpu": 2.19,
          "rss": 656.0
        },
        "Blood": {
          "wall": 5.563561999999999,
          "cpu": 5.369,
          "rss": 5182.0
        },
        "ripgrep": {
          "wall": 15.7597925,
          "cpu": 15.423,
          "rss": 6144.0
        },
        "Previous": {
          "wall": 2.717881,
          "cpu": 2.601,
          "rss": 758.0
        }
      },
      "options": {
        "SlopLang": {
          "wall": 1.811578,
          "cpu": 1.668,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.5543065,
          "cpu": 3.438,
          "rss": 4954.0
        },
        "ripgrep": {
          "wall": 5.2573775000000005,
          "cpu": 5.0565,
          "rss": 6172.0
        },
        "Previous": {
          "wall": 2.0735609999999998,
          "cpu": 1.9525000000000001,
          "rss": 720.0
        }
      },
      "python": {
        "SlopLang": {
          "wall": 1.80707,
          "cpu": 1.6965,
          "rss": 656.0
        },
        "Blood": {
          "wall": 6.0446089999999995,
          "cpu": 5.909,
          "rss": 5400.0
        },
        "ripgrep": {
          "wall": 6.344176,
          "cpu": 6.191,
          "rss": 6372.0
        },
        "Previous": {
          "wall": 1.9661645,
          "cpu": 1.844,
          "rss": 720.0
        }
      },
      "inventory": {
        "SlopLang": {
          "wall": 2.166349,
          "cpu": 2.0735,
          "rss": 758.0
        },
        "Blood": {
          "wall": 4.2078845000000005,
          "cpu": 4.0765,
          "rss": 5914.0
        },
        "ripgrep": {
          "wall": 6.377464,
          "cpu": 6.216,
          "rss": 6630.0
        },
        "Previous": {
          "wall": 2.4064055,
          "cpu": 2.2845,
          "rss": 720.0
        }
      },
      "depots": {
        "SlopLang": {
          "wall": 2.72401,
          "cpu": 2.6020000000000003,
          "rss": 758.0
        },
        "Blood": {
          "wall": 13.758523499999999,
          "cpu": 13.311,
          "rss": 4988.0
        },
        "ripgrep": {
          "wall": 4.4007015,
          "cpu": 4.27,
          "rss": 6138.0
        },
        "Previous": {
          "wall": 2.800234,
          "cpu": 2.6785,
          "rss": 756.0
        }
      }
    },
    "detail": {
      "codes64": {
        "count": 81,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7064874505506451,
          0.7978542533839446
        ],
        "cpu": [
          0.7301774612098796,
          0.793354464210943
        ],
        "rss": [
          0.126254000897336,
          0.1575846479777091
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 64,
        "inverted": false
      },
      "codes512": {
        "count": 711,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.41120271069591857,
          0.4482100372370555
        ],
        "cpu": [
          0.4058211781104294,
          0.42868775285183075
        ],
        "rss": [
          0.09372384431618347,
          0.1177457353809752
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 512,
        "inverted": false
      },
      "codes1024": {
        "count": 1397,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.45665991647912396,
          0.4896669401188382
        ],
        "cpu": [
          0.45812576106642255,
          0.4897640008048255
        ],
        "rss": [
          0.07312947894236323,
          0.09286178549121528
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 1024,
        "inverted": false
      },
      "codes4096": {
        "count": 5953,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6637908697547013,
          0.7157470421499843
        ],
        "cpu": [
          0.6723513269719114,
          0.7229054225766277
        ],
        "rss": [
          0.09593418483423233,
          0.09772102302657619
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 4096,
        "inverted": false
      },
      "names64": {
        "count": 68,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8245180476920566,
          0.8751835404471634
        ],
        "cpu": [
          0.8286801179096485,
          0.8726284193642453
        ],
        "rss": [
          0.11898474842322734,
          0.15060584049063522
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 64,
        "inverted": false
      },
      "names256": {
        "count": 319,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4166431041035792,
          0.45207539955635395
        ],
        "cpu": [
          0.4174320101660207,
          0.45100675684296326
        ],
        "rss": [
          0.062167377795135086,
          0.07986703571258136
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 256,
        "inverted": false
      },
      "latin": {
        "count": 728,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.19478780326278142,
          0.22304405362725277
        ],
        "cpu": [
          0.18801366392331392,
          0.2061895243524346
        ],
        "rss": [
          0.11914375893787992,
          0.15051645191890634
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "east": {
        "count": 74,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.49480025749163803,
          0.6590236684297989
        ],
        "cpu": [
          0.5304129774395938,
          0.5762049928274551
        ],
        "rss": [
          0.12070885161760189,
          0.1521205804796379
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "cyrillic": {
        "count": 89,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.08450207927159972,
          0.09513774572372459
        ],
        "cpu": [
          0.08133217713938536,
          0.09144299397858598
        ],
        "rss": [
          0.12076778740589374,
          0.15228911858792252
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "rtl": {
        "count": 76,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3888224161446193,
          0.42711958077927786
        ],
        "cpu": [
          0.3847505253441198,
          0.4137873402631168
        ],
        "rss": [
          0.11878270162278227,
          0.15138583897549526
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "mixed": {
        "count": 447,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.417332590034867,
          0.4635621758615895
        ],
        "cpu": [
          0.41302252007946993,
          0.46165214592281334
        ],
        "rss": [
          0.06089374345398024,
          0.07685228139769916
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 256,
        "inverted": false
      },
      "exclude": {
        "count": 19060,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4931932829475823,
          0.5774587187525358
        ],
        "cpu": [
          0.49879689777002,
          0.5839402638088822
        ],
        "rss": [
          0.11827543258672342,
          0.1485080710166773
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": true,
        "unit": "returned lines"
      },
      "flags16": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4392329776081316,
          0.5846305913520464
        ],
        "cpu": [
          0.4996270726708878,
          0.5461586488594755
        ],
        "rss": [
          0.11967637901576632,
          0.15399294863353694
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 16,
        "inverted": false
      },
      "flags17": {
        "count": 4,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5501975125693161,
          0.7656258221950428
        ],
        "cpu": [
          0.529504219434454,
          0.576045931583292
        ],
        "rss": [
          0.11660144922430686,
          0.147849559637523
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 17,
        "inverted": false
      },
      "flags32": {
        "count": 4,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6311021772041475,
          0.8282959191429281
        ],
        "cpu": [
          0.6312750177962456,
          0.6907812546061909
        ],
        "rss": [
          0.12639458330178455,
          0.15668811512463734
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 32,
        "inverted": false
      },
      "flags64": {
        "count": 24,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6399181249207148,
          0.7642072649019038
        ],
        "cpu": [
          0.6868443926702837,
          0.7359466978262921
        ],
        "rss": [
          0.12411020601995162,
          0.15601836555747076
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 64,
        "inverted": false
      },
      "words16": {
        "count": 236,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5893916334640503,
          0.7500451604483337
        ],
        "cpu": [
          0.6591510544890222,
          0.7110919439451397
        ],
        "rss": [
          0.11745632986375397,
          0.14633096153314468
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 16,
        "inverted": false
      },
      "words17": {
        "count": 241,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4658817616573459,
          0.6425304637283925
        ],
        "cpu": [
          0.571039781490565,
          0.6093160980453755
        ],
        "rss": [
          0.12201607425895318,
          0.1548709053605943
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 17,
        "inverted": false
      },
      "words32": {
        "count": 643,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.614799621195548,
          0.7723727360316927
        ],
        "cpu": [
          0.7227269712228197,
          0.7658170704167443
        ],
        "rss": [
          0.12123244669227443,
          0.15291205259867016
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 32,
        "inverted": false
      },
      "words64": {
        "count": 977,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4793154379352847,
          0.615812227252987
        ],
        "cpu": [
          0.5376082286886426,
          0.5944130158960237
        ],
        "rss": [
          0.11181799993837299,
          0.14092251292476143
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": 64,
        "inverted": false
      },
      "ids17": {
        "count": 17,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.279309203434072,
          0.36222342493981813
        ],
        "cpu": [
          0.3053279560167447,
          0.33556550043325817
        ],
        "rss": [
          0.11622092873516834,
          0.14867520739347487
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": 17,
        "inverted": false
      },
      "ids64": {
        "count": 64,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.18607005416382716,
          0.2582856098955262
        ],
        "cpu": [
          0.18070369048001145,
          0.2223485992776505
        ],
        "rss": [
          0.12539448913107765,
          0.15719161709113502
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": 64,
        "inverted": false
      },
      "ids256": {
        "count": 256,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.09566361567495298,
          0.10367155872824081
        ],
        "cpu": [
          0.08813519470287037,
          0.09537350161845506
        ],
        "rss": [
          0.09901254984492093,
          0.12452055788221673
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": 256,
        "inverted": false
      },
      "syntax": {
        "count": 938,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6001837790850646,
          0.7541657281651898
        ],
        "cpu": [
          0.6902880420852967,
          0.7335164172720902
        ],
        "rss": [
          0.11528084866595432,
          0.1433680977707161
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": 24,
        "inverted": false
      },
      "layout": {
        "count": 1172,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.618095683582241,
          0.7532147818722295
        ],
        "cpu": [
          0.6063530052674604,
          0.6827047830672073
        ],
        "rss": [
          0.12146579453663861,
          0.15367156657367972
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": 48,
        "inverted": false
      },
      "extensions": {
        "count": 99,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7143456703134995,
          0.7692391743940004
        ],
        "cpu": [
          0.7133085582733202,
          0.753556673012316
        ],
        "rss": [
          0.11924056102952522,
          0.1515836729628055
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": 32,
        "inverted": false
      },
      "scripts": {
        "count": 1205,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.33970113648492567,
          0.5071493040400117
        ],
        "cpu": [
          0.3761194800843004,
          0.40389921638153464
        ],
        "rss": [
          0.11080747282904935,
          0.13869911767696447
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": 24,
        "inverted": false
      },
      "tasks": {
        "count": 128,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.12085654264452621,
          0.1492108604030621
        ],
        "cpu": [
          0.12681621089469014,
          0.13815274639917696
        ],
        "rss": [
          0.1135725867340829,
          0.14640472949050137
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": 128,
        "inverted": false
      },
      "actions": {
        "count": 5631,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7194507123290474,
          0.7875128179072223
        ],
        "cpu": [
          0.7320054620055939,
          0.7708167233352496
        ],
        "rss": [
          0.11895735418889451,
          0.15203280100116073
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": 64,
        "inverted": false
      },
      "geometry": {
        "count": 4701,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3903824805876071,
          0.487275780237827
        ],
        "cpu": [
          0.3878972781898757,
          0.413876762675041
        ],
        "rss": [
          0.10884069614250286,
          0.13852982288387614
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": 77,
        "inverted": false
      },
      "options": {
        "count": 103,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.47120178146599295,
          0.5876226195899671
        ],
        "cpu": [
          0.4507945074157565,
          0.5022903107597156
        ],
        "rss": [
          0.11799537871200598,
          0.14788951790439234
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": 65,
        "inverted": false
      },
      "python": {
        "count": 353,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.28909739424822595,
          0.3116419125953863
        ],
        "cpu": [
          0.28000332527291383,
          0.2958499639229534
        ],
        "rss": [
          0.10548115754806944,
          0.13427487945906275
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": 72,
        "inverted": false
      },
      "inventory": {
        "count": 52,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.48032737129554304,
          0.5984870792127454
        ],
        "cpu": [
          0.47913399386102123,
          0.5212119999046372
        ],
        "rss": [
          0.0966562111168096,
          0.12324854460096031
        ],
        "rows": 10000,
        "bytes": 607132,
        "patterns": 256,
        "inverted": false
      },
      "depots": {
        "count": 353,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1919077802118572,
          0.21608306562500385
        ],
        "cpu": [
          0.1881782640294715,
          0.21025600777539236
        ],
        "rss": [
          0.11436314217831027,
          0.14540583152451758
        ],
        "rows": 10000,
        "bytes": 607132,
        "patterns": 96,
        "inverted": false
      }
    }
  },
  "bloodLexicon": {
    "scores": {
      "codes64": {
        "SlopLang": {
          "wall": 2.859853,
          "cpu": 2.7699999999999996,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.9231435,
          "cpu": 3.8025,
          "rss": 4636.0
        },
        "ripgrep": {
          "wall": 5.2250015,
          "cpu": 5.0915,
          "rss": 5926.0
        },
        "Previous": {
          "wall": 4.160512000000001,
          "cpu": 4.045999999999999,
          "rss": 756.0
        }
      },
      "codes512": {
        "SlopLang": {
          "wall": 4.280568,
          "cpu": 4.145,
          "rss": 960.0
        },
        "Blood": {
          "wall": 10.0330815,
          "cpu": 9.8505,
          "rss": 6348.0
        },
        "ripgrep": {
          "wall": 90.3342095,
          "cpu": 89.858,
          "rss": 6862.0
        },
        "Previous": {
          "wall": 6.4556925,
          "cpu": 6.339,
          "rss": 556.0
        }
      },
      "codes1024": {
        "SlopLang": {
          "wall": 5.597379,
          "cpu": 5.426,
          "rss": 960.0
        },
        "Blood": {
          "wall": 11.304033,
          "cpu": 11.064,
          "rss": 7990.0
        },
        "ripgrep": {
          "wall": 277.25035249999996,
          "cpu": 275.57849999999996,
          "rss": 8814.0
        },
        "Previous": {
          "wall": 9.0203325,
          "cpu": 8.8675,
          "rss": 552.0
        }
      },
      "codes4096": {
        "SlopLang": {
          "wall": 10.9455975,
          "cpu": 10.781500000000001,
          "rss": 1440.0
        },
        "Blood": {
          "wall": 15.019031,
          "cpu": 14.5415,
          "rss": 9896.0
        },
        "ripgrep": {
          "wall": 2460.7771119999998,
          "cpu": 2454.0405,
          "rss": 36566.0
        },
        "Previous": {
          "wall": 85.7426495,
          "cpu": 85.32050000000001,
          "rss": 960.0
        }
      },
      "names64": {
        "SlopLang": {
          "wall": 3.541703,
          "cpu": 3.4160000000000004,
          "rss": 720.0
        },
        "Blood": {
          "wall": 4.293146,
          "cpu": 4.16,
          "rss": 4664.0
        },
        "ripgrep": {
          "wall": 11.6532085,
          "cpu": 11.464500000000001,
          "rss": 7268.0
        },
        "Previous": {
          "wall": 7.1835255,
          "cpu": 7.055,
          "rss": 546.0
        }
      },
      "names256": {
        "SlopLang": {
          "wall": 5.790691499999999,
          "cpu": 5.6235,
          "rss": 960.0
        },
        "Blood": {
          "wall": 13.079152,
          "cpu": 12.8865,
          "rss": 9032.0
        },
        "ripgrep": {
          "wall": 53.054963,
          "cpu": 52.712999999999994,
          "rss": 10464.0
        },
        "Previous": {
          "wall": 18.764128499999998,
          "cpu": 18.535,
          "rss": 756.0
        }
      },
      "latin": {
        "SlopLang": {
          "wall": 1.7157945,
          "cpu": 1.6324999999999998,
          "rss": 720.0
        },
        "Blood": {
          "wall": 6.8651420000000005,
          "cpu": 6.718,
          "rss": 4716.0
        },
        "ripgrep": {
          "wall": 9.383226,
          "cpu": 9.164000000000001,
          "rss": 6570.0
        },
        "Previous": {
          "wall": 1.6538635,
          "cpu": 1.5675,
          "rss": 550.0
        }
      },
      "east": {
        "SlopLang": {
          "wall": 1.810374,
          "cpu": 1.709,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.265483,
          "cpu": 3.168,
          "rss": 4694.0
        },
        "ripgrep": {
          "wall": 5.0803475,
          "cpu": 4.9475,
          "rss": 6660.0
        },
        "Previous": {
          "wall": 1.8205495,
          "cpu": 1.7085,
          "rss": 656.0
        }
      },
      "cyrillic": {
        "SlopLang": {
          "wall": 1.958015,
          "cpu": 1.8755,
          "rss": 720.0
        },
        "Blood": {
          "wall": 21.1742155,
          "cpu": 20.927,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 6.975624,
          "cpu": 6.8695,
          "rss": 6576.0
        },
        "Previous": {
          "wall": 7.7075045,
          "cpu": 7.5475,
          "rss": 760.0
        }
      },
      "rtl": {
        "SlopLang": {
          "wall": 1.489621,
          "cpu": 1.4075,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.5817945,
          "cpu": 3.4545000000000003,
          "rss": 4690.0
        },
        "ripgrep": {
          "wall": 6.4595020000000005,
          "cpu": 6.3095,
          "rss": 6382.0
        },
        "Previous": {
          "wall": 6.5726635,
          "cpu": 6.441,
          "rss": 556.0
        }
      },
      "mixed": {
        "SlopLang": {
          "wall": 15.025011500000002,
          "cpu": 14.836,
          "rss": 960.0
        },
        "Blood": {
          "wall": 32.1138615,
          "cpu": 31.869500000000002,
          "rss": 8764.0
        },
        "ripgrep": {
          "wall": 52.8634105,
          "cpu": 52.5025,
          "rss": 11418.0
        },
        "Previous": {
          "wall": 26.583058,
          "cpu": 26.319,
          "rss": 756.0
        }
      },
      "exclude": {
        "SlopLang": {
          "wall": 4.515617499999999,
          "cpu": 4.398,
          "rss": 740.0
        },
        "Blood": {
          "wall": 8.406502,
          "cpu": 8.0155,
          "rss": 4986.0
        },
        "ripgrep": {
          "wall": 8.388202,
          "cpu": 8.221499999999999,
          "rss": 7580.0
        },
        "Previous": {
          "wall": 273.3625015,
          "cpu": 272.3555,
          "rss": 760.0
        }
      }
    },
    "detail": {
      "codes64": {
        "count": 81,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6902339464822024,
          0.7988215764562197
        ],
        "cpu": [
          0.6892412776908331,
          0.7415053974943424
        ],
        "rss": [
          0.15784993201426664,
          0.16578571708527168
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 64,
        "inverted": false
      },
      "codes512": {
        "count": 711,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4195639253078364,
          0.4397144814050715
        ],
        "cpu": [
          0.41672231612126565,
          0.43412207892255505
        ],
        "rss": [
          0.1491519576472006,
          0.15366546695069094
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 512,
        "inverted": false
      },
      "codes1024": {
        "count": 1397,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.4665538397220932,
          0.5660891835801208
        ],
        "cpu": [
          0.4693941950263262,
          0.4996992633707258
        ],
        "rss": [
          0.11869953288610176,
          0.1210785821029111
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 1024,
        "inverted": false
      },
      "codes4096": {
        "count": 5953,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7081799410843405,
          0.7682244104980696
        ],
        "cpu": [
          0.7209020287278196,
          0.7783058779413754
        ],
        "rss": [
          0.14469862059913308,
          0.14745534543387492
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 4096,
        "inverted": false
      },
      "names64": {
        "count": 68,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7875593413369729,
          0.840254512968209
        ],
        "cpu": [
          0.7862372646569304,
          0.8374335691449417
        ],
        "rss": [
          0.15289759156790206,
          0.16137438948035918
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 64,
        "inverted": false
      },
      "names256": {
        "count": 319,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3891895679126082,
          0.48467004726526053
        ],
        "cpu": [
          0.43029445393224025,
          0.44195695015335595
        ],
        "rss": [
          0.10472647676612715,
          0.10666261904552099
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 256,
        "inverted": false
      },
      "latin": {
        "count": 728,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2426654865324527,
          0.2568343150554825
        ],
        "cpu": [
          0.23681955644392866,
          0.24821502039848384
        ],
        "rss": [
          0.1511759090836909,
          0.15984971829911923
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "east": {
        "count": 74,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.49504274020857525,
          0.5742182445250192
        ],
        "cpu": [
          0.5345713289288591,
          0.5635099116748503
        ],
        "rss": [
          0.12216442344239646,
          0.15449234705718742
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "cyrillic": {
        "count": 89,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.08758599012692778,
          0.11275690066554735
        ],
        "cpu": [
          0.0842075741231116,
          0.08961491706589936
        ],
        "rss": [
          0.15224300935274684,
          0.15918030228736677
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "rtl": {
        "count": 76,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4078123084840834,
          0.4419682719289742
        ],
        "cpu": [
          0.3984298048378514,
          0.43071554181301014
        ],
        "rss": [
          0.12350491831270768,
          0.15563121026801224
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "mixed": {
        "count": 447,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.44297354828678887,
          0.4795428645784997
        ],
        "cpu": [
          0.4401788027067859,
          0.47491604445657126
        ],
        "rss": [
          0.10740527261807227,
          0.10955988815931358
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 256,
        "inverted": false
      },
      "exclude": {
        "count": 19060,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5139005474783283,
          0.5481636477068924
        ],
        "cpu": [
          0.5247581641252752,
          0.5559442970873408
        ],
        "rss": [
          0.14361503632697958,
          0.15207143728343828
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": true,
        "unit": "returned lines"
      }
    }
  },
  "bloodCatalog": {
    "scores": {
      "codes64": {
        "SlopLang": {
          "wall": 4.398125,
          "cpu": 4.2684999999999995,
          "rss": 654.0
        },
        "Blood": {
          "wall": 4.176711,
          "cpu": 4.043,
          "rss": 4620.0
        },
        "ripgrep": {
          "wall": 5.5577735,
          "cpu": 5.4335,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 4.6439205,
          "cpu": 4.531000000000001,
          "rss": 656.0
        }
      },
      "codes512": {
        "SlopLang": {
          "wall": 6.886943,
          "cpu": 6.753,
          "rss": 552.0
        },
        "Blood": {
          "wall": 10.74536,
          "cpu": 10.541,
          "rss": 6330.0
        },
        "ripgrep": {
          "wall": 94.78090449999999,
          "cpu": 94.3385,
          "rss": 6858.0
        },
        "Previous": {
          "wall": 9.1464875,
          "cpu": 8.9535,
          "rss": 762.0
        }
      },
      "codes1024": {
        "SlopLang": {
          "wall": 9.53001,
          "cpu": 9.385,
          "rss": 556.0
        },
        "Blood": {
          "wall": 12.1716245,
          "cpu": 11.8885,
          "rss": 8038.0
        },
        "ripgrep": {
          "wall": 290.08704950000003,
          "cpu": 289.1755,
          "rss": 8862.0
        },
        "Previous": {
          "wall": 20.141088,
          "cpu": 19.898,
          "rss": 720.0
        }
      },
      "codes4096": {
        "SlopLang": {
          "wall": 89.815381,
          "cpu": 89.434,
          "rss": 960.0
        },
        "Blood": {
          "wall": 15.827391,
          "cpu": 15.333,
          "rss": 9926.0
        },
        "ripgrep": {
          "wall": 2559.4238075000003,
          "cpu": 2553.5635,
          "rss": 36606.0
        },
        "Previous": {
          "wall": 225.4114735,
          "cpu": 224.573,
          "rss": 1920.0
        }
      },
      "names64": {
        "SlopLang": {
          "wall": 7.6416395,
          "cpu": 7.4875,
          "rss": 764.0
        },
        "Blood": {
          "wall": 4.5495245,
          "cpu": 4.4155,
          "rss": 4704.0
        },
        "ripgrep": {
          "wall": 12.415850500000001,
          "cpu": 12.220500000000001,
          "rss": 7106.0
        },
        "Previous": {
          "wall": 7.668635999999999,
          "cpu": 7.502000000000001,
          "rss": 764.0
        }
      },
      "names256": {
        "SlopLang": {
          "wall": 19.7031295,
          "cpu": 19.475,
          "rss": 548.0
        },
        "Blood": {
          "wall": 13.7768855,
          "cpu": 13.527,
          "rss": 8996.0
        },
        "ripgrep": {
          "wall": 55.194514999999996,
          "cpu": 54.763,
          "rss": 10458.0
        },
        "Previous": {
          "wall": 24.163547,
          "cpu": 23.924500000000002,
          "rss": 656.0
        }
      },
      "latin": {
        "SlopLang": {
          "wall": 1.7961239999999998,
          "cpu": 1.67,
          "rss": 556.0
        },
        "Blood": {
          "wall": 7.3182615,
          "cpu": 7.173500000000001,
          "rss": 4720.0
        },
        "ripgrep": {
          "wall": 9.9313525,
          "cpu": 9.735,
          "rss": 6592.0
        },
        "Previous": {
          "wall": 3.0726015,
          "cpu": 2.9610000000000003,
          "rss": 656.0
        }
      },
      "east": {
        "SlopLang": {
          "wall": 1.8862070000000002,
          "cpu": 1.803,
          "rss": 550.0
        },
        "Blood": {
          "wall": 3.4606975,
          "cpu": 3.334,
          "rss": 4698.0
        },
        "ripgrep": {
          "wall": 5.432265,
          "cpu": 5.291499999999999,
          "rss": 6664.0
        },
        "Previous": {
          "wall": 1.9350465,
          "cpu": 1.8405,
          "rss": 760.0
        }
      },
      "cyrillic": {
        "SlopLang": {
          "wall": 8.155199,
          "cpu": 8.004999999999999,
          "rss": 756.0
        },
        "Blood": {
          "wall": 22.4236045,
          "cpu": 22.136499999999998,
          "rss": 4726.0
        },
        "ripgrep": {
          "wall": 7.4656815000000005,
          "cpu": 7.307,
          "rss": 6572.0
        },
        "Previous": {
          "wall": 8.1514335,
          "cpu": 8.011,
          "rss": 656.0
        }
      },
      "rtl": {
        "SlopLang": {
          "wall": 6.858104,
          "cpu": 6.7335,
          "rss": 552.0
        },
        "Blood": {
          "wall": 3.7912885000000003,
          "cpu": 3.6915,
          "rss": 4716.0
        },
        "ripgrep": {
          "wall": 6.811405000000001,
          "cpu": 6.6579999999999995,
          "rss": 6366.0
        },
        "Previous": {
          "wall": 6.860742999999999,
          "cpu": 6.7225,
          "rss": 552.0
        }
      },
      "mixed": {
        "SlopLang": {
          "wall": 27.5504525,
          "cpu": 27.279,
          "rss": 552.0
        },
        "Blood": {
          "wall": 33.0599255,
          "cpu": 32.7915,
          "rss": 8928.0
        },
        "ripgrep": {
          "wall": 54.758047,
          "cpu": 54.384,
          "rss": 11412.0
        },
        "Previous": {
          "wall": 29.361168,
          "cpu": 29.118000000000002,
          "rss": 554.0
        }
      },
      "exclude": {
        "SlopLang": {
          "wall": 280.4537785,
          "cpu": 279.679,
          "rss": 556.0
        },
        "Blood": {
          "wall": 9.0045425,
          "cpu": 8.5415,
          "rss": 4930.0
        },
        "ripgrep": {
          "wall": 8.7687025,
          "cpu": 8.584,
          "rss": 7574.0
        },
        "Previous": {
          "wall": 280.96637050000004,
          "cpu": 280.14300000000003,
          "rss": 764.0
        }
      }
    },
    "detail": {
      "codes64": {
        "count": 81,
        "rounds": 30,
        "sooner": 1,
        "wall": [
          1.045834165631427,
          1.0878820659689477
        ],
        "cpu": [
          1.0521710960245187,
          1.0848053978006886
        ],
        "rss": [
          0.12172533435686889,
          0.15530576695738424
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 64,
        "inverted": false
      },
      "codes512": {
        "count": 711,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5990912595220236,
          0.6528944532610964
        ],
        "cpu": [
          0.6239479614676281,
          0.6524877908730983
        ],
        "rss": [
          0.08673005678514675,
          0.10436514943391044
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 512,
        "inverted": false
      },
      "codes1024": {
        "count": 1397,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7745702572316312,
          0.7972999371763839
        ],
        "cpu": [
          0.7800074798027443,
          0.8004570824846232
        ],
        "rss": [
          0.07140081786466328,
          0.08867179361939383
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 1024,
        "inverted": false
      },
      "codes4096": {
        "count": 5953,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          5.49968963103227,
          5.73574460635967
        ],
        "cpu": [
          5.663813256078491,
          5.876662548896275
        ],
        "rss": [
          0.09634155364005434,
          0.09751265043096685
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 4096,
        "inverted": false
      },
      "names64": {
        "count": 68,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.624758512785048,
          1.6992691637058086
        ],
        "cpu": [
          1.6444064179844298,
          1.7145042557705183
        ],
        "rss": [
          0.12636662177168068,
          0.1548884376944417
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 64,
        "inverted": false
      },
      "names256": {
        "count": 319,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.4002496981412904,
          1.4625317065997245
        ],
        "cpu": [
          1.407161338770103,
          1.4732141191951713
        ],
        "rss": [
          0.06104212011247987,
          0.07544111036899226
        ],
        "rows": 40116,
        "bytes": 2175362,
        "patterns": 256,
        "inverted": false
      },
      "latin": {
        "count": 728,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2387706721588284,
          0.25392272515002995
        ],
        "cpu": [
          0.23062994299303674,
          0.24381082680556485
        ],
        "rss": [
          0.12005338125132546,
          0.1488753646139667
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "east": {
        "count": 74,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5321992345751199,
          0.5676935440429443
        ],
        "cpu": [
          0.5285180498125632,
          0.5545696202679506
        ],
        "rss": [
          0.11461227083712733,
          0.14117374475108974
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "cyrillic": {
        "count": 89,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.35738780098983786,
          0.3722729077912936
        ],
        "cpu": [
          0.3540641457294524,
          0.36853217118764364
        ],
        "rss": [
          0.12253892334254954,
          0.15305034171148546
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "rtl": {
        "count": 76,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          1.74203822774424,
          1.8268404323011485
        ],
        "cpu": [
          1.7626693892773364,
          1.8417804541001808
        ],
        "rss": [
          0.1162445236003039,
          0.1425026249035497
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": false
      },
      "mixed": {
        "count": 447,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8087812390263495,
          0.8432486201394633
        ],
        "cpu": [
          0.8093126251217847,
          0.8415228085495816
        ],
        "rss": [
          0.062494704425540906,
          0.0780203607722453
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 256,
        "inverted": false
      },
      "exclude": {
        "count": 19060,
        "rounds": 30,
        "sooner": 0,
        "wall": [
          29.981106486417136,
          31.674755012745045
        ],
        "cpu": [
          31.464377449350575,
          33.15500683260974
        ],
        "rss": [
          0.11329301885845253,
          0.14174374072790957
        ],
        "rows": 19167,
        "bytes": 649030,
        "patterns": 64,
        "inverted": true,
        "unit": "returned lines"
      }
    }
  },
  "bloodSurvey": {
    "scores": {
      "flags16": {
        "SlopLang": {
          "wall": 0.5871075,
          "cpu": 0.5125,
          "rss": 550.0
        },
        "Blood": {
          "wall": 1.1128425,
          "cpu": 1.036,
          "rss": 4654.0
        },
        "ripgrep": {
          "wall": 3.2489429999999997,
          "cpu": 3.13,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 0.597853,
          "cpu": 0.5185,
          "rss": 756.0
        }
      },
      "flags17": {
        "SlopLang": {
          "wall": 0.5807465,
          "cpu": 0.5155000000000001,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.1514715,
          "cpu": 1.0465,
          "rss": 4736.0
        },
        "ripgrep": {
          "wall": 3.328875,
          "cpu": 3.2035,
          "rss": 5922.0
        },
        "Previous": {
          "wall": 0.5922775,
          "cpu": 0.527,
          "rss": 552.0
        }
      },
      "flags32": {
        "SlopLang": {
          "wall": 0.7624225,
          "cpu": 0.681,
          "rss": 758.0
        },
        "Blood": {
          "wall": 1.130612,
          "cpu": 1.036,
          "rss": 4706.0
        },
        "ripgrep": {
          "wall": 4.1506955,
          "cpu": 3.9799999999999995,
          "rss": 5908.0
        },
        "Previous": {
          "wall": 0.7736894999999999,
          "cpu": 0.668,
          "rss": 758.0
        }
      },
      "flags64": {
        "SlopLang": {
          "wall": 1.0490270000000002,
          "cpu": 0.9655,
          "rss": 762.0
        },
        "Blood": {
          "wall": 1.2920305,
          "cpu": 1.166,
          "rss": 4680.0
        },
        "ripgrep": {
          "wall": 5.294321500000001,
          "cpu": 5.114,
          "rss": 6170.0
        },
        "Previous": {
          "wall": 0.9312905,
          "cpu": 0.863,
          "rss": 656.0
        }
      },
      "words16": {
        "SlopLang": {
          "wall": 0.782007,
          "cpu": 0.6835,
          "rss": 550.0
        },
        "Blood": {
          "wall": 1.172317,
          "cpu": 1.0474999999999999,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 4.4881645,
          "cpu": 4.3395,
          "rss": 5890.0
        },
        "Previous": {
          "wall": 0.7540285,
          "cpu": 0.6695,
          "rss": 556.0
        }
      },
      "words17": {
        "SlopLang": {
          "wall": 0.7405605,
          "cpu": 0.6455,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.2542244999999999,
          "cpu": 1.135,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 5.155773,
          "cpu": 4.953,
          "rss": 5916.0
        },
        "Previous": {
          "wall": 0.7411179999999999,
          "cpu": 0.6615,
          "rss": 552.0
        }
      },
      "words32": {
        "SlopLang": {
          "wall": 1.0421974999999999,
          "cpu": 0.963,
          "rss": 656.0
        },
        "Blood": {
          "wall": 1.415159,
          "cpu": 1.3165,
          "rss": 4712.0
        },
        "ripgrep": {
          "wall": 9.672925,
          "cpu": 9.45,
          "rss": 5892.0
        },
        "Previous": {
          "wall": 1.0425385,
          "cpu": 0.9695,
          "rss": 548.0
        }
      },
      "words64": {
        "SlopLang": {
          "wall": 1.2749195,
          "cpu": 1.1855,
          "rss": 720.0
        },
        "Blood": {
          "wall": 1.781241,
          "cpu": 1.623,
          "rss": 4954.0
        },
        "ripgrep": {
          "wall": 15.1958365,
          "cpu": 14.901,
          "rss": 6146.0
        },
        "Previous": {
          "wall": 1.0428345,
          "cpu": 0.9684999999999999,
          "rss": 758.0
        }
      },
      "ids17": {
        "SlopLang": {
          "wall": 0.571705,
          "cpu": 0.49,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.6895815,
          "cpu": 1.594,
          "rss": 4714.0
        },
        "ripgrep": {
          "wall": 2.795535,
          "cpu": 2.616,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.586462,
          "cpu": 0.5095000000000001,
          "rss": 760.0
        }
      },
      "ids64": {
        "SlopLang": {
          "wall": 0.8510475,
          "cpu": 0.781,
          "rss": 720.0
        },
        "Blood": {
          "wall": 3.4337090000000003,
          "cpu": 3.3155,
          "rss": 4758.0
        },
        "ripgrep": {
          "wall": 4.1070150000000005,
          "cpu": 3.971,
          "rss": 6158.0
        },
        "Previous": {
          "wall": 0.758988,
          "cpu": 0.6915,
          "rss": 550.0
        }
      },
      "ids256": {
        "SlopLang": {
          "wall": 1.249693,
          "cpu": 1.1265,
          "rss": 960.0
        },
        "Blood": {
          "wall": 11.095711999999999,
          "cpu": 10.844,
          "rss": 5812.0
        },
        "ripgrep": {
          "wall": 9.149638,
          "cpu": 8.957,
          "rss": 6892.0
        },
        "Previous": {
          "wall": 1.1416084999999998,
          "cpu": 1.0459999999999998,
          "rss": 536.0
        }
      },
      "syntax": {
        "SlopLang": {
          "wall": 0.9872725,
          "cpu": 0.8835,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.4128535,
          "cpu": 1.3025,
          "rss": 4700.0
        },
        "ripgrep": {
          "wall": 6.335596000000001,
          "cpu": 6.1625,
          "rss": 5892.0
        },
        "Previous": {
          "wall": 0.9394465,
          "cpu": 0.863,
          "rss": 552.0
        }
      },
      "layout": {
        "SlopLang": {
          "wall": 1.1904255,
          "cpu": 1.1019999999999999,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.669446,
          "cpu": 1.582,
          "rss": 4724.0
        },
        "ripgrep": {
          "wall": 14.5003055,
          "cpu": 14.206499999999998,
          "rss": 6152.0
        },
        "Previous": {
          "wall": 1.0262155,
          "cpu": 0.9455,
          "rss": 654.0
        }
      },
      "extensions": {
        "SlopLang": {
          "wall": 0.8450905,
          "cpu": 0.757,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.1919915,
          "cpu": 1.0785,
          "rss": 4724.0
        },
        "ripgrep": {
          "wall": 2.98817,
          "cpu": 2.833,
          "rss": 5922.0
        },
        "Previous": {
          "wall": 0.861667,
          "cpu": 0.7545,
          "rss": 552.0
        }
      },
      "scripts": {
        "SlopLang": {
          "wall": 1.0223,
          "cpu": 0.935,
          "rss": 764.0
        },
        "Blood": {
          "wall": 2.5932025,
          "cpu": 2.452,
          "rss": 4968.0
        },
        "ripgrep": {
          "wall": 5.5302165,
          "cpu": 5.262499999999999,
          "rss": 6044.0
        },
        "Previous": {
          "wall": 1.0186095000000002,
          "cpu": 0.933,
          "rss": 554.0
        }
      },
      "tasks": {
        "SlopLang": {
          "wall": 1.0292895,
          "cpu": 0.9475,
          "rss": 720.0
        },
        "Blood": {
          "wall": 6.319585,
          "cpu": 6.16,
          "rss": 4930.0
        },
        "ripgrep": {
          "wall": 4.6934425,
          "cpu": 4.5405,
          "rss": 6168.0
        },
        "Previous": {
          "wall": 0.9615564999999999,
          "cpu": 0.8785000000000001,
          "rss": 760.0
        }
      },
      "actions": {
        "SlopLang": {
          "wall": 3.2655589999999997,
          "cpu": 3.1565,
          "rss": 720.0
        },
        "Blood": {
          "wall": 3.327501,
          "cpu": 3.1094999999999997,
          "rss": 4816.0
        },
        "ripgrep": {
          "wall": 19.3778245,
          "cpu": 19.107999999999997,
          "rss": 6150.0
        },
        "Previous": {
          "wall": 2.8282715,
          "cpu": 2.692,
          "rss": 552.0
        }
      },
      "geometry": {
        "SlopLang": {
          "wall": 2.9809900000000003,
          "cpu": 2.8355,
          "rss": 720.0
        },
        "Blood": {
          "wall": 6.0831175,
          "cpu": 5.8695,
          "rss": 5154.0
        },
        "ripgrep": {
          "wall": 17.635990999999997,
          "cpu": 17.314999999999998,
          "rss": 6136.0
        },
        "Previous": {
          "wall": 2.81697,
          "cpu": 2.5595,
          "rss": 756.0
        }
      },
      "options": {
        "SlopLang": {
          "wall": 2.1455035000000002,
          "cpu": 2.0324999999999998,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.9355715,
          "cpu": 3.7775,
          "rss": 4924.0
        },
        "ripgrep": {
          "wall": 5.5786935,
          "cpu": 5.452500000000001,
          "rss": 6172.0
        },
        "Previous": {
          "wall": 2.098452,
          "cpu": 1.9935,
          "rss": 758.0
        }
      },
      "python": {
        "SlopLang": {
          "wall": 2.0972045,
          "cpu": 1.9865,
          "rss": 764.0
        },
        "Blood": {
          "wall": 6.8469275,
          "cpu": 6.7035,
          "rss": 5394.0
        },
        "ripgrep": {
          "wall": 7.1500070000000004,
          "cpu": 6.755,
          "rss": 6386.0
        },
        "Previous": {
          "wall": 2.351281,
          "cpu": 2.2335000000000003,
          "rss": 554.0
        }
      },
      "inventory": {
        "SlopLang": {
          "wall": 2.5278085,
          "cpu": 2.4015,
          "rss": 720.0
        },
        "Blood": {
          "wall": 4.490221,
          "cpu": 4.3415,
          "rss": 5872.0
        },
        "ripgrep": {
          "wall": 6.8688795,
          "cpu": 6.705,
          "rss": 6420.0
        },
        "Previous": {
          "wall": 2.773316,
          "cpu": 2.6695,
          "rss": 756.0
        }
      },
      "depots": {
        "SlopLang": {
          "wall": 3.0032435,
          "cpu": 2.9080000000000004,
          "rss": 546.0
        },
        "Blood": {
          "wall": 14.287615500000001,
          "cpu": 14.1005,
          "rss": 5020.0
        },
        "ripgrep": {
          "wall": 4.678182,
          "cpu": 4.551,
          "rss": 6136.0
        },
        "Previous": {
          "wall": 3.576537,
          "cpu": 3.4875,
          "rss": 760.0
        }
      }
    },
    "detail": {
      "flags16": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5007751495039681,
          0.568679485713192
        ],
        "cpu": [
          0.48192688135759093,
          0.5204566825234707
        ],
        "rss": [
          0.11757411361378503,
          0.14731479045878065
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches"
        ],
        "reservedFirstRun": false
      },
      "flags17": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.44730237800355444,
          0.5558069669532828
        ],
        "cpu": [
          0.4295417867121845,
          0.5204706066921464
        ],
        "rss": [
          0.12635732514603185,
          0.1573508835392658
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns"
        ],
        "reservedFirstRun": false
      },
      "flags32": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6381494963213122,
          0.7086081610880878
        ],
        "cpu": [
          0.6256938494606192,
          0.6628663026499838
        ],
        "rss": [
          0.12192957056949762,
          0.1561517816656343
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns",
          "--line-buffered",
          "--heading",
          "--stats",
          "--trim",
          "--crlf",
          "--text",
          "--encoding",
          "--glob",
          "--type",
          "--threads",
          "--type-add",
          "--color",
          "--type-clear",
          "--null",
          "--mmap"
        ],
        "reservedFirstRun": false
      },
      "flags64": {
        "count": 24,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7736792245595019,
          0.8567629604255889
        ],
        "cpu": [
          0.7857264098310407,
          0.8627698526780745
        ],
        "rss": [
          0.15353390476129986,
          0.16167395122824915
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns",
          "--line-buffered",
          "--heading",
          "--stats",
          "--trim",
          "--crlf",
          "--text",
          "--encoding",
          "--glob",
          "--type",
          "--threads",
          "--type-add",
          "--color",
          "--type-clear",
          "--null",
          "--mmap",
          "--binary",
          "--multiline",
          "--with-filename",
          "--passthru",
          "--no-config",
          "--only-matching",
          "--help",
          "--flags",
          "--line-number",
          "--no-solver",
          "--check",
          "--out",
          "--wasm",
          "--opt",
          "--workers",
          "--io",
          "--target",
          "--linux",
          "--aarch64",
          "--build",
          "--input",
          "--path",
          "--system",
          "--model",
          "--output",
          "--slice",
          "--source",
          "--name",
          "--path-prefix",
          "--shell",
          "--prefix",
          "--time"
        ],
        "reservedFirstRun": false
      },
      "words16": {
        "count": 236,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5699192708348461,
          0.811540878912382
        ],
        "cpu": [
          0.5687802064086983,
          0.6742981460607886
        ],
        "rss": [
          0.1164694961541364,
          0.14883132739744828
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request"
        ],
        "reservedFirstRun": false
      },
      "words17": {
        "count": 241,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5448745010347453,
          0.6543744156316014
        ],
        "cpu": [
          0.5408295331939235,
          0.586789619013063
        ],
        "rss": [
          0.12309904091283205,
          0.1539541252497709
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle"
        ],
        "reservedFirstRun": false
      },
      "words32": {
        "count": 643,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7019864235363861,
          0.7669051153418676
        ],
        "cpu": [
          0.6957943455519384,
          0.7478760246845381
        ],
        "rss": [
          0.11990248118951796,
          0.15147591464005117
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle",
          "Source",
          "Target",
          "Marker",
          "Argument",
          "Missing",
          "Closed",
          "Queue",
          "Offline",
          "Disk",
          "Waiting",
          "Session",
          "Login",
          "Read",
          "Write",
          "File"
        ],
        "reservedFirstRun": false
      },
      "words64": {
        "count": 977,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6716511179163278,
          0.7696687607971496
        ],
        "cpu": [
          0.6888292311737962,
          0.7656998400193101
        ],
        "rss": [
          0.14511287009536844,
          0.1521757841124293
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle",
          "Source",
          "Target",
          "Marker",
          "Argument",
          "Missing",
          "Closed",
          "Queue",
          "Offline",
          "Disk",
          "Waiting",
          "Session",
          "Login",
          "Read",
          "Write",
          "File",
          "Open",
          "Event",
          "Message",
          "Load",
          "Fetch",
          "Store",
          "Record",
          "Cache",
          "Trace",
          "Expired",
          "Compute",
          "Settings",
          "Config",
          "Size",
          "Current",
          "Count",
          "Format",
          "Operation",
          "Version",
          "Language",
          "Interval",
          "Client",
          "Network",
          "Server",
          "Host",
          "Ready",
          "Abort",
          "Debug",
          "Local",
          "Global",
          "Default",
          "Access"
        ],
        "reservedFirstRun": false
      },
      "ids17": {
        "count": 17,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.3193309281798014,
          0.4377655957276416
        ],
        "cpu": [
          0.29212910825119714,
          0.3278151032535077
        ],
        "rss": [
          0.1173388352539496,
          0.1482906208396881
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 "
        ],
        "reservedFirstRun": false
      },
      "ids64": {
        "count": 64,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2245026416214508,
          0.2897654904391905
        ],
        "cpu": [
          0.20496125213241942,
          0.24747111835476043
        ],
        "rss": [
          0.15176300663827658,
          0.1590678991379632
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 ",
          "session=168119 ",
          "session=168126 ",
          "session=168133 ",
          "session=168140 ",
          "session=168147 ",
          "session=168154 ",
          "session=168161 ",
          "session=168168 ",
          "session=168175 ",
          "session=168182 ",
          "session=168189 ",
          "session=168196 ",
          "session=168203 ",
          "session=168210 ",
          "session=168217 ",
          "session=168224 ",
          "session=168231 ",
          "session=168238 ",
          "session=168245 ",
          "session=168252 ",
          "session=168259 ",
          "session=168266 ",
          "session=168273 ",
          "session=168280 ",
          "session=168287 ",
          "session=168294 ",
          "session=168301 ",
          "session=168308 ",
          "session=168315 ",
          "session=168322 ",
          "session=168329 ",
          "session=168336 ",
          "session=168343 ",
          "session=168350 ",
          "session=168357 ",
          "session=168364 ",
          "session=168371 ",
          "session=168378 ",
          "session=168385 ",
          "session=168392 ",
          "session=168399 ",
          "session=168406 ",
          "session=168413 ",
          "session=168420 ",
          "session=168427 ",
          "session=168434 ",
          "session=168441 "
        ],
        "reservedFirstRun": false
      },
      "ids256": {
        "count": 256,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.10782469889848909,
          0.1293697453878962
        ],
        "cpu": [
          0.101399380811315,
          0.11019301974231943
        ],
        "rss": [
          0.16399816896729336,
          0.16939628152457403
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 ",
          "session=168119 ",
          "session=168126 ",
          "session=168133 ",
          "session=168140 ",
          "session=168147 ",
          "session=168154 ",
          "session=168161 ",
          "session=168168 ",
          "session=168175 ",
          "session=168182 ",
          "session=168189 ",
          "session=168196 ",
          "session=168203 ",
          "session=168210 ",
          "session=168217 ",
          "session=168224 ",
          "session=168231 ",
          "session=168238 ",
          "session=168245 ",
          "session=168252 ",
          "session=168259 ",
          "session=168266 ",
          "session=168273 ",
          "session=168280 ",
          "session=168287 ",
          "session=168294 ",
          "session=168301 ",
          "session=168308 ",
          "session=168315 ",
          "session=168322 ",
          "session=168329 ",
          "session=168336 ",
          "session=168343 ",
          "session=168350 ",
          "session=168357 ",
          "session=168364 ",
          "session=168371 ",
          "session=168378 ",
          "session=168385 ",
          "session=168392 ",
          "session=168399 ",
          "session=168406 ",
          "session=168413 ",
          "session=168420 ",
          "session=168427 ",
          "session=168434 ",
          "session=168441 ",
          "session=168448 ",
          "session=168455 ",
          "session=168462 ",
          "session=168469 ",
          "session=168476 ",
          "session=168483 ",
          "session=168490 ",
          "session=168497 ",
          "session=168504 ",
          "session=168511 ",
          "session=168518 ",
          "session=168525 ",
          "session=168532 ",
          "session=168539 ",
          "session=168546 ",
          "session=168553 ",
          "session=168560 ",
          "session=168567 ",
          "session=168574 ",
          "session=168581 ",
          "session=168588 ",
          "session=168595 ",
          "session=168602 ",
          "session=168609 ",
          "session=168616 ",
          "session=168623 ",
          "session=168630 ",
          "session=168637 ",
          "session=168644 ",
          "session=168651 ",
          "session=168658 ",
          "session=168665 ",
          "session=168672 ",
          "session=168679 ",
          "session=168686 ",
          "session=168693 ",
          "session=168700 ",
          "session=168707 ",
          "session=168714 ",
          "session=168721 ",
          "session=168728 ",
          "session=168735 ",
          "session=168742 ",
          "session=168749 ",
          "session=168756 ",
          "session=168763 ",
          "session=168770 ",
          "session=168777 ",
          "session=168784 ",
          "session=168791 ",
          "session=168798 ",
          "session=168805 ",
          "session=168812 ",
          "session=168819 ",
          "session=168826 ",
          "session=168833 ",
          "session=168840 ",
          "session=168847 ",
          "session=168854 ",
          "session=168861 ",
          "session=168868 ",
          "session=168875 ",
          "session=168882 ",
          "session=168889 ",
          "session=168896 ",
          "session=168903 ",
          "session=168910 ",
          "session=168917 ",
          "session=168924 ",
          "session=168931 ",
          "session=168938 ",
          "session=168945 ",
          "session=168952 ",
          "session=168959 ",
          "session=168966 ",
          "session=168973 ",
          "session=168980 ",
          "session=168987 ",
          "session=168994 ",
          "session=169001 ",
          "session=169008 ",
          "session=169015 ",
          "session=169022 ",
          "session=169029 ",
          "session=169036 ",
          "session=169043 ",
          "session=169050 ",
          "session=169057 ",
          "session=169064 ",
          "session=169071 ",
          "session=169078 ",
          "session=169085 ",
          "session=169092 ",
          "session=169099 ",
          "session=169106 ",
          "session=169113 ",
          "session=169120 ",
          "session=169127 ",
          "session=169134 ",
          "session=169141 ",
          "session=169148 ",
          "session=169155 ",
          "session=169162 ",
          "session=169169 ",
          "session=169176 ",
          "session=169183 ",
          "session=169190 ",
          "session=169197 ",
          "session=169204 ",
          "session=169211 ",
          "session=169218 ",
          "session=169225 ",
          "session=169232 ",
          "session=169239 ",
          "session=169246 ",
          "session=169253 ",
          "session=169260 ",
          "session=169267 ",
          "session=169274 ",
          "session=169281 ",
          "session=169288 ",
          "session=169295 ",
          "session=169302 ",
          "session=169309 ",
          "session=169316 ",
          "session=169323 ",
          "session=169330 ",
          "session=169337 ",
          "session=169344 ",
          "session=169351 ",
          "session=169358 ",
          "session=169365 ",
          "session=169372 ",
          "session=169379 ",
          "session=169386 ",
          "session=169393 ",
          "session=169400 ",
          "session=169407 ",
          "session=169414 ",
          "session=169421 ",
          "session=169428 ",
          "session=169435 ",
          "session=169442 ",
          "session=169449 ",
          "session=169456 ",
          "session=169463 ",
          "session=169470 ",
          "session=169477 ",
          "session=169484 ",
          "session=169491 ",
          "session=169498 ",
          "session=169505 ",
          "session=169512 ",
          "session=169519 ",
          "session=169526 ",
          "session=169533 ",
          "session=169540 ",
          "session=169547 ",
          "session=169554 ",
          "session=169561 ",
          "session=169568 ",
          "session=169575 ",
          "session=169582 ",
          "session=169589 ",
          "session=169596 ",
          "session=169603 ",
          "session=169610 ",
          "session=169617 ",
          "session=169624 ",
          "session=169631 ",
          "session=169638 ",
          "session=169645 ",
          "session=169652 ",
          "session=169659 ",
          "session=169666 ",
          "session=169673 ",
          "session=169680 ",
          "session=169687 ",
          "session=169694 ",
          "session=169701 ",
          "session=169708 ",
          "session=169715 ",
          "session=169722 ",
          "session=169729 ",
          "session=169736 ",
          "session=169743 ",
          "session=169750 ",
          "session=169757 ",
          "session=169764 ",
          "session=169771 ",
          "session=169778 ",
          "session=169785 "
        ],
        "reservedFirstRun": false
      },
      "syntax": {
        "count": 938,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.6553491412503348,
          0.8680857402833855
        ],
        "cpu": [
          0.65074632803427,
          0.7315536104902806
        ],
        "rss": [
          0.12073342345156311,
          0.1501585997866081
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          "return",
          "yield",
          "while",
          "import",
          "break",
          "print",
          "switch",
          "continue",
          "loop",
          "struct",
          "interface",
          "class",
          "static",
          "public",
          "await",
          "match",
          "async",
          "enum",
          "assert",
          "const",
          "type",
          "false",
          "true",
          "impl"
        ],
        "reservedFirstRun": false
      },
      "layout": {
        "count": 1172,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6453203668723566,
          0.7408776183864457
        ],
        "cpu": [
          0.6646960331385958,
          0.7327448647434984
        ],
        "rss": [
          0.1516929457519721,
          0.16018130421945373
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          "Window",
          "Document",
          "Editor",
          "Cluster",
          "Syntax",
          "Selection",
          "Layout",
          "Grapheme",
          "Path",
          "Cursor",
          "Measure",
          "Shape",
          "Padding",
          "Offset",
          "Size",
          "Width",
          "Height",
          "Caret",
          "Index",
          "Unicode",
          "Boundary",
          "Anchor",
          "Whitespace",
          "Extent",
          "Header",
          "Footer",
          "Rendering",
          "Glyph",
          "Font",
          "Script",
          "Position",
          "Frame",
          "Region",
          "Column",
          "Scroll",
          "Text",
          "Run",
          "Baseline",
          "Horizontal",
          "Vertical",
          "Align",
          "Wrap",
          "Viewport",
          "Canvas",
          "Highlight",
          "Paint",
          "Buffer",
          "Range"
        ],
        "reservedFirstRun": false
      },
      "extensions": {
        "count": 99,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.682811291032663,
          0.921708541644443
        ],
        "cpu": [
          0.6823049694080098,
          0.7378880514181306
        ],
        "rss": [
          0.11942204011760846,
          0.15030337722788337
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          ".py",
          ".rs",
          ".ts",
          ".tsx",
          ".js",
          ".html",
          ".css",
          ".md",
          ".cpp",
          ".hpp",
          ".toml",
          ".json",
          ".png",
          ".wasm",
          ".kn",
          ".lean",
          ".csv",
          ".txt",
          ".zip",
          ".svg",
          ".xml",
          ".cjs",
          ".yml",
          ".mjs",
          ".rb",
          ".jpg",
          ".avif",
          ".jpeg",
          ".zst",
          ".gz",
          ".bin",
          ".pdf"
        ],
        "reservedFirstRun": false
      },
      "scripts": {
        "count": 1205,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3246343334304843,
          0.4460593897649
        ],
        "cpu": [
          0.3634106377081518,
          0.4074267533134762
        ],
        "rss": [
          0.1190144085290265,
          0.15033757356653513
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": [
          "\u1e9e",
          "\u0160",
          "Stra\u00dfe",
          "Wien",
          "Paris",
          "\u0391\u0398\u0397\u039d\u0391",
          "\u039c\u039c",
          "\u039a\u0391\u03a4\u0391\u0393\u03a1\u0391\u03a6\u0389",
          "\u00b5m",
          "Size",
          "\u6771\u4eac",
          "\u5927\u962a",
          "\u5317\u6d77\u9053",
          "\u041c\u043e\u0441\u043a\u0432\u0430",
          "\u041f\u0420\u0418\u0412\u0415\u0422",
          "\u0421\u0415\u0420\u0412\u0418\u0421",
          "\u0394\u0395\u0394\u039f\u039c\u0388\u039d\u03a9\u039d",
          "V\u00e9rification",
          "\u212aelvin",
          "\ud801\udc28eseret",
          "Qu\u00e9bec",
          "S\u00e3o",
          "Z\u00fcrich",
          "M\u00fcnchen"
        ],
        "reservedFirstRun": false
      },
      "tasks": {
        "count": 128,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.14427846760679053,
          0.18969103394785225
        ],
        "cpu": [
          0.15126924232755917,
          0.16325087194982854
        ],
        "rss": [
          0.14476398041407987,
          0.15197592340779453
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": [
          "task=27000",
          "task=27015",
          "task=27030",
          "task=27045",
          "task=27060",
          "task=27075",
          "task=27090",
          "task=27105",
          "task=27120",
          "task=27135",
          "task=27150",
          "task=27165",
          "task=27180",
          "task=27195",
          "task=27210",
          "task=27225",
          "task=27240",
          "task=27255",
          "task=27270",
          "task=27285",
          "task=27300",
          "task=27315",
          "task=27330",
          "task=27345",
          "task=27360",
          "task=27375",
          "task=27390",
          "task=27405",
          "task=27420",
          "task=27435",
          "task=27450",
          "task=27465",
          "task=27480",
          "task=27495",
          "task=27510",
          "task=27525",
          "task=27540",
          "task=27555",
          "task=27570",
          "task=27585",
          "task=27600",
          "task=27615",
          "task=27630",
          "task=27645",
          "task=27660",
          "task=27675",
          "task=27690",
          "task=27705",
          "task=27720",
          "task=27735",
          "task=27750",
          "task=27765",
          "task=27780",
          "task=27795",
          "task=27810",
          "task=27825",
          "task=27840",
          "task=27855",
          "task=27870",
          "task=27885",
          "task=27900",
          "task=27915",
          "task=27930",
          "task=27945",
          "task=27960",
          "task=27975",
          "task=27990",
          "task=28005",
          "task=28020",
          "task=28035",
          "task=28050",
          "task=28065",
          "task=28080",
          "task=28095",
          "task=28110",
          "task=28125",
          "task=28140",
          "task=28155",
          "task=28170",
          "task=28185",
          "task=28200",
          "task=28215",
          "task=28230",
          "task=28245",
          "task=28260",
          "task=28275",
          "task=28290",
          "task=28305",
          "task=28320",
          "task=28335",
          "task=28350",
          "task=28365",
          "task=28380",
          "task=28395",
          "task=28410",
          "task=28425",
          "task=28440",
          "task=28455",
          "task=28470",
          "task=28485",
          "task=28500",
          "task=28515",
          "task=28530",
          "task=28545",
          "task=28560",
          "task=28575",
          "task=28590",
          "task=28605",
          "task=28620",
          "task=28635",
          "task=28650",
          "task=28665",
          "task=28680",
          "task=28695",
          "task=28710",
          "task=28725",
          "task=28740",
          "task=28755",
          "task=28770",
          "task=28785",
          "task=28800",
          "task=28815",
          "task=28830",
          "task=28845",
          "task=28860",
          "task=28875",
          "task=28890",
          "task=28905"
        ],
        "reservedFirstRun": false
      },
      "actions": {
        "count": 5631,
        "rounds": 30,
        "sooner": 17,
        "wall": [
          0.9619164571596691,
          1.0360021923048914
        ],
        "cpu": [
          0.9900933994578259,
          1.0432693523354313
        ],
        "rss": [
          0.15079989199036037,
          0.1601793264353207
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "append",
          "assign",
          "attach",
          "bind",
          "break",
          "build",
          "cancel",
          "check",
          "choose",
          "clean",
          "clear",
          "close",
          "collect",
          "combine",
          "compare",
          "compute",
          "confirm",
          "convert",
          "copy",
          "count",
          "create",
          "decode",
          "delete",
          "derive",
          "dispatch",
          "draw",
          "edit",
          "emit",
          "encode",
          "erase",
          "evaluate",
          "exit",
          "expand",
          "export",
          "fetch",
          "filter",
          "find",
          "flush",
          "format",
          "generate",
          "import",
          "include",
          "insert",
          "inspect",
          "install",
          "invoke",
          "join",
          "label",
          "limit",
          "list",
          "load",
          "locate",
          "make",
          "match",
          "merge",
          "normalize",
          "open",
          "parse",
          "print",
          "process",
          "read",
          "remove",
          "render",
          "return"
        ],
        "reservedFirstRun": true
      },
      "geometry": {
        "count": 4701,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4083638822557909,
          0.5028739752039788
        ],
        "cpu": [
          0.44680230206359006,
          0.4917344887409912
        ],
        "rss": [
          0.13699117918604398,
          0.14392343771442875
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "alignment",
          "arc",
          "arrow",
          "baseline",
          "border",
          "bottom",
          "brush",
          "canvas",
          "center",
          "circle",
          "clip",
          "color",
          "column",
          "control",
          "coordinate",
          "corner",
          "curve",
          "depth",
          "diagram",
          "direction",
          "distance",
          "edge",
          "ellipse",
          "field",
          "fill",
          "font",
          "frame",
          "gradient",
          "grid",
          "height",
          "horizontal",
          "icon",
          "image",
          "label",
          "layer",
          "left",
          "length",
          "line",
          "margin",
          "mesh",
          "model",
          "move",
          "offset",
          "origin",
          "outline",
          "padding",
          "panel",
          "path",
          "pixel",
          "point",
          "polygon",
          "position",
          "radius",
          "rectangle",
          "region",
          "right",
          "rotate",
          "scale",
          "segment",
          "shape",
          "size",
          "solid",
          "spacing",
          "square",
          "start",
          "stroke",
          "style",
          "surface",
          "tangent",
          "text",
          "top",
          "translation",
          "triangle",
          "vector",
          "vertex",
          "vertical",
          "width"
        ],
        "reservedFirstRun": true
      },
      "options": {
        "count": 103,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5385998308716993,
          0.644533909552806
        ],
        "cpu": [
          0.5318315163626988,
          0.5735642263430121
        ],
        "rss": [
          0.14584702607094738,
          0.15361716116484103
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "--check",
          "--clean",
          "--count",
          "--data",
          "--debug",
          "--default",
          "--diff",
          "--directory",
          "--enable",
          "--error",
          "--export",
          "--file",
          "--filter",
          "--flags",
          "--force",
          "--format",
          "--full",
          "--help",
          "--host",
          "--index",
          "--input",
          "--install",
          "--io",
          "--json",
          "--label",
          "--lib",
          "--limit",
          "--list",
          "--local",
          "--log",
          "--map",
          "--mode",
          "--model",
          "--name",
          "--no-solver",
          "--opt",
          "--order",
          "--out",
          "--output",
          "--path",
          "--profile",
          "--quiet",
          "--raw",
          "--read",
          "--release",
          "--report",
          "--root",
          "--rounds",
          "--seed",
          "--size",
          "--sort",
          "--source",
          "--target",
          "--test",
          "--time",
          "--timeout",
          "--trace",
          "--type",
          "--update",
          "--verbose",
          "--version",
          "--wasm",
          "--width",
          "--workers",
          "--write"
        ],
        "reservedFirstRun": true
      },
      "python": {
        "count": 353,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.278909541234904,
          0.3783336328864608
        ],
        "cpu": [
          0.28950221506972007,
          0.31153850585400344
        ],
        "rss": [
          0.13401555760912426,
          0.13981864112216522
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "argparse.ArgumentParser",
          "collections.Counter",
          "concurrent.futures",
          "contextlib.contextmanager",
          "csv.DictReader",
          "csv.DictWriter",
          "csv.reader",
          "csv.writer",
          "dataclasses.dataclass",
          "dataclasses.replace",
          "datetime.datetime",
          "enumerate(",
          "functools.partial",
          "hashlib.sha256",
          "io.BytesIO",
          "io.StringIO",
          "itertools.chain",
          "itertools.islice",
          "itertools.product",
          "json.dump",
          "json.dumps",
          "json.load",
          "json.loads",
          "logging.debug",
          "math.ceil",
          "math.floor",
          "math.isclose",
          "math.sqrt",
          "os.chmod",
          "os.environ",
          "os.getcwd",
          "os.listdir",
          "os.makedirs",
          "os.path",
          "os.replace",
          "os.remove",
          "os.stat",
          "os.walk",
          "pathlib.Path",
          "platform.machine",
          "random.Random",
          "random.choice",
          "re.compile",
          "re.findall",
          "re.match",
          "re.search",
          "re.sub",
          "shutil.copy",
          "shutil.rmtree",
          "shutil.which",
          "sorted(",
          "statistics.mean",
          "statistics.median",
          "statistics.stdev",
          "struct.pack",
          "struct.unpack",
          "subprocess.DEVNULL",
          "subprocess.PIPE",
          "subprocess.check_output",
          "subprocess.run",
          "sys.argv",
          "sys.exit",
          "sys.path",
          "sys.stderr",
          "sys.stdout",
          "tempfile.TemporaryDirectory",
          "time.monotonic",
          "time.perf_counter",
          "time.time",
          "typing.Callable",
          "typing.Optional",
          "unittest.TestCase"
        ],
        "reservedFirstRun": true
      },
      "inventory": {
        "count": 52,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5449381640157245,
          0.5801821353390848
        ],
        "cpu": [
          0.5370214818322931,
          0.5729345075211746
        ],
        "rss": [
          0.1220545114189825,
          0.1274214299311616
        ],
        "rows": 10000,
        "bytes": 607132,
        "patterns": [
          "sku=000013 ",
          "sku=000186 ",
          "sku=000359 ",
          "sku=000532 ",
          "sku=000705 ",
          "sku=000878 ",
          "sku=001051 ",
          "sku=001224 ",
          "sku=001397 ",
          "sku=001570 ",
          "sku=001743 ",
          "sku=001916 ",
          "sku=002089 ",
          "sku=002262 ",
          "sku=002435 ",
          "sku=002608 ",
          "sku=002781 ",
          "sku=002954 ",
          "sku=003127 ",
          "sku=003300 ",
          "sku=003473 ",
          "sku=003646 ",
          "sku=003819 ",
          "sku=003992 ",
          "sku=004165 ",
          "sku=004338 ",
          "sku=004511 ",
          "sku=004684 ",
          "sku=004857 ",
          "sku=005030 ",
          "sku=005203 ",
          "sku=005376 ",
          "sku=005549 ",
          "sku=005722 ",
          "sku=005895 ",
          "sku=006068 ",
          "sku=006241 ",
          "sku=006414 ",
          "sku=006587 ",
          "sku=006760 ",
          "sku=006933 ",
          "sku=007106 ",
          "sku=007279 ",
          "sku=007452 ",
          "sku=007625 ",
          "sku=007798 ",
          "sku=007971 ",
          "sku=008144 ",
          "sku=008317 ",
          "sku=008490 ",
          "sku=008663 ",
          "sku=008836 ",
          "sku=009009 ",
          "sku=009182 ",
          "sku=009355 ",
          "sku=009528 ",
          "sku=009701 ",
          "sku=009874 ",
          "sku=010047 ",
          "sku=010220 ",
          "sku=010393 ",
          "sku=010566 ",
          "sku=010739 ",
          "sku=010912 ",
          "sku=011085 ",
          "sku=011258 ",
          "sku=011431 ",
          "sku=011604 ",
          "sku=011777 ",
          "sku=011950 ",
          "sku=012123 ",
          "sku=012296 ",
          "sku=012469 ",
          "sku=012642 ",
          "sku=012815 ",
          "sku=012988 ",
          "sku=013161 ",
          "sku=013334 ",
          "sku=013507 ",
          "sku=013680 ",
          "sku=013853 ",
          "sku=014026 ",
          "sku=014199 ",
          "sku=014372 ",
          "sku=014545 ",
          "sku=014718 ",
          "sku=014891 ",
          "sku=015064 ",
          "sku=015237 ",
          "sku=015410 ",
          "sku=015583 ",
          "sku=015756 ",
          "sku=015929 ",
          "sku=016102 ",
          "sku=016275 ",
          "sku=016448 ",
          "sku=016621 ",
          "sku=016794 ",
          "sku=016967 ",
          "sku=017140 ",
          "sku=017313 ",
          "sku=017486 ",
          "sku=017659 ",
          "sku=017832 ",
          "sku=018005 ",
          "sku=018178 ",
          "sku=018351 ",
          "sku=018524 ",
          "sku=018697 ",
          "sku=018870 ",
          "sku=019043 ",
          "sku=019216 ",
          "sku=019389 ",
          "sku=019562 ",
          "sku=019735 ",
          "sku=019908 ",
          "sku=020081 ",
          "sku=020254 ",
          "sku=020427 ",
          "sku=020600 ",
          "sku=020773 ",
          "sku=020946 ",
          "sku=021119 ",
          "sku=021292 ",
          "sku=021465 ",
          "sku=021638 ",
          "sku=021811 ",
          "sku=021984 ",
          "sku=022157 ",
          "sku=022330 ",
          "sku=022503 ",
          "sku=022676 ",
          "sku=022849 ",
          "sku=023022 ",
          "sku=023195 ",
          "sku=023368 ",
          "sku=023541 ",
          "sku=023714 ",
          "sku=023887 ",
          "sku=024060 ",
          "sku=024233 ",
          "sku=024406 ",
          "sku=024579 ",
          "sku=024752 ",
          "sku=024925 ",
          "sku=025098 ",
          "sku=025271 ",
          "sku=025444 ",
          "sku=025617 ",
          "sku=025790 ",
          "sku=025963 ",
          "sku=026136 ",
          "sku=026309 ",
          "sku=026482 ",
          "sku=026655 ",
          "sku=026828 ",
          "sku=027001 ",
          "sku=027174 ",
          "sku=027347 ",
          "sku=027520 ",
          "sku=027693 ",
          "sku=027866 ",
          "sku=028039 ",
          "sku=028212 ",
          "sku=028385 ",
          "sku=028558 ",
          "sku=028731 ",
          "sku=028904 ",
          "sku=029077 ",
          "sku=029250 ",
          "sku=029423 ",
          "sku=029596 ",
          "sku=029769 ",
          "sku=029942 ",
          "sku=030115 ",
          "sku=030288 ",
          "sku=030461 ",
          "sku=030634 ",
          "sku=030807 ",
          "sku=030980 ",
          "sku=031153 ",
          "sku=031326 ",
          "sku=031499 ",
          "sku=031672 ",
          "sku=031845 ",
          "sku=032018 ",
          "sku=032191 ",
          "sku=032364 ",
          "sku=032537 ",
          "sku=032710 ",
          "sku=032883 ",
          "sku=033056 ",
          "sku=033229 ",
          "sku=033402 ",
          "sku=033575 ",
          "sku=033748 ",
          "sku=033921 ",
          "sku=034094 ",
          "sku=034267 ",
          "sku=034440 ",
          "sku=034613 ",
          "sku=034786 ",
          "sku=034959 ",
          "sku=035132 ",
          "sku=035305 ",
          "sku=035478 ",
          "sku=035651 ",
          "sku=035824 ",
          "sku=035997 ",
          "sku=036170 ",
          "sku=036343 ",
          "sku=036516 ",
          "sku=036689 ",
          "sku=036862 ",
          "sku=037035 ",
          "sku=037208 ",
          "sku=037381 ",
          "sku=037554 ",
          "sku=037727 ",
          "sku=037900 ",
          "sku=038073 ",
          "sku=038246 ",
          "sku=038419 ",
          "sku=038592 ",
          "sku=038765 ",
          "sku=038938 ",
          "sku=039111 ",
          "sku=039284 ",
          "sku=039457 ",
          "sku=039630 ",
          "sku=039803 ",
          "sku=039976 ",
          "sku=040149 ",
          "sku=040322 ",
          "sku=040495 ",
          "sku=040668 ",
          "sku=040841 ",
          "sku=041014 ",
          "sku=041187 ",
          "sku=041360 ",
          "sku=041533 ",
          "sku=041706 ",
          "sku=041879 ",
          "sku=042052 ",
          "sku=042225 ",
          "sku=042398 ",
          "sku=042571 ",
          "sku=042744 ",
          "sku=042917 ",
          "sku=043090 ",
          "sku=043263 ",
          "sku=043436 ",
          "sku=043609 ",
          "sku=043782 ",
          "sku=043955 ",
          "sku=044128 "
        ],
        "reservedFirstRun": true
      },
      "depots": {
        "count": 353,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.1897949125332874,
          0.24436832269358424
        ],
        "cpu": [
          0.18184450525247423,
          0.21633313645542662
        ],
        "rss": [
          0.10812330717070681,
          0.13579592434508247
        ],
        "rows": 10000,
        "bytes": 607132,
        "patterns": [
          "\u0141\u00d3D\u0179/000 ",
          "\u0141\u00d3D\u0179/001 ",
          "\u0141\u00d3D\u0179/002 ",
          "\u0141\u00d3D\u0179/003 ",
          "\u0141\u00d3D\u0179/004 ",
          "\u0141\u00d3D\u0179/005 ",
          "\u0141\u00d3D\u0179/006 ",
          "\u0141\u00d3D\u0179/007 ",
          "\u0141\u00d3D\u0179/008 ",
          "\u0141\u00d3D\u0179/009 ",
          "\u0141\u00d3D\u0179/010 ",
          "\u0141\u00d3D\u0179/011 ",
          "BERLIN/000 ",
          "BERLIN/001 ",
          "BERLIN/002 ",
          "BERLIN/003 ",
          "BERLIN/004 ",
          "BERLIN/005 ",
          "BERLIN/006 ",
          "BERLIN/007 ",
          "BERLIN/008 ",
          "BERLIN/009 ",
          "BERLIN/010 ",
          "BERLIN/011 ",
          "\u0391\u0398\u0389\u039d\u0391/000 ",
          "\u0391\u0398\u0389\u039d\u0391/001 ",
          "\u0391\u0398\u0389\u039d\u0391/002 ",
          "\u0391\u0398\u0389\u039d\u0391/003 ",
          "\u0391\u0398\u0389\u039d\u0391/004 ",
          "\u0391\u0398\u0389\u039d\u0391/005 ",
          "\u0391\u0398\u0389\u039d\u0391/006 ",
          "\u0391\u0398\u0389\u039d\u0391/007 ",
          "\u0391\u0398\u0389\u039d\u0391/008 ",
          "\u0391\u0398\u0389\u039d\u0391/009 ",
          "\u0391\u0398\u0389\u039d\u0391/010 ",
          "\u0391\u0398\u0389\u039d\u0391/011 ",
          "\u6771\u4eac/000 ",
          "\u6771\u4eac/001 ",
          "\u6771\u4eac/002 ",
          "\u6771\u4eac/003 ",
          "\u6771\u4eac/004 ",
          "\u6771\u4eac/005 ",
          "\u6771\u4eac/006 ",
          "\u6771\u4eac/007 ",
          "\u6771\u4eac/008 ",
          "\u6771\u4eac/009 ",
          "\u6771\u4eac/010 ",
          "\u6771\u4eac/011 ",
          "\u0130ZM\u0130R/000 ",
          "\u0130ZM\u0130R/001 ",
          "\u0130ZM\u0130R/002 ",
          "\u0130ZM\u0130R/003 ",
          "\u0130ZM\u0130R/004 ",
          "\u0130ZM\u0130R/005 ",
          "\u0130ZM\u0130R/006 ",
          "\u0130ZM\u0130R/007 ",
          "\u0130ZM\u0130R/008 ",
          "\u0130ZM\u0130R/009 ",
          "\u0130ZM\u0130R/010 ",
          "\u0130ZM\u0130R/011 ",
          "Z\u00dcRICH/000 ",
          "Z\u00dcRICH/001 ",
          "Z\u00dcRICH/002 ",
          "Z\u00dcRICH/003 ",
          "Z\u00dcRICH/004 ",
          "Z\u00dcRICH/005 ",
          "Z\u00dcRICH/006 ",
          "Z\u00dcRICH/007 ",
          "Z\u00dcRICH/008 ",
          "Z\u00dcRICH/009 ",
          "Z\u00dcRICH/010 ",
          "Z\u00dcRICH/011 ",
          "KYIV/000 ",
          "KYIV/001 ",
          "KYIV/002 ",
          "KYIV/003 ",
          "KYIV/004 ",
          "KYIV/005 ",
          "KYIV/006 ",
          "KYIV/007 ",
          "KYIV/008 ",
          "KYIV/009 ",
          "KYIV/010 ",
          "KYIV/011 ",
          "QU\u00c9BEC/000 ",
          "QU\u00c9BEC/001 ",
          "QU\u00c9BEC/002 ",
          "QU\u00c9BEC/003 ",
          "QU\u00c9BEC/004 ",
          "QU\u00c9BEC/005 ",
          "QU\u00c9BEC/006 ",
          "QU\u00c9BEC/007 ",
          "QU\u00c9BEC/008 ",
          "QU\u00c9BEC/009 ",
          "QU\u00c9BEC/010 ",
          "QU\u00c9BEC/011 "
        ],
        "reservedFirstRun": true
      }
    }
  },
  "bloodIndexed": {
    "scores": {
      "flags16": {
        "SlopLang": {
          "wall": 0.591352,
          "cpu": 0.5115000000000001,
          "rss": 758.0
        },
        "Blood": {
          "wall": 1.122115,
          "cpu": 0.9964999999999999,
          "rss": 4684.0
        },
        "ripgrep": {
          "wall": 3.1034595,
          "cpu": 2.9145,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.5822665,
          "cpu": 0.503,
          "rss": 548.0
        }
      },
      "flags17": {
        "SlopLang": {
          "wall": 0.614215,
          "cpu": 0.525,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.115709,
          "cpu": 1.015,
          "rss": 4672.0
        },
        "ripgrep": {
          "wall": 3.192032,
          "cpu": 3.0385,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 0.5981645,
          "cpu": 0.5225,
          "rss": 548.0
        }
      },
      "flags32": {
        "SlopLang": {
          "wall": 0.7523705,
          "cpu": 0.666,
          "rss": 758.0
        },
        "Blood": {
          "wall": 1.139091,
          "cpu": 1.0579999999999998,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 4.0753145,
          "cpu": 3.8635,
          "rss": 5914.0
        },
        "Previous": {
          "wall": 0.7454835,
          "cpu": 0.662,
          "rss": 552.0
        }
      },
      "flags64": {
        "SlopLang": {
          "wall": 0.9228895,
          "cpu": 0.829,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.2447300000000001,
          "cpu": 1.154,
          "rss": 4716.0
        },
        "ripgrep": {
          "wall": 4.9690685,
          "cpu": 4.76,
          "rss": 6166.0
        },
        "Previous": {
          "wall": 0.8931199999999999,
          "cpu": 0.8134999999999999,
          "rss": 758.0
        }
      },
      "words16": {
        "SlopLang": {
          "wall": 0.7913494999999999,
          "cpu": 0.69,
          "rss": 544.0
        },
        "Blood": {
          "wall": 1.1608815,
          "cpu": 1.0425,
          "rss": 4690.0
        },
        "ripgrep": {
          "wall": 4.6081140000000005,
          "cpu": 4.353,
          "rss": 5918.0
        },
        "Previous": {
          "wall": 0.7704314999999999,
          "cpu": 0.6865000000000001,
          "rss": 654.0
        }
      },
      "words17": {
        "SlopLang": {
          "wall": 0.727923,
          "cpu": 0.635,
          "rss": 758.0
        },
        "Blood": {
          "wall": 1.1610615,
          "cpu": 1.0765,
          "rss": 4718.0
        },
        "ripgrep": {
          "wall": 4.612569000000001,
          "cpu": 4.436999999999999,
          "rss": 5912.0
        },
        "Previous": {
          "wall": 0.716378,
          "cpu": 0.6295,
          "rss": 764.0
        }
      },
      "words32": {
        "SlopLang": {
          "wall": 1.067405,
          "cpu": 0.9425,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.3984670000000001,
          "cpu": 1.2839999999999998,
          "rss": 4672.0
        },
        "ripgrep": {
          "wall": 8.9415195,
          "cpu": 8.6915,
          "rss": 5898.0
        },
        "Previous": {
          "wall": 1.024763,
          "cpu": 0.944,
          "rss": 756.0
        }
      },
      "words64": {
        "SlopLang": {
          "wall": 1.1285185,
          "cpu": 0.997,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.8080095,
          "cpu": 1.6320000000000001,
          "rss": 4952.0
        },
        "ripgrep": {
          "wall": 14.990013999999999,
          "cpu": 14.750499999999999,
          "rss": 6138.0
        },
        "Previous": {
          "wall": 1.179573,
          "cpu": 1.0665,
          "rss": 762.0
        }
      },
      "ids17": {
        "SlopLang": {
          "wall": 0.554683,
          "cpu": 0.4825,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.6762795,
          "cpu": 1.5585,
          "rss": 4676.0
        },
        "ripgrep": {
          "wall": 2.580921,
          "cpu": 2.4605,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.5898855000000001,
          "cpu": 0.499,
          "rss": 656.0
        }
      },
      "ids64": {
        "SlopLang": {
          "wall": 0.76686,
          "cpu": 0.691,
          "rss": 656.0
        },
        "Blood": {
          "wall": 3.3421165000000004,
          "cpu": 3.189,
          "rss": 4688.0
        },
        "ripgrep": {
          "wall": 4.0322895,
          "cpu": 3.8515,
          "rss": 6172.0
        },
        "Previous": {
          "wall": 0.793459,
          "cpu": 0.713,
          "rss": 552.0
        }
      },
      "ids256": {
        "SlopLang": {
          "wall": 1.187852,
          "cpu": 1.0585,
          "rss": 548.0
        },
        "Blood": {
          "wall": 10.3881275,
          "cpu": 10.1115,
          "rss": 5690.0
        },
        "ripgrep": {
          "wall": 9.273912,
          "cpu": 9.014,
          "rss": 6878.0
        },
        "Previous": {
          "wall": 1.1936395,
          "cpu": 1.074,
          "rss": 764.0
        }
      },
      "syntax": {
        "SlopLang": {
          "wall": 0.899363,
          "cpu": 0.828,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.2909105,
          "cpu": 1.1985000000000001,
          "rss": 4672.0
        },
        "ripgrep": {
          "wall": 5.6029599999999995,
          "cpu": 5.377,
          "rss": 5904.0
        },
        "Previous": {
          "wall": 0.941863,
          "cpu": 0.8254999999999999,
          "rss": 756.0
        }
      },
      "layout": {
        "SlopLang": {
          "wall": 0.973607,
          "cpu": 0.887,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.6158125,
          "cpu": 1.482,
          "rss": 4682.0
        },
        "ripgrep": {
          "wall": 12.917036,
          "cpu": 12.6065,
          "rss": 6136.0
        },
        "Previous": {
          "wall": 1.1143044999999998,
          "cpu": 1.0145,
          "rss": 552.0
        }
      },
      "extensions": {
        "SlopLang": {
          "wall": 0.8491615,
          "cpu": 0.7375,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.1587655,
          "cpu": 1.08,
          "rss": 4678.0
        },
        "ripgrep": {
          "wall": 2.853996,
          "cpu": 2.6955,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.8465045,
          "cpu": 0.739,
          "rss": 756.0
        }
      },
      "scripts": {
        "SlopLang": {
          "wall": 1.006761,
          "cpu": 0.9185000000000001,
          "rss": 556.0
        },
        "Blood": {
          "wall": 2.5613655,
          "cpu": 2.3425000000000002,
          "rss": 5088.0
        },
        "ripgrep": {
          "wall": 5.396779,
          "cpu": 5.0344999999999995,
          "rss": 5976.0
        },
        "Previous": {
          "wall": 1.0209644999999998,
          "cpu": 0.902,
          "rss": 556.0
        }
      },
      "tasks": {
        "SlopLang": {
          "wall": 0.967492,
          "cpu": 0.8565,
          "rss": 554.0
        },
        "Blood": {
          "wall": 5.8173825,
          "cpu": 5.625500000000001,
          "rss": 4926.0
        },
        "ripgrep": {
          "wall": 4.351348,
          "cpu": 4.196,
          "rss": 6172.0
        },
        "Previous": {
          "wall": 1.19169,
          "cpu": 1.0925,
          "rss": 756.0
        }
      },
      "actions": {
        "SlopLang": {
          "wall": 2.6547905,
          "cpu": 2.5090000000000003,
          "rss": 550.0
        },
        "Blood": {
          "wall": 3.0987355,
          "cpu": 2.904,
          "rss": 4676.0
        },
        "ripgrep": {
          "wall": 18.6929585,
          "cpu": 18.164,
          "rss": 6144.0
        },
        "Previous": {
          "wall": 3.4232465,
          "cpu": 3.269,
          "rss": 758.0
        }
      },
      "geometry": {
        "SlopLang": {
          "wall": 2.5974045,
          "cpu": 2.4835000000000003,
          "rss": 552.0
        },
        "Blood": {
          "wall": 5.766931,
          "cpu": 5.5009999999999994,
          "rss": 5168.0
        },
        "ripgrep": {
          "wall": 16.099155,
          "cpu": 15.79,
          "rss": 6134.0
        },
        "Previous": {
          "wall": 3.1164245,
          "cpu": 3.0045,
          "rss": 760.0
        }
      },
      "options": {
        "SlopLang": {
          "wall": 2.105762,
          "cpu": 1.904,
          "rss": 548.0
        },
        "Blood": {
          "wall": 3.7137345,
          "cpu": 3.539,
          "rss": 4894.0
        },
        "ripgrep": {
          "wall": 5.303062000000001,
          "cpu": 5.1245,
          "rss": 6172.0
        },
        "Previous": {
          "wall": 1.960175,
          "cpu": 1.8479999999999999,
          "rss": 556.0
        }
      },
      "python": {
        "SlopLang": {
          "wall": 2.212205,
          "cpu": 2.0860000000000003,
          "rss": 554.0
        },
        "Blood": {
          "wall": 6.3906244999999995,
          "cpu": 6.2170000000000005,
          "rss": 5426.0
        },
        "ripgrep": {
          "wall": 6.6267505,
          "cpu": 6.467499999999999,
          "rss": 6364.0
        },
        "Previous": {
          "wall": 2.5345575,
          "cpu": 2.397,
          "rss": 764.0
        }
      },
      "inventory": {
        "SlopLang": {
          "wall": 2.7969235,
          "cpu": 2.6020000000000003,
          "rss": 658.0
        },
        "Blood": {
          "wall": 4.4701059999999995,
          "cpu": 4.276999999999999,
          "rss": 5888.0
        },
        "ripgrep": {
          "wall": 6.6402545,
          "cpu": 6.5005,
          "rss": 6502.0
        },
        "Previous": {
          "wall": 18.3715435,
          "cpu": 18.085,
          "rss": 552.0
        }
      },
      "depots": {
        "SlopLang": {
          "wall": 3.382279,
          "cpu": 3.2510000000000003,
          "rss": 756.0
        },
        "Blood": {
          "wall": 13.4628585,
          "cpu": 13.21,
          "rss": 5094.0
        },
        "ripgrep": {
          "wall": 4.463444,
          "cpu": 4.3345,
          "rss": 6130.0
        },
        "Previous": {
          "wall": 6.5912255,
          "cpu": 6.3955,
          "rss": 656.0
        }
      }
    },
    "detail": {
      "flags16": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.41649434569508526,
          0.5548018174164338
        ],
        "cpu": [
          0.4871439344786171,
          0.5233626989589553
        ],
        "rss": [
          0.12387911111257431,
          0.15479102544404238
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches"
        ],
        "reservedFirstRun": false
      },
      "flags17": {
        "count": 4,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.3216754876214129,
          0.659845343250319
        ],
        "cpu": [
          0.5061608162442761,
          0.5504588078516536
        ],
        "rss": [
          0.11890919513803531,
          0.14788268333040036
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns"
        ],
        "reservedFirstRun": false
      },
      "flags32": {
        "count": 4,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6144891501247116,
          0.8363750059064352
        ],
        "cpu": [
          0.6096710092953673,
          0.6500925446272466
        ],
        "rss": [
          0.12412070984434506,
          0.1566226120181865
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns",
          "--line-buffered",
          "--heading",
          "--stats",
          "--trim",
          "--crlf",
          "--text",
          "--encoding",
          "--glob",
          "--type",
          "--threads",
          "--type-add",
          "--color",
          "--type-clear",
          "--null",
          "--mmap"
        ],
        "reservedFirstRun": false
      },
      "flags64": {
        "count": 24,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7168232230075585,
          0.7669117706558786
        ],
        "cpu": [
          0.7035922128831814,
          0.7363590040707988
        ],
        "rss": [
          0.12692240190502824,
          0.15580230982912757
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns",
          "--line-buffered",
          "--heading",
          "--stats",
          "--trim",
          "--crlf",
          "--text",
          "--encoding",
          "--glob",
          "--type",
          "--threads",
          "--type-add",
          "--color",
          "--type-clear",
          "--null",
          "--mmap",
          "--binary",
          "--multiline",
          "--with-filename",
          "--passthru",
          "--no-config",
          "--only-matching",
          "--help",
          "--flags",
          "--line-number",
          "--no-solver",
          "--check",
          "--out",
          "--wasm",
          "--opt",
          "--workers",
          "--io",
          "--target",
          "--linux",
          "--aarch64",
          "--build",
          "--input",
          "--path",
          "--system",
          "--model",
          "--output",
          "--slice",
          "--source",
          "--name",
          "--path-prefix",
          "--shell",
          "--prefix",
          "--time"
        ],
        "reservedFirstRun": false
      },
      "words16": {
        "count": 236,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6465534955687454,
          0.7188398657355226
        ],
        "cpu": [
          0.6518317478769695,
          0.6914576645516457
        ],
        "rss": [
          0.11588763703018623,
          0.14556159476902134
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request"
        ],
        "reservedFirstRun": false
      },
      "words17": {
        "count": 241,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5919077287418986,
          0.7409428111440125
        ],
        "cpu": [
          0.5721983467474681,
          0.6165701823239425
        ],
        "rss": [
          0.12195656342994488,
          0.15253081196019572
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle"
        ],
        "reservedFirstRun": false
      },
      "words32": {
        "count": 643,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7200634798432123,
          0.826783689919403
        ],
        "cpu": [
          0.7087077537446019,
          0.8149844604191522
        ],
        "rss": [
          0.11655554608231868,
          0.14421008103538535
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle",
          "Source",
          "Target",
          "Marker",
          "Argument",
          "Missing",
          "Closed",
          "Queue",
          "Offline",
          "Disk",
          "Waiting",
          "Session",
          "Login",
          "Read",
          "Write",
          "File"
        ],
        "reservedFirstRun": false
      },
      "words64": {
        "count": 977,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5817375372771628,
          0.6737323729929585
        ],
        "cpu": [
          0.5814565440390611,
          0.6695575506342021
        ],
        "rss": [
          0.1129365412482902,
          0.1406350181903109
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle",
          "Source",
          "Target",
          "Marker",
          "Argument",
          "Missing",
          "Closed",
          "Queue",
          "Offline",
          "Disk",
          "Waiting",
          "Session",
          "Login",
          "Read",
          "Write",
          "File",
          "Open",
          "Event",
          "Message",
          "Load",
          "Fetch",
          "Store",
          "Record",
          "Cache",
          "Trace",
          "Expired",
          "Compute",
          "Settings",
          "Config",
          "Size",
          "Current",
          "Count",
          "Format",
          "Operation",
          "Version",
          "Language",
          "Interval",
          "Client",
          "Network",
          "Server",
          "Host",
          "Ready",
          "Abort",
          "Debug",
          "Local",
          "Global",
          "Default",
          "Access"
        ],
        "reservedFirstRun": false
      },
      "ids17": {
        "count": 17,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3167516600299782,
          0.40470686873668643
        ],
        "cpu": [
          0.29921134254881643,
          0.3428001955171485
        ],
        "rss": [
          0.1196215800405603,
          0.1501794961476354
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 "
        ],
        "reservedFirstRun": false
      },
      "ids64": {
        "count": 64,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2203376514408587,
          0.253569300560003
        ],
        "cpu": [
          0.20806122950422415,
          0.2220336725225759
        ],
        "rss": [
          0.11964715830967917,
          0.15154363799152468
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 ",
          "session=168119 ",
          "session=168126 ",
          "session=168133 ",
          "session=168140 ",
          "session=168147 ",
          "session=168154 ",
          "session=168161 ",
          "session=168168 ",
          "session=168175 ",
          "session=168182 ",
          "session=168189 ",
          "session=168196 ",
          "session=168203 ",
          "session=168210 ",
          "session=168217 ",
          "session=168224 ",
          "session=168231 ",
          "session=168238 ",
          "session=168245 ",
          "session=168252 ",
          "session=168259 ",
          "session=168266 ",
          "session=168273 ",
          "session=168280 ",
          "session=168287 ",
          "session=168294 ",
          "session=168301 ",
          "session=168308 ",
          "session=168315 ",
          "session=168322 ",
          "session=168329 ",
          "session=168336 ",
          "session=168343 ",
          "session=168350 ",
          "session=168357 ",
          "session=168364 ",
          "session=168371 ",
          "session=168378 ",
          "session=168385 ",
          "session=168392 ",
          "session=168399 ",
          "session=168406 ",
          "session=168413 ",
          "session=168420 ",
          "session=168427 ",
          "session=168434 ",
          "session=168441 "
        ],
        "reservedFirstRun": false
      },
      "ids256": {
        "count": 256,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.10118477521881031,
          0.11361699544275553
        ],
        "cpu": [
          0.09493655479828476,
          0.10643115143670925
        ],
        "rss": [
          0.09586146044720822,
          0.12217039658963194
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 ",
          "session=168119 ",
          "session=168126 ",
          "session=168133 ",
          "session=168140 ",
          "session=168147 ",
          "session=168154 ",
          "session=168161 ",
          "session=168168 ",
          "session=168175 ",
          "session=168182 ",
          "session=168189 ",
          "session=168196 ",
          "session=168203 ",
          "session=168210 ",
          "session=168217 ",
          "session=168224 ",
          "session=168231 ",
          "session=168238 ",
          "session=168245 ",
          "session=168252 ",
          "session=168259 ",
          "session=168266 ",
          "session=168273 ",
          "session=168280 ",
          "session=168287 ",
          "session=168294 ",
          "session=168301 ",
          "session=168308 ",
          "session=168315 ",
          "session=168322 ",
          "session=168329 ",
          "session=168336 ",
          "session=168343 ",
          "session=168350 ",
          "session=168357 ",
          "session=168364 ",
          "session=168371 ",
          "session=168378 ",
          "session=168385 ",
          "session=168392 ",
          "session=168399 ",
          "session=168406 ",
          "session=168413 ",
          "session=168420 ",
          "session=168427 ",
          "session=168434 ",
          "session=168441 ",
          "session=168448 ",
          "session=168455 ",
          "session=168462 ",
          "session=168469 ",
          "session=168476 ",
          "session=168483 ",
          "session=168490 ",
          "session=168497 ",
          "session=168504 ",
          "session=168511 ",
          "session=168518 ",
          "session=168525 ",
          "session=168532 ",
          "session=168539 ",
          "session=168546 ",
          "session=168553 ",
          "session=168560 ",
          "session=168567 ",
          "session=168574 ",
          "session=168581 ",
          "session=168588 ",
          "session=168595 ",
          "session=168602 ",
          "session=168609 ",
          "session=168616 ",
          "session=168623 ",
          "session=168630 ",
          "session=168637 ",
          "session=168644 ",
          "session=168651 ",
          "session=168658 ",
          "session=168665 ",
          "session=168672 ",
          "session=168679 ",
          "session=168686 ",
          "session=168693 ",
          "session=168700 ",
          "session=168707 ",
          "session=168714 ",
          "session=168721 ",
          "session=168728 ",
          "session=168735 ",
          "session=168742 ",
          "session=168749 ",
          "session=168756 ",
          "session=168763 ",
          "session=168770 ",
          "session=168777 ",
          "session=168784 ",
          "session=168791 ",
          "session=168798 ",
          "session=168805 ",
          "session=168812 ",
          "session=168819 ",
          "session=168826 ",
          "session=168833 ",
          "session=168840 ",
          "session=168847 ",
          "session=168854 ",
          "session=168861 ",
          "session=168868 ",
          "session=168875 ",
          "session=168882 ",
          "session=168889 ",
          "session=168896 ",
          "session=168903 ",
          "session=168910 ",
          "session=168917 ",
          "session=168924 ",
          "session=168931 ",
          "session=168938 ",
          "session=168945 ",
          "session=168952 ",
          "session=168959 ",
          "session=168966 ",
          "session=168973 ",
          "session=168980 ",
          "session=168987 ",
          "session=168994 ",
          "session=169001 ",
          "session=169008 ",
          "session=169015 ",
          "session=169022 ",
          "session=169029 ",
          "session=169036 ",
          "session=169043 ",
          "session=169050 ",
          "session=169057 ",
          "session=169064 ",
          "session=169071 ",
          "session=169078 ",
          "session=169085 ",
          "session=169092 ",
          "session=169099 ",
          "session=169106 ",
          "session=169113 ",
          "session=169120 ",
          "session=169127 ",
          "session=169134 ",
          "session=169141 ",
          "session=169148 ",
          "session=169155 ",
          "session=169162 ",
          "session=169169 ",
          "session=169176 ",
          "session=169183 ",
          "session=169190 ",
          "session=169197 ",
          "session=169204 ",
          "session=169211 ",
          "session=169218 ",
          "session=169225 ",
          "session=169232 ",
          "session=169239 ",
          "session=169246 ",
          "session=169253 ",
          "session=169260 ",
          "session=169267 ",
          "session=169274 ",
          "session=169281 ",
          "session=169288 ",
          "session=169295 ",
          "session=169302 ",
          "session=169309 ",
          "session=169316 ",
          "session=169323 ",
          "session=169330 ",
          "session=169337 ",
          "session=169344 ",
          "session=169351 ",
          "session=169358 ",
          "session=169365 ",
          "session=169372 ",
          "session=169379 ",
          "session=169386 ",
          "session=169393 ",
          "session=169400 ",
          "session=169407 ",
          "session=169414 ",
          "session=169421 ",
          "session=169428 ",
          "session=169435 ",
          "session=169442 ",
          "session=169449 ",
          "session=169456 ",
          "session=169463 ",
          "session=169470 ",
          "session=169477 ",
          "session=169484 ",
          "session=169491 ",
          "session=169498 ",
          "session=169505 ",
          "session=169512 ",
          "session=169519 ",
          "session=169526 ",
          "session=169533 ",
          "session=169540 ",
          "session=169547 ",
          "session=169554 ",
          "session=169561 ",
          "session=169568 ",
          "session=169575 ",
          "session=169582 ",
          "session=169589 ",
          "session=169596 ",
          "session=169603 ",
          "session=169610 ",
          "session=169617 ",
          "session=169624 ",
          "session=169631 ",
          "session=169638 ",
          "session=169645 ",
          "session=169652 ",
          "session=169659 ",
          "session=169666 ",
          "session=169673 ",
          "session=169680 ",
          "session=169687 ",
          "session=169694 ",
          "session=169701 ",
          "session=169708 ",
          "session=169715 ",
          "session=169722 ",
          "session=169729 ",
          "session=169736 ",
          "session=169743 ",
          "session=169750 ",
          "session=169757 ",
          "session=169764 ",
          "session=169771 ",
          "session=169778 ",
          "session=169785 "
        ],
        "reservedFirstRun": false
      },
      "syntax": {
        "count": 938,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6771211587237135,
          0.7296936835136142
        ],
        "cpu": [
          0.6630583569552984,
          0.7085526852749492
        ],
        "rss": [
          0.11719073087598329,
          0.14861539539908564
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          "return",
          "yield",
          "while",
          "import",
          "break",
          "print",
          "switch",
          "continue",
          "loop",
          "struct",
          "interface",
          "class",
          "static",
          "public",
          "await",
          "match",
          "async",
          "enum",
          "assert",
          "const",
          "type",
          "false",
          "true",
          "impl"
        ],
        "reservedFirstRun": false
      },
      "layout": {
        "count": 1172,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5819885188540833,
          0.6534235193982656
        ],
        "cpu": [
          0.5694818414003934,
          0.6274725359220278
        ],
        "rss": [
          0.12225732050989854,
          0.15395071995967194
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          "Window",
          "Document",
          "Editor",
          "Cluster",
          "Syntax",
          "Selection",
          "Layout",
          "Grapheme",
          "Path",
          "Cursor",
          "Measure",
          "Shape",
          "Padding",
          "Offset",
          "Size",
          "Width",
          "Height",
          "Caret",
          "Index",
          "Unicode",
          "Boundary",
          "Anchor",
          "Whitespace",
          "Extent",
          "Header",
          "Footer",
          "Rendering",
          "Glyph",
          "Font",
          "Script",
          "Position",
          "Frame",
          "Region",
          "Column",
          "Scroll",
          "Text",
          "Run",
          "Baseline",
          "Horizontal",
          "Vertical",
          "Align",
          "Wrap",
          "Viewport",
          "Canvas",
          "Highlight",
          "Paint",
          "Buffer",
          "Range"
        ],
        "reservedFirstRun": false
      },
      "extensions": {
        "count": 99,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6927502444201519,
          0.8795837956506426
        ],
        "cpu": [
          0.6769588625894191,
          0.7207162635038223
        ],
        "rss": [
          0.11991403212840374,
          0.1498377350991172
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          ".py",
          ".rs",
          ".ts",
          ".tsx",
          ".js",
          ".html",
          ".css",
          ".md",
          ".cpp",
          ".hpp",
          ".toml",
          ".json",
          ".png",
          ".wasm",
          ".kn",
          ".lean",
          ".csv",
          ".txt",
          ".zip",
          ".svg",
          ".xml",
          ".cjs",
          ".yml",
          ".mjs",
          ".rb",
          ".jpg",
          ".avif",
          ".jpeg",
          ".zst",
          ".gz",
          ".bin",
          ".pdf"
        ],
        "reservedFirstRun": false
      },
      "scripts": {
        "count": 1205,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.38487916719560616,
          0.4806558133130999
        ],
        "cpu": [
          0.37728737373718535,
          0.39834467826493825
        ],
        "rss": [
          0.11335029311394484,
          0.14062137964142213
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": [
          "\u1e9e",
          "\u0160",
          "Stra\u00dfe",
          "Wien",
          "Paris",
          "\u0391\u0398\u0397\u039d\u0391",
          "\u039c\u039c",
          "\u039a\u0391\u03a4\u0391\u0393\u03a1\u0391\u03a6\u0389",
          "\u00b5m",
          "Size",
          "\u6771\u4eac",
          "\u5927\u962a",
          "\u5317\u6d77\u9053",
          "\u041c\u043e\u0441\u043a\u0432\u0430",
          "\u041f\u0420\u0418\u0412\u0415\u0422",
          "\u0421\u0415\u0420\u0412\u0418\u0421",
          "\u0394\u0395\u0394\u039f\u039c\u0388\u039d\u03a9\u039d",
          "V\u00e9rification",
          "\u212aelvin",
          "\ud801\udc28eseret",
          "Qu\u00e9bec",
          "S\u00e3o",
          "Z\u00fcrich",
          "M\u00fcnchen"
        ],
        "reservedFirstRun": false
      },
      "tasks": {
        "count": 128,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.15917082951748313,
          0.17451556921547248
        ],
        "cpu": [
          0.1473091343597896,
          0.15975917634407644
        ],
        "rss": [
          0.11282088887898514,
          0.14039621956841955
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": [
          "task=27000",
          "task=27015",
          "task=27030",
          "task=27045",
          "task=27060",
          "task=27075",
          "task=27090",
          "task=27105",
          "task=27120",
          "task=27135",
          "task=27150",
          "task=27165",
          "task=27180",
          "task=27195",
          "task=27210",
          "task=27225",
          "task=27240",
          "task=27255",
          "task=27270",
          "task=27285",
          "task=27300",
          "task=27315",
          "task=27330",
          "task=27345",
          "task=27360",
          "task=27375",
          "task=27390",
          "task=27405",
          "task=27420",
          "task=27435",
          "task=27450",
          "task=27465",
          "task=27480",
          "task=27495",
          "task=27510",
          "task=27525",
          "task=27540",
          "task=27555",
          "task=27570",
          "task=27585",
          "task=27600",
          "task=27615",
          "task=27630",
          "task=27645",
          "task=27660",
          "task=27675",
          "task=27690",
          "task=27705",
          "task=27720",
          "task=27735",
          "task=27750",
          "task=27765",
          "task=27780",
          "task=27795",
          "task=27810",
          "task=27825",
          "task=27840",
          "task=27855",
          "task=27870",
          "task=27885",
          "task=27900",
          "task=27915",
          "task=27930",
          "task=27945",
          "task=27960",
          "task=27975",
          "task=27990",
          "task=28005",
          "task=28020",
          "task=28035",
          "task=28050",
          "task=28065",
          "task=28080",
          "task=28095",
          "task=28110",
          "task=28125",
          "task=28140",
          "task=28155",
          "task=28170",
          "task=28185",
          "task=28200",
          "task=28215",
          "task=28230",
          "task=28245",
          "task=28260",
          "task=28275",
          "task=28290",
          "task=28305",
          "task=28320",
          "task=28335",
          "task=28350",
          "task=28365",
          "task=28380",
          "task=28395",
          "task=28410",
          "task=28425",
          "task=28440",
          "task=28455",
          "task=28470",
          "task=28485",
          "task=28500",
          "task=28515",
          "task=28530",
          "task=28545",
          "task=28560",
          "task=28575",
          "task=28590",
          "task=28605",
          "task=28620",
          "task=28635",
          "task=28650",
          "task=28665",
          "task=28680",
          "task=28695",
          "task=28710",
          "task=28725",
          "task=28740",
          "task=28755",
          "task=28770",
          "task=28785",
          "task=28800",
          "task=28815",
          "task=28830",
          "task=28845",
          "task=28860",
          "task=28875",
          "task=28890",
          "task=28905"
        ],
        "reservedFirstRun": false
      },
      "actions": {
        "count": 5631,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8267023446703203,
          0.9067885470984879
        ],
        "cpu": [
          0.8458987338986533,
          0.9026047068103811
        ],
        "rss": [
          0.11707790774360939,
          0.14558182242508094
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "append",
          "assign",
          "attach",
          "bind",
          "break",
          "build",
          "cancel",
          "check",
          "choose",
          "clean",
          "clear",
          "close",
          "collect",
          "combine",
          "compare",
          "compute",
          "confirm",
          "convert",
          "copy",
          "count",
          "create",
          "decode",
          "delete",
          "derive",
          "dispatch",
          "draw",
          "edit",
          "emit",
          "encode",
          "erase",
          "evaluate",
          "exit",
          "expand",
          "export",
          "fetch",
          "filter",
          "find",
          "flush",
          "format",
          "generate",
          "import",
          "include",
          "insert",
          "inspect",
          "install",
          "invoke",
          "join",
          "label",
          "limit",
          "list",
          "load",
          "locate",
          "make",
          "match",
          "merge",
          "normalize",
          "open",
          "parse",
          "print",
          "process",
          "read",
          "remove",
          "render",
          "return"
        ],
        "reservedFirstRun": true
      },
      "geometry": {
        "count": 4701,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4323477137008297,
          0.5004246424566939
        ],
        "cpu": [
          0.4335114948127623,
          0.497888189612292
        ],
        "rss": [
          0.10498708949432715,
          0.13115751691961747
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "alignment",
          "arc",
          "arrow",
          "baseline",
          "border",
          "bottom",
          "brush",
          "canvas",
          "center",
          "circle",
          "clip",
          "color",
          "column",
          "control",
          "coordinate",
          "corner",
          "curve",
          "depth",
          "diagram",
          "direction",
          "distance",
          "edge",
          "ellipse",
          "field",
          "fill",
          "font",
          "frame",
          "gradient",
          "grid",
          "height",
          "horizontal",
          "icon",
          "image",
          "label",
          "layer",
          "left",
          "length",
          "line",
          "margin",
          "mesh",
          "model",
          "move",
          "offset",
          "origin",
          "outline",
          "padding",
          "panel",
          "path",
          "pixel",
          "point",
          "polygon",
          "position",
          "radius",
          "rectangle",
          "region",
          "right",
          "rotate",
          "scale",
          "segment",
          "shape",
          "size",
          "solid",
          "spacing",
          "square",
          "start",
          "stroke",
          "style",
          "surface",
          "tangent",
          "text",
          "top",
          "translation",
          "triangle",
          "vector",
          "vertex",
          "vertical",
          "width"
        ],
        "reservedFirstRun": true
      },
      "options": {
        "count": 103,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.4951467380050426,
          0.6498902114318698
        ],
        "cpu": [
          0.4897350281872399,
          0.5599668432557872
        ],
        "rss": [
          0.10940817318152335,
          0.13623525496420094
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "--check",
          "--clean",
          "--count",
          "--data",
          "--debug",
          "--default",
          "--diff",
          "--directory",
          "--enable",
          "--error",
          "--export",
          "--file",
          "--filter",
          "--flags",
          "--force",
          "--format",
          "--full",
          "--help",
          "--host",
          "--index",
          "--input",
          "--install",
          "--io",
          "--json",
          "--label",
          "--lib",
          "--limit",
          "--list",
          "--local",
          "--log",
          "--map",
          "--mode",
          "--model",
          "--name",
          "--no-solver",
          "--opt",
          "--order",
          "--out",
          "--output",
          "--path",
          "--profile",
          "--quiet",
          "--raw",
          "--read",
          "--release",
          "--report",
          "--root",
          "--rounds",
          "--seed",
          "--size",
          "--sort",
          "--source",
          "--target",
          "--test",
          "--time",
          "--timeout",
          "--trace",
          "--type",
          "--update",
          "--verbose",
          "--version",
          "--wasm",
          "--width",
          "--workers",
          "--write"
        ],
        "reservedFirstRun": true
      },
      "python": {
        "count": 353,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3401456583779607,
          0.36878420243131327
        ],
        "cpu": [
          0.33277719825926955,
          0.36170647802008427
        ],
        "rss": [
          0.1037115338445539,
          0.1278111875194624
        ],
        "rows": 18937,
        "bytes": 812069,
        "patterns": [
          "argparse.ArgumentParser",
          "collections.Counter",
          "concurrent.futures",
          "contextlib.contextmanager",
          "csv.DictReader",
          "csv.DictWriter",
          "csv.reader",
          "csv.writer",
          "dataclasses.dataclass",
          "dataclasses.replace",
          "datetime.datetime",
          "enumerate(",
          "functools.partial",
          "hashlib.sha256",
          "io.BytesIO",
          "io.StringIO",
          "itertools.chain",
          "itertools.islice",
          "itertools.product",
          "json.dump",
          "json.dumps",
          "json.load",
          "json.loads",
          "logging.debug",
          "math.ceil",
          "math.floor",
          "math.isclose",
          "math.sqrt",
          "os.chmod",
          "os.environ",
          "os.getcwd",
          "os.listdir",
          "os.makedirs",
          "os.path",
          "os.replace",
          "os.remove",
          "os.stat",
          "os.walk",
          "pathlib.Path",
          "platform.machine",
          "random.Random",
          "random.choice",
          "re.compile",
          "re.findall",
          "re.match",
          "re.search",
          "re.sub",
          "shutil.copy",
          "shutil.rmtree",
          "shutil.which",
          "sorted(",
          "statistics.mean",
          "statistics.median",
          "statistics.stdev",
          "struct.pack",
          "struct.unpack",
          "subprocess.DEVNULL",
          "subprocess.PIPE",
          "subprocess.check_output",
          "subprocess.run",
          "sys.argv",
          "sys.exit",
          "sys.path",
          "sys.stderr",
          "sys.stdout",
          "tempfile.TemporaryDirectory",
          "time.monotonic",
          "time.perf_counter",
          "time.time",
          "typing.Callable",
          "typing.Optional",
          "unittest.TestCase"
        ],
        "reservedFirstRun": true
      },
      "inventory": {
        "count": 52,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5918264619326682,
          0.7448456949250063
        ],
        "cpu": [
          0.58060397846757,
          0.6396427817462554
        ],
        "rss": [
          0.0955119831885673,
          0.1206684698078797
        ],
        "rows": 10000,
        "bytes": 607132,
        "patterns": [
          "sku=000013 ",
          "sku=000186 ",
          "sku=000359 ",
          "sku=000532 ",
          "sku=000705 ",
          "sku=000878 ",
          "sku=001051 ",
          "sku=001224 ",
          "sku=001397 ",
          "sku=001570 ",
          "sku=001743 ",
          "sku=001916 ",
          "sku=002089 ",
          "sku=002262 ",
          "sku=002435 ",
          "sku=002608 ",
          "sku=002781 ",
          "sku=002954 ",
          "sku=003127 ",
          "sku=003300 ",
          "sku=003473 ",
          "sku=003646 ",
          "sku=003819 ",
          "sku=003992 ",
          "sku=004165 ",
          "sku=004338 ",
          "sku=004511 ",
          "sku=004684 ",
          "sku=004857 ",
          "sku=005030 ",
          "sku=005203 ",
          "sku=005376 ",
          "sku=005549 ",
          "sku=005722 ",
          "sku=005895 ",
          "sku=006068 ",
          "sku=006241 ",
          "sku=006414 ",
          "sku=006587 ",
          "sku=006760 ",
          "sku=006933 ",
          "sku=007106 ",
          "sku=007279 ",
          "sku=007452 ",
          "sku=007625 ",
          "sku=007798 ",
          "sku=007971 ",
          "sku=008144 ",
          "sku=008317 ",
          "sku=008490 ",
          "sku=008663 ",
          "sku=008836 ",
          "sku=009009 ",
          "sku=009182 ",
          "sku=009355 ",
          "sku=009528 ",
          "sku=009701 ",
          "sku=009874 ",
          "sku=010047 ",
          "sku=010220 ",
          "sku=010393 ",
          "sku=010566 ",
          "sku=010739 ",
          "sku=010912 ",
          "sku=011085 ",
          "sku=011258 ",
          "sku=011431 ",
          "sku=011604 ",
          "sku=011777 ",
          "sku=011950 ",
          "sku=012123 ",
          "sku=012296 ",
          "sku=012469 ",
          "sku=012642 ",
          "sku=012815 ",
          "sku=012988 ",
          "sku=013161 ",
          "sku=013334 ",
          "sku=013507 ",
          "sku=013680 ",
          "sku=013853 ",
          "sku=014026 ",
          "sku=014199 ",
          "sku=014372 ",
          "sku=014545 ",
          "sku=014718 ",
          "sku=014891 ",
          "sku=015064 ",
          "sku=015237 ",
          "sku=015410 ",
          "sku=015583 ",
          "sku=015756 ",
          "sku=015929 ",
          "sku=016102 ",
          "sku=016275 ",
          "sku=016448 ",
          "sku=016621 ",
          "sku=016794 ",
          "sku=016967 ",
          "sku=017140 ",
          "sku=017313 ",
          "sku=017486 ",
          "sku=017659 ",
          "sku=017832 ",
          "sku=018005 ",
          "sku=018178 ",
          "sku=018351 ",
          "sku=018524 ",
          "sku=018697 ",
          "sku=018870 ",
          "sku=019043 ",
          "sku=019216 ",
          "sku=019389 ",
          "sku=019562 ",
          "sku=019735 ",
          "sku=019908 ",
          "sku=020081 ",
          "sku=020254 ",
          "sku=020427 ",
          "sku=020600 ",
          "sku=020773 ",
          "sku=020946 ",
          "sku=021119 ",
          "sku=021292 ",
          "sku=021465 ",
          "sku=021638 ",
          "sku=021811 ",
          "sku=021984 ",
          "sku=022157 ",
          "sku=022330 ",
          "sku=022503 ",
          "sku=022676 ",
          "sku=022849 ",
          "sku=023022 ",
          "sku=023195 ",
          "sku=023368 ",
          "sku=023541 ",
          "sku=023714 ",
          "sku=023887 ",
          "sku=024060 ",
          "sku=024233 ",
          "sku=024406 ",
          "sku=024579 ",
          "sku=024752 ",
          "sku=024925 ",
          "sku=025098 ",
          "sku=025271 ",
          "sku=025444 ",
          "sku=025617 ",
          "sku=025790 ",
          "sku=025963 ",
          "sku=026136 ",
          "sku=026309 ",
          "sku=026482 ",
          "sku=026655 ",
          "sku=026828 ",
          "sku=027001 ",
          "sku=027174 ",
          "sku=027347 ",
          "sku=027520 ",
          "sku=027693 ",
          "sku=027866 ",
          "sku=028039 ",
          "sku=028212 ",
          "sku=028385 ",
          "sku=028558 ",
          "sku=028731 ",
          "sku=028904 ",
          "sku=029077 ",
          "sku=029250 ",
          "sku=029423 ",
          "sku=029596 ",
          "sku=029769 ",
          "sku=029942 ",
          "sku=030115 ",
          "sku=030288 ",
          "sku=030461 ",
          "sku=030634 ",
          "sku=030807 ",
          "sku=030980 ",
          "sku=031153 ",
          "sku=031326 ",
          "sku=031499 ",
          "sku=031672 ",
          "sku=031845 ",
          "sku=032018 ",
          "sku=032191 ",
          "sku=032364 ",
          "sku=032537 ",
          "sku=032710 ",
          "sku=032883 ",
          "sku=033056 ",
          "sku=033229 ",
          "sku=033402 ",
          "sku=033575 ",
          "sku=033748 ",
          "sku=033921 ",
          "sku=034094 ",
          "sku=034267 ",
          "sku=034440 ",
          "sku=034613 ",
          "sku=034786 ",
          "sku=034959 ",
          "sku=035132 ",
          "sku=035305 ",
          "sku=035478 ",
          "sku=035651 ",
          "sku=035824 ",
          "sku=035997 ",
          "sku=036170 ",
          "sku=036343 ",
          "sku=036516 ",
          "sku=036689 ",
          "sku=036862 ",
          "sku=037035 ",
          "sku=037208 ",
          "sku=037381 ",
          "sku=037554 ",
          "sku=037727 ",
          "sku=037900 ",
          "sku=038073 ",
          "sku=038246 ",
          "sku=038419 ",
          "sku=038592 ",
          "sku=038765 ",
          "sku=038938 ",
          "sku=039111 ",
          "sku=039284 ",
          "sku=039457 ",
          "sku=039630 ",
          "sku=039803 ",
          "sku=039976 ",
          "sku=040149 ",
          "sku=040322 ",
          "sku=040495 ",
          "sku=040668 ",
          "sku=040841 ",
          "sku=041014 ",
          "sku=041187 ",
          "sku=041360 ",
          "sku=041533 ",
          "sku=041706 ",
          "sku=041879 ",
          "sku=042052 ",
          "sku=042225 ",
          "sku=042398 ",
          "sku=042571 ",
          "sku=042744 ",
          "sku=042917 ",
          "sku=043090 ",
          "sku=043263 ",
          "sku=043436 ",
          "sku=043609 ",
          "sku=043782 ",
          "sku=043955 ",
          "sku=044128 "
        ],
        "reservedFirstRun": true
      },
      "depots": {
        "count": 353,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.22212412011613103,
          0.2604528584326875
        ],
        "cpu": [
          0.22344897016926302,
          0.25752497656457446
        ],
        "rss": [
          0.1182532776227068,
          0.1466681988101177
        ],
        "rows": 10000,
        "bytes": 607132,
        "patterns": [
          "\u0141\u00d3D\u0179/000 ",
          "\u0141\u00d3D\u0179/001 ",
          "\u0141\u00d3D\u0179/002 ",
          "\u0141\u00d3D\u0179/003 ",
          "\u0141\u00d3D\u0179/004 ",
          "\u0141\u00d3D\u0179/005 ",
          "\u0141\u00d3D\u0179/006 ",
          "\u0141\u00d3D\u0179/007 ",
          "\u0141\u00d3D\u0179/008 ",
          "\u0141\u00d3D\u0179/009 ",
          "\u0141\u00d3D\u0179/010 ",
          "\u0141\u00d3D\u0179/011 ",
          "BERLIN/000 ",
          "BERLIN/001 ",
          "BERLIN/002 ",
          "BERLIN/003 ",
          "BERLIN/004 ",
          "BERLIN/005 ",
          "BERLIN/006 ",
          "BERLIN/007 ",
          "BERLIN/008 ",
          "BERLIN/009 ",
          "BERLIN/010 ",
          "BERLIN/011 ",
          "\u0391\u0398\u0389\u039d\u0391/000 ",
          "\u0391\u0398\u0389\u039d\u0391/001 ",
          "\u0391\u0398\u0389\u039d\u0391/002 ",
          "\u0391\u0398\u0389\u039d\u0391/003 ",
          "\u0391\u0398\u0389\u039d\u0391/004 ",
          "\u0391\u0398\u0389\u039d\u0391/005 ",
          "\u0391\u0398\u0389\u039d\u0391/006 ",
          "\u0391\u0398\u0389\u039d\u0391/007 ",
          "\u0391\u0398\u0389\u039d\u0391/008 ",
          "\u0391\u0398\u0389\u039d\u0391/009 ",
          "\u0391\u0398\u0389\u039d\u0391/010 ",
          "\u0391\u0398\u0389\u039d\u0391/011 ",
          "\u6771\u4eac/000 ",
          "\u6771\u4eac/001 ",
          "\u6771\u4eac/002 ",
          "\u6771\u4eac/003 ",
          "\u6771\u4eac/004 ",
          "\u6771\u4eac/005 ",
          "\u6771\u4eac/006 ",
          "\u6771\u4eac/007 ",
          "\u6771\u4eac/008 ",
          "\u6771\u4eac/009 ",
          "\u6771\u4eac/010 ",
          "\u6771\u4eac/011 ",
          "\u0130ZM\u0130R/000 ",
          "\u0130ZM\u0130R/001 ",
          "\u0130ZM\u0130R/002 ",
          "\u0130ZM\u0130R/003 ",
          "\u0130ZM\u0130R/004 ",
          "\u0130ZM\u0130R/005 ",
          "\u0130ZM\u0130R/006 ",
          "\u0130ZM\u0130R/007 ",
          "\u0130ZM\u0130R/008 ",
          "\u0130ZM\u0130R/009 ",
          "\u0130ZM\u0130R/010 ",
          "\u0130ZM\u0130R/011 ",
          "Z\u00dcRICH/000 ",
          "Z\u00dcRICH/001 ",
          "Z\u00dcRICH/002 ",
          "Z\u00dcRICH/003 ",
          "Z\u00dcRICH/004 ",
          "Z\u00dcRICH/005 ",
          "Z\u00dcRICH/006 ",
          "Z\u00dcRICH/007 ",
          "Z\u00dcRICH/008 ",
          "Z\u00dcRICH/009 ",
          "Z\u00dcRICH/010 ",
          "Z\u00dcRICH/011 ",
          "KYIV/000 ",
          "KYIV/001 ",
          "KYIV/002 ",
          "KYIV/003 ",
          "KYIV/004 ",
          "KYIV/005 ",
          "KYIV/006 ",
          "KYIV/007 ",
          "KYIV/008 ",
          "KYIV/009 ",
          "KYIV/010 ",
          "KYIV/011 ",
          "QU\u00c9BEC/000 ",
          "QU\u00c9BEC/001 ",
          "QU\u00c9BEC/002 ",
          "QU\u00c9BEC/003 ",
          "QU\u00c9BEC/004 ",
          "QU\u00c9BEC/005 ",
          "QU\u00c9BEC/006 ",
          "QU\u00c9BEC/007 ",
          "QU\u00c9BEC/008 ",
          "QU\u00c9BEC/009 ",
          "QU\u00c9BEC/010 ",
          "QU\u00c9BEC/011 "
        ],
        "reservedFirstRun": true
      }
    }
  },
  "bloodWide": {
    "scores": {
      "flags16": {
        "SlopLang": {
          "wall": 0.5403795,
          "cpu": 0.475,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.0351815,
          "cpu": 0.9424999999999999,
          "rss": 4708.0
        },
        "ripgrep": {
          "wall": 2.9235005000000003,
          "cpu": 2.8064999999999998,
          "rss": 5926.0
        },
        "Previous": {
          "wall": 0.5445555,
          "cpu": 0.47,
          "rss": 758.0
        }
      },
      "flags17": {
        "SlopLang": {
          "wall": 0.5650035,
          "cpu": 0.4935,
          "rss": 554.0
        },
        "Blood": {
          "wall": 1.0446995000000001,
          "cpu": 0.955,
          "rss": 4678.0
        },
        "ripgrep": {
          "wall": 3.1011195000000003,
          "cpu": 2.9415,
          "rss": 5968.0
        },
        "Previous": {
          "wall": 19.324908999999998,
          "cpu": 19.072000000000003,
          "rss": 656.0
        }
      },
      "flags32": {
        "SlopLang": {
          "wall": 0.7030925,
          "cpu": 0.6255,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.1443135,
          "cpu": 1.0405,
          "rss": 4684.0
        },
        "ripgrep": {
          "wall": 3.8957315,
          "cpu": 3.7735000000000003,
          "rss": 5922.0
        },
        "Previous": {
          "wall": 35.6909275,
          "cpu": 35.412499999999994,
          "rss": 656.0
        }
      },
      "flags64": {
        "SlopLang": {
          "wall": 1.059809,
          "cpu": 0.9835,
          "rss": 656.0
        },
        "Blood": {
          "wall": 1.2230755,
          "cpu": 1.116,
          "rss": 4706.0
        },
        "ripgrep": {
          "wall": 4.7547355,
          "cpu": 4.6370000000000005,
          "rss": 6174.0
        },
        "Previous": {
          "wall": 70.36693,
          "cpu": 70.0075,
          "rss": 758.0
        }
      },
      "words16": {
        "SlopLang": {
          "wall": 0.743554,
          "cpu": 0.653,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.107759,
          "cpu": 1.0194999999999999,
          "rss": 4844.0
        },
        "ripgrep": {
          "wall": 4.365686,
          "cpu": 4.214,
          "rss": 5906.0
        },
        "Previous": {
          "wall": 0.7310055,
          "cpu": 0.646,
          "rss": 756.0
        }
      },
      "words17": {
        "SlopLang": {
          "wall": 0.666928,
          "cpu": 0.5965,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.1484535,
          "cpu": 1.0495,
          "rss": 4712.0
        },
        "ripgrep": {
          "wall": 4.505541,
          "cpu": 4.375500000000001,
          "rss": 5904.0
        },
        "Previous": {
          "wall": 19.0686785,
          "cpu": 18.805,
          "rss": 556.0
        }
      },
      "words32": {
        "SlopLang": {
          "wall": 0.978456,
          "cpu": 0.896,
          "rss": 656.0
        },
        "Blood": {
          "wall": 1.3185225,
          "cpu": 1.2240000000000002,
          "rss": 4748.0
        },
        "ripgrep": {
          "wall": 8.659789,
          "cpu": 8.458,
          "rss": 5882.0
        },
        "Previous": {
          "wall": 32.9699135,
          "cpu": 32.698,
          "rss": 556.0
        }
      },
      "words64": {
        "SlopLang": {
          "wall": 1.502742,
          "cpu": 1.4215,
          "rss": 658.0
        },
        "Blood": {
          "wall": 1.6920145,
          "cpu": 1.5335,
          "rss": 4940.0
        },
        "ripgrep": {
          "wall": 13.98977,
          "cpu": 13.7455,
          "rss": 6132.0
        },
        "Previous": {
          "wall": 57.1568905,
          "cpu": 56.84,
          "rss": 554.0
        }
      },
      "ids17": {
        "SlopLang": {
          "wall": 0.5465035,
          "cpu": 0.4745,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.5884485000000002,
          "cpu": 1.4900000000000002,
          "rss": 4794.0
        },
        "ripgrep": {
          "wall": 2.5100515,
          "cpu": 2.3899999999999997,
          "rss": 5942.0
        },
        "Previous": {
          "wall": 16.362356,
          "cpu": 16.084,
          "rss": 764.0
        }
      },
      "ids64": {
        "SlopLang": {
          "wall": 0.9070075,
          "cpu": 0.831,
          "rss": 554.0
        },
        "Blood": {
          "wall": 3.206593,
          "cpu": 3.0895,
          "rss": 4784.0
        },
        "ripgrep": {
          "wall": 3.7765785000000003,
          "cpu": 3.641,
          "rss": 6174.0
        },
        "Previous": {
          "wall": 58.729643499999995,
          "cpu": 58.4385,
          "rss": 556.0
        }
      },
      "ids256": {
        "SlopLang": {
          "wall": 2.341076,
          "cpu": 2.252,
          "rss": 554.0
        },
        "Blood": {
          "wall": 10.0594395,
          "cpu": 9.885,
          "rss": 5794.0
        },
        "ripgrep": {
          "wall": 8.5186535,
          "cpu": 8.3435,
          "rss": 6870.0
        },
        "Previous": {
          "wall": 222.0473145,
          "cpu": 221.3105,
          "rss": 758.0
        }
      },
      "syntax": {
        "SlopLang": {
          "wall": 0.885713,
          "cpu": 0.8025,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.2715375,
          "cpu": 1.168,
          "rss": 4762.0
        },
        "ripgrep": {
          "wall": 5.430357,
          "cpu": 5.2865,
          "rss": 5916.0
        },
        "Previous": {
          "wall": 23.488806500000003,
          "cpu": 23.2155,
          "rss": 656.0
        }
      },
      "layout": {
        "SlopLang": {
          "wall": 1.137547,
          "cpu": 1.047,
          "rss": 548.0
        },
        "Blood": {
          "wall": 1.5242740000000001,
          "cpu": 1.4325,
          "rss": 4728.0
        },
        "ripgrep": {
          "wall": 12.2911805,
          "cpu": 12.0655,
          "rss": 6148.0
        },
        "Previous": {
          "wall": 45.105385999999996,
          "cpu": 44.8305,
          "rss": 656.0
        }
      },
      "extensions": {
        "SlopLang": {
          "wall": 0.7926485,
          "cpu": 0.7155,
          "rss": 550.0
        },
        "Blood": {
          "wall": 1.0833825,
          "cpu": 0.992,
          "rss": 4690.0
        },
        "ripgrep": {
          "wall": 2.6950635,
          "cpu": 2.6025,
          "rss": 5918.0
        },
        "Previous": {
          "wall": 33.9390055,
          "cpu": 33.6355,
          "rss": 554.0
        }
      },
      "scripts": {
        "SlopLang": {
          "wall": 0.936829,
          "cpu": 0.87,
          "rss": 554.0
        },
        "Blood": {
          "wall": 2.4402245000000002,
          "cpu": 2.252,
          "rss": 4934.0
        },
        "ripgrep": {
          "wall": 4.977378,
          "cpu": 4.8385,
          "rss": 6040.0
        },
        "Previous": {
          "wall": 15.094723,
          "cpu": 14.8885,
          "rss": 760.0
        }
      },
      "tasks": {
        "SlopLang": {
          "wall": 1.4532625000000001,
          "cpu": 1.3665,
          "rss": 554.0
        },
        "Blood": {
          "wall": 5.662119000000001,
          "cpu": 5.518,
          "rss": 4960.0
        },
        "ripgrep": {
          "wall": 4.257804,
          "cpu": 4.1185,
          "rss": 6170.0
        },
        "Previous": {
          "wall": 119.579496,
          "cpu": 119.1305,
          "rss": 764.0
        }
      }
    },
    "detail": {
      "flags16": {
        "count": 4,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.5007246006001519,
          0.7816426209924624
        ],
        "cpu": [
          0.48581119922860594,
          0.5312211423243082
        ],
        "rss": [
          0.12349299715578606,
          0.15557223696877362
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches"
        ],
        "reserved": false
      },
      "flags17": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5115231915853569,
          0.5623265681055959
        ],
        "cpu": [
          0.5004949002484099,
          0.5346820707608734
        ],
        "rss": [
          0.11839575307351143,
          0.148404194962306
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns"
        ],
        "reserved": false
      },
      "flags32": {
        "count": 4,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5063466703889792,
          0.6496918505364594
        ],
        "cpu": [
          0.5897036116554839,
          0.6282872997751512
        ],
        "rss": [
          0.1204404535513476,
          0.15139303192566034
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns",
          "--line-buffered",
          "--heading",
          "--stats",
          "--trim",
          "--crlf",
          "--text",
          "--encoding",
          "--glob",
          "--type",
          "--threads",
          "--type-add",
          "--color",
          "--type-clear",
          "--null",
          "--mmap"
        ],
        "reserved": false
      },
      "flags64": {
        "count": 24,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8477787687090812,
          0.9300674876404891
        ],
        "cpu": [
          0.8586136380784095,
          0.9221851785867456
        ],
        "rss": [
          0.12048169729603515,
          0.15098020302247314
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "--hidden",
          "--version",
          "--follow",
          "--quiet",
          "--json",
          "--count",
          "--zip",
          "--file",
          "--replace",
          "--pre",
          "--context",
          "--word-regexp",
          "--fixed-strings",
          "--invert-match",
          "--files",
          "--files-with-matches",
          "--max-columns",
          "--line-buffered",
          "--heading",
          "--stats",
          "--trim",
          "--crlf",
          "--text",
          "--encoding",
          "--glob",
          "--type",
          "--threads",
          "--type-add",
          "--color",
          "--type-clear",
          "--null",
          "--mmap",
          "--binary",
          "--multiline",
          "--with-filename",
          "--passthru",
          "--no-config",
          "--only-matching",
          "--help",
          "--flags",
          "--line-number",
          "--no-solver",
          "--check",
          "--out",
          "--wasm",
          "--opt",
          "--workers",
          "--io",
          "--target",
          "--linux",
          "--aarch64",
          "--build",
          "--input",
          "--path",
          "--system",
          "--model",
          "--output",
          "--slice",
          "--source",
          "--name",
          "--path-prefix",
          "--shell",
          "--prefix",
          "--time"
        ],
        "reserved": false
      },
      "words16": {
        "count": 236,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6433150896244038,
          0.8878806033332466
        ],
        "cpu": [
          0.6368815397416786,
          0.6787668264864788
        ],
        "rss": [
          0.11905497779668922,
          0.15134925083615847
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request"
        ],
        "reserved": false
      },
      "words17": {
        "count": 241,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.48600564833391674,
          0.6184005993552187
        ],
        "cpu": [
          0.5462086759368142,
          0.5809331058752962
        ],
        "rss": [
          0.11920643525790399,
          0.14861607407584587
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle"
        ],
        "reserved": false
      },
      "words32": {
        "count": 643,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6181586459147593,
          0.769198156688366
        ],
        "cpu": [
          0.7134933473682836,
          0.7553404906864863
        ],
        "rss": [
          0.11932466296894,
          0.15215819624356386
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle",
          "Source",
          "Target",
          "Marker",
          "Argument",
          "Missing",
          "Closed",
          "Queue",
          "Offline",
          "Disk",
          "Waiting",
          "Session",
          "Login",
          "Read",
          "Write",
          "File"
        ],
        "reserved": false
      },
      "words64": {
        "count": 977,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8599323036190565,
          1.1468351514791384
        ],
        "cpu": [
          0.9040396809177773,
          0.9462747545049184
        ],
        "rss": [
          0.11498115854225532,
          0.14424145060725105
        ],
        "rows": 5109,
        "bytes": 214988,
        "patterns": [
          "Report",
          "Error",
          "Warning",
          "Timeout",
          "Pending",
          "Resource",
          "Health",
          "Alert",
          "Action",
          "Failure",
          "Status",
          "Unsupported",
          "Unresolved",
          "Unexpected",
          "Invalid",
          "Request",
          "Handle",
          "Source",
          "Target",
          "Marker",
          "Argument",
          "Missing",
          "Closed",
          "Queue",
          "Offline",
          "Disk",
          "Waiting",
          "Session",
          "Login",
          "Read",
          "Write",
          "File",
          "Open",
          "Event",
          "Message",
          "Load",
          "Fetch",
          "Store",
          "Record",
          "Cache",
          "Trace",
          "Expired",
          "Compute",
          "Settings",
          "Config",
          "Size",
          "Current",
          "Count",
          "Format",
          "Operation",
          "Version",
          "Language",
          "Interval",
          "Client",
          "Network",
          "Server",
          "Host",
          "Ready",
          "Abort",
          "Debug",
          "Local",
          "Global",
          "Default",
          "Access"
        ],
        "reserved": false
      },
      "ids17": {
        "count": 17,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.32185276811107494,
          0.44587330060478764
        ],
        "cpu": [
          0.3009242184647945,
          0.32568758576940976
        ],
        "rss": [
          0.11315970537222234,
          0.13747107618139506
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 "
        ],
        "reserved": false
      },
      "ids64": {
        "count": 64,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2784597172335647,
          0.34826954038476887
        ],
        "cpu": [
          0.26438164434143735,
          0.27338638949876837
        ],
        "rss": [
          0.11599815132766117,
          0.1461463095867678
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 ",
          "session=168119 ",
          "session=168126 ",
          "session=168133 ",
          "session=168140 ",
          "session=168147 ",
          "session=168154 ",
          "session=168161 ",
          "session=168168 ",
          "session=168175 ",
          "session=168182 ",
          "session=168189 ",
          "session=168196 ",
          "session=168203 ",
          "session=168210 ",
          "session=168217 ",
          "session=168224 ",
          "session=168231 ",
          "session=168238 ",
          "session=168245 ",
          "session=168252 ",
          "session=168259 ",
          "session=168266 ",
          "session=168273 ",
          "session=168280 ",
          "session=168287 ",
          "session=168294 ",
          "session=168301 ",
          "session=168308 ",
          "session=168315 ",
          "session=168322 ",
          "session=168329 ",
          "session=168336 ",
          "session=168343 ",
          "session=168350 ",
          "session=168357 ",
          "session=168364 ",
          "session=168371 ",
          "session=168378 ",
          "session=168385 ",
          "session=168392 ",
          "session=168399 ",
          "session=168406 ",
          "session=168413 ",
          "session=168420 ",
          "session=168427 ",
          "session=168434 ",
          "session=168441 "
        ],
        "reserved": false
      },
      "ids256": {
        "count": 256,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.22918093699981537,
          0.2352981635957732
        ],
        "cpu": [
          0.22590800344022888,
          0.22922586972363768
        ],
        "rss": [
          0.09869518106351409,
          0.12347468098396484
        ],
        "rows": 2000,
        "bytes": 159306,
        "patterns": [
          "session=168000 ",
          "session=168007 ",
          "session=168014 ",
          "session=168021 ",
          "session=168028 ",
          "session=168035 ",
          "session=168042 ",
          "session=168049 ",
          "session=168056 ",
          "session=168063 ",
          "session=168070 ",
          "session=168077 ",
          "session=168084 ",
          "session=168091 ",
          "session=168098 ",
          "session=168105 ",
          "session=168112 ",
          "session=168119 ",
          "session=168126 ",
          "session=168133 ",
          "session=168140 ",
          "session=168147 ",
          "session=168154 ",
          "session=168161 ",
          "session=168168 ",
          "session=168175 ",
          "session=168182 ",
          "session=168189 ",
          "session=168196 ",
          "session=168203 ",
          "session=168210 ",
          "session=168217 ",
          "session=168224 ",
          "session=168231 ",
          "session=168238 ",
          "session=168245 ",
          "session=168252 ",
          "session=168259 ",
          "session=168266 ",
          "session=168273 ",
          "session=168280 ",
          "session=168287 ",
          "session=168294 ",
          "session=168301 ",
          "session=168308 ",
          "session=168315 ",
          "session=168322 ",
          "session=168329 ",
          "session=168336 ",
          "session=168343 ",
          "session=168350 ",
          "session=168357 ",
          "session=168364 ",
          "session=168371 ",
          "session=168378 ",
          "session=168385 ",
          "session=168392 ",
          "session=168399 ",
          "session=168406 ",
          "session=168413 ",
          "session=168420 ",
          "session=168427 ",
          "session=168434 ",
          "session=168441 ",
          "session=168448 ",
          "session=168455 ",
          "session=168462 ",
          "session=168469 ",
          "session=168476 ",
          "session=168483 ",
          "session=168490 ",
          "session=168497 ",
          "session=168504 ",
          "session=168511 ",
          "session=168518 ",
          "session=168525 ",
          "session=168532 ",
          "session=168539 ",
          "session=168546 ",
          "session=168553 ",
          "session=168560 ",
          "session=168567 ",
          "session=168574 ",
          "session=168581 ",
          "session=168588 ",
          "session=168595 ",
          "session=168602 ",
          "session=168609 ",
          "session=168616 ",
          "session=168623 ",
          "session=168630 ",
          "session=168637 ",
          "session=168644 ",
          "session=168651 ",
          "session=168658 ",
          "session=168665 ",
          "session=168672 ",
          "session=168679 ",
          "session=168686 ",
          "session=168693 ",
          "session=168700 ",
          "session=168707 ",
          "session=168714 ",
          "session=168721 ",
          "session=168728 ",
          "session=168735 ",
          "session=168742 ",
          "session=168749 ",
          "session=168756 ",
          "session=168763 ",
          "session=168770 ",
          "session=168777 ",
          "session=168784 ",
          "session=168791 ",
          "session=168798 ",
          "session=168805 ",
          "session=168812 ",
          "session=168819 ",
          "session=168826 ",
          "session=168833 ",
          "session=168840 ",
          "session=168847 ",
          "session=168854 ",
          "session=168861 ",
          "session=168868 ",
          "session=168875 ",
          "session=168882 ",
          "session=168889 ",
          "session=168896 ",
          "session=168903 ",
          "session=168910 ",
          "session=168917 ",
          "session=168924 ",
          "session=168931 ",
          "session=168938 ",
          "session=168945 ",
          "session=168952 ",
          "session=168959 ",
          "session=168966 ",
          "session=168973 ",
          "session=168980 ",
          "session=168987 ",
          "session=168994 ",
          "session=169001 ",
          "session=169008 ",
          "session=169015 ",
          "session=169022 ",
          "session=169029 ",
          "session=169036 ",
          "session=169043 ",
          "session=169050 ",
          "session=169057 ",
          "session=169064 ",
          "session=169071 ",
          "session=169078 ",
          "session=169085 ",
          "session=169092 ",
          "session=169099 ",
          "session=169106 ",
          "session=169113 ",
          "session=169120 ",
          "session=169127 ",
          "session=169134 ",
          "session=169141 ",
          "session=169148 ",
          "session=169155 ",
          "session=169162 ",
          "session=169169 ",
          "session=169176 ",
          "session=169183 ",
          "session=169190 ",
          "session=169197 ",
          "session=169204 ",
          "session=169211 ",
          "session=169218 ",
          "session=169225 ",
          "session=169232 ",
          "session=169239 ",
          "session=169246 ",
          "session=169253 ",
          "session=169260 ",
          "session=169267 ",
          "session=169274 ",
          "session=169281 ",
          "session=169288 ",
          "session=169295 ",
          "session=169302 ",
          "session=169309 ",
          "session=169316 ",
          "session=169323 ",
          "session=169330 ",
          "session=169337 ",
          "session=169344 ",
          "session=169351 ",
          "session=169358 ",
          "session=169365 ",
          "session=169372 ",
          "session=169379 ",
          "session=169386 ",
          "session=169393 ",
          "session=169400 ",
          "session=169407 ",
          "session=169414 ",
          "session=169421 ",
          "session=169428 ",
          "session=169435 ",
          "session=169442 ",
          "session=169449 ",
          "session=169456 ",
          "session=169463 ",
          "session=169470 ",
          "session=169477 ",
          "session=169484 ",
          "session=169491 ",
          "session=169498 ",
          "session=169505 ",
          "session=169512 ",
          "session=169519 ",
          "session=169526 ",
          "session=169533 ",
          "session=169540 ",
          "session=169547 ",
          "session=169554 ",
          "session=169561 ",
          "session=169568 ",
          "session=169575 ",
          "session=169582 ",
          "session=169589 ",
          "session=169596 ",
          "session=169603 ",
          "session=169610 ",
          "session=169617 ",
          "session=169624 ",
          "session=169631 ",
          "session=169638 ",
          "session=169645 ",
          "session=169652 ",
          "session=169659 ",
          "session=169666 ",
          "session=169673 ",
          "session=169680 ",
          "session=169687 ",
          "session=169694 ",
          "session=169701 ",
          "session=169708 ",
          "session=169715 ",
          "session=169722 ",
          "session=169729 ",
          "session=169736 ",
          "session=169743 ",
          "session=169750 ",
          "session=169757 ",
          "session=169764 ",
          "session=169771 ",
          "session=169778 ",
          "session=169785 "
        ],
        "reserved": false
      },
      "syntax": {
        "count": 938,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6744489346336742,
          0.717639589690026
        ],
        "cpu": [
          0.6662862802910257,
          0.6991790262757407
        ],
        "rss": [
          0.1218025758186769,
          0.1535086814212127
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          "return",
          "yield",
          "while",
          "import",
          "break",
          "print",
          "switch",
          "continue",
          "loop",
          "struct",
          "interface",
          "class",
          "static",
          "public",
          "await",
          "match",
          "async",
          "enum",
          "assert",
          "const",
          "type",
          "false",
          "true",
          "impl"
        ],
        "reserved": true
      },
      "layout": {
        "count": 1172,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7132075442457669,
          0.7705359785488444
        ],
        "cpu": [
          0.7203051667104784,
          0.7563439697596649
        ],
        "rss": [
          0.11476451063966604,
          0.14418031974433462
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          "Window",
          "Document",
          "Editor",
          "Cluster",
          "Syntax",
          "Selection",
          "Layout",
          "Grapheme",
          "Path",
          "Cursor",
          "Measure",
          "Shape",
          "Padding",
          "Offset",
          "Size",
          "Width",
          "Height",
          "Caret",
          "Index",
          "Unicode",
          "Boundary",
          "Anchor",
          "Whitespace",
          "Extent",
          "Header",
          "Footer",
          "Rendering",
          "Glyph",
          "Font",
          "Script",
          "Position",
          "Frame",
          "Region",
          "Column",
          "Scroll",
          "Text",
          "Run",
          "Baseline",
          "Horizontal",
          "Vertical",
          "Align",
          "Wrap",
          "Viewport",
          "Canvas",
          "Highlight",
          "Paint",
          "Buffer",
          "Range"
        ],
        "reserved": true
      },
      "extensions": {
        "count": 99,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6998908961046295,
          0.9082668438903228
        ],
        "cpu": [
          0.6918043461712428,
          0.745166419179829
        ],
        "rss": [
          0.11766950373873072,
          0.1498333311753885
        ],
        "rows": 5544,
        "bytes": 205605,
        "patterns": [
          ".py",
          ".rs",
          ".ts",
          ".tsx",
          ".js",
          ".html",
          ".css",
          ".md",
          ".cpp",
          ".hpp",
          ".toml",
          ".json",
          ".png",
          ".wasm",
          ".kn",
          ".lean",
          ".csv",
          ".txt",
          ".zip",
          ".svg",
          ".xml",
          ".cjs",
          ".yml",
          ".mjs",
          ".rb",
          ".jpg",
          ".avif",
          ".jpeg",
          ".zst",
          ".gz",
          ".bin",
          ".pdf"
        ],
        "reserved": true
      },
      "scripts": {
        "count": 1205,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3755158989219255,
          0.40806676342991033
        ],
        "cpu": [
          0.3750594034520588,
          0.39390434109784617
        ],
        "rss": [
          0.11221214619073205,
          0.14022253363128856
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": [
          "\u1e9e",
          "\u0160",
          "Stra\u00dfe",
          "Wien",
          "Paris",
          "\u0391\u0398\u0397\u039d\u0391",
          "\u039c\u039c",
          "\u039a\u0391\u03a4\u0391\u0393\u03a1\u0391\u03a6\u0389",
          "\u00b5m",
          "Size",
          "\u6771\u4eac",
          "\u5927\u962a",
          "\u5317\u6d77\u9053",
          "\u041c\u043e\u0441\u043a\u0432\u0430",
          "\u041f\u0420\u0418\u0412\u0415\u0422",
          "\u0421\u0415\u0420\u0412\u0418\u0421",
          "\u0394\u0395\u0394\u039f\u039c\u0388\u039d\u03a9\u039d",
          "V\u00e9rification",
          "\u212aelvin",
          "\ud801\udc28eseret",
          "Qu\u00e9bec",
          "S\u00e3o",
          "Z\u00fcrich",
          "M\u00fcnchen"
        ],
        "reserved": true
      },
      "tasks": {
        "count": 128,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.25176545520876736,
          0.26426187680123275
        ],
        "cpu": [
          0.24363815961429816,
          0.24902207259101122
        ],
        "rss": [
          0.11249054809955641,
          0.14052363264534978
        ],
        "rows": 2000,
        "bytes": 160117,
        "patterns": [
          "task=27000",
          "task=27015",
          "task=27030",
          "task=27045",
          "task=27060",
          "task=27075",
          "task=27090",
          "task=27105",
          "task=27120",
          "task=27135",
          "task=27150",
          "task=27165",
          "task=27180",
          "task=27195",
          "task=27210",
          "task=27225",
          "task=27240",
          "task=27255",
          "task=27270",
          "task=27285",
          "task=27300",
          "task=27315",
          "task=27330",
          "task=27345",
          "task=27360",
          "task=27375",
          "task=27390",
          "task=27405",
          "task=27420",
          "task=27435",
          "task=27450",
          "task=27465",
          "task=27480",
          "task=27495",
          "task=27510",
          "task=27525",
          "task=27540",
          "task=27555",
          "task=27570",
          "task=27585",
          "task=27600",
          "task=27615",
          "task=27630",
          "task=27645",
          "task=27660",
          "task=27675",
          "task=27690",
          "task=27705",
          "task=27720",
          "task=27735",
          "task=27750",
          "task=27765",
          "task=27780",
          "task=27795",
          "task=27810",
          "task=27825",
          "task=27840",
          "task=27855",
          "task=27870",
          "task=27885",
          "task=27900",
          "task=27915",
          "task=27930",
          "task=27945",
          "task=27960",
          "task=27975",
          "task=27990",
          "task=28005",
          "task=28020",
          "task=28035",
          "task=28050",
          "task=28065",
          "task=28080",
          "task=28095",
          "task=28110",
          "task=28125",
          "task=28140",
          "task=28155",
          "task=28170",
          "task=28185",
          "task=28200",
          "task=28215",
          "task=28230",
          "task=28245",
          "task=28260",
          "task=28275",
          "task=28290",
          "task=28305",
          "task=28320",
          "task=28335",
          "task=28350",
          "task=28365",
          "task=28380",
          "task=28395",
          "task=28410",
          "task=28425",
          "task=28440",
          "task=28455",
          "task=28470",
          "task=28485",
          "task=28500",
          "task=28515",
          "task=28530",
          "task=28545",
          "task=28560",
          "task=28575",
          "task=28590",
          "task=28605",
          "task=28620",
          "task=28635",
          "task=28650",
          "task=28665",
          "task=28680",
          "task=28695",
          "task=28710",
          "task=28725",
          "task=28740",
          "task=28755",
          "task=28770",
          "task=28785",
          "task=28800",
          "task=28815",
          "task=28830",
          "task=28845",
          "task=28860",
          "task=28875",
          "task=28890",
          "task=28905"
        ],
        "reserved": true
      }
    }
  },
  "bloodMultiple": {
    "scores": {
      "script": {
        "SlopLang": {
          "wall": 0.852052,
          "cpu": 0.7475,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.712742,
          "cpu": 1.571,
          "rss": 4840.0
        },
        "ripgrep": {
          "wall": 1.9036265,
          "cpu": 1.7825,
          "rss": 5696.0
        },
        "Previous": {
          "wall": 0.8580490000000001,
          "cpu": 0.771,
          "rss": 760.0
        }
      },
      "cities": {
        "SlopLang": {
          "wall": 1.082929,
          "cpu": 0.9975,
          "rss": 656.0
        },
        "Blood": {
          "wall": 2.1784625,
          "cpu": 2.029,
          "rss": 4836.0
        },
        "ripgrep": {
          "wall": 2.793729,
          "cpu": 2.6295,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 1.0743425,
          "cpu": 0.993,
          "rss": 756.0
        }
      },
      "pair": {
        "SlopLang": {
          "wall": 0.6369210000000001,
          "cpu": 0.559,
          "rss": 548.0
        },
        "Blood": {
          "wall": 1.446861,
          "cpu": 1.3245,
          "rss": 4836.0
        },
        "ripgrep": {
          "wall": 4.078964,
          "cpu": 3.9325,
          "rss": 5922.0
        },
        "Previous": {
          "wall": 0.615586,
          "cpu": 0.544,
          "rss": 654.0
        }
      },
      "messages": {
        "SlopLang": {
          "wall": 1.4129360000000002,
          "cpu": 1.279,
          "rss": 760.0
        },
        "Blood": {
          "wall": 4.2852695,
          "cpu": 4.1305,
          "rss": 4844.0
        },
        "ripgrep": {
          "wall": 7.919315,
          "cpu": 7.737,
          "rss": 6388.0
        },
        "Previous": {
          "wall": 1.3727925,
          "cpu": 1.265,
          "rss": 554.0
        }
      },
      "overlap": {
        "SlopLang": {
          "wall": 0.993622,
          "cpu": 0.924,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.772524,
          "cpu": 1.63,
          "rss": 4728.0
        },
        "ripgrep": {
          "wall": 2.8186005,
          "cpu": 2.7,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 1.0290795,
          "cpu": 0.9355,
          "rss": 556.0
        }
      },
      "states": {
        "SlopLang": {
          "wall": 2.122526,
          "cpu": 1.951,
          "rss": 760.0
        },
        "Blood": {
          "wall": 6.7992255,
          "cpu": 6.4665,
          "rss": 4950.0
        },
        "ripgrep": {
          "wall": 3.6148875,
          "cpu": 3.4715,
          "rss": 5936.0
        },
        "Previous": {
          "wall": 2.0526605,
          "cpu": 1.88,
          "rss": 756.0
        }
      },
      "targets": {
        "SlopLang": {
          "wall": 0.6688965,
          "cpu": 0.5934999999999999,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.4111435,
          "cpu": 1.3025,
          "rss": 4702.0
        },
        "ripgrep": {
          "wall": 2.6185465,
          "cpu": 2.4975,
          "rss": 5928.0
        },
        "Previous": {
          "wall": 0.6813055,
          "cpu": 0.6065,
          "rss": 656.0
        }
      },
      "names": {
        "SlopLang": {
          "wall": 0.816268,
          "cpu": 0.733,
          "rss": 550.0
        },
        "Blood": {
          "wall": 3.612666,
          "cpu": 3.4765,
          "rss": 4716.0
        },
        "ripgrep": {
          "wall": 2.6264865,
          "cpu": 2.4985,
          "rss": 5936.0
        },
        "Previous": {
          "wall": 0.803508,
          "cpu": 0.7224999999999999,
          "rss": 762.0
        }
      },
      "headers": {
        "SlopLang": {
          "wall": 0.6679845,
          "cpu": 0.576,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.3922430000000001,
          "cpu": 1.2865,
          "rss": 4876.0
        },
        "ripgrep": {
          "wall": 2.788796,
          "cpu": 2.644,
          "rss": 5936.0
        },
        "Previous": {
          "wall": 0.6620865,
          "cpu": 0.5874999999999999,
          "rss": 760.0
        }
      },
      "functions": {
        "SlopLang": {
          "wall": 0.7303445,
          "cpu": 0.6585000000000001,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.3123745,
          "cpu": 1.2109999999999999,
          "rss": 4694.0
        },
        "ripgrep": {
          "wall": 2.7482189999999997,
          "cpu": 2.638,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.7202459999999999,
          "cpu": 0.632,
          "rss": 556.0
        }
      },
      "exceptions": {
        "SlopLang": {
          "wall": 1.055365,
          "cpu": 0.974,
          "rss": 762.0
        },
        "Blood": {
          "wall": 1.5370675,
          "cpu": 1.4315,
          "rss": 4718.0
        },
        "ripgrep": {
          "wall": 5.0895589999999995,
          "cpu": 4.932,
          "rss": 5912.0
        },
        "Previous": {
          "wall": 1.0596765,
          "cpu": 0.96,
          "rss": 758.0
        }
      },
      "options": {
        "SlopLang": {
          "wall": 1.267989,
          "cpu": 1.1684999999999999,
          "rss": 550.0
        },
        "Blood": {
          "wall": 1.6076465,
          "cpu": 1.5095,
          "rss": 4830.0
        },
        "ripgrep": {
          "wall": 3.020822,
          "cpu": 2.877,
          "rss": 5938.0
        },
        "Previous": {
          "wall": 1.278718,
          "cpu": 1.1675,
          "rss": 764.0
        }
      },
      "single_city": {
        "SlopLang": {
          "wall": 0.516637,
          "cpu": 0.457,
          "rss": 756.0
        },
        "Blood": {
          "wall": 1.0894355,
          "cpu": 0.9824999999999999,
          "rss": 4546.0
        },
        "ripgrep": {
          "wall": 1.8144115,
          "cpu": 1.69,
          "rss": 5674.0
        },
        "Previous": {
          "wall": 0.517997,
          "cpu": 0.4485,
          "rss": 552.0
        }
      },
      "single_state": {
        "SlopLang": {
          "wall": 1.911085,
          "cpu": 1.7545,
          "rss": 554.0
        },
        "Blood": {
          "wall": 2.23569,
          "cpu": 1.989,
          "rss": 4878.0
        },
        "ripgrep": {
          "wall": 3.4661085,
          "cpu": 3.3215000000000003,
          "rss": 5946.0
        },
        "Previous": {
          "wall": 1.8368669999999998,
          "cpu": 1.69,
          "rss": 552.0
        }
      },
      "single_phrase": {
        "SlopLang": {
          "wall": 0.5383155,
          "cpu": 0.4705,
          "rss": 550.0
        },
        "Blood": {
          "wall": 1.2213285,
          "cpu": 1.1165,
          "rss": 4654.0
        },
        "ripgrep": {
          "wall": 2.480117,
          "cpu": 2.3680000000000003,
          "rss": 5936.0
        },
        "Previous": {
          "wall": 0.566082,
          "cpu": 0.481,
          "rss": 656.0
        }
      },
      "single_target": {
        "SlopLang": {
          "wall": 0.5830995,
          "cpu": 0.4905,
          "rss": 548.0
        },
        "Blood": {
          "wall": 1.1162675,
          "cpu": 1.0114999999999998,
          "rss": 4614.0
        },
        "ripgrep": {
          "wall": 1.96673,
          "cpu": 1.844,
          "rss": 5700.0
        },
        "Previous": {
          "wall": 0.5312574999999999,
          "cpu": 0.4625,
          "rss": 548.0
        }
      },
      "tools": {
        "SlopLang": {
          "wall": 0.806136,
          "cpu": 0.706,
          "rss": 554.0
        },
        "Blood": {
          "wall": 1.40095,
          "cpu": 1.303,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 2.564436,
          "cpu": 2.442,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 0.837684,
          "cpu": 0.7665,
          "rss": 758.0
        }
      },
      "editor": {
        "SlopLang": {
          "wall": 0.8466210000000001,
          "cpu": 0.7535000000000001,
          "rss": 556.0
        },
        "Blood": {
          "wall": 1.2945635,
          "cpu": 1.1985000000000001,
          "rss": 4662.0
        },
        "ripgrep": {
          "wall": 2.902634,
          "cpu": 2.747,
          "rss": 5692.0
        },
        "Previous": {
          "wall": 0.8183294999999999,
          "cpu": 0.741,
          "rss": 656.0
        }
      },
      "control": {
        "SlopLang": {
          "wall": 1.0864465,
          "cpu": 0.9875,
          "rss": 760.0
        },
        "Blood": {
          "wall": 1.6276454999999999,
          "cpu": 1.5274999999999999,
          "rss": 4880.0
        },
        "ripgrep": {
          "wall": 2.724241,
          "cpu": 2.5845000000000002,
          "rss": 5920.0
        },
        "Previous": {
          "wall": 1.659732,
          "cpu": 1.5499999999999998,
          "rss": 556.0
        }
      },
      "places": {
        "SlopLang": {
          "wall": 1.3238575,
          "cpu": 1.2405,
          "rss": 556.0
        },
        "Blood": {
          "wall": 2.6189020000000003,
          "cpu": 2.4299999999999997,
          "rss": 4820.0
        },
        "ripgrep": {
          "wall": 3.193737,
          "cpu": 3.0955,
          "rss": 5936.0
        },
        "Previous": {
          "wall": 1.3372389999999998,
          "cpu": 1.2469999999999999,
          "rss": 758.0
        }
      },
      "units": {
        "SlopLang": {
          "wall": 0.8026645,
          "cpu": 0.717,
          "rss": 556.0
        },
        "Blood": {
          "wall": 2.1366825,
          "cpu": 1.9969999999999999,
          "rss": 4736.0
        },
        "ripgrep": {
          "wall": 2.2523755000000003,
          "cpu": 2.118,
          "rss": 5958.0
        },
        "Previous": {
          "wall": 0.819454,
          "cpu": 0.726,
          "rss": 762.0
        }
      },
      "services": {
        "SlopLang": {
          "wall": 1.4331075000000002,
          "cpu": 1.3225,
          "rss": 756.0
        },
        "Blood": {
          "wall": 2.506237,
          "cpu": 2.34,
          "rss": 4732.0
        },
        "ripgrep": {
          "wall": 4.1081710000000005,
          "cpu": 3.963,
          "rss": 5928.0
        },
        "Previous": {
          "wall": 1.4336785,
          "cpu": 1.3235000000000001,
          "rss": 554.0
        }
      }
    },
    "detail": {
      "script": {
        "count": 1151,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.47503354353347815,
          0.5120317921299129
        ],
        "cpu": [
          0.4653917242544706,
          0.487948480547974
        ],
        "rss": [
          0.11779012664983132,
          0.1476762528548868
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "\u1e9e",
          "\u03bcm",
          "\ud801\udc00",
          "\u6771\u4eac"
        ],
        "added_in_second_run": false
      },
      "cities": {
        "count": 2008,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4143711273694318,
          0.545244645869365
        ],
        "cpu": [
          0.47846972882733313,
          0.5117645411899696
        ],
        "rss": [
          0.11828793985924561,
          0.15001444472235467
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "Wien",
          "\u5927\u962a",
          "KELVIN"
        ],
        "added_in_second_run": false
      },
      "pair": {
        "count": 91,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4112221659632352,
          0.4688393593347805
        ],
        "cpu": [
          0.3936786517380719,
          0.4288541134095819
        ],
        "rss": [
          0.11446438810888993,
          0.14479299324172945
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "Stra\u00dfe gesperrt in Wien",
          "SERVICE DE V\u00c9RIFICATION TERMIN\u00c9"
        ],
        "added_in_second_run": false
      },
      "messages": {
        "count": 404,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3201071491234681,
          0.33872398586615726
        ],
        "cpu": [
          0.3040629884474499,
          0.3192275849775597
        ],
        "rss": [
          0.12085118137514471,
          0.15392027459805743
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "Stra\u00dfe gesperrt in Wien",
          "SERVICE DE V\u00c9RIFICATION TERMIN\u00c9",
          "\u039a\u03b1\u03c4\u03b1\u03b3\u03c1\u03b1\u03c6\u03ae \u03bf\u03bb\u03bf\u03ba\u03bb\u03b7\u03c1\u03ce\u03b8\u03b7\u03ba\u03b5",
          "\u0421\u0415\u0420\u0412\u0418\u0421 \u041e\u0411\u041d\u041e\u0412\u041b\u0415\u041d\u0418\u042f \u0414\u0410\u041d\u041d\u042b\u0425",
          "Transport to \ud801\udc00eseret via \u212aelvin",
          "queue size exceeds 25 \u00b5m limit",
          "session opened for user",
          "\u51e6\u7406\u5b8c\u4e86 \u30ed\u30b0\u30d5\u30a1\u30a4\u30eb\u306e\u4fdd\u5b58\u5148\u306f\u6771\u4eac"
        ],
        "added_in_second_run": false
      },
      "overlap": {
        "count": 1011,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.46147561105252216,
          0.5847514113891383
        ],
        "cpu": [
          0.5543409900479103,
          0.5831864765201306
        ],
        "rss": [
          0.11937153835750777,
          0.15191226622129086
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "Stra\u00dfe",
          "\u017ftra\u00dfe",
          "gesperrt",
          "Stra\u00dfe gesperrt in Wien"
        ],
        "added_in_second_run": false
      },
      "states": {
        "count": 12000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2594848954091583,
          0.3432085416493836
        ],
        "cpu": [
          0.29286482430293836,
          0.3121965935192972
        ],
        "rss": [
          0.11900107159691384,
          0.14975270084287282
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "status=error",
          "status=ok",
          "status=idle"
        ],
        "added_in_second_run": false
      },
      "targets": {
        "count": 168,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.4586131946840432,
          0.631335435168522
        ],
        "cpu": [
          0.4439473885007066,
          0.47662374732705315
        ],
        "rss": [
          0.11726911317648037,
          0.1481732560793835
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "aarch64",
          "x86_64",
          "arm64",
          "riscv64"
        ],
        "added_in_second_run": false
      },
      "names": {
        "count": 559,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.20049804028284007,
          0.2455763961181151
        ],
        "cpu": [
          0.2054231189429602,
          0.21678639110420675
        ],
        "rss": [
          0.11645484082284027,
          0.14638487129671304
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "\u017flop",
          "\u212aern",
          "Blood",
          "ZeroLang"
        ],
        "added_in_second_run": false
      },
      "headers": {
        "count": 70,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.463223726707374,
          0.6202853467981907
        ],
        "cpu": [
          0.44084635357248064,
          0.47059702491891714
        ],
        "rss": [
          0.11997532759745219,
          0.15079979416875858
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "from pathlib import Path",
          "from itertools import",
          "from collections import"
        ],
        "added_in_second_run": false
      },
      "functions": {
        "count": 105,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4678561975316027,
          0.6163705672532915
        ],
        "cpu": [
          0.5246197662828956,
          0.562867009691112
        ],
        "rss": [
          0.1266147333338183,
          0.15917755316876767
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "proc main(",
          "fn main(",
          "def main(",
          "int main("
        ],
        "added_in_second_run": false
      },
      "exceptions": {
        "count": 139,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.662948983040681,
          0.7548699455393232
        ],
        "cpu": [
          0.6622759975107231,
          0.7139627196126822
        ],
        "rss": [
          0.12353954988143517,
          0.15502198391563388
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "ValueError",
          "Exception",
          "AssertionError",
          "RuntimeError",
          "TypeError",
          "KeyError",
          "OSError",
          "SystemExit"
        ],
        "added_in_second_run": false
      },
      "options": {
        "count": 124,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7472173038542254,
          0.8146285764977
        ],
        "cpu": [
          0.7597612618413319,
          0.7997035394344112
        ],
        "rss": [
          0.11368504746076244,
          0.14161501599605028
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "--no-solver",
          "--io",
          "--workers",
          "--target",
          "--opt",
          "--wasm",
          "--help",
          "--name",
          "--quiet",
          "--version",
          "--check",
          "--json",
          "--file",
          "--path",
          "--format",
          "--output"
        ],
        "added_in_second_run": false
      },
      "single_city": {
        "count": 43,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.45519425164927735,
          0.6093619916699681
        ],
        "cpu": [
          0.44052012963998544,
          0.4820632591298825
        ],
        "rss": [
          0.12963926936578593,
          0.16125658148897398
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "Wien"
        ],
        "added_in_second_run": false
      },
      "single_state": {
        "count": 12000,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7368713623630158,
          0.8826520262779116
        ],
        "cpu": [
          0.8635373424058803,
          0.9028854597205397
        ],
        "rss": [
          0.1157814626401525,
          0.14614015025297497
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "status=ok"
        ],
        "added_in_second_run": false
      },
      "single_phrase": {
        "count": 43,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4140195526294699,
          0.4884107345577694
        ],
        "cpu": [
          0.3997094009621219,
          0.4320103199525711
        ],
        "rss": [
          0.11846747307444801,
          0.15002986033779903
        ],
        "rows": 12000,
        "bytes": 933082,
        "patterns": [
          "Stra\u00dfe gesperrt in Wien"
        ],
        "added_in_second_run": false
      },
      "single_target": {
        "count": 99,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.4878304929443242,
          0.6652320865527599
        ],
        "cpu": [
          0.4640381822571587,
          0.5023871099474199
        ],
        "rss": [
          0.12257287276262793,
          0.15535856579485777
        ],
        "rows": 24521,
        "bytes": 1030642,
        "patterns": [
          "aarch64"
        ],
        "added_in_second_run": false
      },
      "tools": {
        "count": 121,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.546996481001423,
          0.615934794371672
        ],
        "cpu": [
          0.5260815094622032,
          0.5652741799269001
        ],
        "rss": [
          0.12032567303360113,
          0.1492377414833172
        ],
        "rows": 24521,
        "bytes": 1026009,
        "patterns": [
          "lgrep",
          "lfind",
          "ljson",
          "ldu",
          "lfields"
        ],
        "added_in_second_run": true
      },
      "editor": {
        "count": 186,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.545598419528306,
          0.795179685276814
        ],
        "cpu": [
          0.6053383515129671,
          0.6486679236676928
        ],
        "rss": [
          0.12176977237524184,
          0.15513024375307696
        ],
        "rows": 24521,
        "bytes": 1026009,
        "patterns": [
          "Editor",
          "Document",
          "Window",
          "View",
          "Buffer"
        ],
        "added_in_second_run": true
      },
      "control": {
        "count": 1213,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6269715230221408,
          0.70877787019244
        ],
        "cpu": [
          0.6308985647361093,
          0.6929039516264843
        ],
        "rss": [
          0.12217224615533061,
          0.15352851270877294
        ],
        "rows": 24521,
        "bytes": 1026009,
        "patterns": [
          "while ",
          "else ",
          "return "
        ],
        "added_in_second_run": true
      },
      "places": {
        "count": 3052,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4960267351406942,
          0.530658582693513
        ],
        "cpu": [
          0.49255508445506274,
          0.5212573831035993
        ],
        "rss": [
          0.11601078426965751,
          0.14928878692140496
        ],
        "rows": 12000,
        "bytes": 955351,
        "patterns": [
          "Berlin",
          "\u6771\u4eac",
          "Wien",
          "\u5927\u962a",
          "Kelvin"
        ],
        "added_in_second_run": true
      },
      "units": {
        "count": 1013,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3620297021531594,
          0.3988542693979544
        ],
        "cpu": [
          0.3525243163948697,
          0.3672965480693901
        ],
        "rss": [
          0.11602955337368645,
          0.143162169127303
        ],
        "rows": 12000,
        "bytes": 955351,
        "patterns": [
          "25 \u03bcm",
          "12ms",
          "25 mm"
        ],
        "added_in_second_run": true
      },
      "services": {
        "count": 3123,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5574532596962226,
          0.6758726714023843
        ],
        "cpu": [
          0.5569129171341024,
          0.580188541972592
        ],
        "rss": [
          0.12231251870486438,
          0.15026991316006008
        ],
        "rows": 12000,
        "bytes": 955351,
        "patterns": [
          "\u0421\u0415\u0420\u0412\u0418\u0421",
          "V\u00c9RIFICATION",
          "\u03a3\u0389\u039c\u0395\u03a1\u0391",
          "\u017ftra\u00dfe"
        ],
        "added_in_second_run": true
      }
    }
  },
  "bloodTriples": {
    "scores": {
      "vienna": {
        "SlopLang": {
          "wall": 1.870161,
          "cpu": 1.7555,
          "rss": 554.0
        },
        "Blood": {
          "wall": 3.5988045,
          "cpu": 3.4655,
          "rss": 4670.0
        },
        "ripgrep": {
          "wall": 5.5571175,
          "cpu": 5.392,
          "rss": 5928.0
        },
        "Previous": {
          "wall": 1.8489170000000001,
          "cpu": 1.7405,
          "rss": 554.0
        }
      },
      "report": {
        "SlopLang": {
          "wall": 1.86575,
          "cpu": 1.7395,
          "rss": 764.0
        },
        "Blood": {
          "wall": 3.569832,
          "cpu": 3.444,
          "rss": 4644.0
        },
        "ripgrep": {
          "wall": 11.418968,
          "cpu": 11.195,
          "rss": 5942.0
        },
        "Previous": {
          "wall": 1.8131724999999999,
          "cpu": 1.7165,
          "rss": 552.0
        }
      },
      "greek": {
        "SlopLang": {
          "wall": 3.711214,
          "cpu": 3.581,
          "rss": 656.0
        },
        "Blood": {
          "wall": 7.149737,
          "cpu": 6.9335,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 5.719234,
          "cpu": 5.595000000000001,
          "rss": 5954.0
        },
        "Previous": {
          "wall": 3.7337735,
          "cpu": 3.5785,
          "rss": 546.0
        }
      },
      "update": {
        "SlopLang": {
          "wall": 2.015366,
          "cpu": 1.8935,
          "rss": 758.0
        },
        "Blood": {
          "wall": 9.636116000000001,
          "cpu": 9.435500000000001,
          "rss": 4644.0
        },
        "ripgrep": {
          "wall": 6.3511045,
          "cpu": 6.154,
          "rss": 6126.0
        },
        "Previous": {
          "wall": 1.959673,
          "cpu": 1.8479999999999999,
          "rss": 554.0
        }
      },
      "remote": {
        "SlopLang": {
          "wall": 1.5118195,
          "cpu": 1.4005,
          "rss": 656.0
        },
        "Blood": {
          "wall": 2.9880235,
          "cpu": 2.848,
          "rss": 4616.0
        },
        "ripgrep": {
          "wall": 5.793051999999999,
          "cpu": 5.609500000000001,
          "rss": 5942.0
        },
        "Previous": {
          "wall": 1.5202244999999999,
          "cpu": 1.4075,
          "rss": 552.0
        }
      },
      "queue": {
        "SlopLang": {
          "wall": 2.094164,
          "cpu": 1.9815,
          "rss": 554.0
        },
        "Blood": {
          "wall": 6.2627265,
          "cpu": 6.0945,
          "rss": 4634.0
        },
        "ripgrep": {
          "wall": 5.727868,
          "cpu": 5.5665,
          "rss": 5940.0
        },
        "Previous": {
          "wall": 2.122684,
          "cpu": 1.999,
          "rss": 764.0
        }
      },
      "session": {
        "SlopLang": {
          "wall": 2.4170565,
          "cpu": 2.292,
          "rss": 552.0
        },
        "Blood": {
          "wall": 3.8726884999999998,
          "cpu": 3.7515,
          "rss": 4660.0
        },
        "ripgrep": {
          "wall": 13.182001,
          "cpu": 12.9585,
          "rss": 5938.0
        },
        "Previous": {
          "wall": 2.3578075,
          "cpu": 2.2184999999999997,
          "rss": 656.0
        }
      },
      "cjk": {
        "SlopLang": {
          "wall": 1.6212140000000002,
          "cpu": 1.5085,
          "rss": 762.0
        },
        "Blood": {
          "wall": 2.9575245,
          "cpu": 2.8385,
          "rss": 4668.0
        },
        "ripgrep": {
          "wall": 2.87903,
          "cpu": 2.7205,
          "rss": 5648.0
        },
        "Previous": {
          "wall": 1.5914920000000001,
          "cpu": 1.4795,
          "rss": 656.0
        }
      },
      "prefix": {
        "SlopLang": {
          "wall": 1.0133445,
          "cpu": 0.931,
          "rss": 758.0
        },
        "Blood": {
          "wall": 1.729288,
          "cpu": 1.591,
          "rss": 4596.0
        },
        "ripgrep": {
          "wall": 4.911617,
          "cpu": 4.7490000000000006,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 0.9892045,
          "cpu": 0.908,
          "rss": 552.0
        }
      },
      "sigma": {
        "SlopLang": {
          "wall": 1.219037,
          "cpu": 1.1255000000000002,
          "rss": 552.0
        },
        "Blood": {
          "wall": 232.85026299999998,
          "cpu": 231.644,
          "rss": 4696.0
        },
        "ripgrep": {
          "wall": 7.399478,
          "cpu": 7.195,
          "rss": 6012.0
        },
        "Previous": {
          "wall": 1.2632225,
          "cpu": 1.148,
          "rss": 556.0
        }
      },
      "period": {
        "SlopLang": {
          "wall": 1.0501580000000001,
          "cpu": 0.957,
          "rss": 656.0
        },
        "Blood": {
          "wall": 46.60789,
          "cpu": 46.230999999999995,
          "rss": 4608.0
        },
        "ripgrep": {
          "wall": 4.6084305,
          "cpu": 4.4195,
          "rss": 5702.0
        },
        "Previous": {
          "wall": 1.872033,
          "cpu": 1.7795,
          "rss": 760.0
        }
      },
      "derive": {
        "SlopLang": {
          "wall": 13.2324475,
          "cpu": 13.0365,
          "rss": 760.0
        },
        "Blood": {
          "wall": 19.020574500000002,
          "cpu": 18.673499999999997,
          "rss": 4604.0
        },
        "ripgrep": {
          "wall": 18.4920295,
          "cpu": 18.0515,
          "rss": 5692.0
        },
        "Previous": {
          "wall": 13.2764505,
          "cpu": 12.9805,
          "rss": 656.0
        }
      },
      "config": {
        "SlopLang": {
          "wall": 13.5706725,
          "cpu": 13.286,
          "rss": 766.0
        },
        "Blood": {
          "wall": 16.136259000000003,
          "cpu": 15.75,
          "rss": 4636.0
        },
        "ripgrep": {
          "wall": 18.732690499999997,
          "cpu": 18.2845,
          "rss": 5692.0
        },
        "Previous": {
          "wall": 13.7231755,
          "cpu": 13.497,
          "rss": 658.0
        }
      },
      "create": {
        "SlopLang": {
          "wall": 13.62304,
          "cpu": 13.382,
          "rss": 656.0
        },
        "Blood": {
          "wall": 39.1879685,
          "cpu": 38.906000000000006,
          "rss": 4658.0
        },
        "ripgrep": {
          "wall": 36.680676000000005,
          "cpu": 36.224000000000004,
          "rss": 5950.0
        },
        "Previous": {
          "wall": 13.650515500000001,
          "cpu": 13.379000000000001,
          "rss": 760.0
        }
      },
      "compare": {
        "SlopLang": {
          "wall": 13.353108500000001,
          "cpu": 13.1125,
          "rss": 550.0
        },
        "Blood": {
          "wall": 19.296742000000002,
          "cpu": 18.984,
          "rss": 4638.0
        },
        "ripgrep": {
          "wall": 30.199131,
          "cpu": 29.8975,
          "rss": 5956.0
        },
        "Previous": {
          "wall": 13.3224375,
          "cpu": 13.0625,
          "rss": 758.0
        }
      },
      "code": {
        "SlopLang": {
          "wall": 13.708045,
          "cpu": 13.396,
          "rss": 556.0
        },
        "Blood": {
          "wall": 19.0587545,
          "cpu": 18.759999999999998,
          "rss": 4636.0
        },
        "ripgrep": {
          "wall": 31.5888095,
          "cpu": 31.201,
          "rss": 5952.0
        },
        "Previous": {
          "wall": 13.564551,
          "cpu": 13.283999999999999,
          "rss": 548.0
        }
      },
      "import": {
        "SlopLang": {
          "wall": 2.2535325,
          "cpu": 2.1535,
          "rss": 556.0
        },
        "Blood": {
          "wall": 3.1791985,
          "cpu": 3.0484999999999998,
          "rss": 4616.0
        },
        "ripgrep": {
          "wall": 6.2532985,
          "cpu": 6.0975,
          "rss": 5684.0
        },
        "Previous": {
          "wall": 2.2686645,
          "cpu": 2.1435,
          "rss": 554.0
        }
      },
      "raise": {
        "SlopLang": {
          "wall": 2.5056635,
          "cpu": 2.371,
          "rss": 550.0
        },
        "Blood": {
          "wall": 3.6319084999999998,
          "cpu": 3.482,
          "rss": 4678.0
        },
        "ripgrep": {
          "wall": 6.2014505,
          "cpu": 6.0045,
          "rss": 5918.0
        },
        "Previous": {
          "wall": 2.4970185000000003,
          "cpu": 2.3925,
          "rss": 756.0
        }
      },
      "assert": {
        "SlopLang": {
          "wall": 3.1627270000000003,
          "cpu": 3.0395000000000003,
          "rss": 760.0
        },
        "Blood": {
          "wall": 4.8310569999999995,
          "cpu": 4.640000000000001,
          "rss": 4642.0
        },
        "ripgrep": {
          "wall": 7.2266955,
          "cpu": 7.0705,
          "rss": 6002.0
        },
        "Previous": {
          "wall": 3.1220485,
          "cpu": 2.9885,
          "rss": 760.0
        }
      },
      "process": {
        "SlopLang": {
          "wall": 2.263586,
          "cpu": 2.1825,
          "rss": 756.0
        },
        "Blood": {
          "wall": 3.5177305,
          "cpu": 3.4,
          "rss": 4644.0
        },
        "ripgrep": {
          "wall": 6.2184805,
          "cpu": 6.061999999999999,
          "rss": 5938.0
        },
        "Previous": {
          "wall": 2.3421580000000004,
          "cpu": 2.1765,
          "rss": 552.0
        }
      },
      "target": {
        "SlopLang": {
          "wall": 2.212978,
          "cpu": 2.056,
          "rss": 764.0
        },
        "Blood": {
          "wall": 3.0604804999999997,
          "cpu": 2.9295,
          "rss": 4612.0
        },
        "ripgrep": {
          "wall": 3.685825,
          "cpu": 3.519,
          "rss": 5706.0
        },
        "Previous": {
          "wall": 2.1333455,
          "cpu": 1.997,
          "rss": 556.0
        }
      },
      "result": {
        "SlopLang": {
          "wall": 2.3613150000000003,
          "cpu": 2.2385,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.6030205,
          "cpu": 3.4255,
          "rss": 4644.0
        },
        "ripgrep": {
          "wall": 6.648387,
          "cpu": 6.4415,
          "rss": 5960.0
        },
        "Previous": {
          "wall": 2.372553,
          "cpu": 2.2575000000000003,
          "rss": 756.0
        }
      },
      "cycle": {
        "SlopLang": {
          "wall": 0.9406915,
          "cpu": 0.8485,
          "rss": 656.0
        },
        "Blood": {
          "wall": 28.520328999999997,
          "cpu": 28.099,
          "rss": 4556.0
        },
        "ripgrep": {
          "wall": 4.4316165,
          "cpu": 4.2485,
          "rss": 5704.0
        },
        "Previous": {
          "wall": 0.9383170000000001,
          "cpu": 0.8534999999999999,
          "rss": 556.0
        }
      },
      "bracket": {
        "SlopLang": {
          "wall": 0.997412,
          "cpu": 0.9015,
          "rss": 756.0
        },
        "Blood": {
          "wall": 19.997698999999997,
          "cpu": 19.705,
          "rss": 4610.0
        },
        "ripgrep": {
          "wall": 3.5998145,
          "cpu": 3.4459999999999997,
          "rss": 5690.0
        },
        "Previous": {
          "wall": 0.986129,
          "cpu": 0.8945000000000001,
          "rss": 656.0
        }
      },
      "state": {
        "SlopLang": {
          "wall": 0.9067000000000001,
          "cpu": 0.7995000000000001,
          "rss": 756.0
        },
        "Blood": {
          "wall": 9.9173785,
          "cpu": 9.692499999999999,
          "rss": 4498.0
        },
        "ripgrep": {
          "wall": 4.868424,
          "cpu": 4.7075,
          "rss": 5940.0
        },
        "Previous": {
          "wall": 0.87124,
          "cpu": 0.7895000000000001,
          "rss": 764.0
        }
      },
      "wide": {
        "SlopLang": {
          "wall": 0.982945,
          "cpu": 0.905,
          "rss": 756.0
        },
        "Blood": {
          "wall": 6.741367,
          "cpu": 6.587,
          "rss": 4664.0
        },
        "ripgrep": {
          "wall": 4.2332985,
          "cpu": 4.08,
          "rss": 5960.0
        },
        "Previous": {
          "wall": 2.9245064999999997,
          "cpu": 2.766,
          "rss": 758.0
        }
      },
      "path": {
        "SlopLang": {
          "wall": 2.1432465,
          "cpu": 2.045,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.7043714999999997,
          "cpu": 3.5705,
          "rss": 4632.0
        },
        "ripgrep": {
          "wall": 6.6306775,
          "cpu": 6.465,
          "rss": 5930.0
        },
        "Previous": {
          "wall": 2.1585185,
          "cpu": 2.0225,
          "rss": 756.0
        }
      },
      "failure": {
        "SlopLang": {
          "wall": 2.281187,
          "cpu": 2.1615,
          "rss": 554.0
        },
        "Blood": {
          "wall": 3.0959649999999996,
          "cpu": 2.955,
          "rss": 4612.0
        },
        "ripgrep": {
          "wall": 5.7735315,
          "cpu": 5.585,
          "rss": 5700.0
        },
        "Previous": {
          "wall": 2.281484,
          "cpu": 2.1105,
          "rss": 552.0
        }
      }
    },
    "detail": {
      "vienna": {
        "count": 348,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5012262704912933,
          0.6585944584233527
        ],
        "cpu": [
          0.4906515219998769,
          0.5204456676930526
        ],
        "rss": [
          0.1170071598880743,
          0.1480157574057057
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "Stra\u00dfe gesperrt in Wien",
        "reserved": false
      },
      "report": {
        "count": 364,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.44928286841913556,
          0.59417473272437
        ],
        "cpu": [
          0.48183212053464125,
          0.5193604262472965
        ],
        "rss": [
          0.12916471141245164,
          0.16170609393959573
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "SERVICE DE V\u00c9RIFICATION TERMIN\u00c9",
        "reserved": false
      },
      "greek": {
        "count": 348,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.48097405669824683,
          0.5352887450196925
        ],
        "cpu": [
          0.4915962117614688,
          0.5328507846996742
        ],
        "rss": [
          0.11854174599005361,
          0.15175760011049944
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u039a\u03b1\u03c4\u03b1\u03b3\u03c1\u03b1\u03c6\u03ae \u03bf\u03bb\u03bf\u03ba\u03bb\u03b7\u03c1\u03ce\u03b8\u03b7\u03ba\u03b5",
        "reserved": false
      },
      "update": {
        "count": 379,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.20103257839490188,
          0.2119972198162753
        ],
        "cpu": [
          0.19410088043749646,
          0.20512445485556705
        ],
        "rss": [
          0.1258871603990692,
          0.15638888814626706
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u0421\u0415\u0420\u0412\u0418\u0421 \u041e\u0411\u041d\u041e\u0412\u041b\u0415\u041d\u0418\u042f \u0414\u0410\u041d\u041d\u042b\u0425",
        "reserved": false
      },
      "remote": {
        "count": 374,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.47846180251126913,
          0.5362829799181402
        ],
        "cpu": [
          0.4707104959111838,
          0.5182843642211657
        ],
        "rss": [
          0.12244407887491697,
          0.15872875894594998
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "Transport to \ud801\udc00eseret via \u212aelvin",
        "reserved": false
      },
      "queue": {
        "count": 344,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2768733641538389,
          0.34247425815040666
        ],
        "cpu": [
          0.3144629175703214,
          0.33220422962898427
        ],
        "rss": [
          0.12101562619824495,
          0.15331306081799395
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "queue size exceeds 25 \u00b5m limit",
        "reserved": false
      },
      "session": {
        "count": 371,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5972162611417532,
          0.6401192251174186
        ],
        "cpu": [
          0.5906991828877658,
          0.6301336325412894
        ],
        "rss": [
          0.11717967652972004,
          0.14705909830665628
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "session opened for user",
        "reserved": false
      },
      "cjk": {
        "count": 337,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5160770710836918,
          0.5874957349626163
        ],
        "cpu": [
          0.5029333183435158,
          0.5491917328390188
        ],
        "rss": [
          0.12353948215935762,
          0.1570523433869908
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u51e6\u7406\u5b8c\u4e86 \u30ed\u30b0\u30d5\u30a1\u30a4\u30eb\u306e\u4fdd\u5b58\u5148\u306f\u6771\u4eac",
        "reserved": false
      },
      "prefix": {
        "count": 62,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5564334209840103,
          0.6293996446134028
        ],
        "cpu": [
          0.5434496114301894,
          0.5980343027385642
        ],
        "rss": [
          0.1258307518479248,
          0.1594763797102535
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaab",
        "reserved": false
      },
      "sigma": {
        "count": 58,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.004995162096786053,
          0.0065908554245905525
        ],
        "cpu": [
          0.004636184984267851,
          0.005012581583597593
        ],
        "rss": [
          0.11562300061397819,
          0.147029660138195
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u00b5",
        "reserved": false
      },
      "period": {
        "count": 57,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.0191107156078468,
          0.022939244330600864
        ],
        "cpu": [
          0.019398960513608846,
          0.02109978523669057
        ],
        "rss": [
          0.1258213746492744,
          0.15777633748104786
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "ababababababababababababababababababababababababababababababababaaba",
        "reserved": false
      },
      "derive": {
        "count": 628,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6662383845284409,
          0.7092516149983126
        ],
        "cpu": [
          0.6740344864515214,
          0.7068218854556587
        ],
        "rss": [
          0.12556783431873866,
          0.1584262720829629
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "#[DERIVE(DEBUG, CLONE",
        "reserved": false
      },
      "config": {
        "count": 1312,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7394821983019418,
          0.8866097615162026
        ],
        "cpu": [
          0.8227572600900105,
          0.863232146225685
        ],
        "rss": [
          0.12773855079565102,
          0.16157300423326026
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "#[cfg(target_arch = \"",
        "reserved": false
      },
      "create": {
        "count": 142,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.336541089252506,
          0.3510950701559332
        ],
        "cpu": [
          0.33248565381627304,
          0.34767115850424507
        ],
        "rss": [
          0.12126263688885752,
          0.15290863947739405
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "pub con\u017ft fn new(",
        "reserved": false
      },
      "compare": {
        "count": 15,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6632174258512727,
          0.7937414478643068
        ],
        "cpu": [
          0.6776301477775728,
          0.7019855881705707
        ],
        "rss": [
          0.1179622835930103,
          0.1472937008079589
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "Some(Ordering::Less)",
        "reserved": false
      },
      "code": {
        "count": 245,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7016235162619957,
          0.7539313123158623
        ],
        "cpu": [
          0.6946862076602458,
          0.7367812869069922
        ],
        "rss": [
          0.12342327642823364,
          0.15547994345177168
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "https://github.com/rust-lang/rust",
        "reserved": false
      },
      "import": {
        "count": 514,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6898696377471392,
          0.7369246123251573
        ],
        "cpu": [
          0.6834583809718415,
          0.7325279657735019
        ],
        "rss": [
          0.1228836845410214,
          0.15484015114516034
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "FROM PATHLIB IMPORT PATH",
        "reserved": false
      },
      "raise": {
        "count": 579,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6564336011341224,
          0.7072528820540626
        ],
        "cpu": [
          0.6480847583124548,
          0.6937847320778849
        ],
        "rss": [
          0.11696090307700849,
          0.14909950460903731
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "raise ValueError(",
        "reserved": false
      },
      "assert": {
        "count": 3445,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6357620096170339,
          0.6670647392927916
        ],
        "cpu": [
          0.6341576729330551,
          0.6673835257154114
        ],
        "rss": [
          0.12344503669737732,
          0.15713500710834952
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "\u017felf.assertEqual(",
        "reserved": false
      },
      "process": {
        "count": 7,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6126541152692179,
          0.6696702706721362
        ],
        "cpu": [
          0.6058973700627537,
          0.6614303044851014
        ],
        "rss": [
          0.12628360688200135,
          0.1619861397075108
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "subprocess.run([str(",
        "reserved": false
      },
      "target": {
        "count": 7,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.664904152962298,
          0.79901565580481
        ],
        "cpu": [
          0.652265498962346,
          0.719640613336848
        ],
        "rss": [
          0.12822877525245285,
          0.16312911822130033
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "--TARGET AARCH64 --",
        "reserved": false
      },
      "result": {
        "count": 22,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6220816908668808,
          0.6724545846423847
        ],
        "cpu": [
          0.6166136455573431,
          0.6650421765750835
        ],
        "rss": [
          0.12888562870141382,
          0.1603867610942868
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "return subprocess.run",
        "reserved": false
      },
      "cycle": {
        "count": 58,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.0286675133686821,
          0.03521979827368084
        ],
        "cpu": [
          0.028904144676321377,
          0.03176127113617621
        ],
        "rss": [
          0.12496273441722217,
          0.15856381393672345
        ],
        "rows": 16384,
        "bytes": 3040936,
        "pattern": "abcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcabcacba",
        "reserved": true
      },
      "bracket": {
        "count": 57,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.046638248208073864,
          0.05136734631527243
        ],
        "cpu": [
          0.04299236322107951,
          0.046797429682046296
        ],
        "rss": [
          0.1248036942604099,
          0.1586296544058239
        ],
        "rows": 16384,
        "bytes": 3040936,
        "pattern": "[XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][XY][YX]",
        "reserved": true
      },
      "state": {
        "count": 52,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.08486675879920226,
          0.09537910983653673
        ],
        "cpu": [
          0.07937793176314163,
          0.08521486213480899
        ],
        "rss": [
          0.12625718158632343,
          0.16204205041744227
        ],
        "rows": 16384,
        "bytes": 3040936,
        "pattern": "idle ready idle ready idle ready idle ready idle ready idle ready idle retry",
        "reserved": true
      },
      "wide": {
        "count": 50,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.13964641162378913,
          0.15311178309008
        ],
        "cpu": [
          0.12984430015616305,
          0.1394388600007722
        ],
        "rss": [
          0.12147207255668188,
          0.15575529710133343
        ],
        "rows": 16384,
        "bytes": 3040936,
        "pattern": "\u212a\u017fpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqpqppqp",
        "reserved": true
      },
      "path": {
        "count": 126,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5458994873208077,
          0.6037539177688652
        ],
        "cpu": [
          0.5381363042752096,
          0.5812128336769682
        ],
        "rss": [
          0.1254714349503662,
          0.15730702753737752
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "Path(__file__).resolve()",
        "reserved": true
      },
      "failure": {
        "count": 10,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6993104150208174,
          0.7671164995939947
        ],
        "cpu": [
          0.6975085266747331,
          0.758062487118956
        ],
        "rss": [
          0.1197734443750124,
          0.15104224854565443
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "except ValueError",
        "reserved": true
      }
    }
  },
  "bloodStreams": {
    "scores": {
      "vienna": {
        "SlopLang": {
          "wall": 1.641441,
          "cpu": 1.525,
          "rss": 556.0
        },
        "Blood": {
          "wall": 3.34026,
          "cpu": 3.2315,
          "rss": 4634.0
        },
        "ripgrep": {
          "wall": 5.2088695000000005,
          "cpu": 5.0575,
          "rss": 5960.0
        },
        "Previous": {
          "wall": 2.535044,
          "cpu": 2.3550000000000004,
          "rss": 552.0
        }
      },
      "report": {
        "SlopLang": {
          "wall": 1.7713825,
          "cpu": 1.6695,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.4388475,
          "cpu": 3.3335,
          "rss": 4624.0
        },
        "ripgrep": {
          "wall": 11.349646,
          "cpu": 11.055499999999999,
          "rss": 5940.0
        },
        "Previous": {
          "wall": 2.5631435,
          "cpu": 2.4450000000000003,
          "rss": 656.0
        }
      },
      "greek": {
        "SlopLang": {
          "wall": 3.596303,
          "cpu": 3.468,
          "rss": 756.0
        },
        "Blood": {
          "wall": 7.221112,
          "cpu": 6.987,
          "rss": 4728.0
        },
        "ripgrep": {
          "wall": 5.5567975,
          "cpu": 5.4239999999999995,
          "rss": 5942.0
        },
        "Previous": {
          "wall": 3.6896775,
          "cpu": 3.556,
          "rss": 760.0
        }
      },
      "update": {
        "SlopLang": {
          "wall": 1.8391985000000002,
          "cpu": 1.728,
          "rss": 756.0
        },
        "Blood": {
          "wall": 9.511432,
          "cpu": 9.327,
          "rss": 4646.0
        },
        "ripgrep": {
          "wall": 6.102297500000001,
          "cpu": 5.8725000000000005,
          "rss": 6092.0
        },
        "Previous": {
          "wall": 1.9775145,
          "cpu": 1.8375,
          "rss": 552.0
        }
      },
      "remote": {
        "SlopLang": {
          "wall": 1.2918755,
          "cpu": 1.1800000000000002,
          "rss": 760.0
        },
        "Blood": {
          "wall": 2.7323805,
          "cpu": 2.558,
          "rss": 4672.0
        },
        "ripgrep": {
          "wall": 5.298916,
          "cpu": 5.176,
          "rss": 5954.0
        },
        "Previous": {
          "wall": 2.715656,
          "cpu": 2.583,
          "rss": 548.0
        }
      },
      "queue": {
        "SlopLang": {
          "wall": 1.936269,
          "cpu": 1.8345,
          "rss": 554.0
        },
        "Blood": {
          "wall": 6.116467,
          "cpu": 5.939,
          "rss": 4674.0
        },
        "ripgrep": {
          "wall": 5.4531925,
          "cpu": 5.301,
          "rss": 5950.0
        },
        "Previous": {
          "wall": 2.0663210000000003,
          "cpu": 1.9900000000000002,
          "rss": 758.0
        }
      },
      "session": {
        "SlopLang": {
          "wall": 2.1341159999999997,
          "cpu": 2.0345,
          "rss": 548.0
        },
        "Blood": {
          "wall": 3.6699029999999997,
          "cpu": 3.519,
          "rss": 4670.0
        },
        "ripgrep": {
          "wall": 13.218433999999998,
          "cpu": 12.937000000000001,
          "rss": 5924.0
        },
        "Previous": {
          "wall": 2.9895804999999998,
          "cpu": 2.859,
          "rss": 556.0
        }
      },
      "cjk": {
        "SlopLang": {
          "wall": 1.501889,
          "cpu": 1.3495,
          "rss": 554.0
        },
        "Blood": {
          "wall": 2.8223725,
          "cpu": 2.6805000000000003,
          "rss": 4632.0
        },
        "ripgrep": {
          "wall": 2.561337,
          "cpu": 2.4370000000000003,
          "rss": 5564.0
        },
        "Previous": {
          "wall": 1.695932,
          "cpu": 1.589,
          "rss": 764.0
        }
      },
      "prefix": {
        "SlopLang": {
          "wall": 0.93774,
          "cpu": 0.8225,
          "rss": 554.0
        },
        "Blood": {
          "wall": 1.684688,
          "cpu": 1.5545,
          "rss": 4590.0
        },
        "ripgrep": {
          "wall": 4.8231355,
          "cpu": 4.655,
          "rss": 5922.0
        },
        "Previous": {
          "wall": 1.7137674999999999,
          "cpu": 1.5979999999999999,
          "rss": 556.0
        }
      },
      "sigma": {
        "SlopLang": {
          "wall": 1.1557395000000001,
          "cpu": 1.0535,
          "rss": 756.0
        },
        "Blood": {
          "wall": 232.421087,
          "cpu": 231.155,
          "rss": 4774.0
        },
        "ripgrep": {
          "wall": 7.246715,
          "cpu": 7.09,
          "rss": 5956.0
        },
        "Previous": {
          "wall": 1.1557695,
          "cpu": 1.0815000000000001,
          "rss": 656.0
        }
      },
      "period": {
        "SlopLang": {
          "wall": 1.8123595,
          "cpu": 1.692,
          "rss": 556.0
        },
        "Blood": {
          "wall": 46.364942,
          "cpu": 45.963,
          "rss": 4594.0
        },
        "ripgrep": {
          "wall": 4.374323,
          "cpu": 4.2135,
          "rss": 5702.0
        },
        "Previous": {
          "wall": 1.648323,
          "cpu": 1.557,
          "rss": 656.0
        }
      },
      "derive": {
        "SlopLang": {
          "wall": 13.0331875,
          "cpu": 12.6875,
          "rss": 762.0
        },
        "Blood": {
          "wall": 18.5592425,
          "cpu": 18.2985,
          "rss": 4620.0
        },
        "ripgrep": {
          "wall": 17.852012,
          "cpu": 17.5335,
          "rss": 5698.0
        },
        "Previous": {
          "wall": 16.5099405,
          "cpu": 16.0975,
          "rss": 756.0
        }
      },
      "config": {
        "SlopLang": {
          "wall": 13.2906695,
          "cpu": 13.041,
          "rss": 556.0
        },
        "Blood": {
          "wall": 15.690895000000001,
          "cpu": 15.405000000000001,
          "rss": 4630.0
        },
        "ripgrep": {
          "wall": 18.1163095,
          "cpu": 17.860999999999997,
          "rss": 5696.0
        },
        "Previous": {
          "wall": 16.671641,
          "cpu": 16.4055,
          "rss": 756.0
        }
      },
      "create": {
        "SlopLang": {
          "wall": 13.3335465,
          "cpu": 13.0805,
          "rss": 546.0
        },
        "Blood": {
          "wall": 38.6821085,
          "cpu": 38.316,
          "rss": 4632.0
        },
        "ripgrep": {
          "wall": 36.202166,
          "cpu": 35.907,
          "rss": 5944.0
        },
        "Previous": {
          "wall": 24.146232,
          "cpu": 23.8525,
          "rss": 554.0
        }
      },
      "compare": {
        "SlopLang": {
          "wall": 12.911204999999999,
          "cpu": 12.684999999999999,
          "rss": 758.0
        },
        "Blood": {
          "wall": 18.9776185,
          "cpu": 18.677,
          "rss": 4660.0
        },
        "ripgrep": {
          "wall": 30.096172000000003,
          "cpu": 29.7205,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 15.7885885,
          "cpu": 15.507,
          "rss": 556.0
        }
      },
      "code": {
        "SlopLang": {
          "wall": 13.2213545,
          "cpu": 12.940999999999999,
          "rss": 552.0
        },
        "Blood": {
          "wall": 18.744069500000002,
          "cpu": 18.430500000000002,
          "rss": 4674.0
        },
        "ripgrep": {
          "wall": 30.8094005,
          "cpu": 30.468,
          "rss": 5958.0
        },
        "Previous": {
          "wall": 14.5025605,
          "cpu": 14.162500000000001,
          "rss": 760.0
        }
      },
      "import": {
        "SlopLang": {
          "wall": 2.0568845,
          "cpu": 1.9465,
          "rss": 556.0
        },
        "Blood": {
          "wall": 2.7947255,
          "cpu": 2.6950000000000003,
          "rss": 4602.0
        },
        "ripgrep": {
          "wall": 6.059123,
          "cpu": 5.8995,
          "rss": 5696.0
        },
        "Previous": {
          "wall": 3.160463,
          "cpu": 3.043,
          "rss": 656.0
        }
      },
      "raise": {
        "SlopLang": {
          "wall": 2.189442,
          "cpu": 2.0854999999999997,
          "rss": 552.0
        },
        "Blood": {
          "wall": 3.295659,
          "cpu": 3.1605,
          "rss": 4630.0
        },
        "ripgrep": {
          "wall": 5.812707,
          "cpu": 5.638,
          "rss": 5938.0
        },
        "Previous": {
          "wall": 3.142792,
          "cpu": 3.0,
          "rss": 656.0
        }
      },
      "assert": {
        "SlopLang": {
          "wall": 2.855213,
          "cpu": 2.678,
          "rss": 756.0
        },
        "Blood": {
          "wall": 4.51066,
          "cpu": 4.3285,
          "rss": 4620.0
        },
        "ripgrep": {
          "wall": 6.862227,
          "cpu": 6.737500000000001,
          "rss": 5958.0
        },
        "Previous": {
          "wall": 3.9798,
          "cpu": 3.846,
          "rss": 764.0
        }
      },
      "process": {
        "SlopLang": {
          "wall": 2.042726,
          "cpu": 1.926,
          "rss": 656.0
        },
        "Blood": {
          "wall": 3.258315,
          "cpu": 3.1435,
          "rss": 4692.0
        },
        "ripgrep": {
          "wall": 5.8619275,
          "cpu": 5.7445,
          "rss": 5938.0
        },
        "Previous": {
          "wall": 2.5101325,
          "cpu": 2.3975,
          "rss": 764.0
        }
      },
      "target": {
        "SlopLang": {
          "wall": 1.8258869999999998,
          "cpu": 1.7415,
          "rss": 764.0
        },
        "Blood": {
          "wall": 2.764485,
          "cpu": 2.613,
          "rss": 4494.0
        },
        "ripgrep": {
          "wall": 3.401077,
          "cpu": 3.2605,
          "rss": 5694.0
        },
        "Previous": {
          "wall": 1.996217,
          "cpu": 1.899,
          "rss": 764.0
        }
      },
      "result": {
        "SlopLang": {
          "wall": 2.115798,
          "cpu": 2.0185,
          "rss": 554.0
        },
        "Blood": {
          "wall": 3.3150235,
          "cpu": 3.1915,
          "rss": 4634.0
        },
        "ripgrep": {
          "wall": 6.362993,
          "cpu": 6.21,
          "rss": 5952.0
        },
        "Previous": {
          "wall": 3.330974,
          "cpu": 3.168,
          "rss": 556.0
        }
      }
    },
    "detail": {
      "vienna": {
        "count": 348,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.48044382153068266,
          0.5342496191262182
        ],
        "cpu": [
          0.46835731716674006,
          0.5188655499158515
        ],
        "rss": [
          0.12140927597957919,
          0.15577603504706125
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "Stra\u00dfe gesperrt in Wien",
        "reserved": false
      },
      "report": {
        "count": 364,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.42973908293375523,
          0.5882951286303145
        ],
        "cpu": [
          0.4682447800725863,
          0.5233746155608632
        ],
        "rss": [
          0.1250554708881466,
          0.15598146999876153
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "SERVICE DE V\u00c9RIFICATION TERMIN\u00c9",
        "reserved": false
      },
      "greek": {
        "count": 348,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4775624471582862,
          0.5239346988177266
        ],
        "cpu": [
          0.4756452348467654,
          0.5176823130732305
        ],
        "rss": [
          0.12171324663934016,
          0.15357690790267603
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u039a\u03b1\u03c4\u03b1\u03b3\u03c1\u03b1\u03c6\u03ae \u03bf\u03bb\u03bf\u03ba\u03bb\u03b7\u03c1\u03ce\u03b8\u03b7\u03ba\u03b5",
        "reserved": false
      },
      "update": {
        "count": 379,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.18320999072358174,
          0.20475678073202824
        ],
        "cpu": [
          0.17593697650667137,
          0.19540074179791464
        ],
        "rss": [
          0.1209281408818085,
          0.15575948598919584
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u0421\u0415\u0420\u0412\u0418\u0421 \u041e\u0411\u041d\u041e\u0412\u041b\u0415\u041d\u0418\u042f \u0414\u0410\u041d\u041d\u042b\u0425",
        "reserved": false
      },
      "remote": {
        "count": 374,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3603902297532147,
          0.5098524618648265
        ],
        "cpu": [
          0.4304738682938472,
          0.4921969922207783
        ],
        "rss": [
          0.12236189384231247,
          0.15670905970602797
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "Transport to \ud801\udc00eseret via \u212aelvin",
        "reserved": false
      },
      "queue": {
        "count": 344,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.28447831549276203,
          0.3312428916564171
        ],
        "cpu": [
          0.2900520478119587,
          0.32272515881432723
        ],
        "rss": [
          0.11884848053782114,
          0.15068813505255085
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "queue size exceeds 25 \u00b5m limit",
        "reserved": false
      },
      "session": {
        "count": 371,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.554288299925856,
          0.6780233882697909
        ],
        "cpu": [
          0.570053520088044,
          0.601269407171906
        ],
        "rss": [
          0.11809973186091652,
          0.14967033397912272
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "session opened for user",
        "reserved": false
      },
      "cjk": {
        "count": 337,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4960135800153755,
          0.5574055961045469
        ],
        "cpu": [
          0.4880613355383864,
          0.5393871885818233
        ],
        "rss": [
          0.12241310647597506,
          0.15221261940051012
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u51e6\u7406\u5b8c\u4e86 \u30ed\u30b0\u30d5\u30a1\u30a4\u30eb\u306e\u4fdd\u5b58\u5148\u306f\u6771\u4eac",
        "reserved": false
      },
      "prefix": {
        "count": 62,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.49996349904728227,
          0.6090532560950194
        ],
        "cpu": [
          0.5118504648521153,
          0.5732611523585841
        ],
        "rss": [
          0.12160234839697524,
          0.15557967845009193
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaab",
        "reserved": false
      },
      "sigma": {
        "count": 58,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.004680108254605181,
          0.005213619479245742
        ],
        "cpu": [
          0.004340807350500914,
          0.004798211634836547
        ],
        "rss": [
          0.12308916734107833,
          0.15340769289429163
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u00b5",
        "reserved": false
      },
      "period": {
        "count": 57,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.03670986376275265,
          0.04225596320973039
        ],
        "cpu": [
          0.03479569298491008,
          0.03826422696837129
        ],
        "rss": [
          0.1221499080036468,
          0.1525876760230202
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "ababababababababababababababababababababababababababababababababaaba",
        "reserved": false
      },
      "derive": {
        "count": 628,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6859173771438931,
          0.720366052323963
        ],
        "cpu": [
          0.6782966399523801,
          0.7093037290681806
        ],
        "rss": [
          0.12803018464619242,
          0.16290182722223567
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "#[DERIVE(DEBUG, CLONE",
        "reserved": false
      },
      "config": {
        "count": 1312,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8121306224437179,
          0.8579984212708625
        ],
        "cpu": [
          0.8243389594001161,
          0.8591885650896505
        ],
        "rss": [
          0.1211910855794988,
          0.15152056739304248
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "#[cfg(target_arch = \"",
        "reserved": false
      },
      "create": {
        "count": 142,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.33677165596376485,
          0.3520127538158165
        ],
        "cpu": [
          0.33468430251792225,
          0.34935961731400633
        ],
        "rss": [
          0.11865310240274364,
          0.148878227195945
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "pub con\u017ft fn new(",
        "reserved": false
      },
      "compare": {
        "count": 15,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.665627811008453,
          0.6977795291135315
        ],
        "cpu": [
          0.661254484246087,
          0.694216061124074
        ],
        "rss": [
          0.12669184472346495,
          0.15761575142005507
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "Some(Ordering::Less)",
        "reserved": false
      },
      "code": {
        "count": 245,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6644776149225984,
          0.7252721470329785
        ],
        "cpu": [
          0.6844350939385405,
          0.7209903992938835
        ],
        "rss": [
          0.11931191070925919,
          0.1463329732648446
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "https://github.com/rust-lang/rust",
        "reserved": false
      },
      "import": {
        "count": 514,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.663160767997721,
          0.7563032168972542
        ],
        "cpu": [
          0.66915391976946,
          0.7500065777858824
        ],
        "rss": [
          0.1233834260157351,
          0.156048981204664
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "FROM PATHLIB IMPORT PATH",
        "reserved": true
      },
      "raise": {
        "count": 579,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.6404716798885606,
          0.7713708013938794
        ],
        "cpu": [
          0.6309261826962583,
          0.7053484509707074
        ],
        "rss": [
          0.1173535802063709,
          0.14864014155277128
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "raise ValueError(",
        "reserved": true
      },
      "assert": {
        "count": 3445,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.5981881092801152,
          0.7216553751639423
        ],
        "cpu": [
          0.5939646650575124,
          0.660257907319599
        ],
        "rss": [
          0.12486742205100444,
          0.1568887707629012
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "\u017felf.assertEqual(",
        "reserved": true
      },
      "process": {
        "count": 7,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5417789914263977,
          0.648696019450074
        ],
        "cpu": [
          0.5592863955609653,
          0.6419365937947344
        ],
        "rss": [
          0.12310949648334786,
          0.1536945521585147
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "subprocess.run([str(",
        "reserved": true
      },
      "target": {
        "count": 7,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6106635753479573,
          0.702090030208331
        ],
        "cpu": [
          0.6008666650776195,
          0.6937673939578273
        ],
        "rss": [
          0.13015644348287825,
          0.16493899444842508
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "--TARGET AARCH64 --",
        "reserved": true
      },
      "result": {
        "count": 22,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.596058744852218,
          0.7591416431337493
        ],
        "cpu": [
          0.5891511364095053,
          0.6789573357421589
        ],
        "rss": [
          0.11816958856122044,
          0.14945509730038464
        ],
        "rows": 245208,
        "bytes": 10260125,
        "pattern": "return subprocess.run",
        "reserved": true
      }
    }
  },
  "bloodPhrases": {
    "scores": {
      "vienna": {
        "SlopLang": {
          "wall": 2.401034,
          "cpu": 2.2775,
          "rss": 756.0
        },
        "Blood": {
          "wall": 3.244059,
          "cpu": 3.127,
          "rss": 4672.0
        },
        "ripgrep": {
          "wall": 5.0223005,
          "cpu": 4.832000000000001,
          "rss": 5950.0
        },
        "Previous": {
          "wall": 33.6606045,
          "cpu": 33.352000000000004,
          "rss": 552.0
        }
      },
      "report": {
        "SlopLang": {
          "wall": 2.478094,
          "cpu": 2.367,
          "rss": 758.0
        },
        "Blood": {
          "wall": 3.260623,
          "cpu": 3.163,
          "rss": 4670.0
        },
        "ripgrep": {
          "wall": 10.36334,
          "cpu": 10.1285,
          "rss": 5948.0
        },
        "Previous": {
          "wall": 39.288881,
          "cpu": 38.9555,
          "rss": 756.0
        }
      },
      "greek": {
        "SlopLang": {
          "wall": 3.4278399999999998,
          "cpu": 3.315,
          "rss": 760.0
        },
        "Blood": {
          "wall": 6.469499000000001,
          "cpu": 6.3265,
          "rss": 4724.0
        },
        "ripgrep": {
          "wall": 5.254758,
          "cpu": 5.086,
          "rss": 5952.0
        },
        "Previous": {
          "wall": 3.6860195,
          "cpu": 3.546,
          "rss": 548.0
        }
      },
      "update": {
        "SlopLang": {
          "wall": 1.9346999999999999,
          "cpu": 1.846,
          "rss": 656.0
        },
        "Blood": {
          "wall": 8.6706945,
          "cpu": 8.503499999999999,
          "rss": 4658.0
        },
        "ripgrep": {
          "wall": 5.6962685,
          "cpu": 5.548500000000001,
          "rss": 6100.0
        },
        "Previous": {
          "wall": 4.8622795,
          "cpu": 4.725,
          "rss": 760.0
        }
      },
      "remote": {
        "SlopLang": {
          "wall": 2.5995225,
          "cpu": 2.4835000000000003,
          "rss": 760.0
        },
        "Blood": {
          "wall": 2.6804045,
          "cpu": 2.576,
          "rss": 4638.0
        },
        "ripgrep": {
          "wall": 5.2329015,
          "cpu": 5.1135,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 17.0867095,
          "cpu": 16.84,
          "rss": 760.0
        }
      },
      "queue": {
        "SlopLang": {
          "wall": 2.0514865,
          "cpu": 1.9325,
          "rss": 550.0
        },
        "Blood": {
          "wall": 5.633672000000001,
          "cpu": 5.4945,
          "rss": 4712.0
        },
        "ripgrep": {
          "wall": 5.2087185,
          "cpu": 5.0525,
          "rss": 5960.0
        },
        "Previous": {
          "wall": 3.6298165,
          "cpu": 3.5275,
          "rss": 760.0
        }
      },
      "session": {
        "SlopLang": {
          "wall": 2.952686,
          "cpu": 2.833,
          "rss": 764.0
        },
        "Blood": {
          "wall": 3.5771995,
          "cpu": 3.4364999999999997,
          "rss": 4690.0
        },
        "ripgrep": {
          "wall": 11.8666375,
          "cpu": 11.625,
          "rss": 5926.0
        },
        "Previous": {
          "wall": 36.2791255,
          "cpu": 35.98350000000001,
          "rss": 554.0
        }
      },
      "cjk": {
        "SlopLang": {
          "wall": 1.6943085,
          "cpu": 1.605,
          "rss": 764.0
        },
        "Blood": {
          "wall": 2.7952795,
          "cpu": 2.6725000000000003,
          "rss": 4660.0
        },
        "ripgrep": {
          "wall": 2.6621775000000003,
          "cpu": 2.5365,
          "rss": 5624.0
        },
        "Previous": {
          "wall": 4.738415,
          "cpu": 4.5815,
          "rss": 552.0
        }
      },
      "prefix": {
        "SlopLang": {
          "wall": 1.6286775,
          "cpu": 1.5255,
          "rss": 552.0
        },
        "Blood": {
          "wall": 1.581674,
          "cpu": 1.479,
          "rss": 4630.0
        },
        "ripgrep": {
          "wall": 4.4183354999999995,
          "cpu": 4.2745,
          "rss": 5952.0
        },
        "Previous": {
          "wall": 28.883695000000003,
          "cpu": 28.5975,
          "rss": 556.0
        }
      },
      "sigma": {
        "SlopLang": {
          "wall": 1.197663,
          "cpu": 1.101,
          "rss": 758.0
        },
        "Blood": {
          "wall": 208.4225915,
          "cpu": 207.675,
          "rss": 4704.0
        },
        "ripgrep": {
          "wall": 6.7470165,
          "cpu": 6.577999999999999,
          "rss": 5952.0
        },
        "Previous": {
          "wall": 14.346457999999998,
          "cpu": 14.115,
          "rss": 548.0
        }
      },
      "period": {
        "SlopLang": {
          "wall": 1.5888244999999999,
          "cpu": 1.4765000000000001,
          "rss": 656.0
        },
        "Blood": {
          "wall": 41.5369995,
          "cpu": 41.204,
          "rss": 4624.0
        },
        "ripgrep": {
          "wall": 4.145343,
          "cpu": 4.0075,
          "rss": 5834.0
        },
        "Previous": {
          "wall": 21.726276499999997,
          "cpu": 21.429000000000002,
          "rss": 556.0
        }
      },
      "derive": {
        "SlopLang": {
          "wall": 15.67538,
          "cpu": 15.4055,
          "rss": 656.0
        },
        "Blood": {
          "wall": 17.693016,
          "cpu": 17.432499999999997,
          "rss": 4630.0
        },
        "ripgrep": {
          "wall": 17.1284185,
          "cpu": 16.871000000000002,
          "rss": 5674.0
        },
        "Previous": {
          "wall": 25.6753195,
          "cpu": 25.3525,
          "rss": 556.0
        }
      },
      "config": {
        "SlopLang": {
          "wall": 16.101799999999997,
          "cpu": 15.797,
          "rss": 550.0
        },
        "Blood": {
          "wall": 15.0600205,
          "cpu": 14.777,
          "rss": 4588.0
        },
        "ripgrep": {
          "wall": 17.241531000000002,
          "cpu": 16.9185,
          "rss": 5692.0
        },
        "Previous": {
          "wall": 27.1038085,
          "cpu": 26.761,
          "rss": 760.0
        }
      },
      "create": {
        "SlopLang": {
          "wall": 22.7140225,
          "cpu": 22.4045,
          "rss": 556.0
        },
        "Blood": {
          "wall": 35.9196225,
          "cpu": 35.535,
          "rss": 4654.0
        },
        "ripgrep": {
          "wall": 33.636424000000005,
          "cpu": 33.25,
          "rss": 5950.0
        },
        "Previous": {
          "wall": 78.5245875,
          "cpu": 78.04849999999999,
          "rss": 758.0
        }
      },
      "compare": {
        "SlopLang": {
          "wall": 15.0833955,
          "cpu": 14.843,
          "rss": 552.0
        },
        "Blood": {
          "wall": 17.963501,
          "cpu": 17.7015,
          "rss": 4644.0
        },
        "ripgrep": {
          "wall": 28.043793,
          "cpu": 27.674,
          "rss": 5932.0
        },
        "Previous": {
          "wall": 146.4470185,
          "cpu": 145.873,
          "rss": 550.0
        }
      },
      "code": {
        "SlopLang": {
          "wall": 14.040244,
          "cpu": 13.7365,
          "rss": 552.0
        },
        "Blood": {
          "wall": 17.830283,
          "cpu": 17.573,
          "rss": 4646.0
        },
        "ripgrep": {
          "wall": 29.056919999999998,
          "cpu": 28.683999999999997,
          "rss": 5934.0
        },
        "Previous": {
          "wall": 52.340357,
          "cpu": 51.9345,
          "rss": 764.0
        }
      }
    },
    "detail": {
      "vienna": {
        "count": 348,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6694797949087203,
          0.7703987400709863
        ],
        "cpu": [
          0.7145472604803215,
          0.7573724254449659
        ],
        "rss": [
          0.1215295030529792,
          0.1590860318376886
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "Stra\u00dfe gesperrt in Wien"
      },
      "report": {
        "count": 364,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7352433701321419,
          0.9006823807583512
        ],
        "cpu": [
          0.7287408101344628,
          0.7801422703058319
        ],
        "rss": [
          0.12279807742531991,
          0.1558878836574935
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "SERVICE DE V\u00c9RIFICATION TERMIN\u00c9"
      },
      "greek": {
        "count": 348,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5133949221651913,
          0.5462240116380622
        ],
        "cpu": [
          0.5065253708270506,
          0.5415069949896641
        ],
        "rss": [
          0.1225358680826989,
          0.1537868578273501
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u039a\u03b1\u03c4\u03b1\u03b3\u03c1\u03b1\u03c6\u03ae \u03bf\u03bb\u03bf\u03ba\u03bb\u03b7\u03c1\u03ce\u03b8\u03b7\u03ba\u03b5"
      },
      "update": {
        "count": 379,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.21006373192357214,
          0.22739693370600236
        ],
        "cpu": [
          0.2044444653463357,
          0.22027884242603016
        ],
        "rss": [
          0.12340399710261467,
          0.15566262760594654
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u0421\u0415\u0420\u0412\u0418\u0421 \u041e\u0411\u041d\u041e\u0412\u041b\u0415\u041d\u0418\u042f \u0414\u0410\u041d\u041d\u042b\u0425"
      },
      "remote": {
        "count": 374,
        "rounds": 30,
        "sooner": 23,
        "wall": [
          0.9467858699493312,
          1.0050615360033965
        ],
        "cpu": [
          0.944388388050832,
          1.0019026839877745
        ],
        "rss": [
          0.12528334475562164,
          0.1548561997091143
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "Transport to \ud801\udc00eseret via \u212aelvin"
      },
      "queue": {
        "count": 344,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3517338332372409,
          0.4301251190792156
        ],
        "cpu": [
          0.3389461954411933,
          0.35617204006305603
        ],
        "rss": [
          0.11742967915116685,
          0.14626391405051486
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "queue size exceeds 25 \u00b5m limit"
      },
      "session": {
        "count": 371,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8083813784464488,
          0.8430648135910801
        ],
        "cpu": [
          0.8071094877478796,
          0.836069584951343
        ],
        "rss": [
          0.12680375801635196,
          0.15854107754427343
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "session opened for user"
      },
      "cjk": {
        "count": 337,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.575906040913662,
          0.627618429070514
        ],
        "cpu": [
          0.5680126901841973,
          0.6188150864288149
        ],
        "rss": [
          0.1269268113031047,
          0.1591967979772644
        ],
        "rows": 90000,
        "bytes": 7155158,
        "pattern": "\u51e6\u7406\u5b8c\u4e86 \u30ed\u30b0\u30d5\u30a1\u30a4\u30eb\u306e\u4fdd\u5b58\u5148\u306f\u6771\u4eac"
      },
      "prefix": {
        "count": 62,
        "rounds": 30,
        "sooner": 5,
        "wall": [
          0.9378843836541382,
          1.080587974242329
        ],
        "cpu": [
          1.0080306664218828,
          1.0934401782625793
        ],
        "rss": [
          0.11822105344895607,
          0.1497008543772055
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaab"
      },
      "sigma": {
        "count": 58,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.005392147420480124,
          0.005752880799861545
        ],
        "cpu": [
          0.004976312088531996,
          0.005349487290271672
        ],
        "rss": [
          0.12660399046327755,
          0.1552788621599928
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u03c3\u00b5"
      },
      "period": {
        "count": 57,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.0361251471713666,
          0.038499291370393325
        ],
        "cpu": [
          0.03428217727770485,
          0.03658072122172147
        ],
        "rss": [
          0.1236115587117071,
          0.1560638971037069
        ],
        "rows": 12288,
        "bytes": 3186688,
        "pattern": "ababababababababababababababababababababababababababababababababaaba"
      },
      "derive": {
        "count": 628,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8720194721289397,
          0.8943560687244643
        ],
        "cpu": [
          0.8718437372128763,
          0.8951813265383991
        ],
        "rss": [
          0.12576675440463167,
          0.1553394360751708
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "#[DERIVE(DEBUG, CLONE"
      },
      "config": {
        "count": 1312,
        "rounds": 30,
        "sooner": 1,
        "wall": [
          1.057288613226303,
          1.1164651565817751
        ],
        "cpu": [
          1.0646824279327123,
          1.1049067755673636
        ],
        "rss": [
          0.12054054894752728,
          0.14888310446117914
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "#[cfg(target_arch = \""
      },
      "create": {
        "count": 142,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6237767891122923,
          0.6504142227595268
        ],
        "cpu": [
          0.6218019729226121,
          0.6502796069429122
        ],
        "rss": [
          0.12140977579377585,
          0.1528679507612099
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "pub con\u017ft fn new("
      },
      "compare": {
        "count": 15,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8115504987785277,
          0.8603567599578034
        ],
        "cpu": [
          0.8099240756993817,
          0.8577983237252265
        ],
        "rss": [
          0.11880238747312197,
          0.150767218207062
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "Some(Ordering::Less)"
      },
      "code": {
        "count": 245,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7640882931468096,
          0.7969961390241356
        ],
        "cpu": [
          0.7620948739674561,
          0.7957111577096843
        ],
        "rss": [
          0.11795763219040681,
          0.14516243456865205
        ],
        "rows": 2118903,
        "bytes": 73000322,
        "pattern": "https://github.com/rust-lang/rust"
      }
    }
  },
  "bloodFolding": {
    "scores": {
      "kelvin": {
        "SlopLang": {
          "wall": 3.171691,
          "cpu": 3.0585,
          "rss": 552.0
        },
        "Blood": {
          "wall": 4.0375695,
          "cpu": 3.8890000000000002,
          "rss": 4688.0
        },
        "ripgrep": {
          "wall": 5.4441690000000005,
          "cpu": 5.281000000000001,
          "rss": 5936.0
        }
      },
      "sigma": {
        "SlopLang": {
          "wall": 2.3173935,
          "cpu": 2.1845,
          "rss": 552.0
        },
        "Blood": {
          "wall": 6.223952499999999,
          "cpu": 6.091,
          "rss": 4724.0
        },
        "ripgrep": {
          "wall": 5.2916215,
          "cpu": 5.1525,
          "rss": 5940.0
        }
      },
      "street": {
        "SlopLang": {
          "wall": 2.4335415,
          "cpu": 2.3105,
          "rss": 548.0
        },
        "Blood": {
          "wall": 4.449066999999999,
          "cpu": 4.311,
          "rss": 4634.0
        },
        "ripgrep": {
          "wall": 5.3948865,
          "cpu": 5.247,
          "rss": 5932.0
        }
      },
      "data": {
        "SlopLang": {
          "wall": 2.363255,
          "cpu": 2.223,
          "rss": 552.0
        },
        "Blood": {
          "wall": 14.7689115,
          "cpu": 14.545,
          "rss": 4684.0
        },
        "ripgrep": {
          "wall": 5.6423585,
          "cpu": 5.519500000000001,
          "rss": 5942.0
        }
      },
      "angstrom": {
        "SlopLang": {
          "wall": 2.628534,
          "cpu": 2.5415,
          "rss": 760.0
        },
        "Blood": {
          "wall": 3.4945630000000003,
          "cpu": 3.3884999999999996,
          "rss": 4740.0
        },
        "ripgrep": {
          "wall": 5.513919,
          "cpu": 5.367,
          "rss": 5920.0
        }
      },
      "micro": {
        "SlopLang": {
          "wall": 3.8861035,
          "cpu": 3.764,
          "rss": 656.0
        },
        "Blood": {
          "wall": 6.3548165,
          "cpu": 6.231,
          "rss": 4740.0
        },
        "ripgrep": {
          "wall": 4.421037500000001,
          "cpu": 4.2620000000000005,
          "rss": 5688.0
        }
      },
      "deseret": {
        "SlopLang": {
          "wall": 2.482329,
          "cpu": 2.3775,
          "rss": 756.0
        },
        "Blood": {
          "wall": 6.401111500000001,
          "cpu": 6.2115,
          "rss": 4722.0
        },
        "ripgrep": {
          "wall": 5.312794,
          "cpu": 5.1725,
          "rss": 5996.0
        }
      },
      "tokyo": {
        "SlopLang": {
          "wall": 2.1175305,
          "cpu": 1.971,
          "rss": 756.0
        },
        "Blood": {
          "wall": 2.7887725,
          "cpu": 2.6494999999999997,
          "rss": 4644.0
        },
        "ripgrep": {
          "wall": 2.9852175,
          "cpu": 2.8335,
          "rss": 5636.0
        }
      },
      "sharp": {
        "SlopLang": {
          "wall": 2.386116,
          "cpu": 2.2809999999999997,
          "rss": 552.0
        },
        "Blood": {
          "wall": 4.350206,
          "cpu": 4.2305,
          "rss": 4628.0
        },
        "ripgrep": {
          "wall": 3.766478,
          "cpu": 3.623,
          "rss": 5684.0
        }
      },
      "status": {
        "SlopLang": {
          "wall": 4.2762305,
          "cpu": 4.137499999999999,
          "rss": 550.0
        },
        "Blood": {
          "wall": 5.570379,
          "cpu": 5.2575,
          "rss": 4642.0
        },
        "ripgrep": {
          "wall": 6.920393000000001,
          "cpu": 6.779,
          "rss": 5958.0
        }
      },
      "umlaut": {
        "SlopLang": {
          "wall": 2.255229,
          "cpu": 2.1425,
          "rss": 656.0
        },
        "Blood": {
          "wall": 2.8047425,
          "cpu": 2.6980000000000004,
          "rss": 4648.0
        },
        "ripgrep": {
          "wall": 3.7382955,
          "cpu": 3.5955,
          "rss": 5682.0
        }
      },
      "delta": {
        "SlopLang": {
          "wall": 2.30237,
          "cpu": 2.1805,
          "rss": 756.0
        },
        "Blood": {
          "wall": 6.2998965,
          "cpu": 6.1205,
          "rss": 4690.0
        },
        "ripgrep": {
          "wall": 5.3738125,
          "cpu": 5.218,
          "rss": 5964.0
        }
      },
      "table": {
        "SlopLang": {
          "wall": 2.3759835000000002,
          "cpu": 2.259,
          "rss": 556.0
        },
        "Blood": {
          "wall": 2.8230645,
          "cpu": 2.707,
          "rss": 4674.0
        },
        "ripgrep": {
          "wall": 5.31483,
          "cpu": 5.16,
          "rss": 5928.0
        }
      },
      "element": {
        "SlopLang": {
          "wall": 2.5061655,
          "cpu": 2.372,
          "rss": 656.0
        },
        "Blood": {
          "wall": 2.7607720000000002,
          "cpu": 2.6395,
          "rss": 4688.0
        },
        "ripgrep": {
          "wall": 5.367751,
          "cpu": 5.218,
          "rss": 6082.0
        }
      },
      "omega": {
        "SlopLang": {
          "wall": 2.6404335000000003,
          "cpu": 2.5534999999999997,
          "rss": 550.0
        },
        "Blood": {
          "wall": 4.136540999999999,
          "cpu": 3.9944999999999995,
          "rss": 4696.0
        },
        "ripgrep": {
          "wall": 5.2575994999999995,
          "cpu": 5.1265,
          "rss": 5944.0
        }
      }
    },
    "detail": {
      "kelvin": {
        "count": 249,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7650415040887606,
          0.8100464325581272
        ],
        "cpu": [
          0.7633826238582888,
          0.8048348621732544
        ],
        "rss": [
          0.11817585928730795,
          0.1478364874933001
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "KELVIN"
      },
      "sigma": {
        "count": 253,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.35552265030537056,
          0.4822612712211145
        ],
        "cpu": [
          0.34438024214130447,
          0.3658436166875654
        ],
        "rss": [
          0.11643713698601711,
          0.14641525643774558
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u03a3\u03af\u03b3\u03bc\u03b1"
      },
      "street": {
        "count": 242,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4838408026754949,
          0.5672284178431197
        ],
        "cpu": [
          0.5204529505136684,
          0.556428893075934
        ],
        "rss": [
          0.11704667757731745,
          0.14292364240982205
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "Stra\u00dfe"
      },
      "data": {
        "count": 216,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.15405843776504471,
          0.16685483798769965
        ],
        "cpu": [
          0.1488190973533869,
          0.15924389827634022
        ],
        "rss": [
          0.11832865494441394,
          0.14741545526686614
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u0434\u0430\u043d\u043d\u044b\u0435"
      },
      "angstrom": {
        "count": 281,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7158506213814225,
          0.7769385020540923
        ],
        "cpu": [
          0.7283992580437164,
          0.7714638764945315
        ],
        "rss": [
          0.12601133708116455,
          0.15385081443787332
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u00c5NGSTR\u00d6M"
      },
      "micro": {
        "count": 237,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5528347890655049,
          0.6218727066844879
        ],
        "cpu": [
          0.5432040843891983,
          0.6122299330469386
        ],
        "rss": [
          0.11907001114816881,
          0.15056966349449644
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u00b5m"
      },
      "deseret": {
        "count": 235,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.37152946637459283,
          0.4319591507109747
        ],
        "cpu": [
          0.36178011728449766,
          0.4082839903600797
        ],
        "rss": [
          0.12048484927604307,
          0.15014671724785866
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\ud801\udc00emo"
      },
      "tokyo": {
        "count": 258,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7081158687818335,
          0.759504976812317
        ],
        "cpu": [
          0.7157584540610196,
          0.7561914138453273
        ],
        "rss": [
          0.12528569925155297,
          0.15609717297379916
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u6771\u4eac"
      },
      "sharp": {
        "count": 516,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5105944413475466,
          0.5682120957214035
        ],
        "cpu": [
          0.5267652022424831,
          0.5588811884206699
        ],
        "rss": [
          0.12091218254724576,
          0.14874434765752195
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u1e9e"
      },
      "status": {
        "count": 11287,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.719576501951928,
          0.8289796214085282
        ],
        "cpu": [
          0.7720795911973555,
          0.816968200453025
        ],
        "rss": [
          0.12008196139789808,
          0.15200738267190106
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u017ftatus"
      },
      "umlaut": {
        "count": 250,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7444549449488856,
          0.8219008101940101
        ],
        "cpu": [
          0.7578075557591284,
          0.8156412367824638
        ],
        "rss": [
          0.12388364067424218,
          0.1542472501019838
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u00c4"
      },
      "delta": {
        "count": 232,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3364980580303328,
          0.3723660336235328
        ],
        "cpu": [
          0.3294251416395065,
          0.360545323510873
        ],
        "rss": [
          0.12349137048051217,
          0.1528518564401089
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u0394\u0395\u039b\u03a4\u0391"
      },
      "table": {
        "count": 238,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8005435184596936,
          0.8683381965780934
        ],
        "cpu": [
          0.7939673188971321,
          0.8596546963344247
        ],
        "rss": [
          0.11935738995731193,
          0.15092898725892742
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "t\u00e1bla"
      },
      "element": {
        "count": 242,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8690729362841993,
          0.935813359159336
        ],
        "cpu": [
          0.8642503662381787,
          0.9247167898784934
        ],
        "rss": [
          0.12224449631691028,
          0.152366397839098
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u00e9l\u00e9ment"
      },
      "omega": {
        "count": 248,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6142056990663152,
          0.652880940968569
        ],
        "cpu": [
          0.6115457569602042,
          0.6467729767469509
        ],
        "rss": [
          0.11690327750394623,
          0.14378896858141924
        ],
        "rows": 115000,
        "bytes": 9741794,
        "pattern": "\u03a9mega"
      }
    }
  },
  "bloodGuards": {
    "scores": {
      "scope": {
        "SlopLang": {
          "wall": 42.545293,
          "cpu": 42.2345,
          "rss": 830.0
        },
        "Blood": {
          "wall": 177.123672,
          "cpu": 175.98399999999998,
          "rss": 7626.0
        },
        "ripgrep": {
          "wall": 207.3318055,
          "cpu": 206.553,
          "rss": 7800.0
        }
      },
      "call": {
        "SlopLang": {
          "wall": 42.890677499999995,
          "cpu": 42.564,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 72.13812050000001,
          "cpu": 71.725,
          "rss": 7790.0
        },
        "ripgrep": {
          "wall": 230.05634149999997,
          "cpu": 229.1495,
          "rss": 7808.0
        }
      },
      "equality": {
        "SlopLang": {
          "wall": 29.1792865,
          "cpu": 28.9,
          "rss": 832.0
        },
        "Blood": {
          "wall": 34.654613499999996,
          "cpu": 34.356,
          "rss": 7618.0
        },
        "ripgrep": {
          "wall": 409.88725750000003,
          "cpu": 408.58799999999997,
          "rss": 7606.0
        }
      },
      "assignment": {
        "SlopLang": {
          "wall": 52.809302,
          "cpu": 52.4475,
          "rss": 832.0
        },
        "Blood": {
          "wall": 139.847399,
          "cpu": 138.723,
          "rss": 7846.0
        },
        "ripgrep": {
          "wall": 333.7652645,
          "cpu": 332.61850000000004,
          "rss": 7792.0
        }
      },
      "space": {
        "SlopLang": {
          "wall": 269.952182,
          "cpu": 268.3245,
          "rss": 832.0
        },
        "Blood": {
          "wall": 1215.0459565,
          "cpu": 1211.8249999999998,
          "rss": 7738.0
        },
        "ripgrep": {
          "wall": 361.081004,
          "cpu": 359.951,
          "rss": 7804.0
        }
      },
      "field": {
        "SlopLang": {
          "wall": 52.6008825,
          "cpu": 52.28,
          "rss": 836.0
        },
        "Blood": {
          "wall": 110.2888475,
          "cpu": 109.7875,
          "rss": 7606.0
        },
        "ripgrep": {
          "wall": 410.692302,
          "cpu": 409.5635,
          "rss": 7672.0
        }
      },
      "path": {
        "SlopLang": {
          "wall": 60.2817015,
          "cpu": 59.936,
          "rss": 840.0
        },
        "Blood": {
          "wall": 77.51407449999999,
          "cpu": 76.985,
          "rss": 7606.0
        },
        "ripgrep": {
          "wall": 170.1788955,
          "cpu": 169.5075,
          "rss": 7800.0
        }
      },
      "range": {
        "SlopLang": {
          "wall": 27.561961,
          "cpu": 27.299,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 35.8400755,
          "cpu": 35.5055,
          "rss": 7756.0
        },
        "ripgrep": {
          "wall": 168.096541,
          "cpu": 167.345,
          "rss": 7668.0
        }
      },
      "member": {
        "SlopLang": {
          "wall": 57.802797999999996,
          "cpu": 57.412,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 228.5825695,
          "cpu": 227.2335,
          "rss": 8018.0
        },
        "ripgrep": {
          "wall": 247.07454,
          "cpu": 246.04700000000003,
          "rss": 7612.0
        }
      },
      "letters": {
        "SlopLang": {
          "wall": 263.240103,
          "cpu": 262.45500000000004,
          "rss": 836.0
        },
        "Blood": {
          "wall": 1062.8820945,
          "cpu": 1059.4695000000002,
          "rss": 7756.0
        },
        "ripgrep": {
          "wall": 317.66990699999997,
          "cpu": 316.6085,
          "rss": 7784.0
        }
      },
      "colon": {
        "SlopLang": {
          "wall": 46.2894895,
          "cpu": 46.025999999999996,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 285.762854,
          "cpu": 284.078,
          "rss": 7882.0
        },
        "ripgrep": {
          "wall": 254.5605305,
          "cpu": 253.684,
          "rss": 7788.0
        }
      },
      "hyphen": {
        "SlopLang": {
          "wall": 45.094028,
          "cpu": 44.736,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 550.4187055,
          "cpu": 547.0315,
          "rss": 7856.0
        },
        "ripgrep": {
          "wall": 224.08544899999998,
          "cpu": 223.368,
          "rss": 7764.0
        }
      },
      "same": {
        "SlopLang": {
          "wall": 28.906484,
          "cpu": 28.6415,
          "rss": 832.0
        },
        "Blood": {
          "wall": 35.9359615,
          "cpu": 35.638,
          "rss": 7576.0
        },
        "ripgrep": {
          "wall": 328.9401005,
          "cpu": 327.93449999999996,
          "rss": 7648.0
        }
      },
      "scoped": {
        "SlopLang": {
          "wall": 46.56027,
          "cpu": 46.227,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 282.2818545,
          "cpu": 280.9075,
          "rss": 7586.0
        },
        "ripgrep": {
          "wall": 272.49400449999996,
          "cpu": 271.353,
          "rss": 7820.0
        }
      },
      "struct": {
        "SlopLang": {
          "wall": 56.6524445,
          "cpu": 56.3195,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 103.814763,
          "cpu": 103.3075,
          "rss": 7604.0
        },
        "ripgrep": {
          "wall": 333.249503,
          "cpu": 332.24649999999997,
          "rss": 7632.0
        }
      }
    },
    "detail": {
      "scope": {
        "count": 1162,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.21904902747731497,
          0.24547573642925413
        ],
        "cpu": [
          0.23639360360709538,
          0.24464968136150114
        ],
        "rss": [
          0.10921322671198065,
          0.12834247544109742
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!\\w)(\\w+)::\\1\\b"
      },
      "call": {
        "count": 70,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5869242743142954,
          0.6059825939870556
        ],
        "cpu": [
          0.5861756279512862,
          0.6048870308759626
        ],
        "rss": [
          0.1137679944211077,
          0.130765743160383
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(\\w+)::\\1(?=\\()"
      },
      "equality": {
        "count": 111,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8280134188300007,
          0.8679347507394268
        ],
        "cpu": [
          0.8269456318754337,
          0.86395606749357
        ],
        "rss": [
          0.10842741535672903,
          0.12783397918024234
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(\\w+) == \\1(?!\\w)"
      },
      "assignment": {
        "count": 4754,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.3690473076183091,
          0.3868555408908081
        ],
        "cpu": [
          0.36825493085538724,
          0.38814596522475486
        ],
        "rss": [
          0.10648583450250394,
          0.12476096340672348
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<= )(\\w+) = \\1\\b"
      },
      "space": {
        "count": 347,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2168745561581651,
          0.22721855427036036
        ],
        "cpu": [
          0.2168551840862936,
          0.22784896511626623
        ],
        "rss": [
          0.10960106490118246,
          0.1266790758448044
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!\\w)(\\w+)\\s+\\1(?!\\w)"
      },
      "field": {
        "count": 373,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.46921429926407865,
          0.4836964566113003
        ],
        "cpu": [
          0.47237217871046955,
          0.4829605820060499
        ],
        "rss": [
          0.11161471544164207,
          0.12908905908324197
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(\\w+): \\1\\b(?!:)"
      },
      "path": {
        "count": 188,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7474523238094077,
          0.7828697615057687
        ],
        "cpu": [
          0.7501957815130783,
          0.7827061978338
        ],
        "rss": [
          0.111798374093415,
          0.12916238773445654
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<=/)(\\w+)/\\1(?!\\w)"
      },
      "range": {
        "count": 127,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7474362431690139,
          0.792578950633428
        ],
        "cpu": [
          0.7465968830679857,
          0.791659206353281
        ],
        "rss": [
          0.1133665224595462,
          0.1323828461564612
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<![0-9])(\\d+)\\.\\.\\1(?![0-9])"
      },
      "member": {
        "count": 4755,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2498912988314457,
          0.2617804239239258
        ],
        "cpu": [
          0.24988002995216074,
          0.2613849967462844
        ],
        "rss": [
          0.10954454632369406,
          0.1283909904064314
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!\\.)\\b(\\w+)\\.\\1(?!\\w)"
      },
      "letters": {
        "count": 180,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.2447613393736938,
          0.25120502484579493
        ],
        "cpu": [
          0.24406423209587352,
          0.25122720086872014
        ],
        "rss": [
          0.10985062852328521,
          0.1279090039954942
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!\\w)([a-z]+)\\s+\\1(?![a-z])"
      },
      "colon": {
        "count": 6463,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.15929897608749038,
          0.16575299872525104
        ],
        "cpu": [
          0.15925511176767543,
          0.16574177700867365
        ],
        "rss": [
          0.11076160605848567,
          0.1274019245464928
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!:)(\\w+)::\\1(?!:)"
      },
      "hyphen": {
        "count": 3835,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.0814151204869117,
          0.0843408088882853
        ],
        "cpu": [
          0.08117050180610932,
          0.08407844685935943
        ],
        "rss": [
          0.11216405243193572,
          0.12944494685102367
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!-)(\\w+)-\\1(?!-)"
      },
      "same": {
        "count": 41,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7754828276559492,
          0.8183089915234689
        ],
        "cpu": [
          0.7741068160280303,
          0.8167301818098777
        ],
        "rss": [
          0.10916050738996498,
          0.1261269177570267
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<= )(\\w+) == \\1(?!\\w)"
      },
      "scoped": {
        "count": 901,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.16164614218350187,
          0.16618953671801534
        ],
        "cpu": [
          0.16171772091513753,
          0.16565726492541247
        ],
        "rss": [
          0.11444563233692627,
          0.1330347477996352
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!:)(\\w+)::\\1(?=::)"
      },
      "struct": {
        "count": 37,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5357813767328113,
          0.5669823781941569
        ],
        "cpu": [
          0.5353093684587066,
          0.5661896189626131
        ],
        "rss": [
          0.11331211611246882,
          0.1313916714537203
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<= )(\\w+): \\1(?=,)"
      }
    }
  },
  "bloodLookaround": {
    "scores": {
      "behind": {
        "SlopLang": {
          "wall": 35.6376425,
          "cpu": 35.2765,
          "rss": 940.0
        },
        "Blood": {
          "wall": 54.947444,
          "cpu": 51.6845,
          "rss": 8314.0
        },
        "ripgrep": {
          "wall": 319.5974215,
          "cpu": 318.592,
          "rss": 7814.0
        }
      },
      "ahead": {
        "SlopLang": {
          "wall": 30.9035525,
          "cpu": 30.5515,
          "rss": 1046.0
        },
        "Blood": {
          "wall": 40.4069975,
          "cpu": 38.0615,
          "rss": 8310.0
        },
        "ripgrep": {
          "wall": 146.080867,
          "cpu": 145.5555,
          "rss": 7720.0
        }
      },
      "nonpub": {
        "SlopLang": {
          "wall": 37.1338685,
          "cpu": 36.6545,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 53.0231895,
          "cpu": 51.210499999999996,
          "rss": 8228.0
        },
        "ripgrep": {
          "wall": 144.6580065,
          "cpu": 143.6825,
          "rss": 7758.0
        }
      },
      "nontest": {
        "SlopLang": {
          "wall": 41.658758,
          "cpu": 41.0245,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 54.801646000000005,
          "cpu": 51.806,
          "rss": 8468.0
        },
        "ripgrep": {
          "wall": 149.43782099999999,
          "cpu": 148.07,
          "rss": 7812.0
        }
      },
      "methods": {
        "SlopLang": {
          "wall": 30.7699335,
          "cpu": 30.478,
          "rss": 836.0
        },
        "Blood": {
          "wall": 35.655266,
          "cpu": 34.665,
          "rss": 8024.0
        },
        "ripgrep": {
          "wall": 221.5648615,
          "cpu": 220.786,
          "rss": 7780.0
        }
      },
      "types": {
        "SlopLang": {
          "wall": 30.2466155,
          "cpu": 29.860500000000002,
          "rss": 836.0
        },
        "Blood": {
          "wall": 33.5109735,
          "cpu": 32.846000000000004,
          "rss": 8000.0
        },
        "ripgrep": {
          "wall": 139.0174025,
          "cpu": 138.34750000000003,
          "rss": 7812.0
        }
      },
      "todo": {
        "SlopLang": {
          "wall": 28.1282555,
          "cpu": 27.8,
          "rss": 836.0
        },
        "Blood": {
          "wall": 31.7979385,
          "cpu": 31.47,
          "rss": 7710.0
        },
        "ripgrep": {
          "wall": 164.51635399999998,
          "cpu": 163.829,
          "rss": 7760.0
        }
      },
      "comments": {
        "SlopLang": {
          "wall": 98.954422,
          "cpu": 97.0705,
          "rss": 1042.0
        },
        "Blood": {
          "wall": 119.46286649999999,
          "cpu": 111.0505,
          "rss": 9450.0
        },
        "ripgrep": {
          "wall": 170.988847,
          "cpu": 168.8135,
          "rss": 7698.0
        }
      },
      "unsafe": {
        "SlopLang": {
          "wall": 31.816589,
          "cpu": 31.4075,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 41.921846,
          "cpu": 39.829499999999996,
          "rss": 8244.0
        },
        "ripgrep": {
          "wall": 144.124549,
          "cpu": 143.5395,
          "rss": 7688.0
        }
      },
      "impl": {
        "SlopLang": {
          "wall": 33.895011999999994,
          "cpu": 33.618,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 39.964163,
          "cpu": 39.491,
          "rss": 7836.0
        },
        "ripgrep": {
          "wall": 142.27327250000002,
          "cpu": 141.197,
          "rss": 7804.0
        }
      },
      "public": {
        "SlopLang": {
          "wall": 39.8191425,
          "cpu": 39.1755,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 49.9379055,
          "cpu": 47.516999999999996,
          "rss": 8360.0
        },
        "ripgrep": {
          "wall": 142.69608799999997,
          "cpu": 141.95600000000002,
          "rss": 7796.0
        }
      },
      "names": {
        "SlopLang": {
          "wall": 42.3848755,
          "cpu": 42.0975,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 66.1436765,
          "cpu": 62.9345,
          "rss": 8016.0
        },
        "ripgrep": {
          "wall": 146.582266,
          "cpu": 145.788,
          "rss": 7710.0
        }
      }
    },
    "detail": {
      "behind": {
        "count": 91827,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.6199854030277451,
          0.7593444231190116
        ],
        "cpu": [
          0.6573156523313672,
          0.7426343220268848
        ],
        "rss": [
          0.10415058037737154,
          0.11982399234620952
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<=fn )\\w+"
      },
      "ahead": {
        "count": 30407,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7553316917036853,
          0.8015391924397895
        ],
        "cpu": [
          0.786457836305937,
          0.8147161577212839
        ],
        "rss": [
          0.10846935593900246,
          0.12445087884742595
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "pub(?= fn )"
      },
      "nonpub": {
        "count": 61481,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6753300632784679,
          0.7520124475973272
        ],
        "cpu": [
          0.702983387813835,
          0.7792939682433632
        ],
        "rss": [
          0.10599203454247937,
          0.1232301796759948
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<!pub )fn \\w+"
      },
      "nontest": {
        "count": 70097,
        "rounds": 30,
        "sooner": 27,
        "wall": [
          0.7310157756728087,
          0.8435022396990008
        ],
        "cpu": [
          0.768779984133596,
          0.8179607347438305
        ],
        "rss": [
          0.10235873850910733,
          0.11891140295025135
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "fn (?!test_)\\w+\\("
      },
      "methods": {
        "count": 11184,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8245270240065802,
          0.8884530928954555
        ],
        "cpu": [
          0.8488103619336521,
          0.908024026038312
        ],
        "rss": [
          0.10536907762829677,
          0.12208395252342251
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<=fn )\\w+(?=\\(&self\\b)"
      },
      "types": {
        "count": 5631,
        "rounds": 30,
        "sooner": 28,
        "wall": [
          0.8889732014535727,
          0.9399629249889927
        ],
        "cpu": [
          0.8991737631270251,
          0.9528472804874111
        ],
        "rss": [
          0.10566786630526465,
          0.12213128050839124
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\bimpl(?=<[^>]+>)"
      },
      "todo": {
        "count": 273,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8484788250577185,
          0.8989247581425744
        ],
        "cpu": [
          0.8473213657085396,
          0.8964401815125695
        ],
        "rss": [
          0.11083404061923512,
          0.12875365739435515
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "//(?=.*TODO)"
      },
      "comments": {
        "count": 267632,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7744056166693624,
          0.8634958304375288
        ],
        "cpu": [
          0.8413305338716471,
          0.9021271469982125
        ],
        "rss": [
          0.09454910553219355,
          0.10907670962704866
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "//(?!/)[^\\n]+"
      },
      "unsafe": {
        "count": 41936,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.7399498327239701,
          0.8023904246555005
        ],
        "cpu": [
          0.7739742297579801,
          0.8201608078349395
        ],
        "rss": [
          0.10558667278730544,
          0.1222342281561627
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(?<![A-Za-z0-9_])unsafe\\b"
      },
      "impl": {
        "count": 2354,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8237738845388428,
          0.8732495021009267
        ],
        "cpu": [
          0.8252383038003799,
          0.8764322218267688
        ],
        "rss": [
          0.11104110465899068,
          0.12795621143630775
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "impl(?!\\s+.*\\bfor\\b)\\s+\\w+"
      },
      "public": {
        "count": 36990,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7802986936515743,
          0.8507917214857694
        ],
        "cpu": [
          0.8062076367518046,
          0.8671520742215908
        ],
        "rss": [
          0.10465757750129587,
          0.1207073684384924
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\bpub (?=(?:unsafe )?fn )\\w+"
      },
      "names": {
        "count": 49829,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.621075832621514,
          0.702761118819426
        ],
        "cpu": [
          0.6451947506154074,
          0.7206174168619486
        ],
        "rss": [
          0.11225711399684479,
          0.12823794129006702
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "fn (?=[a-z_]+\\()(?!.{0,16}_test\\b)\\w+"
      }
    }
  },
  "bloodBackrefs": {
    "scores": {
      "equality": {
        "SlopLang": {
          "wall": 29.046532499999998,
          "cpu": 28.7635,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 35.1417055,
          "cpu": 34.848,
          "rss": 7630.0
        },
        "ripgrep": {
          "wall": 454.356898,
          "cpu": 452.972,
          "rss": 7828.0
        }
      },
      "doubled": {
        "SlopLang": {
          "wall": 273.6774785,
          "cpu": 272.79449999999997,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 1373.4132610000001,
          "cpu": 1368.8719999999998,
          "rss": 8320.0
        },
        "ripgrep": {
          "wall": 682.432049,
          "cpu": 680.645,
          "rss": 7622.0
        }
      },
      "words": {
        "SlopLang": {
          "wall": 275.56368599999996,
          "cpu": 274.7975,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 714.1371624999999,
          "cpu": 712.428,
          "rss": 7598.0
        },
        "ripgrep": {
          "wall": 426.4619665,
          "cpu": 425.348,
          "rss": 7706.0
        }
      },
      "scope": {
        "SlopLang": {
          "wall": 45.453534000000005,
          "cpu": 45.1195,
          "rss": 1040.0
        },
        "Blood": {
          "wall": 111.16007250000001,
          "cpu": 109.824,
          "rss": 7812.0
        },
        "ripgrep": {
          "wall": 251.1356855,
          "cpu": 250.335,
          "rss": 7796.0
        }
      },
      "member": {
        "SlopLang": {
          "wall": 58.023033999999996,
          "cpu": 57.717,
          "rss": 1044.0
        },
        "Blood": {
          "wall": 152.690451,
          "cpu": 151.09500000000003,
          "rss": 8018.0
        },
        "ripgrep": {
          "wall": 269.6751755,
          "cpu": 268.863,
          "rss": 7808.0
        }
      },
      "inequality": {
        "SlopLang": {
          "wall": 28.497718499999998,
          "cpu": 28.2535,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 32.279801500000005,
          "cpu": 32.0225,
          "rss": 7596.0
        },
        "ripgrep": {
          "wall": 456.849401,
          "cpu": 455.6105,
          "rss": 7630.0
        }
      },
      "assignment": {
        "SlopLang": {
          "wall": 52.2324595,
          "cpu": 51.9305,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 125.7961565,
          "cpu": 124.81649999999999,
          "rss": 7834.0
        },
        "ripgrep": {
          "wall": 407.782785,
          "cpu": 406.558,
          "rss": 7788.0
        }
      },
      "hyphen": {
        "SlopLang": {
          "wall": 42.8073505,
          "cpu": 42.463,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 84.075885,
          "cpu": 83.684,
          "rss": 7668.0
        },
        "ripgrep": {
          "wall": 221.5028565,
          "cpu": 220.81349999999998,
          "rss": 7670.0
        }
      }
    },
    "detail": {
      "equality": {
        "count": 242,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8125976231189511,
          0.8378801126584373
        ],
        "cpu": [
          0.809276647249802,
          0.8365072291231842
        ],
        "rss": [
          0.11472511502826441,
          0.1312008002511549
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(\\w+) == \\1"
      },
      "doubled": {
        "count": 9084,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.19612631889984045,
          0.2025196650550676
        ],
        "cpu": [
          0.19630365292619548,
          0.20262768325438985
        ],
        "rss": [
          0.10445571379077179,
          0.11959436445525681
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(\\w+)\\s+\\1\\b"
      },
      "words": {
        "count": 347,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.38082885535120403,
          0.3910736065837467
        ],
        "cpu": [
          0.3808720045256802,
          0.39238294292432685
        ],
        "rss": [
          0.11419238958590626,
          0.13133976147997856
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(\\w+)\\s+\\1\\b"
      },
      "scope": {
        "count": 7542,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4079726425228045,
          0.4155954998783868
        ],
        "cpu": [
          0.4097968596857186,
          0.41759782032717524
        ],
        "rss": [
          0.1130797283834282,
          0.12937770132235993
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(\\w+)::\\1"
      },
      "member": {
        "count": 10175,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.378144271163856,
          0.38588536866041423
        ],
        "cpu": [
          0.379833246024909,
          0.38714346968114144
        ],
        "rss": [
          0.11109517932585398,
          0.1273259293833663
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(\\w+)\\.\\1\\b"
      },
      "inequality": {
        "count": 65,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.8664742516554668,
          0.8873650197524873
        ],
        "cpu": [
          0.8664834510961084,
          0.8875091449905992
        ],
        "rss": [
          0.11412001894775824,
          0.13249495943705195
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(\\w+) != \\1"
      },
      "assignment": {
        "count": 5092,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4126862644424762,
          0.4206459033132815
        ],
        "cpu": [
          0.41372439934512606,
          0.4216675085114714
        ],
        "rss": [
          0.11089103137616116,
          0.12766072763860503
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "\\b(\\w+) = \\1\\b"
      },
      "hyphen": {
        "count": 123,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5027608358095684,
          0.5582885963419199
        ],
        "cpu": [
          0.5010067932436061,
          0.5145890726849855
        ],
        "rss": [
          0.11223997041159398,
          0.13048037134736523
        ],
        "rows": 2118903,
        "bytes": 73000241,
        "pattern": "(\\w+)-\\1\\b"
      }
    }
  },
  "bloodRuns": {
    "scores": {
      "digits": {
        "SlopLang": {
          "wall": 43.790928,
          "cpu": 42.810500000000005,
          "rss": 938.0
        },
        "Blood": {
          "wall": 73.555027,
          "cpu": 70.0715,
          "rss": 8546.0
        },
        "ripgrep": {
          "wall": 110.553201,
          "cpu": 109.9225,
          "rss": 7848.0
        },
        "Previous": {
          "wall": 306.245042,
          "cpu": 300.207,
          "rss": 1042.0
        }
      },
      "upper": {
        "SlopLang": {
          "wall": 68.6627585,
          "cpu": 68.0515,
          "rss": 832.0
        },
        "Blood": {
          "wall": 150.43893400000002,
          "cpu": 144.7355,
          "rss": 8556.0
        },
        "ripgrep": {
          "wall": 156.249973,
          "cpu": 155.01,
          "rss": 7794.0
        },
        "Previous": {
          "wall": 322.872513,
          "cpu": 322.04949999999997,
          "rss": 836.0
        }
      },
      "indent": {
        "SlopLang": {
          "wall": 78.7924685,
          "cpu": 78.4045,
          "rss": 940.0
        },
        "Blood": {
          "wall": 486.741625,
          "cpu": 484.23,
          "rss": 9030.0
        },
        "ripgrep": {
          "wall": 136.351225,
          "cpu": 135.8545,
          "rss": 7848.0
        },
        "Previous": {
          "wall": 304.2180065,
          "cpu": 303.38750000000005,
          "rss": 1028.0
        }
      },
      "bytes": {
        "SlopLang": {
          "wall": 32.1510095,
          "cpu": 31.85,
          "rss": 940.0
        },
        "Blood": {
          "wall": 2515.129012,
          "cpu": 2508.834,
          "rss": 8066.0
        },
        "ripgrep": {
          "wall": 146.8054925,
          "cpu": 146.196,
          "rss": 7830.0
        },
        "Previous": {
          "wall": 307.48014750000004,
          "cpu": 306.56050000000005,
          "rss": 1040.0
        }
      },
      "punct": {
        "SlopLang": {
          "wall": 36.896836,
          "cpu": 36.6295,
          "rss": 836.0
        },
        "Blood": {
          "wall": 123.236839,
          "cpu": 122.67099999999999,
          "rss": 7796.0
        },
        "ripgrep": {
          "wall": 68.7624605,
          "cpu": 68.40899999999999,
          "rss": 7858.0
        },
        "Previous": {
          "wall": 304.6642235,
          "cpu": 303.876,
          "rss": 940.0
        }
      },
      "camel": {
        "SlopLang": {
          "wall": 100.03558050000001,
          "cpu": 99.551,
          "rss": 930.0
        },
        "Blood": {
          "wall": 189.296352,
          "cpu": 188.64350000000002,
          "rss": 7592.0
        },
        "ripgrep": {
          "wall": 147.6537325,
          "cpu": 147.063,
          "rss": 7790.0
        },
        "Previous": {
          "wall": 314.271064,
          "cpu": 313.36850000000004,
          "rss": 1042.0
        }
      },
      "enum": {
        "SlopLang": {
          "wall": 132.048695,
          "cpu": 131.5905,
          "rss": 840.0
        },
        "Blood": {
          "wall": 141.87757349999998,
          "cpu": 140.248,
          "rss": 8040.0
        },
        "ripgrep": {
          "wall": 148.5067075,
          "cpu": 147.9485,
          "rss": 7850.0
        },
        "Previous": {
          "wall": 304.229007,
          "cpu": 303.404,
          "rss": 840.0
        }
      },
      "tail": {
        "SlopLang": {
          "wall": 93.4564965,
          "cpu": 91.875,
          "rss": 838.0
        },
        "Blood": {
          "wall": 229.7677725,
          "cpu": 223.44799999999998,
          "rss": 9502.0
        },
        "ripgrep": {
          "wall": 154.71896650000002,
          "cpu": 153.41699999999997,
          "rss": 7804.0
        },
        "Previous": {
          "wall": 312.97196499999995,
          "cpu": 311.855,
          "rss": 1042.0
        }
      }
    },
    "detail": {
      "digits": {
        "count": 50893,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.5757939516299411,
          0.6176084786343107
        ],
        "cpu": [
          0.6009382526543009,
          0.6356728082284743
        ],
        "rss": [
          0.1003232777055188,
          0.11638003367150464
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "upper": {
        "count": 62410,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4288315204348586,
          0.4729709219676755
        ],
        "cpu": [
          0.4371553522563107,
          0.4751467657023454
        ],
        "rss": [
          0.09763495942727479,
          0.11325094433406076
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "indent": {
        "count": 26128,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.15693109731001315,
          0.17010817140290058
        ],
        "cpu": [
          0.15632840465180323,
          0.16932414173549076
        ],
        "rss": [
          0.09525627491691317,
          0.11022096248293181
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "bytes": {
        "count": 1477,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.012412099300912121,
          0.01327910394616234
        ],
        "cpu": [
          0.012336925910975956,
          0.013212489639966855
        ],
        "rss": [
          0.10640033945929306,
          0.12340519527603865
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "punct": {
        "count": 1207,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.28588805750283947,
          0.313864220247631
        ],
        "cpu": [
          0.28696146740569756,
          0.31194994760193906
        ],
        "rss": [
          0.10799312106977176,
          0.12456478785914078
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "camel": {
        "count": 142,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4794079600300232,
          0.5420963712783967
        ],
        "cpu": [
          0.4771700048555669,
          0.54259645352083
        ],
        "rss": [
          0.11289034667062947,
          0.1297535835985161
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "enum": {
        "count": 12395,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8349292008530084,
          0.935753421646137
        ],
        "cpu": [
          0.8409935845249362,
          0.9491602167009124
        ],
        "rss": [
          0.10516250704053198,
          0.12129863599601287
        ],
        "rows": 2118903,
        "bytes": 73000241
      },
      "tail": {
        "count": 69948,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.35977553659723044,
          0.4168114938927413
        ],
        "cpu": [
          0.3652294020312011,
          0.4120887105490959
        ],
        "rss": [
          0.08928044946883101,
          0.10294202140620401
        ],
        "rows": 2118903,
        "bytes": 73000241
      }
    }
  },
  "bloodSearch": {
    "scores": {
      "literal": {
        "SlopLang": {
          "wall": 36.263481999999996,
          "cpu": 39.0875,
          "rss": 1038.0
        },
        "Blood": {
          "wall": 41.830948500000005,
          "cpu": 41.296,
          "rss": 9174.0
        },
        "Previous": {
          "wall": 38.244369,
          "cpu": 41.527,
          "rss": 1034.0
        }
      },
      "matching": {
        "SlopLang": {
          "wall": 12.7097045,
          "cpu": 21.255499999999998,
          "rss": 936.0
        },
        "Blood": {
          "wall": 27.1135885,
          "cpu": 27.756,
          "rss": 7032.0
        },
        "Previous": {
          "wall": 12.834902,
          "cpu": 21.83,
          "rss": 936.0
        }
      },
      "lines": {
        "SlopLang": {
          "wall": 21.8628855,
          "cpu": 33.212,
          "rss": 828.0
        },
        "Blood": {
          "wall": 36.118762000000004,
          "cpu": 37.0515,
          "rss": 8984.0
        },
        "Previous": {
          "wall": 24.036849,
          "cpu": 36.257999999999996,
          "rss": 826.0
        }
      },
      "alternatives": {
        "SlopLang": {
          "wall": 26.249532,
          "cpu": 39.521,
          "rss": 1036.0
        },
        "Blood": {
          "wall": 42.396248,
          "cpu": 43.363,
          "rss": 8722.0
        },
        "Previous": {
          "wall": 29.1969395,
          "cpu": 43.056,
          "rss": 834.0
        }
      },
      "files": {
        "SlopLang": {
          "wall": 3.8526035,
          "cpu": 6.2705,
          "rss": 552.0
        },
        "Blood": {
          "wall": 4.6424605,
          "cpu": 7.8765,
          "rss": 4944.0
        },
        "Previous": {
          "wall": 3.8856585,
          "cpu": 6.2605,
          "rss": 650.0
        }
      },
      "compressed": {
        "SlopLang": {
          "wall": 14.868406499999999,
          "cpu": 17.234499999999997,
          "rss": 3394.0
        },
        "Blood": {
          "wall": 20.536708,
          "cpu": 20.189,
          "rss": 5616.0
        },
        "Previous": {
          "wall": 14.975546,
          "cpu": 17.744999999999997,
          "rss": 3388.0
        }
      }
    },
    "detail": {
      "literal": {
        "count": 92382,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.8347107505146771,
          0.8961866425170224
        ],
        "cpu": [
          0.9222606731348059,
          0.9569741783538421
        ],
        "rss": [
          0.09540979254825403,
          0.11089315245702294
        ]
      },
      "matching": {
        "count": 2551,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.4663142451543949,
          0.5667940185487884
        ],
        "cpu": [
          0.7555397788838609,
          0.7800199303878561
        ],
        "rss": [
          0.1220010165929315,
          0.14218248445889886
        ]
      },
      "lines": {
        "count": 3725,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6020743009207858,
          0.6624918074910924
        ],
        "cpu": [
          0.8830490289467722,
          0.8999826531273148
        ],
        "rss": [
          0.09444500913578334,
          0.10911260247570341
        ]
      },
      "alternatives": {
        "count": 11594,
        "rounds": 30,
        "sooner": 30,
        "wall": [
          0.6120734246705627,
          0.6570580612671661
        ],
        "cpu": [
          0.8960345034636402,
          0.9191489721074074
        ],
        "rss": [
          0.10040105483321951,
          0.11521464537669149
        ]
      },
      "files": {
        "count": 3725,
        "rounds": 30,
        "sooner": 26,
        "wall": [
          0.8175135230409909,
          0.9616540460649163
        ],
        "cpu": [
          0.7724493275759775,
          0.8166943805286105
        ],
        "rss": [
          0.11638502216795175,
          0.1398757804003894
        ]
      },
      "compressed": {
        "count": 11960,
        "rounds": 30,
        "sooner": 29,
        "wall": [
          0.7125443795583088,
          0.770767178517187
        ],
        "cpu": [
          0.8446384223368938,
          0.8776933001335083
        ],
        "rss": [
          0.5866313907903583,
          0.6135371377336711
        ]
      }
    }
  },
  "compact": {
    "clamp": {
      "source": [
        13,
        12
      ],
      "laws": [
        44,
        43
      ],
      "x86_64": [
        580,
        580
      ],
      "aarch64": [
        636,
        636
      ]
    },
    "median": {
      "source": [
        19,
        12
      ],
      "laws": [
        43,
        36
      ],
      "x86_64": [
        618,
        588
      ],
      "aarch64": [
        716,
        652
      ]
    },
    "between": {
      "source": [
        24,
        14
      ],
      "laws": [
        53,
        43
      ],
      "x86_64": [
        628,
        596
      ],
      "aarch64": [
        700,
        668
      ]
    },
    "sensors": {
      "source": [
        67,
        46
      ],
      "laws": [
        147,
        126
      ],
      "x86_64": [
        1013,
        865
      ],
      "aarch64": [
        1216,
        1000
      ]
    },
    "anomaly": {
      "source": [
        216,
        183
      ],
      "laws": [
        329,
        296
      ],
      "x86_64": [
        1618,
        1524
      ],
      "aarch64": [
        1972,
        1812
      ]
    }
  }
};
