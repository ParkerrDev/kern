//! Probe the unmodified Todo view through Rune's public runtime without a window.
use anyhow::{Result, ensure};
use rune::{Pick, Runtime};
use std::io::{BufWriter, Write};

const DT: f64 = 1.0 / 60.0;

// Only the supplied example uses unchecked serial increments and casts for
// the progress bar. The experiment starts with three rows and makes one edit.
#[expect(
    clippy::arithmetic_side_effects,
    clippy::cast_precision_loss,
    reason = "Include the pinned application's original view verbatim"
)]
mod original {
    use rune::tok::{self, Theme, radius, type_};
    use rune::{
        Curve, Cx, Easing, El, Env, Runtime, ScrollSpec, Spring, Transition, col, el, row, text,
    };
    include!(env!("TODO_VIEW"));

    pub(super) fn start(scale: u16, timed: bool) -> Runtime<impl Sized> {
        let state = State {
            timed,
            ..State::default()
        };
        Runtime::new(state, view, (360.0, 240.0), Env::new(true, scale.into()))
    }
}

fn column<S>(rt: &Runtime<S>, out: &mut impl Write, x: u16) -> Result<()> {
    let mut previous = String::new();
    for y in 0..240_u16 {
        let pick = rt.element_at_with(
            f32::from(x) + 0.5,
            f32::from(y) + 0.5,
            Pick::new().interactive(true),
        );
        let key = pick.as_ref().map_or("", |p| p.path());
        if key != previous {
            write!(out, " {y}={key}")?;
            key.clone_into(&mut previous);
        }
    }
    Ok(writeln!(out)?)
}

fn main() -> Result<()> {
    let args: Vec<u16> = std::env::args()
        .skip(1)
        .take(365)
        .map(|v| v.parse())
        .collect::<Result<_, _>>()?;
    let [scale, timed, left, top, columns @ ..] = args.as_slice() else {
        anyhow::bail!("expected scale, timing, tap and sample columns")
    };
    ensure!(matches!(scale, 1 | 2) && *timed <= 1 && *left < 360 && *top < 240);
    ensure!(!columns.is_empty() && columns.len() <= 360 && columns.iter().all(|x| *x < 360));
    let mut rt = original::start(*scale, *timed != 0);
    let (x, y) = (f32::from(*left) + 0.5, f32::from(*top) + 0.5);
    rt.frame(0.0);
    for _ in 0..6 {
        rt.frame(DT);
    }
    rt.pointer_move(x, y);
    rt.pointer_down(x, y);
    for _ in 0..9 {
        rt.frame(DT);
    }
    rt.pointer_up(x, y);
    let mut out = BufWriter::new(std::io::stdout().lock());
    for _ in 0..41 {
        rt.frame(DT);
        for &x in columns {
            column(&rt, &mut out, x)?;
        }
    }
    Ok(out.flush()?)
}
