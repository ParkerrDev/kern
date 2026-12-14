"""Small integer vector drawings, with explicit geometry and paint."""
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

NS = "http://www.w3.org/2000/svg"
LIMIT = 65536
ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4, "Z": 0}
COLOR = r"[0-9a-f]{3}(?:[0-9a-f]{3})?"
STYLE = re.compile(rf"(?:f({COLOR})?)?(?:([sb])([0-9]{{1,4}})(?:,({COLOR}))?)?")
INK = {"fill": "#000", "stroke": "none", "stroke-width": "1",
       "stroke-linecap": "butt", "stroke-linejoin": "miter"}
Step = tuple[str, tuple[int, ...]]


def _input(text):
    if not isinstance(text, str) or not text.isascii() or len(text) > LIMIT:
        raise ValueError("expected up to 64 KiB of ASCII drawing data")
    return text.strip(" \r\n\t")


def _numbers(text):
    text = text.strip(" \r\n\t")
    if not text:
        return ()
    parts = re.split(r"[ \t\n\r]*,[ \t\n\r]*|[ \t\n\r]+", text)
    if any(not re.fullmatch("[0-9]{1,4}", s) for s in parts):
        raise ValueError("expected unsigned integer coordinates")
    return tuple(map(int, parts))


def _value(text):
    (value,) = _numbers(text)
    return value


def _pair(points, close):
    if len(points) < (6 if close else 4) or len(points) % 2:
        raise ValueError("too few points or missing y coordinate")
    steps = tuple(("L" if i else "M", points[i:i+2]) for i in range(0, len(points), 2))
    return steps + (("Z", ()),) if close else steps


def _path(data):
    tokens = re.split("([MLHVQCZ])", data.strip(" \t\r\n"))
    if tokens[0]:
        raise ValueError("unsupported path command")
    steps = []
    for op, tail in zip(tokens[1::2], tokens[2::2]):
        size, coords = ARITY[op], _numbers(tail)
        if op == "Z" and not coords:
            steps.append((op, ()))
        elif not size or not coords or len(coords) % size:
            raise ValueError(f"wrong number of coordinates for {op}")
        else:
            for i in range(0, len(coords), size):
                steps.append(("L" if i and op == "M" else op, coords[i:i+size]))
    return tuple(steps)


def _color(value):
    if value == "none":
        return value
    if value == "black":
        return "#000"
    value = value.lower()
    if not re.fullmatch("#"+COLOR, value):
        raise ValueError("expected an RGB colour or none")
    if len(value) == 7 and value[1::2] == value[2::2]:
        return "#" + value[1::2]
    return value


@dataclass(frozen=True)
class Shape:
    steps: tuple[Step, ...]
    fill: str = "none"
    stroke: str = "#000"
    width: int = 2
    rounded: bool = True

    def __post_init__(self):
        if self.fill == self.stroke == "none":
            raise ValueError("drawing needs a fill or stroke")
        if _color(self.fill) != self.fill or _color(self.stroke) != self.stroke:
            raise ValueError("use normalized RGB colours")
        if type(self.width) is not int or not 1 <= self.width <= 4096:
            raise ValueError("invalid stroke width")
        if self.stroke == "none" and (self.width != 1 or self.rounded):
            raise ValueError("stroke settings need a stroke")

    def style(self):
        fill = "" if self.fill == "none" else "f" + ("" if self.fill == "#000" else self.fill[1:])
        if self.stroke == "none":
            return fill
        pen = ("s" if self.rounded else "b") + str(self.width)
        color = "" if self.stroke == "#000" else "," + self.stroke[1:]
        return "" if fill + pen + color == "s2" else fill + pen + color

    def svg_style(self):
        return {"fill": self.fill, "stroke": self.stroke, "stroke-width": str(self.width),
                "stroke-linecap": "round" if self.rounded else "butt",
                "stroke-linejoin": "round" if self.rounded else "miter"}


def _geometry(steps, width, height):
    if not steps or len(steps) > 512:
        raise ValueError("expected 1 to 512 commands per shape")
    if any(type(n) is not int for _, args in steps for n in args):
        raise ValueError("coordinates must be integers")
    if len(steps) == 1:
        op, args = steps[0]
        if op == "O":
            x, y, r = args
            if r <= 0 or r > min(x, y, width-x, height-y):
                raise ValueError("circle outside canvas or empty")
        elif op == "R":
            x, y, w, h, r = args
            if min(x, y, r) < 0 or min(w, h) <= 0 or x+w > width or y+h > height or 2*r > min(w, h):
                raise ValueError("invalid rectangle")
        else:
            raise ValueError("path needs a drawing command")
        return
    last = "Z"
    for op, args in steps:
        if len(args) != ARITY.get(op) or (last == "Z" and op != "M") or (last == "M" and op in "MZ"):
            raise ValueError("invalid path sequence")
        for i, n in enumerate(args):
            if not 0 <= n <= (height if op == "V" or i % 2 else width):
                raise ValueError("path outside canvas")
        last = op
    if last == "M":
        raise ValueError("unfinished path")


@dataclass(frozen=True)
class Icon:
    width: int
    height: int
    shapes: tuple[Shape, ...]

    def __post_init__(self):
        if any(type(n) is not int or not 1 <= n <= 4096 for n in (self.width, self.height)):
            raise ValueError("each canvas side must be 1 to 4096")
        if not 1 <= len(self.shapes) <= 64:
            raise ValueError("expected 1 to 64 shapes")
        for shape in self.shapes:
            _geometry(shape.steps, self.width, self.height)

    @property
    def polygon(self):
        """Return one straight closed contour, leaving topology checks to the solid builder."""
        if len(self.shapes) != 1:
            return None
        steps = self.shapes[0].steps
        if steps[0][0] == "R" and not steps[0][1][4]:
            x, y, w, h, _ = steps[0][1]
            return ((x, y), (x+w, y), (x+w, y+h), (x, y+h))
        if steps[-1][0] != "Z":
            return None
        points = [steps[0][1]]
        for op, args in steps[1:-1]:
            x, y = points[-1]
            if op == "L":
                points.append(args)
            elif op == "H":
                points.append((args[0], y))
            elif op == "V":
                points.append((x, args[0]))
            else:
                return None
        if points[-1] == points[0]:
            points.pop()
        return tuple(points) if len(points) >= 3 else None


def _unpack(group):
    digits = group[0]
    if len(digits) % 2:
        raise ValueError("expected two digits per coordinate")
    return " ".join(digits[i:i+2] for i in range(0, len(digits), 2))


def _shape(text):
    match = STYLE.match(text.lstrip(" \t\r\n"))
    fill, pen, width, color = match.groups()
    drawing = match.string[match.end():].strip(" \t\r\n")
    if drawing.startswith("!"):
        if not re.fullmatch("[A-Z0-9]+", drawing[1:]):
            raise ValueError("expected packed geometry")
        drawing = re.sub("[0-9]+", _unpack, drawing[1:])
    if drawing.startswith("P"):
        steps = _pair(_numbers(drawing[1:]), True)
    elif drawing.startswith(("O", "R")):
        args = _numbers(drawing[1:])
        if drawing.startswith("R") and len(args) == 4:
            args += (0,)
        steps = ((drawing[0], args),)
    else:
        steps = _path(drawing)
    if not match.group():
        return Shape(steps)
    paint = _color("#"+(fill or "000")) if match.group().startswith("f") else "none"
    ink = _color("#"+(color or "000")) if pen else "none"
    return Shape(steps, paint, ink, int(width or "1"), pen == "s")


def parse(body: str) -> Icon:
    text = _input(body)
    width = height = 24
    if text.startswith("@"):
        canvas = re.match(r"@([0-9]{1,4})[ \t]+([0-9]{1,4})(?:[ \r\n\t]+|(?=[!fsbMOPR]))", text)
        if not canvas:
            raise ValueError("expected @width height")
        width, height = map(int, canvas.groups())
        text = text[canvas.end():]
    if text.count("|") >= 64:
        raise ValueError("too many shapes")
    return Icon(width, height, tuple(_shape(s) for s in text.split("|")))


def _join(values):
    return " ".join(map(str, values))


def _drawing(steps, compact=False):
    if compact and steps[-1][0] == "Z" and len(steps) >= 4 and all(op == "L" for op, _ in steps[1:-1]):
        return "P" + _join(n for _, coords in steps[:-1] for n in coords)
    parts, last = [], None
    for op, args in steps:
        if op == "R" and not args[-1]:
            args = args[:-1]
        prefix = " " if op == last and op in "LHVQC" else op
        parts.append(prefix + _join(args))
        last = "L" if op == "M" else op
    return "".join(parts)


def _compact(shape, packed):
    data = _drawing(shape.steps, True)
    if packed and " " in data and all(n < 100 for _, args in shape.steps for n in args):
        data = "!" + re.sub("[0-9]+", lambda m: m[0].zfill(2), data).replace(" ", "")
    return shape.style() + data


def encode(icon: Icon, *, packed=True) -> str:
    canvas = "" if (icon.width, icon.height) == (24, 24) else f"@{icon.width} {icon.height}"
    return _input(canvas + "|".join(_compact(s, packed) for s in icon.shapes))


def _attributes(attrs):
    return "".join(f' {key}="{value}"' for key, value in attrs.items())


def svg(icon: Icon) -> str:
    styles = [s.svg_style() for s in icon.shapes]
    common = {k: v for k, v in styles[0].items() if v != INK[k] and all(a[k] == v for a in styles)}
    root = f'<svg xmlns="{NS}" viewBox="0 0 {icon.width} {icon.height}"'
    pieces = [root + _attributes(common) + ">"]
    for shape, style in zip(icon.shapes, styles):
        op, args = shape.steps[0]
        if op == "O":
            name, attrs = "circle", dict(zip(("cx", "cy", "r"), args))
        elif op == "R":
            name, attrs = "rect", dict(zip(("x", "y", "width", "height", "rx"), args))
            if not attrs["rx"]:
                del attrs["rx"]
        else:
            name, attrs = "path", {"d": _drawing(shape.steps)}
        attrs.update({k: v for k, v in style.items() if k not in common and v != INK[k]})
        pieces.append(f"<{name}{_attributes(attrs)}/>")
    return _input("".join(pieces) + "</svg>")


def _paint(ink):
    fill, stroke = _color(ink["fill"]), _color(ink["stroke"])
    cap = (ink["stroke-linecap"], ink["stroke-linejoin"])
    if cap not in (("round", "round"), ("butt", "miter")):
        raise ValueError("unsupported cap and join pair")
    width = _value(ink["stroke-width"])
    if not 1 <= width <= 4096:
        raise ValueError("invalid stroke width")
    return fill, stroke, width if stroke != "none" else 1, cap[0] == "round" and stroke != "none"


def _svg_shape(node, defaults):
    if len(node) or (node.text or "").strip() or (node.tail or "").strip():
        raise ValueError("nested shapes and text are unsupported")
    attrs = dict(node.attrib)
    paint = _paint({k: attrs.pop(k, v) for k, v in defaults.items()})
    if node.tag == f"{{{NS}}}path":
        steps = _path(attrs.pop("d"))
    elif node.tag == f"{{{NS}}}circle":
        steps = (("O", tuple(_value(attrs.pop(k)) for k in ("cx", "cy", "r"))),)
    elif node.tag == f"{{{NS}}}rect":
        dims = tuple(_value(attrs.pop(k)) for k in ("x", "y", "width", "height"))
        steps = (("R", dims + (_value(attrs.pop("rx", "0")),)),)
    elif node.tag in (f"{{{NS}}}polygon", f"{{{NS}}}polyline"):
        steps = _pair(_numbers(attrs.pop("points")), node.tag.endswith("polygon"))
    elif node.tag == f"{{{NS}}}line":
        steps = _pair(tuple(_value(attrs.pop(k)) for k in ("x1", "y1", "x2", "y2")), False)
    else:
        raise ValueError("unsupported SVG element")
    if attrs:
        raise ValueError("unsupported shape attribute")
    return Shape(steps, *paint)


def from_svg(text: str) -> Icon:
    data = _input(text)
    if any(token in data for token in ("<!", "<?", "&")):
        raise ValueError("declarations, instructions and references are unsupported")
    try:
        root = ET.fromstring(data)
        if root.tag != f"{{{NS}}}svg" or (root.text or "").strip():
            raise ValueError("expected SVG root")
        x, y, width, height = _numbers(root.attrib.pop("viewBox"))
        if x or y or root.attrib.keys() - INK.keys():
            raise ValueError("unsupported viewBox origin or root attribute")
        if len(root) > 64:
            raise ValueError("too many shapes")
        styles = INK | root.attrib
        _paint(styles)
        return Icon(width, height, tuple(_svg_shape(child, styles) for child in root))
    except (ET.ParseError, KeyError) as error:
        raise ValueError("malformed or incomplete SVG") from error
