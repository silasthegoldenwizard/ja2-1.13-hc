use crate::candidate::Ja2SaveBytes;
use ja2_core::save::rebel_span::{self, Limits};

#[repr(C)]
pub struct Ja2RebelBounds {
    pub towns: u8,
    pub enabled: u8,
    pub first: [u8; 10],
    pub training: u8,
    pub draft: u8,
}

/// Returns the size of Rebel Command SaveInfo or zero for an invalid view.
///
/// # Safety
/// For nonzero length, data must be nonnull and designate initialized readable
/// bytes in one live allocation, with length at most isize::MAX. No alignment
/// beyond u8 is required. The bytes must remain unchanged throughout the
/// synchronous call; shared read-only overlap is allowed. No ownership is
/// transferred and no pointer is retained. Empty/null views are rejected.
/// Bounds and callback are copied values. Invalid input returns zero.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_rebel_span_187(
    input: Ja2SaveBytes,
    bounds: Ja2RebelBounds,
) -> usize {
    let limits = Limits {
        towns: bounds.towns,
        enabled: bounds.enabled != 0,
        first: bounds.first,
        training: bounds.training,
        draft: bounds.draft,
    };
    // SAFETY: the caller provides an immutable byte range for this call only.
    unsafe { input.borrow() }
        .and_then(|bytes| rebel_span::span_187(bytes, &limits))
        .unwrap_or(0)
}

/// Return the exact event block length, or zero for an invalid queue or mission ID.
///
/// # Safety
/// For nonzero length, data must be nonnull and designate initialized readable
/// bytes in one live allocation, with length at most isize::MAX. No alignment
/// beyond u8 is required. The bytes must remain unchanged throughout the
/// synchronous call; shared read-only overlap is allowed. No ownership is
/// transferred and no pointer is retained. Empty/null views are rejected.
/// Bounds and callback are copied values. Invalid input returns zero.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_rebel_events_187(input: Ja2SaveBytes, callback: u8) -> usize {
    // SAFETY: the caller lends the checked event block only for this call.
    unsafe { input.borrow() }
        .and_then(|bytes| rebel_span::mission_events_187(bytes, callback))
        .unwrap_or(0)
}

/// Return a redundant Rebel Command prefix extent, without retaining input.
///
/// # Safety
/// The same byte-view contract as `ja2_save_rebel_span_187` applies: nonempty
/// input must be nonnull, initialized, readable, immutable for this call and
/// contained in one live allocation of at most isize::MAX bytes. Alignment is
/// one; shared read-only overlap is allowed. No ownership transfers or pointers
/// escape. Bounds are copied. Invalid input returns length zero and its complement.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_rebel_prefix_checked_187(
    input: Ja2SaveBytes,
    bounds: Ja2RebelBounds,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: caller meets the same synchronous borrowed-view contract.
    let limits = Limits {
        towns: bounds.towns,
        enabled: bounds.enabled != 0,
        first: bounds.first,
        training: bounds.training,
        draft: bounds.draft,
    };
    crate::object_prefix::Ja2SaveObjectPrefix187::new(
        unsafe { input.borrow() }
            .and_then(|bytes| rebel_span::span_187(bytes, &limits))
            .unwrap_or(0),
    )
}

/// Return a redundant exact mission-event extent, without retaining input.
///
/// # Safety
/// The same byte-view contract as `ja2_save_rebel_events_187` applies: nonempty
/// input must be nonnull, initialized, readable, immutable for this call and
/// contained in one live allocation of at most isize::MAX bytes. Alignment is
/// one; shared read-only overlap is allowed. No ownership transfers or pointers
/// escape. Callback is copied. Invalid input returns length zero and its complement.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_rebel_events_prefix_checked_187(
    input: Ja2SaveBytes,
    callback: u8,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: caller meets the same synchronous borrowed-view contract.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(
        unsafe { input.borrow() }
            .and_then(|bytes| rebel_span::mission_events_187(bytes, callback))
            .unwrap_or(0),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unaligned_mission_events() {
        let mut data = [0; 37];
        data[1] = 1;
        data[1 + 4 + 21] = 90;
        data[1 + 4 + 13] = 12;
        for (len, callback, expected) in [(0, 89, 0), (35, 89, 0), (36, 90, 0), (36, 89, 36)] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            // SAFETY: all views are within data, which outlives the call.
            let observed = unsafe { ja2_save_rebel_events_187(input, callback) };
            assert_eq!(observed, expected);
        }
    }

    #[test]
    fn unaligned_disabled_and_active() {
        let data = [0; 1998];
        for (len, enabled, expected) in [(0, 0, 0), (1995, 0, 0), (1996, 0, 1996), (1997, 2, 0)] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            let bounds = Ja2RebelBounds {
                towns: 50,
                enabled,
                first: [1; 10],
                training: 1,
                draft: 1,
            };
            // SAFETY: all views are within data, which outlives the call.
            assert_eq!(unsafe { ja2_save_rebel_span_187(input, bounds) }, expected);
        }
    }
}
