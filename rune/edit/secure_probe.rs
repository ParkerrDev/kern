//! Synthetic fixture adapter for the pinned Rune `SecretInput`. Test data only.
#![forbid(unsafe_code)]

use rune_edit::{Ime, SecretInput};
use std::io::{self, ErrorKind, Read, Write};

fn word(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| ErrorKind::InvalidInput.into())
}

fn emit(out: &mut impl Write, value: usize) -> io::Result<()> {
    let n = u32::try_from(value).map_err(|_| ErrorKind::InvalidData)?;
    out.write_all(&n.to_le_bytes())
}

fn string(input: &mut impl Read) -> io::Result<String> {
    let n = word(input)?;
    if n > 256 {
        return Err(ErrorKind::InvalidInput.into());
    }
    let mut data = Vec::new();
    data.try_reserve_exact(n)
        .map_err(|_| ErrorKind::OutOfMemory)?;
    data.resize(n, 0);
    input.read_exact(&mut data)?;
    String::from_utf8(data).map_err(|_| ErrorKind::InvalidData.into())
}

fn apply(edit: &mut SecretInput, input: &mut impl Read) -> io::Result<bool> {
    let op = word(input)?;
    let a = word(input)?;
    let b = word(input)?;
    let text = string(input)?;
    match op {
        0 => {
            *edit = SecretInput::new(text);
            edit.set_single_line(a == 1);
        }
        1 => edit.set_selection(a, b),
        2 => edit.set_revealed(a == 1),
        3 => {
            let _outcome = edit.paste(&text);
        }
        4 => edit.insert(&text),
        5 => edit.set_single_line(a == 1),
        6 => edit.clear_and_hide(),
        7 => edit.conceal(),
        9 => {
            let _outcome = edit.ime(&Ime::Commit(text));
        }
        _ => return Err(ErrorKind::InvalidInput.into()),
    }
    Ok(op == 7)
}

fn snapshot(
    edit: &SecretInput,
    pos: usize,
    concealed: bool,
    out: &mut impl Write,
) -> io::Result<()> {
    let model = edit.as_secure_edit();
    if model.is_composing() || model.has_history() || !model.is_secure() {
        return Err(ErrorKind::InvalidData.into());
    }
    edit.with_display(|shown| -> io::Result<()> {
        emit(out, shown.len())?;
        out.write_all(shown.as_bytes())
    })?;
    if concealed {
        return Ok(());
    }
    let (a, b) = model.display_selection_range(model.anchor, model.focus);
    for value in [
        model.anchor,
        model.focus,
        model.display_index(pos),
        model.model_index(pos),
        a,
        b,
        usize::from(edit.is_revealed()),
        usize::from(edit.is_pristine()),
    ] {
        emit(out, value)?;
    }
    edit.expose_secret(|sample| -> io::Result<()> {
        emit(out, sample.len())?;
        out.write_all(sample.as_bytes())
    })
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut edit = SecretInput::empty();
    let count = word(&mut input)?;
    if count > 65536 {
        return Err(ErrorKind::InvalidInput.into());
    }
    for _ in 0..count {
        let concealed = apply(&mut edit, &mut input)?;
        snapshot(&edit, word(&mut input)?, concealed, &mut out)?;
    }
    out.flush()
}
