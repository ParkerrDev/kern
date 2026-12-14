"""Rebuild all four tools in one tree under a bounded job scheduler.

Supplemental Linux control only. The solver, system libraries and toolchain
are installed dependencies. Application checks run after the last build.
"""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import CHECKS, HERE, LOCK, PROFILES, SOLVER_SHA, checked, cold, commands, digest, read, sha
from . import runner, trace
from .verify import decode, require, sequence, unique

REPORT = HERE/"workspace.json"
CONTROL = HERE/"development.json"
MARKERS = dict(purpose="public-development", scored=False, status="NOT_RUN",
               source_build=["compiler","runtime","utilities","network objects"],
               installed=["solver","system libraries","toolchain"],
               workers_cover="concurrent build commands only")


def cases():
    meta, plans = checked()
    inputs = {}
    for project in meta["projects"].values():
        inputs.update(project["inputs"])
    work = [(p["catalog"]["id"],p["catalog"]["parameters"]["workers"],profile,p["plan_sha256"])
            for p in plans if p["catalog"]["parameters"].get("program")=="four_tool_workspace"
            for profile in PROFILES]
    require([(case,w) for case,w,_,_ in work[::2]]==
            [(f"BS-BUILD-{77+i:04d}",2**i) for i in range(4)],"parallel inventory")
    return dict(inputs=inputs,solver_sha256=SOLVER_SHA), work


def graph(profile):
    # Each output has one writer. Only the final network link joins branches.
    nodes = {"compiler_assemble": ([], cold.PHASES[0]),
             "compiler_link": (["compiler_assemble"], cold.PHASES[1])}
    oracles = {}
    for program in CHECKS:
        plan = commands(program,profile)
        for entry in plan["prebuild"]:
            nodes[entry[0]] = ([],entry)
        parents = ["compiler_link"]
        for entry in plan["phases"]:
            phase = entry[0]
            if phase=="oracle":
                oracles[program] = entry
                continue
            if phase=="link":
                parents += [step[0] for step in plan["prebuild"]]
            node = program+"/"+phase
            nodes[node] = (parents,entry)
            parents = [node]
    return nodes,oracles


def schedule(nodes,limit,run):
    require(type(limit) is int and limit in (1,2,4,8),"invalid worker limit")
    pending,active,finished = dict(nodes),{},{}
    free = set(range(limit))
    with ThreadPoolExecutor(max_workers=limit) as pool:
        for _ in range(len(nodes)):
            if not pending and not active:
                break
            for node,(parents,step) in list(pending.items()):
                if not free:
                    break
                if all(parent in finished for parent in parents):
                    slot = min(free)
                    free.remove(slot)
                    active[pool.submit(run,step)] = node,slot
                    del pending[node]
            require(active,"cyclic or missing dependency")
            done,_ = wait(active,return_when=FIRST_COMPLETED)
            for task in done:
                node,slot = active.pop(task)
                finished[node] = dict(slot=slot,command=task.result())
                free.add(slot)
    require(finished.keys()==nodes.keys(),"unfinished build")
    return finished


def reference(control,profile):
    # Compare the complete tree to the union of the existing isolated builds.
    before,after,oracles = {},{},{}
    for program in CHECKS:
        state = "clean_app" if program=="lfetch" else "cold_deps"
        rows = [r for r in control["observations"] if
                (r["program"],r["profile"],r["state"])==(program,profile,state)]
        require(len(rows)==2 and rows[0]["after"]==rows[1]["after"],"unstable control")
        row = rows[0]
        for name,identity in row["after"].items():
            if name=="kern" and program=="lfetch":
                continue  # The clean-application control used the debug compiler.
            require(after.setdefault(name,identity)==identity,"conflicting source trees")
            if name in row["before"] and not name.startswith("build/"):
                before[name] = identity
        oracles[program] = row["attempt"]["oracle"]
        if program=="lfetch":
            link = row["attempt"]
        else:
            bootstrap = row["attempt"]["bootstrap"]
    return dict(inputs=digest(before),outputs=digest(after),compiler=after["kern"],
                link_inputs=link["link_inputs"],dependency_list=bootstrap["dependencies"],
                link_stream=link["commands"][-2]["stdout"],oracles=oracles)


def run_tree(tree,project,case,tools):
    ident,limit,profile,pin = case
    nodes,oracles = graph(profile)
    sources = cold.inputs()
    runner.seed_tree(tree,None,read(".venv/bin/z3"),project,sources)
    inputs = digest(runner.tree_inventory(tree))

    def run(step):
        events = []
        trace.invoke(tree,tools,step,events)
        return events[0]

    jobs = schedule(nodes,limit,run)
    deps = (tree/"build/kern.d").read_text()
    cold.check_dependencies(deps,sources)
    cold.static_types((tree/"kern").read_bytes(),2)
    link = jobs["lfetch/link"]["command"]["stdout"]
    linked = runner.dependencies(tree,decode(link))
    output = digest(runner.tree_inventory(tree))
    receipts,checks = {},{}
    for tool,entry in oracles.items():
        artifact = runner.validate_image(tree,tool)
        if tool in cold.PROGRAMS:
            cold.static_types((tree/"build"/tool).read_bytes(),3)
        checks[tool] = run(entry)
        receipts[tool] = runner.validate_oracle(decode(checks[tool]["stdout"]),tool,
                                                artifact["executable"]["sha256"])
        require(artifact==runner.validate_image(tree,tool),"oracle modified executable")
    require(output==digest(runner.tree_inventory(tree)),"workspace changed during checks")
    proof = dict(inputs=inputs,outputs=output,compiler=trace.fingerprint(tree/"kern"),
                 link_inputs=linked,dependency_list=deps,link_stream=link,oracles=receipts)
    return dict(case=ident,workers=limit,profile=profile,plan_sha256=pin,jobs=jobs,peak=peak(jobs),
                checks=checks,evidence=proof)


def peak(jobs):
    # Half-open command spans. At an equal time, retire before admitting.
    events = [(j["command"][key],delta) for j in jobs.values()
              for key,delta in (("start_ns",1),("end_ns",-1))]
    current = highest = 0
    for _,delta in sorted(events):
        current += delta
        highest = max(current,highest)
    return highest


def check_jobs(jobs,nodes,limit,earliest):
    require(jobs.keys()==nodes.keys(),"incomplete build graph")
    slots = [[] for _ in range(limit)]
    for node,(parents,step) in nodes.items():
        job = jobs[node]
        slot = job["slot"]
        cmd = job["command"]
        require(type(slot) is int and 0<=slot<limit,"worker outside budget")
        start,end = cmd["start_ns"],cmd["end_ns"]
        require(type(start) is int and type(end) is int and 0<start<end,"invalid build span")
        ready = max([earliest]+[jobs[parent]["command"]["end_ns"] for parent in parents])
        sequence([cmd],[step],ready)
        slots[slot].append((start,end))
    for spans in slots:
        spans.sort()
        require(all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),"overlapping worker")
    return max(job["command"]["end_ns"] for job in jobs.values())


def header(control):
    return dict(**MARKERS,plans=sha(LOCK.read_bytes()),source=sha(Path(__file__).read_bytes()),
                control=sha(CONTROL.read_bytes()),tools=control["tools"])


def verify(record):
    _,work = cases()
    data = dict(record)
    require(data.pop("digest")==digest(data),"changed workspace trace")
    rows = data.pop("runs")
    host = data.pop("host")
    control = json.loads(CONTROL.read_bytes())
    require(digest(data)==digest(header(control)),"wrong workspace configuration")
    for key in ("machine","os","cpu","kernel","python","allowed_cpus","clock"):
        require(host[key]==control["machine"][key],"different host")
    earliest,count = 0,0
    expected = {profile:reference(control,profile) for profile in PROFILES}
    for row,(ident,limit,profile,pin) in zip(rows,work,strict=True):
        require((row["case"],row["workers"],row["profile"],row["plan_sha256"])==
                (ident,limit,profile,pin) and type(row["workers"]) is int,"changed case")
        nodes,oracles = graph(profile)
        earliest = check_jobs(row["jobs"],nodes,limit,earliest)
        require(type(row["peak"]) is int and row["peak"]==peak(row["jobs"])<=limit,
                "incorrect concurrent command count")
        require(digest(row["evidence"])==digest(expected[profile]),"different build products")
        require(row["jobs"]["lfetch/link"]["command"]["stdout"]==expected[profile]["link_stream"],
                "changed link inputs")
        require(row["checks"].keys()==oracles.keys(),"missing validation")
        for tool,step in oracles.items():
            cmd = row["checks"][tool]
            require(type(cmd["start_ns"]) is int and type(cmd["end_ns"]) is int and
                    cmd["start_ns"]<cmd["end_ns"],"invalid check span")
            earliest = sequence([cmd],[step],earliest)
            receipt = expected[profile]["oracles"][tool]
            actual = runner.validate_oracle(decode(cmd["stdout"]),tool,receipt["binary_sha256"])
            require(digest(actual)==digest(receipt),"different oracle")
            count += actual["checks"]
    return dict(scored=False,status="NOT_RUN",workspaces=len(rows),artifacts=len(rows)*len(CHECKS),
                checks=count)


def collect():
    project,work = cases()
    tools = trace.tool_paths(True)
    control = json.loads(CONTROL.read_bytes())
    record = dict(**header(control),host=trace.host(),runs=[])
    require(trace.tool_identity(tools)==record["tools"],"different build tools")
    for case in work:
        with TemporaryDirectory() as tmp:
            row = run_tree(Path(tmp),project,case,tools)
            require(row["evidence"]==reference(control,case[2]),"workspace differs from isolated builds")
            record["runs"].append(row)
    require(trace.tool_identity(tools)==record["tools"],"build tools changed")
    record["digest"] = digest(record)
    verify(record)
    return record


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out",type=Path)
    mode.add_argument("--verify",type=Path,default=REPORT)
    args = parser.parse_args()
    if args.out:
        report = collect()
        with args.out.open("x") as f:
            json.dump(report,f,indent=2,sort_keys=True,allow_nan=False)
            f.write("\n")
    print(json.dumps(verify(json.loads((args.out or args.verify).read_bytes(),object_pairs_hook=unique))))
