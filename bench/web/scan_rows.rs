// Compile alongside bytecount in bench/rust/src/lib.rs.
pub fn rows(
    input: &[u8; 327_600],
    output: &mut [u32; 1_048_576],
    count: usize,
    mask: usize,
    width: usize,
    salt: usize,
) {
    for (i, result) in output.iter_mut().take(count).enumerate() {
        let Some(size) = width.checked_add((i >> 4) & mask) else {
            return;
        };
        let Some(data) = input.get((i & 15)..).and_then(|tail| tail.get(..size)) else {
            return;
        };
        let [key, ..] = (i >> 11).wrapping_add(salt).to_le_bytes();
        let Ok(hits) = u32::try_from(bytecount(data, key)) else {
            return;
        };
        *result = hits;
    }
}
