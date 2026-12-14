"""Compare steady rows in the Slop SDK with five matched source builds."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC, run
import fills
import palette
import radii
import six
import stack_frames as stack
from swizzle import ORDERS

HERE = OUT / "repeated"
PREVIOUS = Path("build/radii-reference.zip")
BASE = SRC / "history/radii/scene.json"
MODES = six.MODES
NAMES = six.NAMES[:-2] + ("Prior portable","Prior relaxed",*six.COPIES)
PEERS = six.HOSTED
SHAPES = {"scene":(960,400), "wide":(2400,160), "first":(374,1025), "tall":(160,2400), "strip":(8,48000)}
PASSES = {key:240 for key in SHAPES}
ROUNDS = 9


def generated(relaxed):
    # Cap only after the original full-frame bounds and empty checks.
    inputs = radii.generated()
    if relaxed:
        inputs = {ext:six.generated()["relaxed/frame."+ext] for ext in inputs}
    return {
        "c":six.adapt(inputs["c"], [
            ("    int cx = clamp(x0)", """    unsigned last = w*h;
    if (h > 1024) h = 1024;
    int cx = clamp(x0)"""),
            ("    return 0;\n}", """    unsigned at = w*h;
    unsigned source = at-w;
    while (at < last) {
        unsigned n = at-source < last-at ? at-source : last-at;
        __builtin_memcpy(dst+at,dst+source,n*sizeof(unsigned));
        at += n;
    }
    return 0;
}"""),
        ]),
        "zig":six.adapt(inputs["zig"], [
            ("w: usize, h: usize, x0:", "w: usize, height: usize, x0:"),
            ("""    if (@as(u64, w) * h > dst.len) return -1;
    if (w == 0 or h == 0) return 0;""","""    if (@as(u64, w) * height > dst.len) return -1;
    if (w == 0 or height == 0) return 0;
    const h = @min(height, 1024);"""),
            ("    return 0;\n}", """    var at = w*h;
    const last = w*height;
    const source = at-w;
    while (at < last) {
        const n = @min(at-source, last-at);
        @memcpy(dst[at..][0..n],dst[source..][0..n]);
        at += n;
    }
    return 0;
}"""),
        ]),
        "ts":six.adapt(inputs["ts"], [
            ("  const cx = clamp(x0)", """  const last = at+w*h*4
  if (h>1024) h=1024
  const cx = clamp(x0)"""),
            ("  return 0\n}", """  let cursor = at+w*h*4
  const source = cursor-w*4
  while (cursor<last) {
    const n = min<usize>(cursor-source,last-cursor)
    memory.copy(cursor,source,n)
    cursor += n
  }
  return 0
}"""),
        ]),
        "rs":six.adapt(inputs["rs"], [
            ('#[must_use]\npub extern "C" fn frame(','''fn capped(out: &mut [i32], width: usize, height: usize, terms: [i32; 3]) -> Option<()> {
    let stop = height.min(1024);
    let mut cursor = width.checked_mul(stop)?;
    render(out.get_mut(..cursor)?, width, stop, terms)?;
    let source = cursor.checked_sub(width)?;
    // The frame admits at most 384,000 rows. The ready span doubles.
    for _ in 0..20 {
        if cursor == out.len() {
            return Some(());
        }
        let (head, tail) = out.split_at_mut_checked(cursor)?;
        let ready = head.get(source..)?;
        let n = ready.len().min(tail.len());
        tail.get_mut(..n)?.copy_from_slice(ready.get(..n)?);
        cursor = cursor.checked_add(n)?;
    }
    None
}

#[must_use]
pub extern "C" fn frame('''),
            ("if render(out, width, height,", "if capped(out, width, height,"),
        ]),
    }


def sources():
    files = {f"generated/repeated/{mode}/frame.{ext}":sha256(text.encode()).hexdigest()
             for mode in MODES for ext,text in generated(mode == "relaxed").items()}
    return {**radii.sources(), **files, str(SRC / "repeated.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def hoisted(text):
    # The older hand-edited AS loop updates its parameter locals. Keep
    # the original end and copy addresses in new locals before it starts.
    start = "    local.get 1\n    i64.extend_i32_u"
    text = fills.replace(text,start,"""    (local $last i32) (local $cursor i32) (local $source i32) (local $n i32)
"""+start)
    head = "    i32.const 0\n      return\n    end"
    text = fills.replace(text, head, head+"""
    local.get 0 local.get 1 local.get 2 i32.mul i32.const 2 i32.shl i32.add local.set $last
    local.get 2 i32.const 1024 i32.gt_u if i32.const 1024 local.set 2 end
    local.get 0 local.get 1 local.get 2 i32.mul i32.const 2 i32.shl i32.add local.tee $cursor
    local.get 1 i32.const 2 i32.shl i32.sub local.set $source""")
    tail = "    i32.const 0)\n  (memory"
    return fills.replace(text,tail,"""    local.get $cursor local.get $last i32.lt_u if
      loop
        local.get $cursor local.get $source
        local.get $cursor local.get $source i32.sub local.tee $n
        local.get $last local.get $cursor i32.sub local.tee 0
        local.get $n local.get 0 i32.lt_u select local.tee $n memory.copy
        local.get $cursor local.get $n i32.add local.tee $cursor local.get $last i32.ne br_if 0
      end
    end
"""+tail)


def modules():
    previous = json.loads(BASE.read_text())["sha256"]
    stack.HERE.mkdir(parents=True, exist_ok=True)
    with ZipFile(palette.REFERENCE) as sdk:
        stack.path("Stack").write_bytes(sdk.read("slop-web/ripples-relaxed.wasm"))
    stack.controls()
    files, hashes, entries = {}, {}, {}
    for mode in MODES:
        folder = HERE / mode
        folder.mkdir(exist_ok=True, parents=True)
        for ext, source in generated(mode == "relaxed").items():
            (folder / ("frame."+ext)).write_text(source)
        entries["Rust "+mode] = six.build(folder,mode == "relaxed")
        control = folder / "base.wasm"
        wat = folder / "lookup.wat"
        source = stack.path("AS portable" if mode == "portable" else "AS shift")
        wat.write_text(palette.peer(run("wasm2wat",source),False))
        run("wat2wasm",wat,"-o",control)
        original = "relaxed" if mode == "relaxed" else "distance"
        if mode == "portable":
            wat = folder / "base.wat"
            wat.write_text(radii.hoisted(run("wasm2wat",control)))
            run("wat2wasm",wat,"-o",control)
        if sha256(control.read_bytes()).hexdigest() != previous["Hoisted "+original]:
            raise ValueError(f"Review the {mode} AssemblyScript control")
        wat = folder / "Hoisted.wat"
        wat.write_text(hoisted(run("wasm2wat",control)))
        run("wat2wasm",wat,"-o",folder / "Hoisted.wasm")
        with ZipFile(PREVIOUS) as sdk:
            tag = "simd" if mode == "portable" else "relaxed"
            prior = sdk.read(f"slop-web/ripples-{tag}.wasm")
            if sha256(prior).hexdigest() != previous["Slop "+original]:
                raise ValueError(f"Review the {mode} SDK control")
            (folder / "Prior.wasm").write_bytes(prior)
    for name in NAMES[:-2]:
        language, mode = name.split()
        path = HERE / (name+".wasm")
        path.write_bytes((HERE / mode / (language+".wasm")).read_bytes())
        label = language+" "+("distance" if mode == "portable" else "relaxed")
        raw = radii.inspect(path,label)
        wat = path.with_suffix(".wat").read_text()
        if ("memory.copy" in wat) != (language != "Prior"):
            raise ValueError(f"Review bulk copy for {name}")
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
    for copy, source in six.COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    driver = fills.replace((SRC / "pixels.js").read_text(),
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}")
    first = "[0,7,0n,0n,0n]"
    driver = fills.replace(driver,first,"""[15,1023,7n,1012n,55n], [16,1024,9n,1018n,53n],
    [17,1025,4n,1023n,128n], [64,6000,3n,5n,101n], [4,8193,-1n,1048n,0n],
    [31,4097,1n<<40n,-1n<<48n,1n<<55n], """+first)
    guard = "  let seed = 0x431bb1"
    driver = fills.replace(driver,guard,"""  for (const [name,{run,output,peer}] of runners) {
    output.fill(0xdeadbeef)
    for (const [w,h] of [[1024,16384],[65536,65536]]) {
      if (peer) {
        if (run(w,h,0n,0n,0n) !== -1) throw Error(name+' failed to reject frame')
      } else {
        let trapped = false
        try { run(w,h,0n,0n,0n) } catch (e) {
          if (!(e instanceof WebAssembly.RuntimeError)) throw e
          trapped = true
        }
        if (!trapped) throw Error(name+' failed to trap')
      }
      if (!output.every(v=>v===0xdeadbeef)) throw Error(name+' wrote after rejection')
    }
  }
"""+guard)
    (HERE / "driver.js").write_text(driver)
    return files, hashes, entries


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    files, hashes, entries = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        versions = six.versions()
        for shape in SHAPES:
            fills.study(args.cpu, args.output, shape, files, hashes, names=NAMES, peers=PEERS,
                        entries=entries, directory=HERE, shapes=SHAPES, passes=PASSES,
                        rounds=ROUNDS, orders=ORDERS, fingerprints=sources, tools=versions)
