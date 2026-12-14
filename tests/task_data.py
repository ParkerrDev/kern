"""Native immutable data is readable, never writable, from the task namespace."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from lists import CPUS, HIGH, LOW, run


class TaskData(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name) / "data.kn"
        self.binary = self.src.with_suffix(".elf")

    def check(self, source, expected, status=0, words=None):
        self.src.write_text(source)
        for cpu in CPUS:
            with self.subTest(cpu=cpu, program=source[:60]):
                run("./kern-cross", "build", self.src, "--io", "--target", cpu, "-o", self.binary)
                run("./kern", "audit", self.binary)
                if words:
                    data = struct.pack(f"<{len(words)}q", *words)
                    self.assertEqual(self.binary.read_bytes().count(data), 1)
                runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
                result = subprocess.run([*runner, self.binary], capture_output=True, check=False, timeout=5)
                self.assertEqual((result.returncode, result.stdout), (status, expected))
                if status:
                    self.assertIn(b"task failed", result.stderr)
                else:
                    self.assertFalse(result.stderr)

    def test_share_pure_and_task_data(self):
        words = [LOW, 7, 11, HIGH]
        program = f"""
list xs{{{LOW} 7 11 {HIGH}}}
fn trusted(i)=if 0<=i<len(xs){{xs[i]}}else{{0}}
task {{
  var visits;
  proc idx(){{visits=visits+1; return 2;}}
  proc main(){{
    var i=0;
    while i<len(xs){{
      number(1,xs[i]); byte(1,32);
      if trusted(i)!=xs(i){{return 1;}}
      i=i+1;
    }}
    number(1,xs[idx()]+xs_count());
    byte(1,32); number(1,visits);
    return 0;
  }}
}}"""
        self.check(program, f"{LOW} 7 11 {HIGH} 15 1".encode(), words=words)

    def test_columns_and_nested_indices(self):
        self.check("""
icon shape{fP0 0 8 0 8 3 5 3 5 6 0 6}
solid panel{extrude shape 4}
path trace{follow shape 600}
query height{panel max(z)}
table t{index
  1
  2}
task {
  proc main(){
    number(1,panel_z[panel_a[t_index[0]]]);
    number(1,shape_x[t_index[1]]);
    number(1,trace_feed[len(trace)-1]);
    number(1,height_max_z[0]);
    number(1,shape_points()+panel_faces()+len(height)+len(t));
    return 0;
  }
}""", b"48600429")

    def test_scope_and_short_circuit(self):
        self.check("""
list a{91 11}
task {
  proc local(){let a=37; return a;}
  proc main(){
    if false && a[2]==5 {return 1;}
    if true || a[-1]==0 {number(1,local());}
    number(1,a[1]);
    return 0;
  }
}""", b"3711")
        self.check("list a{1 2} task{words a[3]; proc main(){a[2]=5; number(1,a[2]+len(a)); return 0;}}", b"8")

    def test_empty_and_invalid_indices(self):
        for i in (LOW, -1, 2, HIGH):
            self.check("list xs{1 2} task {proc main(){byte(1,65); number(1,xs[" + str(i)
                       + "]); return 0;}}", b"A", 2)
        empty = "table data{x\n0} query q{data ?x>0 x}"
        self.check(empty + "task{proc main(){number(1,len(q)+len(q_x));return 0;}}", b"0")
        self.check(empty + "task{proc main(){number(1,q_x[0]);return 0;}}", b"", 2)

    def test_maximum_and_relocation(self):
        words = [i * i for i in range(256)]
        text = "list xs{" + " ".join(map(str, words)) + "}"
        # Force the two fixups to span multiple pages.
        padding = "dummy=dummy+1;\n"*1100
        text += ("task{var dummy; proc main(){number(1,xs[255]);" + padding +
                 "number(1,xs[dummy-1100]); return 0;}}")
        self.check(text, b"650250", words=words)

    def test_rejections(self):
        for statement, code in [
            ("xs[0]=3;", "E17"), ("write(1,xs,0,1);", "E17"),
            ("borrow var edit=xs {edit[0]=1;}", "E17"),
            ("borrow view=xs {number(1,view[0]);}", "E17"),
            ("number(1,len(xs_count));", "E17"), ("number(1,xs);", "E17"),
            ("number(1,xs[false]);", "E10"), ("number(1,xs[1u]);", "E10"),
            ("number(1,xs[f32(0)]);", "E10"), ("number(1,xs(1,2));", "E23"),
            ("number(1,xs_count(0));", "E23"),
        ]:
            with self.subTest(statement=statement):
                self.src.write_text("list xs{1 2} task{proc main(){" + statement + "return 0;}}")
                run("./kern", "check", self.src, "--io", error=code)


if __name__ == "__main__":
    unittest.main()
