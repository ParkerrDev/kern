"""Check compact x86 constant masks against the original and frame profiles."""
from pathlib import Path
import tempfile

from call_registers import replay_model
from loop_registers import HIGH, LOW, compile_pair, execute, require

MASKS = (-2147483649,-2147483648,-129,-128,-127,-1,0,1,48,127,128,129,254,255,256,65534,
         65535,65536,2147483647,2147483648,4294967295,4294967296,HIGH)
PATTERNS = {
    -129:"48257fffffff", -128:"4883e080", -1:"4883e0ff", 0:"31c0", 1:"83e001", 48:"83e030",
    127:"83e07f", 128:"2580000000",255:"0fb6c0",65535:"0fb7c0",2147483647:"25ffffff7f",
}


def source(mask,unsigned):
    values = (0,1,127,128,255,256,65535,65536,2**31,2**32+1,HIGH)
    values += (2**63,2**64-1) if unsigned else (LOW,LOW+1,-1,-129)
    tag,suffix = (":u64","u") if unsigned else ("","")
    body = "".join(f"number(1,f({x}{suffix}));byte(1,10);" for x in values)
    # The call must still happen exactly once even when the mask is zero.
    src = ("task { proc touch(x"+tag+")"+tag+"{byte(1,46);return x;}"
           "proc f(x"+tag+")"+tag+"{return bit(touch(x),"+str(mask)+suffix+");}"
           "proc main(){"+body+"return 0;} }")
    return src,"".join(f".{x&mask}\n" for x in values).encode()


def check(work):
    replay_model(work,"MaskImmediate",{
        "propext, Classical.choice, Quot.sound":"positive small negative lowByte lowWord",
        "propext, Quot.sound":"zero",
    })
    for unsigned in (False,True):
        for mask in MASKS:
            if unsigned and mask<0:
                continue
            src,reply = source(mask,unsigned)
            images = compile_pair(work,"x86_64",src,profiles=True)
            execute(images,[],reply)
            if mask in PATTERNS:
                # Bracket the mask between argument cleanup and return.
                # AND EAX,imm32 also occurs inside the longer RAX form.
                pattern = bytes.fromhex("4881c408000000"+PATTERNS[mask]+"c9c3")
                require(pattern in images[-1].read_bytes(),(unsigned,mask,pattern.hex()))
    for expr in ("bit(1/0,0)","bit(9223372036854775807+1,0)","bit(shr(1,64),0)"):
        body = "task {proc main(){number(1,"+expr+");return 0;}}"
        execute(compile_pair(work,"x86_64",body,profiles=True),[],None)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
