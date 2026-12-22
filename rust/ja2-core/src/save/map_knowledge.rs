//! Version 187: map files and the fixed knowledge fields up to the message ring.
use super::{sector, KnowledgeField};

fn files(flags: u32, rest: &mut &[u8]) -> Option<()> {
    let mut first = 0;
    while let Some(index) = sector::next_file(flags, first) {
        let (word, data) = rest.split_first_chunk()?;
        let len = usize::try_from(u32::from_le_bytes(*word)).ok()?;
        *rest = data.get(len..)?;
        first = index + 1;
    }
    Some(())
}

/// `input` starts at the strategic map; `maps` is the previously measured
/// offset past the group mask. Return only the extent *after* that mask.
/// Inspect saved flags, never the sectors of the currently running game.
pub fn span_187(input: &[u8], maps: usize) -> Option<usize> {
    use KnowledgeField::*;
    let (strategy, tail) = input.split_at_checked(maps)?;
    let mut rest = tail;
    let surface = strategy.get(324 * 48..324 * 48 + 256 * 160)?;
    let (count, nodes) = strategy.get(56_837..)?.split_first_chunk()?;
    let size = usize::try_from(sector::decode(*count))
        .ok()?
        .checked_mul(104)?;
    let underground = nodes.get(..size)?;
    for record in surface
        .chunks_exact(160)
        .chain(underground.chunks_exact(104))
    {
        files(u32::from_le_bytes(*record.first_chunk()?), &mut rest)?;
    }
    // Opponent locations occupy a contiguous byte prefix, not sizeof(INT32) per cell.
    for field in [
        Quests,
        Facts,
        Lua,
        PublicList,
        Seen,
        Location,
        Level,
        PublicLocation,
        PublicLevel,
        Volume,
        NoiseGrid,
    ] {
        rest = rest.get(field.wire_bytes(187) as usize..)?;
    }
    Some(tail.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;
    const MAPS: usize = 61_925;
    const KNOWLEDGE: usize = 4_993_117;

    #[test]
    fn original_layout_and_follow_ups() {
        let mut buf = vec![0; MAPS];
        buf[56_837..56_841].copy_from_slice(&2u32.to_le_bytes());
        for (at, flags) in [
            (15_552, 0xff30_0000u32),
            (56_352, 0xb000_0000),
            (56_841, 0x4550_0000),
            (56_945, 0xff30_0000),
        ] {
            buf[at..at + 4].copy_from_slice(&flags.to_le_bytes());
        }
        for i in 1..=27u32 {
            let len = i * 19 % 23;
            buf.extend(len.to_le_bytes());
            buf.resize(buf.len() + len as usize, 0x85);
        }
        assert_eq!(buf.len() - MAPS, 413);
        buf.resize(buf.len() + KNOWLEDGE, 0);
        let full = buf.len();
        for end in (0..414).chain([
            667, 1167, 5167, 19291, 1667947, 3316603, 4965259, 4979383, 4993507, 4993518, 4993529,
        ]) {
            assert_eq!(span_187(&buf[..MAPS + end], MAPS), None);
            assert_eq!(span_187(&buf, MAPS), Some(full - MAPS));
        }
        buf.push(7);
        assert_eq!(span_187(&buf, MAPS), Some(full - MAPS));
        buf[MAPS..MAPS + 4].fill(0xff);
        assert_eq!(span_187(&buf, MAPS), None);
    }

    #[test]
    fn flags_belong_to_the_saved_sectors() {
        let mut buf = vec![0; MAPS + KNOWLEDGE + 40];
        for offset in [0, 56_836, 56_840, buf.len() + 1, usize::MAX] {
            assert_eq!(span_187(&buf, offset), None);
        }
        buf[56_837..56_841].fill(0xff);
        assert_eq!(span_187(&buf, MAPS), None);
        buf[56_837..56_841].fill(0);
        buf[56_512..56_837].fill(0xff);
        for flags in 0..1024u32 {
            let bits = 0x00cf_ffff | (flags << 24) | ((flags >> 8) << 20);
            buf[56_352..56_356].copy_from_slice(&bits.to_le_bytes());
            assert_eq!(
                span_187(&buf, MAPS),
                Some(KNOWLEDGE + 4 * flags.count_ones() as usize)
            );
        }
    }
}
