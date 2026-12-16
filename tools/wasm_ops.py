"""Rebuild stream primitives with WABT. End users only need the checked-in include.

Each template is a leaf. dropbefore uses shuffle controls and crcbytes uses four polynomial tables.
Use full-width unsigned bounds before computing any i32 address. The
Wasm stream ABI limits all internal storage to 512 MiB.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

TARGET = Path(__file__).resolve().parents[1] / "src/wasm_ops.inc"


def bounds(base="a", start="i", length="n", *, separate=False):
    # Separate guards let a JIT branch directly on each comparison.
    # Keep the denser combined form where no gain has been measured.
    return f"""
    local.get ${start} local.get ${base}cap i64.gt_u
    {"if unreachable end" if separate else ""}
    local.get ${length} local.get ${base}cap local.get ${start} i64.sub i64.gt_u
    {"" if separate else "i32.or"} if unreachable end
    local.get ${base} local.get ${start} i64.add i32.wrap_i64 local.set ${base}p
    """


def bulk_count(*, words=False):
    # Subtract an all-ones comparison mask to count a match. Each pair
    # handles four vectors per iteration, at most 63 * 4 hits per lane.
    group = []
    for offset in range(0, 128, 32):
        acc = f"$part{offset // 32}"
        group.append(f"""
            local.get {acc}
            local.get $ap v128.load offset={offset} align=1 local.get $needle i8x16.eq i8x16.sub
            local.get $ap v128.load offset={offset+16} align=1 local.get $needle i8x16.eq i8x16.sub
            local.set {acc}""")
    # With the specialized 16-byte tail, a prefix can leave seven
    # masks in place of one bulk step. Delay it until 16 steps fit.
    align_at = 2048 if words else 512
    return f"""
    ;; Consume up to 15 bytes so the long loop starts on a 16-byte boundary.
    ;; The first load is wholly inside the slice. Mask off the unconsumed lanes.
    local.get $left i32.const {align_at} i32.ge_u if
      i32.const 0 local.get $ap i32.sub i32.const 15 i32.and local.tee $mask if
        local.get $ap v128.load align=1 local.get $needle i8x16.eq i8x16.bitmask
        i32.const 1 local.get $mask i32.shl i32.const 1 i32.sub i32.and
        i32.popcnt local.set $hits
        local.get $ap local.get $mask i32.add local.set $ap
        local.get $left local.get $mask i32.sub local.set $left
      end
    end
    loop
      v128.const i64x2 0 0 local.tee $part0 local.tee $part1 local.tee $part2 local.set $part3
      i32.const 8064 local.get $left i32.const -128 i32.and
      local.get $left i32.const 8064 i32.ge_u select local.set $mask
      local.get $ap local.get $mask i32.add local.set $stop
      loop
    """ + "".join(group) + """
        local.get $ap i32.const 128 i32.add local.tee $ap local.get $stop i32.lt_u br_if 0
      end
      ;; Each i16 lane is at most 4 * 252, so signed widening is exact.
      local.get $part0 local.get $part1 i8x16.add i16x8.extadd_pairwise_i8x16_u
      local.get $part2 local.get $part3 i8x16.add i16x8.extadd_pairwise_i8x16_u
      i16x8.add i32x4.extadd_pairwise_i16x8_s
      local.get $total i32x4.add local.set $total
      local.get $left local.get $mask i32.sub local.tee $left
      i32.const 128 i32.ge_u br_if 0
    end
    """ + fold_count(words)


def fold_count(words):
    if words:
        # Each half holds two u32 counts. Even the full count fits in
        # 32 bits, so the low pair sum cannot carry into the high pair.
        # The base parameter is dead after computing the first address.
        return """
        local.get $total i64x2.extract_lane 0 local.get $total i64x2.extract_lane 1
        i64.add local.tee $a local.get $a i64.const 32 i64.shr_u i64.add
        i32.wrap_i64 local.get $hits i32.add local.set $hits
        """
    return """
    ;; Extract once per slice. Each partial sum fits under the input cap.
    local.get $total i32x4.extract_lane 0 local.get $total i32x4.extract_lane 1 i32.add
    local.get $total i32x4.extract_lane 2 local.get $total i32x4.extract_lane 3 i32.add
    i32.add local.get $hits i32.add local.set $hits
    """


def wide_count():
    return """
    ;; Short slices skip both paths. For 128..255 bytes, one group
    ;; of eight masks avoids setting up and reducing vector counters.
    local.get $left i32.const 128 i32.ge_u if
    local.get $left i32.const 256 i32.ge_u if
    """ + bulk_count() + """
    else
      """ + masked_group(128) + """
      local.get $ap i32.const 128 i32.add local.set $ap
      local.get $left i32.const 128 i32.sub local.set $left
    end
    end"""


def masked_group(step):
    part = """local.get $ap v128.load offset={} align=1 local.get $needle
              i8x16.eq i8x16.bitmask i32.popcnt"""
    subtotal = "\n".join(part.format(i) + (" i32.add" if i else "") for i in range(0, step, 16))
    return f"local.get $hits {subtotal} i32.add local.set $hits"


VECTOR_LOCALS = "(local $part0 v128) (local $part1 v128) (local $part2 v128) (local $part3 v128) (local $total v128) (local $stop i32)"


def long_count():
    # All callers have already dispatched on the unsigned 64-bit length.
    # The helper still validates the complete slice and key before a load.
    return f"""
    (local $ap i32) (local $left i32) (local $mask i32) (local $hits i32)
    {VECTOR_LOCALS}
    (local $needle v128)
    {bounds(separate=True)}
    local.get $v i64.const 255 i64.gt_u if unreachable end
    local.get $n i32.wrap_i64 local.set $left
    local.get $v i32.wrap_i64 i8x16.splat local.set $needle
    {bulk_count(words=True)}
    block loop
      local.get $left i32.const 16 i32.lt_u br_if 1
      {masked_group(16)}
      local.get $ap i32.const 16 i32.add local.set $ap
      local.get $left i32.const 16 i32.sub local.set $left
      br 0
    end end
    block (result i32)
      local.get $hits local.get $left i32.eqz br_if 0
      local.get $ap local.get $left i32.add i32.const 16 i32.sub
      v128.load align=1 local.get $needle i8x16.eq i8x16.bitmask
      i32.const 16 local.get $left i32.sub i32.shr_u i32.popcnt i32.add
    end
    i64.extend_i32_u"""


def vector_blocks():
    # Both paths leave fewer than 128 bytes. Handle at most one group
    # of each size. A complete group of 64 can return immediately.
    text = "local.get $v i32.wrap_i64 i8x16.splat local.set $needle" + wide_count()
    text += f"""
        local.get $left i32.const 64 i32.ge_u if
          {masked_group(64)}
          local.get $left i32.const 64 i32.sub local.tee $left i32.eqz if
            local.get $hits i64.extend_i32_u return
          end
          local.get $ap i32.const 64 i32.add local.set $ap
        end"""
    # The remaining length is below 64. Bits 5 and 4 choose the last
    # full vectors. Move only the cursor, then retain the low four bits.
    for step in (32, 16):
        text += f"""
          local.get $left i32.const {step} i32.and if
            {masked_group(step)}
            local.get $ap i32.const {step} i32.add local.set $ap
          end"""
    text += " local.get $left i32.const 15 i32.and local.set $left "
    # A final overlapping group is valid only when the original
    # slice has a full vector. Keep only the still-unseen high lanes.
    return text + """
        local.get $n i64.const 16 i64.ge_u if
          local.get $left if
            local.get $ap local.get $left i32.add i32.const 16 i32.sub
            v128.load align=1 local.get $needle i8x16.eq i8x16.bitmask
            i32.const 16 local.get $left i32.sub i32.shr_u i32.popcnt
            local.get $hits i32.add local.set $hits
          end
          local.get $hits i64.extend_i32_u return
        end"""


def count_blocks(vector):
    if vector:
        return vector_blocks()
    # A low seven-bit byte plus 127 sets its top bit iff nonzero.
    # No byte can carry. OR in the original high bit before inverting.
    text = "local.get $v i64.const 0x0101010101010101 i64.mul local.set $key"
    part = """local.get $ap i64.load offset={} align=1 local.get $key i64.xor local.tee $x
              i64.const 0x7f7f7f7f7f7f7f7f i64.and i64.const 0x7f7f7f7f7f7f7f7f i64.add
              local.get $x i64.or i64.const 0x8080808080808080 i64.and i64.popcnt i32.wrap_i64
              i32.const 8 i32.sub"""
    for step in (16, 8):
        subtotal = "\n".join(part.format(i) + (" i32.add" if i else "") for i in range(0, step, 8))
        text += f"""
          local.get $left i32.const {step} i32.ge_u if
            loop
              local.get $hits {subtotal} i32.sub local.set $hits
              local.get $ap i32.const {step} i32.add local.set $ap
              local.get $left i32.const {step} i32.sub local.tee $left
              i32.const {step} i32.ge_u br_if 0
            end
          end"""
    return text


def scan(which, vector):
    reverse, count = which == "last", which == "count"
    move_back = "local.get $ap i32.const 16 i32.sub local.tee $ap" if reverse else "local.get $ap"
    group = ""
    if count:
        group = count_blocks(vector)
    elif vector:
        action = {
            "first": """local.tee $mask if
                local.get $ap local.get $mask i32.ctz i32.add local.get $a i32.wrap_i64 i32.sub
                i64.extend_i32_u return end""",
            "last": """local.tee $mask if
                local.get $ap i32.const 31 i32.add local.get $mask i32.clz i32.sub
                local.get $a i32.wrap_i64 i32.sub i64.extend_i32_u return end""",
        }[which]
        group = f"""
        local.get $v i32.wrap_i64 i8x16.splat local.set $needle
        block loop
          local.get $left i32.const 16 i32.lt_u br_if 1
          {move_back} v128.load align=1 local.get $needle i8x16.eq i8x16.bitmask
          {action}
          {'' if reverse else 'local.get $ap i32.const 16 i32.add local.set $ap'}
          local.get $left i32.const 16 i32.sub local.set $left br 0
        end end"""
    return f"""
    (local $ap i32) (local $left i32) (local $mask i32) (local $hits i32)
    {'(local $key i64) (local $x i64)' if count and not vector else ''}
    {VECTOR_LOCALS if count and vector else ''}
    {'(local $needle v128)' if vector else ''}
    {bounds(separate=count and vector)}
    local.get $v i64.const 255 i64.gt_u if unreachable end
    local.get $n i32.wrap_i64 local.set $left
    {'local.get $ap local.get $left i32.add local.set $ap' if reverse else ''}
    {group}
    block loop
      local.get $left i32.eqz br_if 1
      {'local.get $ap i32.const 1 i32.sub local.set $ap' if reverse else ''}
      local.get $ap i32.load8_u local.get $v i32.wrap_i64 i32.eq
      {'local.get $hits i32.add local.set $hits' if count else
        'if local.get $ap i64.extend_i32_u local.get $a i64.sub return end'}
      {'' if reverse else 'local.get $ap i32.const 1 i32.add local.set $ap'}
      local.get $left i32.const 1 i32.sub local.set $left br 0
    end end
    {'local.get $hits i64.extend_i32_u' if count else 'local.get $i local.get $n i64.add'}
    """


def find_run(vector):
    # Select one of 32 bitmap bytes and a bit for each lane. A
    # swizzle outside its 16-byte half contributes zero.
    wide = """
    local.get $width i64.const 8 i64.le_u if
      local.get $b i32.wrap_i64 v128.load local.set $low
      local.get $b i32.wrap_i64 v128.load offset=16 local.set $high
      block loop
        local.get $end local.get $ap i32.sub i32.const 16 i32.lt_u br_if 1
        local.get $ap v128.load local.tee $bytes i32.const 3 i8x16.shr_u local.set $index
        local.get $low local.get $index i8x16.swizzle
        local.get $high local.get $index i32.const 16 i8x16.splat i8x16.sub i8x16.swizzle
        v128.or
        v128.const i8x16 1 2 4 8 16 32 64 128 1 2 4 8 16 32 64 128
        local.get $bytes i32.const 7 i8x16.splat v128.and i8x16.swizzle local.tee $bits
        v128.and local.get $bits i8x16.eq i8x16.bitmask local.tee $mask if
          local.get $mask local.set $shift
          local.get $width i32.wrap_i64 local.set $left
          block loop
            local.get $left i32.const 1 i32.eq br_if 1
            local.get $shift i32.const 1 i32.shr_u local.tee $shift
            local.get $mask i32.and local.tee $mask i32.eqz br_if 1
            local.get $left i32.const 1 i32.sub local.set $left br 0
          end end
          local.get $mask if
            local.get $ap local.get $mask i32.ctz i32.add i64.extend_i32_u local.get $a i64.sub return
          end
        end
        local.get $ap i32.const 17 i32.add local.get $width i32.wrap_i64 i32.sub local.set $ap
        br 0
      end end
    end""" if vector else ""
    return f"""
    (local $ap i32) (local $end i32) (local $c i32) (local $run i64)
    {'(local $bytes v128) (local $index v128) (local $low v128) (local $high v128) (local $bits v128)' if vector else ''}
    {'(local $mask i32) (local $left i32) (local $shift i32)' if vector else ''}
    {bounds()}
    local.get $bcap i64.const 32 i64.lt_u if unreachable end
    local.get $width i64.const 0 i64.lt_s if unreachable end
    local.get $width i64.eqz if local.get $i return end
    local.get $width local.get $n i64.gt_u if local.get $i local.get $n i64.add return end
    local.get $ap local.get $n i32.wrap_i64 i32.add local.set $end
    {wide}
    block loop
      local.get $ap local.get $end i32.eq br_if 1
      local.get $b i32.wrap_i64 local.get $ap i32.load8_u local.tee $c i32.const 3 i32.shr_u
      i32.add i32.load8_u local.get $c i32.const 7 i32.and i32.shr_u i32.const 1 i32.and
      if
        local.get $run i64.const 1 i64.add local.tee $run local.get $width i64.eq if
          local.get $ap i32.const 1 i32.add i64.extend_i32_u local.get $a i64.sub local.get $width i64.sub return
        end
      else
        i64.const 0 local.set $run
      end
      local.get $ap i32.const 1 i32.add local.set $ap br 0
    end end
    local.get $i local.get $n i64.add"""


def find_skip(vector):
    # Skip entire groups, then search the winning group and tail bytewise.
    group = """
    local.get $v i32.wrap_i64 i8x16.splat local.set $key
    block loop
      local.get $end local.get $ap i32.sub i32.const 16 i32.lt_u br_if 1
      local.get $ap v128.load align=1 local.get $key i8x16.eq i8x16.bitmask
      i32.popcnt i64.extend_i32_u local.tee $hits local.get $skip i64.gt_u br_if 1
      local.get $skip local.get $hits i64.sub local.set $skip
      local.get $ap i32.const 16 i32.add local.set $ap br 0
    end end""" if vector else ""
    return f"""
    {'(local $key v128) (local $hits i64)' if vector else ''}
    (local $ap i32) (local $end i32)
    {bounds()}
    local.get $v i64.const 255 i64.gt_u
    local.get $skip i64.const 0 i64.lt_s i32.or if unreachable end
    local.get $ap local.get $n i32.wrap_i64 i32.add local.set $end
    {group}
    block loop
      local.get $ap local.get $end i32.eq br_if 1
      local.get $ap i32.load8_u local.get $v i32.wrap_i64 i32.eq if
        local.get $skip i64.eqz br_if 2
        local.get $skip i64.const 1 i64.sub local.set $skip
      end
      local.get $ap i32.const 1 i32.add local.set $ap br 0
    end end
    local.get $ap i64.extend_i32_u local.get $a i64.sub
    """


def pair(sad, vector):
    group, locals_ = "", ""
    if vector:
        if sad:
            # Accumulate in i64 lanes. A 512 MiB slice can exceed 32 bits.
            locals_ = "(local $x v128) (local $y v128) (local $acc v128) (local $diff v128)"
            op = """
            local.get $ap v128.load align=1 local.set $x
            local.get $bp v128.load align=1 local.set $y
            local.get $x local.get $y i8x16.sub_sat_u
            local.get $y local.get $x i8x16.sub_sat_u v128.or
            i16x8.extadd_pairwise_i8x16_u i32x4.extadd_pairwise_i16x8_u local.set $diff
            local.get $diff i64x2.extend_low_i32x4_u
            local.get $diff i64x2.extend_high_i32x4_u i64x2.add
            local.get $acc i64x2.add local.set $acc"""
        else:
            op = """
            local.get $ap v128.load align=1 local.get $bp v128.load align=1
            i8x16.ne i8x16.bitmask local.tee $mask if
              local.get $mask i32.ctz local.set $mask
              local.get $ap local.get $mask i32.add i32.load8_u
              local.get $bp local.get $mask i32.add i32.load8_u
              i32.lt_u if i64.const -1 return end i64.const 1 return
            end"""
        group = f"""
        block loop
          local.get $left i32.const 16 i32.lt_u br_if 1
          {op}
          local.get $ap i32.const 16 i32.add local.set $ap
          local.get $bp i32.const 16 i32.add local.set $bp
          local.get $left i32.const 16 i32.sub local.set $left br 0
        end end"""
        if sad:
            group += """
            local.get $acc i64x2.extract_lane 0 local.get $acc i64x2.extract_lane 1
            i64.add local.set $total"""
    action = """
        local.get $d i32.const 31 i32.shr_s local.tee $mask
        local.get $d i32.xor local.get $mask i32.sub i64.extend_i32_u
        local.get $total i64.add local.set $total""" if sad else """
        local.get $d if
          i64.const -1 i64.const 1 local.get $d i32.const 0 i32.lt_s select return
        end"""
    return f"""
    (local $ap i32) (local $bp i32) (local $left i32) (local $d i32) (local $mask i32)
    (local $total i64) {locals_}
    {bounds()} {bounds("b", "j")}
    local.get $n i32.wrap_i64 local.set $left
    {group}
    block loop
      local.get $left i32.eqz br_if 1
      local.get $ap i32.load8_u local.get $bp i32.load8_u i32.sub local.set $d
      {action}
      local.get $ap i32.const 1 i32.add local.set $ap
      local.get $bp i32.const 1 i32.add local.set $bp
      local.get $left i32.const 1 i32.sub local.set $left br 0
    end end
    local.get $total"""


def pair_search():
    # A two-byte pattern needs no interior check. Test four groups in
    # order, advancing only when the entire preceding group missed.
    group = """
              local.get $ap v128.load align=1 local.get $first i8x16.eq
              local.get $ap v128.load offset=1 align=1 local.get $final i8x16.eq
              v128.and i8x16.bitmask local.tee $mask br_if $pair
              local.get $ap i32.const 16 i32.add local.set $ap"""
    return f"""
        local.get $span i32.const 1 i32.eq if
          block $short
            block $pair
              local.get $ap i32.const 63 i32.add local.get $last i32.gt_u br_if $short
              loop $pairs{group * 4}
                local.get $ap i32.const 63 i32.add local.get $last i32.le_u br_if $pairs
                local.get $ap i32.const 15 i32.add local.get $last i32.gt_u br_if $tail
                br $short
              end
            end
            local.get $ap local.get $mask i32.ctz i32.add
            i64.extend_i32_u local.get $a i64.sub return
          end
        end"""


def pattern_filter():
    # Sixteen possible starts, from ap through ap+15. Compare the
    # endpoints in parallel. For longer patterns check surviving interiors
    # in ascending order, clearing the lowest candidate after a mismatch.
    return f"""
      local.get $ap i32.const 15 i32.add local.get $last i32.le_u if
        local.get $width i32.wrap_i64 i32.const 1 i32.sub local.set $span
        local.get $bp v128.load8_splat local.set $first
        local.get $bp local.get $span i32.add v128.load8_splat local.set $final
        block $tail{pair_search()}
        loop $groups
          local.get $ap v128.load align=1 local.get $first i8x16.eq
          local.get $ap local.get $span i32.add v128.load align=1 local.get $final i8x16.eq
          v128.and i8x16.bitmask local.tee $mask if
            ;; With one or two bytes there is no interior to verify.
            local.get $span i32.const 1 i32.le_u if
              local.get $ap local.get $mask i32.ctz i32.add
              i64.extend_i32_u local.get $a i64.sub return
            end
            loop $matches
              local.get $ap local.get $mask i32.ctz i32.add local.set $pos
              block $miss
                i32.const 1 local.set $k
                block $found loop
                  local.get $k local.get $span i32.ge_u br_if $found
                  local.get $pos local.get $k i32.add i32.load8_u
                  local.get $bp local.get $k i32.add i32.load8_u i32.ne br_if $miss
                  local.get $k i32.const 1 i32.add local.set $k br 0
                end end
                local.get $pos i64.extend_i32_u local.get $a i64.sub return
              end
              local.get $mask local.get $mask i32.const 1 i32.sub i32.and
              local.tee $mask br_if $matches
            end
          end
          local.get $ap i32.const 16 i32.add local.tee $ap
          i32.const 15 i32.add local.get $last i32.le_u br_if $groups
        end end
        local.get $ap local.get $last i32.gt_u if local.get $i local.get $n i64.add return end
      end"""


def pattern(vector):
    extra = """(local $mask i32) (local $pos i32) (local $span i32)
               (local $first v128) (local $final v128)""" if vector else ""
    return f"""
    (local $ap i32) (local $bp i32) (local $last i32) (local $k i32)
    {extra}
    {bounds()} {bounds("b", "j", "width")}
    local.get $width local.get $n i64.le_u if
      local.get $width i64.eqz if local.get $i return end
      local.get $ap local.get $n local.get $width i64.sub i32.wrap_i64 i32.add local.set $last
      {pattern_filter() if vector else ""}
      local.get $width i64.const 2 i64.eq if
        local.get $bp i32.load16_u align=1 local.set $k
        loop
          local.get $ap i32.load16_u align=1 local.get $k i32.eq if
            local.get $ap i64.extend_i32_u local.get $a i64.sub return
          end
          local.get $ap i32.const 1 i32.add local.tee $ap local.get $last i32.le_u br_if 0
        end
        local.get $i local.get $n i64.add return
      end
      loop $candidate
        i32.const 0 local.set $k
        block $next loop
          local.get $ap local.get $k i32.add i32.load8_u
          local.get $bp local.get $k i32.add i32.load8_u i32.ne br_if $next
          local.get $k i32.const 1 i32.add local.tee $k local.get $width i32.wrap_i64 i32.lt_u br_if 0
          local.get $ap i64.extend_i32_u local.get $a i64.sub return
        end end
        local.get $ap i32.const 1 i32.add local.tee $ap local.get $last i32.le_u br_if $candidate
      end
    end
    local.get $i local.get $n i64.add"""


def reduction(checked, vector):
    prefix = "i32.const 0 global.set $error" if checked else ""
    group = ""
    if vector:
        group = """
        block loop
          local.get $left i32.const 16 i32.lt_u br_if 1
          local.get $ap v128.load align=1 local.get $acc i64x2.add local.set $acc
          local.get $ap i32.const 16 i32.add local.set $ap
          local.get $left i32.const 16 i32.sub local.set $left br 0
        end end
        local.get $acc i64x2.extract_lane 0 local.get $acc i64x2.extract_lane 1 i64.add local.set $sum"""
    check = """
      local.get $sum local.get $next i64.xor local.get $v local.get $next i64.xor i64.and
      i64.const 0 i64.lt_s if i32.const 75 global.set $error i64.const -75 return end
    """ if checked else ""
    return f"""
    (local $ap i32) (local $left i32) (local $sum i64) (local $next i64) (local $v i64)
    {'(local $acc v128)' if vector else ''}
    {bounds()}
    local.get $n i32.wrap_i64 local.tee $left i32.const 7 i32.and if unreachable end
    {prefix} {group}
    block loop
      local.get $left i32.eqz br_if 1
      local.get $ap i64.load align=1 local.tee $v local.get $sum i64.add local.set $next
      {check}
      local.get $next local.set $sum
      local.get $ap i32.const 8 i32.add local.set $ap
      local.get $left i32.const 8 i32.sub local.set $left br 0
    end end
    local.get $sum"""


def utf8(vector):
    fast = """
      local.get $end local.get $ap i32.sub i32.const 16 i32.ge_u if
        local.get $ap v128.load align=1 i8x16.bitmask i32.eqz if
          local.get $ap i32.const 16 i32.add local.set $ap br $next
        end
      end""" if vector else ""
    return f"""
    (local $ap i32) (local $end i32) (local $lead i32) (local $size i32) (local $b i32)
    {bounds()}
    local.get $ap local.get $n i32.wrap_i64 i32.add local.set $end
    block $done loop $next
      local.get $ap local.get $end i32.eq br_if $done
      {fast}
      local.get $ap i32.load8_u local.tee $lead i32.const 128 i32.lt_u if
        local.get $ap i32.const 1 i32.add local.set $ap br $next
      end
      local.get $lead i32.const 194 i32.sub i32.const 50 i32.gt_u br_if $done
      i32.const 2 local.get $lead i32.const 224 i32.ge_u i32.add
      local.get $lead i32.const 240 i32.ge_u i32.add local.tee $size
      local.get $end local.get $ap i32.sub i32.gt_u br_if $done
      local.get $ap i32.load8_u offset=1 local.tee $b i32.const 192 i32.and i32.const 128 i32.ne br_if $done
      local.get $lead i32.const 224 i32.eq local.get $b i32.const 160 i32.lt_u i32.and br_if $done
      local.get $lead i32.const 237 i32.eq local.get $b i32.const 160 i32.ge_u i32.and br_if $done
      local.get $lead i32.const 240 i32.eq local.get $b i32.const 144 i32.lt_u i32.and br_if $done
      local.get $lead i32.const 244 i32.eq local.get $b i32.const 144 i32.ge_u i32.and br_if $done
      local.get $size i32.const 3 i32.ge_u if
        local.get $ap i32.load8_u offset=2 i32.const 192 i32.and i32.const 128 i32.ne br_if $done
      end
      local.get $size i32.const 4 i32.eq if
        local.get $ap i32.load8_u offset=3 i32.const 192 i32.and i32.const 128 i32.ne br_if $done
      end
      local.get $ap local.get $size i32.add local.set $ap br $next
    end end
    local.get $ap i64.extend_i32_u local.get $a i64.sub"""


def decimal():
    # At most 19 digits fit u64, so validate all digits before checking the sign bit.
    return f"""
    (local $ap i32) (local $end i32) (local $sign i32) (local $digit i32) (local $num i64)
    {bounds()}
    block $bad
      local.get $n i64.eqz br_if $bad
      local.get $ap local.get $n i32.wrap_i64 i32.add local.set $end
      local.get $ap local.get $ap i32.load8_u i32.const 45 i32.eq local.tee $sign i32.add local.set $ap
      local.get $end local.get $ap i32.sub i32.const 1 i32.sub i32.const 18 i32.gt_u br_if $bad
      loop
        local.get $ap i32.load8_u i32.const 48 i32.sub local.tee $digit i32.const 9 i32.gt_u br_if $bad
        local.get $num i64.const 10 i64.mul local.get $digit i64.extend_i32_u i64.add local.set $num
        local.get $ap i32.const 1 i32.add local.tee $ap local.get $end i32.ne br_if 0
      end
      local.get $num i64.const 9223372036854775807 local.get $sign i64.extend_i32_u i64.add i64.gt_u
      if i32.const 75 global.set $error i64.const -75 return end
      i32.const 0 global.set $error
      i64.const 0 local.get $num i64.sub local.get $num local.get $sign select return
    end
    i32.const 22 global.set $error i64.const -22"""


def output(signed, store):
    prefix = "local.get $i local.get $acap i64.gt_u if unreachable end" if store else """
        local.get $fd i64.const 1 i64.ne if unreachable end"""
    minus = "local.get $v i64.const 0 i64.lt_s local.set $minus" if signed else ""
    capacity = "local.get $acap local.get $i i64.sub" if store else "global.get $space"
    address = "local.get $a local.get $i i64.add" if store else "global.get $out"
    result = "local.get $i local.get $len i64.add" if store else """
        global.get $out local.get $len i64.add global.set $out
        global.get $space local.get $len i64.sub global.set $space
        i64.const 0"""
    return f"""
    (local $minus i32) (local $p i32) (local $len i64) (local $digits i64)
    {prefix}
    {minus}
    local.get $minus if i64.const 0 local.get $v i64.sub local.set $v end
    local.get $minus i64.extend_i32_u local.set $len
    local.get $v local.set $digits
    loop
      local.get $len i64.const 1 i64.add local.set $len
      local.get $digits i64.const 10 i64.div_u local.tee $digits i64.eqz i32.eqz br_if 0
    end
    local.get $len {capacity} i64.gt_u if unreachable end
    {address} local.get $len i64.add i32.wrap_i64 local.set $p
    loop
      local.get $p i32.const 1 i32.sub local.tee $p
      local.get $v i64.const 10 i64.rem_u i32.wrap_i64 i32.const 48 i32.add i32.store8
      local.get $v i64.const 10 i64.div_u local.tee $v i64.eqz i32.eqz br_if 0
    end
    local.get $minus if local.get $p i32.const 1 i32.sub i32.const 45 i32.store8 end
    {result}"""


BYTE = """
    local.get $fd i64.const 1 i64.ne
    local.get $v i64.const 255 i64.gt_u i32.or
    global.get $space i64.eqz i32.or if unreachable end
    global.get $out i32.wrap_i64 local.get $v i32.wrap_i64 i32.store8
    global.get $out i64.const 1 i64.add global.set $out
    global.get $space i64.const 1 i64.sub global.set $space
    i64.const 0"""


def invalid(base="a", start="i"):
    return f"""
    local.get ${start} local.get ${base}cap i64.gt_u
    local.get $n local.get ${base}cap local.get ${start} i64.sub i64.gt_u i32.or"""


READ = f"""
    {invalid()} if i64.const -22 return end
    local.get $fd i64.const 0 i64.ne if i64.const -9 return end
    local.get $n global.get $available
    local.get $n global.get $available i64.lt_u select local.set $n
    local.get $a local.get $i i64.add i32.wrap_i64
    global.get $input i32.wrap_i64 local.get $n i32.wrap_i64 memory.copy
    global.get $input local.get $n i64.add global.set $input
    global.get $available local.get $n i64.sub global.set $available
    local.get $n"""


def write(tail):
    copy = """
    global.get $out i32.wrap_i64
    local.get $a local.get $i i64.add i32.wrap_i64 local.get $n i32.wrap_i64 memory.copy"""
    if tail:
        # Only the direct input can be forwarded, and only if it accounts
        # for the entire output. The ordinary entry sets input to storage end.
        copy = f"""
    local.get $a global.get $input i64.eq
    global.get $out global.get $end i64.extend_i32_u i64.eq i32.and
    if
      local.get $a local.get $i i64.add global.set $out
    else
      {copy}
    end"""
    return f"""
    {invalid()}
    local.get $fd i64.const 1 i64.ne i32.or
    local.get $n global.get $space i64.gt_u i32.or if unreachable end
    {copy}
    global.get $out local.get $n i64.add global.set $out
    global.get $space local.get $n i64.sub global.set $space
    i64.const 0"""

COPY = f"""
    {invalid()} {invalid("b", "j")} i32.or if unreachable end
    local.get $a local.get $i i64.add i32.wrap_i64
    local.get $b local.get $j i64.add i32.wrap_i64 local.get $n i32.wrap_i64 memory.copy
    i64.const 0"""


def shuffle_controls():
    # Entry m starts with the ordered indices of the clear bits of m.
    # The unused bytes are overwritten by later groups or the suffix fill.
    for mask in range(256):
        keep = [i for i in range(8) if not (mask & (1 << i))]
        yield bytes(keep).ljust(8, b"\0")


def dropbefore(vector):
    lanes = """
    (local $table i32) (local $mask i32) (local $low i32) (local $high i32)
    (local $first v128) (local $second v128) (local $block v128) (local $packed v128)
    """ if vector else "(local $key i64) (local $word i64)"
    groups = """
    global.get $end i32.const 2048 i32.sub local.set $table
    local.get $x i32.wrap_i64 i8x16.splat local.set $first
    local.get $y i32.wrap_i64 i8x16.splat local.set $second

    ;; Leave an unmodified prefix in place. A group of 64 tests reads 65 bytes.
    block $found
      loop $skip
        local.get $stop local.get $ap i32.sub i32.const 65 i32.lt_u br_if $found
        local.get $ap v128.load offset=0 align=1 local.get $first i8x16.eq
        local.get $ap v128.load offset=1 align=1 local.get $second i8x16.eq v128.and
        local.get $ap v128.load offset=16 align=1 local.get $first i8x16.eq
        local.get $ap v128.load offset=17 align=1 local.get $second i8x16.eq v128.and v128.or
        local.get $ap v128.load offset=32 align=1 local.get $first i8x16.eq
        local.get $ap v128.load offset=33 align=1 local.get $second i8x16.eq v128.and v128.or
        local.get $ap v128.load offset=48 align=1 local.get $first i8x16.eq
        local.get $ap v128.load offset=49 align=1 local.get $second i8x16.eq v128.and v128.or
        v128.any_true br_if $found
        local.get $ap i32.const 64 i32.add local.set $ap
        br $skip
      end
    end
    local.get $ap local.set $dest
    block $tail
      loop $scan
        ;; Sixteen tests need seventeen readable bytes, including a
        ;; successor for lane 15. No store can reach that successor.
        local.get $stop local.get $ap i32.sub i32.const 16 i32.le_u br_if $tail
        local.get $ap v128.load align=1 local.tee $block local.get $first i8x16.eq
        local.get $ap v128.load offset=1 align=1 local.get $second i8x16.eq
        v128.and i8x16.bitmask local.tee $mask
        if
          local.get $mask i32.const 255 i32.and local.set $low
          local.get $mask i32.const 8 i32.shr_u local.set $high
          local.get $block
          local.get $table local.get $high i32.const 3 i32.shl i32.add
          local.get $table local.get $low i32.const 3 i32.shl i32.add v128.load64_zero
          v128.load64_lane 1
          v128.const i64x2 0 0x0808080808080808 i8x16.add
          i8x16.swizzle local.set $packed
          local.get $dest local.get $packed v128.store64_lane align=1 0
          local.get $dest i32.const 8 i32.add local.get $low i32.popcnt i32.sub
          local.tee $dest local.get $packed v128.store64_lane align=1 1
          local.get $dest i32.const 8 i32.add local.get $high i32.popcnt i32.sub local.set $dest
        else
          local.get $dest local.get $ap i32.ne if
            local.get $dest local.get $block v128.store align=1
          end
          local.get $dest i32.const 16 i32.add local.set $dest
        end
        local.get $ap i32.const 16 i32.add local.set $ap
        br $scan
      end
    end""" if vector else """
    ;; Reject groups with no first byte via the zero-byte test. This
    ;; preflight stops at the first possible match, before any stores.
    local.get $x i64.const 0x0101010101010101 i64.mul local.set $key
    block $maybe
      loop $skip
        local.get $stop local.get $ap i32.sub i32.const 8 i32.lt_u br_if $maybe
        local.get $ap i64.load align=1 local.get $key i64.xor local.tee $word
        i64.const 0x0101010101010101 i64.sub
        local.get $word i64.const -1 i64.xor i64.and
        i64.const 0x8080808080808080 i64.and i64.eqz i32.eqz br_if $maybe
        local.get $ap i32.const 8 i32.add local.set $ap
        br $skip
      end
    end
    local.get $ap local.set $dest"""
    return f"""
    (local $ap i32) (local $dest i32) (local $base i32) (local $stop i32) (local $b i32)
    {lanes}
    {bounds()}
    local.get $x local.get $y i64.or i64.const 255 i64.gt_u if unreachable end
    local.get $ap local.set $base
    local.get $ap local.get $n i32.wrap_i64 i32.add local.set $stop
    {groups}
    block $done
      loop $byte
        local.get $ap local.get $stop i32.ge_u br_if $done
        local.get $ap i32.load8_u local.set $b
        local.get $ap i32.const 1 i32.add local.set $ap
        local.get $b local.get $x i32.wrap_i64 i32.eq
        local.get $ap local.get $stop i32.lt_u i32.and if
          local.get $ap i32.load8_u local.get $y i32.wrap_i64 i32.eq br_if $byte
        end
        local.get $dest local.get $b i32.store8
        local.get $dest i32.const 1 i32.add local.set $dest
        br $byte
      end
    end
    local.get $dest local.get $stop i32.ne if
      local.get $dest i32.const 0 local.get $stop local.get $dest i32.sub memory.fill
    end
    local.get $dest local.get $base i32.sub i64.extend_i32_u"""


def crcbytes():
    # The linker appends the address of the first table. Each byte
    # controls a separate lookup. The first byte advances four steps.
    lanes = []
    for i in range(4):
        lanes.append(f"""
        local.get $base local.get $key i32.const {8*i} i32.shr_u
        i32.const 255 i32.and i32.const 2 i32.shl i32.add
        i32.load offset={1024*(3-i)} align=1""")
        if i:
            lanes.append(" i32.xor")
    return f"""
    (local $ap i32) (local $left i32) (local $crc i32) (local $base i32) (local $key i32)
    {bounds()}
    local.get $prior i64.const 4294967295 i64.gt_u if unreachable end
    local.get $prior i32.wrap_i64 i32.const -1 i32.xor local.set $crc
    local.get $table i32.wrap_i64 local.set $base
    local.get $n i32.wrap_i64 local.tee $left i32.const 4 i32.ge_u if
      loop
        local.get $ap i32.load align=1 local.get $crc i32.xor local.set $key
        {"".join(lanes)} local.set $crc
        local.get $ap i32.const 4 i32.add local.set $ap
        local.get $left i32.const 4 i32.sub local.tee $left i32.const 4 i32.ge_u br_if 0
      end
    end
    local.get $left if
      loop
        local.get $base local.get $ap i32.load8_u local.get $crc i32.xor
        i32.const 255 i32.and i32.const 2 i32.shl i32.add i32.load align=1
        local.get $crc i32.const 8 i32.shr_u i32.xor local.set $crc
        local.get $ap i32.const 1 i32.add local.set $ap
        local.get $left i32.const 1 i32.sub local.tee $left br_if 0
      end
    end
    local.get $crc i32.const -1 i32.xor i64.extend_i32_u"""


def wordspans(simd):
    # The destination capacity counts i64 elements. Validate in full
    # width before doubling the limit or narrowing any user operand.
    locals_ = """
    (local $ap i32) (local $end i32) (local $out i32) (local $stop i32)
    (local $prev i32) (local $byte i32) (local $inside i32)
    """
    if simd:
        locals_ += "(local $group v128) (local $edges i32)"
    setup = bounds() + """
    local.get $limit local.get $bcap i64.const 1 i64.shr_u i64.gt_u if unreachable end
    local.get $ap local.get $n i32.wrap_i64 i32.add local.set $end
    local.get $b i32.wrap_i64 local.tee $out
    local.get $limit i32.wrap_i64 i32.const 4 i32.shl i32.add local.set $stop
    block $done
      local.get $out local.get $stop i32.eq br_if $done
    """
    vector = """
      block $tail
        loop $blocks
          local.get $end local.get $ap i32.sub i32.const 16 i32.lt_u br_if $tail
          local.get $ap v128.load align=1 local.tee $group
          i32.const 32 i8x16.splat i8x16.ne
          local.get $group i32.const 9 i8x16.splat i8x16.ne
          v128.and i8x16.bitmask local.tee $inside
          local.get $inside i32.const 1 i32.shl local.get $prev i32.or i32.xor
          i32.const 65535 i32.and local.tee $edges
          if
            loop $emit
              local.get $out
              local.get $ap local.get $a i32.wrap_i64 i32.sub
              local.get $edges i32.ctz i32.add i64.extend_i32_u i64.store
              local.get $out i32.const 8 i32.add local.tee $out local.get $stop i32.eq br_if $done
              local.get $edges local.get $edges i32.const 1 i32.sub i32.and
              local.tee $edges br_if $emit
            end
          end
          local.get $inside i32.const 15 i32.shr_u local.set $prev
          local.get $ap i32.const 16 i32.add local.set $ap
          br $blocks
        end
      end
    """
    # The slice ends with a virtual separator. Only an odd edge count
    # can reach the final store, leaving one slot in the even budget.
    tail = """
      block $close
        loop $bytes
          local.get $ap local.get $end i32.eq br_if $close
          local.get $ap i32.load8_u local.tee $byte i32.const 32 i32.ne
          local.get $byte i32.const 9 i32.ne i32.and local.tee $inside
          local.get $prev i32.ne if
            local.get $out local.get $ap local.get $a i32.wrap_i64 i32.sub i64.extend_i32_u i64.store
            local.get $out i32.const 8 i32.add local.tee $out local.get $stop i32.eq br_if $done
            local.get $inside local.set $prev
          end
          local.get $ap i32.const 1 i32.add local.set $ap
          br $bytes
        end
      end
      local.get $prev if
        local.get $out local.get $i local.get $n i64.add i64.store
        local.get $out i32.const 8 i32.add local.set $out
      end
    end
    local.get $out local.get $b i32.wrap_i64 i32.sub i32.const 4 i32.shr_u i64.extend_i32_u
    """
    return locals_ + setup + (vector if simd else "") + tail


def helpers():
    # Adapter indices follow t_builtin. The last field is the optional SIMD body.
    one = "a acap i n"
    two = "a acap i b bcap j n"
    yield 3, "fd " + one, READ, None
    yield 4, "fd " + one, write(False), None
    yield 6, "fd v", output(True, False), None
    yield 7, "fd v", BYTE, None
    yield 16, two, COPY, None
    for idx, which in enumerate(("first", "last", "count"), 17):
        yield idx, one + " v", scan(which, False), scan(which, True)
    yield 20, one + " b bcap j width", pattern(False), pattern(True)
    yield 23, "fd v", output(False, False), None
    yield 24, "a acap i v", output(True, True), None
    yield 25, "a acap i v", output(False, True), None
    yield 28, two, pair(False, False), pair(False, True)
    yield 29, one, reduction(True, False), None
    yield 30, one, reduction(False, False), reduction(False, True)
    yield 31, one, decimal(), None
    yield 34, two, pair(True, False), pair(True, True)
    yield 35, one, utf8(False), utf8(True)
    yield 53, one + " x y", dropbefore(False), dropbefore(True)
    yield 54, "fd " + one, write(True), None
    yield 56, one + " v skip", find_skip(False), find_skip(True)
    yield 57, one + " prior table", crcbytes(), None
    yield 58, one + " b bcap limit", wordspans(False), wordspans(True)
    yield 63, one + " b bcap width", find_run(False), find_run(True)


def word(stream):
    value = 0
    for shift in range(0, 35, 7):
        byte = next(stream)
        value |= (byte & 127) << shift
        if byte < 128:
            return value
    raise ValueError("Expected a Wasm u32")


def compile_body(path, params, text):
    args = " ".join(f"(param ${name} i64)" for name in params.split())
    path.write_text(f"""(module
        (memory 1)
        (global $input (mut i64) i64.const 0)
        (global $available (mut i64) i64.const 0)
        (global $out (mut i64) i64.const 0)
        (global $space (mut i64) i64.const 0)
        (global $end i32 i32.const 0)
        (global $error (mut i32) i32.const 0)
        (func {args} (result i64) {text}))""")
    binary = path.with_suffix(".wasm")
    subprocess.run(["wat2wasm", path, "-o", binary], check=True)
    stream = iter(binary.read_bytes()[8:])
    for section in stream:
        data = bytes(next(stream) for _ in range(word(stream)))
        if section == 10:
            body = iter(data)
            if word(body) != 1:
                raise ValueError("Expected one body")
            size = word(body)
            raw = bytes(body)
            if len(raw) != size or raw[-1] != 11:
                raise ValueError("Invalid helper length")
            return raw
    raise ValueError("Missing code")


def emit_body(lines, raw, label, size):
    lines.append(label+":")
    for i in range(0, len(raw), 20):
        lines.append("    .byte " + ",".join(map(str, raw[i:i+20])))
    lines.append(f".equ {size},.-{label}")


def count_fragment(path, args, bias):
    # WABT resolves the named locals twice, once at each end of the
    # one-byte range. The five dummy constants stand for the real operands
    # already on the caller's stack. No dummy instruction is published.
    padding = " ".join(f"unused{i}" for i in range(bias))
    entry = "i64.const 0 " * 5 + """
    local.set $v local.set $n local.set $i local.set $acap local.set $a
    i32.const 0 local.set $hits v128.const i64x2 0 0 local.set $total
    """
    guard = bounds(separate=True)
    text = long_count().replace(guard, entry + guard, 1)
    raw = compile_body(path, padding + " " + args, text)
    # The publisher appends these same groups after five new i64 locals.
    prefix = bytes([4, 4, 0x7f, 5, 0x7b, 1, 0x7f, 1, 0x7b]) + b"\x42\0" * 5
    if not raw.startswith(prefix):
        raise ValueError("Changed inline count locals or operands")
    return raw[len(prefix):-1]


def emit_count(lines, path, args, check):
    raw = compile_body(path, args, long_count())
    fragment = count_fragment(path, args, 0)
    shifted = count_fragment(path, args, 112)
    # Share the helper instructions. Omit its local groups and final end.
    code = raw[9:-1]
    if not fragment.endswith(code) or len(fragment) >= 65536:
        raise ValueError("Changed inline count body")
    offsets = []
    for i, (a, b) in enumerate(zip(fragment, shifted, strict=True)):
        if a == b:
            continue
        if not i or fragment[i-1] not in (0x20, 0x21, 0x22) or a > 15 or b != a + 112:
            raise ValueError("Unexpected local relocation")
        offsets.append(i)
    if not offsets:
        raise ValueError("Missing local relocations")
    if check:
        # Compare the relocation table with a fresh WABT assembly at
        # every intermediate base, including the 63 to 64 transition.
        for bias in range(1, 112):
            relocated = bytearray(fragment)
            for i in offsets:
                relocated[i] += bias
            if relocated != count_fragment(path, args, bias):
                raise ValueError(f"Changed inline count at local base {bias}")
    lines.extend(["ws_long_init:", "    .byte " + ",".join(map(str, fragment[:-len(code)])),
                  ".equ ws_long_init_size,.-ws_long_init", "ws_long_slots:"])
    for i in range(0, len(offsets), 16):
        lines.append("    .short " + ",".join(map(str, offsets[i:i+16])))
    lines.append("ws_long_slots_end:")
    emit_body(lines, raw, "ws_long_count", "ws_long_count_size")


def generate(path, *, check=False):
    lines = ["# Stream helper bodies. Rebuild with python3 tools/wasm_ops.py.", ".pushsection .rodata"]
    lines.append("ws_pack:")
    table = b"".join(shuffle_controls())
    for i in range(0, len(table), 32):
        lines.append("    .byte " + ",".join(map(str, table[i:i+32])))
    lines.append(".equ ws_pack_size,.-ws_pack")
    descriptors = {}
    for index, args, plain, simd in helpers():
        if not 0 <= index < 64 or index in descriptors or len(args.split()) > 32:
            raise ValueError(f"Invalid stream helper {index}")
        for key, text in (("op", plain), ("vec", simd)):
            if not text:
                continue
            prefix = "vec_" if key == "vec" else ""
            raw = compile_body(path, args, text)
            emit_body(lines, raw, f"ws_{key}_{index}", f"ws_{prefix}len_{index}")
        if index == 19:
            emit_count(lines, path, args, check)
        vector = f"ws_vec_{index},ws_vec_len_{index}" if simd else "0,0"
        descriptors[index] = f"    .long {index},{len(args.split())},ws_op_{index},ws_len_{index},{vector}"
    lines.extend([".balign 4", "ws_library:", *descriptors.values(), "ws_library_end:", ".popsection"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        data = generate(Path(tmp) / "ops.wat", check=args.check)
    if args.check:
        if data != TARGET.read_text():
            raise SystemExit("Stream helpers differ. Review tools/wasm_ops.py and regenerate.")
    else:
        TARGET.write_text(data)
