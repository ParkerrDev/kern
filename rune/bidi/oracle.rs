//! Read only synthetic, bounded paragraphs. Keep analysis separate from font layout.
#![forbid(unsafe_code)]
use icu_properties::{
    CodePointMapData,
    props::{BidiClass as B, BidiMirroringGlyph, BidiPairedBracketType as Pair},
};
use parley_engine::{Analysis, AnalysisDataSources, AnalysisOptions, Analyzer, BaseDirection};
use rune_core::tok::TextStyle;
use rune_text::{Direction, RichLayoutOptions, TextSystem};
use std::io::{self, Read, Write};
use unicode_segmentation::UnicodeSegmentation;

fn class(b: B) -> io::Result<u8> {
    Ok(match b {
        B::LeftToRight => 0,
        B::RightToLeft => 1,
        B::EuropeanNumber => 2,
        B::ArabicNumber => 3,
        B::ArabicLetter => 4,
        B::NonspacingMark => 5,
        B::EuropeanSeparator => 6,
        B::CommonSeparator => 7,
        B::EuropeanTerminator => 8,
        B::OtherNeutral => 9,
        B::WhiteSpace => 10,
        B::SegmentSeparator => 11,
        B::ParagraphSeparator => 12,
        B::BoundaryNeutral => 13,
        B::LeftToRightIsolate => 14,
        B::RightToLeftIsolate => 15,
        B::FirstStrongIsolate => 16,
        B::PopDirectionalIsolate => 17,
        B::LeftToRightEmbedding => 18,
        B::RightToLeftEmbedding => 19,
        B::LeftToRightOverride => 20,
        B::RightToLeftOverride => 21,
        B::PopDirectionalFormat => 22,
        _ => return Err(io::ErrorKind::InvalidData.into()),
    })
}

fn properties(out: &mut impl Write) -> io::Result<()> {
    let classes = AnalysisDataSources::new();
    let pairs = CodePointMapData::<BidiMirroringGlyph>::new();
    let mut prev = None;
    for cp in 0..=0x10ffff_u32 {
        let Some(ch) = char::from_u32(cp) else {
            continue;
        };
        let c = class(classes.properties(ch).bidi_class())?;
        if prev != Some(c) {
            writeln!(out, "c {cp} {c}")?;
            prev = Some(c);
        }
        let pair = pairs.get(ch);
        match pair.paired_bracket_type {
            Pair::Open => writeln!(
                out,
                "o {cp} {}",
                u32::from(pair.mirroring_glyph.ok_or(io::ErrorKind::InvalidData)?)
            )?,
            Pair::Close => writeln!(out, "x {cp} {cp}")?,
            Pair::None => (),
            _ => return Err(io::ErrorKind::InvalidData.into()),
        }
    }
    Ok(())
}

fn word(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| io::ErrorKind::InvalidData.into())
}

fn levels(
    analyzer: &mut Analyzer,
    text: &str,
    dir: BaseDirection,
    out: &mut impl Write,
) -> io::Result<()> {
    let options = AnalysisOptions {
        base_direction: dir,
        ..AnalysisOptions::default()
    };
    let mut info = Analysis::new();
    analyzer.analyze(text, &options, &mut info);
    let base = info.paragraph_level().to_u8();
    let levels = info.bidi_levels();
    if !levels.is_empty() && levels.len() != text.chars().count() {
        return Err(io::ErrorKind::InvalidData.into());
    }
    write!(out, "{base}")?;
    for (i, _) in text.chars().take(4096).enumerate() {
        write!(out, " {}", levels.get(i).map_or(base, |l| l.to_u8()))?;
    }
    write!(out, " /")?;
    for (i, _) in text.grapheme_indices(true).take(4096) {
        write!(out, " {i}")?;
    }
    Ok(())
}

fn layout(
    system: &mut TextSystem,
    text: &str,
    dir: Direction,
    width: usize,
    out: &mut impl Write,
) -> io::Result<()> {
    let options = RichLayoutOptions::new().direction(dir);
    let limit = u16::try_from(width).map_err(|_| io::ErrorKind::InvalidInput)?;
    let wrap = (limit > 0).then_some(f32::from(limit));
    let raw = system.layout_rich_with(text, &[], TextStyle::new(16.0, 400.0), 1.0, wrap, options);
    for line in raw.lines().take(4097) {
        write!(out, " / {}", line.text_range().end)?;
        for run in line.runs().take(4096) {
            for atom in run.visual_clusters().take(4096) {
                let span = atom.text_range();
                write!(
                    out,
                    " {} {} {}",
                    span.start,
                    span.end,
                    u8::from(run.is_rtl())
                )?;
            }
        }
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    if std::env::args().nth(1).as_deref() == Some("--data") {
        properties(&mut out)?;
        return out.flush();
    }
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mut system = TextSystem::default();
    let mut analyzer = Analyzer::new();
    let mut input = io::stdin().lock();
    let count = word(&mut input)?;
    if count > 65536 {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let mut buf = [0; 4096];
    for _ in 0..count {
        let size = word(&mut input)?;
        let (base, dir) = match word(&mut input)? {
            0 => (BaseDirection::Auto, Direction::Auto),
            1 => (BaseDirection::Ltr, Direction::Ltr),
            2 => (BaseDirection::Rtl, Direction::Rtl),
            _ => return Err(io::ErrorKind::InvalidInput.into()),
        };
        let width = word(&mut input)?;
        let bytes = buf.get_mut(..size).ok_or(io::ErrorKind::InvalidInput)?;
        input.read_exact(bytes)?;
        let text = std::str::from_utf8(bytes).map_err(|_| io::ErrorKind::InvalidData)?;
        levels(&mut analyzer, text, base, &mut out)?;
        if width != 65536 {
            layout(&mut system, text, dir, width, &mut out)?;
        }
        writeln!(out)?;
    }
    out.flush()
}
