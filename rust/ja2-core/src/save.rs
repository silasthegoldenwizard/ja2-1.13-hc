pub mod buffer;
pub mod dossier;
pub mod finance;
pub mod groups;
pub mod laptop_span;
pub mod ledger;
pub mod mail;
pub mod messages;
pub mod movement;
pub mod pages;
pub mod patrol;
pub mod posting;
pub mod preflight;
pub mod roster;
pub mod schedule;
pub mod sector;
pub mod squads;
pub mod vehicle;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FileName {
    Quick,
    QuickNumber(u32),
    Timed(u32),
    EndTurn(u32),
    Regular(u32),
}

pub fn slot(start: u16, relative: i32) -> Option<u8> {
    if !(0..255).contains(&relative) {
        return None;
    }

    u8::try_from(i32::from(start) + relative)
        .ok()
        .filter(|&sum| sum < u8::MAX)
}

pub fn filename(slot: u8, last: u32, quick: u32) -> FileName {
    match slot {
        0 if quick == 0 => FileName::Quick,
        0 => FileName::QuickNumber(quick),
        1..=5 => FileName::Timed(u32::from(slot)),
        6 => FileName::EndTurn(0),
        7 => FileName::EndTurn(1),
        248 => FileName::EndTurn(last),
        _ => FileName::Regular(u32::from(slot) - 7),
    }
}

pub fn header(description: &[i32; 128], version: &[u8; 16]) -> bool {
    description.contains(&0) && version.contains(&0)
}

/// Returns mismatch bits 0 and 1, or 4 alone if either byte string lacks a NUL.
pub fn version(saved: u32, current: u32, actual: &[u8; 16], expected: &[u8; 16]) -> u32 {
    let (Some(a), Some(e)) = (
        actual.iter().position(|&byte| byte == 0),
        expected.iter().position(|&byte| byte == 0),
    ) else {
        return 4;
    };

    u32::from(saved != current) | (u32::from(actual[..a] != expected[..e]) << 1)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn slot_pairs_and_extrema() {
        for start in 0_u16..=255 {
            for relative in -1..=256 {
                let expected = if relative >= 0 && relative < 255 - i32::from(start) {
                    Some(u8::try_from(i32::from(start) + relative).unwrap())
                } else {
                    None
                };
                assert_eq!(slot(start, relative), expected, "{start}, {relative}");
            }

            for relative in [i32::MIN, i32::MAX] {
                assert_eq!(slot(start, relative), None);
            }
        }

        for relative in [i32::MIN, -1, 0, 1, 254, 255, i32::MAX] {
            assert_eq!(slot(u16::MAX, relative), None);
        }
        assert_eq!(slot(256, 0), None);
    }

    #[test]
    fn filename_classes() {
        use FileName::*;

        assert_eq!(filename(0, u32::MAX, 0), Quick);
        assert_eq!(filename(0, 0, u32::MAX), QuickNumber(u32::MAX));
        for n in 1..=5 {
            assert_eq!(filename(n, u32::MAX, u32::MAX), Timed(u32::from(n)));
        }
        assert_eq!(filename(6, u32::MAX, u32::MAX), EndTurn(0));
        assert_eq!(filename(7, u32::MAX, u32::MAX), EndTurn(1));
        for last in [0, 1, 2, u32::MAX] {
            assert_eq!(filename(248, last, u32::MAX), EndTurn(last));
        }
        for n in (8..=247).chain(249..=255) {
            assert_eq!(filename(n, u32::MAX, u32::MAX), Regular(u32::from(n) - 7));
        }
    }

    #[test]
    fn header_checks_raw_terminators_only() {
        let mut description = [i32::MIN; 128];
        let mut bytes = [u8::MAX; 16];
        assert!(!header(&description, &bytes));
        description[127] = 0;
        assert!(!header(&description, &bytes));
        bytes[15] = 0;
        assert!(header(&description, &bytes));
        description[127] = -1;
        assert!(!header(&description, &bytes));
        description[1] = 0;
        bytes[0] = 0;
        bytes[15] = u8::MAX;
        assert!(header(&description, &bytes));
    }

    #[test]
    fn version_flags_and_terminators() {
        let mut actual = [u8::MAX; 16];
        actual[1] = 0;
        let mut expected = actual;
        expected[2] = 42;
        assert_eq!(version(0, 0, &actual, &expected), 0);
        assert_eq!(version(0, u32::MAX, &actual, &expected), 1);
        expected[0] = 254;
        assert_eq!(version(0, 0, &actual, &expected), 2);
        assert_eq!(version(u32::MAX, 0, &actual, &expected), 3);

        expected[0] = 0;
        assert_eq!(version(0, 0, &actual, &expected), 2);
        assert_eq!(version(0, 0, &expected, &[0; 16]), 0);

        let malformed = [u8::MAX; 16];
        assert_eq!(version(0, 1, &malformed, &expected), 4);
        assert_eq!(version(0, 1, &actual, &malformed), 4);
        assert_eq!(version(0, 1, &malformed, &malformed), 4);

        let mut full = malformed;
        full[15] = 0;
        assert_eq!(version(0, 0, &full, &full), 0);
        assert_eq!(version(0, 0, &actual, &full), 2);
    }
}
