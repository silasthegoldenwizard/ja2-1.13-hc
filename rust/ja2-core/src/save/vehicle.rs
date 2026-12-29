use super::{object_write::Host, IoAbort};

pub type Seats = [Option<u8>; 10];

const EMPTY: u8 = 200;

pub struct GroupCounts {
    pub stored: u8,
    pub create: u8,
}

pub fn encode(seats: Seats) -> [u8; 10] {
    seats.map(|profile| profile.unwrap_or(EMPTY))
}

pub fn decode(codes: [u8; 10], high: u16, version: u32) -> Seats {
    let sentinel = if version < 86 { 0 } else { EMPTY };
    core::array::from_fn(|k| {
        let code = codes[k];
        (code != sentinel || high & (1 << k) != 0).then_some(code)
    })
}

pub fn valid_count(count: u8) -> bool {
    count <= 10
}

pub fn slot(flag: u8) -> Option<bool> {
    match flag {
        0 => Some(false),
        1 => Some(true),
        _ => None,
    }
}

pub fn groups(legacy: bool) -> GroupCounts {
    if legacy {
        GroupCounts {
            stored: 5,
            create: 5,
        }
    } else {
        GroupCounts {
            stored: 10,
            create: 0,
        }
    }
}

/// The host owns the cursor. Writes report byte counts, never FileWrite status.
pub fn write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const COUNT: u8 = 0;
    const SIZE: u8 = 1;
    const FLAG: u8 = 2;
    const VALID: u8 = 3;
    const VEHICLE: u8 = 4;
    const HEAD: u8 = 5;
    const NEXT: u8 = 6;
    const LENGTH: u8 = 7;
    const NODE: u8 = 8;
    if host.event(COUNT, 0, false)? != 1 {
        return Ok(false);
    }
    for i in 0..u32::from(u8::MAX) {
        if i >= host.event(SIZE, 0, false)? {
            break;
        }
        if host.event(FLAG, i, false)? != 1 {
            return Ok(false);
        }
        if host.event(VALID, i, false)? == 0 {
            continue;
        }
        if host.event(VEHICLE, i, false)? != 176 {
            return Ok(false);
        }
        let mut length = 0u32;
        let mut present = host.event(HEAD, i, false)?;
        while present != 0 {
            length = length.wrapping_add(1);
            present = host.event(NEXT, 0, false)?;
        }
        if host.event(LENGTH, length, false)? != 4 {
            return Ok(false);
        }
        // The list can change during the length write.
        present = host.event(HEAD, i, false)?;
        while present != 0 {
            if host.event(NODE, 0, false)? != 32 {
                return Ok(false);
            }
            present = host.event(NEXT, 0, false)?;
        }
    }
    Ok(true)
}

pub fn write_movement(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? != 10 {
        return Ok(false);
    }
    for i in 0..10 {
        if host.event(1, i, false)? != 1 {
            return Ok(false);
        }
    }
    Ok(true)
}

#[test]
fn vehicle_write_live_path() {
    struct Script(std::vec::IntoIter<(u8, u32, u32)>);
    impl Host for Script {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, index, reply) = self.0.next().unwrap();
            assert_eq!((action, index, false), (op, value, map));
            Ok(reply)
        }
    }
    let mut host = Script(
        vec![
            (0, 0, 1),
            (1, 0, 255),
            (2, 0, 1),
            (3, 0, 255),
            (4, 0, 176),
            (5, 0, 0),
            (7, 0, 4),
            (5, 0, 1),
            (8, 0, 32),
            (6, 0, 0),
            (1, 0, 1),
        ]
        .into_iter(),
    );
    assert!(matches!(write(&mut host), Ok(true)));
    assert!(host.0.next().is_none());
    let mut host = Script(vec![(0, 0, 10), (1, 0, 1), (1, 1, 2)].into_iter());
    assert!(matches!(write_movement(&mut host), Ok(false)));
    assert!(host.0.next().is_none());
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encode_all_masks() {
        let profiles = [0, 200, 255, 1, 2, 3, 4, 5, 6, 7];
        for mask in 0_u16..1024 {
            let seats = core::array::from_fn(|k| (mask & (1 << k) != 0).then_some(profiles[k]));
            for (k, code) in encode(seats).into_iter().enumerate() {
                assert_eq!(
                    code,
                    if mask & (1 << k) == 0 {
                        200
                    } else {
                        profiles[k]
                    }
                );
            }
        }
    }

    #[test]
    fn decode_all_masks_at_version_boundaries() {
        for (version, sentinel, other) in
            [(0, 0, 200), (85, 0, 200), (86, 200, 0), (u32::MAX, 200, 0)]
        {
            for mask in 0_u16..1024 {
                let expected = core::array::from_fn(|k| (mask & (1 << k) != 0).then_some(sentinel));
                for high in [mask, mask | 0xfc00] {
                    assert_eq!(decode([sentinel; 10], high, version), expected);
                    assert_eq!(decode([other; 10], high, version), [Some(other); 10]);
                }
            }
        }
    }

    #[test]
    fn all_profile_bytes() {
        for profile in 0..=u8::MAX {
            let seats = [Some(profile); 10];
            let codes = encode(seats);
            assert_eq!(codes, [profile; 10]);
            assert_eq!(decode(codes, 0x03ff, 85), seats);
            assert_eq!(decode(codes, 0x03ff, 86), seats);
        }
    }

    #[test]
    fn all_header_bytes() {
        for byte in 0..=u8::MAX {
            assert_eq!(valid_count(byte), (0..=10).contains(&byte));
            assert_eq!(
                slot(byte),
                [Some(false), Some(true)]
                    .get(usize::from(byte))
                    .copied()
                    .flatten()
            );
            let counts = groups(byte != 0);
            assert_eq!(
                (counts.stored, counts.create),
                if byte == 0 { (10, 0) } else { (5, 5) }
            );
        }
    }
}
