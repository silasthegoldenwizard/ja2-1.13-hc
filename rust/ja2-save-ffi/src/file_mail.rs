use crate::candidate::Ja2SaveBytes;
use ja2_core::save::file_mail;

/// Returns the combined extent of the three files and the mail table, or zero.
///
/// # Safety
/// A nonempty view must be inside one live allocation and readable,
/// initialized and unchanged for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_file_mail_span_187(input: Ja2SaveBytes) -> usize {
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(file_mail::span_187)
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn current_files_and_empty_mail() {
        let data = [0; 18];
        let ptr = data[1..].as_ptr();
        for (len, expected) in [(0, 0), (15, 0), (16, 16), (17, 16)] {
            let input = Ja2SaveBytes { data: ptr, len };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_file_mail_span_187(input) }, expected);
        }
    }
}
