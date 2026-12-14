//! Capture the line data, default Rune analysis and wrapped layouts separately.
#![forbid(unsafe_code)]
use icu_segmenter::provider::Baked;
use parley_engine::{Analysis, AnalysisDataSources, AnalysisOptions, Analyzer};
use rune_core::tok::TextStyle;
use rune_text::{RichLayoutOptions, TextSystem};
use std::io::{self, Read, Write};

fn data(out: &mut impl Write) -> io::Result<()> {
    let table = Baked::SINGLETON_SEGMENTER_BREAK_LINE_V1;
    writeln!(
        out,
        "{} {} {} {}",
        table.property_count,
        table.last_codepoint_property,
        table.eot_property,
        table.complex_property
    )?;
    let source = AnalysisDataSources::new();
    let mut prev = None;
    for scalar in 0..=0x10ffff_u32 {
        let class = table.property_table.get32(scalar);
        let hard =
            char::from_u32(scalar).is_some_and(|ch| source.properties(ch).is_mandatory_linebreak());
        if prev != Some((class, hard)) {
            writeln!(out, "{scalar} {class} {}", u8::from(hard))?;
            prev = Some((class, hard));
        }
    }
    writeln!(out, "states")?;
    out.write_all(table.break_state_table.as_bytes())
}

fn get_word(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| io::ErrorKind::InvalidInput.into())
}

fn layout(system: &mut TextSystem, text: &str, out: &mut impl Write) -> io::Result<()> {
    let style = TextStyle::new(16.0, 400.0);
    let raw = system.layout_rich(text, &[], style, 1.0, None);
    write!(out, "atoms")?;
    for (pos, _) in text.char_indices().take(4096) {
        let atom = parley::Cluster::from_byte_index(&raw, pos).ok_or(io::ErrorKind::InvalidData)?;
        if atom.text_range().start == pos {
            write!(
                out,
                " {} {} {} {}",
                atom.text_range().end,
                atom.advance().to_bits(),
                u8::from(atom.is_hard_line_break()),
                u8::from(atom.is_ligature_continuation())
            )?;
        }
    }
    writeln!(out)?;
    for any in [false, true] {
        let options = if any {
            RichLayoutOptions::new().wrap_anywhere()
        } else {
            RichLayoutOptions::new()
        };
        for width in [1_u16, 9, 16, 24, 33, 48, 72, 120, 512] {
            let wrapped =
                system.layout_rich_with(text, &[], style, 1.0, Some(f32::from(width)), options);
            write!(out, "{} {width}", u8::from(any))?;
            for line in wrapped.lines().take(4097) {
                write!(out, " {}", line.text_range().end)?;
            }
            writeln!(out)?;
        }
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mode = std::env::args().nth(1);
    if mode.as_deref() == Some("--data") {
        data(&mut out)?;
        return out.flush();
    }
    let mut input = io::stdin().lock();
    let count = get_word(&mut input)?;
    if count > 65536 {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mut system = TextSystem::default();
    let mut analyzer = Analyzer::new();
    let mut analysis = Analysis::new();
    let options = AnalysisOptions {
        line_break_override: Some(parley::CHROMIUM_LINE_BREAK_OVERRIDE),
        ..AnalysisOptions::default()
    };
    let mut buf = [0; 4096];
    for _ in 0..count {
        let size = get_word(&mut input)?;
        let bytes = buf.get_mut(..size).ok_or(io::ErrorKind::InvalidInput)?;
        input.read_exact(bytes)?;
        let text = std::str::from_utf8(bytes).map_err(|_| io::ErrorKind::InvalidData)?;
        if mode.as_deref() == Some("--layout") {
            layout(&mut system, text, &mut out)?;
        } else {
            analyzer.analyze(text, &options, &mut analysis);
            if analysis.char_info().len() != text.chars().count() {
                return Err(io::ErrorKind::InvalidData.into());
            }
            for item in analysis.char_info().iter().take(4096) {
                out.write_all(&[u8::from(item.is_soft_wrap_opportunity())])?;
            }
        }
    }
    out.flush()
}
