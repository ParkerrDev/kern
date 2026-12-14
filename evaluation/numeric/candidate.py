"""Development runner for the checked Kern task and shipped sensor example."""

from pathlib import Path
import platform
import shutil
import subprocess

from . import HERE, ROOT, digest

FLOAT_SCENARIOS = ("nan", "infinity", "subnormal", "signed_zero", "rounding",
                   "large_small_cancellation")


def unsupported(case):
    if "scenario" in case["parameters"] and case["name"] not in (
            "rare_extreme_input", "clock_rollback", *FLOAT_SCENARIOS):
        return "No Kern program for this numerical scenario."
    return None


def command(args, request=b"", timeout=60):
    return subprocess.run(args, input=request, capture_output=True, timeout=timeout)


def checked(args, request=b"", timeout=60):
    run = command(args, request, timeout)
    if run.returncode or run.stderr:
        raise ValueError(f"exit {run.returncode}, stderr {run.stderr[:512]!r}, stdout {run.stdout[:160]!r}")
    return run.stdout


def alarm_counts(request, response):
    counts = {label: dict(rejected=0, total=0) for label in ("normal", "rare", "injected")}
    for line, value in zip(request.splitlines(), response.splitlines(), strict=True):
        label = line.split()[0].decode()
        counts[label]["rejected"] += int(value != b"0")
        counts[label]["total"] += 1
    rare, injected = counts["rare"], counts["injected"]
    return dict(classes=counts, valid_rare_flagged=rare["rejected"],
                injected_accepted=injected["total"] - injected["rejected"])


class Run:
    def __init__(self, compiler, target, emulate, work, opt=False):
        if not compiler.is_file():
            raise ValueError("missing Kern compiler")
        self.opt = opt
        self.compiler = compiler.resolve()
        self.target = target
        self.work = work
        self.emulator = []
        if emulate:
            if target != "aarch64":
                raise ValueError("only AArch64 emulation is supported")
            binary = shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")
            if binary is None:
                raise ValueError("missing QEMU AArch64")
            self.emulator = [binary]
        elif target != platform.machine() or platform.system() != "Linux":
            raise ValueError("choose a matching Linux host or explicitly select --emulate")
        self.sources = {}
        self.identity = dict(compiler_sha256=digest(self.compiler.read_bytes()),
                             target=target, host=platform.machine(),
                             execution="QEMU supplemental" if emulate else "local")
        if emulate:
            self.identity["emulator_sha256"] = digest(Path(binary).read_bytes())

    def build(self, source, flags):
        if self.opt and "--io" in flags:
            flags = [*flags, "--opt"]
        if source not in self.sources:
            output = self.work / source.stem
            image = source.read_bytes()
            args = [self.compiler, "build", source, "--target", self.target, *flags, "-o", output]
            checked(args)
            if image != source.read_bytes():
                raise ValueError("candidate source changed during build")
            artifact = output.read_bytes()
            machine = int.from_bytes(artifact[18:20], "little")
            if artifact[:6] != b"\x7fELF\x02\x01" or machine != {"x86_64": 62, "aarch64": 183}[self.target]:
                raise ValueError("wrong target ELF")
            self.sources[source] = ([*self.emulator, output],
                                    dict(source=str(source.relative_to(ROOT)), source_sha256=digest(image),
                                         executable_sha256=digest(artifact), flags=flags))
        return self.sources[source]

    def observe(self, case, fixture):
        if unsupported(case):
            raise ValueError("unsupported fixture must remain blocked")
        if case["name"] in FLOAT_SCENARIOS:
            executable, metadata = self.build(HERE / "floating.kn", ["--io", "--no-solver"])
            return checked(executable, fixture.request), dict(
                metadata, arithmetic="native binary32 and binary64", rounding="nearest, ties to even",
                subnormals="gradual", nan="positive canonical quiet", contraction=False)
        if case["name"] == "rare_extreme_input":
            providers = {"sibling": self.compiler.parent / ".venv/bin/z3", "system": Path("/usr/bin/z3")}
            available = {name: digest(path.read_bytes()) for name, path in providers.items() if path.is_file()}
            executable, metadata = self.build(ROOT / "examples/anomaly.kn", [])
            results = bytearray()
            for i, line in enumerate(fixture.request.splitlines(), 1):
                # Labels never enter the program. Each run receives four i64 values.
                try:
                    reply = checked([*executable, *line.decode().split()[1:]], timeout=5)
                    if reply not in (b"-1\n", b"0\n", b"1\n"):
                        raise ValueError(f"invalid sensor reply {reply[:128]!r}")
                    results.extend(reply)
                except (ValueError, subprocess.TimeoutExpired) as exc:
                    raise ValueError(f"sensor row {i}: {exc}") from exc
            return bytes(results), dict(metadata, solver="external Z3 trusted by Kern, execution untraced",
                                        available_solver_sha256=available)
        executable, metadata = self.build(HERE / "numeric.kn", ["--io", "--no-solver"])
        result = checked(executable, fixture.request)
        observed = dict(metadata)
        if case["name"] == "unsigned/64":
            observed.update(arithmetic="checked native u64 with explicit overflow guards",
                            shift="checked u64 shl and logical shr with explicit domain guards",
                            cast="value-preserving u64 to i64", native_cast="u64 to i64")
        elif "width" in case["parameters"]:
            observed["arithmetic"] = "checked signed i64 with explicit domain guards"
            observed["shift"] = "checked i64 shl and shr with explicit domain guards"
            observed["cast"] = "signed i64 comparisons and explicit conversion bounds"
            observed["native_cast"] = "BLOCKED"
            if case["name"] == "signed/64":
                observed.update(cast="value-preserving i64 to u64", native_cast="i64 to u64")
        if "direct_probes" in fixture.extra:
            traces = []
            for index, probe in enumerate(fixture.extra["direct_probes"], 1):
                run = command(executable, probe["stdin"].encode(), timeout=5)
                if (run.returncode, run.stdout, run.stderr) != (
                        probe["exit"], probe["stdout"].encode(), probe["stderr"].encode()):
                    raise ValueError(f"i64 probe {index} diverged, exit {run.returncode}, "
                                     f"stdout {run.stdout[:160]!r}, stderr {run.stderr[:160]!r}")
                traces.append(dict(exit=run.returncode, stdout=run.stdout.decode(), stderr=run.stderr.decode()))
            observed["direct_probes"] = traces
        return result, observed
