use crate::candidate::Ja2SaveBytes;
use ja2_core::save::strategic_ai_span;

/// First out-of-range sector reference (0..=255), 256 if valid, 65535 for bad arguments.
/// `repair_n7` is zero before teardown; the actual reader supplies the new world's flag.
///
/// # Safety
/// The 256 sector IDs must remain initialized, readable, and unchanged during this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_garrison_links(
    links: Ja2SaveBytes,
    count: u16,
    revision: u8,
    repair_n7: u8,
) -> u16 {
    if repair_n7 > 1 || links.len != 256 {
        return u16::MAX;
    }
    // SAFETY: the caller holds the immutable ID array for the duration of this call.
    unsafe { links.borrow() }
        .and_then(|ids| strategic_ai_span::garrison_links(ids, count, revision, repair_n7 != 0))
        .unwrap_or(u16::MAX)
}

/// Effective garrison rows (1..=256), or zero for an invalid table header.
#[no_mangle]
pub extern "C" fn ja2_save_garrison_count(
    saved: i32,
    initial: i32,
    patrols: i32,
    definitions: u8,
) -> u16 {
    strategic_ai_span::garrison_count(saved, initial, patrols, definitions).unwrap_or(0)
}

/// Returns the extent from creature directives through strategic AI, or zero.
/// `initial` and `definitions` are the configured garrison and army counts.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_ai_span_187(
    input: Ja2SaveBytes,
    initial: i32,
    definitions: u8,
) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(|bytes| strategic_ai_span::span_187(bytes, initial, definitions))
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn garrison_count_abi() {
        let count: extern "C" fn(i32, i32, i32, u8) -> u16 = ja2_save_garrison_count;
        assert_eq!(count(-1, 256, 50, 60), 0);
        assert_eq!(count(1, 256, 50, 60), 256);
        assert_eq!(count(1, 57, -1, 60), 0);
        assert_eq!(count(1, 57, 50, 61), 0);
        assert_eq!(count(1, 57, 50, 27), 57);
    }

    #[test]
    fn link_contract() {
        let mut bytes = [0; 258];
        bytes[215] = 255;
        let data = bytes[1..].as_ptr();
        for (len, repair, expected) in [
            (255, 1, 65535),
            (256, 0, 256),
            (256, 1, 214),
            (256, 2, 65535),
            (257, 1, 65535),
        ] {
            // SAFETY: only exact lengths are borrowed and that range lives through the call.
            assert_eq!(
                unsafe { ja2_save_garrison_links(Ja2SaveBytes { data, len }, 255, 26, repair) },
                expected
            );
        }
        // SAFETY: a null pointer is rejected without constructing a slice.
        assert_eq!(
            unsafe {
                ja2_save_garrison_links(
                    Ja2SaveBytes {
                        data: std::ptr::null(),
                        len: 256,
                    },
                    1,
                    27,
                    0,
                )
            },
            65535
        );
    }

    #[test]
    fn unaligned_strategic_ai() {
        let data = [0; 22_128];
        let ptr = data[1..].as_ptr();
        for (len, expected) in [(0, 0), (22125, 0), (22126, 22126), (22127, 22126)] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(
                unsafe { ja2_save_strategic_ai_span_187(input, 57, 27) },
                expected
            );
        }
    }
}
