"""Check real packet copies, rejected operations, group closure and worker failure."""
from collections import Counter
import resource
import select
import shutil
import subprocess
import unittest

import workers
from call_registers import replay_model

PROFILES = (workers.AUTH, (*workers.AUTH, "--opt"))
TASK = """task {
  buf msg[8193];
  proc job(i,n) {
    msg[0]=65+i;
    if offer(msg,1)!=1 { return 1; }
    msg[0]=0;
    if poll(msg)!=1 || msg[0]!=65 { return 1; }
    return i/n;
  }
  proc main() { return pool(1,job); }
}"""


class Pool(unittest.TestCase):
    setUp = workers.Workers.setUp
    build = workers.Workers.build
    check = workers.Workers.check

    def test_model(self):
        replay_model(self.work,"Pool",{
            "":"writer_only reader_only claim_exact fits_receiver",
            "propext":"capacity_preserved split_reads chunk_result transfer_result",
            "propext, Quot.sound":"balance no_loss same_multiplicity header_inside headers_separate "
                                  "packets_separate within_map job_fits transfer_bounds packet_roundtrip copy_offsets",
        })

    def test_policy(self):
        cases = (
            ("pool(1,", "workers(1,", "E93"),
            ("pool(1,", "ordered(1,", "E93"),
            ("offer(msg,1)", "1", "E93"),
            ("poll(msg)", "1", "E93"),
            ("return i/n;", "return i+pool(n,job);", "E93"),
            ("pool(1,", "pool(true,", "E10"),
            ("offer(msg,1)", "offer(msg,1u)", "E10"),
            ("8193", "8191", "E75"),
            ("buf msg", "words msg", "E74"),
            ("msg[0]=0;", "borrow view=msg { number(1,poll(view)); }", "E97"),
            ("msg[0]=0;", "borrow var view=msg { number(1,offer(msg,view[0])); }", "E96"),
            ("return pool(1,job);", "borrow view=msg { number(1,view[0]+pool(1,job)); } return 0;", "E98"),
        )
        for target in workers.TARGETS:
            self.build(TASK,target,("--io",),"E93")
            for left,right,code in cases:
                self.assertEqual(TASK.count(left),1)
                self.build(TASK.replace(left,right),target,error=code)

    def test_size_and_drain(self):
        for target in workers.TARGETS:
            for opts in PROFILES:
                for left,right in (("pool(1,", "pool(0,"), ("pool(1,","pool(17,"),
                                   ("offer(msg,1)", "offer(msg,0)"), ("offer(msg,1)", "offer(msg,-1)"),
                                   ("offer(msg,1)", "offer(msg,8193)"),
                                   ("msg[0]=0;", "if i<n {return 0;} msg[0]=0;")):
                    # An invalid length traps the child and then its parent.
                    count = 2 if left.startswith("offer") else 1
                    self.check(self.build(TASK.replace(left,right),target,opts),2,workers.TRAP*count)
                short = TASK.replace("buf msg[8193];","buf msg[8193]; buf small[1];")
                short = short.replace("offer(msg,1)", "offer(small,2)")
                self.check(self.build(short,target,opts),2,workers.TRAP*2)
                short = short.replace("offer(small,2)", "offer(small,1)").replace("msg[0]!=65","msg[0]!=0")
                self.check(self.build(short,target,opts))

    def test_snapshot_and_fresh_group(self):
        source = """task {
  buf msg[8192];
  proc job(i,n) {
    var j=0;
    while j<16 {
      msg[0]=j;
      msg[8191]=255-j;
      borrow view=msg { if offer(view,len(view))!=1 { return 1; } }
      j=j+1;
    }
    if offer(msg,1)!=0 {return 1;}
    j=0;
    while j<16 {
      borrow var outbox=msg {
        if poll(outbox)!=8192 { return 1; }
        byte(1,outbox[0]);
        byte(1,outbox[8191]);
      }
      j=j+1;
    }
    if poll(msg)!=0 { return 1; }
    return i/n;
  }
  proc main() {
    msg[0]=7;
    var j=0;
    while j<4 {
      if offer(msg,1)!=0 || poll(msg)!=0 { return 1; }
      if pool(1,job)!=0 || msg[0]!=7 {return 1;}
      j=j+1;
    }
    return 0;
  }
}"""
        for target in workers.TARGETS:
            for opts in PROFILES:
                out = self.check(self.build(source,target,opts))
                self.assertEqual(len(out),128)
                for i in range(0,len(out),32):
                    self.assertEqual(sorted(zip(out[i:i+32:2],out[i+1:i+32:2])),
                                     [(j,255-j) for j in range(16)])

    def test_handoff(self):
        # The producer writes R only after publication. Only a different
        # process can consume the packet. The harness then releases stdin.
        source = """task {
  buf data[8192];
  proc job(i,n) {
    if n!=2 { return 1; }
    if i==0 {
      var j=0;
      while j<8192 {data[j]=j%253; j=j+1;}
      if offer(data,8191)!=1 { return 1; }
      data[0]=99;
      byte(1,82);
    } else {
      data[8191]=254;
      if read(0,data,0,1)!=1 {return 1;}
      if poll(data)!=8191 {return 1;}
      write(1,data,0,8192);
    }
    return 0;
  }
  proc main() {return pool(2,job);}
}"""
        for target in workers.TARGETS:
            for opts in PROFILES:
                args = self.build(source,target,opts)
                with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
                    try:
                        self.assertTrue(select.select([p.stdout],[],[],8)[0])
                        self.assertEqual(p.stdout.read(1),b"R")
                        data,err = p.communicate(b"x",timeout=8)
                        self.assertEqual((p.returncode,err),(0,b""))
                        self.assertEqual(data,bytes(i%253 for i in range(8191))+bytes([254]))
                    finally:
                        if p.poll() is None:
                            p.kill()

    def test_every_length(self):
        # Each successive packet changes its final byte. The receiver
        # must preserve the sentinel immediately beyond the copied slice.
        source = """task {
  buf original[8192];
  buf received[8193];
  proc job(i,width) {
    var n=0;
    while n<8192 {
      original[n]=n%251;
      n=n+1;
    }
    while n>0 {
      original[n-1]=252;
      received[n]=253;
      received[n-1]=254;
      if offer(original,n)!=1 { return 1; }
      original[n-1]=255;
      if poll(received)!=n { return 1; }
      original[n-1]=252;
      if received[n]!=253 || findbytes(received,0,n,original,0,n)!=0 { return 1; }
      n=n-1;
    }
    return i/width;
  }
  proc main() { return pool(1,job); }
}"""
        for target in workers.TARGETS:
            for opts in PROFILES:
                self.check(self.build(source,target,opts))

    def test_contention(self):
        # An offer that could not claim a slot stays local. Both paths
        # export a complete record, with independent checks on every byte.
        source = (workers.ROOT/"examples/pool.kn").read_text()
        for target in workers.TARGETS:
            for opts in PROFILES:
                cmd = self.build(source,target,opts)
                for _ in range(3):
                    out = self.check(cmd)
                    self.assertEqual(len(out),16*128*67)
                    records = Counter(out[i:i+67] for i in range(0,len(out),67))
                    self.assertEqual(records,Counter(bytes([i,j])+bytes((i+j+k)%251 for k in range(65))
                                                     for i in range(16) for j in range(128)))

    def test_unavailable(self):
        text = TASK.replace("return pool(1,job);","if pool(1,job)==-1 {return 3;} return 0;")
        native = self.build(text,workers.TARGETS[0])
        self.check(native,3,preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_NOFILE,(4,4)))

    def inject(self, changes):
        for folder in ("src","native"):
            shutil.copytree(workers.ROOT/folder,self.work/folder)
        shutil.copyfile(workers.ROOT/"Makefile",self.work/"Makefile")
        for arch,(before,after) in changes.items():
            path = self.work/f"native/task/pool-{arch}.s"
            code = path.read_text()
            self.assertEqual(code.count(before),1)
            path.write_text(code.replace(before,after))
        subprocess.run(["make","kern-cross"],cwd=self.work,check=True,capture_output=True,timeout=30)
        return self.work/"kern-cross"

    def interrupt(self, x86_claim, arm_claim):
        # Exit with the worker wrapper's success status between claiming
        # the header and copying the first byte. The parent must catch it.
        compiler = self.inject({
            "x86_64": (x86_claim,"    mov edi,48\n    mov eax,60\n    syscall"),
            "aarch64": (arm_claim,"    mov x0,#48\n    mov x8,#93\n    svc #0"),
        })
        for target in workers.TARGETS:
            for opts in PROFILES:
                self.check(self.build(TASK,target,opts,compiler=compiler),2,workers.TRAP)

    def test_interrupted_publication(self):
        self.interrupt("    mov rsi,rdi","    pool_copy\n    stlr w2,[x3]")

    def test_interrupted_receipt(self):
        self.interrupt("    mov rsi,r10","    pool_copy\n    stlr wzr,[x3]")

    def test_mapping_failure(self):
        # Zero length makes Linux reject the anonymous mapping. Neither
        # the callback nor a group cleanup may run on this path.
        compiler = self.inject({
            "x86_64": ("    mov esi,135168\n    mov edx,3","    xor esi,esi\n    mov edx,3"),
            "aarch64": ("    mov x1,#33\n    lsl x1,x1,#12\n    mov x2,#3","    mov x1,#0\n    mov x2,#3"),
        })
        task = TASK.replace("msg[0]=65+i;", "byte(1,88); msg[0]=65+i;").replace(
            "return pool(1,job);","if pool(1,job)==-1 {return 3;} return 0;")
        for target in workers.TARGETS:
            for opts in PROFILES:
                self.assertEqual(self.check(self.build(task,target,opts,compiler=compiler),3),b"")


if __name__=="__main__":
    unittest.main()
