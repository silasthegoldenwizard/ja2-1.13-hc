use crate::candidate::Ja2SaveBytes;
use ja2_core::save;

/// Valid source slot (including 255 for ground), 256 if inactive or 65535 on error.
/// The adapter resolves the soldier against the newly loaded roster.
#[no_mangle]
pub extern "C" fn ja2_save_cursor_source(
    active: u8,
    soldier: u16,
    slot: u8,
    item: u16,
    number: u8,
) -> u16 {
    use save::cursor_span::{cursor_source, CursorSource};
    match cursor_source(active, soldier, slot, item, number) {
        Some(CursorSource::Held(slot)) => u16::from(slot),
        Some(CursorSource::Inactive) => 256,
        None => u16::MAX,
    }
}

/// Returns the watched locations, cursor and quotes extent, or zero. One class byte per
/// item: bit 0 for LBE and bit 1 for guns/launchers.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_cursor_span_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> usize {
    // SAFETY: Both views are immutable byte slices for this call only.
    let (Some(data), Some(flags)) = (unsafe { input.borrow() }, unsafe { classes.borrow() }) else {
        return 0;
    };
    save::cursor_span::span_187(data, flags).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cursor_source_abi() {
        let source: extern "C" fn(u8, u16, u8, u16, u8) -> u16 = ja2_save_cursor_source;
        assert_eq!(source(0, 65535, 254, 0, 0), 256);
        assert_eq!(source(1, 1283, 255, 1, 1), 255);
        assert_eq!(source(1, 0, 54, 1, 1), 54);
        assert_eq!(source(1, 0, 55, 1, 1), 65535);
        assert_eq!(source(1, 1284, 54, 1, 1), 65535);
    }

    #[test]
    fn inactive_cursor_with_overlapping_views() {
        let bytes = [0; 23439];
        for (len, count, expected) in [
            (23436, 16001, 0),
            (23437, 16000, 0),
            (23437, 16001, 23437),
            (23438, 16001, 23437),
        ] {
            let input = Ja2SaveBytes {
                data: bytes[1..].as_ptr(),
                len,
            };
            let flags = Ja2SaveBytes {
                data: bytes.as_ptr(),
                len: count,
            };
            // SAFETY: Both ranges borrow bytes, unchanged through the call.
            assert_eq!(unsafe { ja2_save_cursor_span_187(input, flags) }, expected);
        }
    }
}
