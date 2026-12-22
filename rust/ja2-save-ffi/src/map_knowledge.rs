use crate::candidate::Ja2SaveBytes;
use ja2_core::save::map_knowledge;

/// Bytes from the map files through the opponent fields, or zero. `input`
/// begins at the strategic map; `maps` is the offset after the group mask.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_knowledge_span_187(
    input: Ja2SaveBytes,
    maps: usize,
) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(|bytes| map_knowledge::span_187(bytes, maps))
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_sector_files() {
        let data = vec![0; 1 + 61_717 + 4_993_117 + 1];
        let ptr = data[1..].as_ptr();
        for (len, maps, expected) in [
            (0, 0, 0),
            (61_717, usize::MAX, 0),
            (5_054_833, 61_717, 0),
            (5_054_834, 61_717, 4_993_117),
            (5_054_835, 61_717, 4_993_117),
        ] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(
                unsafe { ja2_save_map_knowledge_span_187(input, maps) },
                expected
            );
        }
    }
}
