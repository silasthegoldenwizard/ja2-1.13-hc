use crate::candidate::Ja2SaveBytes;
use ja2_core::save;

/// 0..=49: read that slot; 50: publish the completed table; 255: reject.
#[no_mangle]
pub extern "C" fn ja2_save_physics_step(count: u32, ready: u32) -> u8 {
    match save::physics_step(count, ready) {
        Some(save::PhysicsStep::Read(slot)) => slot,
        Some(save::PhysicsStep::Publish) => 50,
        None => u8::MAX,
    }
}

/// Returns the bullet and physics table extent, or zero. One class byte per
/// item: bit 0 for LBE and bit 1 for guns/launchers.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
unsafe fn flight_extent_187(input: Ja2SaveBytes, classes: Ja2SaveBytes) -> usize {
    // SAFETY: Both views are immutable byte slices for this call only.
    let (Some(data), Some(flags)) = (unsafe { input.borrow() }, unsafe { classes.borrow() }) else {
        return 0;
    };
    save::flight_span_187(data, flags).unwrap_or(0)
}

/// Returns the existing parser's extent and its bitwise complement.
///
/// # Safety
/// Both immutable views must meet the existing span adapter's requirements:
/// initialized readable bytes in live allocations until return; overlap is allowed.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_flight_prefix_checked_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: The caller provides the same views required by the span adapter.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(unsafe { flight_extent_187(input, classes) })
}

/// Legacy extent entry used for bounded rechecking of a damaged checked answer.
///
/// # Safety
/// The immutable views must remain initialized, readable, and live until return.
/// Each nonempty view must be inside one allocation; overlapping views are allowed.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_flight_span_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
) -> usize {
    // SAFETY: The caller guarantees the calculation's byte-view requirements.
    unsafe { flight_extent_187(input, classes) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn physics_step_abi() {
        let step: extern "C" fn(u32, u32) -> u8 = ja2_save_physics_step;
        for (count, ready, reply) in [
            (0, 0, 50),
            (0, 1, 255),
            (1, 0, 0),
            (50, 49, 49),
            (50, 50, 50),
            (51, 0, 255),
            (u32::MAX, 0, 255),
        ] {
            assert_eq!(step(count, ready), reply);
        }
    }

    #[test]
    fn empty_tables_with_overlapping_views() {
        let bytes = [0; 16001];
        for (len, count, expected) in [(7, 16001, 0), (8, 16000, 0), (8, 16001, 8), (9, 16001, 8)] {
            let input = Ja2SaveBytes {
                data: bytes[1..].as_ptr(),
                len,
            };
            let flags = Ja2SaveBytes {
                data: bytes.as_ptr(),
                len: count,
            };
            // SAFETY: Both ranges borrow bytes, unchanged through the call.
            assert_eq!(unsafe { ja2_save_flight_span_187(input, flags) }, expected);
        }
    }
}
