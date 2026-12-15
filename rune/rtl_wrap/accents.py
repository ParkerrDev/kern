"""Derive the bounded Latin subset from the font library's canonical pairs."""
from rune.font.compositions import pairs


def compositions():
    for key, scalar in sorted(pairs()):
        base, mark = divmod(key, 2048)
        if base < 128 and (scalar < 384 or mark in (768, 769)):
            yield key, scalar


def table():
    yield "# ASCII base * 2048 + accent. Derived by accents.py from font/compositions.py."
    yield "table rw_pairs {"
    yield "  key scalar"
    for key, scalar in compositions():
        yield f"  {key} {scalar}"
    yield "}"


if __name__ == "__main__":
    print("\n".join(table()))
