"""Validate the complete unscored worker comparison and derive the public chart."""
import argparse
from functools import cache
import tempfile
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import median

from evaluation.stats import count, positive, require
from evaluation.stats.timings import ratios
from . import published as p, uncertainty as study

BENCH = study.BENCH
POOL_COMPILERS = {
    "pool": "13653e3d98898c7594a75b5cb588f787f5cdb4885e1e7461549024ed47ef5371",
    "slices": "87cc4736c6430be9fbd55012ea079ae09ed4e6760ad4e4ee29df0b35101359a3",
    "maps": "7e1244828b4a3321d2b27d83bbb32f754ade472210c37155b1e6714034c10654",
    "decimal": "740b4e3dab1fc2353a64fdac1b74abe1f99771e53163dde7b4d1f20cb285a9be",
    "fields": "bc0bd686fe70c4dadfebc74da8995accd673b8ee619f374be2806a09f9114329",
    "seek": "4d9a32f38d0d8eaa0de29ce1189f5acacc00df05097b34cb5859a83b462ed703",
    "gather": "94c0e813c0e234f4c30a9df60c1b3dd88f52b561569905c12243437a003b6a45",
    "probe": "5ad3ed339d840f70a0ad7201f1d2964c217198feb81c29b5b59103cc6d14b852",
    "lanes": "1d820882d0e839c785ef6ae5e84080fa0253118cb488af6f9cde0b987692ee3c",
    "owed": "468a5165f77238bce6643909ea84945e06ce3ef7aba765e3210cdaf70356d9bb",
    "radix": "77290be3f755ade98dc81a993c7a491ea4453a286b595c6263915c86f1fd705a",
    "lex": "2290bf1f70fb2c8cdf3b8659c7bcc43f00d6063737c19730dbe2416c6d12c9e2",
    "bits": "236547f3c21915643a4e7b8910cacc6d1fa700b00b17c5c523bc5f10364d3479",
    "order": "6d912fcb2691aae51c373bc4e665c6eb815a3cf2edcee4c608606784fb7c19ef",
    "edges": "aed3e1e63264c93eeadb6a8e9d8e014d9e6b7de94903aea2fdcc894d40374e75",
    "names": "3c266dc07cf0003b66a98bc3280560ce7765952a393de00df681ddf1719d65c6",
    "tails": "ab143a59559b206e9f8ad404fdd52d11fbe5dea09f35b8e7122376f6adac6c4b",
}
SCAN_REVISIONS = ("scan", "frontier-initial", "frontier", *POOL_COMPILERS)
OPTIMIZED_REVISIONS = ("optimized", "optimized-initial", *SCAN_REVISIONS)
REVISIONS = ("registers", "calls", "rotation", *OPTIMIZED_REVISIONS)
RAW = BENCH/"blood-workers.jsonl"
INTERVALS = BENCH/"blood-workers-intervals.json"
LIST = BENCH/"blood-workers-files.txt.gz"
REFERENCE = BENCH/"blood-original.jsonl"
PREVIOUS = BENCH/"blood-scalars.jsonl"
ROOT_WALK = p.ROOT/"evaluation/blood/archive/lfind-root.kn"
LANES = BENCH/"blood-lanes.jsonl"
LANES_INTERVALS = BENCH/"blood-lanes-intervals.json"
SEEK = BENCH/"blood-seek.jsonl"
SEEK_INTERVALS = BENCH/"blood-seek-intervals.json"
POOL = BENCH/"blood-pool.jsonl"
POOL_INTERVALS = BENCH/"blood-pool-intervals.json"
PRIOR = ROOT_WALK.parent/"frontier"
INITIAL_WALK = ROOT_WALK.with_name("lfind-frontier-initial.kn")
INITIAL_FRONTIER = BENCH/"blood-frontier-initial.jsonl"
INITIAL_FRONTIER_INTERVALS = BENCH/"blood-frontier-initial-intervals.json"
FRONTIER = BENCH/"blood-frontier.jsonl"
FRONTIER_INTERVALS = BENCH/"blood-frontier-intervals.json"
SCAN = BENCH/"blood-scan.jsonl"
SCAN_INTERVALS = BENCH/"blood-scan-intervals.json"
OPTIMIZED = BENCH/"blood-optimized.jsonl"
OPTIMIZED_INTERVALS = BENCH/"blood-optimized-intervals.json"
ROTATION = BENCH/"blood-rotation.jsonl"
ROTATION_INTERVALS = BENCH/"blood-rotation-intervals.json"
CALLS = BENCH/"blood-calls.jsonl"
CALL_INTERVALS = BENCH/"blood-calls-intervals.json"
REGISTERS = BENCH/"blood-registers.jsonl"
REGISTER_INTERVALS = BENCH/"blood-registers-intervals.json"
KEYS = ["literal","matching","lines","alternatives","files","paths","jpg","links"]
TOOLS = {"kern":"Kern","blood":"Blood","rust":"Rust","kern -j1":"Kern -j1",
         "blood -j1":"Blood -j1","rust -j1":"Rust -j1"}
SERIAL = "kern -j1"


def check_samples(side):
    times = [positive(x["wall_ns"])/1e6 for x in side["samples"]]
    cpu = [positive(x["cpu_us"]) for x in side["samples"]]
    require((side["median_ms"],side["min_ms"],side["cpu_ms"]) ==
            (median(times),min(times),median(cpu)/1e3), "incorrect medians")
    require(len(side["tree_memory"]) == 5, "missing process-tree samples")
    for sample in side["tree_memory"]:
        positive(count(sample["samples"]))
        require(1 <= count(sample["processes"]) <= 17, "invalid tree width")
        require(0 < count(sample["pss_kib"]) <= count(sample["rss_kib"]), "invalid process memory")
    require(type(side["stable"]) is bool, "invalid stream stability flag")
    if side["stable"]:
        require(len({x["stdout_sha256"] for x in side["samples"]}) == 1, "unstable raw stream")


GROUP_SOURCES = {"src/task_workers.s", "utilities/lgrep.kn", "native/task/workers-x86_64.s"}
GROUP_ARCHIVE = p.ROOT/"evaluation/blood/archive/groups"
POOL_ARCHIVE = GROUP_ARCHIVE.parent/"pool"


@cache
def historical_assembly(revision):
    """Reconstruct the compiler files named by the historical utility trial."""
    from evaluation.builds.prior_compiler import restore
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        restore(directory,**{revision:True})
        return {str(path.relative_to(directory)):p.digest(path) for path in
                directory.rglob("*.s")}


def check_header(h, ordered=False, revision=None):
    require(revision is None or (ordered and revision in REVISIONS), "unknown worker revision")
    previous = json.loads(PREVIOUS.read_bytes().splitlines()[0])
    require(h["scored"] is False and (h["workers"], h["seed"],h["warmup"],h["runs"]) ==
            (16,371429 if ordered else 236117,3,30), "wrong run plan")
    require(len(set(h["affinity"])) == h["cores"], "wrong affinity")
    for key in ("versions","tree_files","big_entries","corpus_sha256"):
        require(h[key]==previous[key], "comparison changed")
    if revision in SCAN_REVISIONS:
        compiler = "f83463676f6a7e2cc9dd05c3550a18481c7253fa5046390e1a72348d136ea793"
        search = ("ceef75bda012b708f2330fb1ce57661ae9e84b03835e3b3cfa8029e7d39c8d4f",20780)
        walk = ("ce17f001c1c663b8db03ea1023d196786414772c3a22d3aaf1bfe60cb2e9a754",29976)
        if revision in POOL_COMPILERS:
            compiler = POOL_COMPILERS[revision]
            walk = ("4be4d95c6e3ddc0524b895273341c66450ba891602eeeac163069c0d5f81f8ec",36217)
        if revision in ("seek","gather","probe"):
            search = ("8d84ad562d997674aac39e87c76f264b78ca7ebda668ed2483b81b808ab5e13b",21144)
            walk = ("2ab1c97efdc20a72cc91cce17ddd34ffcf640df3eb785749fbd760fba84fb94b",36581)
        if revision in ("lanes","owed","radix","lex","bits","order","edges","names","tails"):
            search = ("9a396c40fc1a008a99340244ecaaf2fe0fdfe031e3dd38e8bb1c893295afab2e",21436)
            walk = ("7d8cd01bb82f54ae5c005d987dc0c02ff61697d639d883b7e2428c8e97366211",36865)
        if revision == "frontier-initial":
            walk = ("632ddf39a55f7dc89852344fd6b255705b15cc5ba5e3a2a0fd57dd5c9966f01f",32722)
        if revision == "frontier":
            walk = ("f529578c685162714f8f859e682bdcf908162e96d84bfded509bfb0b3b5bceb6",32747)
    elif revision in ("optimized", "optimized-initial"):
        compiler = ("acfbbb61540b6ecee4d404ca431998fe883140e2ef20d4b83b4445e852e133f9" if revision == "optimized" else
                    "48ab66509cc0eef3e1582f98caa7548ed0de8e51506423e007cfe96a7d24dc56")
        search = ("4110b3c3571697c39901381646c5a023316408d297ffa4a302ead4344eaf53ab",20636)
        walk = ("52782b580b598d79a18a6c9d34ba28098453bb539838741c8a1ab7647d078e91",29836)
    elif revision=="rotation":
        compiler = "d85a1afbf31c929c620f283740480ec62d14c0c54fd7e4b0e4d3cee2fd333e3a"
        search = ("72ab695add87ddd60e74035c9ccf7f32368aeca349a662baf4d8cc65bcaad646",21224)
        walk = ("64ece47a56f6e28335053346465d5e7fc3da1c988e7047e952183e0df5e5c4a2",30714)
    elif revision=="calls":
        compiler = "02cd13262591b4a0ce704c2f10bff1f8d30fe65e944202d552b3f167e270db51"
        search = ("fc18e64fe6386931d8f98a9506423d68e24ed2fc8971aac32faa16047a27981a",21244)
        walk = ("ff06c5509c045b4cb4ab49fe62a64e84e088ea804b757ae164e1c461005523fa",30806)
    elif revision=="registers":
        compiler = "b24523d2a95b88d20370ac03a26aa87ba5c42aaf6f28407a54de1ed8620ad6b8"
        search = ("fcdf3f8eb8f3a77df9f3f6b2be3595a99eb5dd6cc0af2a91878410da6726b09c",21356)
        walk = ("36545175a2d07d38a0ac7fde6ab7772567a4fa4ecae764b261228554312b0993",31038)
    else:
        compiler = ("1511a2cec9c42dc0c37ce6db7b758f1ae6abeb8cedb3876254ddf0ef555300ec" if ordered else
                    "c2ce46b3aeaea3793c54de94a0ef66f9f083b34c75fb3fa7e46aed1daf6dd529")
        search = ("cb236263610fbeb74674c8429b053d54c061818e1a9e38c4da8245b38362d9cd",21389)
        walk = ("6666dded56e5c26e98207e10103aab10e711c655c95ce36b88274eea07ffc363",31066)
    require(h["inputs"]["kern"] == compiler, "different compiler")
    for key in p.TOOLS:
        require(re.fullmatch("[a-f0-9]{64}", h["binaries"][key]), "bad binary ID")
        positive(h["sizes"][key])
        expected = previous["binaries"][key],previous["sizes"][key]
        if key == "lfind":
            expected = walk
        elif ordered and key == "lgrep":
            expected = search
        require((h["binaries"][key],h["sizes"][key]) == expected, "changed executable")
    inputs = GROUP_SOURCES | {"kern", "evaluation/blood/published.py","utilities/lfind.kn"}
    if ordered:
        inputs.add("evaluation/blood/ordered.py")
    if revision in OPTIMIZED_REVISIONS:
        inputs.add("evaluation/blood/optimized.py")
    if revision in POOL_COMPILERS:
        inputs.update({"native/task/pool-x86_64.s","evaluation/blood/pool.py","src/task.s",
                       "src/task_native.s","src/task_expr.s"})
    require(set(h["inputs"]) == inputs, "missing inputs")
    for name, expected in h["inputs"].items():
        if name=="kern":
            continue
        source = p.ROOT/name
        if name == "src/task_workers.s" and ordered and revision not in POOL_COMPILERS:
            source = PRIOR/source.name
        if name == "utilities/lfind.kn":
            if revision in POOL_COMPILERS:
                source = POOL_ARCHIVE/source.name
            elif revision == "frontier":
                source = PRIOR/source.name
            else:
                source = INITIAL_WALK if revision == 'frontier-initial' else ROOT_WALK
        if ordered and name == "utilities/lgrep.kn":
            source = POOL_ARCHIVE/source.name
        if ordered and revision is None and name == "native/task/workers-x86_64.s":
            source = GROUP_ARCHIVE.parent/"ordered"/source.name
        if not ordered and name in GROUP_SOURCES:
            source = GROUP_ARCHIVE/source.name
        if revision in POOL_COMPILERS and name.startswith(("src/", "native/")):
            actual = historical_assembly(revision)[name]
        elif ordered and revision is not None and name == "native/task/workers-x86_64.s":
            # The register through frontier builds share the archived
            # pool relay. The live template now also emits pipepool.
            actual = historical_assembly("pool")[name]
        else:
            actual = p.digest(source)
        require(actual==expected, "source changed: "+name)
    files = gzip.decompress(LIST.read_bytes())
    require(sha256(files).hexdigest()==h["filelist"] and len(files.splitlines())==p.CORPUS[1],
            "file list changed")
    return files.decode().splitlines()


def pair(a,b):
    return [dict(block=str(left["block"]), candidate=left["wall_ns"], baseline=right["wall_ns"],
                 first="candidate" if left["position"] < right["position"] else "baseline",
                 candidate_ok=True, baseline_ok=True)
            for left,right in zip(a["samples"],b["samples"],strict=True)]


def check_listing(files, result):
    # Reconstruct the expected path multiset directly from the corpus inventory.
    # Agreement among tools could otherwise preserve a shared omission.
    paths = sorted(name.encode() for name in files)
    require(result == [sha256(b"\n".join(paths)).hexdigest(), len(paths)], "wrong file inventory")


def observations(lines, ordered=False, revision=None):
    if ordered:
        require(lines[-1] == dict(complete=True,cases=8), "incomplete ordered comparison")
        lines = lines[:-1]
        serial = list(map(json.loads, RAW.read_bytes().splitlines()))[1:5]
    header,*cases = lines
    files = check_header(header, ordered, revision)
    reference = list(map(json.loads,REFERENCE.read_bytes().splitlines()))[1:]
    recipes = [*p.grep_cases(files),*p.find_cases()]
    cells = {}
    for key,case,ref,(label,_,commands) in zip(KEYS,cases,reference,recipes,strict=True):
        require(label==ref["case"]==case["case"], "different case")
        pairs = [("kern",peer) for peer in study.PEERS]
        if ordered or commands["kern"][0]=="/lfind":
            commands[SERIAL] = [commands["kern"][0],"-j1",*commands["kern"][1:]]
            pairs += [("kern",SERIAL),(SERIAL,"blood -j1"),(SERIAL,"rust -j1")]
        require(case["commands"]=={k:sha256(json.dumps(v).encode()).hexdigest()
                                   for k,v in commands.items()}, "invocation changed")
        study.validated(header,case,ref,commands.keys())
        sides = case["sides"]
        if key == "files":
            check_listing(files, sides["kern"]["output"])
        if ordered and key in KEYS[:4]:
            before = serial[KEYS.index(key)]["sides"]["kern"]
            hashes = {x["stdout_sha256"] for side in (before,sides["kern"],sides[SERIAL])
                      for x in side["samples"]}
            require(len(hashes)==1 and sides["kern"]["stable"] and sides[SERIAL]["stable"],
                    "inconsistent ordered stream")
        for name,side in sides.items():
            check_samples(side)
            if name!="kern" or (not ordered and key not in KEYS[4:]):
                require(all(s["processes"]==1 for s in side["tree_memory"]), "unexpected process")
        for left,right in pairs:
            cells[f"{key} / {left} / {right}"] = pair(sides[left],sides[right])
    return cells


def report(path=RAW, ordered=False, revision=None):
    raw = path.read_bytes()
    cells = observations(list(map(json.loads,raw.splitlines())),ordered,revision)
    return dict(scored=False,units="ns", samples_sha256=sha256(raw).hexdigest(),
                reference_sha256=p.digest(REFERENCE), **ratios(cells,tuple(cells),core=False))


def site(raw=RAW, intervals=INTERVALS, ordered=False, revision=None):
    require(report(raw,ordered,revision)==json.loads(intervals.read_bytes()), "worker statistics changed")
    header,*cases = map(json.loads, raw.read_bytes().splitlines())
    if ordered:
        cases.pop()
    buffer = io.StringIO()
    writer = csv.writer(buffer,lineterminator="\n")
    writer.writerow(["case","tool","wall_ms","cpu_ms","sampled_tree_pss_kib","sampled_tree_rss_kib",
                     "max_processes_seen","executable_bytes"])
    result = {}
    for i,(key,case) in enumerate(zip(KEYS,cases,strict=True)):
        rows = result[key] = {}
        for name,side in case["sides"].items():
            tool = {"kern":("lgrep","lfind"),"blood":("bgrep","bfd"),"rust":("rg","fd")}
            family = name.split()[0]
            command = tool[family][int(i >= (4 if family == "kern" else 5))]
            seen = max(s["processes"] for s in side["tree_memory"])
            # A snapshot of only the launcher misses the workers on very short runs.
            coverage = name!="kern" or (i<4 and not ordered) or seen>1
            pss,rss = (max(s[m+"_kib"] for s in side["tree_memory"]) if coverage else None
                       for m in ("pss","rss"))
            values = dict(wall=side["median_ms"],cpu=side["cpu_ms"],pss=pss,rss=rss,
                          processes=seen,bytes=header["sizes"][command])
            rows[TOOLS[name]] = values
            writer.writerow([key,TOOLS[name],*values.values()])
    return result, buffer.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",nargs="?",type=Path,default=RAW)
    group = parser.add_mutually_exclusive_group()
    for revision in REVISIONS:
        group.add_argument("--"+revision, action="store_const", const=revision, dest="revision")
    args = parser.parse_args()
    result = report(args.source, ordered=args.revision is not None, revision=args.revision)
    print(json.dumps(result,indent=2,allow_nan=False))
