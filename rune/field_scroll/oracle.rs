//! Minimal geometry used by the original single_line_scroll and reveal.
#![forbid(unsafe_code)]
use std::collections::HashMap;
use std::io::{self, Write};

#[derive(Clone, Copy)]
struct CaretStyle {
    width: f32,
}
impl CaretStyle {
    const DEFAULT_WIDTH: f32 = 1.5;
}
struct Edit {
    focused: bool,
}
mod el {
    pub enum Flow {
        Ltr,
        Rtl,
    }
    pub struct InputSpec {
        pub edit: super::Edit,
        pub caret_style: Option<super::CaretStyle>,
    }
}
mod runtime {
    pub mod paint {
        pub mod helpers {
            include!("center.rs");
        }
    }
}
enum Affinity {
    Downstream,
}
struct Rect {
    x0: f64,
}
#[derive(Clone, Copy)]
struct TextFlow<'a> {
    rtl: bool,
    position: &'a f32,
    width: f32,
}
impl TextFlow<'_> {
    fn flow(self) -> el::Flow {
        if self.rtl {
            el::Flow::Rtl
        } else {
            el::Flow::Ltr
        }
    }
    fn full_width(self) -> f32 {
        self.width
    }
    fn caret(self, _: usize, _: Affinity, _: f32) -> Rect {
        Rect {
            x0: f64::from(*self.position),
        }
    }
}
fn caret_index(_: &Edit, _: &str) -> usize {
    0
}

// Kern integer tables have one spelling of zero, including RTL rest.
fn units(value: f32) -> f32 {
    if value == 0.0 { 0.0 } else { value * 64.0 }
}

fn shifts(out: &mut impl Write) -> io::Result<()> {
    writeln!(
        out,
        "table shifts {{\n  focus rtl previous full cursor visible stroke centered result"
    )?;
    for rtl in [false, true] {
        for width in [None, Some(1.5_f32), Some(3.0)] {
            let mut state = HashMap::new();
            for visible in [0.0, 1.0, 50.0, 100.0, 110.0] {
                for (focused, x) in [
                    (true, 0.0),
                    (true, 48.0),
                    (true, 48.25),
                    (true, 100.0),
                    (true, 82.5),
                    (true, 8.0),
                    (false, 99.0),
                    (true, 65.0),
                ] {
                    let inp = el::InputSpec {
                        edit: Edit { focused },
                        caret_style: width.map(|width| CaretStyle { width }),
                    };
                    let flow = TextFlow {
                        rtl,
                        position: &x,
                        width: 100.0,
                    };
                    let prev = state.get("a").copied().unwrap_or(0.0);
                    let offset = single_line_scroll(&mut state, "a", &inp, "", flow, 1.0, visible);
                    let stroke = width.unwrap_or(1.5).round();
                    let centered =
                        runtime::paint::helpers::caret_center_offset_px(inp.caret_style, stroke)
                            > 0.0;
                    writeln!(
                        out,
                        "  {} {} {} 6400 {} {} {} {} {}",
                        u8::from(focused),
                        u8::from(rtl),
                        units(prev),
                        x * 64.0,
                        visible * 64.0,
                        stroke * 64.0,
                        u8::from(centered),
                        units(offset)
                    )?;
                }
            }
        }
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut out = io::stdout().lock();
    shifts(&mut out)?;
    writeln!(
        out,
        "}}\ntable reveals {{\n  position extent viewport margin delta"
    )?;
    for at in [-80.0, -8.25, 0.0, 0.5, 8.0, 36.0, 60.0, 100.0] {
        for size in [1.0, 12.25, 48.0, 80.0, 120.0] {
            for margin in [0.0, 8.0, 50.0] {
                let delta = reveal(0.0, at, size, 48.0, margin);
                writeln!(
                    out,
                    "  {} {} 3072 {} {}",
                    at * 64.0,
                    size * 64.0,
                    margin * 64.0,
                    delta * 128.0
                )?;
            }
        }
    }
    writeln!(out, "}}")
}
