"""In-memory binary baselines for trusted tables created by the benchmark."""
import pickle
from functools import partial
from io import BytesIO

import fastavro
import pyarrow as pa
from pyarrow import feather, orc, parquet

from forms.table import Table


def _arrow(table):
    # ORC has no null-only primitive. Reconstruct ANY from the absence of values.
    arrays = [
        pa.array([row[i] for row in table.rows], type=pa.string() if kind == "TEXT" else pa.int64())
        for i, kind in enumerate(table.types)
    ]
    return pa.Table.from_arrays(arrays, names=list(table.columns))


def _columnar(write, read, **settings):
    def encode(table):
        stream = pa.BufferOutputStream()
        write(_arrow(table), stream, **settings)
        return stream.getvalue().to_pybytes()

    def decode(data):
        result = read(pa.BufferReader(data))
        cells = (column.to_pylist() for column in result.columns)
        return Table(tuple(result.column_names), tuple(zip(*cells, strict=True)))

    return encode, decode


def _avro(table, codec="null"):
    fields = []
    for i, (name, kind) in enumerate(zip(table.columns, table.types, strict=True)):
        primitive = {"ANY": "null", "INTEGER": "long", "TEXT": "string"}[kind]
        nullable = kind != "ANY" and any(row[i] is None for row in table.rows)
        fields.append({"name": name, "type": ["null", primitive] if nullable else primitive})
    schema = {"type": "record", "name": "Row", "fields": fields}
    records = (dict(zip(table.columns, row, strict=True)) for row in table.rows)
    stream = BytesIO()
    fastavro.writer(stream, schema, records, codec=codec, sync_marker=b"0123456789abcdef")
    return stream.getvalue()


def _read_avro(data):
    records = fastavro.reader(BytesIO(data))
    columns = tuple(field["name"] for field in records.writer_schema["fields"])
    return Table(columns, tuple(tuple(record[c] for c in columns) for record in records))


class _Tuples(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError("table tuples need no global names")


def _pickle(table):
    return pickle.dumps((table.columns, table.rows), protocol=5)


def _read_pickle(data):
    columns, rows = _Tuples(BytesIO(data)).load()
    return Table(columns, rows)


def _parquet(stream):
    return parquet.ParquetFile(stream).read(use_threads=False)


def _columns(codec):
    return {
        "Parquet": _columnar(parquet.write_table, _parquet,
                             compression=codec, store_schema=False),
        "Feather": _columnar(feather.write_feather, partial(feather.read_table, use_threads=False),
                             compression=codec or "uncompressed", version=2),
        "ORC": _columnar(orc.write_table, orc.read_table, compression=codec or "uncompressed"),
    }


CODECS = {**_columns(None), "Avro": (_avro, _read_avro), "Pickle": (_pickle, _read_pickle)}
COMPRESSED = {f"{name} zstd": pair for name, pair in _columns("zstd").items()}
COMPRESSED["Avro deflate"] = partial(_avro, codec="deflate"), _read_avro


def check():
    from bench.form_tables import datasets

    cases = dict(datasets())
    cases["empty"] = Table(("a", "b"), ())
    cases["nulls"] = Table(("x",), ((None,),))
    cases["edges"] = Table(("x", "y", "z"), (
        (-(1 << 63), "", None), ((1 << 63) - 1, None, None), (None, "00", None),
    ))
    cases["long"] = Table(("x",), (("🌅" * 100000,),))
    cases["many"] = Table(("n", "s"), tuple((i, f"row{i % 256}") for i in range(65536)))
    for name, (write, read) in (CODECS | COMPRESSED).items():
        for case, table in cases.items():
            data = write(table)
            if read(data) != table:
                raise ValueError(f"{name} changed {case}")
            if write(table) != data:
                raise ValueError(f"{name} did not reproduce {case}")
        print(f"{name} passed {len(cases)} round trips and repeat writes")


if __name__ == "__main__":
    check()
