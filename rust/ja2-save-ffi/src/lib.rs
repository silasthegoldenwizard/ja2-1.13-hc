#![deny(unsafe_op_in_unsafe_fn)]

mod buffer;
mod candidate;
mod display;
mod dossier;
mod finance;
mod groups;
mod laptop_span;
mod ledger;
mod mail;
mod messages;
mod movement;
mod pages;
mod patrol;
mod posting;
mod preflight;
mod roster;
mod route;
mod schedule;
mod scroll;
mod sector;
mod squads;
mod vehicle;

use ja2_core::save::{self, FileName};

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveName {
    pub kind: u32,
    pub number: u32,
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveVersion {
    pub bytes: [u8; 16],
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveDescription {
    pub wide: [i32; 128],
}

#[no_mangle]
pub extern "C" fn ja2_save_slot(start: u16, relative: i32) -> u32 {
    save::slot(start, relative).map_or(u32::MAX, u32::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_filename(slot: u8, last: u32, quick: u32) -> Ja2SaveName {
    let (kind, number) = match save::filename(slot, last, quick) {
        FileName::Quick => (0, 0),
        FileName::QuickNumber(number) => (1, number),
        FileName::Timed(number) => (2, number),
        FileName::EndTurn(number) => (3, number),
        FileName::Regular(number) => (4, number),
    };
    Ja2SaveName { kind, number }
}

#[no_mangle]
pub extern "C" fn ja2_save_header(description: Ja2SaveDescription, version: Ja2SaveVersion) -> u32 {
    u32::from(save::header(&description.wide, &version.bytes))
}

#[no_mangle]
pub extern "C" fn ja2_save_version(
    saved: u32,
    current: u32,
    actual: Ja2SaveVersion,
    expected: Ja2SaveVersion,
) -> u32 {
    save::version(saved, current, &actual.bytes, &expected.bytes)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::mem::{align_of, offset_of, size_of};

    #[test]
    fn abi_layouts() {
        assert_eq!(
            (size_of::<Ja2SaveName>(), align_of::<Ja2SaveName>()),
            (8, 4)
        );
        assert_eq!(offset_of!(Ja2SaveName, kind), 0);
        assert_eq!(offset_of!(Ja2SaveName, number), 4);
        assert_eq!(
            (size_of::<Ja2SaveVersion>(), align_of::<Ja2SaveVersion>()),
            (16, 1)
        );
        assert_eq!(offset_of!(Ja2SaveVersion, bytes), 0);
        assert_eq!(
            (
                size_of::<Ja2SaveDescription>(),
                align_of::<Ja2SaveDescription>()
            ),
            (512, 4)
        );
        assert_eq!(offset_of!(Ja2SaveDescription, wide), 0);
    }

    #[test]
    fn abi_slots_and_names() {
        let slot: extern "C" fn(u16, i32) -> u32 = ja2_save_slot;
        assert_eq!(slot(0, 0), 0);
        assert_eq!(slot(200, 54), 254);
        assert_eq!(slot(200, 55), u32::MAX);
        assert_eq!(slot(u16::MAX, i32::MIN), u32::MAX);

        let filename: extern "C" fn(u8, u32, u32) -> Ja2SaveName = ja2_save_filename;
        for (slot, last, quick, expected) in [
            (0, 17, 0, (0, 0)),
            (0, 0, u32::MAX, (1, u32::MAX)),
            (5, 0, 0, (2, 5)),
            (6, 17, 0, (3, 0)),
            (248, u32::MAX, 0, (3, u32::MAX)),
            (255, 0, 0, (4, 248)),
        ] {
            let name = filename(slot, last, quick);
            assert_eq!((name.kind, name.number), expected);
        }
    }

    #[test]
    fn abi_header_and_version() {
        let header: extern "C" fn(Ja2SaveDescription, Ja2SaveVersion) -> u32 = ja2_save_header;
        let version: extern "C" fn(u32, u32, Ja2SaveVersion, Ja2SaveVersion) -> u32 =
            ja2_save_version;
        let mut description = Ja2SaveDescription { wide: [-1; 128] };
        let malformed = Ja2SaveVersion { bytes: [255; 16] };
        let mut actual = malformed;
        actual.bytes[15] = 0;

        assert_eq!(header(description, actual), 0);
        description.wide[127] = 0;
        assert_eq!(header(description, actual), 1);
        assert_eq!(header(description, malformed), 0);

        let mut expected = actual;
        expected.bytes[1] = 0;
        for (saved, other, flags) in [
            (0, actual, 0),
            (1, actual, 1),
            (0, expected, 2),
            (1, expected, 3),
            (1, malformed, 4),
        ] {
            assert_eq!(version(saved, 0, actual, other), flags);
        }

        let mut tail = expected;
        tail.bytes[2] = 7;
        assert_eq!(version(0, 0, expected, tail), 0);
    }
}
