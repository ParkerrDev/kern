"""Pinned inputs for the recorded build, proof and command-line studies."""
from . import read, sha

# Keep the inputs used at collection time even as the live tools evolve.
ARCHIVED = {
    "native/locate/locate.s": "evaluation/builds/history/startup-locate.s",
    "tests/lfind.py": "evaluation/builds/history/startup-lfind.py",
    "tests/lgrep.py": "evaluation/builds/history/startup-lgrep.py",
    "bench/rust/Cargo.toml": "evaluation/builds/history/order-Cargo.toml",
    "evaluation/stats/timings.py": "evaluation/builds/history/order-timings.py",
    "utilities/lls.kn": "evaluation/builds/history/startup-lls.kn",
    "utilities/lgrep.kn": "evaluation/blood/archive/pool/lgrep.kn",
    "utilities/lfind.kn": "evaluation/blood/archive/pool/lfind.kn",
    "evaluation/cli/records.kn": "evaluation/cli/archive/records.kn",
    "evaluation/cli/usage.kn": "evaluation/cli/archive/usage.kn",
}
PINS = {
    "native/locate/locate.s": "9a9355b58ab2297f01cb5229a27f1854e20f86c8fd5465cfbc7bd221c02b9027",
    "tests/lfind.py": "ddc8021b790e62cec42891666a1485a538b337ab5a2752aacfa252f534f8e4dc",
    "tests/lgrep.py": "b5eca099b0a45d1436f19d7c0c509673b045f228f9b5e95b81d5ca221ac038df",
    "bench/rust/Cargo.toml": "04870add538de3d0cef6b740bd34b88caf06f3c34a7fe32ff75a080fba71a90b",
    "evaluation/stats/timings.py": "f0be1087fa4aa3f3b26f75e13024f77d43b4c78c8c1d85ac2b505c45a26a3566",
    "utilities/lls.kn": "025605ffcf284fb923be9a15b4875f94dcb5e7187c6a99bf18782e4885d8022a",
    "utilities/lgrep.kn": "f879d62938d82e3ca8e884ff17a3a449f1081ee8ef072342c837563754f43aaa",
    "utilities/lfind.kn": "6cb4da6aac8e94cb39be005b2557780a49be68be7707ed368b44f70d1fb40ee3",
    "evaluation/cli/records.kn": "9862898304f439e927d129ffae21190c2349167389000afe2062ac4d448cb0fa",
    "evaluation/cli/usage.kn": "034beb5e521f5ce03ff67c4c5c17dc022d67c831484506226e494da23113a807",
}


def recorded_input(path):
    data = read(ARCHIVED.get(path, path))
    if path in ARCHIVED and sha(data) != PINS[path]:
        raise ValueError(f"archived source changed: {path}")
    return data
