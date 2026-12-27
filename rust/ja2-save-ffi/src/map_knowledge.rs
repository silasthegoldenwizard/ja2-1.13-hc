use crate::candidate::Ja2SaveBytes;
use ja2_core::save::map_knowledge;

/// Bytes from the map files through the opponent fields, or zero. `input`
/// begins at the strategic map; `maps` is the offset after the group mask.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
unsafe fn map_knowledge_extent_187(input: Ja2SaveBytes, maps: usize) -> usize {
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
pub unsafe extern "C" fn ja2_save_map_knowledge_span_187(
    input: Ja2SaveBytes,
    maps: usize,
) -> usize {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    unsafe { map_knowledge_extent_187(input, maps) }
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
pub unsafe extern "C" fn ja2_save_map_knowledge_prefix_checked_187(
    input: Ja2SaveBytes,
    maps: usize,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe {
        map_knowledge_extent_187(input, maps)
    })
}

#[cfg(test)]
#[test]
fn checked_isolated_offset_and_rejected_descriptors() {
    let data = vec![0u8; 56_841 + 4_993_117];
    let input = Ja2SaveBytes {
        data: data.as_ptr(),
        len: data.len(),
    };
    for maps in [56_841, data.len() + 1, usize::MAX] {
        let expected = if maps == 56_841 { 4_993_117 } else { 0 };
        // SAFETY: the live initialized allocation covers the full input range.
        unsafe {
            assert_eq!(ja2_save_map_knowledge_span_187(input, maps), expected);
            assert_eq!(
                ja2_save_map_knowledge_prefix_checked_187(input, maps),
                crate::object_prefix::Ja2SaveObjectPrefix187::new(expected)
            );
        }
    }
    for len in [0, 1, usize::MAX] {
        let input = Ja2SaveBytes {
            data: core::ptr::null(),
            len,
        };
        // SAFETY: invalid descriptors are rejected before borrowing.
        unsafe {
            assert_eq!(
                ja2_save_map_knowledge_prefix_checked_187(input, 0),
                crate::object_prefix::Ja2SaveObjectPrefix187::new(0)
            );
        }
    }
}
