"""Select a level of an already reduced, premultiplied image."""

from typing import NamedTuple

from .protocol import Level


class Chain(NamedTuple):
    levels: tuple[Level, ...]

    def select(self, mode, drawn, side):
        # Same thresholds as last_level in stream.kn. Draw dimensions have
        # already been converted to binary32 by the Paint scene reader.
        current = self.levels[0]
        x = min(current.width, max(1, drawn[0]))
        y = min(current.height, max(1, drawn[1]))
        for lower in self.levels[1:]:
            if max(current.width, current.height) <= side and (
                mode == "nearest" or lower.width < x or lower.height < y
            ):
                break
            current = lower
        return current
