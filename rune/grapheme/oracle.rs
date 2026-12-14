//! Read bounded UTF-8 fields and emit the pinned edit engine's byte targets.
#![forbid(unsafe_code)]
use rune_edit::{Key, KeyEvent, KeyPlatform, Mods, TextEdit, next_char, prev_backspace, prev_char};
use std::io::{self, Read, Write};

fn word(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| io::ErrorKind::InvalidData.into())
}

fn write_word(out: &mut impl Write, value: usize) -> io::Result<()> {
    let word = u32::try_from(value).map_err(|_| io::ErrorKind::InvalidData)?;
    out.write_all(&word.to_le_bytes())
}

fn keys(text: &str, pos: usize, out: &mut impl Write) -> io::Result<()> {
    for (key, shift) in [
        (Key::Left, false),
        (Key::Right, false),
        (Key::Left, true),
        (Key::Right, true),
        (Key::Backspace, false),
        (Key::Delete, false),
    ] {
        let mut edit = TextEdit::new(text);
        edit.set_selection(pos, pos);
        let mods = Mods {
            shift,
            ..Mods::default()
        };
        let _effect = edit.key_in_on(&KeyEvent { key, mods }, None, KeyPlatform::Linux);
        let removed = text
            .len()
            .checked_sub(edit.text.len())
            .ok_or(io::ErrorKind::InvalidData)?;
        let stop = edit
            .focus
            .checked_add(removed)
            .ok_or(io::ErrorKind::InvalidData)?;
        if text.get(..edit.focus) != edit.text.get(..edit.focus)
            || text.get(stop..) != edit.text.get(edit.focus..)
        {
            return Err(io::ErrorKind::InvalidData.into());
        }
        write_word(out, edit.anchor)?;
        write_word(out, edit.focus)?;
        write_word(out, removed)?;
    }
    Ok(())
}

fn replay(input: &mut impl Read, out: &mut impl Write, actions: bool) -> io::Result<()> {
    let count = word(input)?;
    if count > 131072 {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let mut data = [0; 65536];
    for _ in 0..count {
        let len = word(input)?;
        let pos = word(input)?;
        let _unicode = word(input)?;
        let bytes = data.get_mut(..len).ok_or(io::ErrorKind::InvalidInput)?;
        input.read_exact(bytes)?;
        let text = std::str::from_utf8(bytes).map_err(|_| io::ErrorKind::InvalidData)?;
        if !text.is_char_boundary(pos) {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        if actions {
            keys(text, pos, out)?;
            continue;
        }
        for stop in [
            prev_char(text, pos),
            next_char(text, pos),
            prev_backspace(text, pos),
        ] {
            write_word(out, stop)?;
        }
    }
    out.flush()
}

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mode = std::env::args().nth(1);
    if mode.as_deref() == Some("--pict") {
        let mut start = None;
        for code in 0..=0x110000_u32 {
            let pict = char::from_u32(code).is_some_and(rune_text::is_pictographic);
            match (pict, start) {
                (true, None) => start = Some(code),
                (false, Some(first)) => {
                    let last = code.checked_sub(1).ok_or(io::ErrorKind::InvalidData)?;
                    writeln!(out, "{first} {last}")?;
                    start = None;
                }
                _ => {}
            }
        }
        return out.flush();
    }
    replay(
        &mut io::stdin().lock(),
        &mut out,
        mode.as_deref() == Some("--keys"),
    )
}
