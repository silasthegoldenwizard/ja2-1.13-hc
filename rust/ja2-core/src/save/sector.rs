pub fn encode(count: u32) -> [u8; 4] {
    count.to_le_bytes()
}

pub fn decode(bytes: [u8; 4]) -> u32 {
    u32::from_le_bytes(bytes)
}

pub fn index(x: i16, y: i16, z: u8) -> Option<i16> {
    if (1..=16).contains(&x) && (1..=16).contains(&y) && z <= 3 {
        Some((y - 1) * 16 + (x - 1))
    } else {
        None
    }
}

pub fn search(x: i16, y: i16, narrow: bool) -> Option<(u8, u8)> {
    if narrow {
        Some((x.to_le_bytes()[0], y.to_le_bytes()[0]))
    } else {
        Some((u8::try_from(x).ok()?, u8::try_from(y).ok()?))
    }
}

pub fn flags(flags: u32, mask: u32) -> (u32, u32, bool) {
    (flags | mask, flags & !mask, flags & mask != 0)
}

pub fn visit(previous: u8) -> (u8, bool) {
    let total = previous.wrapping_add(1);
    (total, total == 4)
}

/// First remaining map file in save order, not numeric flag order. The
/// caller supplies fresh flags after each transfer, skipping earlier kinds.
pub fn next_file(flags: u32, first: u32) -> Option<u32> {
    if first >= 10 {
        return None;
    }
    let ordered = (flags >> 28) | ((flags >> 20) & 0xf0) | ((flags >> 12) & 0x300);
    let remaining = ordered & (u32::MAX << first);
    (remaining != 0).then(|| remaining.trailing_zeros())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn map_files_in_transfer_order() {
        let bits = [28, 29, 30, 31, 24, 25, 26, 27, 20, 21];
        for subset in 0..1024 {
            let mut flags = 0x00cf_ffffu32;
            for (index, bit) in bits.iter().enumerate() {
                if subset & (1 << index) != 0 {
                    flags |= 1 << bit;
                }
            }
            for first in (0..=11).chain([31, 32, 256, u32::MAX]) {
                let expected = (first..10).find(|i| subset & (1 << i) != 0);
                assert_eq!(next_file(flags, first), expected);
            }
        }
    }

    #[test]
    fn count_uses_little_endian_order() {
        for (count, bytes) in [
            (0, [0; 4]),
            (0x1234_5678, [0x78, 0x56, 0x34, 0x12]),
            (u32::MAX, [0xff; 4]),
        ] {
            assert_eq!(encode(count), bytes);
            assert_eq!(decode(bytes), count);
        }
    }

    #[test]
    fn index_is_row_major_on_every_valid_layer() {
        for z in 0..=3 {
            for y in 1..=16 {
                for x in 1..=16 {
                    assert_eq!(index(x, y, z), Some((y - 1) * 16 + x - 1));
                }
            }
        }
        for bad in [i16::MIN, 0, 17, i16::MAX] {
            assert_eq!(index(bad, 1, 0), None);
            assert_eq!(index(1, bad, 0), None);
        }
        for z in [4, u8::MAX] {
            assert_eq!(index(1, 1, z), None);
        }
    }

    #[test]
    fn search_checks_or_truncates_each_coordinate() {
        for narrow in [false, true] {
            assert_eq!(search(0, 255, narrow), Some((0, 255)));
        }
        for (input, low) in [(i16::MIN, 0), (-1, 255), (256, 0), (i16::MAX, 255)] {
            assert_eq!(search(input, 42, false), None);
            assert_eq!(search(42, input, false), None);
            assert_eq!(search(input, 42, true), Some((low, 42)));
            assert_eq!(search(42, input, true), Some((42, low)));
        }
    }

    #[test]
    fn flags_report_any_overlap_before_updates() {
        assert_eq!(flags(0b1010, 0b1100), (0b1110, 0b0010, true));
        assert_eq!(flags(0b0010, 0b0100), (0b0110, 0b0010, false));
        assert_eq!(flags(u32::MAX, 0), (u32::MAX, u32::MAX, false));
        assert_eq!(flags(u32::MAX, u32::MAX), (u32::MAX, 0, true));
    }

    #[test]
    fn visit_wraps_and_only_the_fourth_visit_has_activity() {
        for previous in u8::MIN..u8::MAX {
            assert_eq!(visit(previous), (previous + 1, previous == 3));
        }
        assert_eq!(visit(u8::MAX), (0, false));
    }
}
