//! Individual militia and their battle histories, Linux save version 187.

/// Returns the bytes preceding Rebel Command, leaving any suffix unread.
pub fn span_187(input: &[u8]) -> Option<usize> {
    let (size, mut rest) = input.split_first_chunk()?;
    let count = usize::try_from(u32::from_le_bytes(*size)).ok()?;
    if count > rest.len() / 40 {
        return None;
    }
    for id in 1..=count {
        let (row, tail) = rest.split_first_chunk::<40>()?;
        let health = f32::from_le_bytes(row[24..28].try_into().ok()?);
        // Origin and rank index the wage table; body type indexes animations.
        // Palette generation requires a known skin and hair colour.
        // MilitiaHealthBar truncates health to u16. This is not a cap at 100.
        if u32::from_le_bytes(row[..4].try_into().ok()?) != id as u32
            || row[8] >= 3
            || row[12] >= 3
            || row[13] >= 29
            || row[14] >= 4
            || row[15] >= 5
            || !(health > -1.0 && health < 65536.0)
        {
            return None;
        }
        let reports = usize::try_from(u32::from_le_bytes(row[36..].try_into().ok()?)).ok()?;
        rest = tail.get(reports.checked_mul(8)?..)?;
    }
    Some(input.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn history_before_next_person() {
        let mut b = [0; 93];
        b[..4].copy_from_slice(&2u32.to_le_bytes());
        b[4] = 1;
        b[40] = 1;
        b[52] = 2;
        for cut in 0..92 {
            assert_eq!(span_187(&b[..cut]), None);
        }
        assert_eq!(span_187(&b), Some(92));
        b[52] = 1;
        assert_eq!(span_187(&b), None);
        b[52] = 2;
        b[40..44].fill(255);
        assert_eq!(span_187(&b), None);
    }

    #[test]
    fn table_indices_and_health_conversion() {
        let mut b = [0; 44];
        b[0] = 1;
        b[4] = 1;
        b[12] = 2;
        b[16] = 2;
        b[17] = 28;
        b[18] = 3;
        b[19] = 4;
        for index in [12, 16, 17, 18, 19] {
            b[index] += 1;
            assert_eq!(span_187(&b), None);
            b[index] -= 1;
        }
        for value in [-0.5_f32, 101.0, 65535.5] {
            b[28..32].copy_from_slice(&value.to_le_bytes());
            assert_eq!(span_187(&b), Some(44));
        }
        for value in [-1.0, 65536.0, f32::INFINITY, f32::NAN] {
            b[28..32].copy_from_slice(&value.to_le_bytes());
            assert_eq!(span_187(&b), None);
        }
    }
}
