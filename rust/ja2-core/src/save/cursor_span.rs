//! Watched locations, item cursor and civilian quotes in native save 187.
use super::object_span::{Reader, Rules, ITEMS};

const WATCHED: usize = 1_284 * 3 * (2 + 3);
const QUOTES: usize = 1_040 * 4;

/// Inactive records still carry an object but have no source. A held item
/// may come from the ground (255) rather than an inventory slot.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CursorSource {
    Inactive,
    Held(u8),
}

pub fn cursor_source(
    active: u8,
    soldier: u16,
    slot: u8,
    item: u16,
    number: u8,
) -> Option<CursorSource> {
    match active {
        0 => Some(CursorSource::Inactive),
        1 if soldier < 1_284 && (slot < 55 || slot == 255) && item != 0 && number != 0 => {
            Some(CursorSource::Held(slot))
        }
        _ => None,
    }
}

/// Measures the section up to the first backup NPC quote flag. Only the
/// newly loaded world can determine whether a cursor's soldier is active.
pub fn span_187(input: &[u8], classes: &[u8]) -> Option<usize> {
    if classes.len() != ITEMS {
        return None;
    }
    let mut reader = Reader {
        rest: input,
        classes,
        rules: Rules::Standalone,
    };
    reader.take(WATCHED)?;
    let header = reader.take(8)?;
    let object = reader.rest.get(..3)?;
    cursor_source(
        header[3],
        u16::from_le_bytes([header[0], header[1]]),
        header[2],
        u16::from_le_bytes([object[0], object[1]]),
        object[2],
    )?;
    reader.object(1)?;
    reader.take(QUOTES)?;
    Some(input.len() - reader.rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cursor_origin_requires_an_item_only_when_active() {
        for slot in 0..=255 {
            assert_eq!(
                cursor_source(0, u16::MAX, slot, 0, 0),
                Some(CursorSource::Inactive)
            );
            assert_eq!(
                cursor_source(1, 1283, slot, 1, 1),
                (slot < 55 || slot == 255).then_some(CursorSource::Held(slot))
            );
        }
        for (active, soldier, item, number) in [
            (2, 0, 1, 1),
            (255, 0, 1, 1),
            (1, 1284, 1, 1),
            (1, 0, 0, 1),
            (1, 0, 1, 0),
        ] {
            assert_eq!(cursor_source(active, soldier, 0, item, number), None);
        }
    }

    #[test]
    fn inactive_ignores_origin_but_reads_stack() {
        let flags = [0; ITEMS];
        let mut data = vec![0; WATCHED + 8 + 9 + 52 + QUOTES];
        data[WATCHED..WATCHED + 8].fill(254);
        data[WATCHED + 3] = 0;
        data[WATCHED + 13] = 1;
        assert_eq!(span_187(&data, &flags), Some(data.len()));
        assert_eq!(span_187(&data[..data.len() - 1], &flags), None);
        data[WATCHED + 3] = 2;
        assert_eq!(span_187(&data, &flags), None);
    }

    #[test]
    fn active_needs_item_slot_and_soldier() {
        let flags = [0; ITEMS];
        let mut data = vec![0; WATCHED + 8 + 9 + 52 + QUOTES];
        data[WATCHED..WATCHED + 4].copy_from_slice(&[3, 5, 255, 1]);
        for i in [8, 10, 13] {
            data[WATCHED + i] = 1;
        }
        assert_eq!(span_187(&data, &flags), Some(data.len()));
        for (i, byte) in [(0, 4), (2, 55), (8, 0), (10, 0)] {
            let mut bad = data.clone();
            bad[WATCHED + i] = byte;
            assert_eq!(span_187(&bad, &flags), None);
        }
    }
}
