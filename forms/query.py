"""Filter, group and order one immutable table during form expansion."""
import operator
import re
from dataclasses import dataclass

from . import storage
from .table import MAX_CELLS, MAX_COLUMNS, NAME, Table, parse

MAX_BYTES = 8192
MAX_FILTERS = 16
TOKEN = re.compile(r'[^\s"]+(?:"(?:[^"\\]|\\.)*")?(?=\s|$)')
FILTER = re.compile(rf"\?({NAME.pattern})(!=|<=|>=|=|<|>)(.+)")
OPS = {"=": operator.eq, "!=": operator.ne, "<": operator.lt, ">": operator.gt,
       "<=": operator.le, ">=": operator.ge}
AGGREGATE = re.compile(rf"(count|min|max|sum)\(({NAME.pattern})\)")


def _tokens(body):
    if type(body) is not str or len(body) > MAX_BYTES or len(body.encode()) > MAX_BYTES:
        raise ValueError(f"expected a query of at most {MAX_BYTES} bytes")
    words = []
    pos = 0
    while pos < len(body):
        if body[pos].isspace():
            pos += 1
            continue
        match = TOKEN.match(body, pos)
        if not match:
            raise ValueError(f"invalid query token at character {pos + 1}")
        words.append(match[0])
        pos = match.end()
    return words


def _index(names, name):
    if name not in names:
        raise ValueError(f"unknown column {name!r}")
    return names.index(name)


def _predicate(source, column, op, literal):
    index = _index(source.columns, column)
    cell = parse("v\n" + literal)
    value = cell.rows[0][0]
    compare = OPS[op]
    if value is None:
        if op not in ("=", "!="):
            raise ValueError("null only supports = and !=")
        return lambda row: compare(row[index], None)
    if source.types[index] not in ("ANY", cell.types[0]):
        raise ValueError(f"incorrect type for {column}")
    return lambda row: row[index] is not None and compare(row[index], value)


@dataclass(frozen=True)
class Field:
    name: str
    index: int | None
    op: str = ""

    def update(self, current, row):
        if self.index is None:
            return current + 1
        value = row[self.index]
        if not self.op:
            return value
        if value is None:
            return current
        if self.op == "count":
            return current + 1
        if self.op == "min":
            return value if current is None else min(current, value)
        if self.op == "max":
            return value if current is None else max(current, value)
        total = (current or 0) + value
        if not -(1 << 63) <= total < (1 << 63):
            raise ValueError(f"{self.name} exceeds i64")
        return total


def _field(source, word):
    if word == "count()":
        return Field("count", None, "count")
    match = AGGREGATE.fullmatch(word)
    if not match:
        return Field(word, _index(source.columns, word))
    op, column = match.groups()
    index = _index(source.columns, column)
    if op == "sum" and source.types[index] not in ("INTEGER", "ANY"):
        raise ValueError(f"cannot sum {source.types[index].lower()} column {column}")
    return Field(f"{op}_{column}", index, op)


def _project(fields, matches):
    keys = [field.index for field in fields if not field.op]
    if len(keys) == len(fields):
        return [tuple(row[i] for i in keys) for row in matches]
    # Only an aggregate without grouping keys has a result for empty input.
    initial = [0 if field.op == "count" else None for field in fields]
    groups = {} if keys else {(): initial.copy()}
    for row in matches:
        key = tuple(row[i] for i in keys)
        if key not in groups:
            if (len(groups) + 1) * len(fields) > MAX_CELLS:
                raise ValueError("grouped result exceeds the table cell limit")
            groups[key] = initial.copy()
        state = groups[key]
        for i, field in enumerate(fields):
            state[i] = field.update(state[i], row)
    return list(map(tuple, groups.values()))


def _parse(body):
    words = _tokens(body)
    if not words or not NAME.fullmatch(words[0]):
        raise ValueError("expected a known table name")
    filters = []
    start = 1
    while start < len(words) and words[start].startswith("?"):
        if len(filters) >= MAX_FILTERS:
            raise ValueError(f"expected at most {MAX_FILTERS} predicates")
        match = FILTER.fullmatch(words[start])
        if not match:
            raise ValueError(f"invalid predicate {words[start]!r}")
        filters.append(match.groups())
        start += 1
    end = len(words)
    while end > start and words[end - 1][0] in "+-":
        end -= 1
    selected = words[start:end]
    if not 1 <= len(selected) <= MAX_COLUMNS:
        raise ValueError(f"expected 1 to {MAX_COLUMNS} output columns")
    return words[0], filters, selected, words[end:]


def _execute(source, predicates, selected, ordering):
    filters = [_predicate(source, *test) for test in predicates]
    fields = [_field(source, word) for word in (source.columns if selected == ["*"] else selected)]
    columns = tuple(field.name for field in fields)
    Table(columns, ())
    order = {}
    for word in ordering:
        index = _index(columns, word[1:])
        if index in order:
            raise ValueError(f"duplicate sort key {word[1:]}")
        order[index] = word[0] == "-"
    if not filters and selected == ["count()"]:
        height = len(source.rows) if isinstance(source, Table) else source.height
        return Table(columns, ((height,),))
    matches = source.rows
    if filters:
        matches = (row for row in matches if all(test(row) for test in filters))
    rows = _project(fields, matches)
    for index, descending in reversed(order.items()):
        rows.sort(key=lambda row, i=index: (row[i] is not None, row[i]), reverse=descending)
    return Table(columns, tuple(rows))


def evaluate(body: str, tables: dict[str, Table]) -> Table:
    name, filters, selected, ordering = _parse(body)
    if name not in tables:
        raise ValueError("expected a known table name")
    source = tables[name]
    if not isinstance(source, Table):
        raise TypeError("query input must be a table")
    return _execute(source, filters, selected, ordering)


def evaluate_stored(body: str, data: bytes) -> Table:
    """Query a KTB1 file, validating every column before returning any rows."""
    name, filters, selected, ordering = _parse(body)
    if name != "data":
        raise ValueError("expected a known table name")
    needed = None
    if selected != ["*"]:
        needed = {column for column, _, _ in filters}
        for word in selected:
            if word != "count()":
                agg = AGGREGATE.fullmatch(word)
                needed.add(agg[2] if agg else word)
    return _execute(storage._scan(data, needed), filters, selected, ordering)
