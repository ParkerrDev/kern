use anyhow::{Context, Result, ensure};
use std::io::{self, Read, Write};

fn sieve(seed: usize) -> Result<usize> {
    let n = 1_000_000_usize.checked_add(seed).context("size")?;
    let mut data = Vec::<u8>::new();
    let size = n.checked_add(1).context("array length")?;
    data.try_reserve_exact(size)?;
    data.resize(size, 0);
    let mut sum = 0_usize;
    for i in 2..=n {
        if data.get(i) != Some(&0) {
            continue;
        }
        sum = sum.checked_add(1).context("prime count")?;
        for j in (i.checked_mul(i).context("square")?..=n).step_by(i) {
            *data.get_mut(j).context("multiple")? = 1;
        }
    }
    Ok(sum)
}

fn solve(mode: usize, seed: usize, input: &mut impl Read) -> Result<usize> {
    ensure!((1..=9).contains(&seed), "invalid seed");
    let mut sum = 0_usize;
    match mode {
        0 => return Ok(seed),
        1 => {
            sum = seed;
            for _ in 0..3_000_000 {
                sum = sum.checked_mul(48_271).context("product")? % 2_147_483_647;
            }
        }
        2 => {
            for i in 1_usize..=150_000 {
                let (mut a, mut b) = (i.checked_add(seed).context("offset")?, 360_360);
                for _ in 0..64 {
                    if b == 0 {
                        break;
                    }
                    (a, b) = (b, a.checked_rem(b).context("divisor")?);
                }
                ensure!(b == 0, "iteration limit");
                sum = sum.checked_add(a).context("gcd sum")?;
            }
        }
        3 => return sieve(seed),
        4 => {
            let mut data = Vec::new();
            data.try_reserve_exact(1_048_576)?;
            data.resize(1_048_576, 0_u8);
            input.read_exact(&mut data)?;
            let mut prev = seed;
            for v in data {
                let value = usize::from(v);
                sum = sum.checked_add(value.abs_diff(prev)).context("variation")?;
                prev = value;
            }
        }
        _ => anyhow::bail!("invalid task"),
    }
    Ok(sum)
}

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    let mode = args.next().context("task")?.parse()?;
    let seed = args.next().context("seed")?.parse()?;
    let answer = solve(mode, seed, &mut io::stdin().lock())?;
    writeln!(io::stdout().lock(), "{answer}")?;
    Ok(())
}
