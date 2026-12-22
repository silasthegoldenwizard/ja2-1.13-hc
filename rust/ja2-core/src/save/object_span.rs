//! Shared read-only object traversal for version 187, native Linux layout.
use super::{dealer_status_count, inventory::NestedList};

pub(super) const ITEMS: usize = 16_001;
const MAX_DEPTH: u8 = 64;
const ACTION_ITEM: u16 = 234;
const BLOW_UP: u8 = 3;

#[derive(Clone, Copy)]
pub(super) enum Rules {
    Soldier,
    Dealer(u32),
    Standalone,
}

pub(super) struct Reader<'a> {
    pub(super) rest: &'a [u8],
    // One byte per item, not an engine pointer or a stored object flag.
    pub(super) classes: &'a [u8],
    pub(super) rules: Rules,
}

impl<'a> Reader<'a> {
    pub(super) fn take(&mut self, len: usize) -> Option<&'a [u8]> {
        let (bytes, rest) = self.rest.split_at_checked(len)?;
        self.rest = rest;
        Some(bytes)
    }

    pub(super) fn word(&mut self) -> Option<[u8; 4]> {
        self.take(4)?.try_into().ok()
    }

    pub(super) fn count(&mut self, list: NestedList) -> Option<usize> {
        let n = i32::from_le_bytes(self.word()?);
        let needed = usize::try_from(list.minimum_bytes(n)?).ok()?;
        (needed <= self.rest.len()).then_some(n as usize)
    }

    pub(super) fn object(&mut self, depth: u8) -> Option<()> {
        if depth > MAX_DEPTH {
            return None;
        }
        let prefix = self.take(5)?;
        let item = u16::from_le_bytes([prefix[0], prefix[1]]);
        let number = prefix[2];
        let class = *self.classes.get(usize::from(item))?;
        if let Rules::Dealer(limit) = self.rules {
            if depth == 1 {
                DealerItemId::from_saved(item, number, limit)?;
            }
        }
        let gear = item != 0
            && match self.rules {
                Rules::Soldier => class != 0,
                Rules::Dealer(_) | Rules::Standalone => class & 1 != 0,
            };
        for index in 0..self.count(NestedList::Object { item, number })? {
            let data = self.take(48)?;
            if !matches!(self.rules, Rules::Soldier) {
                let invalid =
                    |i: usize| usize::from(u16::from_le_bytes([data[i], data[i + 1]])) >= ITEMS;
                if (class & 2 != 0 && invalid(6))
                    || (item == ACTION_ITEM && data[10] == BLOW_UP && invalid(4))
                {
                    return None;
                }
            }
            let active = data[2] == 0xff && gear && index < usize::from(number);
            for _ in 0..self.count(NestedList::Attachments)? {
                self.object(depth + 1)?;
            }
            // IsActiveLBE is evaluated per stack element, after its attachments.
            if active {
                let node = self.take(20)?;
                let id = i32::from_le_bytes(node[12..16].try_into().ok()?);
                let children = self.count(NestedList::Lbe)?;
                if !(0..i32::MAX).contains(&id) {
                    return None;
                }
                for _ in 0..children {
                    self.object(depth + 1)?;
                }
            }
        }
        Some(())
    }
}
/// Index in the current item definitions, not an inventory position or an
/// instance ID. A dealer must have at least one object of this definition.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DealerItemId(u16);

impl DealerItemId {
    pub fn from_saved(item: u16, number: u8, limit: u32) -> Option<Self> {
        (item != 0 && number != 0 && usize::from(item) < ITEMS && u32::from(item) < limit)
            .then_some(Self(item))
    }
}

/// The stored condition is signed. Ammo replaces all 16 bits with the
/// first stack entry's shot count, even for values above i16::MAX.
pub fn dealer_condition(stored: i16, ammo: Option<u16>) -> i16 {
    ammo.map_or(stored, |shots| i16::from_le_bytes(shots.to_le_bytes()))
}

/// Returns the extent up to general game information. Each class byte has
/// bit 0 for LBE and bit 1 for guns/launchers, from the active item table.
pub fn dealer_span_187(input: &[u8], classes: &[u8], item_limit: u32) -> Option<usize> {
    if classes.len() != ITEMS {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Dealer(item_limit),
    };
    let slots = usize::from(dealer_status_count(187));
    let dealers = usize::try_from(i32::from_le_bytes(reader.word()?)).ok()?;
    if dealers > slots {
        return None;
    }
    // The signed count bounds the lists, not the status array.
    reader.take(slots * 48_020)?;
    for _ in 0..dealers {
        let count = usize::try_from(i32::from_le_bytes(reader.word()?)).ok()?;
        if count > reader.rest.len() / 17 {
            return None;
        }
        for _ in 0..count {
            reader.take(17)?;
            reader.object(1)?;
        }
    }
    Some(input.len() - reader.rest.len())
}

/// The save contains a dense prefix. Restored slots get their position as
/// their runtime ID, never the ID or renderer pointers from the writer.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PhysicsStep {
    Read(u8),
    Publish,
}

pub fn physics_step(count: u32, ready: u32) -> Option<PhysicsStep> {
    if count > 50 || ready > count {
        None
    } else if ready == count {
        Some(PhysicsStep::Publish)
    } else {
        Some(PhysicsStep::Read(ready as u8))
    }
}

/// Measure the two tables up to, but not including, air raid information.
/// The class bits are the same as for dealers, without the dealer item limit.
pub fn flight_span_187(input: &[u8], classes: &[u8]) -> Option<usize> {
    if classes.len() != ITEMS {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Standalone,
    };
    const NOBODY: u16 = 1_284;
    let shots = u32::from_le_bytes(reader.word()?);
    if shots > 1_000 {
        return None;
    }
    for _ in 0..shots {
        let shot = reader.take(672)?;
        let firer = u16::from_le_bytes([shot[484], shot[485]]);
        let target = u16::from_le_bytes([shot[486], shot[487]]);
        let ammo = u16::from_le_bytes([shot[496], shot[497]]);
        if firer > NOBODY || target > NOBODY || usize::from(ammo) >= ITEMS {
            return None;
        }
    }
    let objects = u32::from_le_bytes(reader.word()?);
    physics_step(objects, 0)?;
    for _ in 0..objects {
        reader.take(243)?;
        reader.object(1)?;
    }
    Some(input.len() - reader.rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn physics_dense_prefix() {
        for count in 0..=50 {
            for i in 0..count {
                assert_eq!(physics_step(count, i), Some(PhysicsStep::Read(i as u8)));
            }
            assert_eq!(physics_step(count, count), Some(PhysicsStep::Publish));
            assert_eq!(physics_step(count, count + 1), None);
        }
        assert_eq!(physics_step(51, 0), None);
        assert_eq!(physics_step(u32::MAX, u32::MAX), None);
    }

    #[test]
    fn dealer_main_item() {
        let id = DealerItemId::from_saved;
        assert_eq!(id(16000, 255, 16001), Some(DealerItemId(16000)));
        for (i, n, limit) in [
            (0, 1, 1),
            (1, 0, 2),
            (1, 1, 1),
            (16001, 1, u32::MAX),
            (65535, 1, 0),
        ] {
            assert_eq!(id(i, n, limit), None);
        }
        for n in 0..=u16::MAX {
            assert_eq!(dealer_condition(n as i16, None), n as i16);
            assert_eq!(dealer_condition(-70, Some(n)), n as i16);
        }
    }

    #[test]
    fn physics_allows_empty_items_but_validates_ammunition() {
        let mut classes = [0; ITEMS];
        classes[16000] = 2;
        let mut data = vec![0; 8 + 243 + 9];
        data[4] = 1;
        assert_eq!(flight_span_187(&data, &classes), Some(260));
        data[251..253].copy_from_slice(&16000u16.to_le_bytes());
        data[253] = 1;
        data[256] = 1;
        data.extend([0; 52]);
        data[266..268].copy_from_slice(&16000u16.to_le_bytes());
        assert_eq!(flight_span_187(&data, &classes), Some(312));
        for cut in 0..312 {
            assert_eq!(flight_span_187(&data[..cut], &classes), None);
        }
        data[266] += 1;
        assert_eq!(flight_span_187(&data, &classes), None);
    }

    #[test]
    fn shot_references_and_next_block() {
        let classes = [0; ITEMS];
        let mut data = [0; 681];
        data[0] = 1;
        data[488..490].copy_from_slice(&1284u16.to_le_bytes());
        data[490..492].copy_from_slice(&1284u16.to_le_bytes());
        data[500..502].copy_from_slice(&16000u16.to_le_bytes());
        assert_eq!(flight_span_187(&data, &classes), Some(680));
        for off in [488, 490, 500] {
            data[off] += 1;
            assert_eq!(flight_span_187(&data, &classes), None);
            data[off] -= 1;
        }
    }

    const PREFIX: usize = 4 + 80 * 48_020;

    fn record(b: &mut Vec<u8>, item: u16, children: i32) -> usize {
        b.extend(item.to_le_bytes());
        b.extend([1, 0, 0]);
        b.extend(1_i32.to_le_bytes());
        let start = b.len();
        b.extend([0; 48]);
        b.extend(children.to_le_bytes());
        start
    }

    #[test]
    fn complete_status_even_without_lists() {
        let mut b = vec![0; PREFIX + 320];
        let c = [0; ITEMS];
        let read = |s: &[u8]| dealer_span_187(s, &c, 0);
        assert_eq!(read(&b[..PREFIX - 1]), None);
        assert_eq!(read(&b), Some(PREFIX));
        for lists in [-1_i32, 1, 79, 80, 81, i32::MAX] {
            b[..4].copy_from_slice(&lists.to_le_bytes());
            assert_eq!(
                read(&b),
                (1..=80)
                    .contains(&lists)
                    .then(|| PREFIX + lists as usize * 4)
            );
        }
        assert_eq!(dealer_span_187(&b, &c[..ITEMS - 1], 0), None);
    }
    #[test]
    fn nested_references_and_active_bag() {
        let mut b = vec![0; PREFIX];
        b[0] = 1;
        b.extend(1_i32.to_le_bytes());
        b.extend([0; 17]);
        let bag = record(&mut b, 1, 1);
        b[bag + 2] = 255;
        let gun = record(&mut b, 16_000, 0);
        b.extend([0; 20]);
        b.extend(1_i32.to_le_bytes());
        let action = record(&mut b, 234, 0);
        let mut c = [0; ITEMS];
        c[1] = 1;
        c[16_000] = 2;
        let read = |s: &[u8]| dealer_span_187(s, &c, 2);
        let full = Some(b.len());
        for n in PREFIX..b.len() {
            assert_eq!(read(&b[..n]), None);
        }
        assert_eq!(read(&b), full);
        assert_eq!(dealer_span_187(&b, &c, 1), None);
        b[gun + 6..gun + 8].copy_from_slice(&16_001_u16.to_le_bytes());
        assert_eq!(read(&b), None);
        b[gun + 6..gun + 8].copy_from_slice(&16_000_u16.to_le_bytes());
        b[action + 4..action + 6].fill(255);
        assert_eq!(read(&b), full);
        b[action + 10] = 3;
        assert_eq!(read(&b), None);
        b[action + 4..action + 6].fill(0);
        assert_eq!(read(&b), full);
    }
}
