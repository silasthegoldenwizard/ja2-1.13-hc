use crate::candidate::Ja2SaveBytes;
use ja2_core::save::dialogue;

/// Returns the combined extent of the message ring through the random table, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dialogue_span_187(input: Ja2SaveBytes) -> usize {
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
#[no_mangle]
pub unsafe extern "C" fn ja2_save_backup_span_187(input: Ja2SaveBytes, retry: u8) -> usize {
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
            assert_eq!(unsafe { ja2_save_dialogue_span_187(input) }, expected);
        }
    }
}
