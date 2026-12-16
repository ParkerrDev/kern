"""Pair both shorter sources with the earlier Metal images and renewal peers."""
from .run import checks, design, main, sources


if __name__ == "__main__":
    main(__doc__, **design(True), prepare=sources, checks_for=checks)
