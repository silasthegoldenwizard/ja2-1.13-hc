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

fn target(raw: u16) -> u16 {
    soldier_span::SoldierSlot::from_target_187(raw)
        .map_or(u16::MAX, soldier_span::SoldierSlot::index)
}

/// Exact destination slot for an active Linux 187 soldier, or UINT16_MAX.
#[no_mangle]
pub extern "C" fn ja2_save_soldier_target_187(raw: u16) -> u16 {
    target(raw)
}

#[repr(C)]
pub struct Ja2SaveSoldierTarget187 {
    pub slot: u16,
    pub complement: u16,
    pub copy: u16,
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_target_187_checked(raw: u16) -> Ja2SaveSoldierTarget187 {
    let slot = target(raw);
    Ja2SaveSoldierTarget187 {
        slot,
        complement: !slot,
        copy: slot,
    }
}

/// Protected result of one complete checked table traversal.
#[repr(C)]
#[derive(Clone, Copy, Debug)]
pub struct Ja2SaveSoldierPrefix187 {
    pub length: u64,
    pub complement: u64,
    pub checks: u64,
    pub checks_complement: u64,
}

/// Checked extent and actual early target/body visits, including failures.
///
/// # Safety
/// Both views must be initialized, readable, immutable live allocations for
/// the duration of this call. They may overlap and need only byte alignment.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_checked_prefix_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> Ja2SaveSoldierPrefix187 {
    // SAFETY: Views are borrowed only during this call and never retained.
    let answer = match (unsafe { input.borrow() }, unsafe { classes.borrow() }) {
        (Some(data), Some(classes)) => soldier_span::checked_187(data, classes),
        _ => soldier_span::CheckedTable::default(),
    };
    let length = answer.length as u64;
    let checks = u64::from(answer.targets) | (u64::from(answer.bodies) << 16);
    Ja2SaveSoldierPrefix187 {
        length,
        complement: !length,
        checks,
        checks_complement: !checks,
    }
}

/// Protected extent for legacy structural measurements with boolean LBE.
///
/// # Safety
/// Same immutable view requirements as `ja2_save_soldier_span_187`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_prefix_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: The caller guarantees both immutable views for this call.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe {
        ja2_save_soldier_span_187(input, classes)
    })
}

/// Protected extent for a directly checked body, without a native calculation.
///
/// # Safety
/// Same immutable view requirements as `ja2_save_soldier_body_187`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_body_prefix_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: The caller guarantees both immutable views for this call.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe {
        ja2_save_soldier_body_187(input, classes)
    })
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
    fn protected_table_layout_and_short_views() {
        assert_eq!(std::mem::size_of::<Ja2SaveSoldierPrefix187>(), 32);
        assert_eq!(std::mem::offset_of!(Ja2SaveSoldierPrefix187, length), 0);
        assert_eq!(std::mem::offset_of!(Ja2SaveSoldierPrefix187, checks), 16);
        let classes = [0; 16001];
        for (input, checks) in [(&[1][..], 0), (&[1, 0][..], 0), (&[1, 0, 0][..], 65537)] {
            // SAFETY: Both slices are immutable live allocations for this call.
            let answer =
                unsafe { ja2_save_soldier_checked_prefix_187(view(input), view(&classes)) };
            assert_eq!(answer.length, 0);
            assert_eq!(answer.complement, !answer.length);
            assert_eq!(answer.checks, checks);
            assert_eq!(answer.checks_complement, !checks);
        }
        let absent = Ja2SaveBytes {
            data: std::ptr::null(),
            len: 1,
        };
        // SAFETY: Invalid null view is rejected before dereferencing.
        let answer = unsafe { ja2_save_soldier_checked_prefix_187(absent, view(&classes)) };
        assert_eq!((answer.length, answer.checks), (0, 0));
    }

    #[test]
    fn only_real_slots_round_trip() {
        use std::mem::{align_of, offset_of, size_of};
        assert_eq!(size_of::<Ja2SaveSoldierTarget187>(), 6);
        assert_eq!(align_of::<Ja2SaveSoldierTarget187>(), align_of::<u16>());
        assert_eq!(offset_of!(Ja2SaveSoldierTarget187, slot), 0);
        assert_eq!(offset_of!(Ja2SaveSoldierTarget187, complement), 2);
        assert_eq!(offset_of!(Ja2SaveSoldierTarget187, copy), 4);
        let legacy: extern "C" fn(u16) -> u16 = ja2_save_soldier_target_187;
        let checked: extern "C" fn(u16) -> Ja2SaveSoldierTarget187 =
            ja2_save_soldier_target_187_checked;
        for raw in 0..=u16::MAX {
            let expected = if raw < 1284 { raw } else { u16::MAX };
            let answer = checked(raw);
            assert_eq!(legacy(raw), expected);
            assert_eq!(answer.slot, expected);
            assert_eq!(answer.complement, !expected);
            assert_eq!(answer.copy, expected);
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
