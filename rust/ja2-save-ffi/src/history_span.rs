use crate::candidate::Ja2SaveBytes;
use ja2_core::save::history_span;

/// Returns the extent from campaign statistics through PMC, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_history_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(history_span::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unaligned_empty_archives() {
        let mut data = [0; 530];
        for at in [497, 501, 521, 525] {
            data[at..at + 4].copy_from_slice(&0xf123_456fu32.to_le_bytes());
        }
        for (len, expected) in [(0, 0), (527, 0), (528, 528), (529, 528)] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_history_span_187(input) }, expected);
        }
    }
}
