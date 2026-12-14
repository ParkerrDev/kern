//! Exercise both font styles on independent alphanumeric samples. Each
//! character occupies four cells, one per horizontal subpixel phase.
use anyhow::{Result, ensure};
use rune::{AppSpec, Color, El, el, text, tok::type_};

fn samples() -> El {
    let mut grid = el().w_full().h_full().fill(Color::BLACK);
    let step = if std::env::var("TODO_SCALE").as_deref() == Ok("2") {
        0.125
    } else {
        0.25
    };
    let letters = ('A'..='Z').chain('a'..='z').chain('0'..='9');
    let cells = [type_::BODY, type_::LABEL].into_iter().flat_map(|style| {
        letters
            .clone()
            .flat_map(move |c| (0_u8..4).map(move |phase| (style, c, phase)))
    });
    for (index, (style, c, phase)) in (0_u16..496).zip(cells) {
        let x = 4.0 + 24.0 * f32::from(index % 16) + f32::from(phase) * step;
        let y = 4.0 + 24.0 * f32::from(index / 16);
        grid = grid.child(
            text(c.to_string())
                .font(style)
                .color(Color::WHITE)
                .absolute(x, y),
        );
    }
    grid
}

fn main() -> Result<()> {
    ensure!(
        std::env::args().take(24).any(|v| v == "--snap"),
        "expected offscreen snapshot"
    );
    rune::run(AppSpec::new(
        "Coverage",
        (384.0, 744.0),
        || (),
        |(), _| samples(),
    ));
    Ok(())
}
