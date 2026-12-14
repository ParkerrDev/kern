"""Check every recorded case in the standalone WebAssembly stream host."""

import json
import subprocess
import tempfile
import unittest
from base64 import b64decode
from pathlib import Path

from rune.animated import cases, replay
from rune.animated.build import compile_task
from rune.apng import build as png_build
from rune.apng import cases as png_cases
from rune.harness import ROOT
from rune.webp import build as webp_build
from rune.webp import cases as webp_cases

SCRIPT = """
import {readFileSync} from 'node:fs'
import {loadKernStream} from './docs/web/kern.mjs'
const programs = {}
const rows = JSON.parse(readFileSync(process.argv[1]+'/cases.json'))
for (const task of new Set(rows.map(row => row[0]))) {
  const bytes = readFileSync(process.argv[1] + '/' + task)
  programs[task] = await loadKernStream(bytes)
}
for (const [task, name, input] of rows) {
  const result = programs[task].run(Buffer.from(input,'base64'), 262144)
  if (result.fault) throw Error(name)
  console.log(JSON.stringify([result.status,Buffer.from(result.output).toString('base64')]))
}
"""


class Playback(unittest.TestCase):
    def test_web(self):
        self.check_programs(cases, ("timing", "gif"))

    def test_apng(self):
        self.check_programs(png_cases, png_cases.PROGRAMS)

    def test_webp(self):
        self.check_programs(webp_cases, webp_cases.PROGRAMS)

    def check_programs(self, corpus, names):
        with tempfile.TemporaryDirectory() as folder:
            for task in names:
                if task == "webp":
                    webp_build.compile_task(Path(folder) / task, "wasm32")
                elif task in png_cases.PROGRAMS:
                    png_build.compile_task(
                        Path(folder) / task,
                        "wasm32",
                        png_disposal=task == "png-disposal",
                    )
                else:
                    compile_task(Path(folder) / task, "wasm32", gif=task == "gif")
            corpus.write_cases(Path(folder) / "cases.json")
            result = subprocess.check_output(
                ["node", "--input-type=module", "-e", SCRIPT, folder],
                cwd=ROOT,
                timeout=60,
            )
            for case, row in zip(corpus.cases(), result.splitlines(), strict=True):
                status, encoded = json.loads(row)
                replay.verify(*case, b64decode(encoded, validate=True), status)


if __name__ == "__main__":
    unittest.main()
