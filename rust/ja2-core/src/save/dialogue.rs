//! Version 187 on Linux with BMP_RANDOM, from the message ring to the dealers.
use super::{messages, npc_quotes, SavedTable, TableLayout};

/// Measure the wire structure only. Text conversion, NPC ownership and file
/// writes still belong to the regular loader.
pub fn span_187(input: &[u8]) -> Option<usize> {
    // End, start and current position do not limit the number of saved slots.
    let mut rest = input.get(3..)?;
    for _ in 0..256 {
        let (word, body) = rest.split_first_chunk()?;
        let bytes = u32::from_le_bytes(*word);
        rest = match messages::length(bytes)? {
            messages::Slot::Empty => body,
            messages::Slot::Text => body.get(bytes as usize + 28..)?,
        };
    }

    rest = after_quotes(rest, false)?;

    let TableLayout::Fixed(keys) = SavedTable::Keys.layout(187) else {
        return None;
    };
    let (word, file) = rest.get(usize::from(keys) * 8..)?.split_first_chunk()?;
    let len = usize::try_from(u32::from_le_bytes(*word)).ok()?;
    // Embedded NpcQuote.tmp, followed by the index and 256 random words.
    rest = file.get(len..)?.get(4 + 256 * 4..)?;
    Some(input.len() - rest.len())
}

fn after_quotes(mut rest: &[u8], backup: bool) -> Option<&[u8]> {
    let plan = npc_quotes(187, backup);
    for _ in 0..usize::from(plan.profiles) + usize::from(plan.sectors) {
        let (&present, body) = rest.split_first()?;
        rest = if present == 0 {
            body
        } else {
            body.get(50 * 40..)?
        };
    }

    Some(rest)
}

/// The backup reader keeps only the first quote, but consumes all 50.
/// The save reader adds 256 nodes whenever the retry flag is set, even
/// though the load screen never initiates a retry for version 187.
pub fn backup_span_187(input: &[u8], retry: bool) -> Option<usize> {
    let rest = after_quotes(input, true)?;
    let (&count, nodes) = rest.get(17 * 8..)?.split_first()?;
    let count = super::schedule::load(count, retry) as usize;
    let tail = nodes.get(count * 64..)?;
    Some(input.len() - tail.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backup_last_profile_and_retry() {
        let mut data = vec![0; 255 + 2000 + 136 + 1 + 511 * 64];
        data[254] = 255;
        data[255 + 2000 + 136] = 255;
        assert_eq!(backup_span_187(&data, false), Some(data.len() - 256 * 64));
        assert_eq!(backup_span_187(&data, true), Some(data.len()));
        assert_eq!(backup_span_187(&data[..data.len() - 1], true), None);
        assert_eq!(backup_span_187(&data[..2254], false), None);
    }

    #[test]
    fn original_boundaries_and_follow_ups() {
        let mut buf = vec![1, 255, 255];
        for slot in 0..256 {
            let n = match slot {
                0 => 2u32,
                255 => 1024,
                _ => 0,
            };
            buf.extend(n.to_le_bytes());
            if n != 0 {
                for _ in 1..n / 2 {
                    buf.extend([90, 0]);
                }
                buf.extend([0; 2]);
                buf.extend([0x95; 28]);
            }
        }
        assert_eq!(buf.len(), 2109);
        for slot in 0..275 {
            if matches!(slot, 0 | 254 | 255 | 274) {
                buf.push(255);
                buf.extend([0x81; 2000]);
            } else {
                buf.push(0);
            }
        }
        assert_eq!(buf.len(), 10384);
        buf.extend([41; 2040]);
        buf.extend(71u32.to_le_bytes());
        buf.extend([42; 71]);
        assert_eq!(buf.len(), 12499);
        buf.extend([0; 1028]);
        for end in 0..13527 {
            assert_eq!(span_187(&buf[..end]), None, "cut {end}");
            assert_eq!(span_187(&buf), Some(13527));
        }
        buf.push(17);
        assert_eq!(span_187(&buf), Some(13527));
    }
    #[test]
    fn empty_blocks_and_bad_lengths() {
        let mut buf = vec![0; 4374];
        assert_eq!(span_187(&buf), Some(4374));
        for at in [3, 1023, 3342] {
            for n in [1u32, 3, 1025, 1026, u32::MAX] {
                buf[at..at + 4].copy_from_slice(&n.to_le_bytes());
                assert_eq!(span_187(&buf), None);
            }
            buf[at..at + 4].fill(0);
        }
        buf.extend([0; 1054]);
        buf[3..7].copy_from_slice(&1026u32.to_le_bytes());
        assert_eq!(span_187(&buf), None);
        buf[3..7].fill(0);
        buf[3342..3346].copy_from_slice(&1026u32.to_le_bytes());
        assert_eq!(span_187(&buf), Some(5400));
    }
}
