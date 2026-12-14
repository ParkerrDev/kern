use anyhow::{Context, Result, ensure};
use std::io::{Write, stdout};

const LIMIT: usize = 1024;
type Masks = [[u64; 256]; 16];

fn prepare(pattern: &[u8], masks: &mut Masks) -> Result<()> {
    masks.fill([0; 256]);
    for (row, chunk) in masks.iter_mut().zip(pattern.chunks(64)) {
        for (offset, &letter) in chunk.iter().enumerate() {
            let flag = 1_u64.checked_shl(u32::try_from(offset)?).context("bit")?;
            *row.get_mut(usize::from(letter)).context("mask")? |= flag;
        }
    }
    Ok(())
}

fn stripe(
    mask: &[u64; 256],
    top: u32,
    text: &[u8],
    up: &mut [u64],
    down: &mut [u64],
) -> Result<()> {
    let (mut pv, mut mv) = (u64::MAX, 0_u64);
    for ((&letter, rise), fall) in text.iter().zip(up).zip(down) {
        let eq = *mask.get(usize::from(letter)).context("letter")?;
        let vertical = eq | mv;
        let seed = eq | *fall;
        let horizontal = ((seed & pv).wrapping_add(pv) ^ pv) | seed;
        let plus = mv | !(horizontal | pv);
        let minus = pv & horizontal;
        let p = plus.wrapping_shl(1) | *rise;
        let q = minus.wrapping_shl(1) | *fall;
        pv = q | !(vertical | p);
        mv = p & vertical;
        *rise = plus.checked_shr(top).context("column")? & 1;
        *fall = minus.checked_shr(top).context("column")? & 1;
    }
    Ok(())
}

fn distance(
    masks: &Masks,
    pattern: &[u8],
    text: &[u8],
    up: &mut [u64],
    down: &mut [u64],
) -> Result<u16> {
    let rise = up.get_mut(..text.len()).context("length")?;
    let fall = down.get_mut(..text.len()).context("length")?;
    rise.fill(1);
    fall.fill(0);
    for (row, chunk) in masks.iter().zip(pattern.chunks(64)) {
        let top = chunk.len().checked_sub(1).context("empty block")?;
        stripe(row, u32::try_from(top)?, text, rise, fall)?;
    }
    let mut score = u64::try_from(pattern.len())?;
    for (&a, &b) in rise.iter().zip(fall.iter()) {
        score = score
            .checked_add(a)
            .and_then(|v| v.checked_sub(b))
            .context("distance")?;
    }
    Ok(u16::try_from(score)?)
}

const WORDS: usize = 128;
const PAIRS: usize = 8128;

fn pair_slot(i: usize, j: usize) -> Option<usize> {
    let hi = i.max(j);
    hi.checked_mul(hi.checked_sub(1)?)?
        .checked_div(2)?
        .checked_add(i.min(j))
}

fn compare(words: &[std::ffi::OsString], masks: &mut Masks, scores: &mut [u16]) -> Result<()> {
    let mut up = [0_u64; LIMIT];
    let mut down = [0_u64; LIMIT];
    for (i, first) in words.iter().enumerate() {
        let pattern = first.as_encoded_bytes();
        prepare(pattern, masks)?;
        for (j, other) in words.iter().enumerate() {
            let text = other.as_encoded_bytes();
            let a = pattern
                .len()
                .div_ceil(64)
                .checked_mul(text.len())
                .context("work")?;
            let b = text
                .len()
                .div_ceil(64)
                .checked_mul(pattern.len())
                .context("work")?;
            if a < b || (a == b && i < j) {
                let index = pair_slot(i, j).context("index")?;
                *scores.get_mut(index).context("storage")? =
                    distance(masks, pattern, text, &mut up, &mut down)?;
            }
        }
    }
    Ok(())
}

fn main() -> Result<()> {
    let mut words = Vec::new();
    words.try_reserve_exact(WORDS)?;
    for arg in std::env::args_os().skip(1).take(129) {
        ensure!(arg.len() <= LIMIT && words.len() < WORDS, "input too large");
        words.push(arg);
    }
    let mut storage = Vec::new();
    storage.try_reserve_exact(16)?;
    storage.resize(16, [0_u64; 256]);
    let masks: &mut Masks = storage.as_mut_slice().try_into()?;
    let mut scores = Vec::new();
    scores.try_reserve_exact(PAIRS)?;
    scores.resize(PAIRS, 0_u16);
    compare(&words, masks, &mut scores)?;

    let mut output = stdout().lock();
    let mut batch = Vec::new();
    batch.try_reserve_exact(8192)?;
    for i in 0..words.len() {
        for j in i.checked_add(1).context("column")?..words.len() {
            let index = pair_slot(i, j).context("pair")?;
            let value = scores.get(index).context("storage")?;
            if batch.len() > 8171 {
                output.write_all(&batch)?;
                batch.clear();
            }
            writeln!(batch, "{value}")?;
        }
    }
    output.write_all(&batch)?;
    output.flush()?;
    Ok(())
}
