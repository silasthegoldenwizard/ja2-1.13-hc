use crate::candidate::Ja2SaveBytes;
use ja2_core::save::general_span;

/// Returns the combined extent of the general block through militia paths, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_general_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(general_span::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn minimal_general_block() {
        let mut data = [0; 4184];
        data[4002] = 30;
        let ptr = data[1..].as_ptr();
        for (len, expected) in [(0, 0), (4181, 0), (4182, 4182), (4183, 4182)] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_general_span_187(input) }, expected);
        }
    }
}
