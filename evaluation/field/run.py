"""Run from the repository root. Keep host observations and binaries local."""
import argparse
import datetime
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import time

from evaluation.observe import Capture
from .cases import BATCH, CASES, TASKS, LANGS, fixtures

HERE = Path("evaluation/field")
TIMER = Path("evaluation/observe/meter.c")
PHASES = {"Build": 6, "Startup": 24, "Single": 24, "Batch": 24}
FLAGS = {
    "Metal": "./kern build {src} --io --opt -o {exe}",
    "C": "gcc -O3 {src} -o {exe}",
    "Go": "go build -o {exe} {src}",
    "Kova": "kova build --release --out-dir={dest} {src}",
    "Pomarlang": "pomar build {src} --release --cc=clang -o {exe}",
    "Zed": "zedc build --dot-assign --strip --no-dwarf --opt speed -o {exe} {src}",
}
ENV = {"GOMAXPROCS":"1", "GOFLAGS":"-p=1", "RAYON_NUM_THREADS":"1"}
COLUMNS = ["task","phase","block","language","wall_ns","cpu_us","rss_kib",
           "minor_faults","major_faults","involuntary_switches","reply"]


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def digest(path):
    return sha(path.read_bytes())


def source(task, lang):
    return HERE / "programs" / task / ("main." + LANGS[lang])


def schedule(session, phase):
    rng = random.Random(f"field-v1/{session}/{phase}")
    tasks = list(TASKS)
    rng.shuffle(tasks)
    for task in tasks:
        order = list(LANGS)
        rng.shuffle(order)
        yield task, -1, order
        for cycle in range(PHASES[phase]//6):
            labels = list(LANGS)
            rng.shuffle(labels)
            for i, start in enumerate(rng.sample(range(6), 6)):
                yield task, cycle*6+i, [labels[(start+j)%6] for j in (0,1,5,2,4,3)]


def example(task, phase, block, session):
    rows = fixtures(task)
    if phase == "Startup":
        return [], 0
    if phase == "Single":
        # Cover all 40 inputs over the two sessions before repeating any.
        perm = random.Random(task).sample(rows, CASES)
        s, y = perm[(block+(session-1)*PHASES[phase]) % CASES]
        return [s], y
    rng = random.Random(f"{task}/{session}/{phase}/{block}")
    data = rng.sample(rows*7, BATCH) if phase == "Batch" else rows
    return [s for s,_ in data], sum(y for _,y in data)


def measure(meter, args):
    trial = subprocess.run([meter, *args], capture_output=True, timeout=60, check=True)
    _, sep, tail = trial.stderr.rpartition(b"\nKERN_TIME ")
    if not sep:
        raise RuntimeError(trial.stderr[-500:])
    start, stop, _, user, system, peak, minor, major, switches, code = map(int,tail.split())
    if code or stop<=start:
        raise RuntimeError((args[:3], code, trial.stderr[:500]))
    return [stop-start, user+system, peak, minor, major, switches], trial.stdout


def validate(exe, args, expected):
    r = subprocess.run([exe,*args], capture_output=True, timeout=15, check=True)
    if r.stdout != f"{expected}\n".encode():
        raise ValueError((exe, args[:1], expected, r.stdout[:60]))


def compile_one(root, meter, task, lang, block):
    # Distinct source paths and empty output directories. Installed caches stay warm.
    folder = root / task / lang / str(block)
    folder.mkdir(parents=True)
    src = folder / source(task,lang).name
    shutil.copyfile(source(task,lang), src)
    dest = folder / "bin"
    dest.mkdir()
    exe = dest / "main"
    cmd = [word.format(src=src, dest=dest, exe=exe) for word in FLAGS[lang].split()]
    cmd[0] = shutil.which(cmd[0])
    values, _ = measure(meter, cmd)
    args, expected = example(task, "Build", block, 0)
    validate(exe,args,expected)
    info = [digest(exe),exe.stat().st_size]
    if block == PHASES["Build"]-1:
        for s,y in fixtures(task):
            validate(exe,[s],y)
        shutil.copy2(exe,root/task/lang/"program")
    shutil.rmtree(folder)
    return values, info


def execute(root, session, cpu, observer):
    os.sched_setaffinity(0,{cpu})
    meter = root/"meter"
    subprocess.run(["gcc","-O2",TIMER,"-o",meter], check=True)
    records = []
    with (root/"partial.jsonl").open("x") as log:
        for phase in PHASES:
            for task, block, order in schedule(session, phase):
                args, expected = example(task, phase, block, session)
                for lang in order:
                    with observer.trial(phase,task+"/"+lang,block):
                        if phase == "Build":
                            values, reply = compile_one(root,meter,task,lang,block)
                        else:
                            exe = root/task/lang/"program"
                            values, raw = measure(meter,[exe,*args])
                            if raw != f"{expected}\n".encode():
                                raise ValueError((task,lang,phase,block,raw[:60],expected))
                            reply = expected
                    row = [task, phase, block, lang, *values, reply]
                    records.append(row)
                    log.write(json.dumps(row)+"\n")
                log.flush()
                if block+1==PHASES[phase]:
                    print(session,phase,task,len(records),time.strftime("%T"),flush=True)
    return records


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--session",type=int,choices=(1,2),required=True)
    cli.add_argument("--cpu",type=int,required=True)
    opt=cli.parse_args()
    os.environ.update(ENV)
    folder=opt.work.resolve()
    folder.mkdir(parents=True,exist_ok=False)
    versions={"Metal":digest(Path("kern"))}
    for lang in list(LANGS)[1:]:
        cmd=FLAGS[lang].split()[0]
        versions[lang]=subprocess.check_output([cmd, "version" if lang=="Go" else "--version"],
                                               text=True).splitlines()[0]
    info=dict(session=opt.session, date=str(datetime.date.today()), cpu=opt.cpu, nice=os.nice(0),
              system=platform.platform(),flags=FLAGS, env=ENV, versions=versions, blocks=PHASES,
              model=next(x.split(":")[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                         if x.startswith("model name")),columns=COLUMNS, batch=BATCH,
              scripts={str(p):digest(p) for p in (HERE/"cases.py",HERE/"run.py",TIMER,HERE/"design.md")},
              sources={str(source(t,l)):digest(source(t,l)) for t in TASKS for l in LANGS},
              inputs={t:sha(json.dumps(fixtures(t)).encode()) for t in TASKS})
    host=folder/"conditions.json"
    with Capture(host,exclude=[opt.cpu]) as observer:
        observer.metadata.update(session=opt.session, cpu=opt.cpu)
        rows=execute(folder,opt.session,opt.cpu,observer)
    info["host"]={k:observer.report[k] for k in ("samples","risks","gaps","review")}
    info["host"]["sha256"]=digest(host)
    info["meter"]=digest(folder/"meter")
    info["records"]=rows
    with (folder/"results.json.gz").open("xb") as stream:
        stream.write(gzip.compress(json.dumps(info,separators=(",",":")).encode(),mtime=0))


if __name__=="__main__":
    main()
