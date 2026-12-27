use ja2_core::save::sector;

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SectorCount {
    pub bytes: [u8; 4],
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SectorSearch {
    pub x: u8,
    pub y: u8,
    pub possible: u8,
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SectorFlags {
    pub added: u32,
    pub removed: u32,
    pub present: u8,
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SectorVisit {
    pub total: u8,
    pub activity: u8,
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_encode(count: u32) -> Ja2SectorCount {
    Ja2SectorCount {
        bytes: sector::encode(count),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_decode(input: Ja2SectorCount) -> u32 {
    sector::decode(input.bytes)
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_index(x: i16, y: i16, z: u8) -> i16 {
    sector::index(x, y, z).unwrap_or(-1)
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_search(x: i16, y: i16, narrow: u8) -> Ja2SectorSearch {
    let (x, y, possible) = match sector::search(x, y, narrow != 0) {
        Some((x, y)) => (x, y, 1),
        None => (0, 0, 0),
    };
    Ja2SectorSearch { x, y, possible }
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_flags(flags: u32, mask: u32) -> Ja2SectorFlags {
    let (added, removed, present) = sector::flags(flags, mask);
    Ja2SectorFlags {
        added,
        removed,
        present: u8::from(present),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_visit(previous: u8) -> Ja2SectorVisit {
    let (total, activity) = sector::visit(previous);
    Ja2SectorVisit {
        total,
        activity: u8::from(activity),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_file(flags: u32, first: u32) -> u32 {
    sector::next_file(flags, first).unwrap_or(10)
}

#[no_mangle]
pub extern "C" fn ja2_save_sector_file_confirm(flags: u32, first: u32, candidate: u32) -> u8 {
    u8::from(first < 10 && sector::next_file(flags, first).unwrap_or(10) == candidate)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn map_file_cursor_and_end_sentinel() {
        let next: extern "C" fn(u32, u32) -> u32 = ja2_save_sector_file;
        assert_eq!(next(0x8010_0000, 0), 3);
        assert_eq!(next(0x8010_0000, 4), 8);
        assert_eq!(next(0x8010_0000, 9), 10);
        assert_eq!(next(u32::MAX, 256), 10);
        let confirm: extern "C" fn(u32, u32, u32) -> u8 = ja2_save_sector_file_confirm;
        for first in 0..10 {
            for candidate in (0..=11).chain([u32::MAX]) {
                let expected = match first {
                    0..=3 => 3,
                    4..=8 => 8,
                    _ => 10,
                };
                assert_eq!(
                    confirm(0x8010_0000, first, candidate),
                    u8::from(candidate == expected)
                );
            }
        }
        assert_eq!(confirm(0, 10, 10), 0);
        assert_eq!(confirm(0, u32::MAX, 10), 0);
    }

    #[test]
    fn count_bytes_and_index_sentinel() {
        let count = ja2_save_sector_encode(0x8000_00ff);
        assert_eq!(count.bytes, [0xff, 0, 0, 0x80]);
        assert_eq!(ja2_save_sector_decode(count), 0x8000_00ff);
        assert_eq!(ja2_save_sector_index(16, 16, 3), 255);
        assert_eq!(ja2_save_sector_index(16, 16, 4), -1);
        assert_eq!(ja2_save_sector_index(i16::MIN, i16::MAX, 0), -1);
    }

    #[test]
    fn search_distinguishes_zero_coordinates_from_failure() {
        let zero = ja2_save_sector_search(0, 0, 0);
        assert_eq!((zero.x, zero.y, zero.possible), (0, 0, 1));
        let invalid = ja2_save_sector_search(42, 256, 0);
        assert_eq!((invalid.x, invalid.y, invalid.possible), (0, 0, 0));
        let narrow = ja2_save_sector_search(-1, 256, 128);
        assert_eq!((narrow.x, narrow.y, narrow.possible), (255, 0, 1));
    }

    #[test]
    fn flags_and_activity_use_canonical_boolean_bytes() {
        let overlap = ja2_save_sector_flags(0b1010, 0b1100);
        assert_eq!(
            (overlap.added, overlap.removed, overlap.present),
            (14, 2, 1)
        );
        let disjoint = ja2_save_sector_flags(2, 4);
        assert_eq!(
            (disjoint.added, disjoint.removed, disjoint.present),
            (6, 2, 0)
        );

        let fourth = ja2_save_sector_visit(3);
        assert_eq!((fourth.total, fourth.activity), (4, 1));
        let wrapped = ja2_save_sector_visit(u8::MAX);
        assert_eq!((wrapped.total, wrapped.activity), (0, 0));
    }
}
