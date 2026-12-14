"""Pack complete mip levels into tightly cropped RGBA pages."""

from dataclasses import dataclass, field

SHELF_SIZE = 1024


@dataclass
class Page:
    side: int
    width: int = 0
    height: int = 0
    shelves: list = field(default_factory=list)

    def place(self, w, h, refill):
        # Height ordering lets any earlier shelf accept a later tile.
        start = 0 if refill else max(0, len(self.shelves) - 1)
        for i in range(start, len(self.shelves)):
            x, y = self.shelves[i]
            if x + w <= self.side:
                self.shelves[i] = (x + w, y)
                self.width = max(self.width, x + w)
                return x, y, w, h
        if w > self.side or self.height + h > self.side:
            return None
        y = self.height
        self.shelves.append((w, y))
        self.height += h
        self.width = max(self.width, w)
        return 0, y, w, h


def locate(pages, tile, side, count, refill):
    w, h = tile.width, tile.height
    dedicated = max(w, h) > side
    if not dedicated:
        for index, page in enumerate(pages):
            slot = page.place(w, h, refill)
            if slot is not None:
                return index, slot
    if len(pages) >= count:
        raise ValueError("image page count exceeded")
    # Dedicated pages never acquire a shelf.
    pages.append(Page(0, w, h) if dedicated else Page(side, w, h, [(w, 0)]))
    return len(pages) - 1, (0, 0, w, h)


def pack_tiles(tiles, side, limits=None):
    """Keep legacy placement on one page. Multiple pages reuse earlier gaps."""
    shelf = min(SHELF_SIZE, side) if limits else side
    count = limits.count if limits else 1
    budget = limits.budget if limits else 4 * side**2
    if limits and side > limits.side:
        raise ValueError("image page side exceeds profile")
    pages = []
    positions = {}
    for key, tile in sorted(
        tiles.items(), key=lambda t: (-t[1].height, -t[1].width, t[0])
    ):
        if not (1 <= tile.width <= side and 1 <= tile.height <= side):
            raise ValueError("selected level exceeds the page")
        if len(tile.pixels) != 4 * tile.width * tile.height:
            raise ValueError("invalid mip data length")
        positions[key] = locate(pages, tile, shelf, count, limits is not None)

    if sum(4 * p.width * p.height for p in pages) > budget:
        raise ValueError("padded image pages exceed byte budget")
    images = [
        {
            "width": p.width,
            "height": p.height,
            "data": bytearray(4 * p.width * p.height),
        }
        for p in pages
    ]
    for key, (index, (x, y, w, h)) in positions.items():
        image = images[index]
        pixels = tiles[key].pixels
        stride = 4 * w
        for row in range(h):
            start = 4 * ((y + row) * image["width"] + x)
            image["data"][start : start + stride] = pixels[
                row * stride : (row + 1) * stride
            ]
    return positions, images
