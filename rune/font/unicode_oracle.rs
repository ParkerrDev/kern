//! Run as a rune-text example with RUNE_ASSETS pointing at crates/rune/assets.
#![forbid(unsafe_code)]
use rune_core::tok::TextStyle;
use rune_text::TextSystem;
use std::io::{self, Write};

const FACES: &[&[u8]] = &[
    include_bytes!(concat!(env!("RUNE_ASSETS"), "/IBMPlexMono-Regular.ttf")),
    include_bytes!(concat!(env!("RUNE_ASSETS"), "/Inter-Regular.ttf")),
];

fn record(
    system: &mut TextSystem,
    out: &mut impl Write,
    ordinal: usize,
    first: usize,
    text: &str,
) -> io::Result<()> {
    let style = TextStyle::new(16., 400.);
    let raw = system.layout_rich(text, &[], style, 1., None);
    write!(out, "list input{ordinal} {{ {first}")?;
    for b in text.bytes().take(64) {
        write!(out, " {b}")?;
    }
    writeln!(out, " }}")?;
    write!(
        out,
        "list output{ordinal} {{ {}",
        raw.full_width().to_bits()
    )?;
    for (i, _) in text.char_indices().take(64) {
        let cluster =
            parley::Cluster::from_byte_index(&raw, i).ok_or(io::ErrorKind::InvalidData)?;
        let range = cluster.text_range();
        if i != range.start {
            continue;
        }
        let run = cluster.run();
        let face = FACES
            .iter()
            .position(|f| *f == run.font().data.as_ref())
            .ok_or(io::ErrorKind::InvalidData)?;
        let count = cluster.glyphs().take(9).count();
        write!(
            out,
            " {} {face} {} {count}",
            range.end,
            cluster.advance().to_bits()
        )?;
        for glyph in cluster.glyphs().take(8) {
            write!(
                out,
                " {} {} {} {}",
                glyph.id,
                glyph.advance.to_bits(),
                glyph.x.to_bits(),
                glyph.y.to_bits()
            )?;
        }
    }
    writeln!(out, " }}")
}

fn main() -> io::Result<()> {
    rune_text::set_system_fonts(false);
    let mut out = io::stdout().lock();
    let mut index = 0_usize;
    for (first, family) in [(0, "IBM Plex Mono, Inter"), (1, "Inter, IBM Plex Mono")] {
        let mut system = TextSystem::new(FACES, (family, "IBM Plex Mono"));
        for text in [
            "e\u{301}",
            "a\u{301} b c",
            "x\u{301}",
            "q\u{308}",
            "a\u{323}\u{301}",
            "A\u{30a}",
            "a\u{301}\u{323}",
            "z\u{327}",
            "Ω",
            "aΩb",
            "κόσμος",
            "α\u{301}",
            "и\u{306}",
            "Привет",
            "A中B",
            "中",
            "Ҟ",
            "aҞΩb",
            "A\u{301}V",
            "x\u{323}",
            "q\u{301}\u{300}",
            "\u{301}",
            "a\u{30b}",
            "x\u{30b}",
        ] {
            record(&mut system, &mut out, index, first, text)?;
            index = index.checked_add(1).ok_or(io::ErrorKind::InvalidData)?;
        }
    }
    Ok(())
}
