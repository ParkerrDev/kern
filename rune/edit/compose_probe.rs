//! Test adapter for the pinned rune-edit library. Each request is one IME event.
#![forbid(unsafe_code)]

use rune_edit::{Caret, Ime, InputBudget, TextEdit};
use std::io::{self, ErrorKind, Read, Write};

fn word(input: &mut impl Read) -> io::Result<usize> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    usize::try_from(u32::from_le_bytes(bytes)).map_err(|_| ErrorKind::InvalidInput.into())
}

fn string(input: &mut impl Read) -> io::Result<String> {
    let size = word(input)?;
    if size > 256 {
        return Err(ErrorKind::InvalidInput.into());
    }
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(size)
        .map_err(|_| ErrorKind::OutOfMemory)?;
    bytes.resize(size, 0);
    input.read_exact(&mut bytes)?;
    String::from_utf8(bytes).map_err(|_| ErrorKind::InvalidData.into())
}

fn open(input: &mut impl Read) -> io::Result<TextEdit> {
    let text = string(input)?;
    let mut edit = TextEdit::new(&text);
    let primary = Caret::selection(word(input)?, word(input)?);
    let extra = match word(input)? {
        0 => None,
        1 => Some(Caret::selection(word(input)?, word(input)?)),
        _ => return Err(ErrorKind::InvalidInput.into()),
    };
    edit.set_carets(primary, extra);
    Ok(edit)
}

fn preedit(input: &mut impl Read) -> io::Result<Ime> {
    let text = string(input)?;
    let offsets = (word(input)?, word(input)?);
    // Event payloads are at most 256 bytes. Reserve 257 for no cursor.
    let cursor = (offsets != (257, 257)).then_some(offsets);
    Ok(Ime::Preedit(text, cursor, Vec::new()))
}

fn step(edit: &mut TextEdit, input: &mut impl Read) -> io::Result<()> {
    let event = word(input)?;
    let limit = word(input)?;
    if limit > 256 {
        return Err(ErrorKind::InvalidInput.into());
    }
    let budget = match word(input)? {
        0 => InputBudget::chars(limit),
        1 => InputBudget::utf16(limit),
        _ => return Err(ErrorKind::InvalidInput.into()),
    };
    let single = match word(input)? {
        0 => false,
        1 => true,
        _ => return Err(ErrorKind::InvalidInput.into()),
    };
    if event == 9 {
        *edit = open(input)?;
    }
    edit.set_input_budget(Some(budget));
    edit.set_single_line(single);
    let action = match event {
        0 => Some(preedit(input)?),
        1 => Some(Ime::Commit(string(input)?)),
        2 => Some(Ime::Select(word(input)?..word(input)?)),
        3 => Some(Ime::Enabled),
        4 => Some(Ime::Disabled),
        5 => {
            let _finished = edit.finish_composition();
            None
        }
        6 => {
            edit.cancel_composition();
            None
        }
        7 => {
            edit.undo();
            None
        }
        8 => {
            edit.redo();
            None
        }
        9 => None,
        _ => return Err(ErrorKind::InvalidInput.into()),
    };
    if let Some(ime) = action {
        let _outcome = edit.ime(&ime);
    }
    Ok(())
}

fn emit(out: &mut impl Write, value: usize) -> io::Result<()> {
    let n = u32::try_from(value).map_err(|_| ErrorKind::InvalidData)?;
    out.write_all(&n.to_le_bytes())
}

fn snapshot(edit: &TextEdit, out: &mut impl Write) -> io::Result<()> {
    let (mark, cursor) = edit.preedit().unwrap_or(("", None));
    let (a, b) = cursor.unwrap_or((257, 257));
    let (undo, redo) = edit.history_len();
    let carets = edit.carets();
    if carets.len() > 2 {
        return Err(ErrorKind::InvalidData.into());
    }
    for text in [edit.text.as_str(), mark] {
        emit(out, text.len())?;
        out.write_all(text.as_bytes())?;
    }
    for value in [a, b, undo, redo, carets.len()] {
        emit(out, value)?;
    }
    for caret in carets.into_iter().take(2) {
        emit(out, caret.anchor)?;
        emit(out, caret.focus)?;
    }
    Ok(())
}

fn display(edit: &TextEdit, input: &mut impl Read, out: &mut impl Write) -> io::Result<()> {
    let pos = word(input)?;
    let start = word(input)?;
    let end = word(input)?;
    let (shown, marked) = edit.display();
    let absent = 65535;
    let (left, stop) = marked.unwrap_or((absent, absent));
    let mut cursor = (absent, absent);
    if let Some((_, Some((a, b)))) = edit.preedit() {
        cursor = (
            left.checked_add(a).ok_or(ErrorKind::InvalidData)?,
            left.checked_add(b).ok_or(ErrorKind::InvalidData)?,
        );
    }
    let map = edit.display_map_cow();
    for value in [
        shown.len(),
        left,
        stop,
        cursor.0,
        cursor.1,
        map.model_to_display(pos),
        map.model_to_display_end(pos),
        map.display_to_model_start(pos),
        map.display_to_model(pos),
        map.display_to_model_nearest(pos),
    ] {
        emit(out, value)?;
    }
    let pieces = edit.map_range_to_display(start, end);
    if pieces.len() > 2 {
        return Err(ErrorKind::InvalidData.into());
    }
    emit(out, pieces.len())?;
    for (a, b) in pieces.into_iter().take(2) {
        out.write_all(&a.to_le_bytes())?;
        out.write_all(&b.to_le_bytes())?;
    }
    out.write_all(shown.as_bytes())
}

fn main() -> io::Result<()> {
    let views = std::env::args_os().nth(1).is_some_and(|s| s == "display");
    let mut input = io::stdin().lock();
    let mut out = io::BufWriter::new(io::stdout().lock());
    let mut edit = TextEdit::new("");
    let count = word(&mut input)?;
    if count > 65536 {
        return Err(ErrorKind::InvalidInput.into());
    }
    for _ in 0..count {
        step(&mut edit, &mut input)?;
        if views {
            display(&edit, &mut input, &mut out)?;
        } else {
            snapshot(&edit, &mut out)?;
        }
    }
    out.flush()
}
