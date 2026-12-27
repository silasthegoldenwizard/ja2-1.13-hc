use crate::candidate::Ja2SaveBytes;
use ja2_core::save::general_span;

/// Returns the combined extent of the general block through militia paths, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
unsafe fn extent_187(input: Ja2SaveBytes) -> usize {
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
            assert_eq!(unsafe { extent_187(input) }, expected);
            // SAFETY: identical live fixture and extent.
            let answer = unsafe { ja2_save_general_prefix_checked_187(input) };
            assert_eq!(
                answer,
                crate::object_prefix::Ja2SaveObjectPrefix187::new(expected)
            );
        }
    }
}

/// Redundant extent from the existing parser; no second parse on the normal path.
///
/// # Safety
/// If a nonempty input is borrowed, its entire byte range must lie within one
/// live allocation, be readable and initialized, and remain unchanged for the
/// entire synchronous call. No borrowed view is retained after the call.
/// A zero-length input is treated as an empty slice without reading `data`,
/// which may be null. Nonempty inputs with null `data`, lengths greater than
/// `isize::MAX`, or overflowing address-plus-length are rejected before any
/// slice is borrowed; those rejected descriptors require no readable range.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_general_prefix_checked_187(
    input: Ja2SaveBytes,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: identical synchronous input contract; the old ABI remains available.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe { extent_187(input) })
}

/// Compatibility ABI.
///
/// # Safety
/// If a nonempty input is borrowed, its entire byte range must lie within one
/// live allocation, be readable and initialized, and remain unchanged for the
/// entire synchronous call. No borrowed view is retained after the call.
/// A zero-length input is treated as an empty slice without reading `data`,
/// which may be null. Nonempty inputs with null `data`, lengths greater than
/// `isize::MAX`, or overflowing address-plus-length are rejected before any
/// slice is borrowed; those rejected descriptors require no readable range.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_general_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: same borrowed input contract.
    unsafe { extent_187(input) }
}

#[cfg(test)]
#[test]
fn null_and_excessive_views() {
    for len in [0, 1, usize::MAX] {
        // SAFETY: null and oversized descriptors are rejected before creating a slice.
        let answer = unsafe {
            ja2_save_general_prefix_checked_187(Ja2SaveBytes {
                data: core::ptr::null(),
                len,
            })
        };
        assert_eq!(answer, crate::object_prefix::Ja2SaveObjectPrefix187::new(0));
    }
}
