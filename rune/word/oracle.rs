//! Compare logical word targets, `SelectWord` and eight platform word chords.
#![forbid(unsafe_code)]
use rune_edit::{
    EditCmd, Key, KeyEvent, KeyPlatform, Mods, TextEdit, next_word_in_on, prev_word_in,
};
use std::io::{self, Read, Write};

fn word(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| io::ErrorKind::InvalidInput.into())
}

fn emit(out: &mut impl Write, fields: &[usize]) -> io::Result<()> {
    for &value in fields.iter().take(4) {
        let x = u32::try_from(value).map_err(|_| io::ErrorKind::InvalidData)?;
        out.write_all(&x.to_le_bytes())?;
    }
    Ok(())
}

fn actions(
    text: &str,
    anchor: usize,
    focus: usize,
    platform: KeyPlatform,
    out: &mut impl Write,
) -> io::Result<()> {
    for shift in [false, true] {
        for key in [Key::Left, Key::Right, Key::Backspace, Key::Delete] {
            let mut field = TextEdit::new(text);
            field.set_selection(anchor, focus);
            let option = platform == KeyPlatform::Mac;
            let mods = Mods {
                cmd: !option,
                ctrl: !option,
                alt: option,
                shift,
                ..Mods::default()
            };
            let _effect = field.key_in_on(&KeyEvent { key, mods }, None, platform);
            let removed = text
                .len()
                .checked_sub(field.text.len())
                .ok_or(io::ErrorKind::InvalidData)?;
            let end = field
                .focus
                .checked_add(removed)
                .ok_or(io::ErrorKind::InvalidData)?;
            if text.get(..field.focus) != field.text.get(..field.focus)
                || text.get(end..) != field.text.get(field.focus..)
            {
                return Err(io::ErrorKind::InvalidData.into());
            }
            emit(out, &[field.anchor, field.focus, removed])?;
        }
    }
    Ok(())
}

fn platform() -> io::Result<KeyPlatform> {
    let mut args = std::env::args_os().skip(1);
    let name = args.next();
    if args.next().is_some() {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    match name {
        None => Ok(KeyPlatform::Linux),
        Some(arg) if arg == "linux" => Ok(KeyPlatform::Linux),
        Some(arg) if arg == "mac" => Ok(KeyPlatform::Mac),
        Some(arg) if arg == "windows" => Ok(KeyPlatform::Windows),
        _ => Err(io::ErrorKind::InvalidInput.into()),
    }
}

fn main() -> io::Result<()> {
    let platform = platform()?;
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let count = word(&mut input)?;
    if count > 131_072 {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let mut data = vec![0; 65_536].into_boxed_slice();
    for _ in 0..count {
        let size = word(&mut input)?;
        let anchor = word(&mut input)?;
        let focus = word(&mut input)?;
        let full = word(&mut input)?;
        let bytes = data.get_mut(..size).ok_or(io::ErrorKind::InvalidInput)?;
        input.read_exact(bytes)?;
        let text = std::str::from_utf8(bytes).map_err(|_| io::ErrorKind::InvalidData)?;
        if !text.is_char_boundary(anchor) || !text.is_char_boundary(focus) || full > 1 {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        let mut field = TextEdit::new(text);
        field.set_selection(anchor, focus);
        let _effect = field.apply_command(EditCmd::SelectWord, None, false, None, 1);
        emit(
            &mut out,
            &[
                prev_word_in(text, focus, &[]),
                next_word_in_on(text, focus, &[], platform),
                field.anchor,
                field.focus,
            ],
        )?;
        if full == 1 {
            actions(text, anchor, focus, platform, &mut out)?;
        }
    }
    out.flush()
}
