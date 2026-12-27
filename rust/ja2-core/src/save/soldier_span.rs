//! Read-only structural check of version 187, Linux x86-64. The real reader still
//! validates checksums, creates soldiers and owns the inventory and the route.
use super::object_span::{Reader, Rules, ITEMS};
use super::{inventory::NestedList, soldier_keys, soldier_path_count};

const SLOTS: usize = 1_284;
const SOLDIER_PREFIX: usize = 1_916;
// AI, flags, change times, counters, drugs, statistics and tactical pathing.
const SOLDIER_TAIL: usize = 3_103;
const WAYPOINT: usize = 32;
const KEY: usize = 2;

impl Reader<'_> {
    fn soldier(&mut self) -> Option<()> {
        self.take(SOLDIER_PREFIX)?;
        for _ in 0..self.count(NestedList::Inventory)? {
            self.object(1)?;
            self.take(8)?; // New-item and cycle counters.
        }
        self.take(SOLDIER_TAIL)?;
        let count = usize::try_from(soldier_path_count(self.word()?)).ok()?;
        self.take(count.checked_mul(WAYPOINT)?)?;
        let keys = soldier_keys(187, self.take(1)?[0]);
        self.take(usize::from(keys) * KEY)?;
        Some(())
    }
}

/// Bytes occupied by all slots, excluding later sections. The caller selects
/// the verified layout and supplies the current mod's LBE class membership.
pub fn span_187(input: &[u8], lbe_classes: &[u8]) -> Option<usize> {
    if input.len() < SLOTS || lbe_classes.len() != ITEMS {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes: lbe_classes,
        rules: Rules::Soldier,
    };
    for _ in 0..SLOTS {
        if reader.take(1)?[0] != 0 {
            reader.soldier()?;
        }
    }
    Some(input.len() - reader.rest.len())
}

/// Actual checks attempted, including the first failing target or body.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CheckedTable {
    pub length: usize,
    pub targets: u16,
    pub bodies: u16,
}

/// Fully checked table prefix. Target validation precedes each body visit.
/// Structural legacy measurements remain in `span_187` with boolean classes.
pub fn checked_187(input: &[u8], classes: &[u8]) -> CheckedTable {
    let mut result = CheckedTable::default();
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Standalone,
    };
    let length = (|| {
        if classes.len() != ITEMS {
            return None;
        }
        for _ in 0..SLOTS {
            if reader.take(1)?[0] == 0 {
                continue;
            }
            let raw = reader.rest.get(..2)?;
            result.targets += 1;
            SoldierSlot::from_target_187(u16::from_le_bytes([raw[0], raw[1]]))?;
            result.bodies += 1;
            let bytes = body_187(reader.rest, classes)?;
            reader.take(bytes)?;
            let count = usize::try_from(soldier_path_count(reader.word()?)).ok()?;
            reader.take(count.checked_mul(WAYPOINT)?)?;
            let keys = soldier_keys(187, reader.take(1)?[0]);
            reader.take(usize::from(keys) * KEY)?;
        }
        Some(input.len() - reader.rest.len())
    })();
    result.length = length.unwrap_or(0);
    result
}

/// Span of one active soldier from its POD through tactical pathing. The
/// route, keys and following slots are outside this checksum and may follow.
pub fn body_187(input: &[u8], classes: &[u8]) -> Option<usize> {
    if classes.len() != ITEMS {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Standalone,
    };
    let pod = reader.take(SOLDIER_PREFIX)?;
    let saved = u32::from_le_bytes(pod[1528..1532].try_into().ok()?);
    let mut sum = u32::from(pod[1197]) + 1; // ubProfile, including NO_PROFILE
    for _ in 0..reader.count(NestedList::Inventory)? {
        let head = reader.rest.get(..3)?;
        reader.object(1)?;
        reader.take(8)?;
        // Only top-level item IDs and stack sizes enter GetChecksum.
        let item = u16::from_le_bytes([head[0], head[1]]);
        sum = sum
            .wrapping_add(u32::from(item))
            .wrapping_add(u32::from(head[2]));
    }
    let tail = reader.take(SOLDIER_TAIL)?;
    let stats = &tail[2968..];
    let values = [1, 2, 4, 5, 3, 8, 11, 9, 10, 0].map(|i| stats[i] as i8);
    sum = sum.wrapping_add(super::profile_span::stat_checksum(values));
    (saved == sum).then_some(input.len() - reader.rest.len())
}

/// Destination in the soldier array, not a profile, persistent identity or
/// reference to an occupant. The saved source slot may differ from this one.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SoldierSlot(u16);

impl SoldierSlot {
    /// A Linux 187 active record must name a real destination, never NOBODY.
    pub fn from_target_187(raw: u16) -> Option<Self> {
        (usize::from(raw) < SLOTS).then_some(Self(raw))
    }

    pub fn index(self) -> u16 {
        self.0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn word(bytes: &mut Vec<u8>, value: i32) {
        bytes.extend(value.to_le_bytes());
    }

    fn stack(bytes: &mut Vec<u8>, item: u8, number: u8, children: i32) {
        bytes.extend([item, 0, number, 0, 0]);
        word(bytes, 1);
        let pos = bytes.len();
        bytes.extend([0; 48]);
        bytes[pos + 2] = 255;
        word(bytes, children);
    }

    fn soldier(bytes: &mut Vec<u8>, object: &[u8], route: u32, keys: bool) {
        bytes.push(255);
        bytes.extend([0; 1916]);
        word(bytes, i32::from(!object.is_empty()));
        if !object.is_empty() {
            bytes.extend(object);
            bytes.extend([0; 8]);
        }
        bytes.extend([0; 3103]);
        bytes.extend(route.to_le_bytes());
        for _ in 0..route {
            bytes.extend([0xa5; 32]);
        }
        bytes.push(if keys { 128 } else { 0 });
        if keys {
            bytes.extend([7; 510]);
        }
    }

    #[test]
    fn checked_short_input_preserves_reference_visits() {
        // SaveSpan187::soldiers reads active, then soldier reads the full u16
        // target before attempting the body, even if the table is truncated.
        for short in [&[1][..], &[1, 0][..]] {
            assert_eq!(checked_187(short, &[0; ITEMS]), CheckedTable::default());
        }
        assert_eq!(
            checked_187(&[1, 0, 0], &[0; ITEMS]),
            CheckedTable {
                length: 0,
                targets: 1,
                bodies: 1
            }
        );
    }

    #[test]
    fn checked_table_short_circuits_and_recovers() {
        let classes = [0; ITEMS];
        let mut good = Vec::new();
        let mut offsets = Vec::new();
        for slot in 0..SLOTS {
            if [0, 642, 1283].contains(&slot) {
                offsets.push(good.len() + 1);
                soldier(&mut good, &[], 0, false);
                let offset = *offsets.last().unwrap();
                good[offset..offset + 2].copy_from_slice(&(slot as u16).to_le_bytes());
                good[offset + 1528..offset + 1532].copy_from_slice(&7_u32.to_le_bytes());
            } else {
                good.push(0);
            }
        }
        let expected = CheckedTable {
            length: good.len(),
            targets: 3,
            bodies: 3,
        };
        assert_eq!(checked_187(&good, &classes), expected);
        for (i, &offset) in offsets.iter().enumerate() {
            let visits = (i + 1) as u16;
            let mut bad = good.clone();
            bad[offset + 1528] ^= 1;
            assert_eq!(
                checked_187(&bad, &classes),
                CheckedTable {
                    length: 0,
                    targets: visits,
                    bodies: visits
                }
            );
            bad[offset..offset + 2].copy_from_slice(&1284_u16.to_le_bytes());
            assert_eq!(
                checked_187(&bad, &classes),
                CheckedTable {
                    length: 0,
                    targets: visits,
                    bodies: visits - 1
                }
            );
            assert_eq!(checked_187(&good, &classes), expected);
        }
        for cut in 0..good.len() {
            let answer = checked_187(&good[..cut], &classes);
            let visits = offsets.iter().filter(|&&offset| cut >= offset + 2).count() as u16;
            assert_eq!(
                answer,
                CheckedTable {
                    length: 0,
                    targets: visits,
                    bodies: visits
                },
                "cut {cut}"
            );
        }
        assert_eq!(checked_187(&good, &classes), expected);
    }

    #[test]
    fn target_is_a_full_width_array_index() {
        for raw in 0..=u16::MAX {
            let target = SoldierSlot::from_target_187(raw);
            assert_eq!(target.map(SoldierSlot::index), (raw <= 1283).then_some(raw));
        }
    }

    #[test]
    fn active_body_requires_exact_statistics_but_not_the_route() {
        let classes = [0; ITEMS];
        let mut data = vec![0; SOLDIER_PREFIX + 4 + SOLDIER_TAIL + 1];
        data[1197] = 255;
        data[1528..1532].copy_from_slice(&262_u32.to_le_bytes());
        let n = data.len() - 1;
        for cut in 0..n {
            assert_eq!(body_187(&data[..cut], &classes), None);
        }
        assert_eq!(body_187(&data[..n], &classes), Some(n));
        assert_eq!(body_187(&data, &classes), Some(n));
        assert_eq!(body_187(&data, &classes[1..]), None);
        data[SOLDIER_PREFIX + 4 + 2968] = 255;
        assert_eq!(body_187(&data, &classes), None);
        data[1528..1532].copy_from_slice(&256_u32.to_le_bytes());
        assert_eq!(body_187(&data, &classes), Some(n));
    }

    #[test]
    fn current_table_extent_and_retries() {
        let mut classes = [0; ITEMS];
        classes[7] = 1;
        let mut data = vec![0; SLOTS];
        assert_eq!(span_187(&data, &classes), Some(1284));
        assert_eq!(span_187(&data, &classes[..ITEMS - 1]), None);
        data.clear();
        soldier(&mut data, &[], 0, false);
        data.extend([0; 1282]);
        let mut bag = vec![];
        stack(&mut bag, 7, 1, 1);
        stack(&mut bag, 7, 0, 0); // beyond the declared number, not an LBE
        bag.extend([0; 20]);
        word(&mut bag, 1);
        stack(&mut bag, 9, 1, 0); // same marker, different class
        soldier(&mut data, &bag, 3, true);
        let len = data.len();
        for end in 0..len {
            assert_eq!(span_187(&data[..end], &classes), None, "end {end}");
        }
        assert_eq!(span_187(&data, &classes), Some(len));
        data.extend([0xff; 8]);
        assert_eq!(span_187(&data, &classes), Some(len));
    }

    #[test]
    fn current_table_limits() {
        let classes = [0; ITEMS];
        for depth in [1, 64, 65] {
            let mut item = vec![];
            for i in 1..=depth {
                stack(&mut item, 0, 0, i32::from(i != depth));
            }
            let mut data = vec![0; SLOTS - 1];
            soldier(&mut data, &item, 0, false);
            assert_eq!(
                span_187(&data, &classes),
                (depth <= 64).then_some(data.len())
            );
            let path = data.len() - 5;
            data[path..path + 4].fill(255);
            assert_eq!(span_187(&data, &classes), None);
        }
        for bad in [-1, 56, i32::MAX] {
            let mut data = vec![0; SLOTS - 1];
            soldier(&mut data, &[], 0, false);
            data[3200..3204].copy_from_slice(&bad.to_le_bytes());
            assert_eq!(span_187(&data, &classes), None);
        }
    }
}
