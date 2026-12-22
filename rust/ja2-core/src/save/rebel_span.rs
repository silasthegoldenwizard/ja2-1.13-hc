//! Rebel Command, Linux save version 187. No references into the live world.

/// The two value tables are indexed by saved directive ID, not by position.
/// Counts above 128 have the same effect for every nonnegative i8 level.
#[derive(Default)]
pub struct Limits {
    pub towns: u8,
    pub enabled: bool,
    pub first: [u8; 10],
    pub training: u8,
    pub draft: u8,
}

/// Return the size of SaveInfo only. Additional bytes are not part of it.
pub fn span_187(input: &[u8], limits: &Limits) -> Option<usize> {
    let data = input.first_chunk::<1996>()?;
    if limits.towns > 50 {
        return None;
    }
    // Region zero is the blank sector. Other unused rows are reserved.
    for region in data[..36 * usize::from(limits.towns)]
        .chunks_exact(36)
        .skip(1)
    {
        if u32::from_le_bytes(region[..4].try_into().ok()?) >= 3 {
            return None;
        }
        for action in region[4..28].chunks_exact(4) {
            if !(-1..15).contains(&i32::from_le_bytes(action.try_into().ok()?)) {
                return None;
            }
        }
    }
    for (slot, row) in data[1800..1880].chunks_exact(8).enumerate() {
        let id = usize::try_from(u32::from_le_bytes(row[4..].try_into().ok()?)).ok()?;
        let count = *limits.first.get(id)?;
        let level = row[0];
        if level >= 128 || (limits.enabled && level >= count) {
            return None;
        }
        // Training and drafting access a second value. In a disabled game
        // all ten rows may still have the zero ID and no usable tables.
        if limits.enabled && matches!(slot, 2 | 9) {
            let second = match id {
                2 => limits.training,
                9 => limits.draft,
                _ => return None,
            };
            if level >= second {
                return None;
            }
        }
    }
    let active = u32::from_le_bytes(data[1964..1968].try_into().ok()?);
    let selected = u32::from_le_bytes(data[1968..1972].try_into().ok()?);
    // EnterWebsite and DailyUpdate reset both when the active ID is invalid.
    if (active < 10 && selected >= 10) || data[1972] >= 128 {
        return None;
    }
    // Load clears duplicate offers before any mission table access.
    let offers = &data[1974..1976];
    if offers[0] != offers[1] && offers.iter().any(|&v| v != 255 && v >= 12) {
        return None;
    }
    Some(data.len())
}

/// Check the exact event block (including its count) independently of the
/// current world's event list. The late loader also visits duplicate missions.
pub fn mission_events_187(input: &[u8], callback: u8) -> Option<usize> {
    let (header, records) = input.split_first_chunk::<4>()?;
    let count = u32::from_le_bytes(*header);
    let span = super::preflight::event_span(input.len(), count, 32)?;
    if span != input.len() {
        return None;
    }
    for row in records.chunks_exact(32) {
        // Only the payload is meaningful, not the saved link or the padding.
        let event = crate::events::record::Record::decode(row[8..23].try_into().ok()?);
        if event.callback == callback {
            let id = if event.param >> 31 == 0 {
                (event.param >> 8) & 0xff
            } else {
                event.param & 0xff
            };
            if id >= 12 {
                return None;
            }
        }
    }
    Some(span)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn mission_events_require_the_exact_queue() {
        let mut data = [0xff; 69];
        data[..4].copy_from_slice(&2_u32.to_le_bytes());
        for n in 0..68 {
            assert_eq!(mission_events_187(&data[..n], 1), None);
        }
        assert_eq!(mission_events_187(&data, 1), None);
        assert_eq!(mission_events_187(&data[..68], 1), Some(68));
        assert_eq!(mission_events_187(&[0; 4], 1), Some(4));
        assert_eq!(mission_events_187(&[255; 4], 1), None);
    }

    #[test]
    fn mission_ids_use_the_parameter_format_even_after_a_duplicate() {
        let mut data = [0xff; 100];
        data[..4].copy_from_slice(&3_u32.to_le_bytes());
        for event in data[4..].chunks_exact_mut(32) {
            event[21] = 38;
            event[12..16].copy_from_slice(&0x7fff_0bff_u32.to_le_bytes());
        }
        for id in 0..=255_u32 {
            let expected = (id < 12).then_some(100);
            for param in [0x7fff_00ff | (id << 8), 0xffff_ff00 | id] {
                data[80..84].copy_from_slice(&param.to_le_bytes());
                assert_eq!(mission_events_187(&data, 38), expected);
                assert_eq!(mission_events_187(&data, 37), Some(100));
            }
        }
    }

    #[test]
    fn region_indices_and_reserves() {
        let mut b = [0; 2000];
        let mut limits = Limits {
            towns: 50,
            ..Limits::default()
        };
        b[..36].fill(255);
        b[1880..1960].fill(255);
        b[1788..1792].fill(255);
        b[1792..1800].fill(255);
        assert_eq!(span_187(&b, &limits), Some(1996));
        b[1788..1792].copy_from_slice(&15u32.to_le_bytes());
        assert_eq!(span_187(&b, &limits), None);
        limits.towns = 49;
        assert_eq!(span_187(&b, &limits), Some(1996));
        b[36] = 3;
        assert_eq!(span_187(&b, &limits), None);
        limits.towns = 51;
        assert_eq!(span_187(&[0; 1996], &limits), None);
    }

    #[test]
    fn level_indexes_selected_table() {
        let mut b = [0; 1996];
        let mut limits = Limits {
            enabled: true,
            towns: 10,
            first: [128; 10],
            training: 128,
            draft: 1,
        };
        assert_eq!(span_187(&b, &limits), None);
        b[1820] = 9;
        b[1876] = 2;
        b[1872] = 127;
        assert_eq!(span_187(&b, &limits), Some(1996));
        b[1816] = 1;
        assert_eq!(span_187(&b, &limits), None);
        limits.draft = 2;
        limits.first[9] = 1;
        assert_eq!(span_187(&b, &limits), None);
        limits.enabled = false;
        assert_eq!(span_187(&b, &limits), Some(1996));
        for at in [1800, 1872, 1876, 1972] {
            let mut bad = b;
            bad[at] = 128;
            assert_eq!(span_187(&bad, &limits), None);
        }
    }

    #[test]
    fn preserve_native_repairs() {
        let mut b = [0; 1996];
        let limits = Limits::default();
        b[1974..1976].fill(12);
        b[1968] = 10;
        assert_eq!(span_187(&b, &limits), None);
        b[1964] = 10;
        assert_eq!(span_187(&b, &limits), Some(1996));
        b[1974] = 255;
        assert_eq!(span_187(&b, &limits), None);
        b[1975] = 11;
        assert_eq!(span_187(&b, &limits), Some(1996));
    }
}
