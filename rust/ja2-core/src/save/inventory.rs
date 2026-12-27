/// Lists in the save reader, not the separate map format.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NestedList {
    Inventory,
    Object { item: u16, number: u8 },
    Attachments,
    Lbe,
}

impl NestedList {
    /// Reject impossible counts before asking the source for its remaining length.
    /// Inventory has no such precheck; its three fields are read slot by slot.
    pub fn minimum_bytes(self, count: i32) -> Option<u64> {
        let count = u32::try_from(count).ok()?;
        let width = match self {
            Self::Inventory if count <= 55 => 0,
            Self::Object { item, number }
                if count < 512 && count >= u32::from(number) && (count != 0 || item == 0) =>
            {
                48 + 4 // ObjectData and attachment count
            }
            Self::Attachments => 5 + 4, // object prefix and stack count
            Self::Lbe if count <= 12 => 5 + 4,
            _ => return None,
        };
        Some(u64::from(count) * width)
    }
}

/// Each modern profile carries three parallel lists interleaved on disk.
/// The count is signed, unlike the version and the number of profiles.
pub fn profile_items(bytes: [u8; 4], remaining: u32) -> Option<u32> {
    let count = u32::try_from(i32::from_le_bytes(bytes)).ok()?;
    (count <= remaining / 12).then_some(count)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ProfileItem {
    pub item: i32,
    pub status: i32,
    pub number: i32,
}

pub fn profile_item(bytes: [u8; 12]) -> ProfileItem {
    let [a, b, c, d, e, f, g, h, i, j, k, l] = bytes;
    ProfileItem {
        item: i32::from_le_bytes([a, b, c, d]),
        status: i32::from_le_bytes([e, f, g, h]),
        number: i32::from_le_bytes([i, j, k, l]),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PoolPlan {
    Empty,
    Unchanged,
    Repage { last: i32, slots: i32 },
}

pub fn inventory_slots(resolution: i32, wide: bool, zoom: bool) -> u16 {
    let (normal, enlarged) = if wide || resolution >= 5 {
        (170, 40)
    } else if resolution >= 2 {
        (77, 15)
    } else {
        (40, 6)
    };
    if zoom {
        enlarged
    } else {
        normal
    }
}

pub fn plan_pool(count: i32, last: i32, capacity: i32) -> Option<PoolPlan> {
    if count == 0 {
        return Some(PoolPlan::Empty);
    }
    if capacity <= 0 {
        return None;
    }

    let pages = last.checked_add(1)?;
    let old_capacity = count.checked_div(pages)?;
    if old_capacity == capacity {
        return (count >= 0).then_some(PoolPlan::Unchanged);
    }

    // Die alte Berechnung hängt auch bei glatter Teilung eine Seite an.
    let new_last = count.checked_div(capacity)?.checked_add(1)?;
    let slots = new_last.checked_mul(capacity)?;
    if slots < 0 {
        return None;
    }
    Some(PoolPlan::Repage {
        last: new_last,
        slots,
    })
}

/// Positive pool counts are bounded before allocation, after page effects.
/// Legacy record width is supplied by the host ABI, independent of Rust layout.
pub fn pool_extent(count: i32, modern: bool, position: u64, size: u64, legacy_width: u64) -> bool {
    if count <= 0 {
        return false;
    }
    let (end, width) = if modern {
        if size > u64::from(u32::MAX) {
            return false;
        }
        (size.min(i32::MAX as u64), 27)
    } else {
        (size, legacy_width)
    };
    width != 0 && position <= end && count as u64 <= (end - position) / width
}

// Pool 0 liegt ausschließlich im Speicher. In der Datei stehen die neun übrigen Pools.
pub const SAVED_POOLS: usize = 9;
pub const PAGE_BLOCK_BYTES: usize = SAVED_POOLS * 4;

pub fn encode_pool_pages(pages: [i32; SAVED_POOLS]) -> [u8; PAGE_BLOCK_BYTES] {
    let mut bytes = [0; PAGE_BLOCK_BYTES];
    for (word, page) in bytes.chunks_exact_mut(4).zip(pages) {
        word.copy_from_slice(&page.to_le_bytes());
    }
    bytes
}

pub fn decode_pool_pages(bytes: [u8; PAGE_BLOCK_BYTES]) -> [i32; SAVED_POOLS] {
    std::array::from_fn(|i| {
        let p = i * 4;
        i32::from_le_bytes([bytes[p], bytes[p + 1], bytes[p + 2], bytes[p + 3]])
    })
}

/// Die bisherige Linux-Konvertierung von size_t nach INT32 schreibt die unteren 32 Bit.
pub fn encode_pool_count(size: u64) -> [u8; 4] {
    (size as u32).to_le_bytes()
}

pub fn decode_pool_plan(bytes: [u8; 4], last: i32, capacity: i32) -> (i32, Option<PoolPlan>) {
    let count = i32::from_le_bytes(bytes);
    (count, plan_pool(count, last, capacity))
}

/// Consumed prefix of the optional, already opened Linux 187 inventory file.
/// Page zero is memory-only. The native reader leaves trailing bytes alone.
pub fn pool_span_187(input: &[u8], classes: &[u8], capacity: i32) -> Option<usize> {
    use super::object_span::{Reader, Rules, ITEMS};

    if classes.len() != ITEMS || capacity <= 0 || input.len() > i32::MAX as usize {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Standalone,
    };
    reader.take(PAGE_BLOCK_BYTES)?;
    let last = decode_pool_pages(reader.take(PAGE_BLOCK_BYTES)?.try_into().ok()?);
    for page in last {
        let (count, plan) = decode_pool_plan(reader.word()?, page, capacity);
        plan?;
        // Negative counts accepted by the legacy page calculation have no items.
        if count <= 0 {
            continue;
        }
        if count as usize > reader.rest.len() / 27 {
            return None;
        }
        for _ in 0..count {
            reader.take(18)?;
            reader.object(1)?;
        }
    }
    Some(input.len() - reader.rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn consuming_extent_boundaries() {
        for modern in [false, true] {
            let width = if modern { 27 } else { 52 };
            assert!(pool_extent(2, modern, 76, 76 + 2 * width, 52));
            assert!(!pool_extent(2, modern, 76, 75 + 2 * width, 52));
            assert!(!pool_extent(1, modern, u64::MAX, 0, 52));
            for count in [i32::MIN, -1, 0] {
                assert!(!pool_extent(count, modern, 0, 100, 52));
            }
        }
        assert!(pool_extent(1, false, u64::MAX - 52, u64::MAX, 52));
        assert!(!pool_extent(1, false, 0, 100, 0));
        assert!(!pool_extent(1, true, 0, u32::MAX as u64 + 1, 52));
        assert!(!pool_extent(
            1,
            true,
            i32::MAX as u64 - 26,
            u32::MAX as u64,
            52
        ));
        assert!(pool_extent(
            1,
            true,
            i32::MAX as u64 - 27,
            u32::MAX as u64,
            52
        ));
    }

    #[test]
    fn pool_file_uses_nine_sequential_counts_and_flagged_objects() {
        let mut bytes = [0; 188];
        let mut classes = [0; 16001];
        bytes[104] = 1;
        bytes[126] = 8;
        bytes[128] = 1;
        bytes[131] = 1;
        for n in 0..187 {
            assert_eq!(pool_span_187(&bytes[..n], &classes, 6), None);
        }
        assert_eq!(pool_span_187(&bytes, &classes, 6), Some(187));
        bytes[141..143].copy_from_slice(&16001_u16.to_le_bytes());
        classes[8] = 2;
        assert_eq!(pool_span_187(&bytes, &classes, 6), None);
        classes[8] = 0;
        assert_eq!(pool_span_187(&bytes, &classes, 6), Some(187));
        assert_eq!(pool_span_187(&bytes, &classes[..16000], 6), None);
    }

    #[test]
    fn pool_file_preserves_signed_page_cases() {
        let mut bytes = [0; 108];
        let classes = [0; 16001];
        for (n, valid) in [(0, true), (-1, true), (-6, true), (-12, false), (1, false)] {
            bytes[72..76].copy_from_slice(&i32::to_le_bytes(n));
            assert_eq!(pool_span_187(&bytes, &classes, 6), valid.then_some(108));
        }
    }

    #[test]
    fn nested_record_minimum() {
        use NestedList::*;
        for count in [
            i32::MIN,
            -1,
            0,
            1,
            12,
            13,
            54,
            55,
            56,
            511,
            512,
            600,
            i32::MAX,
        ] {
            let n = count as u64;
            assert_eq!(
                Inventory.minimum_bytes(count),
                (0..=55).contains(&count).then_some(0)
            );
            assert_eq!(
                Lbe.minimum_bytes(count),
                (0..=12).contains(&count).then(|| n * 9)
            );
            assert_eq!(
                Attachments.minimum_bytes(count),
                (count >= 0).then(|| n * 9)
            );
        }
        for count in -1..=512 {
            for item in [0, 1, u16::MAX] {
                for number in 0..=u8::MAX {
                    let stack = Object { item, number };
                    let lower = i32::from(number).max(i32::from(item != 0));
                    let expected = (lower..=511).contains(&count).then(|| count as u64 * 52);
                    assert_eq!(stack.minimum_bytes(count), expected);
                }
            }
        }
    }

    #[test]
    fn complete_profile_inventories() {
        for n in [0_i32, 1, 19, 256, 65_537, 357_913_941] {
            let wire = n.to_le_bytes();
            let size = n as u32 * 12;
            assert_eq!(profile_items(wire, size), Some(n as u32));
            assert_eq!(profile_items(wire, size + 1), Some(n as u32));
            if n > 0 {
                assert_eq!(profile_items(wire, size - 1), None);
            }
        }
        for n in [i32::MIN, -1, 357_913_942, i32::MAX] {
            assert_eq!(profile_items(n.to_le_bytes(), u32::MAX), None);
        }
        assert_eq!(
            profile_item([0x78, 0x56, 0x34, 0x12, 0, 0, 0, 128, 255, 255, 255, 255]),
            ProfileItem {
                item: 0x1234_5678,
                status: i32::MIN,
                number: -1,
            }
        );
    }

    #[test]
    fn exact_page_order_and_width() {
        let pages = [
            i32::MIN,
            0x12345678,
            -2,
            0,
            7,
            -1,
            0x67542301,
            0x100,
            i32::MAX,
        ];
        let wire = [
            0, 0, 0, 128, 120, 86, 52, 18, 254, 255, 255, 255, 0, 0, 0, 0, 7, 0, 0, 0, 255, 255,
            255, 255, 1, 35, 84, 103, 0, 1, 0, 0, 255, 255, 255, 127,
        ];
        assert_eq!(encode_pool_pages(pages), wire);
        assert_eq!(decode_pool_pages(wire), pages);
    }

    #[test]
    fn every_page_byte_and_lane() {
        for lane in 0..PAGE_BLOCK_BYTES {
            for value in 0..=u8::MAX {
                let mut wire = [0; PAGE_BLOCK_BYTES];
                wire[lane] = value;
                let mut pages = [0; SAVED_POOLS];
                pages[lane / 4] = i32::from(value) << (lane % 4 * 8);
                assert_eq!(decode_pool_pages(wire), pages);
                assert_eq!(encode_pool_pages(pages), wire);
            }
        }
    }

    #[test]
    fn count_uses_low_word_and_signed_division() {
        for (size, bytes, decoded) in [
            (0, [0; 4], 0),
            (0x12345678, [0x78, 0x56, 0x34, 0x12], 0x12345678),
            (0x7fff_ffff, [255, 255, 255, 127], i32::MAX),
            (0x8000_0000, [0, 0, 0, 128], i32::MIN),
            (0xffff_ffff, [255; 4], -1),
            (0x1_0000_0000, [0; 4], 0),
            (0x1_0000_0001, [1, 0, 0, 0], 1),
            (u64::MAX, [255; 4], -1),
        ] {
            assert_eq!(encode_pool_count(size), bytes);
            for (last, capacity) in [(0, 6), (-1, 15), (i32::MAX, 0), (-2, 170)] {
                assert_eq!(
                    decode_pool_plan(bytes, last, capacity),
                    (decoded, reference(decoded, last, capacity))
                );
            }
        }
    }

    fn fits(value: i64) -> bool {
        (i32::MIN as i64..=i32::MAX as i64).contains(&value)
    }

    fn reference(count: i32, last: i32, capacity: i32) -> Option<PoolPlan> {
        if count == 0 {
            return Some(PoolPlan::Empty);
        }
        if capacity <= 0 {
            return None;
        }
        let (count, last, capacity) = (count as i64, last as i64, capacity as i64);
        let pages = last + 1;
        if !fits(pages) || pages == 0 {
            return None;
        }
        let old_capacity = count / pages;
        if !fits(old_capacity) {
            return None;
        }
        if old_capacity == capacity {
            return if count >= 0 {
                Some(PoolPlan::Unchanged)
            } else {
                None
            };
        }
        let new_last = count / capacity + 1;
        if !fits(new_last) {
            return None;
        }
        let slots = new_last * capacity;
        if !fits(slots) || slots < 0 {
            return None;
        }
        Some(PoolPlan::Repage {
            last: new_last as i32,
            slots: slots as i32,
        })
    }

    #[test]
    fn slot_thresholds() {
        for resolution in [i32::MIN, -1, 0, 1, 2, 3, 4, 5, 6, i32::MAX] {
            for wide in [false, true] {
                for zoom in [false, true] {
                    let expected = match (wide || resolution >= 5, resolution >= 2, zoom) {
                        (true, _, false) => 170,
                        (true, _, true) => 40,
                        (false, true, false) => 77,
                        (false, true, true) => 15,
                        (false, false, false) => 40,
                        (false, false, true) => 6,
                    };
                    assert_eq!(inventory_slots(resolution, wide, zoom), expected);
                }
            }
        }
    }

    #[test]
    fn historical_cases() {
        assert_eq!(plan_pool(0, i32::MAX, 0), Some(PoolPlan::Empty));
        assert_eq!(plan_pool(31, 1, 15), Some(PoolPlan::Unchanged));
        assert_eq!(
            plan_pool(30, 0, 15),
            Some(PoolPlan::Repage { last: 3, slots: 45 })
        );
        assert_eq!(
            plan_pool(-1, 0, 6),
            Some(PoolPlan::Repage { last: 1, slots: 6 })
        );
        assert_eq!(
            plan_pool(-6, 0, 6),
            Some(PoolPlan::Repage { last: 0, slots: 0 })
        );
        assert_eq!(plan_pool(-15, -2, 15), None);
        assert_eq!(plan_pool(i32::MIN, -2, 6), None);
        assert_eq!(plan_pool(1, -1, 6), None);
        assert_eq!(plan_pool(1, i32::MAX, 6), None);
        assert_eq!(plan_pool(i32::MAX, 0, 1), None);
        assert_eq!(plan_pool(i32::MAX, 0, 2), None);
        assert_eq!(plan_pool(i32::MAX, 0, i32::MAX), Some(PoolPlan::Unchanged));
        assert_eq!(
            plan_pool(i32::MAX - 1, 0, i32::MAX),
            Some(PoolPlan::Repage {
                last: 1,
                slots: i32::MAX
            })
        );
        assert_eq!(plan_pool(i32::MAX, -3, i32::MAX), None);
        assert_eq!(
            plan_pool(i32::MIN, 0, i32::MAX),
            Some(PoolPlan::Repage { last: 0, slots: 0 })
        );
    }

    #[test]
    fn integer_reference() {
        let values = [
            i32::MIN,
            i32::MIN + 1,
            -1000,
            -171,
            -170,
            -169,
            -78,
            -77,
            -76,
            -41,
            -40,
            -39,
            -16,
            -15,
            -14,
            -7,
            -6,
            -5,
            -3,
            -2,
            -1,
            0,
            1,
            2,
            3,
            5,
            6,
            7,
            14,
            15,
            16,
            39,
            40,
            41,
            76,
            77,
            78,
            169,
            170,
            171,
            1000,
            i32::MAX / 2,
            i32::MAX - 1,
            i32::MAX,
        ];
        for &count in &values {
            for &last in &values {
                for &capacity in &values {
                    assert_eq!(
                        plan_pool(count, last, capacity),
                        reference(count, last, capacity),
                        "count={count}, last={last}, capacity={capacity}"
                    );
                }
            }
        }
        for count in -20..=20 {
            for last in -20..=20 {
                for capacity in -2..=20 {
                    assert_eq!(
                        plan_pool(count, last, capacity),
                        reference(count, last, capacity),
                        "count={count}, last={last}, capacity={capacity}"
                    );
                }
            }
        }
    }
}
