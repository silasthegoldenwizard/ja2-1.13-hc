use crate::candidate::Ja2SaveBytes;
use ja2_core::save::inventory::{self, PoolPlan};

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SavePoolPages {
    pub values: [i32; 9],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SavePoolPageBytes {
    pub bytes: [u8; 36],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SavePoolCount {
    pub bytes: [u8; 4],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SavePoolReadPlan {
    pub action: u32,
    pub count: i32,
    pub last: i32,
    pub slots: i32,
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveItemCount {
    pub bytes: [u8; 4],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveItemBytes {
    pub bytes: [u8; 12],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveProfileItem {
    pub item: i32,
    pub status: i32,
    pub number: i32,
}

#[no_mangle]
pub extern "C" fn ja2_save_nested_minimum(kind: u8, count: i32, item: u16, number: u8) -> u64 {
    use inventory::NestedList;
    let list = match kind {
        0 => NestedList::Inventory,
        1 => NestedList::Object { item, number },
        2 => NestedList::Attachments,
        3 => NestedList::Lbe,
        _ => return u64::MAX,
    };
    list.minimum_bytes(count).unwrap_or(u64::MAX)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_items(wire: Ja2SaveItemCount, remaining: u32) -> i32 {
    inventory::profile_items(wire.bytes, remaining).map_or(-1, |n| n as i32)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_item(wire: Ja2SaveItemBytes) -> Ja2SaveProfileItem {
    let item = inventory::profile_item(wire.bytes);
    Ja2SaveProfileItem {
        item: item.item,
        status: item.status,
        number: item.number,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_inventory_slots(resolution: i32, wide: u8, zoom: u8) -> u16 {
    inventory::inventory_slots(resolution, wide != 0, zoom != 0)
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_pages_encode(pages: Ja2SavePoolPages) -> Ja2SavePoolPageBytes {
    Ja2SavePoolPageBytes {
        bytes: inventory::encode_pool_pages(pages.values),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_pages_decode(wire: Ja2SavePoolPageBytes) -> Ja2SavePoolPages {
    Ja2SavePoolPages {
        values: inventory::decode_pool_pages(wire.bytes),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_count_encode(size: u64) -> Ja2SavePoolCount {
    Ja2SavePoolCount {
        bytes: inventory::encode_pool_count(size),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_read_plan(
    wire: Ja2SavePoolCount,
    last: i32,
    capacity: i32,
) -> Ja2SavePoolReadPlan {
    let (count, plan) = inventory::decode_pool_plan(wire.bytes, last, capacity);
    let (action, last, slots) = match plan {
        None => (0, 0, 0),
        Some(PoolPlan::Empty) => (1, 0, 0),
        Some(PoolPlan::Unchanged) => (2, 0, 0),
        Some(PoolPlan::Repage { last, slots }) => (3, last, slots),
    };
    Ja2SavePoolReadPlan {
        action,
        count,
        last,
        slots,
    }
}

/// Value-only extent adapter; no pointers or host-owned memory cross this ABI.
#[no_mangle]
pub extern "C" fn ja2_save_pool_extent(
    count: i32,
    modern: u8,
    position: u64,
    size: u64,
    legacy_width: u64,
) -> u8 {
    u8::from(inventory::pool_extent(
        count,
        modern != 0,
        position,
        size,
        legacy_width,
    ))
}

/// Prefix consumed by the version 187 inventory pool reader, or zero on error.
///
/// # Safety
/// Each nonempty view must be initialized, readable, inside one live allocation
/// and unchanged until return. The two immutable byte views may overlap.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_span_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    capacity: i32,
) -> usize {
    // SAFETY: Both immutable borrows are confined to this call.
    let (Some(data), Some(flags)) = (unsafe { input.borrow() }, unsafe { classes.borrow() }) else {
        return 0;
    };
    inventory::pool_span_187(data, flags, capacity).unwrap_or(0)
}

/// Independent fixed-width fields, including the regular rejection length zero.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SavePoolPrefix187 {
    pub length: u64,
    pub complement: u64,
}

/// One traversal of the existing pool parser; integrity fields do not validate
/// the parser's semantic correctness. No pointers escape the call.
///
/// # Safety
/// Each nonempty byte view must be initialized, readable, within one live
/// allocation, and unchanged until return. Immutable views may overlap.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_prefix_checked_187(
    input: Ja2SaveBytes,
    classes: Ja2SaveBytes,
    capacity: i32,
) -> Ja2SavePoolPrefix187 {
    // SAFETY: Both immutable borrows are confined to this call.
    let length = match (unsafe { input.borrow() }, unsafe { classes.borrow() }) {
        (Some(data), Some(flags)) => {
            inventory::pool_span_187(data, flags, capacity).unwrap_or(0) as u64
        }
        _ => 0,
    };
    Ja2SavePoolPrefix187 {
        length,
        complement: !length,
    }
}

/// Checksum in the low 32 bits, or UINT64_MAX for an invalid record extent.
///
/// # Safety
/// A nonempty view must be initialized, readable, inside a single live
/// allocation and unchanged until this call returns.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_profile_checksum_187(input: Ja2SaveBytes) -> u64 {
    // SAFETY: The immutable view is only used during this call.
    let Some(record) = (unsafe { input.borrow() }) else {
        return u64::MAX;
    };
    ja2_core::save::profile_span::checksum_187(record).map_or(u64::MAX, u64::from)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::mem::{align_of, offset_of, size_of};

    fn read_plan(count: i32, last: i32, capacity: i32) -> (u32, i32, i32) {
        let plan = ja2_save_pool_read_plan(
            Ja2SavePoolCount {
                bytes: count.to_le_bytes(),
            },
            last,
            capacity,
        );
        assert_eq!(plan.count, count);
        (plan.action, plan.last, plan.slots)
    }

    #[test]
    fn profile_checksum_distinguishes_unaligned_u32_max_from_error() {
        let mut bytes = [0; 7442];
        bytes[1 + 924] = 1;
        bytes[1 + 928..1 + 932].copy_from_slice(&(-7_i32).to_le_bytes());
        for (len, expected) in [(0, u64::MAX), (7440, u64::MAX), (7441, u64::from(u32::MAX))] {
            let input = Ja2SaveBytes {
                data: bytes[1..].as_ptr(),
                len,
            };
            // SAFETY: The unaligned view stays within the immutable byte array.
            assert_eq!(unsafe { ja2_save_profile_checksum_187(input) }, expected);
        }
    }

    #[test]
    fn pool_file_can_overlap_the_read_only_class_view() {
        let data = [0; 16001];
        for (len, slots, expected) in [(107, 6, 0), (108, 6, 108), (109, 0, 0), (109, 170, 108)] {
            let input = Ja2SaveBytes {
                data: data[1..].as_ptr(),
                len,
            };
            let classes = Ja2SaveBytes {
                data: data.as_ptr(),
                len: data.len(),
            };
            // SAFETY: Both views are inside data, which is immutable until return.
            let result = unsafe { ja2_save_pool_span_187(input, classes, slots) };
            assert_eq!(result, expected);
        }
    }

    #[test]
    fn nested_list_tags_and_widths() {
        let minimum: extern "C" fn(u8, i32, u16, u8) -> u64 = ja2_save_nested_minimum;
        assert_eq!(minimum(0, 55, 0, 0), 0);
        assert_eq!(minimum(0, 56, 0, 0), u64::MAX);
        assert_eq!(minimum(1, 0, 256, 0), u64::MAX);
        assert_eq!(minimum(1, 254, 1, 255), u64::MAX);
        assert_eq!(minimum(1, 511, 1, 255), 26_572);
        assert_eq!(minimum(2, i32::MAX, 0, 0), 19_327_352_823);
        assert_eq!(minimum(3, 12, 0, 0), 108);
        for tag in 0..=255 {
            assert_eq!(minimum(tag, -1, 0, 0), u64::MAX);
            assert_eq!(minimum(tag, 0, 0, 0), if tag <= 3 { 0 } else { u64::MAX });
        }
    }

    #[test]
    fn profile_inventory_wire() {
        let _: extern "C" fn(Ja2SaveItemCount, u32) -> i32 = ja2_save_profile_items;
        let _: extern "C" fn(Ja2SaveItemBytes) -> Ja2SaveProfileItem = ja2_save_profile_item;
        assert_eq!(size_of::<Ja2SaveItemCount>(), 4);
        assert_eq!(align_of::<Ja2SaveItemCount>(), 1);
        assert_eq!(size_of::<Ja2SaveItemBytes>(), 12);
        assert_eq!(align_of::<Ja2SaveItemBytes>(), 1);
        assert_eq!(size_of::<Ja2SaveProfileItem>(), 12);
        assert_eq!(align_of::<Ja2SaveProfileItem>(), 4);
        let count = Ja2SaveItemCount {
            bytes: [0, 0, 1, 0],
        };
        assert_eq!(ja2_save_profile_items(count, 786_431), -1);
        assert_eq!(ja2_save_profile_items(count, 786_432), 65_536);
        assert_eq!(
            ja2_save_profile_items(Ja2SaveItemCount { bytes: [255; 4] }, u32::MAX),
            -1
        );
        let wire = Ja2SaveItemBytes {
            bytes: [0, 0, 0, 128, 4, 3, 2, 1, 255, 255, 255, 127],
        };
        let item = ja2_save_profile_item(wire);
        assert_eq!(
            (item.item, item.status, item.number),
            (i32::MIN, 0x0102_0304, i32::MAX)
        );
    }

    #[test]
    fn c_abi_and_layout() {
        let _: extern "C" fn(i32, u8, u8) -> u16 = ja2_save_inventory_slots;
        let _: extern "C" fn(Ja2SavePoolCount, i32, i32) -> Ja2SavePoolReadPlan =
            ja2_save_pool_read_plan;
        let _: extern "C" fn(u64) -> Ja2SavePoolCount = ja2_save_pool_count_encode;
        let _: extern "C" fn(Ja2SavePoolPages) -> Ja2SavePoolPageBytes = ja2_save_pool_pages_encode;
        let _: extern "C" fn(Ja2SavePoolPageBytes) -> Ja2SavePoolPages = ja2_save_pool_pages_decode;
        assert_eq!(
            (
                size_of::<Ja2SavePoolPages>(),
                align_of::<Ja2SavePoolPages>()
            ),
            (36, 4)
        );
        assert_eq!(
            (
                size_of::<Ja2SavePoolPageBytes>(),
                align_of::<Ja2SavePoolPageBytes>()
            ),
            (36, 1)
        );
        assert_eq!(
            (
                size_of::<Ja2SavePoolCount>(),
                align_of::<Ja2SavePoolCount>()
            ),
            (4, 1)
        );
        assert_eq!(
            (
                size_of::<Ja2SavePoolReadPlan>(),
                align_of::<Ja2SavePoolReadPlan>()
            ),
            (16, 4)
        );
        assert_eq!(offset_of!(Ja2SavePoolReadPlan, action), 0);
        assert_eq!(offset_of!(Ja2SavePoolReadPlan, count), 4);
        assert_eq!(offset_of!(Ja2SavePoolReadPlan, last), 8);
        assert_eq!(offset_of!(Ja2SavePoolReadPlan, slots), 12);
    }

    #[test]
    fn page_blocks_and_counts() {
        let pages = Ja2SavePoolPages {
            values: [i32::MAX, -1, 2, -3, 4, 0, 0x01020304, 5, i32::MIN],
        };
        let wire = ja2_save_pool_pages_encode(pages);
        assert_eq!(ja2_save_pool_pages_decode(wire), pages);
        assert_eq!(&wire.bytes[24..28], &[4, 3, 2, 1]);
        assert_eq!(
            ja2_save_pool_count_encode(0x1_1234_5678).bytes,
            [0x78, 0x56, 0x34, 0x12]
        );
        let negative = ja2_save_pool_count_encode(u64::MAX);
        assert_eq!(
            ja2_save_pool_read_plan(negative, 0, 6),
            Ja2SavePoolReadPlan {
                action: 3,
                count: -1,
                last: 1,
                slots: 6
            }
        );
    }

    #[test]
    fn slot_flags_and_thresholds() {
        for resolution in [i32::MIN, 0, 1, 2, 3, 4, 5, 6, i32::MAX] {
            for wide in 0..=u8::MAX {
                for zoom in 0..=u8::MAX {
                    let expected = if wide != 0 || resolution >= 5 {
                        if zoom != 0 {
                            40
                        } else {
                            170
                        }
                    } else if resolution >= 2 {
                        if zoom != 0 {
                            15
                        } else {
                            77
                        }
                    } else if zoom != 0 {
                        6
                    } else {
                        40
                    };
                    assert_eq!(ja2_save_inventory_slots(resolution, wide, zoom), expected);
                }
            }
        }
    }

    #[test]
    fn historical_cases() {
        assert_eq!(read_plan(0, i32::MAX, 0), (1, 0, 0));
        assert_eq!(read_plan(31, 1, 15), (2, 0, 0));
        assert_eq!(read_plan(30, 0, 15), (3, 3, 45));
        assert_eq!(read_plan(-1, 0, 6), (3, 1, 6));
        assert_eq!(read_plan(-6, 0, 6), (3, 0, 0));
        assert_eq!(read_plan(-15, -2, 15), (0, 0, 0));
        assert_eq!(read_plan(i32::MIN, -2, 6), (0, 0, 0));
        assert_eq!(read_plan(1, -1, 6), (0, 0, 0));
        assert_eq!(read_plan(1, i32::MAX, 6), (0, 0, 0));
        assert_eq!(read_plan(i32::MAX, 0, 1), (0, 0, 0));
        assert_eq!(read_plan(i32::MAX, 0, 2), (0, 0, 0));
        assert_eq!(read_plan(i32::MAX, 0, i32::MAX), (2, 0, 0));
        assert_eq!(read_plan(i32::MAX - 1, 0, i32::MAX), (3, 1, i32::MAX));
        assert_eq!(read_plan(i32::MAX, -3, i32::MAX), (0, 0, 0));
        assert_eq!(read_plan(i32::MIN, 0, i32::MAX), (3, 0, 0));
    }
}
