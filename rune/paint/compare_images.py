"""Render kind 7 instances with Rune's original WGSL and the Kern renderer.

uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.compare_images PAINT --all-vulkan

Print the full report even on mismatches. Use --baseline REPORT to check
for regressions on the original adapters with identical inputs and limits.
A failing case must either pass or reproduce both original pixel hashes.
"""

import argparse
import json
import math
import struct
import subprocess
from hashlib import sha256
from pathlib import Path

from rune.paint.capture import REVISION
from rune.paint.scene import pack, record
from rune.paint.scenes import _paint, _scene

SHADERS = {
    "clip.wgsl": "3858bad5144602b1b16faacd8eddcf8da7e3ea55a902a26f07fb8e633e7f545c",
    "shader.wgsl": "30e8001d41979322a38938179a533e007ed168fd30dabcd00dabb8d1350407aa",
}
FORMAT = "rgba8unorm-srgb"
LINEAR = "rgba8unorm"
TILE = (12.25, 8, 6.5, 5.75)
# GPU filtering quantizes weights and sRGB conversions can differ by a code
# point. Check the worst RGB and alpha errors and the RMS over each frame.
RGB_LIMIT = 3
ALPHA_LIMIT = 1
RMS_LIMIT = 0.5


def classic(rune):
    sources = []
    for name, expected in SHADERS.items():
        data = (rune / "crates/rune-paint/shaders" / name).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"expected {name} from Rune {REVISION}")
        sources.append(data.decode())
    return sources


class Shader:
    def __init__(self, rune, adapter, *, sources=None):
        import wgpu

        self.wgpu = wgpu
        self.clip, paint = classic(rune) if sources is None else sources
        code = self.clip + "\n" + paint
        self.adapter = dict(adapter.info)
        self.device = adapter.request_device_sync()
        module = self.device.create_shader_module(code=code)
        attrs = [
            {
                "shader_location": i,
                "offset": 16 * i,
                "format": "float32x4" if i < 7 else "uint32x4",
            }
            for i in range(8)
        ]
        instances = {"array_stride": 128, "step_mode": "instance", "attributes": attrs}
        over = {"src_factor": "one", "dst_factor": "one-minus-src-alpha"}
        target = {"format": FORMAT, "blend": {"color": over, "alpha": over}}
        self.pipeline = self.device.create_render_pipeline(
            layout="auto",
            vertex={"module": module, "entry_point": "vs", "buffers": [instances]},
            primitive={"topology": "triangle-strip"},
            fragment={"module": module, "entry_point": "fs", "targets": [target]},
        )
        self.sampler = self.device.create_sampler(
            mag_filter="linear", min_filter="linear"
        )
        self.projection = self.uniform(bytes(16))

    def uniform(self, data):
        return {
            "buffer": self.device.create_buffer_with_data(
                data=data, usage=self.wgpu.BufferUsage.UNIFORM
            )
        }

    def texture(self, atlas, fmt):
        size = (atlas["width"], atlas["height"], 1)
        usage = self.wgpu.TextureUsage
        tex = self.device.create_texture(
            size=size, format=fmt, usage=usage.TEXTURE_BINDING | usage.COPY_DST
        )
        stride = size[0] * (1 if fmt == "r8unorm" else 4)
        self.device.queue.write_texture(
            {"texture": tex}, bytes(atlas["data"]), {"bytes_per_row": stride}, size
        )
        return tex.create_view()

    def render(self, scene):
        w, h = scene["width"], scene["height"]
        (item,) = scene["primitives"]
        fmt = LINEAR if item["params"][2] & 16 else FORMAT
        image = self.texture(scene["images"], fmt)
        # Rune binds the default view in both slots without a plain alias.
        # With linear blending the shader always samples binding 2.
        resources = {
            0: self.uniform(struct.pack("<8f", w, h, 0, 0, 0, 0, 0, 0)),
            1: self.texture(scene["atlas"], "r8unorm"),
            2: image,
            3: self.projection,
            4: self.sampler,
            6: image,
        }
        group = self.device.create_bind_group(
            layout=self.pipeline.get_bind_group_layout(0),
            entries=[{"binding": k, "resource": v} for k, v in resources.items()],
        )
        instance = self.device.create_buffer_with_data(
            data=record(item, cpu=False), usage=self.wgpu.BufferUsage.VERTEX
        )
        usage = self.wgpu.TextureUsage
        target = self.device.create_texture(
            size=(w, h, 1),
            format=FORMAT,
            usage=usage.RENDER_ATTACHMENT | usage.COPY_SRC,
        )
        encoder = self.device.create_command_encoder()
        render = encoder.begin_render_pass(
            color_attachments=[
                {
                    "view": target.create_view(),
                    "load_op": "clear",
                    "clear_value": tuple(scene["clear"]),
                    "store_op": "store",
                }
            ]
        )
        render.set_pipeline(self.pipeline)
        render.set_bind_group(0, group)
        render.set_vertex_buffer(0, instance)
        render.draw(4)
        render.end()
        queue = self.device.queue
        queue.submit([encoder.finish()])
        return bytes(
            queue.read_texture({"texture": target}, {"bytes_per_row": 4 * w}, (w, h, 1))
        )


def atlas(flags):
    # A contrasting surround exposes filtering across atlas allocation edges.
    pixels = bytearray((255, 0, 255, 255) * 30)
    for i, color in enumerate(
        (
            (1, 0.25, 0, 1),
            (0.5, 1, 0.75, 0.25),
            (0, 0.5, 1, 1),
            (0.5, 0.75, 0.25, 0.625),
            (1, 1, 0, 0),
            (0.75, 0.25, 0.5, 1),
            (1, 1, 1, 0.875),
            (0.25, 0, 1, 0.75),
            (0.125, 1, 0.25, 0.5),
        )
    ):
        row, col = divmod(i, 3)
        offset = 4 * ((1 + row) * 6 + 2 + col)
        a = 255 if flags & 128 else round(255 * color[3])
        for k, channel in enumerate(color[:3]):
            value = channel * a / 255 if flags & 1 else channel
            if not flags & 16:
                value = (
                    12.92 * value
                    if value <= 0.0031308
                    else 1.055 * value ** (1 / 2.4) - 0.055
                )
            pixels[offset + k] = round(value * 255)
        pixels[offset + 3] = a
    return {"width": 6, "height": 5, "data": list(pixels)}


def scene(flags, wrap, *, clear=(0, 0, 0, 0), **kwargs):
    options = {
        "rect": (3, 2, 18, 15) if wrap == 0 else (1.25, 0.75, 25.5, 19.25),
        "fill": (0.625, 0.25, 0.375, 0.875),
        "uv": (2, 1, 3, 3),
        "border": TILE if wrap >= 2 else (0, 0, 0, 0),
        "clip": (0, 0, 29, 21),
    }
    options.update(kwargs)
    image = _paint(7, params=(0, flags, wrap), **options)
    frame = _scene(image, size=(29, 21), clear=clear)
    return dict(frame, images=atlas(flags))


def samples():
    for wrap, name in enumerate(("direct", "stretch", "extend", "repeat", "mirror")):
        for flag, sampling in (
            (4, "nearest"),
            (0, "bilinear"),
            (1, "premul"),
            (2, "tint"),
        ):
            yield f"{name}-{sampling}", scene(flag, wrap)
    for flags, name in (
        (8, "p3"),
        (32, "bt2020"),
        (16, "linear"),
        (17, "linear-premul"),
        (64, "invert"),
        (70, "invert-tint"),
        (128, "opaque"),
    ):
        yield name, scene(flags, 1)
        yield f"{name}-repeat", scene(flags, 3)
    yield "corners", scene(0, 4, radii=(3, 7, 4, 6))
    yield "continuous", scene(1, 0, radii=(-4, -2, -6, -3))
    yield "one-texel", scene(4, 3, uv=(4, 3, 1, 1))
    yield (
        "faded",
        scene(
            0,
            3,
            clip=(2.25, 3, 23, 17.75),
            fade=(1, 3, 4.5, 2),
            clip_radii=(2, 3, 4, 1),
            fade_origin=(2, 2, 24, 19),
        ),
    )
    yield "over", scene(0, 2, clear=(0.125, 0.25, 0.5, 1))
    yield "far-mirror", scene(4, 4, border=(700123, -450852, 1.5, 0.75))


def cases():
    # Pair each multi-texel wrap with a positive-coordinate, binary-exact tile.
    for name, frame in samples():
        yield name, frame
        (item,) = frame["primitives"]
        if (
            item["params"][3] >= 3
            and tuple(item["border"]) == TILE
            and item["uv"][2] > 1
        ):
            control = dict(item, border=[-8.25, -8.25, 8, 8])
            yield name + "-positive", dict(frame, primitives=[control])
    # Translating the pattern by four whole tiles preserves its phase.
    for origin in (12, 0):
        yield (
            f"origin-{origin}",
            scene(
                4, 3, rect=(0, 0, 29, 21), border=(origin, 0, 3, 3), fill=(1, 1, 1, 1)
            ),
        )


def wrap_probe(shader):
    """Keep this compute diagnostic separate from the unmodified render passes."""
    import wgpu

    device = shader.device
    source = """
@group(0) @binding(0) var<storage, read_write> output: array<vec4<i32>>;
@group(0) @binding(1) var<uniform> input: vec4<f32>;
@compute @workgroup_size(1) fn probe(@builtin(global_invocation_id) inv:vec3<u32>) {
    let k = i32(floor(f32(inv.x) - input.x));
    let n = i32(input.y);
    output[inv.x] = vec4<i32>(k, k % n, wrap_texel(k, n, 3u), wrap_texel(k, n, 4u));
}
"""
    module = device.create_shader_module(code=shader.clip + source)
    pipeline = device.create_compute_pipeline(
        layout="auto", compute={"module": module, "entry_point": "probe"}
    )
    usage = wgpu.BufferUsage
    dest = device.create_buffer(size=18 * 16, usage=usage.STORAGE | usage.COPY_SRC)
    group = device.create_bind_group(
        layout=pipeline.get_bind_group_layout(0),
        entries=[
            {"binding": 0, "resource": {"buffer": dest}},
            {
                "binding": 1,
                "resource": shader.uniform(struct.pack("<4f", 11.5, 3, 0, 0)),
            },
        ],
    )
    encoder = device.create_command_encoder()
    compute = encoder.begin_compute_pass()
    compute.set_pipeline(pipeline)
    compute.set_bind_group(0, group)
    compute.dispatch_workgroups(18)
    compute.end()
    device.queue.submit([encoder.finish()])
    rows = struct.iter_unpack("<4i", device.queue.read_buffer(dest))
    return {"columns": ["k", "k % 3", "repeat", "mirror"], "rows": list(rows)}


def score(expected, actual):
    if len(expected) != len(actual) or not any(expected):
        raise ValueError("wrong size or blank GPU frame")
    errors = [abs(a - b) for a, b in zip(expected, actual, strict=True)]
    rgb = max(v for i, v in enumerate(errors) if i % 4 != 3)
    alpha = max(errors[3::4])
    rms = math.sqrt(sum(d * d for d in errors) / len(errors))
    outside = sum(
        max(errors[i : i + 3]) > RGB_LIMIT or errors[i + 3] > ALPHA_LIMIT
        for i in range(0, len(errors), 4)
    )
    return {
        "max_rgb": rgb,
        "max_alpha": alpha,
        "rms_error": rms,
        "matching_pixels": sum(
            not any(errors[i : i + 4]) for i in range(0, len(errors), 4)
        ),
        "outside_limits": outside,
        "passed": outside == 0 and rms <= RMS_LIMIT,
    }


def compare(shader, renderer):
    report = []
    for name, frame in cases():
        packet = pack(frame, cpu=False)
        gpu = shader.render(frame)
        result = subprocess.run(
            [renderer], input=packet, timeout=15, capture_output=True, check=False
        )
        if (
            result.returncode
            or result.stderr
            or len(gpu) != 4 * frame["width"] * frame["height"]
        ):
            raise ValueError((name, result.returncode, result.stderr[:120], len(gpu)))
        report.append(
            {
                "name": name,
                "size": [frame["width"], frame["height"]],
                "input_sha256": sha256(packet).hexdigest(),
                "gpu_sha256": sha256(gpu).hexdigest(),
                "kern_sha256": sha256(result.stdout).hexdigest(),
                **score(gpu, result.stdout),
            }
        )
    return {
        "adapter": shader.adapter,
        "wrap_probe": wrap_probe(shader),
        "cases": report,
    }


def run(rune, renderer, all_vulkan, *, sources=None):
    import wgpu

    if all_vulkan:
        adapters = sorted(
            (
                a
                for a in wgpu.gpu.enumerate_adapters_sync()
                if a.info["backend_type"] == "Vulkan"
            ),
            key=lambda a: (a.info["vendor_id"], a.info["device_id"]),
        )
    else:
        adapters = [wgpu.gpu.request_adapter_sync(power_preference="high-performance")]
    if not adapters:
        raise ValueError("no matching adapters")
    return {
        "revision": REVISION,
        "shaders": SHADERS,
        "renderer_sha256": sha256(renderer.read_bytes()).hexdigest(),
        "wgpu": wgpu.__version__,
        "format": FORMAT,
        "rgb_limit": RGB_LIMIT,
        "alpha_limit": ALPHA_LIMIT,
        "rms_limit": RMS_LIMIT,
        "devices": [
            compare(Shader(rune, a, sources=sources), renderer) for a in adapters
        ],
    }


def check(report, baseline):
    if baseline is None:
        return all(row["passed"] for d in report["devices"] for row in d["cases"])
    previous = json.loads(baseline.read_bytes())
    for key in (
        "revision",
        "shaders",
        "wgpu",
        "format",
        "rgb_limit",
        "alpha_limit",
        "rms_limit",
    ):
        if report[key] != previous[key]:
            raise ValueError(f"changed {key}")
    for now, old in zip(report["devices"], previous["devices"], strict=True):
        if now["adapter"] != old["adapter"]:
            raise ValueError("changed adapter")
        for row, prior in zip(now["cases"], old["cases"], strict=True):
            if any(row[k] != prior[k] for k in ("name", "size", "input_sha256")):
                raise ValueError(f"changed case {row['name']}")
            if not row["passed"] and row != prior:
                return False
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", type=Path)
    parser.add_argument("--rune", type=Path, default=Path(".research/rune"))
    parser.add_argument("--all-vulkan", action="store_true")
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    result = run(args.rune, args.renderer.resolve(strict=True), args.all_vulkan)
    print(json.dumps(result, indent=2))
    if not check(result, args.baseline):
        raise SystemExit("image comparison exceeded limits")
