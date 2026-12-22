//! Structural bounds for the saved mercenary profiles. Does not read the save or allocate.
#![forbid(unsafe_code)]

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Layout {
    prefix: usize,
    // None if there is no reachable inventory count.
    suffix: Option<usize>,
}

pub fn layout(version: u32) -> Option<Layout> {
    let before = match version {
        ..=101 => {
            return Some(Layout {
                prefix: 716,
                suffix: None,
            })
        }
        102..=110 => {
            return Some(Layout {
                prefix: 724,
                suffix: None,
            })
        }
        111..=112 => 713,
        113..=140 => 740,
        141..=184 => 920,
        185..=187 => 924,
        _ => return None,
    };
    let background = match version {
        ..145 => 0,
        145 => 1,
        _ => 2,
    };
    let columns = usize::from(super::opinion_columns(version));
    let after = 104
        + background
        + usize::from(version >= 151)
        + 255 * (4 * columns + usize::from(columns >= 5))
        + 4 * usize::from(version >= 173)
        + 4 * usize::from(version >= 180)
        + 11 * usize::from(version >= 184);
    Some(Layout {
        prefix: before,
        suffix: Some(after),
    })
}

impl Layout {
    /// Legacy: complete record. 102–110: fixed part reached before rejection.
    /// Otherwise the byte offset of the signed inventory count.
    pub fn prefix(self) -> usize {
        self.prefix
    }

    pub fn span(self, available: usize, count: i32) -> Option<usize> {
        let length = if let Some(after) = self.suffix {
            let items = usize::try_from(count).ok()?.checked_mul(12)?;
            self.prefix
                .checked_add(4)?
                .checked_add(items)?
                .checked_add(after)?
        } else {
            self.prefix
        };
        (length <= available).then_some(length)
    }
}

/// Shared prefix of the mercenary profile and soldier checksum equations.
pub(super) fn stat_checksum(fields: [i8; 10]) -> u32 {
    let mut sum = 1_u32;
    for pair in fields.chunks_exact(2) {
        sum = sum
            .wrapping_add((i32::from(pair[0]) + 1) as u32)
            .wrapping_mul((i32::from(pair[1]) + 1) as u32);
    }
    sum
}

/// Original wrapping profile checksum, for one exact Linux 187 wire record.
/// The 32-bit inventory status and all bytes following the items are excluded.
pub fn checksum_187(record: &[u8]) -> Option<u32> {
    let shape = layout(187)?;
    let items = record.get(shape.prefix()..)?;
    let count = i32::from_le_bytes(items.get(..4)?.try_into().ok()?);
    if shape.span(record.len(), count)? != record.len() {
        return None;
    }

    // Signed one-byte statistics in GetChecksum order, not declaration order.
    let fields = [402, 377, 463, 403, 376, 449, 341, 469, 436, 448];
    let mut sum = stat_checksum(fields.map(|i| record[i] as i8));
    let mut rows = items[4..].chunks_exact(12);
    for _ in 0..count {
        let row = super::inventory::profile_item(rows.next()?.try_into().ok()?);
        sum = sum
            .wrapping_add(row.item as u32)
            .wrapping_add(row.number as u32);
    }
    Some(sum)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn original_profile_sum_requires_exact_extent_and_ignores_status() {
        let mut bytes = vec![0; 7441];
        assert_eq!(checksum_187(&bytes[..7429]), Some(6));
        assert_eq!(checksum_187(&bytes), None);
        bytes[924..928].copy_from_slice(&1_i32.to_le_bytes());
        for n in 0..bytes.len() {
            assert_eq!(checksum_187(&bytes[..n]), None);
        }
        bytes[448] = 255;
        bytes[928..932].copy_from_slice(&i32::MIN.to_le_bytes());
        bytes[932..936].copy_from_slice(&42_i32.to_le_bytes());
        bytes[936..940].copy_from_slice(&i32::MAX.to_le_bytes());
        assert_eq!(checksum_187(&bytes), Some(u32::MAX));
        bytes[924..928].copy_from_slice(&(-1_i32).to_le_bytes());
        assert_eq!(checksum_187(&bytes), None);
    }

    #[test]
    fn prefix_and_suffix_follow_the_buffer_reader() {
        for version in 0..=187 {
            let shape = layout(version).unwrap();
            // Measured end positions at the count and after an empty inventory.
            let prefix = match version {
                0..=101 => 716,
                102..=110 => 724,
                111..=112 => 713,
                113..=140 => 740,
                141..=184 => 920,
                _ => 924,
            };
            let end = match version {
                0..=110 => prefix,
                111..=112 => 821,
                113..=140 => 848,
                141..=144 => 1028,
                145 => 1029,
                146..=150 => 1030,
                151..=155 => 1031,
                156 => 4091,
                157..=162 => 6386,
                163..=172 => 7406,
                173..=179 => 7410,
                180..=183 => 7414,
                184 => 7425,
                _ => 7429,
            };
            assert_eq!(shape.prefix(), prefix);
            for count in [0, 1, 55, 257, 65537] {
                let size = end
                    + if version >= 111 {
                        count as usize * 12
                    } else {
                        0
                    };
                assert_eq!(shape.span(size - 1, count), None);
                assert_eq!(shape.span(size, count), Some(size));
                assert_eq!(shape.span(usize::MAX, count), Some(size));
            }
        }
        for version in [188, 0x100bb, u32::MAX] {
            assert_eq!(layout(version), None);
        }
    }

    #[test]
    fn checked_extent_rejects_bad_counts_and_insufficient_room() {
        for version in 111..=187 {
            let shape = layout(version).unwrap();
            for count in [i32::MIN, -1] {
                assert_eq!(shape.span(usize::MAX, count), None);
            }
            assert_eq!(shape.span(i32::MAX as usize, i32::MAX), None);
            let n = shape.span(usize::MAX, 0).unwrap();
            let largest = (i32::MAX as usize - n) / 12;
            assert_eq!(
                shape.span(i32::MAX as usize, largest as i32),
                Some(n + largest * 12)
            );
            assert_eq!(shape.span(i32::MAX as usize, largest as i32 + 1), None);
        }
    }
}
