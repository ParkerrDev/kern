"""Long fixed strings and ordered reference outputs, shared across the four search tools."""
from hashlib import sha256
from random import Random

from evaluation.blood import published
from evaluation.cli import folding, paired


# Select the source searches before measuring either build on this corpus.
JOBS = {
    "vienna": ("log", "Straße gesperrt in Wien"),
    "report": ("log", "SERVICE DE VÉRIFICATION TERMINÉ"),
    "greek": ("log", "Καταγραφή ολοκληρώθηκε"),
    "update": ("log", "СЕРВИС ОБНОВЛЕНИЯ ДАННЫХ"),
    "remote": ("log", "Transport to 𐐀eseret via Kelvin"),
    "queue": ("log", "queue size exceeds 25 µm limit"),
    "session": ("log", "session opened for user"),
    "cjk": ("log", "処理完了 ログファイルの保存先は東京"),
    "prefix": ("near", "a" * 128 + "b"),
    "sigma": ("near", "σ" * 96 + "µ"),
    "period": ("near", "abab" * 16 + "aaba"),
    "derive": ("source", "#[DERIVE(DEBUG, CLONE"),
    "config": ("source", '#[cfg(target_arch = "'),
    "create": ("source", "pub conſt fn new("),
    "compare": ("source", "Some(Ordering::Less)"),
    "code": ("source", "https://github.com/rust-lang/rust"),
}
MESSAGES = (
    "ſtraẞe gesperrt in wien", "service de vérification terminé", "ΚΑΤΑΓΡΑΦΉ ΟΛΟΚΛΗΡΏΘΗΚΕ",
    "Сервис обновления данных", "TRANSPORT TO 𐐨ESERET VIA KELVIN", "QUEUE SIZE EXCEEDS 25 ΜM LIMIT",
    "Seſſion opened for user", "処理完了 ログファイルの保存先は東京",
)
NOISE = (
    "Straße gesperrt in Berlin", "service de vérification en cours", "Καταγραφή σε εξέλιξη",
    "сервис обновления завершён", "transport to Deseret via Kelvin", "queue size exceeds 25 mm limit",
    "session opened for robot", "処理完了 ログファイルの保存先は大阪", "session closed for user",
    "service started successfully", "cache refresh complete", "system awaiting a response",
)


def commands(jobs=JOBS):
    args = ["-j1", "-Fi", "--"]
    flags = ["--no-config", "--color", "never", "-a", *args]
    return {k: dict(stdin=file, SlopLang=["/lgrep", "--unicode", *args, p],
                    Previous=["/previous", "--unicode", *args, p],
                    Blood=["/bgrep", *flags, p], ripgrep=["/rg", *flags, p])
            for k, (file, p) in jobs.items()}


def log_lines():
    rng = Random(8837)
    for i in range(90000):
        msg = rng.choice(NOISE if rng.randrange(32) else MESSAGES)
        yield f"service={i%38} status=ok session={i*7} {msg} task={i}\n".encode()


def near_lines():
    for i in range(4096):
        yield ("a" * 192 + ("B" if i % 67 == 0 else "C") + "\n").encode()
        yield ("Σς" * 80 + ("μ" if i % 71 == 0 else "δ") + "\n").encode()
        yield ("ABab" * 64 + ("AABA" if i % 73 == 0 else "BABA") + "\n").encode()


def source_lines():
    for name in published.fixture_files():
        with (published.WORK/name).open("rb") as raw:
            for line in raw:
                yield line if line.endswith(b"\n") else line+b"\n"


def inputs(root, source=True, *, jobs=JOBS, extra=()):
    mapping = folding.reference()
    hashes = {k: sha256() for k in jobs}
    counts = dict.fromkeys(jobs, 0)
    files = {}
    for file, reader in (("log", log_lines), ("near", near_lines), ("source", source_lines), *extra):
        if file == "source" and not source:
            continue
        words = {k: word.translate(mapping) for k, (f, word) in jobs.items() if f == file}
        path = root/file
        rows = 0
        with path.open("wb") as output:
            for row in reader():
                rows += 1
                output.write(row)
                folded = row.decode("utf-8", "surrogateescape").translate(mapping)
                for k, word in words.items():
                    if word in folded:
                        hashes[k].update(row)
                        counts[k] += 1
        files[file] = dict(size=path.stat().st_size, rows=rows, sha256=paired.digest(path),
                           case_sha256=paired.digest(folding.DATA))
    return files, {k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in jobs if jobs[k][0] in files}
