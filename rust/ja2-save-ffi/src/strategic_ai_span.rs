use crate::candidate::Ja2SaveBytes;
use ja2_core::save::strategic_ai_span;

/// First out-of-range sector reference (0..=255), 256 if valid, 65535 for bad arguments.
/// `repair_n7` is zero before teardown; the actual reader supplies the new world's flag.
///
/// # Safety
/// For a nonempty view, data must address initialized, readable bytes in one live
/// allocation, with length at most isize::MAX and no address wraparound.
/// Alignment is one; the view must remain unchanged until return. No ownership
/// transfers, writes or retained references occur. Null is rejected for length 256.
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
/// A nonempty view must address initialized readable bytes in one live allocation,
/// have length at most isize::MAX with no address wraparound, and remain unchanged
/// until return. Alignment is one. Null is allowed only for an empty view; invalid
/// descriptors are rejected. No ownership transfers, writes or references escape.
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

/// Length and effective garrison rows, each protected by its own complement.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Ja2SaveStrategicAiPrefix187 {
    pub length: usize,
    pub length_complement: usize,
    pub garrison_count: u16,
    pub garrison_count_complement: u16,
}

impl Ja2SaveStrategicAiPrefix187 {
    fn new(pair: Option<(usize, u16)>) -> Self {
        let (length, garrison_count) = pair.unwrap_or((0, 0));
        Self {
            length,
            length_complement: !length,
            garrison_count,
            garrison_count_complement: !garrison_count,
        }
    }
}

/// Shared immutable adapter; no second parser or garrison count call.
///
/// # Safety
/// A nonempty input must describe initialized readable bytes in one live allocation,
/// unchanged until return, with length at most isize::MAX and no address wraparound.
/// Alignment is one. Null is allowed for empty input. No ownership is transferred,
/// no bytes are written, and no borrowed reference escapes. Invalid descriptors
/// and rejected content return the protected pair (0, 0).
unsafe fn strategic_ai_pair(
    input: Ja2SaveBytes,
    initial: i32,
    definitions: u8,
) -> Ja2SaveStrategicAiPrefix187 {
    // SAFETY: the caller holds the immutable view for this call.
    Ja2SaveStrategicAiPrefix187::new(
        unsafe { input.borrow() }
            .and_then(|bytes| strategic_ai_span::span_and_count_187(bytes, initial, definitions)),
    )
}

/// Protected extent and effective garrison count, or protected (0, 0).
///
/// # Safety
/// Input must meet strategic_ai_pair's complete immutable view contract: initialized
/// readable bytes in one live allocation until return, alignment one, length at most
/// isize::MAX, no address wraparound. Empty input may be null. No ownership transfer,
/// writes, or retained references; rejected descriptors/content yield (0, 0).
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_ai_prefix_checked_187(
    input: Ja2SaveBytes,
    initial: i32,
    definitions: u8,
) -> Ja2SaveStrategicAiPrefix187 {
    // SAFETY: the caller guarantees the immutable view contract above.
    unsafe { strategic_ai_pair(input, initial, definitions) }
}

/// Separate bounded recheck entry, using the identical parser and protected pair.
///
/// # Safety
/// Input must meet strategic_ai_pair's complete immutable view contract: initialized
/// readable bytes in one live allocation until return, alignment one, length at most
/// isize::MAX, no address wraparound. Empty input may be null. No ownership transfer,
/// writes, or retained references; rejected descriptors/content yield (0, 0).
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_ai_prefix_recheck_187(
    input: Ja2SaveBytes,
    initial: i32,
    definitions: u8,
) -> Ja2SaveStrategicAiPrefix187 {
    // SAFETY: the caller guarantees the immutable view contract above.
    unsafe { strategic_ai_pair(input, initial, definitions) }
}

#[cfg(test)]
mod pair_tests {
    use super::*;
    fn healthy(p: Ja2SaveStrategicAiPrefix187, remaining: usize) -> bool {
        p.length_complement == !p.length
            && p.garrison_count_complement == !p.garrison_count
            && ((p.length == 0 && p.garrison_count == 0)
                || ((1..=256).contains(&p.garrison_count)
                    && (22069 + usize::from(p.garrison_count)
                        ..=22119 + usize::from(p.garrison_count))
                        .contains(&p.length)
                    && p.length <= remaining))
    }
    #[test]
    fn paired_boundaries_and_following_success() {
        let mut bytes = vec![0u8; 22376];
        for saved in [-1i32, 0, 1, 57, 255, 256, 257, i32::MAX] {
            for initial in [i32::MIN, -1, 0, 1, 57, 256, i32::MAX] {
                for patrols in [-1i32, 0, 1, 50, 51, i32::MAX] {
                    for definitions in [0u8, 1, 60, 61, 255] {
                        bytes[16145..16149].copy_from_slice(&saved.to_le_bytes());
                        bytes[16149..16153].copy_from_slice(&patrols.to_le_bytes());
                        let expected =
                            strategic_ai_span::garrison_count(saved, initial, patrols, definitions)
                                .map(|n| (22069 + usize::from(n) + patrols as usize, n));
                        for len in [0, 16140, 22069, 22070, 22126, 22374, 22375, 22376] {
                            let input = Ja2SaveBytes {
                                data: bytes.as_ptr(),
                                len,
                            };
                            // SAFETY: all input ranges are initialized immutable bytes in this allocation.
                            let pair = unsafe {
                                ja2_save_strategic_ai_prefix_checked_187(
                                    input,
                                    initial,
                                    definitions,
                                )
                            };
                            let valid = expected.filter(|(n, _)| *n <= len);
                            assert_eq!(pair, Ja2SaveStrategicAiPrefix187::new(valid));
                            assert!(healthy(pair, len));
                            // SAFETY: identical unchanged live byte range and scalar arguments.
                            assert_eq!(pair, unsafe {
                                ja2_save_strategic_ai_prefix_recheck_187(
                                    input,
                                    initial,
                                    definitions,
                                )
                            });
                            // SAFETY: same unchanged input verifies the preserved legacy ABI.
                            assert_eq!(pair.length, unsafe {
                                ja2_save_strategic_ai_span_187(input, initial, definitions)
                            });
                        }
                    }
                }
            }
        }
        bytes[16145..16149].copy_from_slice(&1i32.to_le_bytes());
        bytes[16149..16153].copy_from_slice(&0i32.to_le_bytes());
        let input = Ja2SaveBytes {
            data: bytes.as_ptr(),
            len: bytes.len(),
        };
        // SAFETY: fully initialized live bytes, unchanged during the call.
        assert_eq!(
            unsafe { ja2_save_strategic_ai_prefix_checked_187(input, 57, 60) },
            Ja2SaveStrategicAiPrefix187::new(Some((22126, 57)))
        );
    }
    #[test]
    fn rejection_and_control_values() {
        let good = Ja2SaveStrategicAiPrefix187::new(Some((22126, 57)));
        assert!(healthy(good, 22126));
        assert!(!healthy(good, 22125));
        for length in [0, 1, 22069, 22125, 22127, usize::MAX] {
            assert!(!healthy(
                Ja2SaveStrategicAiPrefix187 { length, ..good },
                usize::MAX
            ));
        }
        for garrison_count in [0, 1, 56, 58, 256, 257, u16::MAX] {
            assert!(!healthy(
                Ja2SaveStrategicAiPrefix187 {
                    garrison_count,
                    ..good
                },
                usize::MAX
            ));
        }
        for p in [
            Ja2SaveStrategicAiPrefix187 {
                length_complement: 0,
                ..good
            },
            Ja2SaveStrategicAiPrefix187 {
                garrison_count_complement: 0,
                ..good
            },
            Ja2SaveStrategicAiPrefix187::new(Some((0, 57))),
            Ja2SaveStrategicAiPrefix187::new(Some((22126, 0))),
            Ja2SaveStrategicAiPrefix187::new(Some((usize::MAX, 256))),
            Ja2SaveStrategicAiPrefix187::new(Some((22126, u16::MAX))),
        ] {
            assert!(!healthy(p, usize::MAX));
        }
        for len in [0, 1, usize::MAX] {
            let input = Ja2SaveBytes {
                data: std::ptr::null(),
                len,
            };
            // SAFETY: null descriptors are rejected before borrowing; empty is valid.
            assert_eq!(
                unsafe { ja2_save_strategic_ai_prefix_checked_187(input, 57, 60) },
                Ja2SaveStrategicAiPrefix187::new(None)
            );
        }
    }
}

/// A scalar decision and its bitwise complement. Values above 256 are unusable.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Ja2SaveGarrisonDecision {
    pub value: u16,
    pub complement: u16,
}
impl Ja2SaveGarrisonDecision {
    fn new(value: u16) -> Self {
        Self {
            value,
            complement: !value,
        }
    }
}

/// Effective row count or zero, computed once by the existing decision.
#[no_mangle]
pub extern "C" fn ja2_save_garrison_count_checked(
    saved: i32,
    initial: i32,
    patrols: i32,
    definitions: u8,
) -> Ja2SaveGarrisonDecision {
    Ja2SaveGarrisonDecision::new(ja2_save_garrison_count(
        saved,
        initial,
        patrols,
        definitions,
    ))
}

/// First invalid sector, 256 for success, or an unusable argument sentinel.
///
/// # Safety
/// The view must meet ja2_save_garrison_links's immutable 256-byte contract:
/// initialized readable bytes in one live allocation, unchanged until return,
/// alignment one, no wraparound. No writes, ownership transfer or retained view.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_garrison_links_checked(
    links: Ja2SaveBytes,
    count: u16,
    revision: u8,
    repair_n7: u8,
) -> Ja2SaveGarrisonDecision {
    // SAFETY: the caller holds the identical immutable view throughout this call.
    Ja2SaveGarrisonDecision::new(unsafe {
        ja2_save_garrison_links(links, count, revision, repair_n7)
    })
}

#[cfg(test)]
mod garrison_checked_tests {
    use super::*;
    #[test]
    fn layout_and_existing_decisions() {
        assert_eq!(std::mem::size_of::<Ja2SaveGarrisonDecision>(), 4);
        assert_eq!(std::mem::align_of::<Ja2SaveGarrisonDecision>(), 2);
        assert_eq!(std::mem::offset_of!(Ja2SaveGarrisonDecision, value), 0);
        assert_eq!(std::mem::offset_of!(Ja2SaveGarrisonDecision, complement), 2);
        for saved in [i32::MIN, -1, 0, 1, 255, 256, 257, i32::MAX] {
            for initial in [-1, 0, 1, 57, 256, i32::MAX] {
                for patrols in [-1, 0, 50, 51] {
                    for definitions in [0, 1, 60, 61, 255] {
                        let p =
                            ja2_save_garrison_count_checked(saved, initial, patrols, definitions);
                        assert_eq!(
                            p.value,
                            ja2_save_garrison_count(saved, initial, patrols, definitions)
                        );
                        assert_eq!(p.complement, !p.value);
                        assert!(p.value <= 256);
                    }
                }
            }
        }
        for sector in [0, 36, 214, 255] {
            for id in [0, 1, 254, 255] {
                let mut ids = [255; 256];
                ids[sector] = id;
                for count in [1, 57, 255, 256] {
                    for revision in [0, 18, 19, 26, 27, 255] {
                        for repair in [0, 1] {
                            let input = Ja2SaveBytes {
                                data: ids.as_ptr(),
                                len: ids.len(),
                            };
                            // SAFETY: the initialized immutable array lives through both calls.
                            let p = unsafe {
                                ja2_save_garrison_links_checked(input, count, revision, repair)
                            };
                            // SAFETY: identical unchanged live array and arguments.
                            assert_eq!(p.value, unsafe {
                                ja2_save_garrison_links(input, count, revision, repair)
                            });
                            assert_eq!(p.complement, !p.value);
                            assert!(p.value <= 256);
                            assert_eq!(ids[sector], id);
                        }
                    }
                }
            }
        }
    }
}
