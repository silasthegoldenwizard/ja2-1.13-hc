use crate::candidate::Ja2SaveBytes;
use ja2_core::save::explosion_span;

/// Returns the explosion queue and effect extent, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_explosion_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(explosion_span::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unaligned_explosions() {
        let data = [0; 490];
        let ptr = data[1..].as_ptr();
        for (len, expected) in [(0, 0), (487, 0), (488, 488), (489, 488)] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_explosion_span_187(input) }, expected);
        }
    }
}
