#![forbid(unsafe_code)]

// The capture script supplies both modules verbatim from the pinned Rune source.
mod motion;
mod scan;

use std::io::{self, BufReader, BufWriter, Read, Write};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn word(input: &mut impl Read) -> Result<u32> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    Ok(u32::from_le_bytes(bytes))
}

fn capture(input: &mut impl Read, output: &mut impl Write) -> Result<()> {
    let size = usize::try_from(word(input)?)?;
    let plays = std::num::NonZeroU32::new(word(input)?).map(std::num::NonZeroU32::get);
    let count = word(input)?;
    if size > 16_777_216 || count > 1_048_576 {
        return Err("animation fixture too large".into());
    }
    let mut data = Vec::new();
    data.try_reserve_exact(size)?;
    data.resize(size, 0);
    input.read_exact(&mut data)?;

    let timeline = scan::scan_gif_ends(&data)
        .or_else(|| scan::scan_apng_ends(&data))
        .or_else(|| scan::scan_webp_ends(&data))
        .filter(|ends| count == 0 || !ends.is_empty());
    if let Some(ends) = &timeline {
        output.write_all(&u32::try_from(ends.len())?.to_le_bytes())?;
        for end in ends {
            output.write_all(&end.to_le_bytes())?;
        }
    } else {
        output.write_all(&u32::MAX.to_le_bytes())?;
    }

    for _ in 0..count {
        let mut bytes = [0; 8];
        input.read_exact(&mut bytes)?;
        if let Some(ends) = &timeline {
            let (index, next) = motion::at_ends(ends, plays, f64::from_le_bytes(bytes));
            output.write_all(&u32::try_from(index)?.to_le_bytes())?;
            output.write_all(&[u8::from(next.is_some())])?;
            output.write_all(&next.unwrap_or_default().to_le_bytes())?;
        }
    }
    Ok(())
}

fn main() -> Result<()> {
    let mut input = BufReader::new(io::stdin().lock());
    let mut output = BufWriter::new(io::stdout().lock());
    let cases = word(&mut input)?;
    if cases > 65_536 {
        return Err("too many animation fixtures".into());
    }
    for _ in 0..cases {
        capture(&mut input, &mut output)?;
    }
    output.flush()?;
    Ok(())
}
