"""Public contract-change control for the transfer budget in lfetch."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import HERE, LOCK, PROFILES, checked, commands, digest, proof_edit, read, runner, sha, source, trace
from . import consumer
from .verify import decode, phase_checks, require, sequence, unique

REPORT = HERE/"contract-change.json"
CONTROL = HERE/"development.json"
NAME = "lfetch"
SOURCE = source(NAME)
BEFORE = b"out>=0 && out+n==left"
PROMISE = b" && out<=left && (n==0 || out<left)"
AFTER = "f41a69899d90e599e7c71dba460b1ae7647b06c7b0ceb020df3ac83a5a6ce696"
MANIFEST = "1bcc2f1f9c5d7029dcead38f185b4db7f19cc6e6819c6a89178c24147020d8b8"
CLIENT = "build/client.smt2"
CLIENT_PIN = "8743c28b113912178b661d3c6d54335f63c1cea5c7238644e41c5bc5e56cc8d2"
BODY = "build/consumer.smt2"
STEPS = [*proof_edit.PHASES,
         *[["helper_replay",[".venv/bin/z3","-smt2",path]] for path in (CLIENT,BODY)]]
EXPECTED = b"unsat\nunsat\nsat\nsat\nsat\n"


def client_input(edited):
    client = read("evaluation/builds/budget-client.smt2")
    require(sha(client)==CLIENT_PIN,"changed caller model")
    clause = b" (<= residual remaining) (or (= n 0) (< residual remaining))"
    require(client.count(clause)==1,"ambiguous caller assumption")
    return client if edited else client.replace(clause,b"")


def inputs(edited):
    data = read(SOURCE)
    require(sha(data)==proof_edit.ORIGINAL and data.count(BEFORE)==1,"unrecognized contract")
    client = client_input(edited)
    pure,script = proof_edit.inputs(False)
    if not edited:
        return data,pure,script,client
    updated = data.replace(BEFORE,BEFORE+PROMISE)
    require(sha(updated)==AFTER,"unexpected contract change")
    pure = updated.partition(b"task net {")[0]
    prior = b"(and (>= v_out 0) (= (+ v_out v_n) v_left))"
    stronger = b"(and (and "+prior+b" (<= v_out v_left)) (or (= v_n 0) (< v_out v_left)))"
    require(script.count(prior)==1,"ambiguous result obligation")
    return updated,pure,script.replace(prior,stronger),client


def evidence(edited):
    data,pure,script,client = inputs(edited)
    return {SOURCE:data, proof_edit.PREFIX:pure, proof_edit.SCRIPT:script, CLIENT:client,
            BODY:consumer.obligations(data,edited,client)}


def header(control):
    return dict(purpose="public-development",scored=False,status="NOT_RUN",target="x86_64-linux-gnu",
                plans=sha(LOCK.read_bytes()),reference=sha(CONTROL.read_bytes()),
                harness=sha(Path(__file__).read_bytes()),tools=control["tools"],solver=proof_edit.SOLVER_SHA,
                prior=proof_edit.ORIGINAL,updated=AFTER,caller=CLIENT_PIN,blocks=2,
                consumer=sha(Path(consumer.__file__).read_bytes()),
                scope="source contract and consumer updates, installed libraries, warm private tree")


def cases():
    meta,all_plans = checked()
    rows = [p for p in all_plans if p["catalog"]["id"] in ("BS-BUILD-0057","BS-BUILD-0058")]
    plans = {}
    for row in rows:
        p = row["catalog"]["parameters"]
        require((p["program"],p["build_state"])==(NAME,"contract_edit"),"changed template")
        plans[p["optimization_profile"]] = row
    require(list(plans)==list(PROFILES),"missing contract profile")
    # Reverse order on the second block. Each prime gets its own empty directory.
    return meta["projects"][NAME], [(i,p,plans[p]) for i in (0,1)
                                    for p in (list(plans) if i==0 else reversed(plans))]


def detail(profile):
    return dict(program=NAME,commands=commands(NAME,profile,"clean_app"))


def inspect_outputs(cmds,edited):
    _,pure,script,_ = inputs(edited)
    manifest,export,helpers,caller,body = [decode(c["stdout"]) for c in cmds]
    pin = MANIFEST if edited else proof_edit.MANIFESTS[False]
    require(sha(manifest)==pin and json.loads(manifest)["source"].encode()==pure,"stale declaration manifest")
    require(export==script,"different contract obligations")
    require(helpers==b"unsat\n"*8,"failed helper replay")
    require(caller==EXPECTED,"failed caller replay or missing witnesses")
    require(body==consumer.EXPECTED,"unproved consumer transition or missing witness")
    return manifest


def check_stage(stage,reference,profile,edited,earliest):
    files = dict(reference["after"])
    current = evidence(edited)
    manifest = inspect_outputs(stage["checks"],edited)
    current[proof_edit.MANIFEST] = manifest
    files.update({name:dict(bytes=len(data),sha256=sha(data)) for name,data in current.items()})
    require(digest(stage["files"])==digest(files),"unexpected workspace change")
    build = stage["build"]
    for field in ("link_inputs","artifact","oracle"):
        require(digest(build[field])==digest(reference["attempt"][field]),"different client "+field)
    end = phase_checks(build,dict(details=detail(profile)),files,earliest)
    return sequence(stage["checks"],STEPS,end)


def verify(record):
    control = json.loads(CONTROL.read_bytes(),object_pairs_hook=unique)
    data = dict(record)
    require(data.pop("digest")==digest(data),"changed contract trace")
    rows = data.pop("runs")
    host = data.pop("host")
    require(digest(data)==digest(header(control)),"wrong contract configuration")
    for key in ("machine","os","cpu","kernel","python","allowed_cpus","clock"):
        require(host[key]==control["machine"][key],"different host")
    earliest = 0
    _,work = cases()
    for row,(block,profile,plan) in zip(rows,work,strict=True):
        require(type(row["block"]) is int and (row["block"],row["profile"],row["case"],row["plan"])==
                (block,profile,plan["catalog"]["id"],plan["plan_sha256"]),"wrong contract schedule")
        ref, = [r for r in control["observations"] if (r["program"],r["profile"],r["state"],r["block"])==
                (NAME,profile,"clean_app",block)]
        require(row["before"]==ref["before"],"wrong starting tree")
        earliest = sequence(row["prebuild"],detail(profile)["commands"]["prebuild"],earliest)
        earliest = check_stage(row["prime"],ref,profile,False,earliest)
        require(row["edited"]==row["prime"]["files"] | {SOURCE:row["attempt"]["files"][SOURCE]},
                "edit changed more than the contract source")
        earliest = check_stage(row["attempt"],ref,profile,True,earliest)
    return dict(status="NOT_RUN",scored=False,changes=len(rows),builds=2*len(rows),
                http_checks=2*len(rows)*runner.CHECKS[NAME],helper_queries=16*len(rows),
                caller_queries=10*len(rows),consumer_queries=16*len(rows))


def stage(tree,tools,profile,edited):
    data,pure,script,client = inputs(edited)
    require((tree/SOURCE).read_bytes()==data,"wrong client input")
    result = dict(build={},checks=[])
    runner.build(tree,tools,detail(profile),result["build"])
    (tree/proof_edit.PREFIX).write_bytes(pure)
    (tree/CLIENT).write_bytes(client)
    (tree/BODY).write_bytes(consumer.obligations((tree/SOURCE).read_bytes(),edited,client))
    for entry in STEPS:
        out = trace.invoke(tree,tools,entry,result["checks"])
        if entry[0]=="helper_manifest":
            (tree/proof_edit.MANIFEST).write_bytes(out)
        if entry[0]=="helper_export":
            require(out==script,"refusing unrecognized solver input")
            (tree/proof_edit.SCRIPT).write_bytes(out)
    inspect_outputs(result["checks"],edited)
    return dict(**result,files=runner.tree_inventory(tree))


def collect():
    control = json.loads(CONTROL.read_bytes())
    tools = trace.tool_paths(True)
    record = dict(**header(control),host=trace.host(),runs=[])
    project,work = cases()
    require(trace.tool_identity(tools)==record["tools"],"wrong tools")
    for block,profile,plan in work:
        row = dict(block=block,profile=profile,case=plan["catalog"]["id"],plan=plan["plan_sha256"],prebuild=[])
        with TemporaryDirectory() as folder:
            tree = Path(folder)
            runner.seed_tree(tree,read("kern"),read(".venv/bin/z3"),project,{})
            for step in detail(profile)["commands"]["prebuild"]:
                trace.invoke(tree,tools,step,row["prebuild"])
            row["before"] = runner.tree_inventory(tree)
            row["prime"] = stage(tree,tools,profile,False)
            path = tree/SOURCE
            path.chmod(0o600)
            path.write_bytes(inputs(True)[0])
            path.chmod(0o400)
            row["edited"] = runner.tree_inventory(tree)
            row["attempt"] = stage(tree,tools,profile,True)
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
        result = collect()
        with args.out.open("x") as f:
            json.dump(result,f,indent=2,sort_keys=True,allow_nan=False)
            f.write("\n")
    print(json.dumps(verify(json.loads((args.out or args.verify).read_bytes(),object_pairs_hook=unique))))
