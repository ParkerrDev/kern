"""Utility inputs shared by the recorded build and command-line studies."""
from . import read, sha

# These measured sources include the fallback returns once required after fail().
ARCHIVED = {
    "utilities/lls.kn": "evaluation/builds/history/startup-lls.kn",
    "utilities/lgrep.kn": "evaluation/blood/archive/pool/lgrep.kn",
    "utilities/lfind.kn": "evaluation/blood/archive/pool/lfind.kn",
    "evaluation/cli/records.kn": "evaluation/cli/archive/records.kn",
}
PINS = {
    "utilities/lls.kn": "025605ffcf284fb923be9a15b4875f94dcb5e7187c6a99bf18782e4885d8022a",
    "utilities/lgrep.kn": "f879d62938d82e3ca8e884ff17a3a449f1081ee8ef072342c837563754f43aaa",
    "utilities/lfind.kn": "6cb4da6aac8e94cb39be005b2557780a49be68be7707ed368b44f70d1fb40ee3",
    "evaluation/cli/records.kn": "9862898304f439e927d129ffae21190c2349167389000afe2062ac4d448cb0fa",
}


def recorded_input(path):
    data = read(ARCHIVED.get(path, path))
    if path in ARCHIVED and sha(data) != PINS[path]:
        raise ValueError(f"archived source changed: {path}")
    return data
