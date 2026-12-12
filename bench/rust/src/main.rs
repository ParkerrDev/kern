use anyhow::{Context, Result, ensure};
use std::io::{self, Write};

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let x: i64 = args.next().context("expected i64")?.parse()?;
    ensure!(args.next().is_none(), "expected one argument");
    writeln!(io::stdout(), "{}", x.clamp(0, 100))?;
    Ok(())
}
