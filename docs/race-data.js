const raceData = {
  "cases": {
    "kern": {
      "name": "Kern",
      "bytes": 2557,
      "tokens": 318,
      "build": 0.477411,
      "large": {
        "ms": 1408.506245,
        "cpu": 1367.896,
        "rss": 556
      },
      "small": {
        "ms": 302.120601,
        "cpu": 285.294,
        "rss": 768
      }
    },
    "c": {
      "name": "C",
      "bytes": 14504,
      "tokens": 354,
      "build": 71.204312,
      "large": {
        "ms": 278.769228,
        "cpu": 277.258,
        "rss": 1816
      },
      "small": {
        "ms": 52.293004,
        "cpu": 49.599,
        "rss": 1816
      }
    },
    "objc": {
      "name": "ObjC",
      "bytes": 15096,
      "tokens": 450,
      "build": 74.805353,
      "large": {
        "ms": 233.103751,
        "cpu": 231.915,
        "rss": 2056
      },
      "small": {
        "ms": 52.998326,
        "cpu": 51.967,
        "rss": 2124
      }
    },
    "asm": {
      "name": "ASM x86-64",
      "bytes": 14496,
      "tokens": 574,
      "build": 69.136923,
      "large": {
        "ms": 382.023813,
        "cpu": 377.424,
        "rss": 1816
      },
      "small": {
        "ms": 67.280977,
        "cpu": 66.497,
        "rss": 1816
      }
    },
    "rust": {
      "name": "Rust",
      "bytes": 371872,
      "tokens": 403,
      "build": 179.614317,
      "large": {
        "ms": 327.302934,
        "cpu": 313.437,
        "rss": 2124
      },
      "small": {
        "ms": 65.72705,
        "cpu": 59.351,
        "rss": 2084
      }
    },
    "swift": {
      "name": "Swift",
      "bytes": 16408,
      "tokens": 219,
      "build": 375.762722,
      "large": {
        "ms": 485.180987,
        "cpu": 480.625,
        "rss": 9952
      },
      "small": {
        "ms": 108.107042,
        "cpu": 107.128,
        "rss": 9860
      }
    },
    "go": {
      "name": "Go",
      "bytes": 1597602,
      "tokens": 251,
      "build": 98.862463,
      "large": {
        "ms": 264.699185,
        "cpu": 252.979,
        "rss": 2032
      },
      "small": {
        "ms": 62.206767,
        "cpu": 55.68,
        "rss": 2032
      }
    },
    "zig": {
      "name": "Zig",
      "bytes": 7112,
      "tokens": 317,
      "build": 166.830028,
      "large": {
        "ms": 321.541088,
        "cpu": 318.593,
        "rss": 2120
      },
      "small": {
        "ms": 62.156769,
        "cpu": 61.552,
        "rss": 2120
      }
    },
    "bunexe": {
      "name": "Bun Compiled",
      "bytes": 109209776,
      "tokens": 271,
      "build": 135.434573,
      "large": {
        "ms": 394.435764,
        "cpu": 392.0,
        "rss": 35492
      },
      "small": {
        "ms": 119.180271,
        "cpu": 104.668,
        "rss": 34784
      }
    },
    "clever": {
      "name": "CleverLang",
      "bytes": 115408,
      "tokens": 9773,
      "build": 1409.979394,
      "large": {
        "ms": 38.993593,
        "cpu": 38.597,
        "rss": 1832
      },
      "small": {
        "ms": 11.438555,
        "cpu": 10.45,
        "rss": 1800
      }
    },
    "mk": {
      "name": "Mk SIMD",
      "bytes": 76216,
      "tokens": 1422,
      "build": 5.571649,
      "large": {
        "ms": 56.131601,
        "cpu": 52.977,
        "rss": 552
      },
      "small": {
        "ms": 20.755029,
        "cpu": 20.093,
        "rss": 764
      }
    },
    "scalar": {
      "name": "Mk scalar",
      "bytes": 72104,
      "tokens": 1422,
      "build": 6.177294,
      "large": {
        "ms": 201.610954,
        "cpu": 198.929,
        "rss": 552
      },
      "small": {
        "ms": 35.631678,
        "cpu": 35.361,
        "rss": 760
      }
    },
    "node": {
      "name": "Node",
      "bytes": null,
      "tokens": 271,
      "build": null,
      "large": {
        "ms": 574.91747,
        "cpu": 569.971,
        "rss": 62788
      },
      "small": {
        "ms": 160.170572,
        "cpu": 155.595,
        "rss": 61576
      }
    },
    "deno": {
      "name": "Deno",
      "bytes": null,
      "tokens": 271,
      "build": null,
      "large": {
        "ms": 504.599864,
        "cpu": 497.445,
        "rss": 40276
      },
      "small": {
        "ms": 118.687333,
        "cpu": 109.891,
        "rss": 39080
      }
    },
    "bun": {
      "name": "Bun",
      "bytes": null,
      "tokens": 271,
      "build": null,
      "large": {
        "ms": 311.335595,
        "cpu": 307.555,
        "rss": 36552
      },
      "small": {
        "ms": 69.498505,
        "cpu": 68.582,
        "rss": 35812
      }
    },
    "ruby": {
      "name": "Ruby",
      "bytes": null,
      "tokens": 186,
      "build": null,
      "large": {
        "ms": 23246.183876,
        "cpu": 23150.561,
        "rss": 16140
      },
      "small": {
        "ms": 4660.896491,
        "cpu": 4600.35,
        "rss": 13972
      }
    },
    "python": {
      "name": "Python",
      "bytes": null,
      "tokens": 196,
      "build": null,
      "large": {
        "ms": 18029.975802,
        "cpu": 17804.46,
        "rss": 10376
      },
      "small": {
        "ms": 3391.875718,
        "cpu": 3377.868,
        "rss": 10424
      }
    },
    "php": {
      "name": "PHP",
      "bytes": null,
      "tokens": 283,
      "build": null,
      "large": {
        "ms": 10277.9077,
        "cpu": 10156.436,
        "rss": 19892
      },
      "small": {
        "ms": 2165.964362,
        "cpu": 2118.952,
        "rss": 19948
      }
    },
    "jit": {
      "name": "PHP JIT",
      "bytes": null,
      "tokens": 283,
      "build": null,
      "large": {
        "ms": 4360.38699,
        "cpu": 4276.829,
        "rss": 23964
      },
      "small": {
        "ms": 791.527416,
        "cpu": 769.431,
        "rss": 23716
      }
    }
  },
  "model": "Intel(R) Core(TM) i9-14900HX",
  "rounds": 3,
  "large": {
    "words": 88,
    "pairs": 3828,
    "total": 1454164,
    "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
    "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
    "note": "3,828 pairs  /  3-run median  /  i9-14900HX"
  },
  "small": {
    "words": 72,
    "pairs": 2556,
    "total": 554324,
    "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
    "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
    "note": "2,556 pairs  /  3-run median  /  i9-14900HX"
  },
  "field": {
    "cases": {
      "kern": {
        "name": "Kern",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 11.292861,
          "cpu": 11.11,
          "rss": 768
        },
        "small": {
          "ms": 2.553671,
          "cpu": 2.442,
          "rss": 548
        }
      },
      "c": {
        "name": "C",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 12.469671,
          "cpu": 12.296,
          "rss": 1812
        },
        "small": {
          "ms": 2.652703,
          "cpu": 2.573,
          "rss": 1816
        }
      },
      "objc": {
        "name": "ObjC",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 224.090915,
          "cpu": 222.819,
          "rss": 2104
        },
        "small": {
          "ms": 43.323622,
          "cpu": 42.881,
          "rss": 2052
        }
      },
      "asm": {
        "name": "ASM x86-64",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 342.166907,
          "cpu": 340.747,
          "rss": 1816
        },
        "small": {
          "ms": 66.124162,
          "cpu": 65.642,
          "rss": 1816
        }
      },
      "rust": {
        "name": "Rust",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 11.532795,
          "cpu": 11.372,
          "rss": 2340
        },
        "small": {
          "ms": 3.155536,
          "cpu": 3.013,
          "rss": 2296
        }
      },
      "swift": {
        "name": "Swift",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 461.653951,
          "cpu": 459.819,
          "rss": 9900
        },
        "small": {
          "ms": 91.449475,
          "cpu": 90.769,
          "rss": 9956
        }
      },
      "go": {
        "name": "Go",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 238.91709,
          "cpu": 229.864,
          "rss": 2032
        },
        "small": {
          "ms": 55.138268,
          "cpu": 49.918,
          "rss": 2032
        }
      },
      "zig": {
        "name": "Zig",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 327.673358,
          "cpu": 325.63,
          "rss": 2056
        },
        "small": {
          "ms": 53.703438,
          "cpu": 53.33,
          "rss": 2056
        }
      },
      "bunexe": {
        "name": "Bun Compiled",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 280.919366,
          "cpu": 279.018,
          "rss": 49092
        },
        "small": {
          "ms": 62.785823,
          "cpu": 62.354,
          "rss": 48636
        }
      },
      "clever": {
        "name": "CleverLang",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 36.320992,
          "cpu": 35.949,
          "rss": 1832
        },
        "small": {
          "ms": 9.182673,
          "cpu": 9.048,
          "rss": 1832
        }
      },
      "mk": {
        "name": "Mk SIMD",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 44.081279,
          "cpu": 43.749,
          "rss": 760
        },
        "small": {
          "ms": 10.061551,
          "cpu": 9.885,
          "rss": 544
        }
      },
      "scalar": {
        "name": "Mk scalar",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 186.644844,
          "cpu": 185.703,
          "rss": 768
        },
        "small": {
          "ms": 34.979012,
          "cpu": 34.592,
          "rss": 756
        }
      },
      "node": {
        "name": "Node",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 605.276031,
          "cpu": 600.941,
          "rss": 62624
        },
        "small": {
          "ms": 137.293239,
          "cpu": 136.496,
          "rss": 61924
        }
      },
      "deno": {
        "name": "Deno",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 465.495508,
          "cpu": 459.993,
          "rss": 40456
        },
        "small": {
          "ms": 110.471307,
          "cpu": 104.661,
          "rss": 39416
        }
      },
      "bun": {
        "name": "Bun",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 290.241165,
          "cpu": 288.581,
          "rss": 36648
        },
        "small": {
          "ms": 68.603041,
          "cpu": 68.002,
          "rss": 35972
        }
      },
      "ruby": {
        "name": "Ruby",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 21471.722213,
          "cpu": 21386.212,
          "rss": 16356
        },
        "small": {
          "ms": 4252.981363,
          "cpu": 4235.405,
          "rss": 14188
        }
      },
      "python": {
        "name": "Python",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 17424.371464,
          "cpu": 17334.317,
          "rss": 10632
        },
        "small": {
          "ms": 3162.280567,
          "cpu": 3144.702,
          "rss": 10632
        }
      },
      "php": {
        "name": "PHP",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 9657.913913,
          "cpu": 9593.92,
          "rss": 19836
        },
        "small": {
          "ms": 1967.33831,
          "cpu": 1941.491,
          "rss": 19984
        }
      },
      "jit": {
        "name": "PHP JIT",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 3990.520856,
          "cpu": 3931.81,
          "rss": 23672
        },
        "small": {
          "ms": 800.305063,
          "cpu": 781.516,
          "rss": 23608
        }
      },
      "pomar": {
        "name": "Pomarlang",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 12.586087,
          "cpu": 12.314,
          "rss": 2308
        },
        "small": {
          "ms": 3.102737,
          "cpu": 2.967,
          "rss": 2308
        }
      },
      "kova": {
        "name": "Kova",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 13.645855,
          "cpu": 13.415,
          "rss": 2132
        },
        "small": {
          "ms": 3.686685,
          "cpu": 3.546,
          "rss": 2116
        }
      },
      "cpp": {
        "name": "C++",
        "bytes": null,
        "tokens": null,
        "build": null,
        "large": {
          "ms": 12.081432,
          "cpu": 11.905,
          "rss": 4308
        },
        "small": {
          "ms": 3.773069,
          "cpu": 3.605,
          "rss": 4376
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 3,
    "large": {
      "words": 88,
      "pairs": 3828,
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "note": "3,828 pairs  /  3-run median  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "note": "2,556 pairs  /  3-run median  /  i9-14900HX"
    },
    "control": {
      "rounds": 12,
      "date": "2026-12-17",
      "large": {
        "cells": 227982515,
        "blocks": 3662775,
        "ms": {
          "asm": 360.05693399999996,
          "row": 374.640932,
          "c": 11.5440875,
          "kern": 10.670809
        }
      },
      "small": {
        "cells": 44238515,
        "blocks": 723831,
        "ms": {
          "asm": 72.38349600000001,
          "row": 90.66427350000001,
          "c": 3.1079075,
          "kern": 2.9116465
        }
      }
    },
    "revision": "01bd4902ff8982d2f8c758c2f9fffe61312505b6",
    "finished": "2026-12-17T00:21:19.799277+00:00"
  },
  "myers": {
    "rounds": 40,
    "cases": {
      "asm": {
        "name": "ASM x86-64",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 9.900072999999999,
          "cpu": 9.758,
          "rss": 1816.0,
          "sessions": [
            9.8823535,
            10.0287095
          ]
        },
        "small": {
          "ms": 2.2403225,
          "cpu": 2.1275,
          "rss": 1816.0,
          "sessions": [
            2.2024815,
            2.346405
          ]
        }
      },
      "kern": {
        "name": "Metal",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 9.8409135,
          "cpu": 9.693,
          "rss": 556.0,
          "sessions": [
            9.879237499999999,
            9.7664105
          ]
        },
        "small": {
          "ms": 2.2214555000000002,
          "cpu": 2.1045,
          "rss": 554.0,
          "sessions": [
            2.183767,
            2.376105
          ]
        }
      },
      "c": {
        "name": "C",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 10.3213715,
          "cpu": 10.1795,
          "rss": 1816.0,
          "sessions": [
            10.099558,
            10.477838
          ]
        },
        "small": {
          "ms": 2.366033,
          "cpu": 2.2575000000000003,
          "rss": 1816.0,
          "sessions": [
            2.347419,
            2.3786385
          ]
        }
      },
      "cpp": {
        "name": "C++",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 10.913752,
          "cpu": 10.7385,
          "rss": 4374.0,
          "sessions": [
            10.840125,
            10.9655755
          ]
        },
        "small": {
          "ms": 2.7807935,
          "cpu": 2.675,
          "rss": 4382.0,
          "sessions": [
            2.759658,
            2.787883
          ]
        }
      },
      "rust": {
        "name": "Rust",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 10.223839,
          "cpu": 10.0655,
          "rss": 2368.0,
          "sessions": [
            9.984797499999999,
            10.5423125
          ]
        },
        "small": {
          "ms": 2.4597005000000003,
          "cpu": 2.3455,
          "rss": 2132.0,
          "sessions": [
            2.36303,
            2.4740325
          ]
        }
      },
      "kova": {
        "name": "Kova",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 12.210194999999999,
          "cpu": 12.011,
          "rss": 2132.0,
          "sessions": [
            11.9076625,
            12.473452
          ]
        },
        "small": {
          "ms": 3.166059,
          "cpu": 3.0435,
          "rss": 2120.0,
          "sessions": [
            3.1207640000000003,
            3.2329815
          ]
        }
      },
      "pomar": {
        "name": "Pomarlang",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 10.151643,
          "cpu": 9.996500000000001,
          "rss": 2380.0,
          "sessions": [
            10.1371265,
            10.151643
          ]
        },
        "small": {
          "ms": 2.5472655,
          "cpu": 2.423,
          "rss": 2296.0,
          "sessions": [
            2.5230224999999997,
            2.5767605
          ]
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "revision": "01bd4902ff8982d2f8c758c2f9fffe61312505b6",
    "finished": "2026-12-17T01:00:37.351228+00:00",
    "host": {
      "samples": 42,
      "risks": [
        "cpu_pressure_over_5pct",
        "cpu_throttle_counter_increased",
        "gpu_throttle_observed",
        "io_pressure_over_5pct"
      ],
      "gaps": [
        "energy_counters_missing_or_restricted",
        "gpu_utilization_partial",
        "no_wall_power_meter",
        "process_access_partial",
        "short_lived_processes_can_escape_sampling"
      ],
      "review": "review_conditions"
    },
    "large": {
      "words": 88,
      "pairs": 3828,
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "asmMetal": {
        "ratio": 1.0018987571200082,
        "first": 19,
        "ties": 0
      },
      "asmC": {
        "ratio": 1.0329771084792658,
        "first": 14,
        "ties": 0
      },
      "split": 9.592315
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "asmMetal": {
        "ratio": 1.011044688526963,
        "first": 18,
        "ties": 0
      },
      "asmC": {
        "ratio": 1.017817046676554,
        "first": 15,
        "ties": 0
      },
      "split": 2.231904
    }
  },
  "rows": {
    "rounds": 40,
    "cases": {
      "asm": {
        "name": "ASM x86-64",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 326.05445,
          "cpu": 324.76750000000004,
          "rss": 1816.0,
          "sessions": [
            313.65751,
            328.96689100000003
          ]
        },
        "small": {
          "ms": 55.940878,
          "cpu": 55.607,
          "rss": 1816.0,
          "sessions": [
            55.335995999999994,
            57.0904265
          ]
        }
      },
      "kern": {
        "name": "Metal",
        "tokens": null,
        "bytes": null,
        "build": null,
        "large": {
          "ms": 330.31723850000003,
          "cpu": 314.1165,
          "rss": 758.0,
          "sessions": [
            324.2808475,
            336.955236
          ]
        },
        "small": {
          "ms": 74.1458205,
          "cpu": 65.404,
          "rss": 756.0,
          "sessions": [
            73.23376200000001,
            75.339357
          ]
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "revision": "01bd4902ff8982d2f8c758c2f9fffe61312505b6",
    "finished": "2026-12-17T01:00:37.351228+00:00",
    "host": {
      "samples": 42,
      "risks": [
        "cpu_pressure_over_5pct",
        "cpu_throttle_counter_increased",
        "gpu_throttle_observed",
        "io_pressure_over_5pct"
      ],
      "gaps": [
        "energy_counters_missing_or_restricted",
        "gpu_utilization_partial",
        "no_wall_power_meter",
        "process_access_partial",
        "short_lived_processes_can_escape_sampling"
      ],
      "review": "review_conditions"
    },
    "large": {
      "words": 88,
      "pairs": 3828,
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "asmMetal": {
        "ratio": 0.9597847294820336,
        "first": 28,
        "ties": 0
      }
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "asmMetal": {
        "ratio": 0.7590573870794106,
        "first": 40,
        "ties": 0
      }
    }
  },
  "paired": {
    "cases": {
      "kern": {
        "name": "Kern",
        "tokens": 318,
        "bytes": 2134,
        "build": null,
        "large": {
          "ms": 462.097039,
          "cpu": 445.633,
          "rss": 548
        },
        "small": {
          "ms": 99.515676,
          "cpu": 90.735,
          "rss": 552
        }
      },
      "frame": {
        "name": "Kern (frame)",
        "tokens": 318,
        "bytes": 2266,
        "build": null,
        "large": {
          "ms": 757.521518,
          "cpu": 739.025,
          "rss": 552
        },
        "small": {
          "ms": 145.568666,
          "cpu": 135.751,
          "rss": 756
        }
      },
      "c": {
        "name": "C",
        "tokens": 354,
        "bytes": 14504,
        "build": null,
        "large": {
          "ms": 194.91308,
          "cpu": 194.021,
          "rss": 1816
        },
        "small": {
          "ms": 37.350492,
          "cpu": 37.086,
          "rss": 1816
        }
      },
      "objc": {
        "name": "ObjC",
        "tokens": 450,
        "bytes": 15096,
        "build": null,
        "large": {
          "ms": 199.805596,
          "cpu": 199.065,
          "rss": 2104
        },
        "small": {
          "ms": 37.694575,
          "cpu": 37.426,
          "rss": 2104
        }
      },
      "asm": {
        "name": "ASM x86-64",
        "tokens": 574,
        "bytes": 14496,
        "build": null,
        "large": {
          "ms": 302.094822,
          "cpu": 301.132,
          "rss": 1816
        },
        "small": {
          "ms": 56.503481,
          "cpu": 56.167,
          "rss": 1816
        }
      },
      "rust": {
        "name": "Rust",
        "tokens": 403,
        "bytes": 371872,
        "build": null,
        "large": {
          "ms": 237.682693,
          "cpu": 229.422,
          "rss": 2144
        },
        "small": {
          "ms": 49.713136,
          "cpu": 45.126,
          "rss": 2140
        }
      },
      "swift": {
        "name": "Swift",
        "tokens": 219,
        "bytes": 16408,
        "build": null,
        "large": {
          "ms": 401.677904,
          "cpu": 400.341,
          "rss": 9932
        },
        "small": {
          "ms": 84.118631,
          "cpu": 83.662,
          "rss": 9920
        }
      },
      "go": {
        "name": "Go",
        "tokens": 251,
        "bytes": 1597602,
        "build": null,
        "large": {
          "ms": 220.495532,
          "cpu": 211.927,
          "rss": 2032
        },
        "small": {
          "ms": 48.202415,
          "cpu": 43.459,
          "rss": 2032
        }
      },
      "zig": {
        "name": "Zig",
        "tokens": 317,
        "bytes": 7112,
        "build": null,
        "large": {
          "ms": 279.217699,
          "cpu": 278.178,
          "rss": 2056
        },
        "small": {
          "ms": 46.328571,
          "cpu": 46.06,
          "rss": 2056
        }
      },
      "bunexe": {
        "name": "Bun Compiled",
        "tokens": 271,
        "bytes": 109209776,
        "build": null,
        "large": {
          "ms": 251.900054,
          "cpu": 251.019,
          "rss": 49112
        },
        "small": {
          "ms": 57.086794,
          "cpu": 56.712,
          "rss": 48644
        }
      },
      "clever": {
        "name": "CleverLang",
        "tokens": 9773,
        "bytes": 115400,
        "build": null,
        "large": {
          "ms": 31.885117,
          "cpu": 31.607,
          "rss": 1832
        },
        "small": {
          "ms": 7.9048,
          "cpu": 7.759,
          "rss": 1832
        }
      },
      "mk": {
        "name": "Mk SIMD",
        "tokens": 1422,
        "bytes": 76216,
        "build": null,
        "large": {
          "ms": 37.595568,
          "cpu": 37.352,
          "rss": 756
        },
        "small": {
          "ms": 8.310679,
          "cpu": 8.176,
          "rss": 760
        }
      },
      "scalar": {
        "name": "Mk scalar",
        "tokens": 1422,
        "bytes": 72104,
        "build": null,
        "large": {
          "ms": 151.655964,
          "cpu": 151.062,
          "rss": 556
        },
        "small": {
          "ms": 30.32567,
          "cpu": 30.1,
          "rss": 556
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "words": {
    "cases": {
      "kern": {
        "name": "Kern (u64)",
        "tokens": 622,
        "bytes": 3154,
        "build": 0.686859,
        "large": {
          "ms": 55.247829,
          "cpu": 40.552,
          "rss": 556
        },
        "small": {
          "ms": 21.047294,
          "cpu": 13.65,
          "rss": 548
        },
        "buildCpu": 0.529,
        "buildRss": 752
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 57.785929,
        "large": {
          "ms": 18.768922,
          "cpu": 17.63,
          "rss": 1816
        },
        "small": {
          "ms": 5.086322,
          "cpu": 4.626,
          "rss": 1816
        },
        "buildCpu": 56.964,
        "buildRss": 110944
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 160.803767,
        "large": {
          "ms": 31.545754,
          "cpu": 24.413,
          "rss": 2140
        },
        "small": {
          "ms": 10.96793,
          "cpu": 7.407,
          "rss": 2124
        },
        "buildCpu": 244.862,
        "buildRss": 136948
      },
      "rowKern": {
        "name": "Kern (row)",
        "tokens": 318,
        "bytes": 2134,
        "build": 0.58468,
        "large": {
          "ms": 710.035306,
          "cpu": 674.593,
          "rss": 556
        },
        "small": {
          "ms": 202.260326,
          "cpu": 171.913,
          "rss": 556
        },
        "buildCpu": 0.449,
        "buildRss": 552
      },
      "c": {
        "name": "C",
        "tokens": 354,
        "bytes": 14504,
        "build": 55.098092,
        "large": {
          "ms": 316.412888,
          "cpu": 313.923,
          "rss": 1816
        },
        "small": {
          "ms": 62.468144,
          "cpu": 61.525,
          "rss": 1816
        },
        "buildCpu": 54.522,
        "buildRss": 109788
      },
      "objc": {
        "name": "ObjC",
        "tokens": 450,
        "bytes": 15096,
        "build": 52.900541,
        "large": {
          "ms": 309.957824,
          "cpu": 308.165,
          "rss": 2120
        },
        "small": {
          "ms": 57.374386,
          "cpu": 56.491,
          "rss": 2112
        },
        "buildCpu": 52.292,
        "buildRss": 111364
      },
      "asm": {
        "name": "ASM x86-64",
        "tokens": 574,
        "bytes": 14496,
        "build": 57.212335,
        "large": {
          "ms": 462.648206,
          "cpu": 459.325,
          "rss": 1816
        },
        "small": {
          "ms": 86.867683,
          "cpu": 85.892,
          "rss": 1816
        },
        "buildCpu": 56.449,
        "buildRss": 107016
      },
      "rust": {
        "name": "Rust",
        "tokens": 403,
        "bytes": 371872,
        "build": 141.060952,
        "large": {
          "ms": 378.147859,
          "cpu": 364.808,
          "rss": 2148
        },
        "small": {
          "ms": 78.644441,
          "cpu": 68.491,
          "rss": 2120
        },
        "buildCpu": 151.752,
        "buildRss": 125548
      },
      "swift": {
        "name": "Swift",
        "tokens": 219,
        "bytes": 16408,
        "build": 288.03688,
        "large": {
          "ms": 672.668623,
          "cpu": 665.04,
          "rss": 9888
        },
        "small": {
          "ms": 171.582837,
          "cpu": 138.969,
          "rss": 9884
        },
        "buildCpu": 286.745,
        "buildRss": 144284
      },
      "go": {
        "name": "Go",
        "tokens": 251,
        "bytes": 1597602,
        "build": 63.629384,
        "large": {
          "ms": 340.757406,
          "cpu": 326.44,
          "rss": 2032
        },
        "small": {
          "ms": 91.847295,
          "cpu": 79.964,
          "rss": 2032
        },
        "buildCpu": 113.631,
        "buildRss": 54956
      },
      "zig": {
        "name": "Zig",
        "tokens": 317,
        "bytes": 7112,
        "build": 122.613658,
        "large": {
          "ms": 415.723233,
          "cpu": 413.321,
          "rss": 2056
        },
        "small": {
          "ms": 74.84621,
          "cpu": 73.703,
          "rss": 2056
        },
        "buildCpu": 158.065,
        "buildRss": 108532
      },
      "bunexe": {
        "name": "Bun Compiled",
        "tokens": 271,
        "bytes": 109209776,
        "build": 101.847563,
        "large": {
          "ms": 400.923111,
          "cpu": 397.876,
          "rss": 48728
        },
        "small": {
          "ms": 96.343265,
          "cpu": 95.157,
          "rss": 48080
        },
        "buildCpu": 98.71,
        "buildRss": 227516
      },
      "clever": {
        "name": "CleverLang",
        "tokens": 9773,
        "bytes": 115400,
        "build": 1021.087187,
        "large": {
          "ms": 51.877479,
          "cpu": 50.693,
          "rss": 1832
        },
        "small": {
          "ms": 14.15582,
          "cpu": 13.436,
          "rss": 1832
        },
        "buildCpu": 1131.611,
        "buildRss": 141880
      },
      "mk": {
        "name": "Mk SIMD",
        "tokens": 1422,
        "bytes": 76216,
        "build": 5.580857,
        "large": {
          "ms": 61.541182,
          "cpu": 60.351,
          "rss": 756
        },
        "small": {
          "ms": 14.500689,
          "cpu": 13.683,
          "rss": 556
        },
        "buildCpu": 5.651,
        "buildRss": 15244
      },
      "scalar": {
        "name": "Mk scalar",
        "tokens": 1422,
        "bytes": 72104,
        "build": 5.612406,
        "large": {
          "ms": 241.695472,
          "cpu": 240.082,
          "rss": 544
        },
        "small": {
          "ms": 52.50545,
          "cpu": 48.915,
          "rss": 756
        },
        "buildCpu": 5.845,
        "buildRss": 15376
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "focus": {
    "cases": {
      "kern": {
        "name": "Kern buffered",
        "tokens": 686,
        "bytes": 3440,
        "build": 0.707246,
        "buildCpu": 0.563,
        "buildRss": 752,
        "large": {
          "ms": 18.484578,
          "cpu": 18.239,
          "rss": 760
        },
        "small": {
          "ms": 4.976417,
          "cpu": 4.84,
          "rss": 756
        }
      },
      "direct": {
        "name": "Kern direct",
        "tokens": 622,
        "bytes": 3046,
        "build": 0.683028,
        "buildCpu": 0.563,
        "buildRss": 756,
        "large": {
          "ms": 30.063324,
          "cpu": 23.081,
          "rss": 756
        },
        "small": {
          "ms": 9.949779,
          "cpu": 6.751,
          "rss": 556
        }
      },
      "oldBuffer": {
        "name": "Prior buffered",
        "tokens": 686,
        "bytes": 3548,
        "build": 0.746174,
        "buildCpu": 0.574,
        "buildRss": 552,
        "large": {
          "ms": 20.740874,
          "cpu": 20.502,
          "rss": 556
        },
        "small": {
          "ms": 5.253619,
          "cpu": 5.131,
          "rss": 756
        }
      },
      "oldDirect": {
        "name": "Prior direct",
        "tokens": 622,
        "bytes": 3154,
        "build": 0.732298,
        "buildCpu": 0.587,
        "buildRss": 756,
        "large": {
          "ms": 32.300014,
          "cpu": 24.795,
          "rss": 760
        },
        "small": {
          "ms": 10.535005,
          "cpu": 7.263,
          "rss": 552
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 55.724444,
        "buildCpu": 55.037,
        "buildRss": 110944,
        "large": {
          "ms": 11.896574,
          "cpu": 11.746,
          "rss": 1816
        },
        "small": {
          "ms": 3.083228,
          "cpu": 2.976,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 155.14967,
        "buildCpu": 236.788,
        "buildRss": 136900,
        "large": {
          "ms": 18.970439,
          "cpu": 14.959,
          "rss": 2140
        },
        "small": {
          "ms": 6.680392,
          "cpu": 4.695,
          "rss": 2144
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "registers": {
    "cases": {
      "kern": {
        "name": "Kern buffered",
        "tokens": 686,
        "bytes": 3334,
        "build": 0.725481,
        "buildCpu": 0.562,
        "buildRss": 752,
        "large": {
          "ms": 15.568896,
          "cpu": 15.37,
          "rss": 556
        },
        "small": {
          "ms": 4.29109,
          "cpu": 4.128,
          "rss": 756
        }
      },
      "direct": {
        "name": "Kern direct",
        "tokens": 622,
        "bytes": 2940,
        "build": 0.700169,
        "buildCpu": 0.53,
        "buildRss": 540,
        "large": {
          "ms": 25.140513,
          "cpu": 18.786,
          "rss": 556
        },
        "small": {
          "ms": 8.693789,
          "cpu": 5.857,
          "rss": 760
        }
      },
      "oldBuffer": {
        "name": "Prior buffered",
        "tokens": 686,
        "bytes": 3440,
        "build": 0.707585,
        "buildCpu": 0.557,
        "buildRss": 544,
        "large": {
          "ms": 18.304704,
          "cpu": 18.048,
          "rss": 556
        },
        "small": {
          "ms": 4.790033,
          "cpu": 4.659,
          "rss": 556
        }
      },
      "oldDirect": {
        "name": "Prior direct",
        "tokens": 622,
        "bytes": 3046,
        "build": 0.755057,
        "buildCpu": 0.573,
        "buildRss": 544,
        "large": {
          "ms": 29.414873,
          "cpu": 22.547,
          "rss": 552
        },
        "small": {
          "ms": 9.525414,
          "cpu": 6.582,
          "rss": 760
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 54.111015,
        "buildCpu": 53.278,
        "buildRss": 111116,
        "large": {
          "ms": 11.552756,
          "cpu": 11.325,
          "rss": 1816
        },
        "small": {
          "ms": 3.010572,
          "cpu": 2.894,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 148.20001,
        "buildCpu": 224.344,
        "buildRss": 137256,
        "large": {
          "ms": 17.852371,
          "cpu": 14.262,
          "rss": 2272
        },
        "small": {
          "ms": 6.497195,
          "cpu": 4.549,
          "rss": 2120
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "calls": {
    "cases": {
      "kern": {
        "name": "Kern buffered",
        "tokens": 686,
        "bytes": 3153,
        "build": 0.792404,
        "buildCpu": 0.664,
        "buildRss": 552,
        "large": {
          "ms": 18.9383,
          "cpu": 18.653,
          "rss": 552
        },
        "small": {
          "ms": 5.258202,
          "cpu": 5.059,
          "rss": 556
        }
      },
      "direct": {
        "name": "Kern direct",
        "tokens": 622,
        "bytes": 2759,
        "build": 0.760385,
        "buildCpu": 0.633,
        "buildRss": 552,
        "large": {
          "ms": 30.444039,
          "cpu": 22.805,
          "rss": 556
        },
        "small": {
          "ms": 11.179539,
          "cpu": 7.31,
          "rss": 556
        }
      },
      "oldBuffer": {
        "name": "Prior buffered",
        "tokens": 686,
        "bytes": 3334,
        "build": 0.782066,
        "buildCpu": 0.633,
        "buildRss": 552,
        "large": {
          "ms": 20.361482,
          "cpu": 20.121,
          "rss": 552
        },
        "small": {
          "ms": 5.864598,
          "cpu": 5.663,
          "rss": 756
        }
      },
      "oldDirect": {
        "name": "Prior direct",
        "tokens": 622,
        "bytes": 2940,
        "build": 0.752172,
        "buildCpu": 0.631,
        "buildRss": 552,
        "large": {
          "ms": 33.988255,
          "cpu": 24.551,
          "rss": 756
        },
        "small": {
          "ms": 12.233959,
          "cpu": 8.16,
          "rss": 548
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 101.080439,
        "buildCpu": 96.949,
        "buildRss": 111228,
        "large": {
          "ms": 14.976896,
          "cpu": 14.624,
          "rss": 1816
        },
        "small": {
          "ms": 4.014746,
          "cpu": 3.853,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 281.122384,
        "buildCpu": 411.374,
        "buildRss": 138272,
        "large": {
          "ms": 25.050794,
          "cpu": 19.515,
          "rss": 2120
        },
        "small": {
          "ms": 8.73961,
          "cpu": 6.191,
          "rss": 2120
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "rotation": {
    "cases": {
      "kern": {
        "name": "Kern buffered",
        "tokens": 686,
        "bytes": 2999,
        "build": 1.094109,
        "buildCpu": 0.906,
        "buildRss": 544,
        "large": {
          "ms": 26.231948,
          "cpu": 25.903,
          "rss": 556
        },
        "small": {
          "ms": 7.579168,
          "cpu": 7.123,
          "rss": 552
        }
      },
      "direct": {
        "name": "Kern direct",
        "tokens": 622,
        "bytes": 2605,
        "build": 0.972057,
        "buildCpu": 0.827,
        "buildRss": 552,
        "large": {
          "ms": 48.025552,
          "cpu": 34.162,
          "rss": 544
        },
        "small": {
          "ms": 15.926035,
          "cpu": 10.588,
          "rss": 544
        }
      },
      "oldBuffer": {
        "name": "Prior buffered",
        "tokens": 686,
        "bytes": 3153,
        "build": 1.014168,
        "buildCpu": 0.864,
        "buildRss": 752,
        "large": {
          "ms": 31.346357,
          "cpu": 28.845,
          "rss": 760
        },
        "small": {
          "ms": 7.99876,
          "cpu": 7.701,
          "rss": 548
        }
      },
      "oldDirect": {
        "name": "Prior direct",
        "tokens": 622,
        "bytes": 2759,
        "build": 1.185321,
        "buildCpu": 0.997,
        "buildRss": 548,
        "large": {
          "ms": 50.162675,
          "cpu": 36.21,
          "rss": 552
        },
        "small": {
          "ms": 16.790599,
          "cpu": 10.831,
          "rss": 552
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 116.707079,
        "buildCpu": 108.741,
        "buildRss": 111212,
        "large": {
          "ms": 22.028101,
          "cpu": 21.528,
          "rss": 1816
        },
        "small": {
          "ms": 5.936868,
          "cpu": 5.704,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 284.445601,
        "buildCpu": 447.225,
        "buildRss": 137304,
        "large": {
          "ms": 38.283192,
          "cpu": 28.841,
          "rss": 2136
        },
        "small": {
          "ms": 13.411553,
          "cpu": 9.032,
          "rss": 2132
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "oriented": {
    "cases": {
      "kern": {
        "name": "Kern",
        "tokens": 1276,
        "bytes": 4888,
        "build": 64.205394,
        "buildCpu": 64.062,
        "buildRss": 38184,
        "large": {
          "ms": 9.89958,
          "cpu": 9.785,
          "rss": 756
        },
        "small": {
          "ms": 2.372325,
          "cpu": 2.289,
          "rss": 760
        }
      },
      "cWord": {
        "name": "C",
        "tokens": 911,
        "bytes": 14528,
        "build": 129.288646,
        "buildCpu": 127.885,
        "buildRss": 111652,
        "large": {
          "ms": 10.282859,
          "cpu": 10.135,
          "rss": 1816
        },
        "small": {
          "ms": 2.674654,
          "cpu": 2.574,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust",
        "tokens": 1259,
        "bytes": 382456,
        "build": 389.917564,
        "buildCpu": 551.378,
        "buildRss": 138444,
        "large": {
          "ms": 10.152275,
          "cpu": 10.028,
          "rss": 2368
        },
        "small": {
          "ms": 2.557159,
          "cpu": 2.471,
          "rss": 2140
        }
      },
      "kernFixed": {
        "name": "Kern fixed",
        "tokens": 994,
        "bytes": 4254,
        "build": 63.092567,
        "buildCpu": 62.671,
        "buildRss": 38164,
        "large": {
          "ms": 12.045966,
          "cpu": 11.922,
          "rss": 764
        },
        "small": {
          "ms": 3.267726,
          "cpu": 3.182,
          "rss": 756
        }
      },
      "cWordFixed": {
        "name": "C fixed",
        "tokens": 859,
        "bytes": 14528,
        "build": 125.004017,
        "buildCpu": 123.482,
        "buildRss": 111224,
        "large": {
          "ms": 12.177312,
          "cpu": 12.046,
          "rss": 1816
        },
        "small": {
          "ms": 3.719439,
          "cpu": 3.581,
          "rss": 1816
        }
      },
      "rustWordFixed": {
        "name": "Rust fixed",
        "tokens": 1185,
        "bytes": 382248,
        "build": 414.504478,
        "buildCpu": 589.061,
        "buildRss": 138212,
        "large": {
          "ms": 12.539087,
          "cpu": 12.406,
          "rss": 2516
        },
        "small": {
          "ms": 3.470889,
          "cpu": 3.365,
          "rss": 2120
        }
      },
      "kernPrior": {
        "name": "Kern prior",
        "tokens": 686,
        "bytes": 3536,
        "build": 1.408796,
        "buildCpu": 1.182,
        "buildRss": 752,
        "large": {
          "ms": 12.038802,
          "cpu": 11.923,
          "rss": 760
        },
        "small": {
          "ms": 3.181845,
          "cpu": 3.122,
          "rss": 552
        }
      },
      "cWordPrior": {
        "name": "C prior",
        "tokens": 605,
        "bytes": 14512,
        "build": 125.970156,
        "buildCpu": 124.665,
        "buildRss": 111140,
        "large": {
          "ms": 11.592184,
          "cpu": 11.448,
          "rss": 1816
        },
        "small": {
          "ms": 2.939755,
          "cpu": 2.846,
          "rss": 1816
        }
      },
      "rustWordPrior": {
        "name": "Rust prior",
        "tokens": 843,
        "bytes": 377384,
        "build": 360.122886,
        "buildCpu": 546.909,
        "buildRss": 136704,
        "large": {
          "ms": 18.2811,
          "cpu": 14.681,
          "rss": 2148
        },
        "small": {
          "ms": 7.467006,
          "cpu": 4.961,
          "rss": 2136
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "scan": {
    "cases": {
      "kern": {
        "name": "Kern scan",
        "tokens": 686,
        "bytes": 3536,
        "build": 1.382798,
        "buildCpu": 1.167,
        "buildRss": 752,
        "large": {
          "ms": 12.031172,
          "cpu": 11.911,
          "rss": 556
        },
        "small": {
          "ms": 3.051611,
          "cpu": 2.971,
          "rss": 552
        }
      },
      "direct": {
        "name": "Scan direct",
        "tokens": 622,
        "bytes": 3160,
        "build": 1.361163,
        "buildCpu": 1.134,
        "buildRss": 756,
        "large": {
          "ms": 18.88601,
          "cpu": 14.456,
          "rss": 760
        },
        "small": {
          "ms": 5.597698,
          "cpu": 4.006,
          "rss": 556
        }
      },
      "oldBuffer": {
        "name": "Prior stream",
        "tokens": 686,
        "bytes": 3396,
        "build": 1.411625,
        "buildCpu": 1.183,
        "buildRss": 752,
        "large": {
          "ms": 12.417888,
          "cpu": 12.287,
          "rss": 552
        },
        "small": {
          "ms": 3.171639,
          "cpu": 3.082,
          "rss": 548
        }
      },
      "oldDirect": {
        "name": "Prior direct",
        "tokens": 622,
        "bytes": 3020,
        "build": 1.360121,
        "buildCpu": 1.134,
        "buildRss": 548,
        "large": {
          "ms": 19.495497,
          "cpu": 14.908,
          "rss": 556
        },
        "small": {
          "ms": 6.292599,
          "cpu": 4.357,
          "rss": 756
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 119.296628,
        "buildCpu": 117.726,
        "buildRss": 111152,
        "large": {
          "ms": 11.504908,
          "cpu": 11.366,
          "rss": 1816
        },
        "small": {
          "ms": 3.004431,
          "cpu": 2.899,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 349.137107,
        "buildCpu": 545.169,
        "buildRss": 136912,
        "large": {
          "ms": 18.697478,
          "cpu": 14.858,
          "rss": 2120
        },
        "small": {
          "ms": 6.609694,
          "cpu": 4.6,
          "rss": 2128
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "stream": {
    "cases": {
      "kern": {
        "name": "Kern stream",
        "tokens": 686,
        "bytes": 3396,
        "build": 1.432294,
        "buildCpu": 1.262,
        "buildRss": 752,
        "large": {
          "ms": 14.745907,
          "cpu": 14.581,
          "rss": 548
        },
        "small": {
          "ms": 3.649027,
          "cpu": 3.519,
          "rss": 556
        }
      },
      "direct": {
        "name": "Stream direct",
        "tokens": 622,
        "bytes": 3020,
        "build": 1.44593,
        "buildCpu": 1.241,
        "buildRss": 544,
        "large": {
          "ms": 23.56597,
          "cpu": 17.411,
          "rss": 556
        },
        "small": {
          "ms": 7.945411,
          "cpu": 5.062,
          "rss": 756
        }
      },
      "oldBuffer": {
        "name": "Prior SIMD",
        "tokens": 686,
        "bytes": 3207,
        "build": 1.363422,
        "buildCpu": 1.186,
        "buildRss": 552,
        "large": {
          "ms": 14.65374,
          "cpu": 14.497,
          "rss": 556
        },
        "small": {
          "ms": 3.81413,
          "cpu": 3.708,
          "rss": 556
        }
      },
      "oldDirect": {
        "name": "Prior direct",
        "tokens": 622,
        "bytes": 2831,
        "build": 1.400967,
        "buildCpu": 1.175,
        "buildRss": 552,
        "large": {
          "ms": 24.188798,
          "cpu": 18.029,
          "rss": 556
        },
        "small": {
          "ms": 8.287199,
          "cpu": 5.469,
          "rss": 552
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 127.512764,
        "buildCpu": 125.719,
        "buildRss": 111096,
        "large": {
          "ms": 13.421231,
          "cpu": 13.261,
          "rss": 1816
        },
        "small": {
          "ms": 3.438135,
          "cpu": 3.285,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 320.419863,
        "buildCpu": 484.072,
        "buildRss": 137016,
        "large": {
          "ms": 22.328612,
          "cpu": 17.337,
          "rss": 2140
        },
        "small": {
          "ms": 7.969151,
          "cpu": 5.394,
          "rss": 2152
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "vector": {
    "cases": {
      "kern": {
        "name": "Kern SIMD",
        "tokens": 686,
        "bytes": 3207,
        "build": 1.379577,
        "buildCpu": 1.153,
        "buildRss": 548,
        "large": {
          "ms": 13.290259,
          "cpu": 13.152,
          "rss": 552
        },
        "small": {
          "ms": 3.51294,
          "cpu": 3.418,
          "rss": 760
        }
      },
      "direct": {
        "name": "SIMD direct",
        "tokens": 622,
        "bytes": 2831,
        "build": 1.334907,
        "buildCpu": 1.129,
        "buildRss": 548,
        "large": {
          "ms": 22.409866,
          "cpu": 16.612,
          "rss": 556
        },
        "small": {
          "ms": 7.55333,
          "cpu": 4.96,
          "rss": 548
        }
      },
      "oldBuffer": {
        "name": "Kern scalar",
        "tokens": 686,
        "bytes": 2862,
        "build": 1.429006,
        "buildCpu": 1.185,
        "buildRss": 752,
        "large": {
          "ms": 14.40847,
          "cpu": 14.283,
          "rss": 552
        },
        "small": {
          "ms": 3.845035,
          "cpu": 3.752,
          "rss": 760
        }
      },
      "oldDirect": {
        "name": "Scalar direct",
        "tokens": 622,
        "bytes": 2486,
        "build": 1.355798,
        "buildCpu": 1.154,
        "buildRss": 552,
        "large": {
          "ms": 23.373013,
          "cpu": 17.551,
          "rss": 764
        },
        "small": {
          "ms": 7.983018,
          "cpu": 5.34,
          "rss": 760
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 122.294849,
        "buildCpu": 120.509,
        "buildRss": 111204,
        "large": {
          "ms": 12.124946,
          "cpu": 12.0,
          "rss": 1816
        },
        "small": {
          "ms": 3.089714,
          "cpu": 2.978,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 351.937368,
        "buildCpu": 534.708,
        "buildRss": 137100,
        "large": {
          "ms": 19.822889,
          "cpu": 15.519,
          "rss": 2140
        },
        "small": {
          "ms": 7.021689,
          "cpu": 4.814,
          "rss": 2136
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  },
  "optimized": {
    "cases": {
      "kern": {
        "name": "Kern --opt",
        "tokens": 686,
        "bytes": 2862,
        "build": 1.150165,
        "buildCpu": 0.984,
        "buildRss": 760,
        "large": {
          "ms": 17.296573,
          "cpu": 17.092,
          "rss": 756
        },
        "small": {
          "ms": 5.067075,
          "cpu": 4.921,
          "rss": 556
        }
      },
      "direct": {
        "name": "Opt direct",
        "tokens": 622,
        "bytes": 2486,
        "build": 1.086127,
        "buildCpu": 0.878,
        "buildRss": 544,
        "large": {
          "ms": 28.32241,
          "cpu": 20.841,
          "rss": 756
        },
        "small": {
          "ms": 10.699123,
          "cpu": 7.181,
          "rss": 556
        }
      },
      "oldBuffer": {
        "name": "Kern default",
        "tokens": 686,
        "bytes": 2999,
        "build": 1.124836,
        "buildCpu": 0.894,
        "buildRss": 548,
        "large": {
          "ms": 17.633784,
          "cpu": 17.46,
          "rss": 548
        },
        "small": {
          "ms": 4.881869,
          "cpu": 4.753,
          "rss": 556
        }
      },
      "oldDirect": {
        "name": "Default direct",
        "tokens": 622,
        "bytes": 2605,
        "build": 1.18781,
        "buildCpu": 0.997,
        "buildRss": 552,
        "large": {
          "ms": 29.226442,
          "cpu": 21.739,
          "rss": 756
        },
        "small": {
          "ms": 10.339155,
          "cpu": 7.056,
          "rss": 756
        }
      },
      "cWord": {
        "name": "C (u64)",
        "tokens": 605,
        "bytes": 14512,
        "build": 119.513034,
        "buildCpu": 107.198,
        "buildRss": 111168,
        "large": {
          "ms": 15.399429,
          "cpu": 15.175,
          "rss": 1816
        },
        "small": {
          "ms": 4.074259,
          "cpu": 3.942,
          "rss": 1816
        }
      },
      "rustWord": {
        "name": "Rust (u64)",
        "tokens": 843,
        "bytes": 377384,
        "build": 396.514406,
        "buildCpu": 563.283,
        "buildRss": 136976,
        "large": {
          "ms": 23.601136,
          "cpu": 18.752,
          "rss": 2144
        },
        "small": {
          "ms": 8.909242,
          "cpu": 6.239,
          "rss": 2292
        }
      }
    },
    "model": "Intel(R) Core(TM) i9-14900HX",
    "rounds": 30,
    "large": {
      "words": 88,
      "pairs": 3828,
      "total": 1454164,
      "sha256": "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb",
      "output": "542dc9dbcf291c63506e0fe8f7c96d286d0fe6b8a2f4c83134b19d73b0c8ec53",
      "note": "3,828 pairs  /  30 blocks  /  i9-14900HX"
    },
    "small": {
      "words": 72,
      "pairs": 2556,
      "total": 554324,
      "sha256": "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb",
      "output": "285411eee0ae08eacf7dc39b09022ae685f28d09089b2c2b2df953b18efd61d7",
      "note": "2,556 pairs  /  30 blocks  /  i9-14900HX"
    }
  }
};
if (typeof module !== "undefined") module.exports = raceData;
