"""Repeat the 24-command comparison with the checked division compiler."""

from pathlib import Path

from evaluation.cli import joint, typed

DESIGN = typed.DESIGN._replace(
    archive=Path("bench/cli-recheck.json"),
    revision="71b81862944fc4ed0258e81a3e5d27bf917884f0",
    pins={
        **typed.PINS,
        "binaries": "1fe30cbb0a91cd57b52bf2d2617c634eed7fdc75fed183bfe70f6ca08165df2d",
        "sources": "11dd0598bc54c2a160de2014dce39ad551bf4514fa7227b094c89c9dd5680c1c",
    },
)

if __name__ == "__main__":
    joint.main(DESIGN, __doc__)
