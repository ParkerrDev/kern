//! Freezes rune-edit's single-caret field behavior for the Kern port.
//! Prints whitespace-separated integer records, one per line, tagged by a word.

use rune_edit::{
    Key, KeyEvent, KeyPlatform, Mods, TextEdit, next_char, next_word_in_on, prev_backspace, prev_char, prev_word_in,
};

const TEXTS: &[&str] = &["ab cd\nef  gh", "x_1 (y) z", "a🙂b\r\nc", "  one  two", "é👍🏽 a\n\n b-c"];
const PLATFORMS: &[(KeyPlatform, i64)] = &[(KeyPlatform::Linux, 0), (KeyPlatform::Mac, 1), (KeyPlatform::Windows, 2)];

fn mods(bits: i64) -> Mods {
    Mods { shift: bits & 1 != 0, cmd: bits & 2 != 0, alt: bits & 4 != 0, ctrl: bits & 8 != 0, logo: bits & 16 != 0 }
}

/// Key codes shared with rune/field/key.kn. Letters carry their ASCII code.
fn keys() -> Vec<(i64, i64, Key)> {
    let mut out = vec![
        (0, 0, Key::Left), (1, 0, Key::Right), (2, 0, Key::Up), (3, 0, Key::Down),
        (4, 0, Key::Home), (5, 0, Key::End), (6, 0, Key::Backspace), (7, 0, Key::Delete),
        (8, 0, Key::Escape), (9, 0, Key::PageUp), (10, 0, Key::PageDown),
    ];
    for c in "abcdefhknpvxyz".chars() {
        out.push((11, c as i64, Key::Command(c)));
        out.push((12, c as i64, Key::Text(c.to_string())));
    }
    out
}

fn boundaries(s: &str) -> Vec<usize> {
    (0..=s.len()).filter(|&i| s.is_char_boundary(i)).collect()
}

/// Upstream's private word runs, rebuilt from the public segmenter exactly as
/// `caret_motion::push_segmented_chunk` classifies them (lines under 64 bytes).
fn runs(line: &str) -> Vec<(usize, usize, i64)> {
    let mut out: Vec<(usize, usize, i64)> = Vec::new();
    let mut start = 0;
    for end in rune_text::segmenter::word_ends(line) {
        let seg = &line[start..end];
        let run = if seg.chars().all(char::is_whitespace) {
            2
        } else if seg.chars().any(|c| c.is_alphanumeric() || c == '_') {
            0
        } else {
            1
        };
        match out.last_mut() {
            Some(last) if last.2 == run && run != 0 => last.1 = end,
            _ if start < end => out.push((start, end, run)),
            _ => {}
        }
        start = end;
    }
    out
}

fn main() {
    // Extended_Pictographic as maximal ranges.
    let mut open: Option<u32> = None;
    for cp in 0..=0x11_0000u32 {
        let on = char::from_u32(cp).is_some_and(rune_text::is_pictographic);
        match (on, open) {
            (true, None) => open = Some(cp),
            (false, Some(a)) => {
                println!("pict {a} {}", cp - 1);
                open = None;
            }
            _ => {}
        }
    }
    for (t, s) in TEXTS.iter().enumerate() {
        let b = boundaries(s);
        println!("text {t} {}", s.bytes().map(|x| x.to_string()).collect::<Vec<_>>().join(" "));
        for &i in &b {
            println!("grapheme {t} {i} {} {}", prev_char(s, i), next_char(s, i));
            println!("backspace {t} {i} {}", if i > 0 { prev_backspace(s, i) as i64 } else { -1 });
        }
        // Runs of each hard line, in document offsets. Class 3 marks a line break.
        let mut line_start = 0;
        for line in s.split('\n') {
            for (a, z, c) in runs(line) {
                println!("run {t} {} {} {c}", line_start + a, line_start + z);
            }
            line_start += line.len() + 1;
        }
        let pill_sets: Vec<Vec<(usize, usize)>> = vec![vec![], vec![(b[1], b[b.len() / 2])]];
        for (p, pills) in pill_sets.iter().enumerate() {
            for (_, flag) in pills.iter().enumerate().map(|(k, r)| (k, r)) {
                println!("pill {t} {p} {} {}", flag.0, flag.1);
            }
            for &i in &b {
                print!("word {t} {p} {i} {}", prev_word_in(s, i, pills));
                for (platform, _) in PLATFORMS {
                    print!(" {}", next_word_in_on(s, i, pills, *platform));
                }
                println!();
            }
        }
        // Whole-field keys from a few selections.
        let picks = [(0, 0), (b[2], b[2]), (b[b.len() - 1], b[b.len() - 1]), (b[1], b[b.len() - 2]), (b[b.len() - 2], b[1])];
        for (platform, pcode) in PLATFORMS {
            for &(anchor, focus) in &picks {
                for (code, ch, key) in keys() {
                    for bits in 0..32 {
                        let mut e = TextEdit::new(*s);
                        e.set_selection(anchor, focus);
                        let ev = KeyEvent { key: key.clone(), mods: mods(bits) };
                        let out = e.key_in_on(&ev, None, *platform);
                        let after = e.text.as_str();
                        let prefix = s.bytes().zip(after.bytes()).take_while(|(x, y)| x == y).count();
                        let tail = s.len().min(after.len()) - prefix;
                        let suffix = s.bytes().rev().zip(after.bytes().rev()).take(tail).take_while(|(x, y)| x == y).count();
                        let removed = s.len() - prefix - suffix;
                        let inserted = after.len() - prefix - suffix;
                        let copy = out.copy.as_ref().map_or(-1, |c| c.len() as i64);
                        println!(
                            "key {t} {pcode} {anchor} {focus} {code} {ch} {bits} {} {} {prefix} {removed} {inserted} {copy} {} {}",
                            e.anchor, e.focus, i64::from(out.blur), i64::from(out.submit)
                        );
                    }
                }
            }
        }
    }
}
