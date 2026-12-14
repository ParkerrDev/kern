"""Compare a linear RGBA32F Kern probe to Rune's offscreen RGBA16F blur shader.

uv run --no-project --with wgpu==0.33.0 python -B -m rune.paint.compare_blur PROBE
"""

import argparse
import json
import math
import struct
import subprocess
from hashlib import sha256
from pathlib import Path
from random import Random

from rune.paint.capture import REVISION

SHADER = "e5a50472567927f02ca16340ed26359b490c16286051ce0f267f6cd4ac3223ed"
FORMAT = "rgba16float"
# Half-precision render targets round after every pass. The hardware sampler
# can also quantize interpolation weights. Require both bounds on every case.
ABSOLUTE = 1 / 255
PEAK_FRACTION = 1 / 128


def f32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def uniforms(size, axis, scale, sigma):
    """Reproduce rune-render/src/layer_blur.rs prepare_uniforms_cold and kernel."""
    stride = scale[min(axis, 1)]
    variance = (f32(stride * stride) - 1) * 0.25
    width = f32(f32(math.sqrt(f32(f32(sigma * sigma) - variance))) / stride)
    radius = math.ceil(f32(3 * width))
    weights = [1.0]
    total = 0.0
    for x in range(1, radius + 1):
        distance = f32(x / width)
        value = f32(math.exp(f32(-0.5 * distance * distance)))
        weights.append(value)
        total = f32(total + value)
    total = f32(1 + 2 * total)
    weights.append(0.0)
    taps = [(0, 1 / total)]
    for i in range(1, radius + 1, 2):
        pair = f32(weights[i] + weights[i + 1])
        if pair > 0:
            taps.append((i + f32(weights[i + 1] / pair), pair / total))
    mapping = {2: scale, 3: tuple(1 / k for k in scale)}.get(axis, (1, 1))
    block = bytearray(2080)
    struct.pack_into("<6f", block, 0, *size, axis, len(taps), *mapping)
    for i, tap in enumerate(taps):
        struct.pack_into("<ff", block, 32 + 16 * i, *tap)
    return block


class Shader:
    def __init__(self, rune):
        import wgpu

        self.wgpu = wgpu
        code = (rune / "crates/rune-paint/shaders/layer_blur.wgsl").read_bytes()
        if sha256(code).hexdigest() != SHADER:
            raise ValueError(f"expected layer_blur.wgsl from Rune {REVISION}")
        adapter = wgpu.gpu.request_adapter_sync(power_preference="high-performance")
        self.adapter = dict(adapter.info)
        self.device = adapter.request_device_sync()
        self.module = self.device.create_shader_module(code=code.decode())
        self.sampler = self.device.create_sampler(
            mag_filter="linear", min_filter="linear"
        )
        self.pipelines = {}

    def texture(self, size):
        usage = self.wgpu.TextureUsage
        return self.device.create_texture(
            size=(*(math.ceil(n / 64) * 64 for n in size), 1),
            format=FORMAT,
            usage=usage.TEXTURE_BINDING
            | usage.RENDER_ATTACHMENT
            | usage.COPY_DST
            | usage.COPY_SRC,
        )

    def draw(self, encoder, source, target, mode, additive, size, data):
        if (mode, additive) not in self.pipelines:
            self.pipelines[mode, additive] = self.device.create_render_pipeline(
                layout="auto",
                vertex={"module": self.module, "entry_point": "vs"},
                fragment={
                    "module": self.module,
                    "entry_point": "fs",
                    "constants": {"MODE": mode, "ADDITIVE": int(additive)},
                    "targets": [{"format": FORMAT}],
                },
            )
        pipeline = self.pipelines[mode, additive]
        block = self.device.create_buffer_with_data(
            data=data, usage=self.wgpu.BufferUsage.UNIFORM
        )
        group = self.device.create_bind_group(
            layout=pipeline.get_bind_group_layout(0),
            entries=[
                {"binding": 0, "resource": source.create_view()},
                {"binding": 1, "resource": self.sampler},
                {"binding": 2, "resource": {"buffer": block}},
            ],
        )
        render = encoder.begin_render_pass(
            color_attachments=[
                {
                    "view": target.create_view(),
                    "load_op": "clear",
                    "clear_value": (0, 0, 0, 0),
                    "store_op": "store",
                }
            ]
        )
        render.set_viewport(0, 0, *size, 0, 1)
        render.set_pipeline(pipeline)
        render.set_bind_group(0, group)
        render.draw(3)
        render.end()

    def blur(self, size, additive, sigma, samples):
        sigma = f32(min(64, max(0.001, sigma)))
        factor = min(8, max(1, f32(sigma / 3)))
        reduced = tuple(math.ceil(f32(n / factor)) for n in size)
        scale = tuple(f32(n / k) for n, k in zip(size, reduced, strict=True))
        axes = (0, 1) if size == reduced else (2, 0, 1, 3)
        queue = self.device.queue
        layout = {"bytes_per_row": 8 * size[0]}
        source = self.texture(size)
        pixels = struct.pack(f"<{len(samples)}e", *samples)
        queue.write_texture({"texture": source}, pixels, layout, (*size, 1))
        encoder = self.device.create_command_encoder()
        current = size
        for i, axis in enumerate(axes):
            output = size if axis == 3 else reduced
            target = self.texture(output)
            data = uniforms(current, axis, scale, sigma)
            self.draw(
                encoder,
                source,
                target,
                0 if axis == 1 else axis,
                additive and i == 0,
                output,
                data,
            )
            source, current = target, output
        queue.submit([encoder.finish()])
        result = queue.read_texture({"texture": source}, layout, (*size, 1))
        return len(axes), bytes(result)


def cases():
    rng = Random(6310)
    for w, h, sigma in (
        (1, 1, 0.001),
        (1, 31, 1.125),
        (17, 1, 8),
        (8, 9, 0.625),
        (11, 7, 1.75),
        (16, 19, 3),
        (33, 19, 3.125),
        (43, 31, 4.75),
        (65, 33, 9.5),
        (83, 71, 24),
        (129, 65, 64),
        (1, 1, 64),
    ):
        for additive in (False, True):
            pixels = []
            for i in range(w * h):
                a = rng.randrange(17) / (8 if additive else 16)
                rgba = (a * rng.randrange(17) / 16, a / 4, a / 2, a)
                if i == 0:
                    rgba = (1.5 if additive else 1, 0.5, 0, 2 if additive else 1)
                pixels.extend(rgba)
            yield (w, h), additive, sigma, pixels


def compare(shader, probe):
    report = []
    for size, additive, sigma, pixels in cases():
        passes, raw = shader.blur(size, additive, sigma, pixels)
        expected = struct.unpack(f"<{len(pixels)}e", raw)
        packet = struct.pack(f"<IIIf{len(pixels)}f", *size, additive, sigma, *pixels)
        data = subprocess.run(
            [probe], input=packet, capture_output=True, check=True, timeout=15
        )
        if data.stderr:
            raise ValueError(data.stderr[:120])
        actual = struct.unpack(f"<{len(pixels)}f", data.stdout)
        if not all(map(math.isfinite, (*expected, *actual))):
            raise ValueError(f"nonfinite value at {size}, {sigma}, additive={additive}")
        peak = max(expected)
        limit = min(ABSOLUTE, PEAK_FRACTION * peak)
        errors = [abs(a - b) for a, b in zip(actual, expected, strict=True)]
        worst = max(errors)
        if peak <= 0 or worst > limit:
            raise ValueError(
                f"{size}, {sigma}, additive={additive}, channel "
                f"{errors.index(worst)} error {worst} exceeds {limit}"
            )
        report.append(
            {
                "size": size,
                "additive": additive,
                "sigma": sigma,
                "passes": passes,
                "gpu_sha256": sha256(raw).hexdigest(),
                "kern_sha256": sha256(data.stdout).hexdigest(),
                "peak": peak,
                "max_error": worst,
                "rms_error": math.sqrt(math.fsum(e * e for e in errors) / len(errors)),
                "input_sha256": sha256(packet).hexdigest(),
            }
        )
    return {
        "revision": REVISION,
        "shader_sha256": SHADER,
        "probe_sha256": sha256(probe.read_bytes()).hexdigest(),
        "wgpu": shader.wgpu.__version__,
        "adapter": shader.adapter,
        "format": FORMAT,
        "absolute": ABSOLUTE,
        "peak_fraction": PEAK_FRACTION,
        "cases": report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("--rune", type=Path, default=Path(".research/rune"))
    args = parser.parse_args()
    print(
        json.dumps(
            compare(Shader(args.rune), args.probe.resolve(strict=True)), indent=2
        )
    )
