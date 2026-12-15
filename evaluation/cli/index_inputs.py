"""Replay the wide study and reserve six searches on other files and inventory records."""
from hashlib import sha256
import subprocess
from tarfile import open as open_archive

from evaluation.cli import folding, multi_inputs, paired, wide_inputs

REVISION = "57997978ab5938f69e4ca53bbcc24f6911a6e77a"
DIRECTORIES = ("tools", "synthesis", "forms")
CITIES = ("ŁÓDŹ", "BERLIN", "ΑΘΉΝΑ", "東京", "İZMİR", "ZÜRICH", "KYIV", "QUÉBEC")
RESERVED = {
    "actions": ("packages", tuple("""
        append assign attach bind break build cancel check choose clean clear close collect combine
        compare compute confirm convert copy count create decode delete derive dispatch draw edit emit
        encode erase evaluate exit expand export fetch filter find flush format generate import include
        insert inspect install invoke join label limit list load locate make match merge normalize
        open parse print process read remove render return
    """.split())),
    "geometry": ("packages", tuple("""
        alignment arc arrow baseline border bottom brush canvas center circle clip color column
        control coordinate corner curve depth diagram direction distance edge ellipse field fill
        font frame gradient grid height horizontal icon image label layer left length line margin
        mesh model move offset origin outline padding panel path pixel point polygon position
        radius rectangle region right rotate scale segment shape size solid spacing square start
        stroke style surface tangent text top translation triangle vector vertex vertical width
    """.split())),
    "options": ("packages", tuple("--" + word for word in """
        check clean count data debug default diff directory enable error export file filter flags
        force format full help host index input install io json label lib limit list local log map
        mode model name no-solver opt order out output path profile quiet raw read release report
        root rounds seed size sort source target test time timeout trace type update verbose version
        wasm width workers write
    """.split())),
    "python": ("packages", tuple("""
        argparse.ArgumentParser collections.Counter concurrent.futures contextlib.contextmanager
        csv.DictReader csv.DictWriter csv.reader csv.writer dataclasses.dataclass dataclasses.replace
        datetime.datetime enumerate( functools.partial hashlib.sha256 io.BytesIO io.StringIO
        itertools.chain itertools.islice itertools.product json.dump json.dumps json.load json.loads
        logging.debug math.ceil math.floor math.isclose math.sqrt os.chmod os.environ os.getcwd
        os.listdir os.makedirs os.path os.replace os.remove os.stat os.walk pathlib.Path platform.machine
        random.Random random.choice re.compile re.findall re.match re.search re.sub shutil.copy
        shutil.rmtree shutil.which sorted( statistics.mean statistics.median statistics.stdev struct.pack
        struct.unpack subprocess.DEVNULL subprocess.PIPE subprocess.check_output subprocess.run
        sys.argv sys.exit sys.path sys.stderr sys.stdout tempfile.TemporaryDirectory time.monotonic
        time.perf_counter time.time typing.Callable typing.Optional unittest.TestCase
    """.split())),
    "inventory": ("stock", tuple(f"sku={173 * i + 13:06d} " for i in range(256))),
    "depots": ("stock", tuple(f"{city}/{zone:03d} " for city in CITIES for zone in range(12))),
}
JOBS = {**wide_inputs.JOBS, **RESERVED}


def package_lines():
    with subprocess.Popen(["git", "archive", REVISION, *DIRECTORIES], stdout=subprocess.PIPE) as child:
        with open_archive(fileobj=child.stdout, mode="r|") as files:
            for entry in files:
                if entry.isfile() and entry.name.endswith((".py", ".md", ".kn", ".s")):
                    with files.extractfile(entry) as src:
                        for line in src:
                            yield line if line.endswith(b"\n") else line + b"\n"
        while child.stdout.read(65536):
            pass
        if child.wait():
            raise ValueError("could not read the pinned package archive")


def inventory():
    for row in range(10000):
        city = CITIES[row % len(CITIES)]
        place = city.lower() if row % 3 else city
        text = (f"depot={place}/{row * 47 % 311:03d} sku={row * 227 % 50021:06d} "
                f"stock={row * 17 % 101} price={row * 37 % 9900} batch={row:05d}\n")
        yield text.encode()


def commands():
    return multi_inputs.commands(JOBS)


def inputs(root):
    files, fixture = wide_inputs.inputs(root)
    mapping = folding.reference()
    for name, rows in (("packages", package_lines()), ("stock", inventory())):
        words = {k: tuple(word.translate(mapping) for word in patterns)
                 for k, (file, patterns) in RESERVED.items() if file == name}
        hashes = {k: sha256() for k in words}
        counts = dict.fromkeys(words, 0)
        path = root / name
        with path.open("wb") as out:
            for n, row in enumerate(rows, 1):
                out.write(row)
                text = row.decode("utf-8", "surrogateescape").translate(mapping)
                for k, keys in words.items():
                    if any(key in text for key in keys):
                        hashes[k].update(row)
                        counts[k] += 1
        files[name] = dict(size=path.stat().st_size, rows=n, sha256=paired.digest(path),
                           case_sha256=paired.digest(folding.DATA))
        fixture.update({k: dict(count=counts[k], sha256=hashes[k].hexdigest()) for k in words})
    return files, fixture
