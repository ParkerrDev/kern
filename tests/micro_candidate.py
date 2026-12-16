"""Extra differential probes for the KERNMIC1 implementation, outside the catalog."""
from itertools import product
from pathlib import Path
import random
import struct
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation.micro import map_workloads, ordering
from evaluation.micro.candidate import PROJECT, collect, invoke
from evaluation.micro.generate import MASK, OPS, vector
from evaluation.micro.oracle import HEADER, MAGIC, answer
from evaluation.micro.probes import extra
from call_registers import replay_model
from decimal_fields import test_decimal
from direct_map import test_direct
from field_streams import test_streams
from radix import test_radix
from map_rows import test_rows
from maps import test_maps
from slices import test_slices


def probes():
    for study in (map_workloads, ordering):
        for name in study.CASES:
            item,_,_ = study.request(name)
            yield item.operation, item.packet
    for item in extra():
        yield item.operation, item.packet
    rng = random.Random(357821)
    for op in OPS:
        for size in (0, 1, 4, 7, 8, 9, 15, 16, 17, 48, 1024, 8192):
            offset = rng.randrange(16)
            a, b = (rng.randbytes(size+offset+7) for _ in range(2))
            yield op, vector("", op, a, b, offset=offset, n=size, needle=rng.randrange(256)).packet
        for fields in [(MASK,0,0,0,0), (0,MASK,0,0,0), (0,0,MASK,1,0),
                       (0,0,0,MASK,0), (0,0,0,0,256), (0,0,0,0,MASK)]:
            yield op, HEADER.pack(MAGIC,*fields)
        for raw in (b"", b"!"*48, HEADER.pack(MAGIC,0,0,0,0,0)+b"x"):
            yield op, raw
    for token in (b"-0", b"0", b"0000000000000000000", b"9223372036854775807",
                  b"-9223372036854775808", b"9223372036854775808", b"-9223372036854775809",
                  b"9999999999999999999a", b"99999999999999999999", b"-", b"+2", b"", b"\0"):
        for suffix in (b"\n", b"\n1", b"\n1\n"):
            yield "integer_parse", vector("", "", b"12\n"+token+suffix).packet
    yield "integer_parse", vector("", "", b"0\n"*524288).packet
    for op in ("checked_add_loop", "modular_add_loop"):
        for boundary in ((1<<63)-1, -(1<<63)):
            for delta in (-1,0,1):
                yield op, vector("", "", struct.pack("<qqq",boundary,delta,-delta)).packet
    # Duplicate keys, zero values, opaque tags and maximum u32 in the same packet.
    keys = (0, 2**32-1, 512, 0, 512, 512)
    records = b"".join(struct.pack("<4I", key, i, 0, 2**32-1) for i,key in enumerate(keys))
    for op in ("hash_map_lookup", "stable_sort"):
        yield op, vector("", "", b"abc"+records, offset=3).packet
    # Both sides of every growth threshold. The first cluster starts in the
    # last bucket, wraps, and replaces its first record with a zero value.
    for n in sorted({65536} | {2**bits+d for bits in range(8,16) for d in (0,1)}):
        data = bytearray(16*n)
        for i in range(n):
            group,lane = divmod(i,16)
            start = 2**32-1-32*group
            key = start-(lane%15)*131072
            value = 0 if lane==15 else i+1
            struct.pack_into("<4I",data,16*i,key,value,key,start-15*131072)
        yield "hash_map_lookup", vector("", "", bytes(data)).packet


with tempfile.TemporaryDirectory(dir=PROJECT/"build") as tmp:
    replay_model(Path(tmp), "Micro", {
        "propext": "combine skip low_mul",
        "propext, Quot.sound": "truncate_mask byte_mask eight_stage magnitude",
        "propext, Classical.choice, Quot.sound": (
            "signed_test every_sum one_bit split_mask peel repeat_peel eight_digits four_digits "
            "stride keep pair_stage group_stage eight_result low_pairs low_groups four_result "
            "extent parse_eight parse_four entry_bytes"),
    })
    replay_model(Path(tmp), "Slices", {
        "propext": "mask_ok skip_equal first_mismatch skip_blocks fold_residue",
        "propext, Quot.sound": "within arm_lane all_lanes append_checked ordered push_total modular_correct zero_seed fold_halves seeded highBits",
        "propext, Classical.choice, Quot.sound": "range_guard word_width x86_lane signed_correct biased smallBlock align_prefix group_plan full_group retained_order second_window",
    })
    replay_model(Path(tmp), "Probing", {
        "propext": "cycle_all covers_write",
        "propext, Quot.sound": "route_index probe_bound capacity",
        "propext, Classical.choice, Quot.sound": (
            "first_mask step_mask terminates same_key other_key update last_wins "
            "build query from_empty program"),
    })
    replay_model(Path(tmp), "Map32", {
        "": "absent_when_exhausted",
        "propext": "stays_fit",
        "propext, Quot.sound": (
            "empty marker count_outside count_write count_bound exhausted cleared stays_inactive "
            "vacancy all_used"),
        "propext, Classical.choice, Quot.sound": (
            "word initial location insert reply same_route packed_lookup no_slot store reset"),
    })
    replay_model(Path(tmp), "MapRows", {
        "propext, Quot.sound": "encode readable",
        "propext, Classical.choice, Quot.sound": (
            "field_bound zero_extended decode host_guard arm_guard advance step batch fallback "
            "field_width rows_fit checked"),
    })
    replay_model(Path(tmp), "DirectMap", {
        "propext": "pairOrder",
        "propext, Quot.sound": "cleared negative skip lane wrappedLane signLane retryCandidate highImmediate spanIndex narrowMask narrowLoad pairProbe highUnsigned",
        "propext, Classical.choice, Quot.sound": (
            "header preserve sequence one_slot correct unpack mask fields presence untouchedPair threshold replacement "
            "candidate candidateReply spanHome spanAdvance spanEnd spanLimit reserveFour "
            "taggedIndex zeroLookup tagSign scalarStop pairBound highSigned highFrame "
            "pairStride splitHome sameReply writerTag writerDelta writerCommit reserveEight nearHit shortSpan scalarGroup clearPair highArithmetic taggedReplace neighborReply scalarCandidate tagPair repeatColumn repeatStep frontReply compactWindow compactReply compactOffset"),
    })
    replay_model(Path(tmp), "Decimal", {
        "propext": "append pad",
        "propext, Quot.sound": (
            "loads covered bound magnitude short_field scalar halves halves_value decode short_decode"),
        "propext, Classical.choice, Quot.sound": (
            "scalarTail length_guard lane clamp stages packed in_range bitcasts same_digit convert_value correct"),
    })
    replay_model(Path(tmp), "FieldStream", {
        "": "grammar",
        "propext": "thresholds",
        "propext, Quot.sound": "internal_width aligned joined short_limit ascii_bound count payload atomic",
        "propext, Classical.choice, Quot.sound": (
            "has_separator reads mask_window digit_order ascii_order groups refines first_error success"),
    })
    replay_model(Path(tmp), "ByteScan", {
        "": "raced scan_defer",
        "propext": "absent filter pending provisional exclusive_store",
        "propext, Quot.sound": "combined nibbles before_xgetbv maximum publish resume_probe retained_hit selected_hit bounded_total",
        "propext, Classical.choice, Quot.sound": (
            "first_bit arm_offset x86_offset ordered bounds prefix_len alignment rewind "
            "long_result result_range before_avx resolve first_group after_prefix third_group restart_result "
            "double_group final_group narrow_start narrow_result second_restart probe_window probe_hit probe_resume narrow_group narrow_tail "
            "private_byte dispatch required_bits dispatch_budget bounded_limit broadcast third_restart scan_end"),
    })
    replay_model(Path(tmp), "ByteCopy", {
        "propext, Quot.sound": "touchesFit",
        "propext, Classical.choice, Quot.sound":
            "forward backward increasing decreasing early pages page_step tileStep disjointTail tiledCopy alignment window window_step ends middle snapshot forwardTail reverseWindow groupOrder alignedGroups forwardLimit closeGap closeGroup sameLane",
    })
    replay_model(Path(tmp), "ByteOrder", {
        "propext": "self earlier reverse_seed suffix_flag",
        "propext, Quot.sound": "prefix_lines prefix_limit pack_bound significant wide_lanes pair_lanes word_flags before_probe all_bits screen_result sentinel pair_address sample_offset suffix_range close_budget",
        "propext, Classical.choice, Quot.sound": (
            "carries locate all_equal order_at word_order selected vector_order unequal "
            "ordered_groups aligned final_window two_words probe_correct windows edges_correct bulk "
            "short_words narrow_restart bulk_suffix prefix_windows residue_window sse_suffix "
            "narrow_batch probe_restart screen_plan narrow_retry avx_start avx_group avx_retry pair_order sentinel_order pair_result shared_extent order_byte "
            "stride_step prefix_width prefix_masks prefix_last sample_count probe_remaining reverse_count retry_rank reverse_range cursor_bin head_difference reverse_group "
            "first_padded compact_equal compact_mask sample_ready hint_position wide_cooldown suffix_order "
            "word_lane word_hint prefix_hints split_range split_lines split_mask word_select word_result"),
    })
    replay_model(Path(tmp), "Radix", {
        "": "digit_bound copy",
        "propext": "part_digit",
        "propext, Quot.sound": "reverse part_or part_xor constant_byte lanes",
        "propext, Classical.choice, Quot.sound": (
            "guard extend major separate partition partial_perm pass_perm cursor in_bounds "
            "pass_order pass_keep skip permutation ordered stable_filter sort "
            "selective_sort key_mask masked fast_sort"),
    })
    test_radix(Path(tmp))
    test_streams(Path(tmp))
    test_decimal(Path(tmp))
    test_maps(Path(tmp))
    test_rows(Path(tmp))
    test_direct(Path(tmp))
    test_slices(Path(tmp))
    for arch, opt in product(("x86_64", "aarch64"), (False, True)):
        work = Path(tmp)/arch/("optimized" if opt else "fast")
        run = collect(work, arch, arch == "aarch64", opt)
        print(arch, work.name, len(run["cases"]), "public CPU cases checked")
        command = (["qemu-aarch64-static"] if run["emulated"] else []) + [work/"kernels"]
        for i, (operation, packet) in enumerate(probes(), 1):
            received = invoke(command,operation,packet)
            wanted = answer(operation,packet)
            if received != wanted:
                raise AssertionError((arch,operation,i,packet[:72],received[:32],wanted[:32]))
        print(arch, i, "extra envelope, operation and error-order checks")
