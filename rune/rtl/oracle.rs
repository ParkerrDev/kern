//! Inspect Rune's visual clusters without system font discovery.
#![forbid(unsafe_code)]
use icu_properties::{
    CodePointMapData,
    props::{BidiMirroringGlyph, JoiningType as Join},
};
use rune_core::tok::TextStyle;
use rune_text::{Direction, RichLayoutOptions, TextSystem};
use std::io::{self, Read, Write};

const ARABIC: &[u8] = include_bytes!(env!("RUNE_RTL_FACE"));
const INTER: &[u8] = include_bytes!(concat!(env!("RUNE_ASSETS"), "/Inter-Regular.ttf"));
const FACES: &[&[u8]] = &[ARABIC, INTER];

fn invalid() -> io::Error {
    io::ErrorKind::InvalidData.into()
}

fn word(input: &mut impl Read) -> io::Result<u32> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    Ok(u32::from_le_bytes(bytes))
}

fn properties(out: &mut impl Write) -> io::Result<()> {
    let mirror = CodePointMapData::<BidiMirroringGlyph>::new();
    let join = CodePointMapData::<Join>::new();
    for ch in (0..=0x10ffff).filter_map(char::from_u32) {
        let m = mirror.get(ch);
        let cp = u32::from(ch);
        if m.mirrored {
            writeln!(out, "m {cp} {}", m.mirroring_glyph.map_or(0, u32::from))?;
        }
        if (0x600..=0x6ff).contains(&cp) || matches!(cp, 0x200c | 0x200d) {
            let mask = match join.get(ch) {
                Join::NonJoining => 0,
                Join::RightJoining => 1,
                Join::LeftJoining => 2,
                Join::DualJoining | Join::JoinCausing => 3,
                Join::Transparent => 4,
                _ => return Err(invalid()),
            };
            writeln!(out, "j {cp} {mask}")?;
        }
    }
    Ok(())
}

fn capture(system: &mut TextSystem, input: &mut impl Read, out: &mut impl Write) -> io::Result<()> {
    let size = usize::try_from(word(input)?).map_err(|_| invalid())?;
    let direction = match word(input)? {
        0 => Direction::Auto,
        1 => Direction::Ltr,
        2 => Direction::Rtl,
        _ => return Err(invalid()),
    };
    let px = u16::try_from(word(input)?).map_err(|_| invalid())?;
    let mut buf = [0; 4096];
    let bytes = buf.get_mut(..size).ok_or_else(invalid)?;
    input.read_exact(bytes)?;
    let text = std::str::from_utf8(bytes).map_err(|_| invalid())?;
    let options = RichLayoutOptions::new().direction(direction);
    let layout = system.layout_rich_with(
        text,
        &[],
        TextStyle::new(f32::from(px), 400.),
        1.,
        None,
        options,
    );
    if layout.len() != 1 {
        return Err(invalid());
    }
    let line = layout.lines().next().ok_or_else(invalid)?;
    for run in line.runs().take(4096) {
        let face = FACES
            .iter()
            .position(|f| *f == run.font().data.as_ref())
            .ok_or_else(invalid)?;
        for cl in run.visual_clusters().take(4096) {
            let range = cl.text_range();
            let count = cl.glyphs().take(17).count();
            if count > 16 {
                return Err(invalid());
            }
            write!(
                out,
                "{} {} {} {face} {} {count} ",
                range.start,
                range.end,
                u8::from(cl.is_rtl()),
                cl.advance().to_bits()
            )?;
            for g in cl.glyphs().take(16) {
                write!(
                    out,
                    "{} {} {} {} ",
                    g.id,
                    g.advance.to_bits(),
                    g.x.to_bits(),
                    g.y.to_bits()
                )?;
            }
        }
    }
    writeln!(out)
}

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    if std::env::args().nth(1).as_deref() == Some("--data") {
        properties(&mut out)?;
        return out.flush();
    }
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mut system = TextSystem::new(FACES, ("Noto Sans Arabic, Inter", "Inter"));
    let mut input = io::stdin().lock();
    let count = word(&mut input)?;
    if count > 65536 {
        return Err(invalid());
    }
    for _ in 0..count {
        capture(&mut system, &mut input, &mut out)?;
    }
    out.flush()
}
