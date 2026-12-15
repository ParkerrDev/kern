"""Rank disk usage with local directory totals, the earlier build and Blood."""
import json
from pathlib import Path
import subprocess

from evaluation.cli import paired, ranked

ARCHIVE = Path("bench/cli-settled.json")
NAMES = (*paired.NAMES, "Previous")
JOBS = ranked.JOBS
REVISION = "ab98ddce40835e2a3b4e1fb60c1211b71a203ef7"
PINS = {**ranked.source.PINS,
        "compiler_image": "ba94bdb7ba2471ae35a0c8ea3675c15fe2a9d8b66d837240bdbf3a82c736faf9",
        "sources": "c65aa1066bbf8c092774c4521632ed5e7cb04319bae79911640d46dc8a471c23",
        "binaries": "c02235f73ec025a3c8b0ffd642c2fc7227958ab3b6461fecd56e6ae71567fe78",
        "commands": "47389545fcd454013be10ae284d25967f03bd128b417511e9e9990cfbf80dae6"}


def commands():
    pairs = ranked.commands()
    for pair in pairs.values():
        pair["Previous"] = ["/previous", *pair["SlopLang"][1:]]
    return pairs


def transfers(box, pair, key, expected):
    # Untimed, separately built probes report the actual received byte
    # count in place of the scan timer. Compare the rest of both reports.
    result = {}
    reference = None
    for name, probe in (("SlopLang", "/current-count"), ("Previous", "/prior-count")):
        args = [*box[:-1], probe, *pair[name][1:]]
        raw = subprocess.check_output(args, stdin=subprocess.DEVNULL, timeout=60)
        ranked.source.verify(raw, key, expected)
        report = json.loads(raw)
        result[name] = report.pop("scan_ms")
        if reference is not None and report != reference:
            raise ValueError((key, "changed ranking or tie order"))
        reference = report
    return result


class Settled(ranked.Ranked):
    rounds = 60

    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        for name, stem in (("previous", "prior"), ("current-count", "ldu"), ("prior-count", "prior")):
            src = frozen / "utilities" / (stem + ".pig")
            if name.endswith("-count"):
                text = src.read_text()
                if text.count("numeric(elapsed);") != 1:
                    raise ValueError("cannot instrument the transfer size")
                src = work / (name + ".pig")
                src.write_text(text.replace("numeric(elapsed);",
                    'if elapsed<0 { fail("clock"); } numeric(received);'))
            pins[src] = info["sources"][name] = paired.digest(src)
            binary = tools[name] = work / name
            subprocess.run([frozen / "slop", "build", src, *self.flags, "-o", binary], check=True)
            pins[binary] = paired.digest(binary)
            info["binaries"][name] = [pins[binary], binary.stat().st_size]
        return tools, pins, info

    def supplement(self, data, boxes, progress):
        data["transfers"] = {key: transfers(boxes[key], data["commands"][key], key, data["fixture"][key])
                             for key, (_, width, *_) in self.jobs.items() if width > 1}
        print(json.dumps({"transfers": data["transfers"]}), file=progress, flush=True)
        super().supplement(data, boxes, progress)

    def checked(self, data):
        scores = super().checked(data)
        keys = {key for key, (_, width, *_) in self.jobs.items() if width > 1}
        counts = data["transfers"]
        if set(counts) != keys or any(set(row) != {"SlopLang", "Previous"} or
                any(type(n) is not int or not 0 < n <= 100663296 for n in row.values()) for row in counts.values()):
            raise ValueError("incomplete worker transfer counts")
        return scores


study = Settled(ARCHIVE, REVISION, PINS, "ldu", "bdu", JOBS, commands, ranked.source.inputs, NAMES)
checked = study.checked
export = study.export


if __name__ == "__main__":
    study.run(__doc__)
