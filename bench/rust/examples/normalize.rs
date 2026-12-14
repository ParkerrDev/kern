//! Freestanding chunk converter. The caller provides three disjoint regions.
#![no_std]

const BLOCK: usize = 65_536;
const INVALID: usize = usize::MAX;

/// Return the bytes written, or `usize::MAX` for an invalid chunk.
/// A zero size flushes any pending carriage return.
#[must_use]
pub extern "C" fn normalize(
    input: &[u8; BLOCK],
    output: &mut [u8; BLOCK + 1],
    size: usize,
    pending: &mut u8,
) -> usize {
    let Some(bytes) = input.get(..size) else {
        return INVALID;
    };
    let mut dst = output.iter_mut();
    let mut held = *pending != 0;
    for &byte in bytes {
        if held && byte != b'\n' {
            let Some(slot) = dst.next() else {
                return INVALID;
            };
            *slot = b'\r';
        }
        held = byte == b'\r';
        if !held {
            let Some(slot) = dst.next() else {
                return INVALID;
            };
            *slot = byte;
        }
    }
    if size == 0 && held {
        let Some(slot) = dst.next() else {
            return INVALID;
        };
        *slot = b'\r';
        held = false;
    }
    *pending = u8::from(held);
    (BLOCK + 1).saturating_sub(dst.len())
}
