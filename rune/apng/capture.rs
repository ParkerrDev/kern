#![forbid(unsafe_code)]

use image::{AnimationDecoder, ImageDecoder, Limits, codecs::png::PngDecoder};
use std::io::{self, BufWriter, Cursor, Read, Write};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut data = Vec::new();
    data.try_reserve_exact(65_537)?;
    io::stdin().lock().take(65_537).read_to_end(&mut data)?;
    if data.len() > 65_536 {
        return Err("input exceeds fixture budget".into());
    }

    let mut limits = Limits::default();
    limits.max_image_width = Some(128);
    limits.max_image_height = Some(128);
    limits.max_alloc = Some(1_048_576);
    let decoder = PngDecoder::with_limits(Cursor::new(data), limits)?;
    if !decoder.is_apng()? {
        return Err("missing animation control".into());
    }
    let (width, height) = decoder.dimensions();
    let mut output = BufWriter::new(io::stdout().lock());
    output.write_all(&width.to_le_bytes())?;
    output.write_all(&height.to_le_bytes())?;
    for (index, frame) in decoder.apng()?.into_frames().take(17).enumerate() {
        if index == 16 {
            return Err("too many frames".into());
        }
        let pixels = frame?.into_buffer();
        if pixels.dimensions() != (width, height) {
            return Err("expected a composited frame".into());
        }
        output.write_all(pixels.as_raw())?;
    }
    output.flush()?;
    Ok(())
}
