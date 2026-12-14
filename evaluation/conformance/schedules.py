"""Check a finite, explicitly unordered stream without dropping per-worker order."""
from dataclasses import dataclass

from evaluation.contract import require
from . import Execution, IO, TRAP, Witness, literal

AUTH = (*IO, "--workers")


@dataclass(frozen=True)
class Schedule(Execution):
    # Four bytes per complete child write. The parent's exact stdout
    # follows every worker record and is empty when the join traps.
    lanes: tuple = ()
    auto_reap: bool = False


def replay(run, result):
    status, out, err = result
    require((status,err) == (run["status"],run["stderr"].encode("latin1")),
            "unexpected worker status or diagnostic")
    lanes = run["lanes"]
    counts = [0]*len(lanes)
    limit = 4*sum(map(len,lanes))
    require(len(lanes)>0 and len(out)>=limit and out[limit:]==run["stdout"].encode("latin1"),
            "missing records or invalid parent suffix")
    for i in range(0,limit,4):
        k = out[i]
        require(k<len(lanes) and counts[k]<len(lanes[k]), "unexpected or duplicate worker record")
        require(out[i:i+4].hex()==lanes[k][counts[k]], "changed record or out-of-order worker")
        counts[k] += 1
    require(counts==list(map(len,lanes)), "missing worker output")


def schedules(seed):
    for i, value in enumerate(literal(seed,"worker-outputs",20)):
        width = 2 + i%7
        turns = 2 + i//4
        salt = value % 167
        failed = int(i%2)
        src = f"""task {{
          var origin;
          buf record[4];
          proc job(id,n) {{
            record[0]=id;
            record[1]=n;
            origin=origin+id;
            var r=0;
            while r<{turns} {{
              record[2]=r;
              record[3]=(origin+3*r)%256;
              write(1,record,0,4);
              r=r+1;
            }}
            if id+1==n {{ return {failed}; }}
            return 0;
          }}
          proc main() {{
            origin={salt};
            let joined=workers({width},job);
            byte(1,origin);
            byte(1,record[1]);
            return joined;
          }}
        }}
"""
        lanes = tuple(tuple(bytes([k,width,r,(salt+k+3*r)%256]).hex() for r in range(turns))
                      for k in range(width))
        run = Schedule(status=failed,stdout=chr(salt)+"\x00",lanes=lanes)
        positive = Witness(src,AUTH,(run,)*3)
        kind = i%5
        if kind==0:
            rule = "missing-group-authority"
            negative = Witness(src,IO,diagnostic="E93")
        elif kind==1:
            rule = "nested-launch"
            other = src.replace("record[0]=id;", "let inner=workers(n,job);record[0]=id+inner;")
            negative = Witness(other,AUTH,diagnostic="E93")
        elif kind==2:
            rule = "invalid-group-bound"
            bad = (0,-1,17,2**63-1)[i//5]
            other = src.replace(f"workers({width},job)",f"workers({bad},job)")
            negative = Witness(other,AUTH,(Execution(status=2,stderr=TRAP),))
        else:
            reap = kind==4
            rule = "unobservable-join" if reap else "invalid-worker-result"
            other = src if reap else src.replace(f"return {failed}; }}",f"return {i+2}; }}")
            failure = Schedule(status=2,stderr=TRAP,lanes=lanes,auto_reap=reap)
            negative = Witness(other,AUTH,(failure,))
        yield f"{rule}-{i//5}",positive,negative
    yield from ordered(seed)


def ordered(seed):
    """Each lane emits a different number of bytes, using multiple writes."""
    for i, value in enumerate(literal(seed, "ordered-output", 12)):
        width = (2, 3, 5, 8, 12, 16)[i % 6]
        salt = value % 233
        rounds = 2 + i
        failed = i % 2
        src = f"""task {{
          var salt;
          proc job(index,width) {{
            salt=(salt+index)%256;
            var r=0;
            while r<index+{rounds} {{
              byte(1,(salt+r)%256);
              r=r+1;
            }}
            if index+1==width {{ return {failed}; }}
            return 0;
          }}
          proc main() {{
            salt={salt};
            let result=ordered({width},job);
            byte(1,salt);
            return result;
          }}
        }}
"""
        output = "".join(chr((salt+k+r)%256) for k in range(width) for r in range(k+rounds))
        run = Execution(stdout=output+chr(salt), status=failed)
        positive = Witness(src, AUTH, (run,)*3)
        if i%4==0:
            bad = Witness(src, IO, diagnostic="E93")
            rule = "authority"
        elif i%4==1:
            other = src.replace("job(index,width)", "job(index,width:u64)")
            bad = Witness(other.replace("==width", "==i64(width)"), AUTH, diagnostic="E94")
            rule = "signature"
        elif i%4==2:
            limit = (0, -1, 17)[i//4]
            other = src.replace(f"ordered({width},",f"ordered({limit},")
            bad = Witness(other, AUTH, (Execution(status=2, stderr=TRAP),))
            rule = "bound"
        else:
            status = (2, 49, 256)[i//4]
            other = src.replace(f"return {failed}; }}", f"return {status}; }}")
            bad = Witness(other, AUTH, (Execution(stdout=output, status=2, stderr=TRAP),))
            rule = "result"
        yield f"ordered-{rule}-{i//4}", positive, bad


FAMILIES = {"nondeterminism": schedules}
