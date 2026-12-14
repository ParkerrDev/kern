//! A single-threaded ring of unsigned 16-bit samples per WebAssembly instance.
use std::cell::Cell;

struct Window {
    samples: [Cell<i64>; 64],
    cursor: Cell<usize>,
    total: Cell<i64>,
}

thread_local! {
    static WINDOW: Window = const { Window {
        samples: [const { Cell::new(0) }; 64],
        cursor: Cell::new(0),
        total: Cell::new(0),
    }};
}

impl Window {
    fn insert(&self, x: i64) -> Option<i64> {
        let index = self.cursor.get();
        let slot = self.samples.get(index)?;
        let next = index.checked_add(1)? % 64;
        let sum = self.total.get().checked_sub(slot.get())?.checked_add(x)?;
        slot.set(x);
        self.total.set(sum);
        self.cursor.set(next);
        Some(sum)
    }

    fn read(&self, age: usize) -> Option<i64> {
        let index = self.cursor.get().checked_add(63)?.checked_sub(age)? % 64;
        self.samples.get(index).map(Cell::get)
    }
}

#[must_use]
pub extern "C" fn push(x: i64) -> i64 {
    if !(0..=65535).contains(&x) {
        return -1;
    }
    match WINDOW.try_with(|w| w.insert(x)) {
        Ok(Some(sum)) => sum,
        _ => -1,
    }
}

#[must_use]
pub extern "C" fn recent(age: i64) -> i64 {
    if !(0..64).contains(&age) {
        return -1;
    }
    match WINDOW.try_with(|w| w.read(usize::try_from(age).ok()?)) {
        Ok(Some(value)) => value,
        _ => -1,
    }
}

#[must_use]
pub extern "C" fn reset() -> i64 {
    match WINDOW.try_with(|w| {
        for slot in &w.samples {
            slot.set(0);
        }
        w.total.set(0);
        w.cursor.set(0);
    }) {
        Ok(()) => 0,
        Err(_) => -1,
    }
}

// Cargo can discover and check this example without adding a mandatory
// source path to the manifest used by the separate CPU benchmarks.
#[cfg(not(target_arch = "wasm32"))]
fn main() -> anyhow::Result<()> {
    anyhow::ensure!(reset() == 0 && recent(0) == 0);
    for i in 1..=64 {
        anyhow::ensure!(push(i) > 0);
    }
    anyhow::ensure!(push(-1) == -1 && recent(63) == 1);
    anyhow::ensure!(push(65) == 2144 && recent(63) == 2);
    Ok(())
}
