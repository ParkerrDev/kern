"""A bounded prefix of form declarations, followed by ordinary Kern source."""
import re
from dataclasses import dataclass
from pathlib import Path

from . import icon, solid, table

NAME = r"[a-z][a-z0-9_]{0,63}"
HEADER = re.compile(rf"(list|table|icon|solid|query|path)\s+({NAME})\s*\{{")
SPACE = re.compile(r"(?:\s+|(?:#|//)[^\n]*)+")
EXTRUSION = re.compile(rf"extrude\s+({NAME})\s+([0-9]{{1,7}})")
TRACE = re.compile(rf"follow\s+({NAME})\s+([0-9]{{1,7}})")
MAX_BYTES = 8 << 20
MAX_FORMS = 128
MAX_SLOTS = 256


@dataclass(frozen=True)
class Asset:
    kind: str
    value: object
    expression: str = ""


def _end(text, start):
    quoted = escaped = False
    for pos in range(start, len(text)):
        char = text[pos]
        if escaped:
            escaped = False
        elif quoted and char == "\\":
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted and char == "}":
            return pos
        elif not quoted and char == "{":
            raise ValueError("unexpected nested block")
    raise ValueError("unterminated declaration")


def _relation(asset):
    if asset.kind in ("table", "query"):
        return asset.value
    if asset.kind == "icon" and asset.value.polygon:
        return table.Table(("x", "y"), asset.value.polygon)
    if asset.kind == "solid":
        return table.Table(("x", "y", "z"), asset.value.vertices)
    if asset.kind == "path":
        return table.Table(("x", "y", "z", "feed", "mode"),
                           tuple((m.x, m.y, m.z, m.feed, m.mode) for m in asset.value.moves))
    raise ValueError("expected a table, query or coordinate source")


# Native list quotes are raw byte runs. Table strings have different
# escaping rules, so skip comments and find the closing brace here.
LIST_ITEM = re.compile(r'"([^"\x00-\x1f]{1,256})"|0|-?[1-9][0-9]{0,18}')
LIST_SPACE = re.compile(r'(?:[ \t\r\n]+|(?:#|//)[^\n]*)+')


def _list(text, pos):
    values = []
    while True:
        space = LIST_SPACE.match(text, pos)
        if space:
            pos = space.end()
        if text.startswith("}", pos) and values:
            return tuple(values), pos
        item = LIST_ITEM.match(text, pos)
        if not item or (values and not space):
            raise ValueError("expected a separated integer or quoted byte run")
        if item[1] is None:
            value = int(item[0])
            if not -(1 << 63) <= value < (1 << 63):
                raise ValueError("list value outside signed 64 bits")
            values.append(value)
        else:
            values.extend(item[1].encode("utf-8"))
        if len(values) > MAX_SLOTS:
            raise ValueError("expected 1 to 256 list elements")
        pos = item.end()


def _parse(kind, body, assets):
    profile = {"solid": EXTRUSION, "path": TRACE}.get(kind)
    if profile and (match := profile.fullmatch(body)):
        source = assets.get(match[1])
        if not source or source.kind != "icon" or not source.value.polygon:
            raise ValueError("expected a previous icon with one polygon")
        points = source.value.polygon
        parameter = int(match[2])
        if kind == "solid":
            return solid.extrude(points, parameter)
        from .path import Move, PathData
        return PathData(tuple(Move(x, y, 0, parameter, int(index > 0))
                              for index, (x, y) in enumerate((*points, points[0]))))
    if kind == "query":
        from .query import evaluate
        name = body.split(maxsplit=1)[0] if body else ""
        return evaluate(body, {name: _relation(assets[name])} if name in assets else {})
    if kind == "path":
        from .path import parse as motion
        return motion(body)
    return {"table": table, "icon": icon, "solid": solid}[kind].parse(body)


def parse(text):
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("source exceeds 8 MiB")
    assets = {}
    pos = 0
    cells = 0
    while True:
        space = SPACE.match(text, pos)
        start = space.end() if space else pos
        match = HEADER.match(text, start)
        if not match:
            return assets, text[pos:]
        kind, name = match.groups()
        try:
            if len(assets) >= MAX_FORMS or name in assets:
                raise ValueError("too many forms or duplicate name")
            if kind == "list":
                value, end = _list(text, match.end())
                body = ""
            else:
                end = _end(text, match.end())
                body = text[match.end():end].strip(" \r\n\t")
                value = _parse(kind, body, assets)
            if isinstance(value, table.Table):
                cells += len(value.columns)*len(value.rows)
                if cells > table.MAX_CELLS:
                    raise ValueError("combined tables exceed the cell limit")
            expression = " ".join(body.split()) if kind == "query" else ""
            profile = {"solid": EXTRUSION, "path": TRACE}.get(kind)
            if profile and (ref := profile.fullmatch(body)):
                expression = f"{body.split()[0]} {ref[1]} {int(ref[2])}"
            assets[name] = Asset(kind, value, expression)
        except ValueError as exc:
            line = text.count("\n", 0, start) + 1
            raise ValueError(f"line {line}, {kind} {name}: {exc}") from exc
        pos = end + 1


def read(path: Path):
    with path.open("rb") as stream:
        return parse(stream.read(MAX_BYTES + 1).decode("utf-8"))


def _fields(asset):
    value = asset.value
    if asset.kind == "list":
        yield "", value
    elif asset.kind in ("table", "query"):
        yield "rows", len(value.rows)
        if not 0 < len(value.rows) <= MAX_SLOTS:
            return
        for col, name in enumerate(value.columns):
            if value.types[col] == "INTEGER":
                cells = tuple(row[col] for row in value.rows)
                if None not in cells:
                    yield name, cells
    elif asset.kind == "icon":
        yield "width", value.width
        yield "height", value.height
        yield "shapes", len(value.shapes)
        if value.polygon:
            yield "points", len(value.polygon)
            if len(value.polygon) <= MAX_SLOTS:
                yield from zip("xy", zip(*value.polygon))
    elif asset.kind == "solid":
        whole, half = divmod(value.area2 * value.height, 2)
        yield "area2", value.area2
        yield "height", value.height
        yield "volume_whole", whole
        yield "volume_half", half
        yield "vertices", len(value.vertices)
        yield "faces", len(value.faces)
        yield from zip("xyz", zip(*value.vertices))
        if len(value.faces) <= MAX_SLOTS:
            yield from zip("abc", zip(*value.faces))
    elif asset.kind == "path":
        yield "count", len(value.moves)
        if len(value.moves) <= MAX_SLOTS:
            for field in ("x", "y", "z", "feed", "mode"):
                yield field, tuple(getattr(move, field) for move in value.moves)


def _geometry(asset, native):
    if asset.kind == "icon":
        if asset.value.polygon and len(asset.value.polygon) > MAX_SLOTS:
            return None
        return icon.encode(asset.value)
    if asset.kind not in ("path", "solid"):
        return None
    if asset.kind == "path" and len(asset.value.moves) > MAX_SLOTS:
        return None
    if asset.expression:
        pattern = TRACE if asset.kind == "path" else EXTRUSION
        ref = pattern.fullmatch(asset.expression)
        if ref and ref[1] in native:
            return asset.expression
    if asset.kind == "solid":
        return solid.encode(asset.value)
    from .path import encode
    return encode(asset.value)


def lower(assets, code, *, native_geometry=True):
    declarations = []
    names = set()
    native = set()
    size = len(code.encode("utf-8"))
    for name, asset in assets.items():
        declaration = None
        if (asset.kind in ("table", "query") and 0 < len(asset.value.rows) <= MAX_SLOTS
                and all(type(cell) is int for row in asset.value.rows for cell in row)):
            if asset.kind == "table":
                declaration = f"table {name}{{{table.encode(asset.value)}}}\n"
            # A nonempty native input has no nulls or untyped columns.
            # Keep predicates against null and all mixed data in the reader.
            elif (asset.expression.partition(" ")[0] in native
                  and re.fullmatch(r"[a-z0-9_ ?!<>=()+*-]+", asset.expression)):
                declaration = f"query {name}{{{asset.expression}}}\n"
        geometry = _geometry(asset, native) if native_geometry else None
        if geometry:
            declaration = f"{asset.kind} {name}{{{geometry}}}\n"
        if declaration:
            symbols = [name]
            if geometry and (asset.kind != "icon" or asset.value.polygon):
                symbols.append(f"{name}_rows")
            if asset.kind == "solid" and len(asset.value.faces) > MAX_SLOTS:
                for field in "abc":
                    symbols.extend((f"{name}_{field}", f"{name}_{field}_count"))
            for symbol in symbols:
                if symbol in names:
                    raise ValueError(f"duplicate generated function {symbol}")
                names.add(symbol)
            native.add(name)
            size += len(declaration)
            if size > MAX_BYTES:
                raise ValueError("expanded source exceeds 8 MiB")
            declarations.append(declaration)
        for suffix, value in _fields(asset):
            fn = name + ("_" + suffix if suffix else "")
            for symbol in (fn,) if type(value) is int else (fn, f"{fn}_count"):
                if symbol in names:
                    raise ValueError(f"duplicate generated function {symbol}")
                names.add(symbol)
            if declaration:
                continue
            if type(value) is int:
                source = f"fn {fn}() = {value}\n"
            else:
                cells = " ".join(map(str, value))
                source = f"list {fn}{{{cells}}}\n"
            size += len(source)
            if size > MAX_BYTES:
                raise ValueError("expanded source exceeds 8 MiB")
            declarations.append(source)
    return "".join(declarations) + code
