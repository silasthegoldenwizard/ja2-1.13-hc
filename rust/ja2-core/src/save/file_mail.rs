//! Extent of the three embedded files and the following mail table. Only
//! version 187 in the Linux layout, not the contents of the restored files.
use super::mail;

fn word(bytes: &mut &[u8]) -> Option<u32> {
    let (field, rest) = bytes.split_first_chunk()?;
    *bytes = rest;
    Some(u32::from_le_bytes(*field))
}

/// The ordinary loader still validates UTF-16, allocates native strings and
/// publishes the list. This pass only checks the structure before teardown.
pub fn span_187(input: &[u8]) -> Option<usize> {
    let mut rest = input;
    for _ in 0..3 {
        let size = usize::try_from(word(&mut rest)?).ok()?;
        rest = rest.get(size..)?;
    }
    let count = word(&mut rest)?;
    // Every mail needs at least a subject length, one code unit and a record.
    if count > super::campaign_span::EMAIL_VERSIONS
        || usize::try_from(count).ok()? > rest.len() / (4 + 2 + 52)
    {
        return None;
    }
    for _ in 0..count {
        let bytes = word(&mut rest)?;
        if !mail::subject(bytes) {
            return None;
        }
        let (record, next) = rest.get(bytes as usize..)?.split_first_chunk::<52>()?;
        rest = next;
        if mail::decode(record).offset == 320 {
            let units = word(&mut rest)?;
            let (body_bytes, _) = mail::body(i32::try_from(rest.len()).ok()?, units)?;
            rest = rest.get(body_bytes as usize..)?;
        }
    }
    Some(input.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn append(data: &mut Vec<u8>, n: u32) {
        data.extend(n.to_le_bytes());
    }

    #[test]
    fn original_writer_boundaries_and_follow_ups() {
        let mut data = vec![];
        for size in [5, 0, 19] {
            append(&mut data, size);
            data.extend(vec![0xac; size as usize]);
        }
        append(&mut data, 4);
        for (offset, bytes, body) in [
            (319u16, 8, None),
            (320, 2, Some(0)),
            (320, 8, Some(4)),
            (321, 256, None),
        ] {
            append(&mut data, bytes);
            data.extend(vec![0; bytes as usize]);
            data.extend(offset.to_le_bytes());
            data.extend([0xff; 50]);
            if let Some(units) = body {
                append(&mut data, units);
                data.extend(vec![7; 4 * units as usize]);
            }
        }
        assert_eq!(data.len(), 562);
        for n in 0..data.len() {
            assert_eq!(span_187(&data[..n]), None, "cut {n}");
            assert_eq!(span_187(&data), Some(562));
        }
        data.extend([0xff; 4]);
        assert_eq!(span_187(&data), Some(562));
    }

    #[test]
    fn version_table_capacity_is_positional() {
        let mut data = vec![0; 16];
        for _ in 0..4001 {
            append(&mut data, 2);
            data.extend([0; 54]);
        }
        data[12..16].copy_from_slice(&4000u32.to_le_bytes());
        assert_eq!(span_187(&data), Some(232_016));
        data[12..16].copy_from_slice(&4001u32.to_le_bytes());
        assert_eq!(span_187(&data), None);
    }

    #[test]
    fn invalid_lengths_are_not_followed() {
        let empty = [0; 16];
        assert_eq!(span_187(&empty), Some(16));
        let mut order = vec![0; 82];
        order[12] = 1;
        order[16] = 2;
        order[22..24].copy_from_slice(&320u16.to_le_bytes());
        order[74] = 1;
        for at in [0, 4, 8, 12, 16, 74] {
            for size in [i32::MAX as u32, 1 << 31, u32::MAX] {
                let mut bad = order.clone();
                bad[at..at + 4].copy_from_slice(&size.to_le_bytes());
                assert_eq!(span_187(&bad), None);
                assert_eq!(span_187(&order), Some(82));
            }
        }
        order.resize(512, 0);
        for len in [0u32, 1, 3, 255, 257, 258] {
            order[16..20].copy_from_slice(&len.to_le_bytes());
            assert_eq!(span_187(&order), None);
        }
    }
}
