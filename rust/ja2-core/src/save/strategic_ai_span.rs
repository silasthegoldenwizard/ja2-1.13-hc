//! Creature directives, strategic status and strategic AI in native save 187.

const AI: usize = 17 + 16_124;
const GARRISONS: usize = AI + 144 + 60 * 20 + 50 * 20;
const DENIED: usize = GARRISONS + 256 * 14;

/// First sector that addresses a missing garrison, or 256 for a complete table.
/// C5 and (conditionally) N7 used the index without checking for NO_GARRISON
/// during legacy repairs. Test the actual bound even for that sentinel there.
pub fn garrison_links(links: &[u8], count: u16, revision: u8, repair_n7: bool) -> Option<u16> {
    const C5: usize = 2 * 16 + 4;
    const N7: usize = 13 * 16 + 6;
    if links.len() != 256 || !(1..=256).contains(&count) {
        return None;
    }
    for (sector, &id) in links.iter().enumerate() {
        let required =
            (sector == C5 && revision < 19) || (sector == N7 && revision < 27 && repair_n7);
        if (id != u8::MAX || required) && u16::from(id) >= count {
            return Some(sector as u16);
        }
    }
    Some(256)
}

/// Active garrison rows in the fixed save table. Mods can raise the minimum;
/// the historical reader caps even larger configured or saved counts at 256.
pub fn garrison_count(saved: i32, initial: i32, patrols: i32, definitions: u8) -> Option<u16> {
    if saved < 0 || !(0..=50).contains(&patrols) || definitions > 60 {
        return None;
    }
    let rows = saved.max(initial).min(256);
    (rows > 0).then_some(rows as u16)
}

/// The two variable tails use the loaded patrol count and the effective
/// garrison count, including any increase required by the active mod.
pub fn span_and_count_187(input: &[u8], initial: i32, definitions: u8) -> Option<(usize, u16)> {
    let header = input.get(AI..AI + 144)?;
    let saved = i32::from_le_bytes(header[4..8].try_into().ok()?);
    let patrols = i32::from_le_bytes(header[8..12].try_into().ok()?);
    let count = usize::from(garrison_count(saved, initial, patrols, definitions)?);
    let end = DENIED + patrols as usize + count;
    if end > input.len() {
        return None;
    }
    // Legacy repairs do not cover every effective row before first use.
    if input[GARRISONS..DENIED]
        .chunks_exact(14)
        .take(count)
        .any(|row| row[1] >= 60)
    {
        return None;
    }
    Some((end, count as u16))
}

/// Compatibility entry using the same single-pass parser.
pub fn span_187(input: &[u8], initial: i32, definitions: u8) -> Option<usize> {
    span_and_count_187(input, initial, definitions).map(|(length, _)| length)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn garrison_count_checks_before_clamping() {
        for (saved, initial, expected) in [
            (-1, 57, None),
            (0, -1, None),
            (0, 0, None),
            (0, 1, Some(1)),
            (1, i32::MIN, Some(1)),
            (1, 57, Some(57)),
            (255, 1, Some(255)),
            (256, 0, Some(256)),
            (1, i32::MAX, Some(256)),
            (i32::MAX, 57, Some(256)),
        ] {
            for patrols in [-1, 0, 1, 50, 51] {
                for definitions in [0, 27, 60, 61, 255] {
                    let valid = matches!(patrols, 0 | 1 | 50) && definitions <= 60;
                    assert_eq!(
                        garrison_count(saved, initial, patrols, definitions),
                        if valid { expected } else { None }
                    );
                }
            }
        }
    }

    #[test]
    fn sector_references_and_legacy_repairs() {
        let mut ids = [255; 256];
        for (rev, repair, bad) in [
            (18, true, 36),
            (19, true, 214),
            (26, false, 256),
            (27, true, 256),
        ] {
            assert_eq!(garrison_links(&ids, 255, rev, repair), Some(bad));
            assert_eq!(garrison_links(&ids, 256, rev, repair), Some(256));
        }
        for n in 0..256 {
            ids[n] = 57;
            assert_eq!(garrison_links(&ids, 57, 27, true), Some(n as u16));
            assert_eq!(garrison_links(&ids, 58, 27, true), Some(256));
            ids[n] = 255;
        }
        assert_eq!(garrison_links(&ids, 0, 29, false), None);
        assert_eq!(garrison_links(&ids, 257, 29, false), None);
    }

    #[test]
    fn configured_floor_and_padding() {
        let mut data = [0; DENIED + 58];
        data[AI + 38] = 29;
        data[GARRISONS + 57 * 14 + 1] = 60;
        assert_eq!(span_187(&data, 0, 27), None);
        assert_eq!(span_187(&data, 57, 27), Some(DENIED + 57));
        assert_eq!(span_187(&data, 58, 27), None);
        data[AI + 38] = 26;
        assert_eq!(span_187(&data, 58, 27), None);
        data[GARRISONS + 57 * 14 + 1] = 59;
        assert_eq!(span_187(&data, 58, 27), Some(DENIED + 58));
    }

    #[test]
    fn fixed_arrays_and_variable_tails() {
        let mut data = [0; DENIED + 306];
        data[AI + 4..AI + 8].copy_from_slice(&i32::MAX.to_le_bytes());
        data[AI + 8] = 50;
        assert_eq!(span_187(&data, 1, 60), Some(data.len()));
        assert_eq!(span_187(&data[..data.len() - 1], 1, 60), None);
        assert_eq!(span_187(&data, 1, 61), None);
        data[AI + 8] = 51;
        assert_eq!(span_187(&data, 1, 60), None);
    }
}
