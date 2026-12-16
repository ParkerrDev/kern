"""Run the published files in real engines without starting a server."""
import os
import shutil
import subprocess
import tempfile
from itertools import product
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

ROOT = Path("docs").resolve()
ORIGIN = "https://kern.test"
TYPES = {".mjs": "text/javascript", ".wasm": "application/wasm"}


def serve(route):
    url = urlsplit(route.request.url)
    path = (ROOT / url.path.lstrip("/")).resolve()
    if url.netloc != "kern.test" or not path.is_relative_to(ROOT) or not path.is_file():
        route.abort()
        return
    route.fulfill(path=path, content_type=TYPES.get(path.suffix))


def test_readers(page, output):
    assert page.evaluate("""async binary => {
      const {loadKernStream,createKernStreamWorker} = await import('./kern.mjs')
      const kernel = await loadKernStream(new Uint8Array(binary))
      const worker = await createKernStreamWorker(kernel.module)
      const options = {inputLimit: 65539, outputLimit: 8}
      function check(result,count) {
        if (result.fault || result.status || result.output.length !== 8 ||
            new DataView(result.output.buffer).getBigUint64(0,true) !== BigInt(count)) {
          throw Error('Incorrect stream count')
        }
      }
      async function failure(promise, type) {
        try { await promise } catch (error) {
          if (error instanceof type) return
          throw error
        }
        throw Error('Expected a failed read')
      }
      try {
        const bytes = new Uint8Array(65539).fill(10)
        const slice = bytes.subarray(1,4)
        const file = new File([bytes], 'lines')
        const [a,b,c] = await Promise.all([
          worker.runStream(file.stream(),options),
          worker.runStream(new Response(slice).body,options),
          kernel.runStream(file.stream(),options),
        ])
        check(a, bytes.length); check(b, 3); check(c, bytes.length)
        check(await worker.runStream(file,options), bytes.length)
        check(await worker.runStream(file,{...options,signal:new AbortController().signal}), bytes.length)
        await failure(worker.runStream(file,{inputLimit:3,outputLimit:8}),RangeError)
        await failure(worker.runTransferred(slice,8),TypeError)
        await failure(worker.runTransferred(bytes,-1),RangeError)
        check(await worker.run(slice,8),3)
        if (bytes.byteLength !== 65539) throw Error('Borrowed bytes detached')
        const limited = new ReadableStream({start(c) { c.enqueue(slice); c.enqueue(bytes) }})
        await failure(worker.runStream(limited,options),RangeError)
        if (limited.locked) throw Error('Oversize stream still locked')
        const fault = await worker.runStream(file.stream(),{outputLimit:7})
        if (!fault.fault || fault.status !== 2 || fault.output.length) return false
        const ac = new AbortController()
        let cancelled = false
        const blocked = new ReadableStream({
          pull() { ac.abort(new Error('interrupted')) },
          cancel() { cancelled = true },
        },{highWaterMark:0})
        await failure(worker.runStream(blocked,{...options,signal:ac.signal}),Error)
        if (!cancelled || blocked.locked) return false
        const sent = worker.runTransferred(bytes,8)
        if (bytes.byteLength !== 0) throw Error('Ownership did not transfer')
        check(await sent,65539)
        let release
        const waiting = new Promise(resolve => { release=resolve })
        const hung = new ReadableStream({pull() { release() }},{highWaterMark:0})
        const job = worker.runStream(hung,options)
        await waiting
        worker.close()
        await failure(job,Error)
        return !hung.locked
      } finally {
        worker.close()
      }
    }""", list(output.read_bytes()))


def test_chunks(page, output):
    programs = {}
    for name in ("normalize", "normalize-vector", "linecount", "utf8"):
        flags = [] if name == "normalize" else ["--simd"]
        subprocess.run(["./kern", "build", f"examples/{name.removesuffix('-vector')}.kn",
                        "--target", "wasm32", "--io", "--stream", "--chunks", *flags, "-o", output], check=True)
        programs[name] = list(output.read_bytes())
    assert page.evaluate("""async programs => {
      const {loadKernChunks,createKernChunkWorker} = await import('./chunks.mjs')
      const encode = s => new TextEncoder().encode(s)
      const file = new File(['line1\\r\\nline2\\r\\nlast\\r'], 'lines')
      for (const [name, binary] of Object.entries(programs)) {
        const task = await loadKernChunks(new Uint8Array(binary))
        const remote = await createKernChunkWorker(task.module)
        const check = async app => {
          const input = name === 'utf8' ? new Blob(['aØ水🌐']) : file
          const parts = []
          const result = await app.pipe(input,new WritableStream({
            write(b) { parts.push(b) }
          }),{chunkSize:1,outputLimit:16})
          if (result.status || result.steps !== input.size+1 || result.inputBytes !== input.size) return false
          const bytes = await new Blob(parts).arrayBuffer()
          if (name === 'linecount') return new DataView(bytes).getBigUint64(0,true) === 2n
          if (name.startsWith('normalize')) return new TextDecoder().decode(bytes) === 'line1\\nline2\\nlast\\r'
          const bad = await app.pipe(new Blob([Uint8Array.of(240,159)]), new WritableStream(),
                                     {chunkSize:1,outputLimit:32})
          return !bytes.byteLength && bad.status === 1 && !bad.fault && !bad.outputBytes
        }
        try {
          if (!(await Promise.all([check(task),check(remote),check(remote)])).every(Boolean)) return false
          if (!name.startsWith('normalize')) continue
          const dense = 'x'.repeat(65535)+'\\r\\n'+'\\r\\r\\n'.repeat(25)+'\\r'
          const chunks = []
          const stats = await remote.pipe(new Blob([dense]),new WritableStream({
            write(bytes) { chunks.push(bytes) }
          }),{outputLimit:65537})
          if (stats.status || stats.memoryBytes!==196608 ||
              await new Blob(chunks).text() !== dense.replaceAll('\\r\\n','\\n')) return false
          let sent=false, emitted=false
          const source = new ReadableStream({pull(c) {
            if (!sent) { sent=true; c.enqueue(encode('x')); return }
            if (!emitted) throw Error('Read requested before sink acknowledgement')
            c.close()
          }},{highWaterMark:0})
          const sink = new WritableStream({async write(b) {
            await Promise.resolve()
            emitted = b[0] === 120
          }})
          await remote.pipe(source,sink)
          if (!emitted || source.locked || sink.locked) return false
          const ac = new AbortController()
          const waiting = new ReadableStream({pull() { ac.abort(Error('cancel')) }},{highWaterMark:0})
          const failed = await remote.pipe(waiting,new WritableStream(),{signal:ac.signal})
            .then(()=>false,e=>e.message==='cancel')
          if (!failed || waiting.locked || !await check(remote)) return false
          const blocked = new ReadableStream({pull() { remote.close() }},{highWaterMark:0})
          if (!await remote.pipe(blocked,new WritableStream()).then(()=>false,()=>true)) return false
          if (blocked.locked) return false
        } finally {
          remote.close()
        }
      }
      return true
    }""", programs)


def test_columns(page):
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        binaries = [list(sdk.read(f"metal-web/columns-chunks{suffix}.wasm")) for suffix in ("","-vector")]
    assert page.evaluate(r"""async binaries => {
      const {loadMetalChunks,createMetalChunkWorker} = await import('./metal.mjs')
      const input = new File(['\t'.repeat(65536), 'a\t\r\n\n', '\t'.repeat(256), '\nb\t'], 'rows.tsv')
      for (const binary of binaries) {
        const task = await loadMetalChunks(new Uint8Array(binary))
        const worker = await createMetalChunkWorker(task.module)
        try {
          for (const app of [task,worker]) {
            const parts = []
            const result = await app.pipe(input, new WritableStream({
              write(bytes) { parts.push(bytes) }
            }), {chunkSize:65536,outputLimit:32})
            if (result.status || result.outputBytes!==32 || result.inputBytes!==input.size) return false
            const view = new DataView(await new Blob(parts).arrayBuffer())
            if (![65538n,1n,257n,2n].every((n,i) => view.getBigUint64(i*8,true)===n)) return false
          }
        } finally {
          worker.close()
        }
      }
      return true
    }""", binaries)


def test_library(page, output):
    subprocess.run(["./kern", "build", "docs/web/colors.kn", "--target", "wasm32",
                    "--export", "rgba", "--export", "luma", "--export", "mix", "-o", output], check=True)
    assert page.evaluate("""async bytes => {
      const {loadKernLibrary} = await import('./library.mjs')
      const response = new Response(new Uint8Array(bytes), {headers:{'Content-Type':'application/wasm'}})
      const colors = await loadKernLibrary(response)
      const rgba = colors.bind('rgba',4)
      const luma = colors.bind('luma',3)
      const mix = colors.bind('mix',3)
      if (colors.instance.exports.channel || colors.instance.exports.main) return false
      for (let i = 0; i < 256; i++) {
        if (luma(i,i,i) !== BigInt(i) || mix(0n,255,i) !== BigInt(i)) return false
        if (rgba(i,0,0,255) !== 0xff000000n + BigInt(i)) return false
      }
      try { mix(0,255,1n<<63n) } catch (e) { return e instanceof RangeError }
      return false
    }""", list(output.read_bytes()))


def test_byte_filters(page):
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        binaries = [list(sdk.read(f"metal-web/filters-batch-u8{suffix}.wasm")) for suffix in ("", "-simd")]
    assert page.evaluate("""async programs => {
      const {loadMetalLibrary,createMetalLibraryWorker} = await import('./metal.mjs')
      for (const program of programs) {
        const lib = await loadMetalLibrary(new Uint8Array(program))
        const worker = await createMetalLibraryWorker(lib.module)
        try {
          const rows = 65539
          const rgb = Uint8Array.from({length:rows*3},(_,i)=>(i*149+(i>>6))&255)
          const gray = Uint8Array.from({length:rows},(_,i)=>
            (77*rgb[3*i]+150*rgb[3*i+1]+29*rgb[3*i+2]+128)>>8)
          const same = xs => xs instanceof Uint8Array && xs.length===rows && xs.every((x,i)=>x===gray[i])
          if (!same(lib.bindMapU8('intensity',3).map(rgb))) return false
          if (await worker.bindU8('clip',1)(255)!==100) return false
          const result = await worker.bindMapU8('intensity',3).mapTransferred(rgb)
          if (rgb.byteLength || !same(result)) return false
        } finally { worker.close() }
      }
      return true
    }""", binaries)


def test_filters(page):
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        binaries = [list(sdk.read(f"metal-web/filters-batch{suffix}.wasm")) for suffix in ("", "-simd")]
    assert page.evaluate("""async programs => {
      const {loadMetalLibrary} = await import('./metal.mjs')
      for (const program of programs) {
        const lib = await loadMetalLibrary(new Uint8Array(program))
        const rows = 65539
        const rgb = new Int32Array(rows*3)
        for (let i=0;i<rgb.length;i++) rgb[i] = (i*139%1021)-511
        const luma = lib.bindMapI32('intensity',3).map(rgb)
        const byte = i=>Math.max(0,Math.min(255,rgb[i]))
        if (luma.length!==rows || !luma.every((x,i)=>x===(
          (77*byte(3*i)+150*byte(3*i+1)+29*byte(3*i+2)+128)>>8))) return false
        const pick = lib.bindMap('choose64',3).prepareMap(3)
        const min = -(1n<<63n)
        pick.input.set([min,4n,-1n,9n,7n,0n,1n,2n,1n])
        const [x,y,z] = pick.run()
        if (x!==min || y!==7n || z!==3n) return false
      }
      return true
    }""", binaries)


def test_float_library(page):
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        programs = [list(sdk.read(f"metal-web/vectors{name}.wasm")) for name in ("", "-batch", "-batch-simd")]
    assert page.evaluate("""async ([scalar,batch,simd]) => {
      const {loadKernLibrary,createKernLibraryWorker,supportsKernTaskBatches} = await import('./library.mjs')
      const bulk = supportsKernTaskBatches()
      const lib = await loadKernLibrary(bulk ? {scalar:new Uint8Array(batch), simd:new Uint8Array(simd)}
                                            : new Uint8Array(scalar))
      if (lib.bindF32('length32',2)(3,4) !== 5 || lib.bindF64('length64',2)(5,12) !== 13) return false
      const job = await createKernLibraryWorker(lib.module)
      try {
        if (await job.bindF32('length32',2)(3,4) !== 5) return false
        if (!Number.isNaN(await job.bindF64('length64',2)(NaN,1))) return false
        if (!bulk) return !WebAssembly.validate(new Uint8Array(batch))
        for (const [kind,Type] of [['F32',Float32Array],['F64',Float64Array]]) {
          const key = 'bindMap'+kind, name = 'length'+kind.slice(1)
          const rows = new Type(2*65537)
          for (let i=0;i<rows.length;i+=2) { rows[i]=3; rows[i+1]=4 }
          const output = lib[key](name,2).map(rows)
          if (!(output instanceof Type) || output.length !== 65537 || !output.every(v=>v===5)) return false
          const moved = await job[key](name,2).mapTransferred(rows)
          if (rows.byteLength || !(moved instanceof Type) || moved.length !== 65537 ||
              !moved.every(v=>v===5)) return false
        }
        return true
      } finally { job.close() }
    }""", programs)


def test_points(page):
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        programs = [list(sdk.read(f"metal-web/points{name}.wasm"))
                    for name in ("", "-batch", "-batch-simd", "-batch-preserve", "-batch-preserve-simd")]
    assert page.evaluate("""async ([scalar,batch,simd,saved,savedSIMD]) => {
      const {loadMetalLibrary,createMetalLibraryWorker,supportsMetalTaskBatches} = await import('./metal.mjs')
      const lib = await loadMetalLibrary(new Uint8Array(scalar))
      if (lib.bindF32('xyz32',3)(2,3,6)!==7 || lib.bindF64('xyzw64',4)(1,2,2,4)!==5) return false
      if (!supportsMetalTaskBatches()) return !WebAssembly.validate(new Uint8Array(batch))
      for (const bytes of [batch,simd,saved,savedSIMD]) {
        const points = await loadMetalLibrary(new Uint8Array(bytes))
        const job = await createMetalLibraryWorker(points.module)
        try {
          for (const [width,Type] of [[32,Float32Array],[64,Float64Array]]) {
            for (const row of [[2,3,6],[1,2,2,4]]) {
              const n = row.length, key = 'xyzw'.slice(0,n)+width, method = 'bindMapF'+width
              const binding = points[method](key,n)
              if (binding.preservesInput !== (bytes===saved || bytes===savedSIMD)) return false
              if (binding.preservesInput) {
                const block = binding.prepareMap(9)
                const values = Type.from({length:n*9},(_,i)=>row[i%n])
                block.input.set(values)
                for (let pass=0;pass<2;pass++) {
                  const result = block.run()
                  if (result.byteOffset!==values.byteLength || !result.every(v=>v===(n===3?7:5)) ||
                      !block.input.every((x,i)=>x===values[i])) return false
                }
              }
              const rows = Type.from({length:n*65539},(_,i)=>row[i%n])
              const out = await job[method](key,n).mapTransferred(rows)
              if (rows.byteLength || !(out instanceof Type) || out.length!==65539 ||
                  !out.every(v=>v===(n===3?7:5))) return false
            }
          }
        } finally { job.close() }
      }
      return true
    }""", programs)


def test_batches(page):
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        programs = [list(sdk.read(f"metal-web/{name}-batch.wasm")) for name in ("colors", "rolling")]
    assert page.evaluate("""async ([colors,rolling]) => {
      const {loadKernLibrary,supportsKernTaskBatches} = await import('./library.mjs')
      const lib = await loadKernLibrary(new Uint8Array(colors))
      const rgba = lib.bindMap('rgba',4).map(BigInt64Array.of(24n,128n,255n,255n))
      const gray = lib.bindMapI32('luma',3).map(Int32Array.of(255,0,0,0,0,255))
      if (rgba[0] !== 0xffff8018n || gray.join() !== '77,29') return false
      if (!supportsKernTaskBatches()) return !WebAssembly.validate(new Uint8Array(rolling))
      const app = await loadKernLibrary(new Uint8Array(rolling))
      const push = app.bindMapI32('push',1)
      const saved = push.map(Int32Array.of(5,7,-1,3))
      const block = push.prepareMap(16385)
      block.input.fill(1)
      if (block.run().at(-1) !== 64 || saved.join() !== '5,12,-1,15') return false
      block.input.fill(255)
      if (app.bindI32('push',1)(5) !== 68) return false
      const read = app.bindMapI32('recent',1)
      if (read.map(Int32Array.of(0,1,63,64)).join() !== '5,1,1,-1') return false
      const api = app.instance.exports
      api.reset()
      const source = new Int32Array(131077).fill(1)
      source[32767] = 2
      const totals = push.map(source)
      if (totals[32768] !== 65 || totals.at(-1) !== 64 || source[32768] !== 1) return false
      if (api.memory.buffer.byteLength !== 131072) return false
      const overlap = Int32Array.of(2,3,4)
      if (push.mapInto(overlap,overlap) !== overlap || overlap.join() !== '65,67,70') return false
      try { api['map.push'](-1); return false } catch (e) { if (!(e instanceof WebAssembly.RuntimeError)) throw e }
      try { api.reset() } catch (e) { return e instanceof WebAssembly.RuntimeError }
      return false
    }""", programs)
    assert page.evaluate("""async ([colors,rolling]) => {
      const {createKernLibraryWorker,supportsKernTaskBatches} = await import('./library.mjs')
      const palette = await createKernLibraryWorker(new Uint8Array(colors))
      try {
        const luma = palette.bindMapI32('luma',3)
        const rgb = Int32Array.of(255,0,0,0,0,255)
        try { await luma.mapTransferred(rgb.subarray(3)); return false }
        catch (error) { if (!(error instanceof TypeError) || rgb.length !== 6) return false }
        const result = luma.mapTransferred(rgb)
        if (rgb.byteLength || (await result).join() !== '77,29') return false
        const rgba = palette.bind('rgba',4)
        if (await rgba(24n,128,255,255) !== 0xffff8018n) return false
      } finally {
        palette.close()
      }
      if (!supportsKernTaskBatches()) return true
      const job = await createKernLibraryWorker(new Uint8Array(rolling))
      try {
        const push = job.bindMapI32('push',1)
        const read = job.bindI32('recent',1)
        const input = new Int32Array(131075).fill(1)
        input[32767] = 3
        const snapshot = push.map(input)
        input.fill(2)
        const before = read(0)
        const moved = push.mapTransferred(input)
        const after = read(0)
        const first = await snapshot
        if (input.byteLength || first[32768] !== 66 || first.at(-1) !== 64) return false
        if (await before !== 1 || (await moved).at(-1) !== 128 || await after !== 2) return false
        if ((await job.bindMapI32('reset',0).map(new Int32Array(),2)).join() !== '0,0') return false
        const stopped = new Error('done')
        const pending = read(0)
        job.close(stopped)
        try { await pending } catch (error) { return error === stopped }
        return false
      } finally {
        job.close()
      }
    }""", programs)


def test_rolling(page, output):
    subprocess.run(["./kern", "build", "docs/web/rolling.kn", "--target", "wasm32", "--io",
                    "--export", "push", "--export", "recent", "--export", "reset", "-o", output], check=True)
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        assert output.read_bytes() == sdk.read("metal-web/rolling.wasm")
        example = sdk.read("metal-web/metallang-rolling.html").decode()
        narrow = sdk.read("metal-web/rolling-i32.wasm")
    assert page.evaluate("""async bytes => {
      const {loadKernLibrary} = await import('./library.mjs')
      const a = await loadKernLibrary(new Uint8Array(bytes))
      const b = await loadKernLibrary(a.module)
      const push = a.bind('push',1)
      const recent = a.bind('recent',1)
      for (let i=1;i<=65;i++) push(i)
      return push(65536) === -1n && recent(63) === 2n && recent(0) === 65n &&
        b.bind('recent',1)(0) === 0n && a.bind('reset',0)() === 0n && recent(0) === 0n
    }""", list(output.read_bytes()))
    subprocess.run(["./kern", "build", "docs/web/rolling.kn", "--target", "wasm32", "--io",
                    "--export", "push:i32", "--export", "recent:i32", "--export", "reset:i32",
                    "-o", output], check=True)
    assert output.read_bytes() == narrow
    assert page.evaluate("""async bytes => {
      const {loadKernLibrary} = await import('./library.mjs')
      const lib = await loadKernLibrary(new Uint8Array(bytes))
      const push = lib.bindI32('push',1)
      if (push(8) !== 8 || push(-2147483648) !== -1 || push(2147483647) !== -1) return false
      try { push(4294967296); return false } catch (error) { if (!(error instanceof RangeError)) throw error }
      return push(11) === 19 && lib.bindI32('recent',1)(1) === 8 && lib.bindI32('reset',0)() === 0
    }""", list(narrow))
    demo = page.context.browser.new_page(offline=True)
    try:
        demo.set_viewport_size({"width": 360, "height": 720})
        demo.set_content(example)
        demo.wait_for_selector("input:enabled")
        assert demo.evaluate("""() => {
          const slider = document.querySelector('input')
          const total = document.querySelector('output')
          for (let i=1;i<=65;i++) {
            slider.value = i
            slider.dispatchEvent(new Event('input'))
          }
          const bars = document.querySelectorAll('rect')
          if (total.value !== '2144' || bars.length !== 64 ||
              bars[63].height.baseVal.value <= bars[0].height.baseVal.value) return false
          document.querySelector('button').click()
          return total.value === '0' && [...bars].every(b=>b.height.baseVal.value === 0) &&
                 document.documentElement.scrollWidth <= innerWidth
        }""")
    finally:
        demo.close()


def test_window_rows(page, output):
    for suffix,flags,split in product((":i32",""),([],["--simd"]),(False,True)):
        names = [flag for name in ("push","recent","reset") for flag in ("--export",name+suffix)]
        layout = ["--preserve-input"] if split else []
        subprocess.run(["./metallang","build","docs/web/rolling.kn","--target","wasm32","--io",
                        "--batch","--opt",*flags,*layout,*names,"-o",output],check=True)
        if not split:
            stem = "rolling-batch" + ("" if suffix else "-i64") + "-opt"
            name = stem + ("-simd" if flags else "") + ".wasm"
            with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
                assert sdk.read("metal-web/"+name) == output.read_bytes()
        assert page.evaluate("""async ([bytes,narrow,split]) => {
          const {loadMetalLibrary,supportsMetalTaskBatches} = await import('./metal.mjs')
          if (!supportsMetalTaskBatches()) return true
          const app = await loadMetalLibrary(new Uint8Array(bytes))
          const scalar = (await loadMetalLibrary(app.module)).instance.exports
          const method = (narrow ? app.bindMapI32 : app.bindMap)('push',1)
          if (method.preservesInput!==split) return false
          const cast = narrow ? Number : BigInt
          for (const n of [5,9,12,255,256,257,1023,1024,1025,1028,2049,2307,4095,4097,4099,8192,8195,131075,131077,131079,131081,131083,131085]) {
            const block = method.prepareMap(n)
            for (let i=0;i<n;i++) {
              const p = i%2048
              // One valid value must interrupt a long run of high and negative inputs.
              const x = n===5 ? i+1 : n===9 ? (i>=4 && i<8 ? -1 : i+1) :
                        n===2049 || n===2307 ? (i%4===0 && (i<24 || (i>=256 && i<272) || i>=2296) ? 65536 : i) :
                        n===4097 ? (i%21<11 ? 65536 : i) :
                        n===4099 ? (i%37<19 ? -1 : i) :
                        n===8195 ? (p===1539 ? 17 : p%2 ? 65536 : -1) :
                        n===131085 ? ((i%61)<3 ? i%65536 : 2**(16+i%15)) :
                        n===131083 ? (i%128===33 || i%128===39 ? i%65536 : 2**(16+i%15)) :
                        n===131081 ? ((Math.imul(i,2654435761)>>>26)===0 ? i%65536 : 2**(16+i%15)) :
                        n===131079 ? (i%509<2 ? i%65536 : 2**(16+i%15)) :
                        n===131077 ? (i%509===0 ? 123 : i%2 ? 65536 : -2147483648) :
                        p<4 ? -1 : p>1007 && p<1100 ? 65535 : i%4===1 ? 65536 : i%100
              block.input[i] = cast(x)
            }
            const before = block.input.slice()
            for (let pass=0;pass<2;pass++) {
              if (!split && pass) block.input.set(before)
              const result = block.run()
              for (let i=0;i<n;i++) {
                if ((split && block.input[i]!==before[i]) || result[i]!==scalar.push(before[i])) return false
              }
              for (let i=0;i<64;i++) {
                if (app.instance.exports.recent(cast(i))!==scalar.recent(cast(i))) return false
              }
            }
          }
          return true
        }""",[list(output.read_bytes()),bool(suffix),split])


def test_method_faults(page, output):
    source = output.with_suffix(".kn")
    source.write_text("""task {var total; words cells[4];
        proc add(x){total=total+x;return total;}
        proc at(i,x){total=x;cells[i]=x;return cells[i];}
        proc wide(x){total=x;return total;}
        proc ratio(x){total=1;return total/x;}
        proc readback(){return total;}
        proc reset(){total=0;return 0;}
        proc main(){return reset();}}""")
    methods = ["readback", "wide", "add:i32", "ratio", "reset:i32", "at:i32"]
    flags = [arg for method in methods for arg in ("--export", method)]
    subprocess.run(["./kern", "build", source, "--target", "wasm32", "--io",
                    *flags, "-o", output], check=True)
    assert page.evaluate("""async bytes => {
      const {loadKernLibrary} = await import('./library.mjs')
      const module = await WebAssembly.compile(new Uint8Array(bytes))
      function trap(f) {
        try { f() } catch (error) {
          if (error instanceof WebAssembly.RuntimeError) return
          throw error
        }
        throw Error('Expected a sealed method or a failing check')
      }
      const other = await loadKernLibrary(module)
      const keep = other.bindI32('add',1)
      for (const [value, fault] of [
        [0n,f=>f.at(4,1)], [0n,f=>f.at(-1,1)], [0n,f=>f.ratio(0n)],
        [2147483647n,f=>f.add(1)], [-2147483648n,f=>f.add(-1)],
        [(1n<<63n)-1n,f=>f.add(1)], [-(1n<<63n),f=>f.add(-1)],
      ]) {
        const lib = await loadKernLibrary(module)
        const f = lib.instance.exports
        const add = lib.bindI32('add',1)
        if (add(-2) !== -2 || f.readback() !== -2n || f.reset() !== 0) return false
        for (let i=0;i<4096;i++) if (add(1) !== i+1) return false
        if (f.wide(value) !== value || f.readback() !== value) return false
        trap(()=>fault(f))
        for (const retry of [f.readback,f.reset,()=>add(1),()=>f.ratio(1n),()=>f.at(0,0),()=>f.wide(0n)]) {
          trap(retry)
        }
        if (keep(1) !== 1 || keep(-1) !== 0) return false
      }
      return true
    }""", list(output.read_bytes()))


    if not page.evaluate("async () => (await import('./library.mjs')).supportsKernTaskBatches()"):
        return
    for options in ([], ["--opt"]):
        subprocess.run(["./kern", "build", source, "--target", "wasm32", "--io", "--batch",
                        *options, *flags, "-o", output], check=True)
        assert page.evaluate("""async bytes => {
          const {loadKernLibrary} = await import('./library.mjs')
          const module = await WebAssembly.compile(new Uint8Array(bytes))
          function traps(f) {
            try { f() } catch (error) { return error instanceof WebAssembly.RuntimeError }
            return false
          }
          const {createKernLibraryWorker} = await import('./library.mjs')
          const worker = await createKernLibraryWorker(module)
          try {
            const rows = new Int32Array(131075).fill(1)
            rows[rows.length-1] = 2147483647
            const call = worker.bindMapI32('add',1).mapTransferred(rows)
            const closed = worker.bind('readback',0)()
            const attempts = await Promise.allSettled([call,closed])
            if (rows.byteLength || !attempts.every(a=>a.status==='rejected' &&
                a.reason instanceof WebAssembly.RuntimeError)) return false
          } finally {
            worker.close()
          }
          for (const offset of [0,1,2,3,4,5,6]) {
            const lib = await loadKernLibrary(module)
            const api = lib.instance.exports
            if (api.wide(2n) !== 2n) return false
            const batch = lib.bindMapI32('add',1).prepareMap(7)
            batch.input.fill(1)
            batch.input[offset] = 2147483647
            if (!traps(batch.run) || !traps(api.readback)) return false
            for (let i=0;i<7;i++) {
              if (batch.input[i] !== (i<offset ? i+3 : i===offset ? 2147483647 : 1)) return false
            }
          }
          for (const name of ['add','at']) {
            const app = await loadKernLibrary(module)
            const api = app.instance.exports
            const add = app.bindMapI32('add',1)
            if (add.map(Int32Array.of(2,3,4,1,2,-2,-1)).join() !== '2,5,9,10,12,10,9') return false
            if (api.readback() !== 9n) return false
            const block = app.bindMapI32(name,name === 'add' ? 1 : 2).prepareMap(3)
            block.input.set(name === 'add' ? [1,2147483647,2] : [0,27,4,31,2,19])
            if (!traps(block.run) || block.input[0] !== (name === 'add' ? 10 : 27)) return false
            if (!traps(api.reset) || !traps(api.readback) || !traps(add.prepareMap(0).run)) return false
          }
          return true
        }""", list(output.read_bytes()))


def test_worker_arrays(page, output):
    subprocess.run(["./kern", "build", "bench/clamp.kn", "--target", "wasm32",
                    "--batch", "-o", output], check=True)
    assert page.evaluate("""async bytes => {
      const {createKernWorker} = await import('./kern.mjs')
      const job = await createKernWorker(new Uint8Array(bytes))
      const values = BigInt64Array.of(-1n,40n,101n)
      try {
        for (const attempt of [()=>job.mapTransferred(values.subarray(1)),
                               ()=>job.mapTransferred(values,2),
                               ()=>job.mapTransferred(new Int32Array(3))]) {
          try { await attempt(); return false } catch (e) { if (!(e instanceof TypeError)) throw e }
        }
        if ((await job.map(values)).join() !== '0,40,100' || values.join() !== '-1,40,101') return false
        const frame = new Uint8ClampedArray(4)
        try { await job.renderTransferred(frame,1,1); return false }
        catch (error) { if (!(error instanceof TypeError) || frame.byteLength !== 4) throw error }
        const result = job.mapTransferred(values)
        if (values.byteLength !== 0 || (await result).join() !== '0,40,100') return false
        if ((await job.mapTransferred(new BigInt64Array())).length) return false
        job.close()
        const kept = BigInt64Array.of(1n)
        try { await job.mapTransferred(kept) } catch { return kept[0] === 1n }
        return false
      } finally {
        job.close()
      }
    }""", list(output.read_bytes()))


def test_vector(page):
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        output = Path(tmp) / "median.wasm"
        test_library(page, output)
        test_rolling(page, output)
        test_window_rows(page, output)
        test_float_library(page)
        test_points(page)
        test_batches(page)
        test_worker_arrays(page, output)
        test_method_faults(page, output)
        test_chunks(page, output)
        test_filters(page)
        test_byte_filters(page)
        test_columns(page)
        subprocess.run(["./kern", "build", "bench/median.kn", "--target", "wasm32",
                        "--batch", "--simd", "-o", output], check=True)
        result = page.evaluate("""async bytes => {
          const {loadKern} = await import('./kern.mjs')
          const kernel = await loadKern(new Uint8Array(bytes))
          const input = BigInt64Array.of(8n,1n,7n,-1n,0n,3n,6n,7n,8n)
          return Array.from(kernel.map(input), Number)
        }""", list(output.read_bytes()))
        assert result == [7, 0, 7]
        for example in ("bench/web/count.kn", "examples/utf8.kn"):
            subprocess.run(["./kern", "build", example, "--target", "wasm32", "--io", "--stream",
                            "--simd", "-o", output], check=True)
            if example.endswith("count.kn"):
                test_readers(page, output)
            assert page.evaluate("""async ([binary, count]) => {
              const {createKernStreamWorker} = await import('./kern.mjs')
              const worker = await createKernStreamWorker(new Uint8Array(binary))
              try {
                const input = new Uint8Array(65539).fill(10)
                if (!count) input.set([240,144,128,128], 65535)
                const first = await worker.run(input, 16)
                if (first.fault || first.status) return false
                if (count) return new DataView(first.output.buffer).getBigUint64(0, true) === 65539n
                input[65538] = 0
                const broken = await worker.run(input, 16)
                return broken.status === 1 && !broken.fault && !broken.output.length
              } finally {
                worker.close()
              }
            }""", [list(output.read_bytes()), example.endswith("count.kn")])
        subprocess.run(["./kern", "build", "docs/web/ripples.kn", "--target", "wasm32",
                        "--batch", "--simd", "-o", output], check=True)
        assert output.read_bytes() == (ROOT / "web/ripples-simd.wasm").read_bytes()
        with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
            relaxed = sdk.read("metal-web/ripples-relaxed.wasm")
        subprocess.run(["./kern", "build", "docs/web/ripples.kn", "--target", "wasm32",
                        "--batch", "--relaxed-simd", "-o", output], check=True)
        assert output.read_bytes() == relaxed
        assert page.evaluate("""async bytes => {
          const {loadMetal, supportsMetalSIMD, supportsMetalRelaxedSIMD, createMetalWorker} = await import('./metal.mjs')
          const shader = await loadMetal({scalar: './ripples.wasm', simd: './ripples-simd.wasm'})
          const scalar = await loadMetal('./ripples.wasm')
          const sources = {scalar:'./ripples.wasm',simd:'./ripples-simd.wasm',relaxed:new Uint8Array(bytes)}
          const supported = WebAssembly.validate(sources.relaxed)
          if (supportsMetalRelaxedSIMD() !== supported) return false
          const worker = await createMetalWorker(sources)
          try {
            for (const [w,h] of [[4,7],[4,8],[957,43],[958,43],[959,43],[960,43],[1027,8],[1028,8],[1041,7],[2048,8],[2049,8],[16384,8],[16385,8],[32768,8],[32769,8],[48000,8]]) {
              const args = [w,h,384,123,513]
              const expected = scalar.render(...args)
              const actual = shader.render(...args)
              const other = await worker.render(...args)
              if (expected.length !== actual.length || expected.length !== other.length ||
                  !expected.every((v,i) => v === actual[i] && v === other[i])) return false
            }
          } finally { worker.close() }
          const batch = shader.prepareMap(7333)
          for (let i = 0; i < batch.input.length; i++) batch.input[i] = BigInt(i * 31 % 1024)
          const expected = batch.input.slice()
          const out = batch.run()
          return supportsMetalSIMD() && out.buffer === batch.input.buffer &&
            out.every((v,i) => v === shader.run(...expected.subarray(i*5, i*5+5)))
        }""", list(relaxed))


def check_gallery(page):
    canvas = page.locator("#screen")
    page.wait_for_function("document.querySelectorAll('.examples img').length === 6")
    page.wait_for_function("""[...document.querySelectorAll('.examples img')].every(img =>
      img.naturalWidth === 480 && img.naturalHeight === 200)""")
    assert canvas.evaluate("""c => {
      const pixels = c.getBoundingClientRect().width * devicePixelRatio
      return c.width === (pixels <= 480 ? 480 : pixels <= 960 ? 960 : 1920) &&
             c.height * 12 === c.width * 5
    }""")
    links = page.locator(".examples a")
    assert links.count() == 6
    for name in ("header", "eclipse", "contours", "prism", "halftone", "ripples"):
        page.locator(f'.examples a[href="#{name}"]').click()
        page.wait_for_selector(f'.examples a[href="#{name}"][aria-current]')
        source = {"header": "effects/header.metl", "ripples": "web/ripples-hd.metl"}.get(name, f"web/{name}.metl")
        page.wait_for_function("""s => document.querySelector('#source').textContent === s &&
          document.querySelector('output').textContent.includes('ms compute')""",
                               arg=(ROOT / source).read_text())
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("#play").is_hidden() == (name == "header")
        before = canvas.evaluate("c => c.toDataURL()")
        canvas.press("ArrowLeft")
        page.wait_for_function("data => document.querySelector('#screen').toDataURL() !== data", arg=before)
        page.locator('[data-code="js"]').click()
        snippet = page.locator("#source").text_content()
        assert "loadMetal" in snippet
        w, h = (1760, 436) if name == "header" else (1920, 800)
        assert f"canvas.width = {w}" in snippet and f"canvas.height = {h}" in snippet
        page.locator('[data-code="metal"]').click()
        assert page.locator("#source").text_content() == (ROOT / source).read_text()
    page.locator("#play").click()
    page.wait_for_selector("#play[data-playing]")
    page.locator("#play").click()
    assert page.locator("#play").get_attribute("aria-label") == "Play animation"


def test_offline_shader(browser):
    names = ("ripples-hd.wasm", "ripples-hd-simd.wasm")
    with ZipFile(ROOT / "downloads/metal-web.zip") as sdk:
        demo = sdk.read("metal-web/metal-web.html")
        binaries = {name:sdk.read("metal-web/" + name) for name in names}
    for name, raw in binaries.items():
        assert raw == (ROOT / "web" / name).read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder).resolve() / "metal-web.html"
        file.write_bytes(demo)
        for name in names:
            check_offline_shader(browser, file, binaries, name)


def check_offline_shader(browser, file, binaries, selected):
    # A dense phone keeps the full backing image for exact pixel comparison.
    page = browser.new_page(offline=True, reduced_motion="reduce", device_scale_factor=3,
                            viewport={"width": 390, "height": 800})
    try:
        if selected == "ripples-hd.wasm":
            page.add_init_script("WebAssembly.validate = () => false")
        page.add_init_script("""{
          const fetchBytes = window.fetch.bind(window)
          window.requests = []
          window.fetch = (source, ...args) => {
            window.requests.push(String(source))
            return fetchBytes(source, ...args)
          }
        }""")
        failed = []
        page.on("requestfailed", lambda request: failed.append(request.url))
        page.on("pageerror", lambda error: failed.append(str(error)))
        page.goto(file.as_uri())
        page.wait_for_function("document.querySelector('output').textContent.includes('ms compute')")
        assert page.evaluate("""name => {
          const links = [...document.querySelectorAll('a[download][href^="data:application/wasm"]')]
          const home = document.querySelector('a.brand')
          const sdk = document.querySelector('a[download][href$="/metal-web.zip"]')
          return home?.href === 'https://metal-lang.org/' &&
            sdk?.href === 'https://metal-lang.org/downloads/metal-web.zip' &&
            document.documentElement.scrollWidth <= innerWidth && links.length === 2 &&
            requests.every(url => url.startsWith('data:')) &&
            requests.filter(url => links.some(a => a.href === url)).length === 1 &&
            requests.includes(links.find(a => a.download === name).href)
        }""", selected)
        # Both theme declarations and styles must survive offline bundling.
        backgrounds = set()
        for scheme in ("light", "dark"):
            page.emulate_media(color_scheme=scheme)
            page.wait_for_function("s => matchMedia('(prefers-color-scheme: '+s+')').matches", arg=scheme)
            actual, declared = page.evaluate("""() => {
              const root = getComputedStyle(document.documentElement)
              const meta = [...document.querySelectorAll('meta[name="theme-color"]')]
              return [root.getPropertyValue('--bg').trim(), meta.filter(m => matchMedia(m.media).matches)
                .map(m => m.content)]
            }""")
            assert actual and declared == [actual]
            backgrounds.add(actual)
        assert len(backgrounds) == 2
        with page.expect_download() as saved:
            page.locator(f'a[download="{selected}"]').click()
        assert saved.value.suggested_filename == selected
        assert saved.value.path().read_bytes() == binaries[selected]
        with page.expect_download() as source:
            page.locator('a[download="ripples-hd.metl"]').click()
        assert source.value.suggested_filename == "ripples-hd.metl"
        assert source.value.path().read_bytes() == (ROOT / "web/ripples-hd.metl").read_bytes()
        assert not failed, failed
        # Reduced motion freezes the initial phase. Check every displayed pixel
        # against a fresh instance of the standalone scalar module.
        assert page.evaluate("""async raw => {
          const {instance} = await WebAssembly.instantiate(Uint8Array.from(raw))
          const {memory,render} = instance.exports
          const canvas = document.querySelector('canvas')
          const {width,height} = canvas
          const size = width * height * 4
          memory.grow(Math.ceil(size/65536) - memory.buffer.byteLength/65536)
          if (width !== 1920 || height !== 800) return false
          render(width,height,1240n,410n,0n)
          const expected = new Uint8Array(memory.buffer,0,size)
          const pixels = canvas.getContext('2d').getImageData(0,0,width,height).data
          return pixels.every((v,i) => v === expected[i])
        }""", list(binaries["ripples-hd.wasm"]))
        check_gallery(page)
        assert not failed, failed
    finally:
        page.close()


def test_frame_transfer(page):
    assert page.evaluate("""async () => {
      const {createMetalWorker, loadMetal} = await import('./metal.mjs')
      const scalar = await loadMetal('./ripples.wasm')
      const worker = await createMetalWorker({scalar:'./ripples.wasm',simd:'./ripples-simd.wasm'})
      const args = [1, 10, (1n<<63n)-1n]
      const size = 31*9*4
      const keep = new Uint8ClampedArray(size).fill(17)
      async function rejected(input, ...values) {
        const before = input.buffer.byteLength
        try { await worker.renderTransferred(input,...values) }
        catch {
          if (input.buffer.byteLength !== before) throw Error('Rejected transfer detached its input')
          return
        }
        throw Error('Accepted an invalid frame transfer')
      }
      function send(pixels, w, h, uniforms) {
        const buffer = pixels.buffer
        const response = worker.renderTransferred(pixels,w,h,...uniforms)
        if (buffer.byteLength !== 0) throw Error('Failed to transfer pixels')
        return response.then(actual => {
          const expected = scalar.render(w,h,...uniforms)
          if (!(actual instanceof Uint8ClampedArray) || actual.byteLength !== expected.byteLength ||
              !actual.every((v,i) => v === expected[i])) throw Error('Wrong transferred frame')
          return actual
        })
      }
      try {
        for (const input of [new Uint8Array(size), new Uint8ClampedArray(size-1),
              new Uint8ClampedArray(size+1), new Uint8ClampedArray(size+1).subarray(1),
              new Uint8ClampedArray(size+1).subarray(0,size)]) {
          await rejected(input,31,9,...args)
        }
        if (typeof SharedArrayBuffer !== 'undefined') {
          await rejected(new Uint8ClampedArray(new SharedArrayBuffer(size)),31,9,...args)
        }
        for (const values of [[0,9,...args], [31,9,1,2], [31,9,1.1,2,3], [31,9,1,2,1n<<63n],
                              [65536,65536,...args], [31,9,1,2,'3']]) {
          await rejected(keep,...values)
        }
        const small = new Uint8ClampedArray(size)
        const first = send(small,31,9,args)
        await rejected(small,31,9,...args)
        const second = send(new Uint8ClampedArray(960*400*4),960,400,[3,15,2])
        let pixels = await first
        await second
        for (let i = 0; i < 8; i++) pixels = await send(pixels,31,9,[10+i, 17, i])
        const image = new ImageData(pixels,31,9)
        const returned = await send(image.data,31,9,args)
        if (image.data.byteLength !== 0 || returned.buffer.byteLength !== size) return false
      } finally { worker.close() }
      await rejected(keep,31,9,...args)
      return keep.every(value=>value===17)
    }""")


def test_frame_delivery(page):
    assert page.evaluate("""async () => {
      const {loadKern,createKernWorker} = await import('./kern.mjs')
      const kernel = await loadKern({scalar:'./ripples.wasm',simd:'./ripples-simd.wasm'})
      const reference = await loadKern('./ripples.wasm')
      const worker = await createKernWorker(kernel.module)
      const canvas = document.createElement('canvas')
      const ctx = canvas.getContext('2d', {willReadFrequently:true})
      const frame = kernel.prepareRender(31,9)
      const image = new ImageData(frame.pixels, frame.width, frame.height)
      function check(width,height,args) {
        const expected = reference.render(width,height,...args)
        const rgba = ctx.getImageData(0,0,width,height).data
        if (rgba.length !== expected.length || !rgba.every((x,i)=>x===expected[i])) {
          throw Error('Wrong displayed frame at '+width+'x'+height)
        }
      }
      async function bitmap(width,height,args,request) {
        const value = await request
        try {
          if (value.width!==width || value.height!==height) throw Error('Wrong bitmap dimensions')
          canvas.width = width
          canvas.height = height
          ctx.drawImage(value,0,0)
          check(width,height,args)
        } finally { value.close() }
      }
      const a = [17,8,0], b = [31,90,1n<<42n]
      try {
        canvas.width = 31
        canvas.height = 9
        for (const args of [a,b]) {
          if (frame.run(...args)!==frame.pixels) throw Error('Reallocated pixels')
          ctx.putImageData(image,0,0)
          check(31,9,args)
        }
        const first = worker.renderBitmap(31,9,...a)
        const second = worker.renderBitmap(31,9,...b)
        await bitmap(31,9,b,second)
        await bitmap(31,9,a,first)
        await worker.render(960,400,...b)
        await bitmap(31,9,a,worker.renderBitmap(31,9,...a))
        for (const args of [[0,2,...a],[2,3],[31,9,1,2,1.5],[65536,65536,...a]]) {
          if (await worker.renderBitmap(...args).then(v=>{v.close();return true},()=>false)) {
            throw Error('Expected renderBitmap to reject invalid arguments')
          }
        }
        await bitmap(1041,8,a,worker.renderBitmap(1041,8,...a))
        const bytes = await worker.render(31,9,...b)
        const expected = reference.render(31,9,...b)
        if (!expected.every((x,i)=>bytes[i]===x)) return false
      } finally { worker.close() }
      return worker.renderBitmap(31,9,...a).then(()=>false,()=>true)
    }""")


def test_wordmark(browser):
    page = browser.new_page(viewport={"width": 1120, "height": 800}, reduced_motion="reduce")
    failed = []
    page.on("pageerror", lambda error: failed.append(str(error)))
    page.context.route("**/*", serve)
    page.add_init_script("""{
      const original = CanvasRenderingContext2D.prototype.putImageData
      CanvasRenderingContext2D.prototype.putImageData = function (image, ...args) {
        window.lastHeaderWidth = image.width
        return original.call(this, image, ...args)
      }
    }""")
    try:
        page.goto(ORIGIN + "/index.html")
        assert page.locator(".ingot img").is_visible()
        assert not page.locator(".ingot canvas").count()
        page.emulate_media(reduced_motion="no-preference")
        page.wait_for_function("""() =>
          parseFloat(document.querySelector('.press').style.getPropertyValue('--glint')) === 66.5""")
        assert not page.locator(".ingot canvas").count()
        assert not page.evaluate("""performance.getEntriesByType('resource').some(
          entry => entry.name.includes('/effects/header'))""")
        page.mouse.move(330, 200)
        page.wait_for_function("""() => {
          const x = document.querySelector('.press').style.getPropertyValue('--glint')
          return parseFloat(x) < 30
        }""")
        frame = "() => document.querySelector('.ingot canvas').toDataURL()"
        page.wait_for_selector(".ingot canvas")
        before = page.evaluate(frame)
        page.mouse.move(845, 200)
        page.wait_for_function("""() =>
          parseFloat(document.querySelector('.press').style.getPropertyValue('--glint')) > 75""")
        assert page.evaluate(frame) != before
        # Resize across sources while the old frame is visible, then resize back.
        for width in (390, 1120):
            page.set_viewport_size({"width": width, "height": 800})
            page.wait_for_function("""() => {
              const img = document.querySelector('.ingot img')
              const canvas = document.querySelector('.ingot canvas')
              return img.complete && img.naturalWidth && canvas?.height &&
                canvas.width === Math.round(img.getBoundingClientRect().width * devicePixelRatio) &&
                window.lastHeaderWidth === Math.max(880, Math.round(img.getBoundingClientRect().width * 1.5))
            }""")
        page.evaluate("scrollTo(0, 175)")
        page.wait_for_function("""() =>
          parseFloat(document.querySelector('.press').style.getPropertyValue('--glint')) < 60""")
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_selector(".ingot canvas", state="detached")
        assert page.locator(".ingot img").is_visible()
        # A touch screen can start the renderer by scrolling alone.
        page.emulate_media(reduced_motion="no-preference")
        page.reload()
        page.evaluate("scrollTo(0, 115)")
        page.wait_for_selector(".ingot canvas")
        assert not failed, failed
    finally:
        page.close()


def test_view(browser, width):
    errors = []
    page = browser.new_page(viewport={"width": width, "height": 980}, reduced_motion="reduce")
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.context.route("**/*", serve)
    page.goto(ORIGIN + "/web/index.html")
    page.wait_for_function("document.querySelector('output').textContent.includes('ms compute')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    canvas = page.locator("canvas")
    image = "() => document.querySelector('canvas').toDataURL()"
    original = page.evaluate(image)
    if os.getenv("KERN_WEB_CAPTURE"):
        page.screenshot(path=f"build/web-{browser.browser_type.name}-{width}.png", full_page=True)
    canvas.press("ArrowLeft")
    page.wait_for_function(f'data => ({image})() !== data', arg=original)
    second = page.evaluate(image)
    canvas.click(position={"x": 30, "y": 40})
    page.wait_for_function(f'data => ({image})() !== data', arg=second)
    third = page.evaluate(image)
    page.emulate_media(reduced_motion="no-preference")
    page.wait_for_function(f'data => ({image})() !== data', arg=third)
    page.emulate_media(reduced_motion="reduce")
    result = page.evaluate("""async () => {
      const { loadKern, createKernWorker } = await import('./kern.mjs')
      const kernel = await loadKern('./ripples.wasm')
      const rows = new BigInt64Array([1n,0n,4n,5n,6n, 0n,1n,4n,5n,6n])
      const values = kernel.map(rows)
      const rgba = kernel.render(960,400,4,5,6)
      const view = new DataView(rgba.buffer)
      const worker = await createKernWorker(kernel.module)
      const [word, batch, frame] = await Promise.all([
        worker.run(1,0,4,5,6), worker.map(rows), worker.render(2,2,4,5,6)
      ])
      const sent = rows.slice()
      const moved = await worker.mapTransferred(sent)
      const failed = await worker.run(1).then(() => false, () => true)
      const cloneError = await worker.run(() => {}).then(() => false, () => true)
      const recovered = await worker.run(0,1,4,5,6)
      worker.close()
      const closed = await worker.run(1,0,4,5,6).then(() => false, () => true)
      return sent.byteLength === 0 && moved.join() === values.join() && rows.length === 10 &&
             failed && cloneError && closed && recovered === values[1] && batch[0] === values[0] &&
             word === values[0] && frame.length === 16 && frame[4] === rgba[4] &&
             values[0] === BigInt(view.getUint32(4,true)) &&
             values[1] === BigInt(view.getUint32(3840,true)) &&
             kernel.run(1,0,4,5,6) === values[0]
    }""")
    check_gallery(page)
    test_vector(page)
    test_frame_delivery(page)
    test_frame_transfer(page)
    assert result and not errors, errors
    print(browser.browser_type.name, browser.version, width, "OK")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as engines:
        names = os.getenv("METALLANG_WEB_ENGINES") or os.getenv("SLOP_WEB_ENGINES") or os.getenv("KERN_WEB_ENGINES", "chromium")
        for name in names.split(","):
            executable = shutil.which("chromium") if name == "chromium" else None
            browser = getattr(engines, name).launch(executable_path=executable)
            try:
                test_wordmark(browser)
                test_offline_shader(browser)
                for width in (1280, 375):
                    test_view(browser, width)
            finally:
                browser.close()
