"""Filter, group and order one immutable table during form expansion."""
import operator
import re
from dataclasses import dataclass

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


def _predicate(source, word):
    match = FILTER.fullmatch(word)
    if not match:
        raise ValueError(f"invalid predicate {word!r}")
    column, op, literal = match.groups()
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

    def aggregate(self, rows):
        if self.index is None:
            return len(rows)
        if not self.op:
            return rows[0][self.index]
        values = (row[self.index] for row in rows if row[self.index] is not None)
        if self.op == "count":
            return sum(1 for _ in values)
        if self.op == "min":
            return min(values, default=None)
        if self.op == "max":
            return max(values, default=None)
        total = None
        for value in values:
            total = (total or 0) + value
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
    if op == "sum" and source.types[index] == "TEXT":
        raise ValueError(f"cannot sum text column {column}")
    return Field(f"{op}_{column}", index, op)


def _project(fields, matches):
    keys = [field.index for field in fields if not field.op]
    if len(keys) == len(fields):
        return [tuple(row[i] for i in keys) for row in matches]
    # Only an aggregate without grouping keys has a result for empty input.
    groups = {} if keys else {(): []}
    for row in matches:
        key = tuple(row[i] for i in keys)
        groups.setdefault(key, []).append(row)
        if len(groups) * len(fields) > MAX_CELLS:
            raise ValueError("grouped result exceeds the table cell limit")
    return [tuple(field.aggregate(group) for field in fields) for group in groups.values()]


def evaluate(body: str, tables: dict[str, Table]) -> Table:
    words = _tokens(body)
    if not words or not NAME.fullmatch(words[0]) or words[0] not in tables:
        raise ValueError("expected a known table name")
    source = tables[words[0]]
    if not isinstance(source, Table):
        raise TypeError("query input must be a table")
    filters = []
    start = 1
    while start < len(words) and words[start].startswith("?"):
        if len(filters) >= MAX_FILTERS:
            raise ValueError(f"expected at most {MAX_FILTERS} predicates")
        filters.append(_predicate(source, words[start]))
        start += 1
    end = len(words)
    while end > start and words[end - 1][0] in "+-":
        end -= 1
    selected = words[start:end]
    if not 1 <= len(selected) <= MAX_COLUMNS:
        raise ValueError(f"expected 1 to {MAX_COLUMNS} output columns")
    fields = [_field(source, word) for word in (source.columns if selected == ["*"] else selected)]
    columns = tuple(field.name for field in fields)
    Table(columns, ())
    order = {}
    for word in words[end:]:
        index = _index(columns, word[1:])
        if index in order:
            raise ValueError(f"duplicate sort key {word[1:]}")
        order[index] = word[0] == "-"
    matches = (row for row in source.rows if all(test(row) for test in filters))
    rows = _project(fields, matches)
    for index, descending in reversed(order.items()):
        rows.sort(key=lambda row, i=index: (row[i] is not None, row[i]), reverse=descending)
    return Table(columns, tuple(rows))
