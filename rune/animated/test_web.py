"""Check every recorded case in the standalone WebAssembly stream host."""

import json
import subprocess
import tempfile
import unittest
from base64 import b64decode
from pathlib import Path

from rune.animated import cases, replay
from rune.animated.build import compile_task
from rune.harness import ROOT

SCRIPT = """
import {readFileSync} from 'node:fs'
import {loadKernStream} from './docs/web/kern.mjs'
const programs = {}
for (const task of ['timing','gif']) {
  const bytes = readFileSync(process.argv[1] + '/' + task)
  programs[task] = await loadKernStream(bytes)
}
for (const [task, name, input] of JSON.parse(readFileSync(process.argv[1]+'/cases.json'))) {
  const result = programs[task].run(Buffer.from(input,'base64'), 65536)
  if (result.fault) throw Error(name)
  console.log(JSON.stringify([result.status,Buffer.from(result.output).toString('base64')]))
}
"""


class Playback(unittest.TestCase):
    def test_web(self):
        with tempfile.TemporaryDirectory() as folder:
            for task in ("timing", "gif"):
                compile_task(Path(folder) / task, "wasm32", gif=task == "gif")
            cases.write_cases(Path(folder) / "cases.json")
            result = subprocess.check_output(
                ["node", "--input-type=module", "-e", SCRIPT, folder],
                cwd=ROOT,
                timeout=60,
            )
            for case, row in zip(cases.cases(), result.splitlines(), strict=True):
                status, encoded = json.loads(row)
                replay.verify(*case, b64decode(encoded, validate=True), status)


if __name__ == "__main__":
    unittest.main()
