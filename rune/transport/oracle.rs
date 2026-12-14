#![forbid(unsafe_code)]

// Test adapter inside the pinned rune-image crate. The frames only supply
// backing storage. Rune owns all clock, control, frame and deadline decisions.
use crate::animated::{AnimationControl, Motion, clock::AnimClock};
use crate::{Image, ImageError, Pixels, State};
use rune_core::time::{self, Instant};
use std::fs::File;
use std::io::{BufReader, BufWriter, Error, Read, Result, Write};
use std::path::Path;
use std::sync::Arc;
use std::time::Duration;

fn read<const N: usize>(r: &mut impl Read) -> Result<[u8; N]> {
    let mut bytes = [0; N];
    r.read_exact(&mut bytes)?;
    Ok(bytes)
}

fn count(r: &mut impl Read, max: usize) -> Result<usize> {
    let n = usize::try_from(u32::from_le_bytes(read(r)?)).map_err(Error::other)?;
    if n > max {
        return Err(Error::other("fixture too large"));
    }
    Ok(n)
}

fn chain() -> Result<crate::Decoded> {
    super::mip_chain(1, 1, &[0, 0, 0, 255]).map_err(|_| Error::other("missing pixel"))
}

fn attach(image: &Image, ends: &[f64]) -> Result<()> {
    let mut decoded = chain()?;
    if ends.len() > 1 {
        let mut frames = Vec::new();
        frames.try_reserve_exact(ends.len()).map_err(Error::other)?;
        for _ in 1..ends.len() {
            frames.push(chain()?.mips);
        }
        let mut times = Vec::new();
        times.try_reserve_exact(ends.len()).map_err(Error::other)?;
        times.extend_from_slice(ends);
        decoded.motion = Some(Box::new(Motion::eager(frames, times, None)));
    }
    image.finish(Ok::<_, ImageError>(decoded));
    Ok(())
}

struct View {
    ctrl: AnimationControl,
    clock: AnimClock,
    ends: Vec<f64>,
    start: Instant,
}

fn word(out: &mut impl Write, value: usize) -> Result<()> {
    let v = u32::try_from(value).map_err(Error::other)?;
    out.write_all(&v.to_le_bytes())
}

impl View {
    fn event(&mut self, input: &mut impl Read, out: &mut impl Write) -> Result<()> {
        let tag = u64::from_le_bytes(read(input)?);
        let ns = u64::from_le_bytes(read(input)?);
        let wall = self
            .start
            .checked_add(Duration::from_nanos(ns))
            .ok_or(Error::other("wall"))?;
        let bits = u64::from_le_bytes(read(input)?);
        let mut paint = None;
        let mut deadline = 0.0_f64;
        let mut prefetch = u32::MAX;
        let c = &self.ctrl;
        match tag {
            0 => {}
            1 => {
                let stamp = self.clock.sample(f64::from_bits(bits));
                let result = c.evaluate_at(
                    Some(stamp.eff),
                    &self.ends,
                    stamp.paused,
                    Some(self.clock.stamp()),
                    wall,
                );
                paint = Some(result.frame);
                if !stamp.paused {
                    if let Some(t) = result.next {
                        deadline = stamp.to_raw(t);
                    }
                    if let Some(i) = result.prefetch {
                        prefetch = u32::try_from(i).map_err(Error::other)?;
                    }
                }
            }
            2 => c.play_at(wall),
            3 => c.pause_at(wall),
            4 => c.seek(f64::from_bits(bits)),
            5 => c.seek_frame(usize::try_from(bits).map_err(Error::other)?),
            6 => c.step_at(isize::from_le_bytes(bits.to_le_bytes()), wall),
            7 => c.set_rate_at(
                f32::from_bits(u32::try_from(bits).map_err(Error::other)?),
                wall,
            ),
            8 => c.set_looping_at(bits != 0, wall),
            9 => {
                self.clock.set_paused(bits != 0);
            }
            _ => return Err(Error::other("unknown event")),
        }
        self.snapshot(out, wall, paint, deadline, prefetch)
    }

    fn snapshot(
        &self,
        out: &mut impl Write,
        wall: Instant,
        paint: Option<usize>,
        deadline: f64,
        prefetch: u32,
    ) -> Result<()> {
        let c = &self.ctrl;
        let frame = c.current_frame_at(wall);
        if paint.is_some_and(|i| i != frame) {
            return Err(Error::other("paint and control disagree"));
        }
        out.write_all(&frame.to_le_bytes())?;
        let flags = usize::from(c.is_playing_at(wall)) | (usize::from(c.looping()) << 1);
        word(out, flags)?;
        out.write_all(&c.rate().to_le_bytes())?;
        out.write_all(&c.time_at(wall).to_le_bytes())?;
        out.write_all(&deadline.to_le_bytes())?;
        out.write_all(&prefetch.to_le_bytes())?;
        let phase = if self.clock.is_paused() {
            1
        } else if self.clock.is_frozen() {
            2
        } else {
            0
        };
        word(out, phase)
    }
}

#[test]
fn capture() -> Result<()> {
    let dir = Path::new(env!("CARGO_MANIFEST_DIR"));
    let mut input = BufReader::new(File::open(dir.join("input.bin"))?);
    let mut out = BufWriter::new(File::create(dir.join("output.bin"))?);
    for _ in 0..count(&mut input, 256)? {
        let pending = count(&mut input, 4096)?;
        let n = count(&mut input, 256)?;
        let events = count(&mut input, 4096)?;
        let mut ends = Vec::new();
        ends.try_reserve_exact(n).map_err(Error::other)?;
        for _ in 0..n {
            ends.push(f64::from_le_bytes(read(&mut input)?));
        }
        let ctrl = AnimationControl::new();
        let image = Image::new(Arc::new(State::new([1; 32], Pixels::new())));
        let _backing = image.controlled(&ctrl);
        let mut view = View {
            ctrl,
            clock: AnimClock::default(),
            ends,
            start: time::now(),
        };
        for _ in 0..pending {
            view.event(&mut input, &mut out)?;
        }
        attach(&image, &view.ends)?;
        for _ in pending..events {
            view.event(&mut input, &mut out)?;
        }
    }
    if input.read(&mut [0])? != 0 {
        return Err(Error::other("trailing fixture bytes"));
    }
    out.flush()
}
