//! Run against the locked icu_segmenter library used by the Rune build.
#![forbid(unsafe_code)]
use icu_segmenter::provider::Baked;
use std::io::{self, Write};

fn main() -> io::Result<()> {
    let table = Baked::SINGLETON_SEGMENTER_BREAK_WORD_V1;
    let mut out = io::BufWriter::new(io::stdout().lock());
    writeln!(
        out,
        "{} {} {} {}",
        table.property_count,
        table.last_codepoint_property,
        table.eot_property,
        table.complex_property
    )?;
    let mut prev = None;
    for scalar in 0..=0x10ffff_u32 {
        let class = table.property_table.get32(scalar);
        let g = if class == 21 {
            Baked::SINGLETON_SEGMENTER_BREAK_GRAPHEME_CLUSTER_V1
                .property_table
                .get32(scalar)
        } else {
            0
        };
        let flags = match char::from_u32(scalar) {
            Some(c) if c.is_whitespace() => 1,
            Some(c) if c.is_numeric() => 3,
            Some(c) if c.is_alphanumeric() || c == '_' => 2,
            _ => 0,
        };
        if prev != Some((class, flags, g)) {
            writeln!(out, "{scalar} {class} {flags} {g}")?;
            prev = Some((class, flags, g));
        }
    }
    writeln!(out, "states")?;
    out.write_all(table.break_state_table.as_bytes())?;
    out.flush()
}
