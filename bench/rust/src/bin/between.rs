use anyhow::{Context, Result, ensure};
use std::io::{self, Write};

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let mut read = || -> Result<u32> { Ok(args.next().context("missing argument")?.parse()?) };
    let (a, b, c) = (read()?, read()?, read()?);
    ensure!(args.next().is_none(), "expected three arguments");
    let result = u8::from((a..=c).contains(&b));
    writeln!(io::stdout(), "{result}")?;
    Ok(())
}
