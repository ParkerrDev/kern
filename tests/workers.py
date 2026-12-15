"""Check the bounded task group and real directory partitions on both Linux targets."""
from collections import Counter
import json
import os
from pathlib import Path
import resource
import select
import shutil
import signal
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (("x86_64", []), ("aarch64", ["qemu-aarch64-static"]))
AUTH = ("--io", "--workers")
TRAP = b"kern: task failed (I/O, range or overflow)\n"


def program(width="4", job="return (i+1)/n;", result="return workers(4,job);"):
    return ("task {proc job(i,n){"+job+"} proc main(){"+
            result.replace("workers(4,", "workers("+width+",")+"}}")


class Workers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/"build")
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def build(self, text, target, options=AUTH, error=None, compiler=ROOT/"kern-cross"):
        source = self.work/"program.kn"
        binary = self.work/"program"
        source.write_text(text+"\n")
        binary.write_bytes(b"prior")
        arch, prefix = target
        p = subprocess.run([compiler,"--json","build",source,"--target",arch,
                            *options,"-o",binary],capture_output=True,timeout=10)
        if error:
            self.assertEqual(p.returncode,1,(arch,text,p.stderr))
            self.assertEqual(json.loads(p.stderr)["code"],error,(arch,text,p.stderr))
            self.assertEqual(binary.read_bytes(),b"prior")
        else:
            self.assertEqual(p.returncode,0,(arch,text,p.stderr))
        return [*prefix,binary]

    def check(self, args, status=0, err=b"", **kw):
        kw.setdefault("stdout",subprocess.PIPE)
        p = subprocess.run(args,stderr=subprocess.PIPE,timeout=12,**kw)
        self.assertEqual((p.returncode,p.stderr),(status,err),(args,p.stderr))
        return p.stdout

    def test_policy(self):
        valid = program()
        for target in TARGETS:
            for source,opts,code in [
                (valid,("--io",),"E93"), (valid,("--workers",),"E93"),
                (valid,(*AUTH,"--workers"),"E93"), (valid,(*AUTH,"--net"),"E93"),
                (valid,(*AUTH,"--parallel"),"E81"), (valid,(*AUTH,"--raw"),"E70"),
                ("task {proc main(){return 1;}}",AUTH,"E93"),
                (valid.replace("proc main()", "proc other()"),AUTH,"E93"),
                ("task {proc f(i){return i;}proc main(){return workers(2,f);}}",AUTH,"E94"),
                ("task {proc f(i,n:u64){return i+i64(n);}proc main(){return workers(2,f);}}",AUTH,"E94"),
                ("task {proc f(i,n):u64{return u64(i+n);}proc main(){return workers(2,f);}}",AUTH,"E94"),
                ("task {var f;proc main(){return workers(2,f);}}",AUTH,"E94"),
                ("fn f(i,n)=0+i+n task {proc main(){return workers(2,f);}}",AUTH,"E94"),
                (program("4u"),AUTH,"E10"), (program("true"),AUTH,"E10"),
                (valid.replace("4,job","4,main"),AUTH,"E17"),
            ]:
                self.build(source,target,opts,code)
                self.build(source.replace("workers(","ordered("),target,opts,code)
            for outer in ("workers","ordered"):
                src = program(job="return i+ordered(n,job);").replace("workers(4,",outer+"(4,")
                self.build(src,target,AUTH,"E93")

    def test_isolation_and_records(self):
        src = """task {
          buf record[4096]; var counter;
          proc job(i,n) {
            counter=counter+1;
            if counter!=8 || n!=16 || i<0 || i>=n { return 1; }
            var x=0;
            while x<4096 { record[x]=i; x=x+1; }
            var rep=0;
            while rep<6 { write(1,record,0,4096); rep=rep+1; }
            return 0;
          }
          proc main(){
            counter=7;
            record[0]=123;
            let joined=workers(16,job);
            if counter!=7 || record[0]!=123 { return 3; }
            return joined;
          }
        }"""
        for target in TARGETS:
            cmd = self.build(src,target)
            out = self.check(cmd)
            self.assertEqual(Counter(out[i:i+4096] for i in range(0,len(out),4096)),
                             Counter({bytes([i])*4096:6 for i in range(16)}))
            with open("/dev/full","wb") as sink:
                p = subprocess.run(cmd,stdout=sink,stderr=subprocess.PIPE,timeout=12)
                self.assertEqual(p.returncode,2)
                self.assertTrue(p.stderr and p.stderr.replace(TRAP,b"")==b"")

    def test_status(self):
        for target in TARGETS:
            for bad in ("0","17","-1","-9223372036854775808","9223372036854775807"):
                self.assertEqual(self.check(self.build(program(bad),target),2,TRAP),b"")
            for width in ("1","2","5","16"):
                self.check(self.build(program(width),target),1)
            for value in ("2","-1","256","48","49"):
                self.check(self.build(program(job="if i+1==n { return "+value+"; } return 0;"),target),2,TRAP)
            # An internal failure must not collide with a normal 0 or 1.
            command = self.build(program(job="return i/(n-i-1);"),target)
            self.check(command,2,TRAP*2)

    def test_release(self):
        src = program(job="byte(1,65+i); return i/n;",
                      result="""var x=0; while x<12 {
                        let r=workers(4,job);
                        if r<0 { return 3; }
                        if r!=0 { return 4; }
                        x=x+1;
                      } return 0;""")
        limit = lambda n: lambda: resource.setrlimit(resource.RLIMIT_NOFILE,(n,n))
        for target in TARGETS:
            cmd = self.build(src,target)
            out = self.check(cmd,preexec_fn=limit(12))
            self.assertEqual(len(out),48)
            for i in range(0,48,4):
                self.assertEqual(sorted(out[i:i+4]),list(b"ABCD"))
        native = self.build(src,TARGETS[0])
        for width in (4,5,6):
            self.assertEqual(self.check(native,3,preexec_fn=limit(width)),b"")
        if os.geteuid() != 0:
            denied = lambda: resource.setrlimit(resource.RLIMIT_NPROC,(0,0))
            self.assertEqual(self.check(native,3,preexec_fn=denied),b"")
        self.check(native,2,TRAP,preexec_fn=lambda:signal.signal(signal.SIGCHLD,signal.SIG_IGN))

    def test_partial_group(self):
        # Model a failed third clone in an isolated compiler build. Both
        # children must receive the actual width, and neither may be retried.
        for directory in ("src","native"):
            shutil.copytree(ROOT/directory,self.work/directory)
        shutil.copyfile(ROOT/"Makefile",self.work/"Makefile")
        for arch,clone,branch in (
                ("x86_64","mov eax,56\n    syscall",
                 "cmp r12d,2\n    jne 9f\n    mov rax,-11\n    jmp 8f\n9:  mov eax,56\n    syscall\n8:"),
                ("aarch64","mov x8,#220\n    svc #0",
                 "cmp x9,#2\n    b.ne 9f\n    mov x0,#-11\n    b 8f\n9:  mov x8,#220\n    svc #0\n8:")):
            path = self.work/f"native/task/workers-{arch}.s"
            src = path.read_text()
            self.assertEqual(src.count(clone),1)
            path.write_text(src.replace(clone,branch))
        subprocess.run(["make","kern-cross"],cwd=self.work,check=True,timeout=30,stdout=subprocess.PIPE)
        src = program(job="byte(1,65+i); if n!=2 { return 1; } return 0;")
        for target in TARGETS:
            command = self.build(src,target,compiler=self.work/"kern-cross")
            self.assertEqual(sorted(self.check(command)),list(b"AB"))
            command = self.build(src.replace("workers(","ordered("),target,compiler=self.work/"kern-cross")
            self.assertEqual(self.check(command),b"AB")
            captured = src.replace("task {","task {buf b[2];").replace(
                "return workers(4,job);","let size=ordered(4,job,b); write(1,b,0,size); return 0;")
            command = self.build(captured,target,compiler=self.work/"kern-cross")
            self.assertEqual(self.check(command),b"AB")
            reduction = program(job="return n*100+i;", result="number(1,sumjobs(4,job)); return 0;")
            command = self.build(reduction,target,compiler=self.work/"kern-cross")
            self.assertEqual(self.check(command),b"401")
            parcels = (ROOT/"examples/pool.kn").read_text().replace(
                "var origin=i;", "if width!=2 {return 1;} var origin=i;")
            command = self.build(parcels,target,compiler=self.work/"kern-cross")
            data = self.check(command)
            self.assertEqual(len(data),16*128*67)
            self.assertEqual(sorted((data[j],data[j+1]) for j in range(0,len(data),67)),
                             [(i,k) for i in range(16) for k in range(128)])
            command = self.build(parcels.replace("pool(", "pipepool("),target,compiler=self.work/"kern-cross")
            self.assertEqual(Counter(self.check(command)[::67]),Counter({i:128 for i in range(16)}))

    def test_capture(self):
        # Each stream exceeds pipe capacity. The last stream ends exactly
        # at the destination boundary. Repeating checks stack cleanup.
        src = """task {
          buf data[262145]; buf result[786435];
          proc job(i,n) {
            data[0]=65+i;
            data[262144]=48+n;
            write(1,data,0,262145);
            return 0;
          }
          proc main() {
            var k=0;
            while k<3 {
              borrow var dst=result {
                let count=ordered(2+k/3+1,job,dst);
                if count!=786435 { return 1; }
              }
              k=k+1;
            }
            write(1,result,0,786435);
            return 0;
          }
        }"""
        expected = b"".join(bytes([65+i])+bytes(262143)+b"3" for i in range(3))
        for target in TARGETS:
            for flags in (AUTH,(*AUTH,"--opt")):
                self.assertEqual(self.check(self.build(src,target,flags)),expected)
                short = src.replace("result[786435]", "result[786434]")
                self.assertEqual(self.check(self.build(short,target,flags),2,TRAP),b"")
                for code in ("1", "2", "-1"):
                    bad = src.replace("return 0;", "return "+code+";", 1)
                    self.assertEqual(self.check(self.build(bad,target,flags),2,TRAP),b"")
            self.build(src.replace("borrow var","borrow"),target,AUTH,"E97")
            self.build(src.replace("job,dst","job,result"),target,AUTH,"E96")
            self.build(src.replace("buf result","words result"),target,AUTH,"E74")

    def test_capture_edges(self):
        src = """task {
          buf dst[2];
          proc job(i,n) { if i+1==n { byte(1,65); } return 0; }
          proc main() {
            dst[1]=66;
            let count=ordered(2,job,dst);
            number(1,count);
            write(1,dst,0,2);
            return 0;
          }
        }"""
        for target in TARGETS:
            self.assertEqual(self.check(self.build(src,target)),b"1AB")
            empty = src.replace("byte(1,65);","return 0;")
            self.assertEqual(self.check(self.build(empty,target)),b"0\x00B")
            full = src.replace("if i+1==n","if i<n").replace("byte(1,65);","write(1,dst,0,2);")
            self.assertEqual(self.check(self.build(full,target),2,TRAP),b"")
            for n in ("0", "17"):
                invalid = src.replace("ordered(2", "ordered("+n)
                self.assertEqual(self.check(self.build(invalid,target),2,TRAP),b"")
        cmd = self.build(src,TARGETS[0])
        limit = lambda: resource.setrlimit(resource.RLIMIT_NOFILE,(5,5))
        self.assertEqual(self.check(cmd,preexec_fn=limit),b"-1\x00B")

    def test_ordered(self):
        src = """task {
          buf chunk[32769];
          proc job(i,n) {
            var j=0;
            while j<len(chunk) { chunk[j]=65+i; j=j+1; }
            var r=0;
            while r<11 { write(1,chunk,0,len(chunk)); r=r+1; }
            return (i+1)/n;
          }
          proc main() {
            let answer=ordered(7,job);
            byte(1,33);
            return answer;
          }
        }"""
        want = b"".join(bytes([i+65])*(32769*11) for i in range(7))+b"!"
        for target in TARGETS:
            command = self.build(src,target)
            self.assertEqual(self.check(command,1),want)
            path = self.work/"received"
            path.write_bytes(b"prior")
            with path.open("ab") as sink:
                self.check(command,1,stdout=sink)
            self.assertEqual(path.read_bytes(),b"prior"+want)
            with open("/dev/full","wb") as sink:
                proc = subprocess.run(command,stdout=sink,stderr=subprocess.PIPE,timeout=12)
                self.assertEqual(proc.returncode,2)
                self.assertTrue(proc.stderr and not proc.stderr.replace(TRAP,b""))

    def test_ordered_join(self):
        for target in TARGETS:
            for value in ("-1","2","256","48"):
                src = program(job="byte(1,65+i); if i==1 { return "+value+"; } return i/n;")
                cmd = self.build(src.replace("workers(","ordered("),target)
                # A failed child can publish its own bytes. No later slice
                # is forwarded after the unsuccessful join.
                self.assertEqual(self.check(cmd,2,TRAP),b"AB")
            for width in ("0","17","-1"):
                cmd = self.build(program(width).replace("workers(","ordered("),target)
                self.assertEqual(self.check(cmd,2,TRAP),b"")
        src = program("16",job="byte(1,65+i); return i/n;",
                      result="""var i=0; while i<10 {
                        let r=workers(4,job);
                        if r<0 { return 3; }
                        byte(1,10); i=i+1;
                      } return 0;""")
        cmd = self.build(src.replace("workers(","ordered("),TARGETS[0])
        # Two gate fds, one output pair, then one retained reader per child.
        for limit in range(4,18):
            status = 3 if limit<7 else 0
            output = self.check(cmd,status,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_NOFILE,(limit,limit)))
            expected = b"" if status else (bytes(range(65,65+limit-6))+b"\n")*10
            self.assertEqual(output,expected)

    def test_later_writers_after_invalid_result(self):
        # Each subsequent stream exceeds even a grown pipe. Closing
        # the reader early would make those children report EPIPE.
        src = """task {
  buf data[32768];
  proc job(i,n) {
    if i==0 { byte(1,65); return 2; }
    var j=0;
    while j<32 {
      write(1,data,0,len(data));
      j=j+1;
    }
    return i/n;
  }
  proc main() { return ordered(4,job); }
}
"""
        for target in TARGETS:
            cmd = self.build(src,target)
            self.assertEqual(self.check(cmd,2,TRAP),b"A")

    def test_killed_child(self):
        self.check_killed_child("workers(4,job)", b"ABCD", 4)
        self.check_killed_child("sumjobs(4,job)", b"ABCD", 4)

    def test_killed_ordered_child(self):
        # Seeing B means the first child has already been drained and
        # reaped. Only the second child is blocked on the input pipe.
        self.check_killed_child("ordered(2,job)", b"AB", 1)

    def check_killed_child(self, call, expected, live):
        src = """task {
          buf data[1];
          proc job(i,n) {
            byte(1,65+i);
            if n==2 && i==0 { return 0; }
            return read(0,data,0,1)/n;
          }
          proc main() { return CALL; }
        }""".replace("CALL",call)
        cmd = self.build(src,TARGETS[0])
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
            try:
                ready = b""
                for _ in expected:
                    self.assertTrue(select.select([p.stdout],[],[],5)[0])
                    ready += os.read(p.stdout.fileno(),1)
                self.assertEqual(sorted(ready) if live>1 else list(ready),list(expected))
                children = Path(f"/proc/{p.pid}/task/{p.pid}/children")
                ids = children.read_text().split()
                self.assertEqual(len(ids),live)
                fd = os.pidfd_open(int(ids[0]))
                try:
                    self.assertIn(ids[0],children.read_text().split())
                    signal.pidfd_send_signal(fd,signal.SIGKILL)
                finally:
                    os.close(fd)
                self.assertEqual(p.communicate(timeout=5),(b"",TRAP))
                self.assertEqual(p.returncode,2)
            finally:
                if p.poll() is None:
                    p.kill()

    def test_directory_slices(self):
        root = self.work/"r"
        root.mkdir()
        paths = [b"r"]
        for i in range(23):
            path = root/str(i)
            path.mkdir()
            paths.append(os.fsencode(path.relative_to(self.work)))
            original = path/"a"
            original.touch()
            names = [b"a", b"\xff\n", b"duplicate", b"link", b"z"*240]
            for name in names[1:]:
                file = path/os.fsdecode(name)
                if name==b"link":
                    file.symlink_to("..")
                else:
                    os.link(original,file)
            paths.extend(os.fsencode(path.relative_to(self.work))+b"/"+s for s in names)
        for target,prefix in TARGETS:
            cmd = [*prefix,ROOT/"build"/("lfind" if not prefix else "lfind.arm")]
            for n in range(1,17):
                out = self.check([*cmd,"-j"+str(n),"r","r","-print0"],cwd=self.work)
                self.assertEqual(Counter(out.split(b"\0")),Counter(paths*2+[b""]))
            out = self.check([*cmd,"r","-mindepth","1","-type","f","-print0"],cwd=self.work)
            self.assertEqual(Counter(out.split(b"\0")),Counter([s for s in paths if
                             s.count(b"/")==2 and not s.endswith(b"/link")]+[b""]))
            out = self.check([*cmd,"r","missing","r","-print0"],1,
                             b"lfind: cannot inspect path\nmissing: 2\n",cwd=self.work)
            self.assertEqual(Counter(out.split(b"\0")),Counter(paths*2+[b""]))
            for bad in ("-j","-j0","-j17","-j+1","-jx"):
                p = subprocess.run([*cmd,bad,"r"],cwd=self.work,capture_output=True,timeout=10)
                self.assertTrue(p.returncode==2 and p.stderr and not p.stdout)
        cmd = [ROOT/"build/lfind","r","-print0"]
        for n in (4,5,6,7,8):
            out = self.check(cmd,cwd=self.work,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_NOFILE,(n,n)))
            self.assertEqual(Counter(out.split(b"\0")),Counter(paths+[b""]))


if __name__ == "__main__":
    unittest.main()
