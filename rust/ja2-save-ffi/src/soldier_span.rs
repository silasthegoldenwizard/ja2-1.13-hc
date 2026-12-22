use crate::candidate::Ja2SaveBytes;
use ja2_core::save::soldier_span;

/// Returns the exact table extent, or zero when it cannot be read.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_span_187(
    input: Ja2SaveBytes,
    lbe_classes: Ja2SaveBytes,
) -> usize {
    // SAFETY: Both views are immutable borrows for this call only. The reader
    // uses byte alignment, retains no pointers and never calls into the engine.
    let (Some(data), Some(classes)) = (unsafe { input.borrow() }, unsafe { lbe_classes.borrow() })
    else {
        return 0;
    };
    soldier_span::span_187(data, classes).unwrap_or(0)
}

/// Returns the exact active soldier body extent, or zero when it cannot be read.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_body_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> usize {
    // SAFETY: Both views are immutable borrows for this call only. The reader
    // uses byte alignment, retains no pointers and never calls into the engine.
    let (Some(data), Some(classes)) = (unsafe { input.borrow() }, unsafe { classes.borrow() })
    else {
        return 0;
    };
    soldier_span::body_187(data, classes).unwrap_or(0)
}

/// Exact destination slot for an active Linux 187 soldier, or UINT16_MAX.
#[no_mangle]
pub extern "C" fn ja2_save_soldier_target_187(raw: u16) -> u16 {
    soldier_span::SoldierSlot::from_target_187(raw)
        .map_or(u16::MAX, soldier_span::SoldierSlot::index)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn view(bytes: &[u8]) -> Ja2SaveBytes {
        Ja2SaveBytes {
            data: bytes.as_ptr(),
            len: bytes.len(),
        }
    }

    #[test]
    fn only_real_slots_round_trip() {
        for slot in [0, 255, 256, 1283] {
            assert_eq!(ja2_save_soldier_target_187(slot), slot);
        }
        for slot in [1284, 32768, u16::MAX] {
            assert_eq!(ja2_save_soldier_target_187(slot), u16::MAX);
        }
    }

    #[test]
    fn active_body_borrows_overlapping_unaligned_views() {
        let mut bytes = [0; 16_002];
        bytes[1 + 1528] = 7;
        let both = view(&bytes[1..]);
        // SAFETY: All views borrow this array immutably, only for the call.
        unsafe {
            assert_eq!(ja2_save_soldier_body_187(both, both), 5023);
            assert_eq!(ja2_save_soldier_body_187(view(&[]), both), 0);
            assert_eq!(ja2_save_soldier_body_187(both, view(&[])), 0);
        }
    }

    #[test]
    fn current_soldier_table_views() {
        let data = [0; 16_002];
        let valid = view(&data[1..]);
        let absent = Ja2SaveBytes {
            data: std::ptr::null(),
            len: 0,
        };
        // SAFETY: Live, immutable ranges, including overlap and an empty view.
        unsafe {
            assert_eq!(ja2_save_soldier_span_187(valid, valid), 1284);
            assert_eq!(ja2_save_soldier_span_187(view(&data[..1283]), valid), 0);
            assert_eq!(ja2_save_soldier_span_187(valid, view(&data)), 0);
            assert_eq!(ja2_save_soldier_span_187(absent, valid), 0);
            assert_eq!(ja2_save_soldier_span_187(valid, absent), 0);
            assert_eq!(ja2_save_soldier_span_187(view(&data[..1284]), valid), 1284);
        }
    }
}
