"""Run Rune's pinned backdrop shaders and compare each full frame to Kern.

uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.compare_backdrop PAINT --all-vulkan
"""

import argparse
import json
import math
import struct
import subprocess
from hashlib import sha256
from pathlib import Path

from rune.paint.capture import REVISION
from rune.paint.compare_images import (
    ALPHA_LIMIT,
    FORMAT,
    RGB_LIMIT,
    RMS_LIMIT,
    check,
    score,
)
from rune.paint.scene import RECORD, pack, record
from rune.paint.scenes import ZERO, _paint, _scene
from rune.paint.srgb import f

SHADERS = {
    "clip.wgsl": "3858bad5144602b1b16faacd8eddcf8da7e3ea55a902a26f07fb8e633e7f545c",
    "backdrop_blur.wgsl": "41af1f4834b8bb958719725d63eb355a62ad3fa01ec961d00405a40dafe4ea85",
    "backdrop_composite.wgsl": "433dbcdfa7e86575755477f772fdcb85e24071e61873c218a015fa630337922f",
    "filter.rs": "3aef977feb73008b711955b370fb2aed50874b70c0da6ec40d650774e2631790",
}
SIGMAS = tuple(map(f, (1.58, 4.53, 9.62, 19.51, 39.15, 78.36, 156.2)))
PYRAMID = "rgba16float"


def sources(rune):
    crates = rune / "crates"
    result = {}
    for name, expected in SHADERS.items():
        directory = (
            "rune-render/src/backdrop_blur"
            if name == "filter.rs"
            else "rune-paint/shaders"
        )
        data = (crates / directory / name).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"expected {name} from Rune {REVISION}")
        result[name] = data.decode()
    filtered = (
        result["filter.rs"]
        .split('pub const FILTER_COMPOSITE_WGSL: &str = r#"', 1)[1]
        .split('"#;', 1)[0]
    )
    prefix = result["clip.wgsl"] + "\n"
    return (
        result["backdrop_blur.wgsl"],
        prefix + result["backdrop_composite.wgsl"],
        prefix + filtered,
    )


class Plan:
    """Singleton plan_region, level_scissor and write_record_uniforms in device pixels."""

    def __init__(self, size, item):
        sigma = f(item["params"][0])
        limited = max(SIGMAS[0], min(SIGMAS[-1], sigma))
        self.depth = next(n for n in range(1, len(SIGMAS)) if limited <= SIGMAS[n])
        lo, hi = SIGMAS[self.depth - 1 : self.depth + 1]
        self.share = f(
            f(f(limited * limited) - f(lo * lo)) / f(f(hi * hi) - f(lo * lo))
        )
        reach = f(f(3 * min(max(sigma, 0), hi)) + 2)
        align = 2 << self.depth
        axes = []
        for axis, n in enumerate(size):
            start, length = map(f, item["rect"][axis::2])
            low, high = item["clip"][axis::2]
            end = f(start + length)
            left = math.floor(max(0, start, low))
            right = math.ceil(min(n, end, high))
            if left >= right:
                raise ValueError("expected a visible panel")
            a, b = max(0, f(start - reach)), min(n, f(end + reach))
            origin = math.floor(a / align) * align
            extent = 128 * math.ceil(f(b - origin) / 128)
            axes.append((a, b, origin, extent, left, right - left))
        a, b, origin, extent, start, span = zip(*axes, strict=True)
        self.scissor = (*start, *span)
        self.place = (*origin, *extent)
        self.region = tuple(f(t - origin[i % 2]) for i, t in enumerate((*a, *b)))
        self.inside = tuple(f(t / extent[i % 2]) for i, t in enumerate(self.region))
        # The first pass reads a full-window copy. Clamp to copied texel centers.
        self.inset = tuple((math.floor(t) + 0.5) / n for t, n in zip(a, size)) + tuple(
            (math.ceil(t) - 0.5) / n for t, n in zip(b, size)
        )
        self.mapping = tuple(t / size[i % 2] for i, t in enumerate((*extent, *origin)))

    def dims(self, level):
        return tuple(n >> (level + 1) for n in self.place[2:])

    def bounds(self, level):
        step = 2 << level
        lo = [max(0, math.floor(v / step) - 2) for v in self.region[:2]]
        hi = [
            min(n, math.ceil(v / step) + 2)
            for n, v in zip(self.dims(level), self.region[2:])
        ]
        return *lo, hi[0] - lo[0], hi[1] - lo[1]

    def uniform(self, level, first=False):
        weight = self.share if level + 1 == self.depth else 1
        region = self.inset if first else self.inside
        mapping = self.mapping if first else (1, 1, 0, 0)
        return weight, 0, 0, 0, *region, *mapping, *self.place


class Shader:
    def __init__(self, rune, adapter):
        import wgpu

        self.wgpu = wgpu
        self.adapter = dict(adapter.info)
        self.device = adapter.request_device_sync()
        self.sampler = self.device.create_sampler(
            mag_filter="linear", min_filter="linear"
        )
        blur, plain, filtered = (
            self.device.create_shader_module(code=s) for s in sources(rune)
        )
        self.down, self.up = (
            self.device.create_render_pipeline(
                layout="auto",
                vertex={"module": blur, "entry_point": "vs"},
                fragment={
                    "module": blur,
                    "entry_point": name,
                    "targets": [{"format": PYRAMID}],
                },
            )
            for name in ("fs_down", "fs_up")
        )
        self.composites = {}
        for matrix, module in ((False, plain), (True, filtered)):
            for op, factors in {
                "over": ("one", "one-minus-src-alpha"),
                "erase": ("zero", "one-minus-src-alpha"),
                "add": ("one", "one"),
            }.items():
                if op != "erase" or not matrix:
                    self.composites[matrix, op] = self.composite_pipeline(
                        module, *factors
                    )
        self.white = self.texture((1, 1), bytes([255] * 4)).create_view()
        self.projection = self.uniform((0, 0, 0, 0))

    def composite_pipeline(self, module, src, dst):
        attrs = [
            {
                "shader_location": i,
                "offset": 16 * i,
                "format": "float32x4" if i < 7 else "uint32x4",
            }
            for i in (0, 1, 2, 6, 7)
        ]
        instance = {"array_stride": 128, "step_mode": "instance", "attributes": attrs}
        factors = {"src_factor": src, "dst_factor": dst}
        target = {"format": FORMAT, "blend": {"color": factors, "alpha": factors}}
        return self.device.create_render_pipeline(
            layout="auto",
            vertex={"module": module, "entry_point": "vs", "buffers": [instance]},
            primitive={"topology": "triangle-strip"},
            fragment={"module": module, "entry_point": "fs", "targets": [target]},
        )

    def texture(self, size, data=None):
        usage = self.wgpu.TextureUsage
        flags = usage.TEXTURE_BINDING | usage.RENDER_ATTACHMENT
        if data is not None:
            flags |= usage.COPY_DST | usage.COPY_SRC
        tex = self.device.create_texture(
            size=(*size, 1), format=FORMAT if data is not None else PYRAMID, usage=flags
        )
        if data is not None:
            self.device.queue.write_texture(
                {"texture": tex}, data, {"bytes_per_row": 4 * size[0]}, (*size, 1)
            )
        return tex

    def uniform(self, values):
        data = struct.pack(f"<{len(values)}f", *values)
        return {
            "buffer": self.device.create_buffer_with_data(
                data=data, usage=self.wgpu.BufferUsage.UNIFORM
            )
        }

    def bind(self, render, pipeline, slot, resources):
        group = self.device.create_bind_group(
            layout=pipeline.get_bind_group_layout(slot),
            entries=[{"binding": k, "resource": v} for k, v in resources.items()],
        )
        render.set_bind_group(slot, group)

    def pyramid(self, encoder, source, plan):
        down = []
        for level in (*range(plan.depth + 1), *reversed(range(plan.depth))):
            up = level < len(down)
            pipeline = self.up if up else self.down
            dest = self.texture(plan.dims(level)).create_view()
            render = encoder.begin_render_pass(
                color_attachments=[
                    {
                        "view": dest,
                        "load_op": "clear",
                        "clear_value": ZERO,
                        "store_op": "store",
                    }
                ]
            )
            render.set_pipeline(pipeline)
            render.set_scissor_rect(*plan.bounds(level))
            resources = {
                0: source,
                2: self.sampler,
                3: self.uniform(plan.uniform(level, not down)),
            }
            if up:
                resources[1] = down[level]
            else:
                down.append(dest)
            self.bind(render, pipeline, 0, resources)
            render.draw(3)
            render.end()
            source = dest
        return source

    def render(self, scene):
        size = (scene["width"], scene["height"])
        _, item = scene["primitives"]
        data = bytes(scene["images"]["data"])
        plan = Plan(size, item)
        encoder = self.device.create_command_encoder()
        # Seed identical premultiplied sRGB bytes in the backdrop copy and destination.
        target = self.texture(size, data)
        blurred = self.pyramid(encoder, self.texture(size, data).create_view(), plan)
        render = encoder.begin_render_pass(
            color_attachments=[
                {"view": target.create_view(), "load_op": "load", "store_op": "store"}
            ]
        )
        render.set_scissor_rect(*plan.scissor)
        instance = self.device.create_buffer_with_data(
            data=record(item, cpu=False)[: RECORD.size],
            usage=self.wgpu.BufferUsage.VERTEX,
        )
        render.set_vertex_buffer(0, instance)
        globals_block = self.uniform((*size, 0, 0, 0, 0, 0, 0))
        matrix = item.get("matrix")
        opaque = all(a == 255 for a in data[3::4])
        preserves = not matrix or matrix[15:20] == [0, 0, 0, 1, 0]
        # Translucent targets must attenuate destination alpha by coverage alone.
        for op in ("over",) if opaque and preserves else ("erase", "add"):
            filtered = bool(matrix) and op != "erase"
            pipeline = self.composites[filtered, op]
            render.set_pipeline(pipeline)
            self.bind(render, pipeline, 0, {0: globals_block, 3: self.projection})
            block = plan.uniform(0)
            if filtered:
                rows = [v for i, v in enumerate(matrix) if i % 5 != 4]
                block = (*plan.place, *rows, *matrix[4::5])
            image = self.white if op == "erase" else blurred
            self.bind(
                render, pipeline, 1, {0: image, 1: self.sampler, 2: self.uniform(block)}
            )
            render.draw(4)
        render.end()
        queue = self.device.queue
        queue.submit([encoder.finish()])
        return bytes(
            queue.read_texture(
                {"texture": target}, {"bytes_per_row": 4 * size[0]}, (*size, 1)
            )
        )


def atlas(size, translucent):
    data = []
    for y in range(size[1]):
        for x in range(size[0]):
            alpha = 255
            if translucent:
                alpha = (0, 64, 127, 192, 255)[(x // 6 + 3 * (y // 5)) % 5]
            rgb = (x * 3 + y * 17, (x ^ y) * 31, (x // 4 + y // 7) * 129)
            data.extend(((v % 256) * alpha + 127) // 255 for v in rgb)
            data.append(alpha)
    return {"width": size[0], "height": size[1], "data": data}


def scene(
    sigma,
    *,
    size=(29, 23),
    rect=None,
    opacity=1,
    translucent=False,
    matrix=None,
    **fields,
):
    canvas = (0, 0, *size)
    image = _paint(
        7,
        canvas,
        fill=(0, 0, 0, 1),
        border=ZERO,
        params=(0, 5, 0),
        uv=canvas,
        clip=canvas,
    )
    panel = _paint(
        13,
        rect or canvas,
        fill=(0, 0, 0, opacity),
        border=ZERO,
        params=(sigma, int(matrix is not None), 1),
        clip=fields.pop("clip", canvas),
        **fields,
    )
    if matrix is not None:
        panel["matrix"] = list(matrix)
    frame = _scene(image, panel, size=size)
    return dict(frame, images=atlas(size, translucent))


def cases():
    for sigma in (
        0.3,
        1.58,
        2.7,
        4.53,
        7.25,
        9.62,
        13,
        19.51,
        26.5,
        39.15,
        54.25,
        78.36,
        100,
        156.2,
        175,
    ):
        yield f"sigma-{sigma}", scene(sigma)
    yield "thin-column", scene(1.75, size=(1, 23))
    yield "thin-row", scene(4.55, size=(29, 1))
    yield "partial-tile", scene(5.25, size=(147, 35))
    yield "offset-copy", scene(1.875, size=(91, 73), rect=(43.25, 33.75, 21.5, 19.125))
    yield "offscreen", scene(3.25, rect=(-6.75, -3.25, 18.5, 15.75))
    yield "right-edge", scene(2.125, rect=(13.25, 9.75, 22, 16))
    yield "round", scene(3.75, radii=(1, 3, 7.5, 10))
    yield "continuous", scene(3.75, radii=(-5, -2, -8, -1))
    yield "clip", scene(3.75, clip=(2, 4, 23, 19), clip_radii=(3, 5, 1, 0))
    yield "fade", scene(3.75, fade=(6, 8, -5, 3), opacity=0.625)
    yield (
        "fade-offset",
        scene(3.75, clip=(2, 1, 27, 21), fade=(5, 7, 4, 8), fade_origin=(0, 0, 29, 23)),
    )
    yield "translucent", scene(2.75, translucent=True)
    yield (
        "translucent-mask",
        scene(5.5, translucent=True, opacity=0.75, radii=(5,) * 4, fade=(0, 6, 4, 2)),
    )
    swap = (0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0)
    contrast = (
        1.125,
        0,
        0,
        0,
        -0.0625,
        0.25,
        0.5,
        0.25,
        0,
        0,
        0,
        0,
        0.75,
        0,
        0.125,
        0,
        0,
        0,
        0.5,
        0.125,
    )
    yield "matrix-swap", scene(8.75, matrix=swap)
    yield "matrix-alpha", scene(2.5, matrix=contrast)
    yield (
        "matrix-translucent",
        scene(2.5, matrix=contrast, translucent=True, opacity=0.75),
    )
    empty = scene(3.5, size=(9, 7), matrix=contrast)
    empty["images"]["data"] = [0] * 4 * 9 * 7
    yield "matrix-transparent-bias", empty


def draw(renderer, name, packet):
    result = subprocess.run(
        [renderer], input=packet, timeout=15, capture_output=True, check=False
    )
    if result.returncode or result.stderr:
        raise ValueError((name, result.returncode, result.stderr[:120]))
    return result.stdout


def samples(renderer):
    checked = set()
    for name, frame in cases():
        base = pack(dict(frame, primitives=frame["primitives"][:1]), cpu=False)
        if base not in checked:
            if draw(renderer, name, base) != bytes(frame["images"]["data"]):
                raise ValueError(f"{name} did not preserve input image bytes")
            checked.add(base)
        packet = pack(frame, cpu=False)
        yield name, frame, sha256(packet).hexdigest(), draw(renderer, name, packet)


def compare(shader, frames):
    rows = []
    for name, frame, digest, actual in frames:
        gpu = shader.render(frame)
        size = [frame["width"], frame["height"]]
        if len(gpu) != 4 * math.prod(size) or gpu == bytes(frame["images"]["data"]):
            raise ValueError(f"{name} did not render a changed GPU frame")
        plan = Plan(size, frame["primitives"][-1])
        rows.append(
            {
                "name": name,
                "size": size,
                "levels": plan.depth + 1,
                "coarse_weight": plan.share,
                "input_sha256": digest,
                "gpu_sha256": sha256(gpu).hexdigest(),
                "kern_sha256": sha256(actual).hexdigest(),
                **score(gpu, actual),
            }
        )
    return {"adapter": shader.adapter, "cases": rows}


def run(rune, renderer, all_vulkan):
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
    digest = sha256(renderer.read_bytes()).hexdigest()
    frames = list(samples(renderer))
    if digest != sha256(renderer.read_bytes()).hexdigest():
        raise ValueError("renderer changed during capture")
    devices = []
    for adapter in adapters:
        shader = Shader(rune, adapter)
        try:
            devices.append(compare(shader, frames))
        finally:
            shader.device.destroy()
    return {
        "revision": REVISION,
        "shaders": SHADERS,
        "renderer_sha256": digest,
        "wgpu": wgpu.__version__,
        "format": FORMAT,
        "pyramid_format": PYRAMID,
        "rgb_limit": RGB_LIMIT,
        "alpha_limit": ALPHA_LIMIT,
        "rms_limit": RMS_LIMIT,
        "devices": devices,
    }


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
        raise SystemExit("backdrop comparison exceeded limits")
