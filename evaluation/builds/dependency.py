"""Public lfetch dependency transition. No release files or acceptance states change."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import HERE, LOCK, PROFILES, checked, commands, digest, read, runner, sha, trace
from .verify import phase_checks, require, sealed, sequence, unique

REPORT = HERE/"dependency-update.json"
REFERENCE = HERE/"development.json"
PROGRAM = "lfetch"
SOURCE = "src/crc.inc"
ALTERNATE = "evaluation/builds/fixtures/crc-nibble.inc"
MODEL = "evaluation/builds/fixtures/CRC.lean"
AXIOMS = "'Checksum.same_result' depends on axioms: [propext, Quot.sound]"
FIXTURES = {
    SOURCE: "094ace1e742a3ed4850a7cae84031173558ff7440c35cf6e25c613189b57a6df",
    ALTERNATE: "6c4b56bac2544e912b1d7577d1411e3804a387a91cb60816a4f1c387149acdbe",
    MODEL: "7dd7e6b2989425cec2f8e18f38ee14890f703cf7f5d808663f489b5b28d8c462",
}
OBJECT, EXE, DEPS = "build/host-x86_64.o", "build/lfetch", "build/host.d"
REMOVED = [OBJECT, EXE, DEPS]
# Independently assembled and linked from the two clean application plans.
UPDATES = {
    "fast": {
        OBJECT: dict(bytes=43912, sha256="56c1377a1100ad87460672b97381f6278682bb1902225e593b42370e6ae6dcc9"),
        EXE: dict(bytes=66344, sha256="430561616b6f186f535b709a8cb0f002156573452603e088f6879ebc8bb411e2")},
    "optimized": {
        OBJECT: dict(bytes=42576, sha256="46a22f9ceab59a9a31cc7d7a01f4272aa941207c61d3922e51dd4e3dfc5ab201"),
        EXE: dict(bytes=62248, sha256="a777669b0b3b2577385b8db3ce252eb5cdec28eca1bbda34584d91133f1068ef")},
}


def fingerprint(data):
    return dict(bytes=len(data),sha256=sha(data))


def header(control):
    require({name:sha(read(name)) for name in FIXTURES}==FIXTURES,"dependency fixture changed")
    drivers = ("dependency.py","runner.py","trace.py","verify.py","__init__.py")
    return dict(scored=False,status="NOT_RUN",purpose="public-development",target="x86_64-linux-gnu",
                reference=sha(REFERENCE.read_bytes()),plans=sha(LOCK.read_bytes()),fixtures=FIXTURES,
                drivers={name:sha((HERE/name).read_bytes()) for name in drivers},tools=control["tools"],
                compiler=control["compiler_sha256"],blocks=2,invalidated=REMOVED,
                scope="private warm tree, installed libraries, both profiles, no cache or latency claim")


def schedule():
    meta,plans = checked()
    rows = {}
    for plan in plans:
        case = plan["catalog"]
        if case["id"] in ("BS-BUILD-0059","BS-BUILD-0060"):
            p = case["parameters"]
            require((p["program"],p["build_state"])==(PROGRAM,"dependency_update"),"wrong build state")
            rows[p["optimization_profile"]] = (case["id"],plan["plan_sha256"])
    require(list(rows)==list(PROFILES),"missing dependency profile")
    work = [dict(block=i,profile=p,case=rows[p][0],plan=rows[p][1])
            for i in range(2) for p in (rows if i==0 else reversed(rows))]
    return meta["projects"][PROGRAM],work


def detail(profile):
    cmd = commands(PROGRAM,profile,"clean_app")
    step, = [args for name,args in cmd["phases"] if name=="assemble_host"]
    step.extend(["--MD",DEPS])
    return dict(program=PROGRAM,commands=cmd)


def dependencies(text):
    name, inputs = text.replace("\\\n"," ").split(":")
    require(name==OBJECT and sorted(inputs.split())==sorted([
        SOURCE,runner.module_path(PROGRAM),"native/net/host-x86_64.s"]),"wrong assembly closure")
    return fingerprint(text.encode("ascii"))


def verify_stage(stage,ref,profile,updated,earliest):
    require(set(stage)=={"build","files","dependencies"},"unexpected stage fields")
    expected = ref["after"] | {DEPS:dependencies(stage["dependencies"])}
    if updated:
        expected.update(UPDATES[profile])
        expected[SOURCE] = fingerprint(read(ALTERNATE))
    require(stage["files"]==expected,"wrong build tree or stale outputs")
    expected_link = ref["attempt"]["link_inputs"] | {OBJECT:expected[OBJECT]}
    expected_oracle = ref["attempt"]["oracle"] | {"binary_sha256":expected[EXE]["sha256"]}
    build = stage["build"]
    require(set(build)==set(ref["attempt"]),"unexpected build fields")
    require(build["link_inputs"]==expected_link,"different linker inputs")
    require(build["oracle"]==expected_oracle,"wrong transfer oracle")
    end = phase_checks(build,dict(details=detail(profile)),expected,earliest)
    require(build["commands"][-2]["stdout"]==ref["attempt"]["commands"][-2]["stdout"],
            "changed linker input order or multiplicity")
    return end


def verify(data):
    control = json.loads(REFERENCE.read_bytes(),object_pairs_hook=unique)
    sealed(data,"digest")
    actual = {k:v for k,v in data.items() if k not in ("digest","runs","host")}
    require(digest(actual)==digest(header(control)),"changed dependency configuration")
    for k in ("machine","os","cpu","kernel","python","allowed_cpus","clock"):
        require(data["host"][k]==control["machine"][k],"different host")
    earliest = 0
    _,work = schedule()
    for row,plan in zip(data["runs"],work,strict=True):
        fields = ("prebuild","before","prime","edited","invalidated","attempt")
        require(digest({k:v for k,v in row.items() if k not in fields})==digest(plan),"wrong schedule")
        ref, = [r for r in control["observations"] if (r["program"],r["state"],r["profile"],r["block"])==
                (PROGRAM,"clean_app",plan["profile"],plan["block"])]
        profile = plan["profile"]
        require(row["before"]==ref["before"],"wrong initial tree")
        earliest = sequence(row["prebuild"],detail(profile)["commands"]["prebuild"],earliest)
        earliest = verify_stage(row["prime"],ref,profile,False,earliest)
        changed = row["prime"]["files"] | {SOURCE:fingerprint(read(ALTERNATE))}
        require(row["edited"]==changed,"expected one dependency edit")
        require(row["invalidated"]=={k:v for k,v in changed.items() if k not in REMOVED},
                "incomplete or excessive invalidation")
        earliest = verify_stage(row["attempt"],ref,profile,True,earliest)
    return dict(status="NOT_RUN",scored=False,updates=len(work),builds=2*len(work),
                http_checks=2*len(work)*runner.CHECKS[PROGRAM])


def proof():
    result = subprocess.run(["lean","-j1","-DwarningAsError=true",HERE/"fixtures/CRC.lean"],
                            capture_output=True,text=True,check=True,timeout=60)
    require(result.stdout.strip()==AXIOMS and not result.stderr,"unexpected proof output")


def stage(tree,tools,recipe):
    build = {}
    runner.build(tree,tools,recipe,build)
    deps = (tree/DEPS).read_text("ascii")
    dependencies(deps)
    return dict(build=build,files=runner.tree_inventory(tree),dependencies=deps)


def collect():
    control = json.loads(REFERENCE.read_bytes(),object_pairs_hook=unique)
    data = dict(**header(control),host=trace.host(),runs=[])
    proof()
    tools = trace.tool_paths(True)
    require(trace.tool_identity(tools)==data["tools"],"wrong tools")
    project,work = schedule()
    for plan in work:
        recipe = detail(plan["profile"])
        row = dict(**plan,prebuild=[])
        with TemporaryDirectory() as tmp:
            tree = Path(tmp)
            runner.seed_tree(tree,read("kern"),read(".venv/bin/z3"),project,{})
            for step in recipe["commands"]["prebuild"]:
                trace.invoke(tree,tools,step,row["prebuild"])
            row["before"] = runner.tree_inventory(tree)
            row["prime"] = stage(tree,tools,recipe)
            path = tree/SOURCE
            path.chmod(0o600)
            path.write_bytes(read(ALTERNATE))
            path.chmod(0o400)
            row["edited"] = runner.tree_inventory(tree)
            for name in REMOVED:
                (tree/name).unlink()
            row["invalidated"] = runner.tree_inventory(tree)
            row["attempt"] = stage(tree,tools,recipe)
        data["runs"].append(row)
    require(trace.tool_identity(tools)==data["tools"],"build tools changed")
    data["digest"] = digest(data)
    verify(data)
    return data


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out",type=Path)
    mode.add_argument("--verify",type=Path,default=REPORT)
    args = parser.parse_args()
    if args.out:
        record = collect()
        with args.out.open("x") as stream:
            json.dump(record,stream,indent=2,sort_keys=True,allow_nan=False)
            stream.write("\n")
    print(json.dumps(verify(json.loads((args.out or args.verify).read_bytes(),object_pairs_hook=unique))))
