//! Supply flat row geometry to Rune's own extent index and window methods.
#![forbid(unsafe_code)]
mod extent_index;
use extent_index::RowExtentIndex;
use std::io::{self, Write};
use std::ops::Range;

struct VirtualList {
    extents: RowExtentIndex,
    viewport: f32,
    pad: f64,
    tail: f64,
    extra: f32,
}

impl VirtualList {
    fn row_count(&self) -> usize {
        self.extents.len()
    }
    fn item_range_of_rows(&self, rows: Range<usize>) -> Range<usize> {
        rows
    }
    fn pad_start_f64(&self) -> f64 {
        self.pad
    }
    fn overscan_vp(&self) -> f32 {
        self.extra
    }
    fn extent(&self) -> f64 {
        self.pad + self.extents.offset_of(self.row_count()) + self.tail
    }
}

fn sample(dst: &mut impl Write, id: usize, mut list: VirtualList) -> io::Result<()> {
    let total = list.extents.offset_of(list.row_count());
    for pinned in [false, true] {
        for extra in [0.0, 0.5, 2.0] {
            list.extra = extra;
            let edge = list.pad + list.extents.row_end(1);
            let next = list.pad + list.extents.offset_of(1);
            for offset in [
                -1.0,
                0.0,
                edge - 1.0,
                edge,
                next,
                next + 1.0,
                500.0,
                total + 100.0,
            ] {
                let visible = list.visible_range(offset, pinned);
                let camera = if pinned {
                    list.max_offset()
                } else {
                    offset.clamp(0.0, list.max_offset())
                };
                let (first, stop) = list.overscan(camera);
                let stop = stop.max(first);
                let before = list.extents.offset_of(first);
                let after = total
                    - if first < stop {
                        list.extents.row_end(stop)
                    } else {
                        before
                    };
                writeln!(
                    dst,
                    "  {id} {offset} {} {} {camera} {} {} {first} {stop} {before} {after} {total}",
                    u8::from(pinned),
                    extra * 4.0,
                    visible.start,
                    visible.end
                )?;
            }
        }
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut out = io::stdout().lock();
    writeln!(
        out,
        "table windows {{\n  sample offset pinned quarters camera first stop mount end before after total"
    )?;
    for (id, (rows, gap, pad, tail, viewport)) in [
        (0, 0.0, 0.0, 0.0, 100.0),
        (1, 0.0, 20.0, 30.0, 60.0),
        (12, 8.0, 4.0, 20.0, 4.0),
        (130, 5.0, 22.0, 11.0, 243.0),
        (129, 7.0, 0.0, 1.0, 1024.0),
    ]
    .into_iter()
    .enumerate()
    {
        let mut extents = RowExtentIndex::with_gap(rows, 71.0, gap);
        for i in 0..rows {
            let height = if id == 4 { 16777217.0 } else { 11.0 };
            if i % 3 != 1 {
                extents.set_extent(
                    i,
                    height + f64::from(u32::try_from(i).map_err(io::Error::other)?),
                );
            }
        }
        sample(
            &mut out,
            id,
            VirtualList {
                extents,
                viewport,
                pad,
                tail,
                extra: 0.0,
            },
        )?;
    }
    writeln!(out, "}}")
}
