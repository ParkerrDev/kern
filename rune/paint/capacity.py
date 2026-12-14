"""Specialize scene storage and admission guards together before Kern checks the task."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Limits:
    side: int
    atlas: int
    records: int
    layers: int

    @property
    def input_bytes(self):
        return 40 + 8 + 5 * self.atlas**2 + (128 + 80) * self.records

    @property
    def frame_bytes(self):
        return 4 * self.side**2

    def bindings(self):
        # Retain Rune's cache and strip rules. A smaller pool can reject a
        # cached surface even when the final canvas fits.
        yield f"buf frame[{self.frame_bytes}]"
        yield f"buf atlas[{self.atlas**2}]"
        yield f"buf images[{4 * self.atlas**2}]"
        yield f"buf group_data[{128 * self.records}]"
        yield f"buf targets[{16 * self.records}]"
        yield f"buf matrices[{80 * self.records}]"
        yield f"buf linear[{16 * self.layers}]"
        yield f"buf pyramid[{18 * (self.side // 2)**2}]"
        for var in ("image_w", "image_h", "atlas_w", "atlas_h"):
            yield f"{var} > {self.atlas}"
        yield f"width > {self.side}"
        yield f"height > {self.side}"
        yield f"count > {self.records}"
        yield f"extent > {self.side // 2}"
        yield f"base + w * h + rw * rh > {self.layers}"
        yield f"used_pixels + w * h > {self.layers}"


FULL = Limits(side=4096, atlas=2048, records=65536, layers=1048576)
COMPACT = Limits(side=1024, atlas=512, records=4096, layers=262144)


def specialize(text):
    # The default source is the published task. Refuse a partial specialization
    # if a change in the template disconnects a guard from its allocation.
    for old, new in zip(FULL.bindings(), COMPACT.bindings(), strict=True):
        end = r"(?=;)" if old.startswith("buf ") else r"(?= (?:\|\||\{))"
        text, count = re.subn(r"\b" + re.escape(old) + end, new, text)
        if count != 1:
            raise ValueError(f"expected one renderer binding for {old}")
    return text
