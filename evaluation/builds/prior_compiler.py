"""Recreate the archived compilers from verified sources in a private tree."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import tempfile

from . import HERE, ROOT, sha


def prior_sources():
    # The two runs immediately before sequence induction built the same
    # compiler from the same assembly closure. Verify its exact hashes.
    raw = (HERE/"history/frontier-development.json").read_bytes()
    if sha(raw) != "39fd6497a81a1a34c10f29da87fd4dcce53c7f82a53ddca0f88dc461e61b96e6":
        raise ValueError("prior build archive changed")
    row = next(x for x in json.loads(raw)["observations"] if x["state"]=="cold_deps")
    return {path:data["sha256"] for path,data in row["prepared"].items()
            if path.startswith(("src/","native/"))}


def seq_sources():
    raw = (HERE/"history/seq-development.json").read_bytes()
    if sha(raw) != "086814eb2c81e79eddf4198b2e89b8c126c69f498a3a822ed3c92c762f4f4034":
        raise ValueError("sequence build archive changed")
    row = next(x for x in json.loads(raw)["observations"] if x["state"]=="cold_deps")
    return {path:data["sha256"] for path,data in row["prepared"].items()
            if path.startswith(("src/","native/"))}


# Trace, release lock and reverse patch for each reconstructible cross compiler.
CROSS = {
    "pool": ("d7e46d4246a660048a8f0014c5b5621cf2093123bd1eac060f92a371caa89d2e",
             "3a89ae46a4af502b628c8afbee4e314f4541c655f93f717c5a23bc52d161c30e",
             "f6825f8853faa7f997704b6226e009707ea21e4bb8db00e39a18fe3ada13670a"),
    "slices": ("5c4902a67a8b663d49d44af7103fa051d87f313231b716a1e582a7c00bd2a172",
               "18bf363b1ed335afd72663a7093458bbdf72104269949cce03266927021054b3",
               "96b7353ba6981ea7eba4944af992893dde1572b517cd3d17d5a2fd7ae354816a"),
    "maps": ("d6a51a53122e52908e813e15bd34b99abf2ef394ac2b4fc70863bbe14b87e51b",
             "140cbf2f81a5df3f94ac9b048d0c59afba07d54ba404d87a082875761fd8595e",
             "f4352169b988f37953a5dee588ba90b8ecd509e39ed0b953486e411deea91350"),
    "decimal": ("7f09a04c24b77ce5dc7aecec5c523e5af6b5eaf280a8fb6020e30d9d080d4037",
                "7ae61c3c2d2586e1498a427509f54a0cff5211944a2109532097e8f7b5645407",
                "67e55910e7e96eae2e5e57a4e627b7f70e792d9346f03025e682a2b61a54a915"),
    "fields": ("98ce273ae00dbb3d6c25d8d410b7454a6cb15d8e8ba93e5d73a54d68abeb8ba1",
               "34c7853c274dc1248d8b16b54877de1cc1697a98e7e4f342733f3ad5d4dd669a",
               "97ad9861f3d9d6dffbff0b720d865a46053629b5f77bc198ed99361a5abf67fe"),
    "seek": ("37f888ff38477199bdbec2a6d7d6504422d5283c32811f1a560f40b854ff4796",
             "91c570e3cc08e320918ae0a06551e1bfb4921e0a62107fe9b8702f4ca7846b28",
             "d3f852803a37ed05a6e2f3b4bc8897ac6e0b9a9bc27ba662b359d6b8b1e4e8cc"),
    "gather": ("78e9413169ca0be297c179f203aa1eded1243e2954aaf7e3e6c1d9336d0c21dd",
             "ec63f794b68ba902c2577833a5fd6637fa8d056922c6ad39d5c0102e24e20f1c",
             "9b5ab2c5d2437ecbd118e2a4944616bc054c9e0a99c02e89a1833a1a6c38b26c"),
    "probe": ("f1b9b1ed9a04a12e3b6fbffe55b42f15d6e7d466919ceff60ce5aa6bedecd949",
             "7b56b12090b2e94f3b77877d1cbfb44cd1c67224676fe1fe4ca9b79dee9ddb57",
             "01615d050d9282a1a7aa9525559ccaf82499e5bda987f41f5add284b73007bfb"),
    "lanes": ("7bbaf7798bb5a1dc5f3e2b371500789456644beed5a61a86b510cf1475eb262a",
             "c2fde93c0c79a535dc1a99c0a65359d67d55ac75759de0a8823ee21d64470061",
             "549f12c919718c041ad7b16bc2d785303271454399433b39f657009b71fff775"),
    "owed": ("9270bf5a2b86011bddfcab9261947e4717b5c31fb07da9d23100e033de06ba74",
             "58c88dbc7e3260235f6ba50b75998bc6130542f7ca9564d93f3b08bd0d459d3f",
             "e5dc87cc0b13cab82d11c9afef8289324173a02899b01c868279b708fc53089e"),
    "radix": ("f0d09e981c32c799195e452106e2c0e653a81bf60ef20670f1ed8292f168c41e",
             "3c53e143da5713b30bddaf310643d33e8c3fe56c63f8480193b40f9f4d49f6c6",
             "b4ba4fb5fc9e7646ebc86ec38f0d59bfa86d6e77f92a47e5eb2cfe515c9156f7"),
    "lex": ("f758a88236518a7495e5ea80364a95aab8cdbc1cf840021a781abdc4d5c94e51",
             "b23db60083fa48f51681f480862970e6f991b9f45e235acace423409d5ef974b",
             "3358149d6da7279028f7a6f8733005dd24a84721ea50f8c7e04bb9aff8f61782"),
    "bits": ("b665fe258805bd555859e6ae739a103ee49f0a73c971e3df5276f83ba6840908",
             "69a13265e7c4e4d1a58a92768c1f32415eed80523834f777a928c6012003b2a5",
             "cf1e4e7f32191b5386f3d24eea3177095996a76c35661b9403ddea3999d20b07"),
    "order": ("1f14d6aaaa613d20963f252746f3740bb96bf529c8f96582052953692ddfec72",
             "51e33caadda437749a9f5be5383df0201305aa46304c14dbab6cd99b155c9877",
             "7310d9ced35b663f5e2923795f83bb3385c1e5308b09fa1e138c0c8245e96cb8"),
    "edges": ("06c2b3340987b5e724ccff283e13a75869b56d05446ec72d175c42132721f29b",
             "aa76f3bd721f401954feb5ad0a5a67d69477b144f480245b451f056a9b4e95a8",
             "358e8a9c302f901ae8ad6f9d5df53646dfacdc0bf3736333533c29e7a5248dfc"),
    "names": ("09830030d188435c9619b39b3f7625493021e8c519e0c3b0acfdcf7507759c24",
             "ee7dca82718d0b8e4e22af16c576028203dd7162088afa52875e11254cf0b3f2",
             "d2fa638c2d7e239c43996cc07ffebaa5dcc3af4afe09587e99058d88bca2ff39"),
    "tails": ("a6e2254bc09816f1994a10c5210448621701698268a7b3323e8596ee1557f227",
              "fb81f694ac18c00efcec209a9ba5d6c8af4b90c73135e5a3b49b85c2088170b6",
              "0e63bc800766221edafc41e5d1eecb37cae2080bc9ccb5f139c049363c3ad966"),
}


def inputs(name):
    raw = (HERE/f"history/{name}-development.json").read_bytes()
    if sha(raw) != CROSS[name][0]:
        raise ValueError(f"{name} compiler trace changed")
    row = next(x for x in json.loads(raw)["observations"] if x["state"]=="cold_deps")
    return {path:data["sha256"] for path,data in row["prepared"].items()
            if path.startswith(("src/","native/"))}


def pool_sources():
    return inputs("pool")


def slices_sources():
    return inputs("slices")


def maps_sources():
    return inputs("maps")


def decimal_sources():
    return inputs("decimal")


def fields_sources():
    return inputs("fields")


def seek_sources():
    return inputs("seek")


def gather_sources():
    return inputs("gather")


def probe_sources():
    return inputs("probe")


def lanes_sources():
    return inputs("lanes")


def owed_sources():
    return inputs("owed")


def radix_sources():
    return inputs("radix")


def lex_sources():
    return inputs("lex")


def bits_sources():
    return inputs("bits")


def order_sources():
    return inputs("order")


def edges_sources():
    return inputs("edges")


def names_sources():
    return inputs("names")


def cross_inputs(name):
    lock = (HERE/f"history/{name}-kern.lock").read_bytes()
    if sha(lock) != CROSS[name][1]:
        raise ValueError(f"{name} release lock changed")
    pins = {path:key for key,path in (line.split() for line in lock.decode().splitlines())}
    files = {path:key for path,key in pins.items()
             if path.startswith(("native/task/","native/aarch64/","src/"))}
    if not inputs(name).items() <= files.items():
        raise ValueError(f"{name} compiler and package inputs disagree")
    return files,pins["build/arm-templates.bin"]


def rollback(folder, name, pin, sources):
    delta = (HERE/f"history/{name}-source.patch").read_bytes()
    if sha(delta) != pin:
        raise ValueError("compiler source patch changed")
    subprocess.run(["patch", "-s", "-p1", "--batch", "--forward", "--fuzz=0"],
                   cwd=folder, input=delta, check=True, timeout=15)
    for path, expected in sources.items():
        if sha((folder/path).read_bytes()) != expected:
            raise ValueError(f"previous compiler input changed: {path}")


def selected_revision(flags):
    names = [name for name, enabled in flags.items() if enabled]
    if flags.keys() - {"seq", *CROSS} or len(names) > 1:
        raise ValueError("choose one revision")
    return names[0] if names else None


def startup_sources():
    blob = (HERE/"history/startup-source.json.gz").read_bytes()
    if sha(blob) != "a2180732ab1b0f0b6d8023b0da6c9b9001d803820c2dc1346ee8ca7ee1055ab4":
        raise ValueError("startup source snapshot changed")
    return json.loads(gzip.decompress(blob))


def restore(folder, **flags):
    selected = selected_revision(flags)
    # Patches are stored in chronological order. Walk them backwards
    # until reaching the requested, independently hashed source tree.
    sources,_ = cross_inputs(next(reversed(CROSS)))
    base = startup_sources()
    if base.keys() != sources.keys():
        raise ValueError("startup source inventory changed")
    for path in sources:
        target = folder/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base[path].encode())
    for version in reversed(CROSS):
        sources,_ = cross_inputs(version)
        rollback(folder,version,CROSS[version][2],sources)
        if version == selected:
            return version
    sources = seq_sources()
    rollback(folder,"seq","475349d44505ada8d64f9272f122bda6384e9db9ebc08ecc450355845e685408",sources)
    if selected != "seq":
        rollback(folder,"frontier","f58a7f7c980b3c870f3ba08a7761fae91a51c7df8b3d2454c5ea18fae55f5706",
                 prior_sources())


def templates(folder,name):
    _,expected = cross_inputs(name)
    out = folder/"build/arm-templates.bin"
    subprocess.run(["clang","--target=aarch64-linux-gnu","-c","native/aarch64/templates.s",
                    "-o","build/arm-templates.o"],cwd=folder,check=True,timeout=30)
    subprocess.run(["objcopy","-I","elf64-little","-O","binary","--only-section=.text",
                    "build/arm-templates.o",out],cwd=folder,check=True,timeout=30)
    if sha(out.read_bytes()) != expected:
        raise ValueError("previous arm templates changed")


def build(destination, *, cross=False, debug_root=ROOT, **flags):
    if cross and selected_revision(flags) not in CROSS:
        raise ValueError("cross builds require a revision with pinned ARM templates")
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name).resolve()
        version = restore(folder, **flags)
        (folder/"build").mkdir()
        if cross:
            templates(folder,version)
        flags = ["--defsym","ENABLE_ARM=1"] if cross else []
        obj = "build/cross.o" if cross else "build/kern.o"
        # The default matches a local build. Replay uses a fixed DWARF directory.
        subprocess.run(["as", "--64", "-g", *flags, f"--debug-prefix-map={folder}={debug_root}",
                        "src/kern.s", "-o", obj], cwd=folder, check=True, timeout=30)
        subprocess.run(["ld", "-z", "noexecstack", obj, "-o", "kern"],
                       cwd=folder, check=True, timeout=30)
        data = (folder/"kern").read_bytes()
        with destination.open("xb") as stream:
            stream.write(data)
        destination.chmod(0o700)
        return sha(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seq",action="store_true",help="rebuild the last compiler before pools")
    parser.add_argument("--pool",action="store_true",help="rebuild the last compiler before slices")
    parser.add_argument("--slices",action="store_true",help="rebuild the last compiler before maps")
    parser.add_argument("--maps",action="store_true",help="rebuild the last compiler before decimal parsing")
    parser.add_argument("--decimal",action="store_true",help="rebuild the last compiler before field streams")
    parser.add_argument("--fields",action="store_true",help="rebuild the last compiler before grouped byte scans")
    parser.add_argument("--seek",action="store_true",help="rebuild the compiler before strided map imports")
    parser.add_argument("--gather",action="store_true",help="rebuild the compiler before direct map probes")
    parser.add_argument("--probe",action="store_true",help="rebuild the compiler before cached search dispatch")
    parser.add_argument("--lanes",action="store_true",help="rebuild the compiler before required scalar updates")
    parser.add_argument("--owed",action="store_true",help="rebuild the compiler before packed record sorting")
    parser.add_argument("--radix",action="store_true",help="rebuild the compiler before accelerated byte comparisons")
    parser.add_argument("--lex",action="store_true",help="rebuild the compiler before paired sequence induction")
    parser.add_argument("--bits",action="store_true",help="rebuild the compiler before native order checking")
    parser.add_argument("--order",action="store_true",help="rebuild the compiler before overlapping comparison windows")
    parser.add_argument("--edges",action="store_true",help="rebuild the compiler before indexed name resolution")
    parser.add_argument("--names",action="store_true",help="rebuild the compiler before tail calls")
    parser.add_argument("--tails",action="store_true",help="rebuild before CRC dispatch at startup")
    parser.add_argument("--cross",action="store_true",help="include the prior ARM templates")
    options = vars(parser.parse_args())
    print(build(options.pop("output"), **options))
