//! Record measured lines and real editor transitions independently.
#![forbid(unsafe_code)]
use parley::Affinity;
use rune_core::tok::TextStyle;
use rune_edit::{Key, KeyEvent, KeyPlatform, Mods, TextEdit};
use rune_text::{RichLayoutOptions, TextFlow, TextSystem};
use std::io::{self, Read, Write};

fn invalid() -> io::Error {
    io::ErrorKind::InvalidData.into()
}

fn read(input: &mut impl Read, limit: usize) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    let n = usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| invalid())?;
    if n > limit {
        return Err(invalid());
    }
    Ok(n)
}

fn put(out: &mut impl Write, n: usize) -> io::Result<()> {
    out.write_all(&u32::try_from(n).map_err(|_| invalid())?.to_le_bytes())
}

fn side(out: &mut impl Write, affinity: Affinity) -> io::Result<()> {
    put(out, usize::from(affinity == Affinity::Upstream))
}

fn goal(out: &mut impl Write, x: Option<f32>) -> io::Result<()> {
    out.write_all(&x.map_or(u32::MAX, f32::to_bits).to_le_bytes())
}

fn geometry(flow: TextFlow<'_>, out: &mut impl Write) -> io::Result<()> {
    let TextFlow::Single(layout) = flow else {
        return Err(invalid());
    };
    if layout.is_rtl() || layout.len() > 4097 {
        return Err(invalid());
    }
    put(out, layout.len())?;
    for line in layout.lines().take(4097) {
        let m = line.metrics();
        put(out, line.text_range().end)?;
        goal(out, Some(m.inline_min_coord + m.offset))?;
    }
    for line in layout.lines().take(4097) {
        for run in line.runs().take(4097) {
            if run.is_rtl() {
                return Err(invalid());
            }
            for cluster in run.visual_clusters().take(4097) {
                put(out, cluster.text_range().end)?;
                goal(out, Some(cluster.advance()))?;
            }
        }
    }
    put(out, 0)
}

fn snapshot(
    field: &TextEdit,
    flow: TextFlow<'_>,
    column: Option<f32>,
    out: &mut impl Write,
) -> io::Result<()> {
    let at = field.focus;
    let aff = field.affinity;
    put(out, field.anchor)?;
    put(out, at)?;
    side(out, aff)?;
    goal(out, column)?;
    put(out, flow.visual_line(at, aff).0)?;
    let x = flow.caret(at, aff, 0.0).x0;
    // The bounding box widens a binary32 coordinate. Check exact recovery.
    let px = x as f32;
    if f64::from(px) != x {
        return Err(invalid());
    }
    goal(out, Some(px))?;
    for down in [false, true] {
        if let Some((byte, edge, target)) = flow.move_line_strict(at, aff, down, column) {
            put(out, byte)?;
            side(out, edge)?;
            goal(out, Some(target))?;
        } else {
            out.write_all(&[255; 12])?;
        }
    }
    Ok(())
}

fn event(input: &mut impl Read) -> io::Result<KeyEvent> {
    let key = match read(input, 5)? {
        0 => Key::Left,
        1 => Key::Right,
        2 => Key::Up,
        3 => Key::Down,
        4 => Key::Home,
        5 => Key::End,
        _ => return Err(invalid()),
    };
    let flags = read(input, 11)?;
    let mods = Mods {
        shift: flags & 1 != 0,
        cmd: flags & 2 != 0,
        ctrl: flags & 8 != 0,
        ..Mods::default()
    };
    Ok(KeyEvent { key, mods })
}

fn trace(
    text: &str,
    flow: TextFlow<'_>,
    input: &mut impl Read,
    out: &mut impl Write,
) -> io::Result<()> {
    let mut field = TextEdit::new(text);
    let anchor = read(input, text.len())?;
    let focus = read(input, text.len())?;
    if !text.is_char_boundary(anchor) || !text.is_char_boundary(focus) {
        return Err(invalid());
    }
    field.set_selection(anchor, focus);
    if read(input, 1)? == 1 {
        field.affinity = Affinity::Upstream;
    }
    let mut column = None;
    for _ in 0..read(input, 64)? {
        let ev = event(input)?;
        // TextEdit keeps the goal private. Read it separately from the public
        // layout operation. The actual caret below comes from the editor.
        column = if matches!(ev.key, Key::Up | Key::Down) && (!ev.mods.cmd || ev.mods.ctrl) {
            flow.move_line(field.focus, ev.key == Key::Down, column)
                .map(|(_, x)| x)
        } else {
            None
        };
        let _effect = field.key_in_on(&ev, Some(flow), KeyPlatform::Linux);
        if field.text != text {
            return Err(invalid());
        }
        snapshot(&field, flow, column, out)?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    rune_text::set_system_fonts(false);
    rune_text::set_pretty_wrap(false);
    let mut system = TextSystem::default();
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut data = [0; 4096];
    for _ in 0..read(&mut input, 256)? {
        let size = read(&mut input, data.len())?;
        let width = u16::try_from(read(&mut input, 4096)?).map_err(|_| invalid())?;
        let mut opts = RichLayoutOptions::new();
        if read(&mut input, 1)? == 1 {
            opts = opts.wrap_anywhere();
        }
        let count = read(&mut input, 65536)?;
        let bytes = data.get_mut(..size).ok_or_else(invalid)?;
        input.read_exact(bytes)?;
        let text = std::str::from_utf8(bytes).map_err(|_| invalid())?;
        let layout = system.layout_rich_with(
            text,
            &[],
            TextStyle::new(16.0, 400.0),
            1.0,
            Some(f32::from(width)),
            opts,
        );
        let flow = TextFlow::Single(&layout);
        geometry(flow, &mut out)?;
        for _ in 0..count {
            trace(text, flow, &mut input, &mut out)?;
        }
    }
    out.flush()
}
