//! Independent layout inputs and observable cursor, press and selection results.
#![forbid(unsafe_code)]
use parley::{Affinity, Layout};
use rune_core::tok::TextStyle;
use rune_text::{
    Direction, Ink, RichLayoutOptions, TextFlow, TextSystem, range_boxes, visual_step,
};
use std::io::{self, Read, Write};

fn invalid() -> io::Error {
    io::ErrorKind::InvalidData.into()
}

fn word(input: &mut impl Read) -> io::Result<u32> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    Ok(u32::from_le_bytes(bytes))
}

fn number(input: &mut impl Read, limit: usize) -> io::Result<usize> {
    let n = usize::try_from(word(input)?).map_err(|_| invalid())?;
    if n > limit {
        return Err(invalid());
    }
    Ok(n)
}

fn put(out: &mut impl Write, n: usize) -> io::Result<()> {
    out.write_all(&u32::try_from(n).map_err(|_| invalid())?.to_le_bytes())
}

fn point(out: &mut impl Write, p: Option<(usize, Affinity)>) -> io::Result<()> {
    if let Some((at, side)) = p {
        put(out, at)?;
        put(out, usize::from(side == Affinity::Upstream))
    } else {
        out.write_all(&[255; 8])
    }
}

fn rect(out: &mut impl Write, bb: parley::BoundingBox) -> io::Result<()> {
    for coord in [bb.x0, bb.y0, bb.x1, bb.y1] {
        let value = coord as f32;
        if !value.is_finite() {
            return Err(invalid());
        }
        out.write_all(&value.to_le_bytes())?;
    }
    Ok(())
}

fn measure(layout: &Layout<Ink>, text: &str, out: &mut impl Write, rtl: bool) -> io::Result<()> {
    if layout.len() > 4097 {
        return Err(invalid());
    }
    write!(out, "{}", layout.len())?;
    for line in layout.lines().take(4097) {
        let m = line.metrics();
        let end = line.text_range().end;
        let mut newline = 0.0;
        if line.break_reason() == parley::BreakReason::Explicit {
            let index = end.checked_sub(1).ok_or_else(invalid)?;
            let cl = parley::Cluster::from_byte_index(layout, index).ok_or_else(invalid)?;
            let run = cl.run();
            let fm = run.font_metrics();
            newline = (fm.ascent + fm.descent) * 0.25;
        }
        write!(out, " {end}")?;
        for value in [
            m.inline_min_coord + m.offset,
            m.advance,
            m.block_min_coord,
            m.block_max_coord,
            m.block_min_coord.min(m.content_block_min_coord),
            m.block_max_coord.max(m.content_block_max_coord),
            newline,
        ] {
            write!(out, " {}", value.to_bits())?;
        }
        if rtl {
            write!(out, " {}", m.baseline.to_bits())?;
        }
    }
    if rtl {
        return visual(layout, out);
    }
    for (at, _) in text.char_indices().take(4096) {
        let cl = parley::Cluster::from_byte_index(layout, at).ok_or_else(invalid)?;
        if cl.text_range().start == at {
            write!(out, " {} {}", cl.text_range().end, cl.advance().to_bits())?;
        }
    }
    writeln!(out)
}

fn query(
    input: &mut impl Read,
    layout: &Layout<Ink>,
    size: usize,
    out: &mut impl Write,
) -> io::Result<()> {
    let flow = TextFlow::Single(layout);
    let (at, side, before) = match word(input)? {
        0 => {
            let at = number(input, size)?;
            let side = if number(input, 1)? == 1 {
                Affinity::Upstream
            } else {
                Affinity::Downstream
            };
            (at, side, None)
        }
        1 => {
            let hit = flow.hit(f32::from_bits(word(input)?), f32::from_bits(word(input)?));
            (hit.index, hit.side, hit.before)
        }
        2 => {
            let a = number(input, size)?;
            let b = number(input, size)?;
            if word(input)? != 0 {
                return Err(invalid());
            }
            let boxes = range_boxes(layout, a.min(b), a.max(b), false);
            if boxes.len() > 8192 {
                return Err(invalid());
            }
            put(out, boxes.len())?;
            for (bb, line) in boxes.into_iter().take(8192) {
                put(out, line)?;
                rect(out, bb)?;
            }
            return Ok(());
        }
        _ => return Err(invalid()),
    };
    let stroke = f32::from_bits(word(input)?);
    point(out, Some((at, side)))?;
    if let Some(index) = before {
        put(out, index)?;
    } else {
        out.write_all(&[255; 4])?;
    }
    put(out, flow.visual_line(at, side).0)?;
    rect(out, flow.caret(at, side, stroke))?;
    for right in [false, true] {
        point(out, visual_step(layout, at, side, right, false))?;
    }
    Ok(())
}

// The optional RTL mode supplies only the two explicit test faces.
static RTL_FACES: std::sync::OnceLock<[Vec<u8>; 2]> = std::sync::OnceLock::new();

fn rtl_system() -> io::Result<TextSystem> {
    let mut paths = std::env::args_os().skip(2);
    let mut load = || -> io::Result<Vec<u8>> {
        let file = std::fs::File::open(paths.next().ok_or_else(invalid)?)?;
        let mut bytes = Vec::new();
        file.take(4194305).read_to_end(&mut bytes)?;
        if bytes.is_empty() || bytes.len() > 4194304 {
            return Err(invalid());
        }
        Ok(bytes)
    };
    RTL_FACES.set([load()?, load()?]).map_err(|_| invalid())?;
    let [arabic, inter] = RTL_FACES.get().ok_or_else(invalid)?;
    Ok(TextSystem::new(
        &[arabic, inter],
        ("Noto Sans Arabic, Inter", "Inter"),
    ))
}

fn visual(layout: &Layout<Ink>, out: &mut impl Write) -> io::Result<()> {
    for line in layout.lines().take(4097) {
        for run in line.runs().take(4096) {
            let id = RTL_FACES
                .get()
                .ok_or_else(invalid)?
                .iter()
                .position(|f| f.as_slice() == run.font().data.as_ref())
                .ok_or_else(invalid)?;
            for cl in run.visual_clusters().take(4096) {
                let r = cl.text_range();
                let n = cl.glyphs().take(9).count();
                if n > 8 {
                    return Err(invalid());
                }
                write!(
                    out,
                    " {} {} {} {id} {} {n} {}",
                    r.start,
                    r.end,
                    u8::from(cl.is_rtl()),
                    cl.advance().to_bits(),
                    cl.visual_offset().ok_or_else(invalid)?.to_bits()
                )?;
                for g in cl.glyphs().take(8) {
                    write!(
                        out,
                        " {} {} {} {}",
                        g.id,
                        g.advance.to_bits(),
                        g.x.to_bits(),
                        g.y.to_bits()
                    )?;
                }
            }
        }
    }
    writeln!(out)
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mode = std::env::args().nth(1);
    let rtl = matches!(mode.as_deref(), Some("--rtl-measure" | "--rtl-query"));
    let mut system = if rtl {
        rtl_system()?
    } else {
        TextSystem::default()
    };
    let count = number(&mut input, 4096)?;
    let mut buf = [0; 4096];
    for _ in 0..count {
        let size = number(&mut input, 4096)?;
        let direction = match number(&mut input, 2)? {
            0 => Direction::Auto,
            1 => Direction::Ltr,
            _ => Direction::Rtl,
        };
        let width = u16::try_from(word(&mut input)?).map_err(|_| invalid())?;
        let pixels = if rtl {
            u16::try_from(word(&mut input)?).map_err(|_| invalid())?
        } else {
            16
        };
        let anywhere = rtl && number(&mut input, 1)? == 1;
        let queries = number(&mut input, 65536)?;
        let raw = buf.get_mut(..size).ok_or_else(invalid)?;
        input.read_exact(raw)?;
        let text = std::str::from_utf8(raw).map_err(|_| invalid())?;
        let options = RichLayoutOptions::new().direction(direction);
        let options = if anywhere {
            options.wrap_anywhere()
        } else {
            options
        };
        let layout = system.layout_rich_with(
            text,
            &[],
            TextStyle::new(f32::from(pixels), 400.0),
            1.0,
            (width != 0).then_some(f32::from(width)),
            options,
        );
        if matches!(mode.as_deref(), Some("--measure" | "--rtl-measure")) {
            measure(&layout, text, &mut out, rtl)?;
        }
        for _ in 0..queries {
            query(&mut input, &layout, size, &mut out)?;
        }
    }
    out.flush()
}
