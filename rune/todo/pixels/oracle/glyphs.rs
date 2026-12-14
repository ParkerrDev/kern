//! Export alpha masks and moving outlines for Todo's two text styles.
use anyhow::{Context, Result, ensure};
use rune_core::tok::type_;
use rune_text::{ATLAS_SIZE, FontConfig, GlyphQuad, TextSystem};
use std::io::{BufWriter, Write};

fn pixel(value: f32) -> Result<usize> {
    ensure!(
        value >= 0.0 && value.fract() == 0.0,
        "invalid pixel coordinate {value}"
    );
    Ok(value.to_string().parse()?)
}

fn mask(out: &mut impl Write, fonts: &TextSystem, glyph: &GlyphQuad) -> Result<()> {
    ensure!(
        glyph.outline.is_none() && !glyph.lcd && glyph.color == 0,
        "expected alpha mask"
    );
    let data = fonts
        .atlas
        .page_data(glyph.atlas_page())
        .context("missing atlas page")?;
    let side = usize::try_from(ATLAS_SIZE)?;
    let [x, y, width, height] = glyph.rect;
    let [u, v] = glyph.atlas_uv();
    let left = pixel(u)?;
    let end = left.checked_add(pixel(width)?).context("column overflow")?;
    let top = pixel(v)?;
    let bottom = top.checked_add(pixel(height)?).context("row overflow")?;
    ensure!(end <= side && bottom <= side, "glyph outside the page");
    writeln!(out, "{} {x} {y} {width} {height}", glyph.byte)?;
    for row in top..bottom {
        let line = data.chunks_exact(side).nth(row).context("missing row")?;
        out.write_all(line.get(left..end).context("short row")?)?;
    }
    Ok(())
}

// Device-pixel offsets relative to Todo's integer display records. The
// 36-point row centers a 16.25-point title and a 15-point Remove label.
// Right-aligned label widths in Rune's layout are on a 1/64-device-pixel grid.
fn origin(text: &str, phase: f32, mode: &str, scale: f32, width: f32) -> [f32; 2] {
    if mode == "0" {
        return [phase, 0.0];
    }
    let measured = rune_text::text_width(width);
    match text {
        "Remove" => [46.0 * scale - measured, 0.5 * scale],
        "Timed curves" => [78.0 * scale - measured, 0.0],
        "Add a todo" => [0.0, 0.0],
        _ => [phase, -0.125 * scale],
    }
}

fn curves(out: &mut impl Write, glyph: &GlyphQuad) -> Result<()> {
    let shape = glyph.outline.context("missing outline")?;
    ensure!(
        shape.coverage == 0
            && shape.radius == 0.0
            && shape.hint == 0
            && shape.zoom.to_bits() == 1.0_f32.to_bits(),
        "unexpected outline transform"
    );
    let [x, y] = shape.pen;
    writeln!(out, "{} {x} {y} {}", shape.record, shape.scale.to_bits())?;
    Ok(())
}

fn text_system(moving: bool) -> TextSystem {
    let config = FontConfig::new()
        .system_fonts(false)
        .families("Inter", "IBM Plex Mono")
        .fonts(&[
            include_bytes!(concat!(env!("RUNE_ASSETS"), "/Inter-Regular.ttf")),
            include_bytes!(concat!(env!("RUNE_ASSETS"), "/Inter-Medium.ttf")),
        ]);
    let mut fonts = TextSystem::with_config(config);
    if moving {
        fonts
            .atlas
            .outlines
            .set_support(rune_text::outline::Support::Drawn);
        fonts.set_emit(rune_text::outline::Emit::Outline);
    }
    fonts
}

fn main() -> Result<()> {
    let mode = std::env::var("TODO_SCALE")?;
    ensure!(
        matches!(mode.as_str(), "0" | "1" | "2"),
        "bad capture scale"
    );
    let scale = match (mode.as_str(), std::env::var_os("TODO_HELD").is_some()) {
        ("2", true) => 1.92,
        (_, true) => 0.96,
        ("2", false) => 2.0,
        _ => 1.0,
    };
    let moving = std::env::var_os("TODO_OUTLINES").is_some();
    let mut fonts = text_system(moving);
    let mut out = BufWriter::new(std::io::stdout().lock());
    let mut glyphs = Vec::new();
    glyphs.try_reserve_exact(32)?;
    for text in std::env::args().skip(1).take(512) {
        ensure!(text.is_ascii() && text.len() < 32, "unexpected caption");
        let style = match text.as_str() {
            _ if matches!(text.as_bytes(), [b'4'..=b'7', b':', ..]) => type_::LABEL,
            "Remove" | "Add a todo" | "Timed curves" => type_::LABEL,
            _ => type_::BODY,
        };
        let phase = match text.as_bytes() {
            [phase @ b'0'..=b'7', b':', ..] => f32::from(phase.abs_diff(b'0') % 4) / 4.0,
            _ => 0.0,
        };
        let content = text.split_once(':').map_or(text.as_str(), |(_, run)| run);
        let width = fonts
            .layout_rich(content, &[], style, scale, None)
            .full_width();
        glyphs.clear();
        fonts.glyphs(
            content,
            style,
            scale,
            origin(content, phase, &mode, scale, width),
            &mut glyphs,
        );
        ensure!(glyphs.len() <= text.len(), "unexpected glyph expansion");
        writeln!(out, "{} {}", glyphs.len(), width.to_bits())?;
        for glyph in &glyphs {
            if moving {
                curves(&mut out, glyph)?;
            } else {
                mask(&mut out, &fonts, glyph)?;
            }
        }
    }
    if moving {
        let data = fonts.atlas.outlines.used_texels();
        ensure!(data.len() <= 65_536, "oversized outline set");
        for word in data.iter().take(65_536).flatten() {
            out.write_all(&word.to_le_bytes())?;
        }
    }
    Ok(out.flush()?)
}
