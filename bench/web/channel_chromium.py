"""Measure forced TurboFan code sizes in the same Chromium executable, outside timing."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from counter_memory import identity
from channel_probes import HERE, KEY

NAMES = ("Original","Slop","C overlap","C dot","C add","C dot moved","C add moved")
FLAGS = "--no-liftoff --no-wasm-lazy-compilation --wasm-num-compilation-tasks=1 --print-wasm-code"
FOLDER = HERE/"compiled"


def capture(name):
    from playwright.sync_api import sync_playwright
    exe = shutil.which("chromium")
    if not exe:
        raise ValueError("Need the system Chromium used in this study")
    raw = (FOLDER/(name+".wasm")).read_bytes()
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=exe,args=["--js-flags="+FLAGS])
        try:
            page = browser.new_page()
            # Chromium buffers the last partial block of output. Compile
            # named padding functions afterwards and discard that section.
            for module in (raw,(FOLDER/"padding.wasm").read_bytes()):
                page.evaluate("raw=>new WebAssembly.Module(Uint8Array.from(raw)) && true",list(module))
            print(browser.version)
        finally:
            browser.close()


def sizes():
    mods = json.loads((FOLDER/"builds.json").read_bytes())["modules"]
    pad = FOLDER/"padding.wat"
    pad.write_text("(module "+" ".join(f"(func $padding{i})" for i in range(40))+")")
    subprocess.run(["wat2wasm","--debug-names",pad,"-o",pad.with_suffix(".wasm")],check=True)
    info = {"flags":FLAGS,"script":identity(Path(__file__).read_bytes()),"modules":{}}
    for name in NAMES:
        mod = mods[name]
        index = mod["maps"][KEY]["index"]
        if identity((FOLDER/(name+".wasm")).read_bytes())["sha256"]!=mod["sha256"]:
            raise ValueError("Unexpected module")
        child = subprocess.run([sys.executable,__file__,"--capture",name],env=dict(os.environ,DEBUG="pw:browser"),
                               capture_output=True,check=True,text=True,timeout=60)
        if info.setdefault("version",child.stdout.strip())!=child.stdout.strip():
            raise ValueError("Chromium changed")
        # Retain only instruction sizes. Logs include local paths and addresses.
        text = "\n".join(s.split("[out] ",1)[1] for s in child.stderr.splitlines() if "[out] " in s)
        if "name: padding" not in text:
            raise ValueError("Incomplete Chromium output for "+name)
        text = text.split("name: padding",1)[0]
        pattern = (rf"index: {index}\nkind: wasm function\ncompiler: TurboFan\n"
                   r"Body [^\n]+\nInstructions \(size = (\d+)[,)]")
        size, = re.findall(pattern,text)
        info["modules"][name] = dict(sha256=mod["sha256"],index=index,bytes=int(size))
    (FOLDER/"chromium.json").write_text(json.dumps(info,indent=2)+"\n")


def check(info,modules,version):
    if (info["version"]!=version or info["flags"]!=FLAGS or tuple(info["modules"])!=NAMES or
            info["script"]!=identity(Path(__file__).read_bytes())):
        raise ValueError("Changed Chromium diagnostic")
    for name,result in info["modules"].items():
        ref = modules[name]
        if (result["sha256"]!=ref["sha256"] or result["index"]!=ref["maps"][KEY]["index"] or
                type(result["bytes"])!=int or result["bytes"]<=0):
            raise ValueError("Invalid Chromium code size")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--capture",choices=NAMES)
    args = cli.parse_args()
    if args.capture:
        capture(args.capture)
    else:
        sizes()
