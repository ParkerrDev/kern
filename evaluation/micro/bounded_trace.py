"""Check the only changed instruction and trace the actual feature probes."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import bounded_search as study, digest, images, scan_batch, scan_checks
from ..contract import require


def extract(tmp,program,root,count,prior):
    text = (root/"native/task/runtime.s").read_text()
    marker = ".macro tx_advance site"
    text = images.insert(text,marker,".equ TX_SHORT_TASK,1\n"+marker)
    limit = 8192 if prior else study.LIMITS[count]+1
    text = images.insert(text,"    cmp rcx,8192-128","    cmp rcx,%d-128"%limit)
    path = tmp/"source.s"
    path.write_text(text)
    info = scan_batch.extract(tmp,path,"scan",program,private=True)
    code = (tmp/"scan.bin").read_bytes()
    operand = b"\x48\x81\xf9"+(limit-128).to_bytes(4,"little")
    require(code.count(operand)==1,"ambiguous length comparison")
    offset = program.index(code)
    return dict(**info,offset=offset,limit=limit,immediate=offset+code.index(operand)+3),code


def compare(tmp,folder,prior,count,pins):
    result = {}
    for name,root in (("Kern",images.PROJECT),("Prior",prior)):
        path = folder/name
        expected = (path/"program").read_bytes()
        require(digest(expected)==pins[name]["image"],"wrong executable")
        rebuilt = tmp/"rebuilt"
        subprocess.run([root/"slop-cross","build",path/"kernels.kn",*images.KERN,"-o",rebuilt],
                       check=True,timeout=20)
        require(rebuilt.read_bytes()==expected,"rebuild differs")
        result[name],_ = extract(tmp,expected,root,count,name=="Prior")
    pos = result["Kern"]["immediate"]
    require(pos==result["Prior"]["immediate"],"search limit moved")
    a,b = ((folder/name/"program").read_bytes() for name in ("Kern","Prior"))
    require(a[:pos]==b[:pos] and a[pos+4:-4]==b[pos+4:-4] and a[-4:]!=b[-4:],
            "unexpected change outside the length operand and seal")
    return result


def trace(work,prior,folder):
    emulator = shutil.which("qemu-x86_64-static") or shutil.which("qemu-x86_64")
    archive = json.loads((folder/"programs.json").read_bytes())["reports"]
    report = {"emulator":digest(Path(emulator).read_bytes())}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for count in study.LIMITS:
            pins = archive[str(count)]["inputs"]["programs"]
            for mode in images.MODES:
                root = work/str(count)/mode
                pair = compare(Path(tmp),root,prior,count,
                               {k:pins[mode+"/"+k] for k in ("Kern","Prior")})
                report[f"{count}/{mode}"] = pair
                if mode!="process":
                    continue
                for name,info in pair.items():
                    path = root/name/"program"
                    image = path.read_bytes()
                    sites = info["sites"] = {}
                    for (m,key),(request,answer) in study.programs(count).items():
                        if m!=mode:
                            continue
                        pcs = scan_checks.executed(emulator,path,request,answer,Path(tmp)/"trace")
                        require(pcs[info["offset"]]==count,"wrong number of searches")
                        sites[key] = {k:[hex(i) for i in sorted(pcs) if image.startswith(op,i)
                                         for _ in range(pcs[i])]
                                      for k,op in (("cpuid",b"\x0f\xa2"),("xgetbv",b"\x0f\x01\xd0"))}
    path = folder/"trace.json"
    if path.exists():
        require(json.loads(path.read_bytes())==report,"different instruction trace")
    else:
        path.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work",required=True,type=Path)
    cli.add_argument("--prior",required=True,type=Path)
    cli.add_argument("--archive",type=Path,default=study.PUBLISHED)
    args = cli.parse_args()
    trace(args.work.resolve(),args.prior.resolve(),args.archive)
