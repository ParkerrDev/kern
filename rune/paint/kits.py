"""Cross-build reproducible Rune paint replay kits from a Linux checkout."""

import argparse
import json
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build, link
from rune.paint.backdrop_cases import cases as backdrop_cases
from rune.paint.blur_cases import cases as blur_cases
from rune.paint.build import HERE, ROOT, SCENE_LIMIT, unit
from rune.paint.capture import REVISION
from rune.paint.demo import backdrop, images
from rune.paint.demo import scene as mark
from rune.paint.image_cases import cases as image_cases
from rune.paint.replay import BACKDROP_COUNTS, BLUR_COUNTS, COUNTS, IMAGE_COUNTS
from rune.paint.scene import HEADER, RECORD, pack
from rune.paint.scenes import scenes, strips
from rune.paint.test_scenes import damaged, rejects


def with_cached_parent(scene, w, h):
    start, ink, end = scene["primitives"]
    parent = dict(start, rect=[0, 0, w, h], params=[0, 8, 0, 1])
    return dict(scene, primitives=[parent, start, ink, end, end])


def filters():
    checks = {}
    corpus = blur_cases()
    # A cached parent stays live beside the 57 by 43 layer and 41 by 31
    # scratch image. The first parent fills the pool, the second exceeds it by one.
    fractional, rgba = corpus["blur-fractional"]
    corpus["blur-full-pool"] = (with_cached_parent(fractional, 778, 1343), rgba)
    too_large = with_cached_parent(fractional, 963, 1085)
    for name, (scene, expected) in corpus.items():
        cpu, device = pack(scene), pack(scene, cpu=False)
        if cpu[:4] != b"KRS3" or device != b"KRI2" + cpu[4:]:
            raise ValueError(f"unexpected clip encoding for {name}")
        checks[name] = (cpu.hex(), sha256(expected).hexdigest())
    demo = pack(mark(blurred=True))
    if demo != (ROOT / "docs/blur.krs").read_bytes():
        raise ValueError("changed published blur scene")
    # Keep the cross-platform demo separate from independent oracle results.
    frame = "aeedf6678b27499670c74e2e86d71d97413df0c36545750e08fd9a4c37a622fc"
    sample = bytes.fromhex(checks["blur-impulse"][0])
    invalid = [(tag + sample[4:]).hex() for tag in (b"KRS1", b"KRS2", b"KRI1")]
    for sigma in (-1, float("nan"), float("inf"), 1000001):
        invalid.append(damaged(sample, 41 + 4 * 18, "f", sigma).hex())
    # The live 1024 x 513 surface fits. Its horizontal scratch would not.
    overflow = corpus["blur-impulse"][0]
    overflow.update(width=1016, height=505)
    overflow["primitives"][0].update(rect=[0, 0, 1016, 505], clip=[0, 0, 1016, 505])
    invalid.append(pack(overflow).hex())
    invalid.append(pack(too_large).hex())
    if (len(checks), len(invalid)) != BLUR_COUNTS:
        raise ValueError("unexpected blur case counts")
    return {"checks": checks, "demo": (demo.hex(), frame), "invalid": invalid}


def image_rejects(scene):
    sample = pack(scene)
    offset = HEADER.size + len(scene["atlas"]["data"])
    record = len(sample) - RECORD.size
    for tag in (b"KRS1", b"KRS2", b"KRS3", b"KRI1", b"KRI2"):
        yield tag + sample[4:offset] + sample[record:]
    for cut in (offset, offset + 7, record - 1, len(sample) - 1):
        yield sample[:cut]
    yield sample + b"x"
    for axis in (0, 4):
        for size in (0, 2049, 0xFFFFFFFF):
            yield damaged(sample, offset + axis, "I", size)
    for index, value in (
        (18, -1),
        (18, 256),
        (18, 1.5),
        (19, -1),
        (19, 5),
        (19, 0.25),
        (20, -1),
        (21, -1),
        (20, 0.125),
        (21, 0.125),
        (22, 0),
        (23, 0),
        (22, 0.75),
        (23, 0.75),
        (22, scene["images"]["width"]),
        (23, scene["images"]["height"]),
    ):
        yield damaged(sample, record + 4 * index, "f", value)
    # A failure in a later primitive must discard the earlier image as well.
    yield damaged(sample, 12, "I", 2) + damaged(sample[record:], 88, "f", 0)
    # The tiny period overflows the binary32 texture coordinate before wrapping.
    tiled = damaged(sample, record + 19 * 4, "f", 3)
    tiled = damaged(tiled, record + 15 * 4, "f", 1)
    yield damaged(tiled, record + 14 * 4, "f", 1.3e-38)


def image_packets():
    corpus = image_cases()
    checks = {}
    for name, (scene, expected) in corpus.items():
        cpu, device = pack(scene), pack(scene, cpu=False)
        if cpu[:4] != b"KRS4" or device != b"KRI3" + cpu[4:]:
            raise ValueError(f"unexpected image encoding for {name}")
        checks[name] = (cpu.hex(), sha256(expected).hexdigest())
    invalid = [data.hex() for data in image_rejects(corpus["image-nearest"][0])]
    if (len(checks), len(invalid)) != IMAGE_COUNTS:
        raise ValueError("unexpected image case counts")
    demo = pack(images())
    if demo != (ROOT / "docs/images.krs").read_bytes():
        raise ValueError("changed published image scene")
    frame = "de68c3f39608116887cecc327b26bfb038ce89444e588639e65c58f03f43fbca"
    return {"checks": checks, "demo": (demo.hex(), frame), "invalid": invalid}


def backdrop_packets():
    from rune.paint.test_backdrop import invalid

    cpu, device = backdrop_cases(), backdrop_cases(device=True)
    if cpu.keys() != device.keys():
        raise ValueError("backdrop modes have different cases")
    checks = {}
    for name, (scene, rgba) in cpu.items():
        other, native = device[name]
        packet = pack(scene)
        if packet[:4] != b"KRS5" or pack(other, cpu=False) != b"KRI4" + packet[4:]:
            raise ValueError(f"unexpected backdrop encoding for {name}")
        # The two capture modes clamp the first reduction at different edges.
        checks[name] = (packet.hex(), [sha256(p).hexdigest() for p in (rgba, native)])
    if not any(a != b for _, (a, b) in checks.values()):
        raise ValueError("missing backdrop edge distinction")
    rejected = [data.hex() for data in invalid().values()]
    if len(set(rejected)) != len(rejected):
        raise ValueError("duplicate backdrop rejection")
    if (len(checks), len(rejected)) != BACKDROP_COUNTS:
        raise ValueError("unexpected backdrop case counts")
    demo = pack(backdrop())
    if demo != (ROOT / "docs/backdrop.krs").read_bytes():
        raise ValueError("changed published backdrop scene")
    frame = "bd1304e4bf11d16318a2d0da470ddc05c7edd697babc44034ac5628f2796ae03"
    return {"checks": checks, "demo": (demo.hex(), frame), "invalid": rejected}


def packets():
    fixture = json.loads((HERE / "frames.json").read_bytes())
    corpus = dict(scenes(), strips=strips(), mark=mark(), transforms=mark(True))
    if fixture["revision"] != REVISION or corpus.keys() != fixture["cases"].keys():
        raise ValueError("recapture the Rune paint fixtures")
    inputs = {}
    clips = []
    for name, scene in corpus.items():
        packet = pack(scene)
        expected = fixture["cases"][name]
        if sha256(packet).hexdigest() != expected["input_sha256"]:
            raise ValueError(f"changed input for {name}")
        inputs[name] = packet.hex()
        if (
            "rgba" in expected
            and name != "effect-on-canvas"
            and pack(scene, cpu=False)[4:] == packet[4:]
        ):
            clips.append(name)
    for case, file in [("mark", "paint.krs"), ("transforms", "transforms.krs")]:
        if inputs[case] != (ROOT / "docs" / file).read_bytes().hex():
            raise ValueError(f"changed published scene {file}")
    invalid = [p.hex() for p in rejects(corpus)]
    if (len(inputs), len(clips), len(invalid)) != COUNTS:
        raise ValueError("unexpected Rune paint case counts")
    return json.dumps(
        {
            "inputs": inputs,
            "clips": clips,
            "invalid": invalid,
            "blur": filters(),
            "images": image_packets(),
            "backdrop": backdrop_packets(),
        },
        sort_keys=True,
    )


def prepare(folder, target, cases):
    cpu, system = build.TARGETS[target]
    folder.mkdir(parents=True)
    suffix = ".exe" if system == "windows" else ""
    source = folder / "paint.kn"
    source.write_text(unit())
    exe = folder / ("paint" + suffix)
    build.build(source, exe, target, input_limit=SCENE_LIMIT)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        work = Path(tmp)
        second = work / exe.name
        build.build(source, second, target, input_limit=SCENE_LIMIT)
        if second.read_bytes() != exe.read_bytes():
            raise ValueError(f"nonreproducible executable for {target}")
        data, storage, entry = build.module(work, source, cpu)
        if exe.read_bytes().count(data) != 1:
            raise ValueError(f"changed module in {target}")

        # Flip a header bit before linking, so the macOS signature still
        # covers the entire test image. Only the module CRC should fail.
        damaged = bytearray(data)
        damaged[8] ^= 1
        (work / "module.ksm").write_bytes(damaged)
        obj = build.assemble(work, cpu, system, storage, entry, len(data))
        bad = folder / ("paint-crc" + suffix)
        link.build(
            work, cpu, system, obj, bad, storage, SCENE_LIMIT, build.OUTPUT_LIMIT
        )
        if bad.read_bytes().count(damaged) != 1:
            raise ValueError(f"changed CRC control in {target}")
        bad.chmod(0o755)

    (folder / "packets.json").write_text(cases)
    for path in HERE / "frames.json", HERE / "replay.py", HERE.parent / "LICENSE":
        shutil.copyfile(path, folder / path.name)
    inputs = {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.iterdir())
    }
    kit = {
        "target": target,
        "revision": REVISION,
        "module_sha256": sha256(data).hexdigest(),
        "inputs": inputs,
    }
    (folder / "kit.json").write_text(json.dumps(kit, indent=2) + "\n")
    return kit["module_sha256"]


def stage(output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(f"choose a new output directory, {output} already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    cases = packets()
    with TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp) / "kits"
        modules = {}
        for target, (cpu, _) in build.TARGETS.items():
            digest = prepare(root / target, target, cases)
            if digest != modules.setdefault(cpu, digest):
                raise ValueError(f"platforms disagree on the {cpu} Kern module")
            print(target, digest, flush=True)
        root.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, default=ROOT / "build/paint-kits")
    stage(parser.parse_args().o)
