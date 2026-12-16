"""Check real packet copies, rejected operations, group closure and worker failure."""
from collections import Counter
import os
from pathlib import Path
import resource
import select
import shutil
import signal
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


def batch_lock_held(pid):
    # A worker can close both unused pipe ends and the startup gate
    # between listing fdinfo and reading it. Rescan that worker on ENOENT.
    # The blocked writer keeps the lock until the test terminates it.
    info = Path(f"/proc/{pid}/fdinfo")
    for attempt in range(4):
        entries = list(info.iterdir())
        try:
            return any(f"WRITE {pid} " in fd.read_text() for fd in entries)
        except FileNotFoundError:
            if attempt == 3:
                raise


class Pool(unittest.TestCase):
    setUp = workers.Workers.setUp
    build = workers.Workers.build
    check = workers.Workers.check

    def test_model(self):
        replay_model(self.work,"ClaimPair",{
            "propext":"exact unique oneWinner",
            "propext, Quot.sound":"probe",
            "propext, Classical.choice, Quot.sound":"regions separate device blocks sameTotal",
        })
        replay_model(self.work,"JobSum",{
            "propext, Quot.sound":"inside disjoint exact_sum different_orders unused_slots combine",
        })
        replay_model(self.work,"Pool",{
            "":"writer_only reader_only claim_exact fits_receiver",
            "propext":"capacity_preserved split_reads chunk_result transfer_result",
            "propext, Quot.sound":"balance no_loss same_multiplicity header_inside headers_separate "
                                  "packets_separate within_map job_fits transfer_bounds packet_roundtrip copy_offsets",
        })

    def test_claim_pairs(self):
        # Rotating the second word by 27 yields the first for every k.
        # All 320 distinct keys therefore follow the same probe sequence.
        job = """
            var count=0; var k=0;
            while k<320 {
              count=count+claimpair(shl(k,27),k);
              k=k+1;
            }
            count=count+claimpair(-1,-1)+claimpair(-1,-1);
            count=count+claimpair(i,-1)+claimpair(-1,i);
            return count+claimpair(n,n);
        """
        race = workers.program(job=job, result="""
            number(1,sumjobs(4,job)); byte(1,32);
            number(1,sumjobs(1,job)); return 0;
        """)
        for target in workers.TARGETS:
            for flags in PROFILES:
                exe = self.build(race, target, flags)
                for _ in range(3):
                    self.assertEqual(self.check(exe), b"330 324")
                packets = TASK.replace("return i/n;", "return 1-claimpair(i,n);")
                self.assertEqual(self.check(self.build(packets,target,flags)), b"")
                self.assertEqual(self.check(self.build(packets.replace("pool(", "pipepool("),target,flags)), b"")
                batch = packets.replace("pool(", "pipepool(").replace(
                    "return 1-claimpair(i,n);", "if claimpair(i,n)!=1 { return 2; } writebatch(msg,1); return 0;")
                self.assertEqual(self.check(self.build(batch,target,flags)), b"A")

    def test_claim_capacity(self):
        # A single job can use every key slot. Querying a present key at
        # capacity succeeds. Inserting another key must fail without output.
        src = workers.program(job="""
            var k=0; var count=0;
            while k<262144 {
              count=count+claimpair(k,i);
              k=k+1;
            }
            return count+claimpair(k-n,i);
        """, result="number(1,sumjobs(1,job)); return 0;")
        for target in workers.TARGETS:
            self.assertEqual(self.check(self.build(src,target)),b"262144")
            over = src.replace("k-n,i", "k+n,i")
            self.assertEqual(self.check(self.build(over,target),2,workers.TRAP*2), b"")

    def test_claim_authority(self):
        src = workers.program(job="return claimpair(i,n);", result="return sumjobs(2,job);")
        for target in workers.TARGETS:
            self.build(src,target,("--io",),"E93")
            self.build(src.replace("sumjobs(", "workers("),target,error="E93")
            self.build(src.replace("claimpair(i,n)", "claimpair(i,2u)+n"),target,error="E10")
            direct = src.replace("return sumjobs", "return claimpair(0,1)+sumjobs")
            self.build(direct,target,error="E93")
            # An ordinary call in the parent has no active mapping before
            # launch or after cleanup. Both paths must fail without access.
            for expr in ("job(0,1)+sumjobs(2,job)", "sumjobs(2,job)+job(0,1)"):
                outside = src.replace("sumjobs(2,job)", expr)
                self.assertEqual(self.check(self.build(outside,target),2,workers.TRAP), b"")

    def test_sumjobs(self):
        for target in workers.TARGETS:
            for flags in PROFILES:
                for n in (1, 2, 3, 16):
                    source = workers.program(job="return (i+1)*n+4294967296;",
                                             result=f"number(1,sumjobs({n},job)); return 0;")
                    value = n*4294967296 + n*n*(n+1)//2
                    self.assertEqual(self.check(self.build(source,target,flags)),str(value).encode())
                # A fresh group must never read an earlier group's slots.
                source = workers.program(job="return i+n;",
                    result="number(1,sumjobs(4,job)*100+sumjobs(1,job)); return 0;")
                self.assertEqual(self.check(self.build(source,target,flags)),b"2201")
                source = workers.program(job="return (n-1)*i*9223372036854775807;",
                    result="number(1,sumjobs(2,job)); return 0;")
                self.assertEqual(self.check(self.build(source,target,flags)),b"9223372036854775807")

    def test_sum_failures(self):
        for target in workers.TARGETS:
            for flags in PROFILES:
                for bound, value in (("0","i+n"), ("17","i+n"), ("2","i-n"),
                                     ("2","4611686018427387904+i/n"), ("2","i+n-3")):
                    source = workers.program(job="return "+value+";",
                        result=f"number(1,sumjobs({bound},job)); return 0;")
                    self.assertEqual(self.check(self.build(source,target,flags),2,workers.TRAP),b"")
        unavailable = workers.program(job="byte(1,65+i); return n;",
            result="number(1,sumjobs(2,job)); return 0;")
        limit = lambda: resource.setrlimit(resource.RLIMIT_NOFILE,(4,4))
        self.assertEqual(self.check(self.build(unavailable,workers.TARGETS[0]),preexec_fn=limit),b"-1")

    def test_sum_packets(self):
        task = TASK.replace("return pool(1,job);", "number(1,sumjobs(1,job)); return 0;")
        task = task.replace("return i/n;", "return 255+i/n;")
        for target in workers.TARGETS:
            self.assertEqual(self.check(self.build(task,target)),b"255")
            pending = task.replace("msg[0]=0;", "if i<n { return 42; } msg[0]=0;")
            self.assertEqual(self.check(self.build(pending,target),2,workers.TRAP),b"")
            self.build(task.replace("poll(msg)", "1"),target,error="E93")
            self.build(task.replace("offer(msg,1)", "1"),target,error="E93")
            self.build(task,target,("--io",),"E93")
            self.build(task.replace("sumjobs(1,", "sumjobs(true,"),target,error="E10")
            simple = workers.program(result="return sumjobs(2,job);")
            self.build(simple.replace("job(i,n)", "job(i,n:u64)").replace("/n;", "/i64(n);"),
                       target,error="E94")
            self.build(simple.replace("return (i+1)/n;", "return sumjobs(n,job)+i;"),target,error="E93")

    def test_disk_totals(self):
        source = (workers.ROOT/"evaluation/cli/usage.kn").read_text()
        root = self.work/"input"
        root.mkdir()
        (root/"prefix").write_bytes(b"abc")
        single = root/"single"
        single.mkdir()
        (single/"alone").write_bytes(b"1234567")
        single_total = 10
        for target in workers.TARGETS:
            cmd = self.build(source,target,PROFILES[1])
            self.assertEqual(self.check([*cmd,root]),b"10\n")

        # Two jobs start below a common prefix. The largest branch can
        # fill every queue slot. Include empty directories and raw bytes.
        left = single/"left"
        left.mkdir()
        (single/"empty").mkdir()
        expected = single_total
        for index in range(40):
            leaf = left/str(index)/"deep"
            leaf.mkdir(parents=True)
            width = index**2
            (leaf/os.fsdecode(b"a\n\xff")).write_bytes(b"x"*width)
            expected += width
        with (left/"sparse").open("wb") as stream:
            expected += stream.truncate(2**32+123)
        oracle = f"{expected}\n".encode()
        for target in workers.TARGETS:
            for flags in PROFILES:
                cmd = self.build(source,target,flags)
                self.assertEqual(self.check([*cmd,root]),oracle)
            # Unknown directory types must still work via childmeta.
            unknown = source.replace("block[i+18]==4", "block[i+18]==255")
            self.assertNotEqual(unknown,source)
            fallback = self.build(unknown,target,PROFILES[1])
            self.assertEqual(self.check([*fallback,root]),oracle)
            cmd = self.build(source,target,PROFILES[1])
            for make in (os.symlink,os.link):
                link = left/"7"/"bad"
                make(left/"sparse",link)
                try:
                    result = subprocess.run([*cmd,root],capture_output=True,timeout=12)
                    self.assertNotEqual(result.returncode,0)
                    self.assertEqual(result.stdout,b"")
                finally:
                    link.unlink()
        cmd = self.build(source,workers.TARGETS[0],PROFILES[1])
        # Four descriptors leave enough room to walk but no worker gate.
        limit = lambda: resource.setrlimit(resource.RLIMIT_NOFILE,(4,4))
        self.assertEqual(self.check([*cmd,root],preexec_fn=limit),oracle)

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
            self.build(TASK.replace("pool(", "pipepool("),target,("--io",),"E93")
            for left,right,code in cases:
                self.assertEqual(TASK.count(left),1)
                self.build(TASK.replace(left,right),target,error=code)
                self.build(TASK.replace(left,right).replace("pool(", "pipepool("),target,error=code)

    def test_pipepool_route(self):
        # Hold a child at a read while we compare its actual output with
        # the parent's. A relay has a different pipe identity.
        def route(command, sink, direct):
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=sink, stderr=subprocess.PIPE) as proc:
                try:
                    self.assertTrue(select.select([proc.stderr], [], [], 5)[0])
                    self.assertEqual(os.read(proc.stderr.fileno(), 1), b"R")
                    child, = Path(f"/proc/{proc.pid}/task/{proc.pid}/children").read_text().split()
                    self.assertEqual(os.path.samefile(f"/proc/{child}/fd/1", f"/proc/{proc.pid}/fd/1"), direct)
                    self.assertEqual(proc.communicate(b"x", timeout=5)[1], b"")
                    self.assertEqual(proc.returncode, 0)
                finally:
                    if proc.poll() is None:
                        proc.kill()

        source = TASK.replace("return i/n;", "byte(2,82); return (read(0,msg,0,1)+i)/(n+1);")
        route(self.build(source,workers.TARGETS[0]), subprocess.PIPE, False)
        command = self.build(source.replace("pool(", "pipepool("),workers.TARGETS[0])
        route(command, subprocess.PIPE, True)
        with (self.work/"out").open("wb") as target:
            route(command, target, False)
        reader, writer = os.pipe2(os.O_NONBLOCK)
        with os.fdopen(reader,"rb"), os.fdopen(writer,"wb") as pipe:
            route(command, pipe, False)

    def test_batch_records(self):
        # More than a pipe page, followed by a short record from each
        # producer. A single interleaved byte must change a complete run.
        source = """task {
          buf msg[65536];
          proc job(i,n) {
            var k=0;
            while k<len(msg) { msg[k]=65+i; k=k+1; }
            var frame=0;
            while frame<6 { writebatch(msg,len(msg)); frame=frame+1; }
            msg[0]=97+i;
            writebatch(msg,1);
            if i==0 && offer(msg,1)!=0 && poll(msg)!=1 { return 1; }
            return i/n;
          }
          proc main() {
            writebatch(msg,0);
            let status=pipepool(8,job);
            msg[0]=33;
            writebatch(msg,1);
            return status;
          }
        }"""
        def check_records(data):
            self.assertEqual(data[-1:],b"!")
            seen = Counter()
            pos = 0
            while pos < len(data)-1:
                tag = data[pos]
                size = 1 if tag>=97 else 65536
                self.assertEqual(data[pos:pos+size],bytes([tag])*size)
                seen[tag] += 1
                pos += size
            self.assertEqual(seen,Counter({**{65+i:6 for i in range(8)},**{97+i:1 for i in range(8)}}))
        for target in workers.TARGETS:
            for flags in PROFILES:
                cmd = self.build(source,target,flags)
                check_records(self.check(cmd,pipesize=4096))
                with (self.work/"saved").open("wb") as sink:
                    self.check(cmd,stdout=sink)
                check_records((self.work/"saved").read_bytes())
                with open("/dev/full","wb") as sink:
                    p = subprocess.run(cmd,stdout=sink,stderr=subprocess.PIPE,timeout=12)
                    self.assertEqual(p.returncode,2)
            self.build(source,target,("--io",),"E93")
            self.build(source.replace("pipepool(","pool("),target,error="E93")
            self.build(source.replace("return status;","return status+workers(1,job);"),target,error="E93")

    def test_batch_bounds(self):
        source = TASK.replace("pool(", "pipepool(").replace("return i/n;", """
          try writebatch(msg,-1) else {
            if errno()!=22 { return 1; }
            try writebatch(msg,8194) else {
              msg[0]=33;
              writebatch(msg,1);
              return i/n;
            }
            return 1;
          }
          return 1;""")
        for target in workers.TARGETS:
            for flags in PROFILES:
                self.assertEqual(self.check(self.build(source,target,flags)),b"!")

    def test_batch_owner_exit(self):
        # The first writer is blocked in write with the lock held. Kill
        # it and ensure peers finish, then the parent reports failure.
        source = """task {
          buf msg[65536];
          proc job(i,n) {
            if i==0 && offer(msg,1)!=0 && poll(msg)!=1 { return 1; }
            writebatch(msg,len(msg));
            return i/n;
          }
          proc main() {return pipepool(4,job);}
        }"""
        cmd = self.build(source,workers.TARGETS[0])
        with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,pipesize=4096) as proc:
            try:
                self.assertTrue(select.select([proc.stdout],[],[],5)[0])
                children = Path(f"/proc/{proc.pid}/task/{proc.pid}/children").read_text().split()
                self.assertEqual(len(children),4)
                holders = {pid for pid in children if batch_lock_held(pid)}
                self.assertEqual(len(holders),1)
                owner = int(holders.pop())
                fd = os.pidfd_open(owner)
                try:
                    os.kill(owner,signal.SIGKILL)
                    self.assertTrue(select.select([fd],[],[],5)[0])
                finally:
                    os.close(fd)
                out,err = proc.communicate(timeout=8)
                self.assertEqual(proc.returncode,2)
                self.assertEqual(len(out),4096+3*65536)
                self.assertTrue(err)
            finally:
                if proc.poll() is None:
                    proc.kill()

    def test_pipepool_records(self):
        source = """task {
          buf msg[8192];
          proc job(i,n) {
            var k=0;
            while k<4096 { msg[k]=i; k=k+1; }
            var frame=0;
            while frame<17 { write(1,msg,0,4096); frame=frame+1; }
            if i==0 && offer(msg,1)!=0 && poll(msg)!=1 { return 1; }
            return i/n;
          }
          proc main() { return pipepool(8,job); }
        }"""
        expected = Counter({bytes([i])*4096:17 for i in range(8)})
        for target in workers.TARGETS:
            for flags in PROFILES:
                cmd = self.build(source,target,flags)
                data = self.check(cmd)
                self.assertEqual(Counter(data[i:i+4096] for i in range(0,len(data),4096)),expected)
                with (self.work/"saved").open("wb") as sink:
                    self.check(cmd,stdout=sink)
                data = (self.work/"saved").read_bytes()
                self.assertEqual(Counter(data[i:i+4096] for i in range(0,len(data),4096)),expected)
                with open("/dev/full","wb") as sink:
                    trial = subprocess.run(cmd,stdout=sink,stderr=subprocess.PIPE,timeout=12)
                    self.assertEqual(trial.returncode,2)
                    self.assertTrue(trial.stderr and not trial.stderr.replace(workers.TRAP,b""))
            pending = TASK.replace("pool(", "pipepool(").replace("return i/n;", "return offer(msg,1)-1+i/n;")
            self.check(self.build(pending,target),2,workers.TRAP)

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
            "x86_64": ("    mov esi,\\extent\n    mov edx,3","    xor esi,esi\n    mov edx,3"),
            "aarch64": ("    mov x1,#\\pages\n    lsl x1,x1,#12\n    mov x2,#3","    mov x1,#0\n    mov x2,#3"),
        })
        task = TASK.replace("msg[0]=65+i;", "byte(1,88); msg[0]=65+i;").replace(
            "return pool(1,job);","if pool(1,job)==-1 {return 3;} return 0;")
        for target in workers.TARGETS:
            for opts in PROFILES:
                self.assertEqual(self.check(self.build(task,target,opts,compiler=compiler),3),b"")


if __name__=="__main__":
    unittest.main()
