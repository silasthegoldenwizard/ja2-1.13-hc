use crate::candidate::Ja2SaveBytes;
use ja2_core::save;

/// 0 reject, 1 empty slot, 2 read count, 3 read items, 4 store owner.
#[no_mangle]
pub extern "C" fn ja2_save_leave_action(field: u8, value: u32) -> u8 {
    use save::delivery_span::{leave_action, LeaveAction::*, LeaveField::*};
    let field = match field {
        1 => Presence,
        2 => Count,
        3 => Owner,
        _ => return 0,
    };
    match leave_action(field, value) {
        None => 0,
        Some(Skip) => 1,
        Some(ReadCount) => 2,
        Some(ReadItems) => 3,
        Some(StoreOwner) => 4,
    }
}

fn order_bytes(count: i32) -> usize {
    save::delivery_span::order_bytes(count).unwrap_or(usize::MAX)
}

fn renewal_count(slots: u16, capacity: usize, active: u8) -> u16 {
    save::delivery_span::renewal_count(slots, capacity, active)
        .map(u16::from)
        .unwrap_or(u16::MAX)
}

/// Size of the Bobby Ray order body; SIZE_MAX on error, zero for an empty list.
#[no_mangle]
pub extern "C" fn ja2_save_order_bytes(count: i32) -> usize {
    order_bytes(count)
}

/// Active renewal count or UINT16_MAX if either table bound is exceeded.
#[no_mangle]
pub extern "C" fn ja2_save_renewal_count(slots: u16, capacity: usize, active: u8) -> u16 {
    renewal_count(slots, capacity, active)
}

#[repr(C)]
pub struct Ja2SaveOrderBytes {
    pub value: usize,
    pub complement: usize,
}

#[repr(C)]
pub struct Ja2SaveRenewalCount {
    pub value: u16,
    pub complement: u16,
}

#[no_mangle]
pub extern "C" fn ja2_save_order_bytes_checked(count: i32) -> Ja2SaveOrderBytes {
    let value = order_bytes(count);
    Ja2SaveOrderBytes {
        value,
        complement: !value,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_renewal_count_checked(
    slots: u16,
    capacity: usize,
    active: u8,
) -> Ja2SaveRenewalCount {
    let value = renewal_count(slots, capacity, active);
    Ja2SaveRenewalCount {
        value,
        complement: !value,
    }
}

/// Returns the vehicle groups, contracts, leave lists and mail orders extent, or zero. One class byte per
/// item: bit 0 for LBE and bit 1 for guns/launchers. The configured contract
/// slot count must fit the current renewal table length (capacity).
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
unsafe fn delivery_extent_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    slots: u16,
    capacity: usize,
) -> usize {
    // SAFETY: Both views are immutable byte slices for this call only.
    let (Some(data), Some(flags)) = (unsafe { input.borrow() }, unsafe { classes.borrow() }) else {
        return 0;
    };
    save::delivery_span::span_187(data, flags, slots, capacity).unwrap_or(0)
}

/// Returns the existing parser's extent and its bitwise complement.
///
/// # Safety
/// Both immutable views must meet the existing span adapter's requirements:
/// initialized readable bytes in live allocations until return; overlap is allowed.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_delivery_prefix_checked_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    slots: u16,
    capacity: usize,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: The caller provides the same views required by the span adapter.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe {
        delivery_extent_187(input, classes, slots, capacity)
    })
}

/// Legacy extent entry used for bounded rechecking of a damaged checked answer.
///
/// # Safety
/// The immutable views must remain initialized, readable, and live until return.
/// Each nonempty view must be inside one allocation; overlapping views are allowed.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_delivery_span_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    slots: u16,
    capacity: usize,
) -> usize {
    // SAFETY: The caller guarantees the calculation's byte-view requirements.
    unsafe { delivery_extent_187(input, classes, slots, capacity) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn checked_reader_answers() {
        use std::mem::{align_of, offset_of, size_of};
        assert_eq!(size_of::<Ja2SaveRenewalCount>(), 4);
        assert_eq!(align_of::<Ja2SaveRenewalCount>(), align_of::<u16>());
        assert_eq!(offset_of!(Ja2SaveRenewalCount, complement), 2);
        assert_eq!(size_of::<Ja2SaveOrderBytes>(), 2 * size_of::<usize>());
        assert_eq!(align_of::<Ja2SaveOrderBytes>(), align_of::<usize>());
        assert_eq!(
            offset_of!(Ja2SaveOrderBytes, complement),
            size_of::<usize>()
        );
        for slots in [0, 1, 4, 254, 255, 256, 260, 261, u16::MAX] {
            for capacity in [0, 4, 260, usize::MAX] {
                for active in 0..=u8::MAX {
                    let result = ja2_save_renewal_count_checked(slots, capacity, active);
                    let n = u16::from(active);
                    let expected = if usize::from(slots) <= capacity && n <= slots {
                        n
                    } else {
                        u16::MAX
                    };
                    assert_eq!((result.value, result.complement), (expected, !expected));
                }
            }
        }
        for n in [i32::MIN, -1, 0, 1, 2, 65535, i32::MAX] {
            let result = ja2_save_order_bytes_checked(n);
            let expected = usize::try_from(i64::from(n) * 824).unwrap_or(usize::MAX);
            assert_eq!((result.value, result.complement), (expected, !expected));
        }
    }

    #[test]
    fn renewal_sentinel_is_outside_the_saved_byte() {
        let count: extern "C" fn(u16, usize, u8) -> u16 = ja2_save_renewal_count;
        assert_eq!(count(0, 0, 0), 0);
        assert_eq!(count(4, 260, 5), u16::MAX);
        assert_eq!(count(261, 260, 0), u16::MAX);
        assert_eq!(count(260, 260, 255), 255);
        assert_eq!(count(u16::MAX, usize::MAX, 1), 1);
    }

    #[test]
    fn order_bytes_sentinel_and_empty() {
        let bytes: extern "C" fn(i32) -> usize = ja2_save_order_bytes;
        assert_eq!(bytes(i32::MIN), usize::MAX);
        assert_eq!(bytes(-1), usize::MAX);
        assert_eq!(bytes(0), 0);
        assert_eq!(bytes(2), 1648);
        assert_eq!(
            bytes(i32::MAX),
            usize::try_from(1_769_526_525_128u64).unwrap_or(usize::MAX)
        );
    }

    #[test]
    fn leave_field_codes() {
        let choose: extern "C" fn(u8, u32) -> u8 = ja2_save_leave_action;
        for (field, value, action) in [
            (1, 0, 1),
            (1, 1, 2),
            (1, 256, 0),
            (2, 0, 0),
            (2, 1000, 3),
            (2, 1001, 0),
            (3, 0, 4),
            (3, 200, 4),
            (3, 254, 4),
            (3, 255, 0),
            (3, 65536, 0),
            (0, 0, 0),
            (4, 1, 0),
            (255, 1, 0),
        ] {
            assert_eq!(choose(field, value), action);
        }
    }

    #[test]
    fn delivery_with_overlapping_views() {
        let bytes = [0; 16001];
        for (len, count, expected) in [
            (2354, 16001, 0),
            (2355, 16000, 0),
            (2355, 16001, 2355),
            (2356, 16001, 2355),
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
            assert_eq!(
                unsafe { ja2_save_delivery_span_187(input, flags, 260, 260) },
                expected
            );
        }
    }
}
