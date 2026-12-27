use crate::candidate::Ja2SaveBytes;
use ja2_core::save;

/// Returns the postal extent or zero. The table view contains the destination
/// bitmap followed by one little-endian u32 row count per delivery method.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
unsafe fn postal_extent_187(input: Ja2SaveBytes, tables: Ja2SaveBytes) -> usize {
    // SAFETY: Both views are immutable byte slices for this call only.
    let (Some(data), Some(rows)) = (unsafe { input.borrow() }, unsafe { tables.borrow() }) else {
        return 0;
    };
    save::postal_span::span_187(data, rows).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn complete_and_short_views() {
        let data = [0; 9217];
        let view = |len| Ja2SaveBytes {
            data: data.as_ptr(),
            len,
        };
        for (n, m, expected) in [(12, 9216, 12), (11, 9216, 0), (12, 9215, 0), (13, 9217, 0)] {
            // SAFETY: Both byte views lie inside data, which remains live and unchanged.
            assert_eq!(
                unsafe { ja2_save_postal_span_187(view(n), view(m)) },
                expected
            );
        }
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
pub unsafe extern "C" fn ja2_save_postal_span_187(
    input: Ja2SaveBytes,
    tables: Ja2SaveBytes,
) -> usize {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    unsafe { postal_extent_187(input, tables) }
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
pub unsafe extern "C" fn ja2_save_postal_prefix_checked_187(
    input: Ja2SaveBytes,
    tables: Ja2SaveBytes,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe { postal_extent_187(input, tables) })
}

#[cfg(test)]
#[test]
fn checked_postal_views_and_null() {
    let data = [0u8; 9217];
    for n in [0, 11, 12, 13] {
        for m in [0, 9215, 9216, 9217] {
            let input = Ja2SaveBytes {
                data: data.as_ptr(),
                len: n,
            };
            let tables = Ja2SaveBytes {
                data: data.as_ptr(),
                len: m,
            };
            // SAFETY: overlapping read-only views remain live throughout both calls.
            unsafe {
                let expected = ja2_save_postal_span_187(input, tables);
                assert_eq!(
                    ja2_save_postal_prefix_checked_187(input, tables),
                    crate::object_prefix::Ja2SaveObjectPrefix187::new(expected)
                );
            }
        }
    }
    for len in [0, 1, usize::MAX] {
        let invalid = Ja2SaveBytes {
            data: core::ptr::null(),
            len,
        };
        let valid = Ja2SaveBytes {
            data: data.as_ptr(),
            len: 9216,
        };
        // SAFETY: invalid descriptors are rejected, valid view is inside data.
        unsafe {
            assert_eq!(
                ja2_save_postal_prefix_checked_187(invalid, valid),
                crate::object_prefix::Ja2SaveObjectPrefix187::new(0)
            );
            assert_eq!(
                ja2_save_postal_prefix_checked_187(valid, invalid),
                crate::object_prefix::Ja2SaveObjectPrefix187::new(0)
            );
        }
    }
}
