//! Air raid and interrupt order in the native version 187 layout.

const SLOTS: u16 = 1_284;
const RAID: usize = 132;
const ORDER: usize = SLOTS as usize * 2;
const META: usize = 26;
const EXTENT: usize = RAID + ORDER + META;

/// Check wire IDs only. Resolving the order and filtering inactive soldiers
/// requires the *loaded* roster, not the one about to be replaced.
pub fn span_187(input: &[u8]) -> Option<usize> {
    let (raid, rest) = input.split_first_chunk::<RAID>()?;
    let (order, rest) = rest.split_first_chunk::<ORDER>()?;
    let meta = rest.first_chunk::<META>()?;
    let id = |bytes: &[u8], at: usize| u16::from_le_bytes([bytes[at], bytes[at + 1]]);
    let count = id(meta, 0);
    if count >= SLOTS || id(raid, 68) > SLOTS || [2, 4, 8].iter().any(|&at| id(meta, at) > SLOTS) {
        return None;
    }
    // Slot zero and the unused tail are not part of the one-based queue.
    // Unlike the four optional IDs, an occupied slot cannot contain NOBODY.
    (1..=usize::from(count))
        .all(|slot| id(order, 2 * slot) < SLOTS)
        .then_some(EXTENT)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn empty_queue_and_optional_ids() {
        let mut data = [0xff; 2727];
        data[2700..2702].fill(0);
        for at in [68, 2702, 2704, 2708] {
            data[at..at + 2].copy_from_slice(&1284u16.to_le_bytes());
        }
        assert_eq!(span_187(&data), Some(2726));
        for cut in 0..2726 {
            assert_eq!(span_187(&data[..cut]), None);
        }
        for at in [68, 2702, 2704, 2708] {
            data[at] += 1;
            assert_eq!(span_187(&data), None);
            data[at] -= 1;
        }
    }

    #[test]
    fn last_occupied_slot() {
        let mut data = [0; 2726];
        data[132..134].fill(0xff);
        data[2700..2702].copy_from_slice(&1283u16.to_le_bytes());
        data[2698..2700].copy_from_slice(&1283u16.to_le_bytes());
        assert_eq!(span_187(&data), Some(2726));
        data[2698] += 1;
        assert_eq!(span_187(&data), None);
        data[2700] -= 1;
        assert_eq!(span_187(&data), Some(2726));
        data[2698..2700].fill(0);
        data[2700] += 2;
        assert_eq!(span_187(&data), None);
    }
}
