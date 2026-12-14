//! Offline lexicon export from ICU4X 2.4. No language model or network access.
#![forbid(unsafe_code)]
use icu_provider::prelude::*;
use icu_segmenter::provider::{
    Baked, DictionaryBreakData, SegmenterDictionaryAutoV2, SegmenterDictionaryExtendedV2,
};
use std::io::{self, Write};

fn invalid() -> io::Error {
    io::ErrorKind::InvalidData.into()
}

fn export(dict: &DictionaryBreakData<'_>, out: &mut impl Write) -> io::Result<()> {
    match dict {
        DictionaryBreakData::Char16Trie(trie) => {
            let bytes = trie.data.as_bytes();
            let len = u32::try_from(bytes.len()).map_err(|_| invalid())?;
            out.write_all(&len.to_le_bytes())?;
            out.write_all(bytes)?;
        }
        DictionaryBreakData::ZeroTrie { alphabet, trie } => {
            let mut symbols = [None; 128];
            for (i, ch) in alphabet.iter_chars().take(129).enumerate() {
                *symbols.get_mut(i).ok_or_else(invalid)? = Some(ch);
            }
            for (key, _) in trie.iter().take(600001) {
                let mut utf8 = [0; 4];
                if key.len() > 256 {
                    return Err(invalid());
                }
                for byte in key.bytes().take(256) {
                    let ch = symbols
                        .get(usize::from(byte))
                        .copied()
                        .flatten()
                        .ok_or_else(invalid)?;
                    out.write_all(ch.encode_utf8(&mut utf8).as_bytes())?;
                }
                out.write_all(&[0])?;
            }
        }
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut out = io::BufWriter::new(io::stdout().lock());
    for name in ["cjdict", "thaidict", "laodict", "burmesedict", "khmerdict"] {
        let attrs = DataMarkerAttributes::try_from_str(name).map_err(|_| invalid())?;
        let mut request = DataRequest::default();
        request.id = DataIdentifierBorrowed::for_marker_attributes(attrs);
        request.metadata.attributes_prefix_match = true;
        if name == "cjdict" {
            let data = DataProvider::<SegmenterDictionaryAutoV2>::load(&Baked, request)
                .map_err(|_| invalid())?;
            export(data.payload.get(), &mut out)?;
        } else {
            let data = DataProvider::<SegmenterDictionaryExtendedV2>::load(&Baked, request)
                .map_err(|_| invalid())?;
            export(data.payload.get(), &mut out)?;
        }
    }
    out.flush()
}
