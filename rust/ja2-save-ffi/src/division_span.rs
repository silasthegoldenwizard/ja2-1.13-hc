use crate::candidate::Ja2SaveBytes;
use ja2_core::save::division_span;

/// Returns the extent of the Arulco Special Division data, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_division_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(division_span::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unaligned_empty_list() {
        let data = [0; 58];
        for (len, expected) in [(0, 0), (55, 0), (56, 56), (57, 56)] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_division_span_187(input) }, expected);
        }
    }
}
