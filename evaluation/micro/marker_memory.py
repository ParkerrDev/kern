"""Sample a prepared comparison at both markers in runs without a timer."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import lzma
import os
from pathlib import Path
import random
import signal
import statistics

from evaluation.contract import require
from evaluation.observe import Capture
from evaluation.observe.report import audit
from evaluation.micro import argument_replay, canonical, digest, measure, pair_replay, two_fields

HISTORY = pair_replay.SUFFIX_RETRY
STUDIES = argument_replay.STUDIES | pair_replay.extra_studies(HISTORY)
SEEDS = (37075331,89450387)
METRICS = ("Rss","Pss","Private_Clean","Private_Dirty","Shared_Clean","Shared_Dirty")


def read_sizes(text):
    values = {}
    for line in text.splitlines():
        key,_,rest = line.partition(":")
        if key not in METRICS:
            continue
        number,unit = rest.split()
        require(key not in values and unit=="kB" and number.isdecimal(),"bad memory units")
        values[key] = int(number)
    require(len(values)==len(METRICS),"incomplete smaps_rollup")
    private = values["Private_Clean"]+values["Private_Dirty"]
    require(values["Rss"]==private+values["Shared_Clean"]+values["Shared_Dirty"],"missing pages")
    return [values["Rss"],values["Pss"],private]


def size_check(row):
    require(len(row)==3 and all(type(n) is int for n in row),"invalid page counts")
    rss,pss,private = row
    require(0<=private<=pss<=rss and pss>0,"impossible page counts")


def samples(pid,ready,go):
    rows = []
    for marker in (b"R",b"D"):
        measure.transfer(ready,marker)
        row = read_sizes(Path(f"/proc/{pid}/smaps_rollup").read_text())
        size_check(row)
        rows.append(row)
        require(os.write(go,b"G")==1,"missing acknowledgement")
    return rows


def trial(image,vector,reply):
    # Keep the same child streams and handshake as measure.launch.
    # Duplicate all five sources above descriptor four before redirecting.
    with ExitStack() as parent:
        child = parent.enter_context(ExitStack())
        streams = [os.memfd_create(key) for key in ("input","output","errors")]
        rx,go = os.pipe()
        ready,tx = os.pipe()
        for fd in (*streams,go,ready):
            parent.callback(os.close,fd)
        for fd in (rx,tx):
            child.callback(os.close,fd)
        source,sink,errors = streams
        require(os.write(source,vector.packet)==len(vector.packet),"short packet")
        os.lseek(source,0,os.SEEK_SET)
        actions = []
        for index,fd in enumerate([*streams,rx,tx]):
            saved = fcntl.fcntl(fd,fcntl.F_DUPFD_CLOEXEC,5)
            child.callback(os.close,saved)
            actions.append((os.POSIX_SPAWN_DUP2,saved,index))
        parent.callback(signal.signal,signal.SIGALRM,signal.signal(signal.SIGALRM,measure.timeout))
        pid = os.posix_spawn(image,["program",vector.operation],{"LC_ALL":"C"},file_actions=actions)
        try:
            signal.alarm(30)
            child.close()
            result = samples(pid,ready,go)
            _,status = os.waitpid(pid,0)
        except BaseException:
            try:
                os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid,0)
            raise
        finally:
            signal.alarm(0)
        require(status==0 and os.fstat(errors).st_size==0,"child failed")
        require(os.pread(sink,len(reply)+1,0)==reply,"wrong reply")
        return result


def plan(seed,keys):
    rng = random.Random(seed)
    peers = two_fields.NAMES
    # Each group uses all five cyclic rotations of a random permutation.
    # This balances positions within each case. It does not balance all
    # possible pairs of consecutive launches.
    rings = {key:rng.sample(peers,len(peers)) for key in sorted(keys)}
    blocks = [(key,i) for key in rings for i in range(len(peers))]
    rng.shuffle(blocks)
    for key,i in blocks:
        yield key,rings[key][i:]+rings[key][:i]


def metadata():
    inputs = {}
    for name in STUDIES:
        path = HISTORY/(name+".json")
        inputs[name] = digest(path.read_bytes())
    return dict(reports=inputs,source=digest(Path(__file__).read_bytes()))


def information(name):
    return json.loads((HISTORY/(name+".json")).read_bytes())["inputs"]


def collect_study(root,name,seed):
    info = information(name)
    folder = root/("windows-run" if name=="windows" else name)/"prepared"
    programs = {peer:folder/peer/"program" for peer in two_fields.NAMES}
    for peer,program in programs.items():
        expected = info["programs"]["prepared/"+peer]["image"]
        require(digest(program.read_bytes())==expected,"unexpected program")
    cases = {key:case for (mode,key),case in STUDIES[name].programs().items() if mode=="prepared"}
    require(info["cases"]=={key:[digest(v.packet),digest(reply)] for key,(v,reply) in cases.items()},
            "input or expected reply changed")
    rows = []
    for key,order in plan(seed,cases):
        rows.append([key,order,[trial(programs[p],*cases[key]) for p in order]])
    return rows


def collect(root,cpu,work):
    meta = metadata()
    runs = []
    work.mkdir()
    for seed in SEEDS:
        path = work/f"host-{seed}.json"
        rows = {}
        with Capture(path,exclude=[cpu]) as capture:
            os.sched_setaffinity(0,{cpu})
            for n,name in enumerate(STUDIES):
                with capture.trial("markers",name,n):
                    rows[name] = collect_study(root,name,seed)
            stamp = dict(inputs=meta,seed=seed,cpu=cpu,samples=digest(canonical(rows)))
            capture.metadata.update(stamp)
        host = audit(path)
        require(host["metadata"]==stamp,"wrong memory observation")
        # Keep process names and per-process observations local.
        summary = {k:host[k] for k in ("metrics","gaps","risks","trace_sha256","samples")}
        summary["observer_cpus"] = host["observer"]["affinity"]
        runs.append(dict(stamp=stamp,host=summary,rows=rows))
    return runs


def replay(runs):
    require(len(runs)==len(SEEDS),"incomplete marker study")
    meta = metadata()
    for seed,run in zip(SEEDS,runs,strict=True):
        stamp,rows,host = run["stamp"],run["rows"],run["host"]
        require(stamp["seed"]==seed and stamp["inputs"]==meta,"changed marker inputs")
        require(stamp["cpu"] not in host["observer_cpus"] and host["samples"]>1,"bad observer")
        require(set(rows)==set(STUDIES) and stamp["samples"]==digest(canonical(rows)),"changed samples")
        for name,records in rows.items():
            expected = plan(seed,information(name)["cases"])
            for (key,peers,values),row in zip(records,expected,strict=True):
                require((key,peers)==row and len(values)==len(peers),"wrong launch order")
                for ready,done in values:
                    size_check(ready)
                    size_check(done)


def load(path):
    with lzma.open(path,"rb") as stream:
        raw = stream.read(2**21)
    require(len(raw)<2**21,"excess marker data")
    runs = json.loads(raw)
    replay(runs)
    return runs


def medians(run,name,stage):
    rows = {}
    for key,peers,values in run["rows"][name]:
        group = rows.setdefault(key,{p:[] for p in peers})
        for peer,snapshots in zip(peers,values,strict=True):
            group[peer].append(snapshots[stage])
    return {k:{p:list(map(statistics.median,zip(*v,strict=True))) for p,v in group.items()}
            for k,group in rows.items()}


def comparison(runs,peer,stage,metric,fields):
    # Count directions of sample medians. No statistical verdict.
    lower = same = higher = mixed = 0
    for name in STUDIES:
        if (name=="fields")!=fields:
            continue
        first,second = (medians(run,name,stage) for run in runs)
        for k in first:
            diff = [r[k]["Kern"][metric]-r[k][peer][metric] for r in (first,second)]
            if max(diff)<0:
                lower += 1
            elif min(diff)>0:
                higher += 1
            elif diff==[0,0]:
                same += 1
            else:
                mixed += 1
    return lower,same,higher,mixed


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--collect",type=Path,help="root of the original executable folders")
    cli.add_argument("--work",type=Path,help="new private folder for observations")
    cli.add_argument("--cpu",type=int,help="logical CPU for the child")
    args = cli.parse_args()
    path = HISTORY/"memory.xz"
    if args.collect:
        if not args.work or args.cpu not in os.sched_getaffinity(0):
            cli.error("choose a new work directory and an available CPU")
        results = collect(args.collect.resolve(),args.cpu,args.work.resolve())
        replay(results)
        path = args.work/"memory.xz"
        with lzma.open(path,"xb",preset=2) as out:
            out.write(canonical(results))
    data = load(path)
    for controls in (False,True):
        for index,stage in enumerate(("ready","done")):
            for p in two_fields.NAMES[1:]:
                print("fields" if controls else "records",stage,p,
                      *[comparison(data,p,index,i,controls) for i in range(3)])
