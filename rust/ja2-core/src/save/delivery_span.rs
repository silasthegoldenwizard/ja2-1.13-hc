//! Vehicle groups through Bobby Ray orders in the native version 187 layout.
use super::{
    object_span::{Reader, Rules, ITEMS},
    vehicle,
};

const LEAVE_SLOTS: usize = 260;

/// Fields in the fixed list of items left behind by departing mercs.
pub enum LeaveField {
    Presence,
    Count,
    Owner,
}

#[derive(Debug, PartialEq, Eq)]
pub enum LeaveAction {
    Skip,
    ReadCount,
    ReadItems,
    StoreOwner,
}

/// Shared by the 187 preflight and the list reader, including old objects.
/// A profile is a saved index, not a soldier reference. NO_PROFILE (200)
/// is valid. An absent list has no count word at all.
pub fn leave_action(field: LeaveField, value: u32) -> Option<LeaveAction> {
    use LeaveAction::*;
    use LeaveField::*;
    match (field, value) {
        (Presence, 0) => Some(Skip),
        (Presence, 1) => Some(ReadCount),
        (Count, 1..=1000) => Some(ReadItems),
        (Owner, 0..=254) => Some(StoreOwner),
        _ => None,
    }
}

/// Body only, excluding the signed count word. Zero orders clears an old list.
pub fn order_bytes(count: i32) -> Option<usize> {
    usize::try_from(count).ok()?.checked_mul(824)
}

/// Active prefix of a fixed-width table. Even inactive rows are on disk.
/// The configured slot count is wider than the saved prefix length.
pub fn renewal_count(slots: u16, capacity: usize, active: u8) -> Option<u8> {
    (usize::from(slots) <= capacity && u16::from(active) <= slots).then_some(active)
}

/// The configured contract table can be shorter than the fixed leave list.
/// The postal service header belongs to the next section.
pub fn span_187(input: &[u8], classes: &[u8], slots: u16, capacity: usize) -> Option<usize> {
    if classes.len() != ITEMS {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Standalone,
    };
    reader.take(usize::from(vehicle::groups(false).stored))?;
    reader.take(usize::from(slots) * 4)?;
    renewal_count(slots, capacity, reader.take(1)?[0])?;
    for _ in 0..LEAVE_SLOTS {
        match leave_action(LeaveField::Presence, reader.take(1)?[0].into())? {
            LeaveAction::Skip => continue,
            LeaveAction::ReadCount => (),
            _ => return None,
        }
        let count = u32::from_le_bytes(reader.word()?);
        leave_action(LeaveField::Count, count)?;
        for _ in 0..count {
            reader.object(1)?;
        }
    }
    for _ in 0..LEAVE_SLOTS {
        leave_action(LeaveField::Owner, u32::from_le_bytes(reader.word()?))?;
    }
    let orders = i32::from_le_bytes(reader.word()?);
    reader.take(order_bytes(orders)?)?;
    Some(input.len() - reader.rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn renewal_prefix_respects_both_table_bounds() {
        for slots in [0, 1, 4, 254, 255, 256, 260, 261, u16::MAX] {
            for capacity in [0, 4, 255, 260, usize::MAX] {
                for active in 0..=u8::MAX {
                    let valid =
                        usize::from(active) <= usize::from(slots) && usize::from(slots) <= capacity;
                    assert_eq!(
                        renewal_count(slots, capacity, active),
                        valid.then_some(active)
                    );
                }
            }
        }
    }

    #[test]
    fn order_body_without_header() {
        for n in [
            i32::MIN,
            -1,
            0,
            1,
            2,
            255,
            65536,
            5_212_338,
            5_212_339,
            i32::MAX,
        ] {
            assert_eq!(order_bytes(n), usize::try_from(i64::from(n) * 824).ok());
        }
    }

    #[test]
    fn leave_fields_are_not_interchangeable() {
        use LeaveAction::*;
        use LeaveField::*;
        for n in (0..=1001).chain([65535, 65536, u32::MAX]) {
            assert_eq!(
                leave_action(Presence, n),
                [Skip, ReadCount].into_iter().nth(n as usize)
            );
            assert_eq!(
                leave_action(Count, n),
                (n > 0 && n <= 1000).then_some(ReadItems)
            );
            assert_eq!(leave_action(Owner, n), (n < 255).then_some(StoreOwner));
        }
    }

    #[test]
    fn one_contract_and_last_leave_slot() {
        let mut data = vec![0; 15 + 260 + 4 + 9 + 1040 + 4 + 824];
        data[14] = 1;
        data[274] = 1;
        data[275] = 1;
        data[1324] = 254;
        data[1328] = 1;
        let flags = [0; ITEMS];
        assert_eq!(span_187(&data, &flags, 1, 1), Some(data.len()));
        assert_eq!(span_187(&data, &flags, 1, 0), None);
        for i in [14, 274, 275, 1324, 1328] {
            let old = data[i];
            data[i] = 255;
            assert_eq!(span_187(&data, &flags, 1, 260), None);
            data[i] = old;
        }
    }

    #[test]
    fn signed_orders_and_trailing_bytes() {
        let mut data = [0; 1316];
        let flags = [0; ITEMS];
        assert_eq!(span_187(&data, &flags, 0, 0), Some(1315));
        for n in [-1, 1, i32::MAX] {
            data[1311..1315].copy_from_slice(&n.to_le_bytes());
            assert_eq!(span_187(&data, &flags, 0, 0), None);
        }
    }
}
