"""Optional toolchains for the source pilot, separate from the timing study."""
import platform
import shutil
import subprocess

TOKEN_PEERS = {
    "ASM x86-64": ("gcc", "s"),
    "Cobalt": ("co", "co"),
    "D": ("dmd", "d"),
    "Dart": ("dart", "dart"),
    "Elixir": ("elixir", "exs"),
    "Haskell": ("ghc", "hs"),
    "HolyC": ("hcc", "HC"),
    "Julia": ("julia", "jl"),
    "Mojo": ("mojo", "mojo"),
    "R": ("Rscript", "R"),
}


def available():
    tools = {}
    for name, (tool, _) in TOKEN_PEERS.items():
        path = shutil.which(tool)
        if name == "ASM x86-64" and platform.machine() != "x86_64":
            path = None
        if name == "Cobalt" and path:
            # RCS also distributes a command named co.
            probe = subprocess.run([path, "--version"], capture_output=True, timeout=10)
            if b"LLVM version" not in probe.stdout:
                path = None
        if path:
            tools[name] = path
        else:
            print(f"Unavailable: {name}")
    return tools


def command(name, tool, src, folder):
    """Return the executable invocation after any compilation succeeds."""
    if name in {"Dart", "Elixir", "Julia", "R"}:
        return [tool, src]
    dest = f"{folder}/program"
    flags = {
        "ASM x86-64": [src, "-o", dest],
        "Cobalt": ["aot", src, "-o", dest],
        "D": ["-O", f"-od={folder}", f"-of={dest}", src],
        "Haskell": ["-dynamic", "-outputdir", folder, "-o", dest, src],
        "HolyC": [src, "-o", dest],
        "Mojo": ["build", src, "-o", dest],
    }
    subprocess.run([tool, *flags[name]], check=True, timeout=120, stdout=subprocess.DEVNULL)
    return [dest]
