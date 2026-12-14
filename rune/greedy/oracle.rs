//! Run as a rune-text example with embedded fonts.
#![forbid(unsafe_code)]
use rune_core::tok::TextStyle;
use rune_text::{RichLayoutOptions, TextSystem};
use std::io::{self, Write};

fn main() -> io::Result<()> {
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mut system = TextSystem::default();
    let style = TextStyle::new(16.0, 400.0);
    let mut out = io::stdout().lock();
    for text in [
        "a red kite",
        "a   red  kite ",
        "unbreakable",
        "aa abcdefghijkl zz",
        "line\nnext word\n",
        "\n\nx",
        " word  ",
        "a b c d",
        "ink dry pen",
        "W",
        "abc\n\ndef",
        "a\u{301} b c",
        "a red\u{a0}kite",
        "",
    ] {
        let raw = system.layout_rich(text, &[], style, 1.0, None);
        write!(out, "text")?;
        for (i, ch) in text.char_indices().take(128) {
            let atom =
                parley::Cluster::from_byte_index(&raw, i).ok_or(io::ErrorKind::InvalidData)?;
            if atom.text_range().start == i {
                let kind = match ch {
                    ' ' => 1,
                    '\n' => 2,
                    _ => 0,
                };
                write!(
                    out,
                    " {} {} {kind}",
                    atom.text_range().end,
                    atom.advance().to_bits()
                )?;
            }
        }
        writeln!(out)?;
        for any in [false, true] {
            let opts = if any {
                RichLayoutOptions::new().wrap_anywhere()
            } else {
                RichLayoutOptions::new()
            };
            for width in [1_u16, 9, 17, 25, 32, 40, 51, 72, 99, 144, 256] {
                let wrapped =
                    system.layout_rich_with(text, &[], style, 1.0, Some(f32::from(width)), opts);
                write!(out, "{} {width}", u8::from(any))?;
                for line in wrapped.lines().take(128) {
                    write!(out, " {}", line.text_range().end)?;
                }
                writeln!(out)?;
            }
        }
    }
    Ok(())
}
