"""Compare observed RSS changes to a page model of the pinned output buffers."""
from . import marker_memory as memory
from .oracle import HEADER
from ..contract import require


def reply_pages(peer,left,right,length):
    # Page offsets in the two prepared executable sets. An input
    # reaching the same page can make the first output page resident
    # before the ready marker. The one-byte status follows the done marker.
    cap = 1 << 20
    offset,resident = {
        "Kern": (16,right+16>cap),
        "Prior": (16,right+16>cap),
        "GCC": (160,left+144>cap),
        "Clang": (176,left+right+HEADER.size+112>2*cap),
        "Rust": (16,True),
    }[peer]
    require(length>0,"expected a nonempty reply")
    return (offset+length+4095)//4096-int(resident)


def verify(runs):
    checked = 0
    for name,study in memory.STUDIES.items():
        cases = {}
        for (mode,key),(vector,reply) in study.programs().items():
            if mode!="prepared":
                continue
            _,_,_,left,right,_ = HEADER.unpack_from(vector.packet)
            cases[key] = left,right,len(reply)-1
        for run in runs:
            for key,order,snapshots in run["rows"][name]:
                for peer,(ready,done) in zip(order,snapshots,strict=True):
                    delta = done[0]-ready[0]
                    expected = 4*reply_pages(peer,*cases[key])
                    require(delta==expected,f"RSS mismatch for {name}/{key}/{peer}")
                    checked += 1
    return checked


def growth(runs):
    # Subtract within a process before taking the median. Preserve
    # the original snapshots for the endpoint comparisons.
    changes = []
    for run in runs:
        rows = {}
        for study,blocks in run["rows"].items():
            rows[study] = []
            for key,order,snapshots in blocks:
                values = [[[b-a for a,b in zip(ready,done,strict=True)]] for ready,done in snapshots]
                rows[study].append([key,order,values])
        changes.append(dict(rows=rows))
    return changes


if __name__=="__main__":
    source = memory.load(memory.HISTORY/"memory.xz")
    print(verify(source),"RSS changes matched the page model")
    changes = growth(source)
    for fields in (False,True):
        for name in memory.two_fields.NAMES[1:]:
            print("fields" if fields else "records",name,
                  *[memory.comparison(changes,name,0,i,fields) for i in range(3)])
