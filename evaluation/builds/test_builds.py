"""Public controls for plan completeness, state preparation and trace consistency."""

import base64
import copy
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from evaluation.builds import cold, proof_edit, inventory, identities

from evaluation.builds import (CHECKS, EDITS, HERE, LOCK, ROOT, STATES, canonical, checked, digest, expand,
                               edit, project_files, read, sha, source)
from evaluation.builds.runner import (crc32c, execute, ordered, validate_image, validate_oracle)
from evaluation.builds.verify import verify
from evaluation.builds.prior_compiler import build as build_prior, prior_sources, seq_sources, pool_sources, slices_sources, maps_sources, decimal_sources, fields_sources, seek_sources, gather_sources, probe_sources, lanes_sources, owed_sources, radix_sources, lex_sources, bits_sources, order_sources, edges_sources, names_sources


META, PLANS = checked()
DATA = (HERE / "development.json").read_bytes()
REPORT = json.loads(DATA)
RUNNABLE = [p for p in PLANS if p["development"] == "runnable"]
LOCAL = (platform.system() == "Linux" and platform.machine() == "x86_64" and os.geteuid() != 0
         and (ROOT / "kern").is_file())


def reseal(data, key):
    data.pop(key)
    data[key] = digest(data)


class Plans(unittest.TestCase):
    def test_catalog_and_selectors(self):
        self.assertEqual(len(PLANS), 80)
        self.assertEqual(len({p["plan_sha256"] for p in PLANS}), 80)
        self.assertEqual(sum(p["catalog"]["scope"] == "M1_MEASURE_ONLY" for p in PLANS), 16)
        self.assertEqual(sum(bool(p["targets"]) for p in PLANS), 20)
        self.assertEqual(len(RUNNABLE), 32)
        self.assertEqual({p["catalog"]["name"] for p in RUNNABLE},
                         {f"{tool}/{state}/{profile}" for tool in CHECKS for state in STATES
                          for profile in ("fast", "optimized")} |
                         {f"{tool}/cold_deps/{profile}" for tool in cold.PROGRAMS
                          for profile in ("fast", "optimized")} |
                         {"lfetch/proof_only/fast", "lfetch/proof_only/optimized"})
        for plan in PLANS:
            params = plan["catalog"]["parameters"]
            self.assertEqual(plan["status"], "BLOCKED")
            self.assertTrue(plan["acceptance_blockers"])
            if ((params.get("program") in CHECKS and params["build_state"] in STATES)
                    or (params.get("program") in cold.PROGRAMS and params["build_state"] == cold.STATE)
                    or (params.get("program") == "lfetch" and params["build_state"] == proof_edit.STATE)):
                profile = params["optimization_profile"]
                self.assertEqual(plan["details"]["actual_profile"], profile)
                for phase, args in plan["details"]["commands"]["phases"]:
                    self.assertEqual(args.count("--opt"), int(profile == "optimized" and phase in ("check", "compile")))
            else:
                self.assertEqual(plan["development"], "blocked")
                self.assertTrue(plan["development_blockers"])
                self.assertNotIn("commands", plan["details"])
            if "shape" in params:
                self.assertEqual(plan["details"]["units"], params["semantic_units"])
                self.assertIsNone(plan["details"]["executable_source"])
        self.assertEqual({p["details"]["requested_workers"] for p in PLANS[-4:]}, {1, 2, 4, 8})

    def test_unique_edit_and_bound_inputs(self):
        for tool in CHECKS:
            project = META["projects"][tool]
            self.assertEqual(set(project["inputs"]), set(project_files(tool)))
            original = read(source(tool))
            before, after = (s.encode() for s in EDITS[tool][1:])
            changed = edit(tool, original)
            self.assertEqual(changed, original.replace(before, after, 1))
            self.assertNotEqual(sha(changed), project["inputs"][source(tool)])
            self.assertEqual(sha(changed), project["edit"]["result_sha256"])
            for mutated in (original + before, original.replace(before, b"")):
                with self.assertRaises(ValueError):
                    edit(tool, mutated)

    def test_order_is_reproducible_not_fixed_across_blocks(self):
        self.assertEqual(ordered(RUNNABLE, 0), ordered(list(reversed(RUNNABLE)), 0))
        self.assertNotEqual(ordered(RUNNABLE, 0), ordered(RUNNABLE, 1))

    def test_cold_deps_refusal_precedes_compiler_access(self):
        result = subprocess.run([sys.executable, "-B", "-m", "evaluation.builds",
                                 "--run", "--case", "BS-BUILD-0056", "--compiler", "/nonexistent"],
                                capture_output=True, cwd=ROOT, timeout=20)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"Blocked selection", result.stderr)


def previous_file(name):
    if name == source("lfetch"):
        return read("evaluation/builds/history/lanes-lfetch.kn")
    return read(name)


@contextmanager
def previous_proof():
    # Reconstruct only the two identities changed by the task annotations.
    # Keep the helper and every proof receipt pinned to the original bytes.
    original = "0a9f045a4182ada3b17c47c6c45c8ad1b5d3dd341d7fdd6dda09eab93ca02912"
    changed = "2a0584536c035473700bacd3698863461e0da2abfd2cbcfe60776856fcaef13f"
    with patch.multiple(proof_edit, ORIGINAL=original, CHANGED=changed, read=previous_file):
        yield


def historical_plans():
    with previous_proof():
        meta,plans = expand()
    meta["harness"]["proof_edit.py"] = sha((HERE/"history/lanes-proof_edit.py").read_bytes())
    return meta,plans


def root_plans():
    def prior(name):
        if name == source("lfind"):
            return read("evaluation/blood/archive/lfind-root.kn")
        return previous_file(name)
    with patch("evaluation.builds.read", side_effect=prior), patch.object(cold,"inputs",prior_sources):
        return historical_plans()[1]


def previous_plans(inputs):
    def past(name):
        if name==source("lfind"):
            return read("evaluation/blood/archive/frontier/lfind.kn")
        return previous_file(name)
    with patch("evaluation.builds.read",side_effect=past), patch.object(cold,"inputs",inputs):
        return historical_plans()


class Receipts(unittest.TestCase):
    def test_prior_oracle_kept_separate(self):
        archive = HERE / "history/lfetch-aa44c6c2"
        lock = (archive / "plans.json").read_bytes()
        trace = (archive / "development.json").read_bytes()
        self.assertEqual(sha(lock), "8a99823195db6d81650665ca1d6e609232327fa4c4aa7a92817dbf313130c6ad")
        self.assertEqual(sha(trace), "57a9b65a472eae9a19a13b4eb7b5980b1df42f794142dddbdeb24b58158e76a9")
        self.assertEqual(json.loads(lock)["projects"]["lfetch"]["checks"], 88)
        self.assertEqual(META["projects"]["lfetch"]["checks"], 90)
        with self.assertRaisesRegex(ValueError, "stale plans"):
            verify(trace, META, PLANS)

    def test_actual_trace(self):
        check = verify(DATA, META, PLANS)
        self.assertEqual(check["checked_observations"], 64)
        self.assertFalse(check["scored"])
        self.assertEqual(check["acceptance_status"], "NOT_RUN")
        self.assertEqual(REPORT["lock_sha256"], sha(LOCK.read_bytes()))
        self.assertEqual(len(REPORT["omitted"]), 48)
        self.assertEqual(sum(r[stage]["oracle"]["checks"] for r in REPORT["observations"]
                             for stage in ("prime", "attempt") if stage in r), 10176)

    def test_profile_history(self):
        # Replay both preceding 24-cell traces against their original lock.
        old_lock = HERE/"history/optimized-plans.json"
        self.assertEqual(sha(old_lock.read_bytes()), "7c0a4cb0df6cd04705cbf102f959505e71bf7ea18b42c585ef42a1f0c5742c69")
        old = json.loads(old_lock.read_bytes())
        previous = root_plans()
        for cell, plan in zip(old["cells"], previous, strict=True):
            self.assertEqual(plan["catalog"]["id"], cell["id"])
            if cell["development"] == "runnable":
                self.assertEqual(plan["plan_sha256"], cell["plan_sha256"])
            else:
                plan["development"] = "blocked"
        previous_trace = json.loads((HERE/"history/induction-development.json").read_bytes())
        current = {(r["block"],r["case"]):r for r in previous_trace["observations"]}
        for name in ("optimized-initial", "optimized"):
            data = (HERE/f"history/{name}-development.json").read_bytes()
            with patch("evaluation.builds.verify.LOCK", old_lock), previous_proof():
                self.assertEqual(verify(data, old, previous)["checked_observations"], 48)
            initial = json.loads(data)
            self.assertNotEqual(initial["compiler_sha256"], REPORT["compiler_sha256"])
            for before in initial["observations"]:
                after = current[before["block"],before["case"]]
                for stage in ("attempt", "prime"):
                    if stage in before:
                        self.assertEqual(before[stage]["artifact"], after[stage]["artifact"])

    def test_source_history(self):
        self.check_source_history("vector", 60,
            "4cc9e6c754b11e5fcd507b9d40ee0e170dfae54ad8ca140884d98c129b946d22",
            "7993f74cb2a0af6ee5a32521f34f544c33ecb60ba9db401d39e4028786d86d9d")
        self.check_source_history("stream", 64,
            "ef74adf2da720421036f55f28e73ea7e8246ceaca780011c03261f4349bfb845",
            "80827b73f130512ac79363f727b27c4c3c1a559248254386eae77151d28315ee")
        self.check_source_history("induction", 64,
            "478a8f95f03bf145776032e700029261e8e7184a335768b8927e4863889dc930",
            "395652ce3ac4fb825fc9dda038b4ad87af6816d33195021f700e52bc0b7d6115")

    def check_source_history(self, revision, observations, lock_pin, trace_pin):
        lock = HERE/f"history/{revision}-plans.json"
        raw = (HERE/f"history/{revision}-development.json").read_bytes()
        self.assertEqual(sha(lock.read_bytes()), lock_pin)
        self.assertEqual(sha(raw), trace_pin)
        old, rows = json.loads(lock.read_bytes()), json.loads(raw)["observations"]
        previous = root_plans()
        for cell, plan in zip(old["cells"], previous, strict=True):
            self.assertEqual(plan["catalog"]["id"], cell["id"])
            if cell["development"] == "blocked":
                plan["development"] = "blocked"
                continue
            if "compiler_sources" in plan["details"]:
                row = next(r for r in rows if r["case"] == cell["id"])
                names = old["projects"][row["program"]]["inputs"]
                plan["details"]["compiler_sources"] = {
                    k:v["sha256"] for k,v in row["prepared"].items() if k not in names}
                reseal(plan, "plan_sha256")
            self.assertEqual(plan["plan_sha256"], cell["plan_sha256"])
        with patch("evaluation.builds.verify.LOCK", lock), previous_proof():
            self.assertEqual(verify(raw, old, previous)["checked_observations"], observations)
        previous_trace = json.loads((HERE/"history/induction-development.json").read_bytes())
        current = {(r["block"],r["case"]):r for r in previous_trace["observations"]}
        for row in rows:
            for stage in ("attempt","prime"):
                if stage in row:
                    after = current[row["block"],row["case"]]
                    self.assertEqual(row[stage]["artifact"], after[stage]["artifact"])

    def test_frontier_transition(self):
        lock = HERE/"history/scan-plans.json"
        old = (HERE/"history/scan-development.json").read_bytes()
        self.assertEqual(sha(lock.read_bytes()),"47720fd7b683f1e0873519c4ddbcd727bf61b84831a7ca7148c420e0db8f28dc")
        self.assertEqual(sha(old),"77a589e28f4b1560858402eed4b8a095f9ca5bacb354a8485af51b477161df8c")
        previous = root_plans()
        meta = json.loads(lock.read_bytes())
        for cell, plan in zip(meta["cells"],previous,strict=True):
            self.assertEqual(cell["plan_sha256"],plan["plan_sha256"])
        with patch("evaluation.builds.verify.LOCK",lock), previous_proof():
            self.assertEqual(verify(old,meta,previous)["checked_observations"],64)
        with self.assertRaisesRegex(ValueError,"stale plans"):
            verify(old,META,PLANS)
        frontier = json.loads((HERE/"history/frontier-development.json").read_bytes())
        for a,b in zip(json.loads(old)["observations"],frontier["observations"],strict=True):
            self.assertEqual((a["case"], a["block"]), (b["case"], b["block"]))
            for stage in ("attempt","prime"):
                self.assertEqual(stage in a, stage in b)
                if stage not in a:
                    continue
                before, after = a[stage]["artifact"], b[stage]["artifact"]
                self.assertEqual(before == after, a["program"]!="lfind")
                self.assertEqual(a[stage]["oracle"] | {"binary_sha256":after["executable"]["sha256"]},
                                 b[stage]["oracle"])

    @unittest.skipUnless(platform.machine() == "x86_64" and sys.platform == "linux", "native build")
    def test_prior_compiler(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)/"previous"
            identity = build_prior(output)
            seq = Path(folder)/"seq"
            self.assertEqual(build_prior(seq,seq=True),sha(seq.read_bytes()))
            subprocess.run([seq,"check","examples/sequences.kn","--no-solver"],
                           cwd=ROOT, capture_output=True, check=True, timeout=10)
            self.assertEqual(identity, sha(output.read_bytes()))
            subprocess.run([output, "check", "examples/induction.kn", "--no-solver"],
                           cwd=ROOT, capture_output=True, check=True, timeout=10)
            bad = subprocess.run([output, "check", "examples/sequences.kn", "--no-solver"],
                                 cwd=ROOT, capture_output=True, timeout=10)
            self.assertEqual(bad.returncode, 1, bad.stderr)
            with self.assertRaises(FileExistsError):
                build_prior(output)
            self.assertEqual(identity, sha(output.read_bytes()))

    def test_sequence_checker_transition(self):
        lock = HERE/"history/frontier-plans.json"
        self.assertEqual(sha(lock.read_bytes()),"8174de052736407cd03d3685d31c5b9d829bcc65f83ad63bf0d647e18d9d904c")
        raw = (HERE/"history/frontier-development.json").read_bytes()
        meta, plans = previous_plans(prior_sources)
        self.assertEqual(inventory(meta,plans), json.loads(lock.read_bytes()))
        with patch("evaluation.builds.verify.LOCK",lock), previous_proof():
            self.assertEqual(verify(raw,meta,plans)["checked_observations"],64)
        with self.assertRaisesRegex(ValueError,"stale plans"):
            verify(raw,META,PLANS)
        old = json.loads(raw)
        sequence = json.loads((HERE/"history/seq-development.json").read_bytes())
        self.assertNotEqual(old["compiler_sha256"],sequence["compiler_sha256"])
        for a,b in zip(old["observations"],sequence["observations"],strict=True):
            self.assertEqual((a["case"],a["block"]),(b["case"],b["block"]))
            for step in ("prime","attempt"):
                self.assertEqual(step in a,step in b)
                if step in a:
                    for key in ("artifact","oracle"):
                        self.assertEqual(a[step][key],b[step][key])

    def test_pool_transition(self):
        lock = HERE/"history/seq-plans.json"
        self.assertEqual(sha(lock.read_bytes()),"9acd3c864d5d03ffbc455dcb0de7ccb60a21989c4edf1275b2d662de20805182")
        raw = (HERE/"history/seq-development.json").read_bytes()
        meta, plans = previous_plans(seq_sources)
        self.assertEqual(inventory(meta,plans), json.loads(lock.read_bytes()))
        with patch("evaluation.builds.verify.LOCK",lock), previous_proof():
            self.assertEqual(verify(raw,meta,plans)["checked_observations"],64)
        with self.assertRaisesRegex(ValueError,"stale plans"):
            verify(raw,META,PLANS)
        old = json.loads(raw)
        pool = json.loads((HERE/"history/pool-development.json").read_bytes())
        self.assertNotEqual(old["compiler_sha256"], pool["compiler_sha256"])
        for a,b in zip(old["observations"],pool["observations"],strict=True):
            self.assertEqual((a["case"],a["block"]),(b["case"],b["block"]))
            for stage in ("prime","attempt"):
                self.assertEqual(stage in a,stage in b)
                if stage in a:
                    first,last = a[stage]["artifact"],b[stage]["artifact"]
                    self.assertEqual(first==last,a["program"]!="lfind")
                    self.assertEqual(a[stage]["oracle"] | {"binary_sha256":last["executable"]["sha256"]},
                                     b[stage]["oracle"])

    def test_slice_transition(self):
        slices = json.loads((HERE/"history/slices-development.json").read_bytes())
        self.check_library_transition("pool", pool_sources, "fold", slices,
            "f190dfb3e9d9e59097ebda4a19fea3fb722a52ae4341bef34172640a1b13c234")

    def test_map_transition(self):
        maps = json.loads((HERE/"history/maps-development.json").read_bytes())
        self.check_library_transition("slices", slices_sources, "slices", maps,
            "9434d3dac614328ca43554f3da3172539130c36f9ba7dd7becfa3f6f96afbaf6")

    def test_decimal_transition(self):
        decimal = json.loads((HERE/"history/decimal-development.json").read_bytes())
        self.check_library_transition("maps", maps_sources, "maps", decimal,
            "403d88b699795057023d273d887fcaa39f53eab70f159d52345d5a85754e9b49")

    def test_field_transition(self):
        fields = json.loads((HERE/"history/fields-development.json").read_bytes())
        self.check_library_transition("decimal", decimal_sources, "decimal", fields,
            "c48ce592f1498bc009857beef1d314fabbfdc82ac1e4fb764ba3347a3fb44517")

    def test_seek_transition(self):
        seek = json.loads((HERE/"history/seek-development.json").read_bytes())
        self.check_library_transition("fields", fields_sources, "fields", seek,
            "91b03e4a3436279efb5baaa2ea0e949f5d961c554eca2241e3562f7e0441acdb")

    def test_gather_transition(self):
        gather = json.loads((HERE/"history/gather-development.json").read_bytes())
        self.check_library_transition("seek", seek_sources, "seek", gather,
            "83a37b7edffeae6211df87a0307a1310bbdadc035784214cacf18362ee9aad4d")

    def test_probe_transition(self):
        probe = json.loads((HERE/"history/probe-development.json").read_bytes())
        self.check_library_transition("gather", gather_sources, "gather", probe,
            "ae3b4c5b5fb878a6af6d5ab86f7deaad6bd1dec286ae051e4f348c2cc1ff7e37")

    def test_cached_search_transition(self):
        lanes = json.loads((HERE/"history/lanes-development.json").read_bytes())
        self.check_library_transition("probe", probe_sources, "probe", lanes,
            "5a789c42a320b40dcd4320cde198a50c14de98b2a00d4029b88f35b8449c4135")

    def test_writeback_transition(self):
        owed = json.loads((HERE/"history/owed-development.json").read_bytes())
        self.check_library_transition("lanes", lanes_sources, "lanes", owed,
            "4af3b868638e247c1a8650310cd489c2cc75f1f0e0b2866b25c422029ee38dce")

    def test_radix_transition(self):
        radix = json.loads((HERE/"history/radix-development.json").read_bytes())
        self.check_library_transition("owed", owed_sources, "owed", radix,
            "4acd237117ffcbde9c4bdb504d9c079b979ff51b0a2ab91f40aa04c99819106f")

    def test_comparison_transition(self):
        lex = json.loads((HERE/"history/lex-development.json").read_bytes())
        self.check_library_transition("radix", radix_sources, "radix", lex,
            "f4163299a14690e197479235d8b227c823fe475fad0162c75e85a70625c1fb05")

    def test_set_checker_transition(self):
        bits = json.loads((HERE/"history/bits-development.json").read_bytes())
        self.check_library_transition("lex", lex_sources, "lex", bits,
            "629a453304ca2046c0c6137035766d8e88a994c1bd521a212718f3f8fa4f3050")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"prior"
            for options in (dict(lex=True,seq=True),dict(other=True),dict(seq=True,cross=True)):
                with self.assertRaises(ValueError):
                    build_prior(dest,**options)
            build_prior(dest,lex=True)
            verdict = subprocess.run([dest,"check","examples/sets.kn","--no-solver"],
                                     cwd=ROOT,capture_output=True,timeout=10)
            self.assertEqual(verdict.returncode,1)

    def test_order_checker_transition(self):
        previous = json.loads((HERE/"history/order-development.json").read_bytes())
        self.check_library_transition("bits", bits_sources, "bits", previous,
            "dd3c340be6992551307b0546a5871265940e7456fc331c1a5eb6c37bf32dec4e")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"prior"
            for options in (dict(bits=True,seq=True),dict(other=True),dict(seq=True,cross=True)):
                with self.assertRaises(ValueError):
                    build_prior(dest,**options)
            build_prior(dest,bits=True)
            verdict = subprocess.run([dest,"check","examples/clamp.kn","--order"],
                                     cwd=ROOT,capture_output=True,timeout=10)
            self.assertEqual(verdict.returncode,1)

    def test_comparison_windows_transition(self):
        previous = json.loads((HERE/"history/edges-development.json").read_bytes())
        self.check_library_transition("order", order_sources, "order", previous,
            "109bbc5506337a5d20ce0f4991efcc4bccbf581f5e124f738a975dc3798899cb")

    def test_indexed_names_transition(self):
        previous = json.loads((HERE/"history/names-development.json").read_bytes())
        self.check_library_transition("edges", edges_sources, "edges", previous,
            "61cabc5bdb6cd1a2359dfd6e5603b2d5b0d84f83e3f448bcb7b8689b4ad891b5")

    def test_tail_transition(self):
        previous = json.loads((HERE/"history/tails-development.json").read_bytes())
        self.check_library_transition("names", names_sources, "names", previous,
            "db3cacfbcdd64f893d1602a02ccdd3d8b5d2871febffba3f0cdf3f44d1b3b135")

    def test_startup_transition(self):
        from evaluation.builds.prior_compiler import inputs
        self.check_library_transition("tails", lambda: inputs("tails"), "tails", REPORT,
            "ffa4425af4cf74423f1d056ccb36bafdd9d2f1fb55298949c5e84653d1c71a61")

    def check_library_transition(self, revision, sources, cpu_trial, after, digest):
        lock = HERE/f"history/{revision}-plans.json"
        self.assertEqual(sha(lock.read_bytes()), digest)
        raw = (HERE/f"history/{revision}-development.json").read_bytes()
        current_client = revision in ("owed","radix","lex","bits","order","edges","names","tails")
        with patch.object(cold,"inputs",sources):
            if current_client:
                meta, plans = expand()
            else:
                with patch("evaluation.builds.read",side_effect=previous_file):
                    meta, plans = historical_plans()
        self.assertEqual(inventory(meta,plans), json.loads(lock.read_bytes()))
        proof = nullcontext() if current_client else previous_proof()
        with patch("evaluation.builds.verify.LOCK",lock), proof:
            self.assertEqual(verify(raw,meta,plans)["checked_observations"],64)
        with self.assertRaisesRegex(ValueError,"stale plans"):
            verify(raw,META,PLANS)
        old = json.loads(raw)
        self.assertNotEqual(old["compiler_sha256"], after["compiler_sha256"])
        for a,b in zip(old["observations"],after["observations"],strict=True):
            self.assertEqual((a["case"],a["block"]),(b["case"],b["block"]))
            for stage in ("prime","attempt"):
                self.assertEqual(stage in a,stage in b)
                if stage not in a:
                    continue
                if revision not in ("fields","probe") or a["program"] not in ("lgrep","lfind"):
                    for key in ("artifact","oracle"):
                        self.assertEqual(a[stage][key],b[stage][key])
                    continue
                first, last = a[stage]["artifact"], b[stage]["artifact"]
                for key in ("module","executable"):
                    self.assertNotEqual(first[key]["sha256"],last[key]["sha256"])
                    delta = 364 if revision=="fields" else {"lgrep":292,"lfind":284}[a["program"]]
                    self.assertEqual(first[key]["bytes"]+delta,last[key]["bytes"])
                self.assertEqual(first | {k:last[k] for k in ("module","executable")},last)
                self.assertEqual(a[stage]["oracle"] | {"binary_sha256":last["executable"]["sha256"]},
                                 b[stage]["oracle"])
        with tempfile.TemporaryDirectory() as tmp:
            compiler = Path(tmp)/"kern-cross"
            expected = identities.pinned(revision)
            runs = json.loads((HERE.parent/f"evidence/micro-{cpu_trial}.json").read_bytes())
            self.assertEqual({run["hashes"]["kern-cross"] for run in runs}, {expected["recorded"]})
            actual = build_prior(compiler, cross=True, debug_root=".", **{revision:True})
            self.assertEqual(actual, expected["portable"])
            self.assertEqual(identities.executable_digest(compiler), expected["stripped"])
            subprocess.run([compiler,"check","examples/sequences.kn","--no-solver"],
                           cwd=ROOT,capture_output=True,check=True,timeout=10)

    def test_argument_adapter_transition(self):
        old = json.loads((HERE/"history/induction-development.json").read_bytes())
        scan = json.loads((HERE/"history/scan-development.json").read_bytes())
        previous = {(r["block"],r["case"]):r for r in old["observations"]}
        self.assertEqual(set(previous), {(r["block"],r["case"]) for r in scan["observations"]})
        for row in scan["observations"]:
            before = previous[row["block"],row["case"]]
            for stage in ("prime","attempt"):
                self.assertEqual(stage in row, stage in before)
                if stage not in row:
                    continue
                a, b = before[stage]["artifact"], row[stage]["artifact"]
                self.assertEqual(before[stage]["oracle"] | {"binary_sha256":b["executable"]["sha256"]},
                                 row[stage]["oracle"])
                if row["profile"] == "fast":
                    self.assertEqual(a,b)
                    continue
                self.assertIn(b["module"]["bytes"] - a["module"]["bytes"], [140,144])
                for field in ("module","executable"):
                    self.assertNotEqual(a[field]["sha256"], b[field]["sha256"])

    def test_proof_transition(self):
        rows = [r for r in REPORT["observations"] if r["state"] == proof_edit.STATE]
        self.assertEqual(len(rows), 4)
        for row in rows:
            prime, attempt = row["prime"], row["attempt"]
            self.assertEqual(prime["artifact"], attempt["artifact"])
            self.assertEqual(prime["proof"]["replayed"], 8)
            self.assertEqual(attempt["proof"]["replayed"], 9)
            before, after = (proof_edit.inputs(flag)[1] for flag in (False, True))
            self.assertEqual(after.count(proof_edit.ADDED), 1)
            self.assertEqual(before, after.replace(proof_edit.ADDED, b""))
            for key in ("source_sha256","manifest_sha256","prefix_sha256","script_sha256"):
                self.assertNotEqual(prime["proof"][key], attempt["proof"][key])
        with self.assertRaises(ValueError):
            proof_edit.edit(read(source("lfetch")) + b" ")

    def test_proof_tampering(self):
        for issue in ("proof", "source", "script", "time", "provider", *proof_edit.STREAMS):
            report = copy.deepcopy(REPORT)
            row = next(r for r in report["observations"] if r["state"] == proof_edit.STATE)
            if issue == "proof":
                row["attempt"]["proof"] = row["prime"]["proof"]
            elif issue == "time":
                row["edit_finished_ns"] = row["attempt"]["end_ns"]
            elif issue in ("source","script","provider"):
                key = dict(source=source("lfetch"),script=proof_edit.SCRIPT,provider=".venv/bin/z3")[issue]
                row["after"][key]["sha256"] = "3"*64
            else:
                steps = row["attempt"]["commands"]
                cmd = next(s for s in steps if s["phase"] == issue)
                data = base64.b64decode(cmd["stdout"]["base64"])
                if issue == "helper_replay":
                    data = data.replace(b"unsat", b"unknown", 1)
                elif issue == "helper_export":
                    data = data.replace(proof_edit.ADDED, b"")
                else:
                    data = data.replace(b"overspend", b"renamed")
                cmd["stdout"] = dict(bytes=len(data), sha256=sha(data),
                                     base64=base64.b64encode(data).decode())
            reseal(row, "trace_sha256")
            reseal(report, "report_sha256")
            with self.subTest(issue=issue), self.assertRaises(ValueError):
                verify(canonical(report), META, PLANS)

    def test_cold_receipts(self):
        rows = [r for r in REPORT["observations"] if r["state"] == cold.STATE]
        self.assertEqual(len(rows), 12)
        for row in rows:
            self.assertNotIn("kern", row["before"])
            self.assertEqual(row["before"], row["prepared"])
            self.assertEqual(row["attempt"]["commands"][0]["phase"], "compiler_assemble")
            self.assertNotIn("prime", row)
        for action in ("source", "object", "seed", "prebuilt", "dynamic", "loader", "deps", "link", "clock"):
            report = copy.deepcopy(REPORT)
            item = next(r for r in report["observations"] if r["state"] == cold.STATE)
            boot = item["attempt"]["bootstrap"]
            commands = item["attempt"]["commands"]
            if action == "source":
                item["prepared"]["native/task/runtime.s"]["sha256"] = "4"*64
            elif action == "object":
                boot["files"]["build/kern.o"]["sha256"] = "4"*64
            elif action == "seed":
                item["before"]["build/kern.o"] = boot["files"]["build/kern.o"]
            elif action == "prebuilt":
                item["before"]["kern"] = boot["files"]["kern"]
            elif action == "dynamic":
                boot["application_segments"].append(2)
            elif action == "loader":
                boot["compiler_segments"].append(3)
            elif action == "deps":
                boot["dependencies"] = boot["dependencies"].replace("src/task.s", "src/bogus.s")
            elif action == "link":
                commands[1]["argv"].append("-lc")
            elif action == "clock":
                item["intent_ns"] = commands[1]["end_ns"]
            reseal(item, "trace_sha256")
            reseal(report, "report_sha256")
            with self.subTest(action=action), self.assertRaises(ValueError):
                verify(canonical(report), META, PLANS)

    def test_profile_substitution(self):
        for phase in ("prime", "attempt"):
            for action in ("check", "compile", "profile"):
                report = copy.deepcopy(REPORT)
                item = next(r for r in report["observations"]
                            if r["profile"] == "optimized" and r["state"] == "no_change")
                if action == "profile":
                    item["profile"] = "fast"
                else:
                    argv = next(c["argv"] for c in item[phase]["commands"] if c["phase"] == action)
                    argv.remove("--opt")
                reseal(item, "trace_sha256")
                reseal(report, "report_sha256")
                with self.assertRaisesRegex(ValueError, "profile mismatch|changed command"):
                    verify(canonical(report), META, PLANS)

    def test_duplicate_and_corrupt_bytes(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            verify(b'{"scored":false,' + DATA[1:], META, PLANS)
        with self.assertRaisesRegex(ValueError, "stale report_sha256"):
            verify(DATA.replace(b'"scored":false', b'"scored":true', 1), META, PLANS)

    def test_rehashed_omissions_and_profile_aliases(self):
        for issue in ("hidden", "missing", "profile", "edited", "cold", "compiler", "empty", "host", "tool",
                      "truncated", "commands", "clock", "usage", "oracle"):
            with self.subTest(issue=issue):
                report = copy.deepcopy(REPORT)
                state = "clean_app" if issue == "cold" else "local_edit"
                row = next(obs for obs in report["observations"] if obs["state"] == state)
                cmd = row["attempt"]["commands"][0]
                if issue == "hidden":
                    report["omitted"].pop()
                if issue == "missing":
                    report["observations"].pop()
                if issue == "profile":
                    report["profile"] = "optimized"
                if issue == "host":
                    report["machine"]["role"] = "H1"
                if issue == "tool":
                    report["tools"].pop("python")
                if issue == "edited":
                    row["after"][source(row["program"])] = row["before"][source(row["program"])]
                if issue == "cold":
                    row["before"] = row["after"]
                if issue == "compiler":
                    row["prepared"]["kern"]["sha256"] = "0" * 64
                if issue == "empty":
                    row["cache"] = {}
                if issue == "truncated":
                    cmd["stderr"]["base64"] = ""
                if issue == "commands":
                    row["attempt"]["commands"].pop(0)
                if issue == "clock":
                    cmd["start_ns"] = cmd["end_ns"] + 1
                if issue == "usage":
                    cmd["maxrss_kib"] = -1
                if issue == "oracle":
                    row["attempt"]["oracle"]["checks"] = 0
                reseal(row, "trace_sha256")
                reseal(report, "report_sha256")
                with self.assertRaises(ValueError):
                    verify(canonical(report), META, PLANS)

    def test_oracle_rejects_partial_and_wrong_identity(self):
        for row in REPORT["observations"][:len(RUNNABLE)]:
            item = row["attempt"]["oracle"]
            binary = item["binary_sha256"]
            for field, value in (("checks", item["checks"] - 1), ("binary_sha256", "0" * 64),
                                 ("scored", True), ("failed", ["one"]), ("mode", "supplemental_emulation")):
                with self.assertRaises(ValueError):
                    validate_oracle(canonical(dict(item, **{field: value})), row["program"], binary)


@unittest.skipUnless(LOCAL, "build kern on Linux x86-64 and run as a regular user")
class LocalExecution(unittest.TestCase):
    def test_false_transfer_proof_keeps_validated_module(self):
        original = read(source("lfetch"))
        revised = proof_edit.edit(original)
        false_claim = b"n<0 || n>left || left-n>0"
        with tempfile.TemporaryDirectory() as d:
            path, module = Path(d)/"subject.kn", Path(d)/"app.ktm"
            for profile in ([], ["--opt"]):
                cmd = [ROOT/"kern","build",path,"--io","--net",*profile,"-o",module]
                path.write_bytes(original)
                subprocess.run(cmd,check=True,capture_output=True,timeout=15)
                accepted = module.read_bytes()
                path.write_bytes(revised)
                subprocess.run(cmd,check=True,capture_output=True,timeout=15)
                self.assertEqual(module.read_bytes(), accepted)
                path.write_bytes(revised.replace(proof_edit.CLAIM, false_claim))
                proc = subprocess.run(cmd,capture_output=True,timeout=15)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn(b"E36 proof failed", proc.stderr)
                self.assertEqual(module.read_bytes(), accepted)

    def test_cold_without_existing_compiler(self):
        plans = [p for p in PLANS if p["catalog"]["id"] == "BS-BUILD-0008"]
        report = execute(META, plans, Path("/nonexistent"), 1)
        self.assertEqual(report["errors"], [])
        self.assertIsNone(report["compiler_sha256"])
        self.assertEqual(verify(canonical(report), META, PLANS)["checked_observations"], 1)

    def test_repeat_four_states_and_preserve_checkout(self):
        original = read(source("lgrep"))
        active = [p for p in RUNNABLE if p["details"]["program"] == "lgrep"]
        report = execute(META, active, ROOT / "kern", 2)
        self.assertEqual(report["errors"], [])
        self.assertEqual(verify(canonical(report), META, PLANS)["checked_observations"], 16)
        self.assertEqual(original, read(source("lgrep")))

    def test_false_compiler_success_and_real_failure_retained(self):
        selection = [p for p in RUNNABLE if p["details"]["program"] == "lgrep"
                     and p["catalog"]["parameters"]["build_state"] == "clean_app"]
        self.assertEqual(len(selection), 2)
        for path in (Path("/bin/true"), Path("/bin/false")):
            report = execute(META, selection, path, 1)
            self.assertEqual(len(report["errors"]), 2)
            self.assertCountEqual([r["profile"] for r in report["observations"]], ["fast", "optimized"])
            for row in report["observations"]:
                self.assertEqual(row["public_control"], "error")
                self.assertEqual(row["attempt"]["commands"][0]["exit"], int(path.name == "false"))
            with self.assertRaises(ValueError):
                verify(canonical(report), META, PLANS)

    def test_real_output_corruption(self):
        self.assertEqual(crc32c(b"123456789"), 0xe3069283)
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "build").mkdir()
            output = tree / "build/lgrep"
            subprocess.run([ROOT / "kern", "build", ROOT / source("lgrep"), "--io", "--workers",
                            "--no-solver", "-o", output], check=True, timeout=30)
            validate_image(tree, "lgrep")
            data = bytearray(output.read_bytes())
            data[200] ^= 1
            output.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "damaged compiler output"):
                validate_image(tree, "lgrep")


if __name__ == "__main__":
    unittest.main()
