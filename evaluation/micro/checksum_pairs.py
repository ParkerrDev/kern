"""Compare equal-size x86-64 startup verifiers on identical workloads."""
from pathlib import Path
import os
import shutil
import subprocess
from types import SimpleNamespace

from ..contract import require
from ..observe import Capture, write_report
from . import canonical, checksum, digest, scan_checks, summary

SEEDS = (81434071, 81394061)
NAMES = checksum.NAMES
REPORT = Path(__file__).with_name("history")/"checksum_pairs.json"
# Complete changed region, from the feature test through the portable seed.
PRIOR = bytes.fromhex("0fbae1147333b8ffffffff4829fe48ffceeb08f2480f38f14437f94883c60873"
                      "f24883ee07740bf20f38f0043748ffc675f54889fef7d0eb28b8ffffffff")
PAIRS = bytes.fromhex("b8ffffffff0fbae11473334819feeb10f2480f38f14437f1f2480f38f14437f9"
                      "4883c61073ea4883ee0f740bf20f38f0043748ffc675f54889fef7d0eb23")


def delta(length):
    pairs,tail = divmod(length,16)
    return 1+2*pairs-21*(tail>=8)


def compare(old, new):
    require(old[:-4].count(PRIOR)==1 and new[:-4].count(PAIRS)==1 and
            old[:-4].replace(PRIOR,PAIRS)==new[:-4],"unexpected program change")
    return old.index(PRIOR)


def collector():
    return {p.name:digest(p.read_bytes()) for p in (Path(__file__),Path(checksum.__file__))}


def prepare(work, prior, candidate):
    work.mkdir(parents=True)
    tools = {}
    for name,compiler in zip(NAMES,(candidate,prior,candidate)):
        shutil.copy(compiler,work/name)
        tools[name] = summary((work/name).read_bytes())
        subprocess.run(["objcopy","--strip-debug",work/name,work/"normalized"],check=True,timeout=10)
        tools[name]["normalized"] = digest((work/"normalized").read_bytes())
    jobs,meta = {},{}
    for key,source,flags,arg,packet,answer in checksum.cases():
        folder = work/key
        folder.mkdir()
        (folder/"input.kn").write_bytes(source)
        build = ["build","input.kn",*flags,"-o","out"]
        programs = {}
        for name in NAMES:
            shutil.copy(work/name,folder/("build"+name))
            exe = folder/("run"+name)
            cmd = [work/name,*build[:-1],exe]
            subprocess.run(cmd,cwd=folder,env=checksum.ENV,check=True,timeout=30)
            subprocess.run([candidate,"audit",exe],check=True,capture_output=True,timeout=30)
            programs[name] = exe.read_bytes()
        a,b = programs["Slop"],programs["Prior"]
        require(a==programs["Copy"],"different duplicate")
        start = compare(b,a)
        meta[key] = dict(source=summary(source),flags=flags,arg=arg,input=summary(packet),
                         output=summary(answer),offset=start,
                         programs={k:summary(v) for k,v in programs.items()})
        jobs["build/"+key] = folder,build,None,programs
        jobs["run/"+key] = folder,[arg],(SimpleNamespace(packet=packet),answer),None
    return jobs,dict(tools=tools,cases=meta)


def collect(work, prior, candidate, cpu):
    jobs,meta = prepare(work,prior,candidate)
    saved = os.sched_getaffinity(0)
    require(cpu in saved,"CPU unavailable")
    perf = Path(shutil.which("perf"))
    info = dict(cpu=cpu,inputs=digest(canonical(meta)),perf=digest(perf.read_bytes()),
                collector=collector())
    runs = []
    for seed in (*SEEDS,0):
        path = work/f"host-{seed}.json"
        rows = []
        checksum.verify_files(jobs,meta)
        try:
            with Capture(path,exclude=[cpu]) as capture:
                os.sched_setaffinity(0,{cpu})
                with capture.trial("checksum","time" if seed else "instructions",0):
                    if seed:
                        for block,key,order in checksum.plan(jobs,seed):
                            rows.append([block,key,[[n,checksum.launch(jobs[key],n)] for n in order]])
                    else:
                        for key in sorted(jobs):
                            for i in range(4):
                                order = NAMES if i%2==0 else NAMES[::-1]
                                rows.append([i,key,[[n,*checksum.launch(jobs[key],n,perf)] for n in order]])
                capture.metadata.update(info,seed=seed,samples=digest(canonical(rows)))
        finally:
            os.sched_setaffinity(0,saved)
        checksum.verify_files(jobs,meta)
        host = scan_checks.audit(path)
        require(host["window"]["completed"] and host["observer"]["target_cpus"]==[cpu] and
                len(host["trials"])==1 and host["trials"][0]["completed"],"incomplete capture")
        run = dict(seed=seed,rows=rows,host=scan_checks.conditions(path))
        runs.append(run)
        write_report(work/f"run-{seed}.json",run)
        print(seed,len(rows),flush=True)
    write_report(work/"measurements.json",dict(metadata=info,inputs=meta,runs=runs))
