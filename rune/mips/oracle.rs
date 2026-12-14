// Test-only adapter. Rune owns level selection and every output pixel.
use std::fs::File;
use std::io::{BufReader, BufWriter, Read, Write};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn word(input: &mut impl Read) -> Result<u32> {
    let mut b = [0; 4];
    input.read_exact(&mut b)?;
    Ok(u32::from_le_bytes(b))
}

fn frame(input: &mut impl Read, output: &mut impl Write) -> Result<()> {
    let width = word(input)?;
    let height = word(input)?;
    let count = word(input)?;
    if !(1..=1024).contains(&width) || !(1..=1024).contains(&height) || count > 64 {
        return Err("invalid fixture dimensions or query count".into());
    }
    let size = width
        .checked_mul(height)
        .and_then(|n| n.checked_mul(4))
        .ok_or("invalid frame size")?;
    let mut pixels = vec![0; usize::try_from(size)?];
    input.read_exact(&mut pixels)?;
    let image = crate::mips::mip_chain(width, height, &pixels)?;
    let levels = image.mips.len();
    if !(1..=11).contains(&levels) {
        return Err("unexpected mip count".into());
    }
    output.write_all(&u32::try_from(levels)?.to_le_bytes())?;
    for level in 0..levels {
        let mip = image.mips.get(level).ok_or("missing level")?;
        output.write_all(&mip.width.to_le_bytes())?;
        output.write_all(&mip.height.to_le_bytes())?;
        output.write_all(&mip.pixels)?;
    }
    for _ in 0..count {
        let filter = match word(input)? {
            1 => crate::ImageFilter::Linear,
            2 => crate::ImageFilter::Nearest,
            _ => return Err("invalid filter".into()),
        };
        let drawn = [f32::from_bits(word(input)?), f32::from_bits(word(input)?)];
        let limit = word(input)?;
        let (level, w, h) = image.mips.pick_level(drawn, filter, limit);
        output.write_all(&u32::try_from(level)?.to_le_bytes())?;
        output.write_all(&w.to_le_bytes())?;
        output.write_all(&h.to_le_bytes())?;
    }
    Ok(())
}

#[test]
fn capture() -> Result<()> {
    let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut input = BufReader::new(File::open(dir.join("input.bin"))?);
    let mut output = BufWriter::new(File::create(dir.join("output.bin"))?);
    let count = word(&mut input)?;
    if !(1..=128).contains(&count) {
        return Err("invalid fixture count".into());
    }
    for _ in 0..count {
        frame(&mut input, &mut output)?;
    }
    if input.read(&mut [0])? != 0 {
        return Err("extra fixture data".into());
    }
    tables(&mut output)?;
    output.flush()?;
    Ok(())
}

fn tables(out: &mut impl Write) -> Result<()> {
    let lut = &*super::SRGB;
    for v in &lut.decode {
        out.write_all(&v.to_le_bytes())?;
    }
    for i in 0..255u8 {
        let linear = rune_core::color::srgb_decode((f32::from(i) + 0.5) / 255.0);
        out.write_all(&linear.to_le_bytes())?;
        out.write_all(&[lut.encode(linear, 255), lut.encode(linear.next_down(), 255)])?;
    }
    for code in &lut.decode_u16 {
        out.write_all(&code.to_le_bytes())?;
    }
    for code in 0..=u16::MAX {
        out.write_all(&[lut.encode_u16(code, 255)])?;
    }
    Ok(())
}
