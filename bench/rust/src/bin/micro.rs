// One bounded KERNMIC1 request per process.
use anyhow::{Context, Result, ensure};
use std::io::{Read, Write};

const CAP: usize = 1 << 20;
const LIMIT: u64 = 2_097_201;
const RANGE: u8 = 1;
const SYNTAX: u8 = 2;
const OVERFLOW: u8 = 3;
const SHAPE: u8 = 4;
const RESOURCE: u8 = 5;

type Reply<T> = std::result::Result<T, u8>;

fn space<T>(count: usize) -> Reply<Vec<T>> {
    let mut v = Vec::new();
    v.try_reserve_exact(count).map_err(|_| RESOURCE)?;
    Ok(v)
}

struct Operand {
    storage: Vec<u8>,
    padding: usize,
}

impl Operand {
    fn new(input: &[u8]) -> Reply<Self> {
        let mut storage = space::<u8>(input.len().checked_add(15).ok_or(SHAPE)?)?;
        let padding = storage.as_ptr().align_offset(16);
        if padding > 15 {
            return Err(RESOURCE);
        }
        storage.resize(padding, 0);
        storage.extend_from_slice(input);
        Ok(Self { storage, padding })
    }

    fn bytes(&mut self) -> Reply<&mut [u8]> {
        self.storage.get_mut(self.padding..).ok_or(SHAPE)
    }
}

struct Request {
    left: Operand,
    right: Operand,
    region: std::ops::Range<usize>,
    needle: u8,
}

fn prepare(name: &str, input: &[u8]) -> Reply<Request> {
    let (head, payload) = input.split_at_checked(48).ok_or(SHAPE)?;
    let (magic, fields) = head.split_at_checked(8).ok_or(SHAPE)?;
    if magic != b"KERNMIC1" {
        return Err(SHAPE);
    }
    let mut words = fields.as_chunks::<8>().0.iter();
    let mut next = || {
        let data = *words.next().ok_or(SHAPE)?;
        usize::try_from(u64::from_le_bytes(data)).map_err(|_| SHAPE)
    };
    let (start, n, a, b) = (next()?, next()?, next()?, next()?);
    let needle = u8::try_from(next()?).map_err(|_| SHAPE)?;
    if a > CAP || b > CAP || a.checked_add(b) != Some(payload.len()) {
        return Err(SHAPE);
    }
    let end = start.checked_add(n).ok_or(RANGE)?;
    if end > a || (matches!(name, "byte_copy" | "byte_compare") && end > b) {
        return Err(RANGE);
    }
    let (left, right) = payload.split_at_checked(a).ok_or(SHAPE)?;
    Ok(Request {
        left: Operand::new(left)?,
        right: Operand::new(right)?,
        region: start..end,
        needle,
    })
}

fn decimal(input: &[u8], out: &mut Vec<u8>) -> Reply<()> {
    if input.is_empty() {
        return Ok(());
    }
    let lines = input.strip_suffix(b"\n").ok_or(SYNTAX)?;
    for line in lines.split(|b| *b == b'\n') {
        let signed = line.strip_prefix(b"-");
        let digits = signed.unwrap_or(line);
        if !(1..=19).contains(&digits.len()) {
            return Err(SYNTAX);
        }
        let mut value = 0_u64;
        for &digit in digits {
            if !digit.is_ascii_digit() {
                return Err(SYNTAX);
            }
            value = value
                .checked_mul(10)
                .and_then(|v| v.checked_add(u64::from(digit.wrapping_sub(b'0'))))
                .ok_or(OVERFLOW)?;
        }
        let limit = if signed.is_some() {
            1_u64 << 63
        } else {
            i64::MAX.unsigned_abs()
        };
        if value > limit {
            return Err(OVERFLOW);
        }
        let bits = if signed.is_some() {
            value.wrapping_neg()
        } else {
            value
        };
        out.extend_from_slice(&bits.to_le_bytes());
    }
    Ok(())
}

fn radix(input: &[u8], out: &mut Vec<u8>) -> Reply<()> {
    let (rows, tail) = input.as_chunks::<8>();
    if !tail.is_empty() {
        return Err(SHAPE);
    }
    let mut ordered = space(rows.len())?;
    let mut scratch = space(rows.len())?;
    ordered.extend_from_slice(rows);
    scratch.resize(rows.len(), [0; 8]);
    for pass in 0..4 {
        let mut next = [0_usize; 256];
        for row in &ordered {
            let key = usize::from(*row.get(pass).ok_or(SHAPE)?);
            let count = next.get_mut(key).ok_or(SHAPE)?;
            *count = count.checked_add(1).ok_or(SHAPE)?;
        }
        if next.contains(&rows.len()) {
            continue;
        }
        let mut base = 0_usize;
        for item in &mut next {
            let count = *item;
            *item = base;
            base = base.checked_add(count).ok_or(SHAPE)?;
        }
        for row in &ordered {
            let key = usize::from(*row.get(pass).ok_or(SHAPE)?);
            let pos = next.get_mut(key).ok_or(SHAPE)?;
            *scratch.get_mut(*pos).ok_or(SHAPE)? = *row;
            *pos = pos.checked_add(1).ok_or(SHAPE)?;
        }
        std::mem::swap(&mut ordered, &mut scratch);
    }
    out.extend_from_slice(ordered.as_flattened());
    Ok(())
}

type Slot = Option<(u32, u32)>;

fn bucket(table: &[Slot], key: u32) -> Reply<usize> {
    let mask = table.len().checked_sub(1).ok_or(SHAPE)?;
    let mut index = usize::try_from(key).map_err(|_| SHAPE)? & mask;
    for _ in 0..table.len() {
        if table.get(index).ok_or(SHAPE)?.is_none_or(|(k, _)| k == key) {
            return Ok(index);
        }
        index = index.wrapping_add(1) & mask;
    }
    Err(SHAPE)
}

fn lookup(input: &[u8], out: &mut Vec<u8>) -> Reply<()> {
    let (rows, tail) = input.as_chunks::<16>();
    if !tail.is_empty() {
        return Err(SHAPE);
    }
    let capacity = rows
        .len()
        .checked_mul(2)
        .and_then(usize::checked_next_power_of_two)
        .ok_or(SHAPE)?
        .max(512);
    let mut table = space(capacity)?;
    table.resize(capacity, None);
    for row in rows {
        let (key, value) = row
            .first_chunk::<8>()
            .ok_or(SHAPE)?
            .split_at_checked(4)
            .ok_or(SHAPE)?;
        let key = u32::from_le_bytes(key.try_into().map_err(|_| SHAPE)?);
        let value = u32::from_le_bytes(value.try_into().map_err(|_| SHAPE)?);
        let pos = bucket(&table, key)?;
        *table.get_mut(pos).ok_or(SHAPE)? = Some((key, value));
    }
    for row in rows {
        let (queries, _) = row.last_chunk::<8>().ok_or(SHAPE)?.as_chunks::<4>();
        for query in queries {
            let pos = bucket(&table, u32::from_le_bytes(*query))?;
            let item = table.get(pos).ok_or(SHAPE)?;
            out.push(u8::from(item.is_some()));
            out.extend_from_slice(&item.map_or(0, |(_, v)| v).to_le_bytes());
        }
    }
    Ok(())
}

fn work(name: &str, req: &mut Request, out: &mut Vec<u8>) -> Reply<()> {
    let left = req.left.bytes()?;
    let right = req.right.bytes()?;
    let active = left.get(req.region.clone()).ok_or(RANGE)?;
    match name {
        "byte_scan" => {
            let pos = active
                .iter()
                .position(|x| *x == req.needle)
                .unwrap_or(active.len());
            out.extend_from_slice(&pos.to_le_bytes());
        }
        "byte_copy" => {
            right
                .get_mut(req.region.clone())
                .ok_or(RANGE)?
                .copy_from_slice(active);
            out.extend_from_slice(left);
            out.extend_from_slice(right);
        }
        "byte_compare" => {
            let order = active.cmp(right.get(req.region.clone()).ok_or(RANGE)?);
            out.extend_from_slice(&(order as i64).to_le_bytes());
        }
        "integer_parse" => decimal(active, out)?,
        "stable_sort" => radix(active, out)?,
        "hash_map_lookup" => lookup(active, out)?,
        "checked_add_loop" | "modular_add_loop" => {
            let (words, tail) = active.as_chunks::<8>();
            if !tail.is_empty() {
                return Err(SHAPE);
            }
            if name == "checked_add_loop" {
                let sum = words
                    .iter()
                    .try_fold(0_i64, |s, w| s.checked_add(i64::from_le_bytes(*w)))
                    .ok_or(OVERFLOW)?;
                out.extend_from_slice(&sum.to_le_bytes());
            } else {
                let sum = words
                    .iter()
                    .fold(0_u64, |s, w| s.wrapping_add(u64::from_le_bytes(*w)));
                out.extend_from_slice(&sum.to_le_bytes());
            }
        }
        _ => return Err(SHAPE),
    }
    Ok(())
}

fn request(name: &str, packet: &[u8]) -> Reply<Vec<u8>> {
    let mut req = prepare(name, packet)?;
    let mut out = space(4 * CAP)?;
    // Begin prepared operation
    let result = work(name, &mut req, &mut out);
    // Finish prepared operation
    result?;
    Ok(out)
}

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let name = args.next().context("operation required")?;
    ensure!(args.next().is_none(), "unexpected arguments");
    let mut packet = Vec::new();
    packet.try_reserve_exact(
        usize::try_from(LIMIT)?
            .checked_add(32)
            .context("input bound")?,
    )?;
    std::io::stdin()
        .lock()
        .take(LIMIT)
        .read_to_end(&mut packet)?;
    let mut stdout = std::io::stdout().lock();
    match request(&name, &packet) {
        Ok(bytes) => {
            stdout.write_all(&[0])?;
            stdout.write_all(&bytes)?;
        }
        Err(status) => stdout.write_all(&[status])?,
    }
    stdout.flush()?;
    Ok(())
}
