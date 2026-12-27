use crate::candidate::Ja2SaveBytes;
use ja2_core::save;

/// Returns the signed condition, or i32::MIN for a rejected item.
#[no_mangle]
pub extern "C" fn ja2_save_dealer_item(
    item: u16,
    number: u8,
    limit: u32,
    condition: i16,
    ammo: u8,
    shots: u16,
) -> i32 {
    dealer_item(item, number, limit, condition, ammo, shots)
}

#[no_mangle]
pub extern "C" fn ja2_save_dealer_item_confirm(
    item: u16,
    number: u8,
    limit: u32,
    condition: i16,
    ammo: u8,
    shots: u16,
    candidate: i32,
) -> u8 {
    u8::from(candidate == dealer_item(item, number, limit, condition, ammo, shots))
}

fn dealer_item(item: u16, number: u8, limit: u32, condition: i16, ammo: u8, shots: u16) -> i32 {
    if save::DealerItemId::from_saved(item, number, limit).is_none() {
        return i32::MIN;
    }
    i32::from(save::dealer_condition(
        condition,
        (ammo != 0).then_some(shots),
    ))
}

/// Returns the dealer block extent or zero. `classes` holds one byte per item:
/// bit 0 for LBE and bit 1 for guns/launchers. `item_limit` is gMAXITEMS_READ.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
unsafe fn dealer_extent_187(input: Ja2SaveBytes, classes: Ja2SaveBytes, item_limit: u32) -> usize {
    // SAFETY: Both views are immutable byte slices for this call only.
    let (Some(data), Some(flags)) = (unsafe { input.borrow() }, unsafe { classes.borrow() }) else {
        return 0;
    };
    save::dealer_span_187(data, flags, item_limit).unwrap_or(0)
}

/// Returns the existing parser's extent and its bitwise complement.
///
/// # Safety
/// Both immutable views must meet the existing span adapter's requirements:
/// initialized readable bytes in live allocations until return; overlap is allowed.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_prefix_checked_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    item_limit: u32,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: The caller provides the same views required by the span adapter.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe {
        dealer_extent_187(input, classes, item_limit)
    })
}

/// Legacy extent entry used for bounded rechecking of a damaged checked answer.
///
/// # Safety
/// The immutable views must remain initialized, readable, and live until return.
/// Each nonempty view must be inside one allocation; overlapping views are allowed.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_span_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    item_limit: u32,
) -> usize {
    // SAFETY: The caller guarantees the calculation's byte-view requirements.
    unsafe { dealer_extent_187(input, classes, item_limit) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dealer_item_abi() {
        let item: extern "C" fn(u16, u8, u32, i16, u8, u16) -> i32 = ja2_save_dealer_item;
        assert_eq!(item(1, 1, 2, -70, 0, 5), -70);
        assert_eq!(item(1, 2, 2, 70, 1, 32768), -32768);
        assert_eq!(item(1, 2, 2, 70, 255, 65535), -1);
        assert_eq!(item(1, 0, 2, 70, 1, 5), i32::MIN);
        assert_eq!(item(1, 1, 1, 70, 1, 5), i32::MIN);
        for (id, number, limit, stored, ammo, shots, expected) in [
            (0, 1, 2, 70, 0, 0, i32::MIN),
            (1, 0, 2, 70, 1, 5, i32::MIN),
            (1, 1, 1, 70, 0, 0, i32::MIN),
            (16001, 1, u32::MAX, 70, 1, 5, i32::MIN),
            (16000, 255, 16001, -70, 0, 0, -70),
            (1, 2, 2, 70, 1, 32768, -32768),
            (1, 2, 2, 70, 1, 65535, -1),
        ] {
            assert_eq!(item(id, number, limit, stored, ammo, shots), expected);
            for candidate in [expected, expected + 1, i32::MIN, i32::MAX, 0] {
                assert_eq!(
                    ja2_save_dealer_item_confirm(id, number, limit, stored, ammo, shots, candidate),
                    u8::from(candidate == expected)
                );
            }
        }
    }

    #[test]
    fn dealer_views() {
        let bytes = vec![0; 3_841_605];
        let view = |n| Ja2SaveBytes {
            data: bytes[1..].as_ptr(),
            len: n,
        };
        let absent = || Ja2SaveBytes {
            data: std::ptr::null(),
            len: 0,
        };
        let size = bytes.len() - 1;
        // SAFETY: Both views are within the same immutable vector or empty.
        unsafe {
            assert_eq!(ja2_save_dealer_span_187(view(size), view(16_001), 0), size);
            assert_eq!(ja2_save_dealer_span_187(view(size), absent(), 1), 0);
            assert_eq!(ja2_save_dealer_span_187(absent(), view(16_001), 1), 0);
        }
    }
}
