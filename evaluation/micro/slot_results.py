"""Summarize program comparisons and retain disagreements with duplicate controls."""
import argparse
from collections import Counter
import csv
import io
import json

from . import scalar_slots as study, two_fields
from ..contract import require


def verdict(primary,controls,key,peer):
    call = primary["verdicts"][key+"/"+peer]
    if key.startswith("process/"):
        return call
    identical = [controls["verdicts"][key+"/"+n] for n in ("Same","Twin")]
    if identical!=["open","open"]:
        return "open"
    if peer=="Prior" and controls["outcomes"][key.split("/")[1]]!=call:
        return "open"
    return call


def table(reports):
    out = io.StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(("group","mode","case","peer","timed","identical_1","identical_2",
                     "control_1","control_2","result","ratio_1","low_1","high_1","ratio_2","low_2","high_2"))
    for group in study.GROUPS:
        main,copies = reports[group],reports[group+"-copies"]
        for mode,k in sorted(study.cases(group)):
            key = mode+"/"+k
            checks = [copies["verdicts"][key+"/"+n] for n in ("Same","Twin","Prior","Base")] \
                     if mode=="prepared" else [""]*4
            for name in two_fields.NAMES[1:]:
                pair = key+"/"+name
                timed = main["verdicts"][pair]
                result = verdict(main,copies,key,name)
                ratios = [f"{r[col]:.6f}" for r in main["measurements"][pair] for col in ("ratio","low","high")]
                control = checks if name=="Prior" else checks[:2]+["",""]
                writer.writerow((group,mode,k,name,timed,*control,result,*ratios))
    return out.getvalue()


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args = cli.parse_args()
    reports = json.loads((study.PUBLISHED/"programs.json").read_bytes())["reports"]
    text = table(reports)
    path = study.PUBLISHED/"comparisons.csv"
    if args.write:
        path.write_text(text)
    require(path.read_text()==text,"changed comparison table")
    print(Counter((r["mode"],r["peer"],r["result"]) for r in csv.DictReader(io.StringIO(text))))
