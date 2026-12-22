use crate::candidate::Ja2SaveBytes;
use ja2_core::save::militia_span;

/// Returns the extent of the individual militia data, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_militia_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(militia_span::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unaligned_empty_list() {
        let data = [0; 6];
        for (len, expected) in [(0, 0), (3, 0), (4, 4), (5, 4)] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_militia_span_187(input) }, expected);
        }
    }
}
