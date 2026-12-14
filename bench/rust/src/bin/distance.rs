use anyhow::{Result, ensure};
use std::io::{Write, stdout};

const LIMIT: usize = 1024;

fn distance(a: &[u8], b: &[u8]) -> usize {
    let (x, y) = if a.len() <= b.len() { (a, b) } else { (b, a) };
    if x.is_empty() {
        return y.len();
    }
    let mut row = [0_usize; LIMIT];
    for (j, slot) in row.iter_mut().enumerate().take(x.len()) {
        *slot = j.saturating_add(1);
    }
    let mut left = 0;
    for (i, ch) in y.iter().enumerate().take(LIMIT) {
        let mut diag = i;
        left = i.saturating_add(1);
        for (slot, letter) in row.iter_mut().zip(x) {
            let replace = diag.saturating_add(usize::from(ch != letter));
            left = replace.min(left.min(*slot).saturating_add(1));
            diag = *slot;
            *slot = left;
        }
    }
    left
}

fn main() -> Result<()> {
    let mut words = Vec::new();
    words.try_reserve_exact(128)?;
    for arg in std::env::args_os().skip(1).take(129) {
        ensure!(arg.len() <= LIMIT && words.len() < 128, "input too large");
        words.push(arg);
    }
    let mut output = stdout().lock();
    let mut pairs = words.iter();
    for _ in 0..words.len() {
        if let Some(first) = pairs.next() {
            for second in pairs.clone() {
                let d = distance(first.as_encoded_bytes(), second.as_encoded_bytes());
                writeln!(output, "{d}")?;
            }
        }
    }
    Ok(())
}
