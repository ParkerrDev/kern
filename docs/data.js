const kernData = {
  "checks": [
    {
      "cap": 99,
      "exact": false,
      "source": "fn main(x) = min(max(x,0),99)",
      "path": "examples/ceiling.laws.kn",
      "law": "never outside(x) = main(x)<0 || main(x)>100",
      "output": 99,
      "error": null
    },
    {
      "cap": 99,
      "exact": true,
      "source": "fn main(x) = min(max(x,0),99)",
      "path": "bench/clamp.laws.kn",
      "law": "law bounded(x) = main(x)==if x<0 { 0 } else { if x>100 { 100 } else { x } }",
      "output": 99,
      "error": "E34"
    },
    {
      "cap": 100,
      "exact": false,
      "source": "fn main(x) = min(max(x,0),100)",
      "path": "examples/ceiling.laws.kn",
      "law": "never outside(x) = main(x)<0 || main(x)>100",
      "output": 100,
      "error": null
    },
    {
      "cap": 100,
      "exact": true,
      "source": "fn main(x) = min(max(x,0),100)",
      "path": "bench/clamp.laws.kn",
      "law": "law bounded(x) = main(x)==if x<0 { 0 } else { if x>100 { 100 } else { x } }",
      "output": 100,
      "error": null
    },
    {
      "cap": 101,
      "exact": false,
      "source": "fn main(x) = min(max(x,0),101)",
      "path": "examples/ceiling.laws.kn",
      "law": "never outside(x) = main(x)<0 || main(x)>100",
      "output": 101,
      "error": "E35"
    },
    {
      "cap": 101,
      "exact": true,
      "source": "fn main(x) = min(max(x,0),101)",
      "path": "bench/clamp.laws.kn",
      "law": "law bounded(x) = main(x)==if x<0 { 0 } else { if x>100 { 100 } else { x } }",
      "output": 101,
      "error": "E34"
    }
  ],
  "metrics": {
    "Kern": {
      "program": 18.666666666666668,
      "task": 56.333333333333336,
      "result": 56.333333333333336,
      "bytes": 514,
      "build": 0.467801,
      "process": 326.5965,
      "rss": 16
    },
    "C": {
      "program": 100.66666666666667,
      "task": 138.33333333333334,
      "result": 138.33333333333334,
      "bytes": 14496,
      "build": 27.628813,
      "process": 569.7245,
      "rss": 1988
    },
    "C++": {
      "program": 105.33333333333333,
      "task": 143.0,
      "result": 143.0,
      "bytes": 14480,
      "build": 165.804796,
      "process": 1278.3055,
      "rss": 4212
    },
    "Rust": {
      "program": 121.0,
      "task": 158.66666666666666,
      "result": 158.66666666666666,
      "bytes": 371592,
      "build": 113.875855,
      "process": 749.7395,
      "rss": 2352
    },
    "Strict": {
      "program": 46.666666666666664,
      "task": 84.33333333333333,
      "result": 84.33333333333333,
      "bytes": 623,
      "build": 9.539268,
      "process": 333.2815,
      "rss": 16
    },
    "Bend": {
      "program": 217.33333333333334,
      "task": 255.0,
      "result": 255.0,
      "bytes": 50064,
      "build": 429.19225,
      "process": 809.0225,
      "rss": 2520
    },
    "Go": {
      "program": 87.66666666666667,
      "task": 125.33333333333333,
      "result": 125.33333333333333,
      "bytes": 1601698,
      "build": 58.594659,
      "process": 1472.5810000000001,
      "rss": 2532
    },
    "Lean": {
      "program": 62.0,
      "task": 99.66666666666667,
      "result": 99.66666666666667,
      "bytes": 4484400,
      "build": 347.716622,
      "process": 2862.314,
      "rss": 9304
    },
    "Swift": {
      "program": 39.333333333333336,
      "task": 77.0,
      "result": 77.0,
      "bytes": 22368,
      "build": 295.87786,
      "process": 2655.3145000000004,
      "rss": 9696
    },
    "Zig": {
      "program": 149.33333333333334,
      "task": 187.0,
      "result": 187.0,
      "bytes": 6008,
      "build": 89.450569,
      "process": 730.0925,
      "rss": 2176
    },
    "Zero": {
      "program": 172.0,
      "task": 209.66666666666666,
      "result": 209.66666666666666,
      "bytes": 36296,
      "build": 27.796782,
      "process": 573.984,
      "rss": 1676
    },
    "Python": {
      "program": 21.333333333333332,
      "task": 59.0,
      "result": 59.0,
      "bytes": null,
      "build": null,
      "process": 9562.022,
      "rss": 10052
    },
    "Ruby": {
      "program": 20.0,
      "task": 57.666666666666664,
      "result": 57.666666666666664,
      "bytes": null,
      "build": null,
      "process": 25984.722,
      "rss": 13364
    },
    "Lua": {
      "program": 30.333333333333332,
      "task": 68.0,
      "result": 68.0,
      "bytes": null,
      "build": null,
      "process": 814.0699999999999,
      "rss": 2680
    }
  }
};
