//! Run as a rune-text example with embedded fonts.
#![forbid(unsafe_code)]
use rune_core::tok::TextStyle;
use rune_text::TextSystem;
use std::io::{self, Write};

fn sample(
    system: &mut TextSystem,
    out: &mut impl Write,
    index: usize,
    text: &str,
    px: f32,
    weight: u16,
) -> io::Result<()> {
    let style = TextStyle::new(px, f32::from(weight));
    let raw = system.layout_rich(text, &[], style, 1.0, None);
    write!(out, "list run{index} {{ {} {weight}", px.to_bits())?;
    for byte in text.bytes().take(64) {
        write!(out, " {byte}")?;
    }
    writeln!(out, " }}")?;
    write!(out, "list shaped{index} {{ {}", raw.full_width().to_bits())?;
    let mut pending = None;
    for (i, _) in text.char_indices().take(64) {
        let cluster =
            parley::Cluster::from_byte_index(&raw, i).ok_or(io::ErrorKind::InvalidData)?;
        if cluster.is_ligature_continuation() {
            let (_, width) = pending.as_mut().ok_or(io::ErrorKind::InvalidData)?;
            *width += cluster.advance();
        } else {
            if let Some((id, width)) = pending.take() {
                write!(out, " {i} {id} {}", f32::to_bits(width))?;
            }
            let mut glyphs = cluster.glyphs();
            let glyph = glyphs.next().ok_or(io::ErrorKind::InvalidData)?;
            if glyphs.next().is_some() {
                return Err(io::ErrorKind::InvalidData.into());
            }
            pending = Some((glyph.id, cluster.advance()));
        }
    }
    if let Some((id, width)) = pending {
        write!(out, " {} {id} {}", text.len(), width.to_bits())?;
    }
    writeln!(out, " }}")
}

fn main() -> io::Result<()> {
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mut system = TextSystem::default();
    let mut out = io::stdout().lock();
    let mut index = 0_usize;
    for (px, weight) in [(14., 400), (12., 500), (16., 600), (9.8, 700)] {
        for text in [
            "AVATAR To Wa",
            "&T",
            "a red kite",
            "I’m… café ·",
            "A* (A) E: a*",
            "-> <- =>",
            "office 012 ",
            "fizz?!  ",
        ] {
            sample(&mut system, &mut out, index, text, px, weight)?;
            index = index.checked_add(1).ok_or(io::ErrorKind::InvalidData)?;
        }
    }
    Ok(())
}
