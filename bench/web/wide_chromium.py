"""Check the five-field f32 result with eager optimizing compilation in Chromium."""
import argparse
import shutil

from counter_memory import identity
import wide_build as b
import wide_repeat as repeat

FLAGS = "--no-liftoff --no-wasm-lazy-compilation --wasm-num-compilation-tasks=1"
TAGS = ("eager","confirm")


def sources():
    path = b.SRC/"wide_chromium.py"
    return {**repeat.sources(),str(path):identity(path.read_bytes()),"flags":identity(FLAGS.encode())}


def measure(engine,payload,script):
    from playwright.sync_api import sync_playwright
    executable = shutil.which("chromium")
    if engine!="chromium" or not executable:
        raise ValueError("Expected system Chromium")
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=executable,args=["--js-flags="+FLAGS])
        try:
            page = browser.new_page()
            page.add_script_tag(content=script.read_text())
            return dict(version=browser.version,**page.evaluate("p => measure(p)",payload))
        finally:
            browser.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int,required=True)
    cli.add_argument("--trial",choices=TAGS,required=True)
    args = cli.parse_args()
    files = b.build("compiled")
    folder = b.HERE/args.trial
    folder.mkdir()
    b.r.harness = b.driver
    b.r.ROWS = b.STUDIES["compiled"][3]
    b.r.PASSES = repeat.PASSES
    b.r.ENGINES = ("chromium",)
    b.r.measure = measure
    b.r.study(folder,args.cpu,repeat.KEYS,files,sources())


if __name__=="__main__":
    main()
