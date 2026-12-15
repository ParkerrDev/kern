"""Descriptive process costs on the same launches as the placement timings."""
import argparse
import json
import lzma
from pathlib import Path
from statistics import median

from . import digest, padding_replay, padding_runs as study
from ..contract import require
from ..observe.report import audit

DEST = study.DEST/"resources.json"
COUNTERS = ("user_us","system_us","maxrss_kib")


def observations(root,name,info):
    notes = []
    for note in info["observations"]:
        path = root/name/str(note["seed"])/"host.json"
        host = audit(path)
        observer,window = host["observer"],host["window"]
        require(window["completed"] and host["acceptance"]=="NOT_RUN","invalid capture")
        require(observer["target_cpus"]==[note["cpu"]] and
                observer["affinity"]==note["observer_cpus"],"different affinity")
        require(host["trace_sha256"]==note["trace_sha256"] and
                host["metadata"]["samples"]==note["samples"],"different host trace")
        fields = ("arch","clock","kernel","clock_resolution_ns","smallest_observed_step_ns")
        peak = ("observer_core_pct","observer_peak_kib")
        notes.append(dict(seed=note["seed"],platform=host["initial"]["platform"],
                          policy=host["initial"]["cpu_policy"][f'cpu{note["cpu"]}'],
                          **{k:observer[k] for k in fields},**{k:window[k] for k in peak}))
    return notes


def costs(folder,reports):
    readings = {key:{k:[] for k in COUNTERS} for key in study.PROGRAMS}
    for name,report in reports.items():
        _,archive = padding_replay.paths(folder,name)
        with lzma.open(archive,"rb") as stream:
            for note in report["observations"]:
                data = stream.readline(padding_replay.MAX+1)
                require(data.endswith(b"\n") and digest(data[:-1])==note["samples"],"wrong samples")
                for block,_,row in json.loads(data):
                    if block>=0:
                        for program,values in row:
                            for key in COUNTERS:
                                readings[program][key].append(values[key])
            require(not stream.read(1),"unexpected samples")
    def describe(values):
        require(len(values)==200*2*study.two_fields.BLOCKS,"wrong sample count")
        return dict(count=len(values),low=min(values),median=median(values),high=max(values))
    return {k:{c:describe(v) for c,v in counters.items()} for k,counters in readings.items()}


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--export",type=Path,metavar="RUN")
    args = cli.parse_args()
    reports = padding_replay.reports()
    result = costs(study.DEST,reports)
    if args.export:
        hosts = {key:observations(args.export,key,info) for key,info in reports.items()}
        print(json.dumps(dict(hosts=hosts,costs=result),sort_keys=True,indent=2))
    else:
        require(json.loads(DEST.read_bytes())["costs"]==result,"different process costs")
        print("matched CPU and peak RSS summaries on",len(result),"programs")
