//! Version 187 (Linux): campaign history, archived conversations and PMC hires.

const MARKER: [u8; 4] = 0xf123_456fu32.to_le_bytes();
const SPEECH: usize = 28;

fn archive(bytes: &[u8], width: usize) -> Option<(&[u8], &[u8])> {
    let (size, rest) = bytes.split_first_chunk()?;
    let count = usize::try_from(u32::from_le_bytes(*size)).ok()?;
    let (rows, rest) = rest
        .strip_prefix(&MARKER)?
        .split_at_checked(count.checked_mul(width)?)?;
    Some((rows, rest.strip_prefix(&MARKER)?))
}

fn valid_speech(row: &[u8]) -> bool {
    // Opinion and speech indices select text. Participants, interjectors
    // and speakers are profile indices. NO_PROFILE (200) is in range.
    row[0] < 40
        && row[20] < 17
        && !row[1..3].contains(&255)
        && !row[7..16].contains(&255)
        && row[22] != 255
}

/// Bytes before ASD, including all reports even if the UI retains fewer.
pub fn span_187(input: &[u8]) -> Option<usize> {
    let (stats, rest) = input.split_at_checked(260)?;
    let count = usize::try_from(u32::from_le_bytes(stats[212..216].try_into().ok()?)).ok()?;
    let rest = rest.get(count.checked_mul(212)?..)?;
    // Current incident, current dialogue data and dialogue counter.
    let (speeches, rest) = archive(rest.get(212 + 16 + 4..)?, SPEECH)?;
    if !speeches.chunks_exact(SPEECH).all(valid_speech) {
        return None;
    }
    let (_, rest) = archive(rest.get(12..)?, 8)?;
    Some(input.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn empty() -> [u8; 528] {
        let mut b = [0; 528];
        for at in [496, 500, 520, 524] {
            b[at..at + 4].copy_from_slice(&MARKER);
        }
        b
    }

    #[test]
    fn complete_incident_and_both_marker_pairs() {
        let mut b = empty();
        for end in 0..b.len() {
            assert_eq!(span_187(&b[..end]), None);
        }
        assert_eq!(span_187(&b), Some(528));
        for at in [496, 500, 520, 524] {
            b[at] ^= 1;
            assert_eq!(span_187(&b), None);
            b[at] ^= 1;
        }
        for at in [212, 492, 516] {
            b[at..at + 4].fill(255);
            assert_eq!(span_187(&b), None);
            b[at..at + 4].fill(0);
        }
    }

    #[test]
    fn references_in_second_entry_and_trailing_bytes() {
        let mut b = empty().to_vec();
        b[516] = 1;
        b.splice(524..524, [255; 8]);
        b[492] = 2;
        b.splice(500..500, [0; 56]);
        b[212] = 1;
        b.splice(260..260, [255; 212]);
        b.extend([0; 7]);
        for (off, max) in [(0, 40), (20, 17)]
            .into_iter()
            .chain([1, 2, 7, 8, 9, 10, 11, 12, 13, 14, 15, 22].map(|i| (i, 255)))
        {
            b[740 + off] = max;
            assert_eq!(span_187(&b), None);
            b[740 + off] = max - 1;
            assert_eq!(span_187(&b), Some(804));
        }
    }
}
