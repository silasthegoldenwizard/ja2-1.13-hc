//! Structural bounds after the mail table and through the saved group mask.
//! Only for the measured version-187 Linux layout. Never follow saved pointers.
use super::{movement, sector, squads::SquadRow};

fn word(input: &mut &[u8]) -> Option<u8> {
    let (bytes, next) = input.split_first_chunk()?;
    *input = next;
    movement::decode(*bytes)
}

/// No assignment to live squads or resolution of profiles against soldiers.
pub fn span_187(input: &[u8]) -> Option<usize> {
    // StrategicMap, SectorInfo, reserved SAM area and fFoundOrta.
    let mut rest = input.get(324 * 48 + 256 * 160 + 324 + 1..)?;
    let (count, next) = rest.split_first_chunk()?;
    let sectors = usize::try_from(sector::decode(*count)).ok()?;
    rest = next.get(sectors.checked_mul(104)?..)?;

    for _ in 0..40 {
        let mut ids = [0; 10];
        for id in &mut ids {
            let (slot, next) = rest.split_first_chunk::<12>()?;
            *id = i16::from_le_bytes([slot[0], slot[1]]);
            rest = next;
        }
        SquadRow::decode(ids)?;
    }
    rest = rest.get(40..)?; // SquadMovementGroups
    for _ in 0..word(&mut rest)? {
        let (group, next) = rest.split_first_chunk::<104>()?;
        rest = next;
        let size = u16::from_le_bytes([group[6], group[7]]);
        match movement::layout(group[1], size, 187)?.payload {
            movement::Payload::EmptyPlayer => {}
            movement::Payload::PlayerMembers => {
                for _ in 0..word(&mut rest)? {
                    word(&mut rest)?; // profile ID
                }
            }
            movement::Payload::NonPlayer => rest = rest.get(46..)?,
        }
        let waypoints = usize::from(word(&mut rest)?);
        rest = rest.get(waypoints * 16..)?;
    }
    // The loader rebuilds this mask, rather than trusting its saved bits.
    rest = rest.get(32..)?;
    Some(input.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn word_at(buf: &mut [u8], at: usize, n: u32) {
        buf[at..at + 4].copy_from_slice(&n.to_le_bytes());
    }

    #[test]
    fn original_boundaries_and_follow_ups() {
        let mut bytes = vec![0; 62335];
        bytes[56512..56836].fill(0xb7);
        word_at(&mut bytes, 56837, 2);
        bytes[57049..61849].fill(0xff);
        word_at(&mut bytes, 61889, 3);
        bytes[61893 + 6] = 1;
        word_at(&mut bytes, 61997, 1);
        word_at(&mut bytes, 62001, 10);
        // Empty player at 62009, then an enemy with two waypoints.
        bytes[62117 + 1] = 1;
        word_at(&mut bytes, 62267, 2);
        bytes[62303..].fill(0xff);
        for n in 0..62335 {
            assert_eq!(span_187(&bytes[..n]), None, "cut {n}");
        }
        bytes.push(23);
        assert_eq!(span_187(&bytes), Some(62335));
        for (at, value) in [
            (56837, u32::MAX),
            (57049, 1284),
            (61889, 256),
            (61997, 256),
            (62001, 256),
            (62267, 256),
        ] {
            let mut bad = bytes.clone();
            word_at(&mut bad, at, value);
            assert_eq!(span_187(&bad), None);
            assert_eq!(span_187(&bytes), Some(62335));
        }
    }

    #[test]
    fn team_and_size_choose_the_payload() {
        let mut data = vec![0; 61681 + 4 + 104 + 46 + 4 + 32];
        word_at(&mut data, 61681, 1);
        for (team, size, extra) in [
            (0, 0u16, Some(0)),
            (0, 256, Some(4)),
            (1, 0, Some(46)),
            (10, 65535, Some(46)),
            (11, 1, None),
        ] {
            data[61686] = team;
            data[61691..61693].copy_from_slice(&size.to_le_bytes());
            assert_eq!(span_187(&data), extra.map(|n| 61825 + n));
        }
    }
}
