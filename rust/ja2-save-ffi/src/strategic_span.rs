use crate::candidate::Ja2SaveBytes;
use ja2_core::save::strategic_span;

/// Returns the extent from the strategic map through the group mask, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(strategic_span::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_strategic_tables() {
        let data = [0; 61_719];
        let ptr = data[1..].as_ptr();
        for (len, expected) in [(0, 0), (61_716, 0), (61_717, 61_717), (61_718, 61_717)] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_strategic_span_187(input) }, expected);
        }
    }
}
