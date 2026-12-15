"""Compile and repeat matched row comparisons against a pinned previous build."""
from dataclasses import dataclass
import json
from pathlib import Path
import platform

from build import SRC
from count import encoded
from counter_memory import identity
import records_native
import scan_build as peers
import scan_probes as p


@dataclass(frozen=True)
class Comparison:
    folder: Path
    baseline: str
    previous: Path
    archive: Path
    selected: str
    sources: dict

    def controls(self, data):
        reference = json.loads(self.archive.read_text())
        for name in peers.NAMES:
            old = "Slop" if name == "Prior" else name
            for key in ("original","modules"):
                if name in ("Slop","Copy"):
                    if data[key][name] != data[key]["Slop"]:
                        raise ValueError("Changed Slop copy")
                elif data[key][name] != reference[key][old]:
                    raise ValueError(f"Changed {name} {key}")

    def build(self, probes):
        here = self.folder
        here.mkdir(parents=True,exist_ok=True)
        saved = p.HERE, peers.HERE, records_native.HERE
        try:
            p.HERE = peers.HERE = records_native.HERE = here
            specs, files = {}, {}
            for name, symbol in peers.build_peers().items():
                files[name], specs[name] = peers.peer(name,symbol)
            for name, exe in (("Slop","./slop"),("Copy","./slop"),("Prior",self.previous)):
                batch, leaf = p.compile_slop(exe,name)
                files[name], specs[name], result = p.slop(name,batch,leaf)
                if batch != result:
                    raise ValueError("Changed Slop loop")
            if specs["Slop"] != probes[self.selected]:
                raise ValueError("Compiler differs from probe")
            modules = {n:specs[n] for n in peers.NAMES}
            originals = {n:identity((here / (n+".wasm")).read_bytes()) for n in peers.NAMES}
            build = dict(baseline=self.baseline, versions=peers.compilers(), machine=platform.machine(),
                         sources=self.sources, original=originals, modules=modules)
            self.controls(build)
            build["native"] = {n:records_native.inspect(n,spec) for n,spec in modules.items()}
            (here / "builds.json").write_text(json.dumps(build,indent=2)+"\n")
            return {n:files[n] for n in peers.NAMES}, modules
        finally:
            p.HERE, peers.HERE, records_native.HERE = saved

    def replay(self):
        build = json.loads((self.folder / "builds.json").read_text())
        sample = json.loads((self.folder / "runs.json").read_text())
        self.controls(build)
        if (sample["sources"] != self.sources or build["sources"] != self.sources
                or sample["modules"] != build["modules"] or list(build["modules"]) != list(peers.NAMES)):
            raise ValueError("Changed build or sample")
        files = {}
        for name, spec in build["modules"].items():
            raw = (self.folder / (name+".driver.wasm")).read_bytes()
            if identity(raw) != spec["driver"]:
                raise ValueError(f"Changed {name} driver")
            files[name] = encoded(raw)
        return files, build["modules"]


def sources():
    return {**peers.sources(),"row_comparison.py":identity((SRC/"row_comparison.py").read_bytes())}
