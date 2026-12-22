//! Arulco Special Division, version 187 in the measured Linux layout.

/// Returns the extent up to (but not including) the individual militia.
pub fn span_187(input: &[u8]) -> Option<usize> {
    // Two tables of six i32 resources, flags, then a little-endian count.
    let count = u32::from_le_bytes(input.get(52..56)?.try_into().ok()?);
    // Helicopter IDs are zero-based, nonnegative i16 values.
    if count > i16::MAX as u32 + 1 {
        return None;
    }
    let end = 56 + count as usize * 12;
    (end <= input.len()).then_some(end)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn complete_rows_only() {
        let mut bytes = [0xff; 93];
        bytes[52..56].copy_from_slice(&3u32.to_le_bytes());
        for cut in 0..92 {
            assert_eq!(span_187(&bytes[..cut]), None);
        }
        assert_eq!(span_187(&bytes), Some(92));
    }

    #[test]
    fn last_representable_id() {
        let mut bytes = vec![0; 56 + 32769 * 12];
        for (count, expected) in [
            (0u32, Some(56)),
            (32768, Some(393272)),
            (32769, None),
            (u32::MAX, None),
        ] {
            bytes[52..56].copy_from_slice(&count.to_le_bytes());
            assert_eq!(span_187(&bytes), expected);
        }
    }
}
