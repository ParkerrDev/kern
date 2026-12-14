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

fn distance(masks: &Masks, pattern: &[u8], text: &[u8]) -> Result<u64> {
    let mut up = [1_u64; LIMIT];
    let mut down = [0_u64; LIMIT];
    let rise = up.get_mut(..text.len()).context("length")?;
    let fall = down.get_mut(..text.len()).context("length")?;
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
    Ok(score)
}

fn main() -> Result<()> {
    let mut words = Vec::new();
    words.try_reserve_exact(128)?;
    for arg in std::env::args_os().skip(1).take(129) {
        ensure!(arg.len() <= LIMIT && words.len() < 128, "input too large");
        words.push(arg);
    }
    let mut storage = Vec::new();
    storage.try_reserve_exact(16)?;
    storage.resize(16, [0_u64; 256]);
    let masks: &mut Masks = storage.as_mut_slice().try_into()?;
    let mut output = stdout().lock();
    let mut pairs = words.iter();
    for _ in 0..words.len() {
        let pattern = pairs.next().context("pair")?.as_encoded_bytes();
        prepare(pattern, masks)?;
        for second in pairs.clone() {
            let score = distance(masks, pattern, second.as_encoded_bytes())?;
            writeln!(output, "{score}")?;
        }
    }
    output.flush()?;
    Ok(())
}
