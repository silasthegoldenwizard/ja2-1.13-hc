use crate::candidate::Ja2SaveBytes;
use ja2_core::save::dialogue;

/// Returns the combined extent of the message ring through the random table, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
unsafe fn extent_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(dialogue::span_187)
        .unwrap_or(0)
}

/// Returns the extent of backup quotes, meanwhile definitions and schedules,
/// or zero. Every nonzero retry flag requests 256 additional nodes.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
unsafe fn backup_extent_187(input: Ja2SaveBytes, retry: u8) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(|bytes| dialogue::backup_span_187(bytes, retry != 0))
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backup_retry_and_minimum() {
        let data = [0; 16777];
        for (len, retry, expected) in [
            (391, 0, 0),
            (392, 0, 392),
            (16775, 1, 0),
            (16776, 255, 16776),
        ] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_backup_span_187(input, retry) }, expected);
        }
    }

    #[test]
    fn empty_dialogue_and_file() {
        let data = [0; 4376];
        let ptr = data[1..].as_ptr();
        for (len, expected) in [(0, 0), (4373, 0), (4374, 4374), (4375, 4374)] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { extent_187(input) }, expected);
            // SAFETY: identical live fixture and extent.
            let answer = unsafe { ja2_save_dialogue_prefix_checked_187(input) };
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
pub unsafe extern "C" fn ja2_save_dialogue_prefix_checked_187(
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
pub unsafe extern "C" fn ja2_save_dialogue_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: same borrowed input contract.
    unsafe { extent_187(input) }
}

#[cfg(test)]
#[test]
fn null_and_excessive_views() {
    for len in [0, 1, usize::MAX] {
        // SAFETY: null and oversized descriptors are rejected before creating a slice.
        let answer = unsafe {
            ja2_save_dialogue_prefix_checked_187(Ja2SaveBytes {
                data: core::ptr::null(),
                len,
            })
        };
        assert_eq!(answer, crate::object_prefix::Ja2SaveObjectPrefix187::new(0));
    }
}

/// Compatibility extent ABI.
/// # Safety
/// Borrowed nonempty byte ranges must be initialized and readable inside one
/// live allocation, aligned for u8 (alignment 1), and unchanged until return.
/// Views may overlap; this call writes no input and retains no borrowed view.
/// Ownership stays with the caller. Empty views may have null data. Nonempty
/// null, lengths above isize::MAX and overflowing address-plus-length are
/// rejected before borrowing and require no readable range; other descriptors
/// require the entire stated range to be valid. Rejection returns zero extent.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_backup_span_187(input: Ja2SaveBytes, retry: u8) -> usize {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    unsafe { backup_extent_187(input, retry) }
}

/// Redundant extent from the existing parser, computed exactly once.
/// # Safety
/// Borrowed nonempty byte ranges must be initialized and readable inside one
/// live allocation, aligned for u8 (alignment 1), and unchanged until return.
/// Views may overlap; this call writes no input and retains no borrowed view.
/// Ownership stays with the caller. Empty views may have null data. Nonempty
/// null, lengths above isize::MAX and overflowing address-plus-length are
/// rejected before borrowing and require no readable range; other descriptors
/// require the entire stated range to be valid. Rejection returns zero extent.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_backup_prefix_checked_187(
    input: Ja2SaveBytes,
    retry: u8,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe { backup_extent_187(input, retry) })
}

#[cfg(test)]
#[test]
fn checked_backup_flags_and_null() {
    let data = [0u8; 16776];
    for flag in [0u8, 1, 2, 255] {
        for len in [0, 391, 392, 16775, 16776] {
            let input = Ja2SaveBytes {
                data: data.as_ptr(),
                len,
            };
            // SAFETY: all views are live, initialized, and within data.
            unsafe {
                let expected = ja2_save_backup_span_187(input, flag);
                assert_eq!(
                    ja2_save_backup_prefix_checked_187(input, flag),
                    crate::object_prefix::Ja2SaveObjectPrefix187::new(expected)
                );
            }
        }
        for len in [0, 1, usize::MAX] {
            // SAFETY: rejected descriptors do not borrow memory.
            let value = unsafe {
                ja2_save_backup_prefix_checked_187(
                    Ja2SaveBytes {
                        data: core::ptr::null(),
                        len,
                    },
                    flag,
                )
            };
            assert_eq!(value, crate::object_prefix::Ja2SaveObjectPrefix187::new(0));
        }
    }
}
