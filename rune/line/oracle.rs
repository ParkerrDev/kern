//! Run as a rune-taffy example. Read one synthetic row at a time.
#![forbid(unsafe_code)]
use rune_taffy::{LayoutStore, prelude::*};
use std::io::{self, Read, Write};

fn length(word: i32) -> f32 {
    word as f32 / 64.0
}

fn bound(word: i32) -> LengthPercentageAuto {
    if word < 0 {
        auto()
    } else {
        LengthPercentageAuto::length(length(word))
    }
}

fn record<const N: usize>(src: &mut impl Read) -> io::Result<[i32; N]> {
    let mut fields = [0; N];
    for field in &mut fields {
        let mut bytes = [0; 4];
        src.read_exact(&mut bytes)?;
        *field = i32::from_le_bytes(bytes);
    }
    Ok(fields)
}

fn leaf(src: &mut impl Read) -> io::Result<CompactStyle> {
    let [base, lo, hi, grow, shrink, before, after] = record(src)?;
    Ok(CompactStyle::from_style(Style {
        flex_basis: Dimension::length(length(base)),
        min_size: Size {
            width: bound(lo),
            height: auto(),
        },
        max_size: Size {
            width: bound(hi),
            height: auto(),
        },
        flex_grow: grow as f32 / 1024.0,
        flex_shrink: shrink as f32 / 1024.0,
        margin: Rect {
            left: bound(before),
            right: bound(after),
            top: zero(),
            bottom: zero(),
        },
        size: Size {
            width: auto(),
            height: Dimension::length(10.0),
        },
        ..Style::DEFAULT
    }))
}

fn row(src: &mut impl Read, dst: &mut impl Write, count: u32) -> io::Result<()> {
    let [width, gap] = record(src)?;
    let mut tree = LayoutStore::new();
    tree.begin_commit();
    let mut slots = Vec::new();
    slots
        .try_reserve_exact(usize::try_from(count).map_err(io::Error::other)?)
        .map_err(io::Error::other)?;
    for index in 1..=count {
        let style = leaf(src)?;
        let mark = tree.begin_children();
        slots.push(
            tree.sync_node(u64::from(index), index, style, None, false, mark, false)
                .0,
        );
    }
    let mark = tree.begin_children();
    for &slot in &slots {
        tree.push_child(slot);
    }
    let parent = CompactStyle::from_style(Style {
        display: Display::Flex,
        flex_direction: FlexDirection::Row,
        size: Size {
            width: Dimension::length(length(width)),
            height: Dimension::length(10.0),
        },
        gap: Size {
            width: LengthPercentage::length(length(gap)),
            height: zero(),
        },
        ..Style::DEFAULT
    });
    let mut root = tree.sync_node(0, 0, parent, None, false, mark, true).0;
    tree.end_commit(&mut root, |_, _| {}); // Fresh store, no retired slots.
    tree.compute_layout(root, Size::MAX_CONTENT, |inputs, _, style| {
        taffy::compute_leaf_layout(inputs, style, |_, _| 0.0, |_, _| Size::ZERO)
    });
    for slot in slots {
        let rect = tree.box_layout(slot);
        dst.write_all(&rect.w.to_le_bytes())?;
        dst.write_all(&rect.x.to_le_bytes())?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut src = io::stdin().lock();
    let mut dst = io::stdout().lock();
    for current in 0..=65536 {
        let mut bytes = [0; 4];
        if src.read(&mut bytes[..1])? == 0 {
            return Ok(());
        }
        src.read_exact(&mut bytes[1..])?;
        let count = u32::from_le_bytes(bytes);
        if current == 65536 || !(1..=4096).contains(&count) {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        row(&mut src, &mut dst, count)?;
    }
    Err(io::ErrorKind::InvalidInput.into())
}
