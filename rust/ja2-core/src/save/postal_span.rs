//! Postal shipments in the version 187 Linux save layout.

const DESTINATIONS: usize = 65536 / 8;
const METHODS: usize = 256;

/// The first 8192 bytes mark assigned destination IDs, one bit per ID.
/// Each method then supplies its own row count as a little-endian u32.
/// An empty shipment list is valid even without any configured destinations.
pub fn span_187(input: &[u8], tables: &[u8]) -> Option<usize> {
    if tables.len() != DESTINATIONS + METHODS * 4 {
        return None;
    }
    let (active, methods) = tables.split_at(DESTINATIONS);
    // The writer records two widths; the reader always uses the native layout.
    let (header, mut rest) = input.split_at_checked(12)?;
    let shipments = u32::from_le_bytes(header[..4].try_into().ok()?);
    if shipments > i32::MAX as u32 || shipments as usize > rest.len() / 24 {
        return None;
    }
    for _ in 0..shipments {
        let (row, tail) = rest.split_at_checked(24)?;
        let id = u16::from_le_bytes([row[0], row[1]]);
        let status = u32::from_le_bytes(row[4..8].try_into().ok()?);
        let count = u32::from_le_bytes(row[8..12].try_into().ok()?);
        let dest = usize::from(u16::from_le_bytes([row[12], row[13]]));
        let method = usize::from(row[14]) * 4;
        let sender = i16::from_le_bytes([row[16], row[17]]);
        let rows = u32::from_le_bytes(methods[method..method + 4].try_into().ok()?);
        if id == 0
            || status > 2
            || sender < -1
            || dest == 0
            || active[dest / 8] & (1 << (dest % 8)) == 0
            || dest >= rows as usize
            || count > 100
        {
            return None;
        }
        // The shipment page has exactly 100 purchase slots.
        let (packages, next) = tail.split_at_checked(count as usize * 4)?;
        for package in packages.chunks_exact(4) {
            if u16::from_le_bytes([package[0], package[1]]) >= 16001 {
                return None;
            }
        }
        rest = next;
    }
    Some(input.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn highest_destination_and_method() {
        let mut data = [0; 41];
        data[0] = 1;
        data[12] = 1;
        data[20] = 1;
        data[24..27].fill(255);
        let mut tables = [0; 9216];
        tables[8191] = 128;
        tables[9212..].copy_from_slice(&65536u32.to_le_bytes());
        assert_eq!(span_187(&data, &tables), Some(40));
        assert_eq!(span_187(&data, &tables[..9215]), None);
        for n in 0..40 {
            assert_eq!(span_187(&data[..n], &tables), None);
        }
        data[12] = 0;
        assert_eq!(span_187(&data, &tables), None);
        data[12] = 1;
        for i in [16, 19, 20, 23, 24, 26, 29, 37] {
            data[i] ^= 128;
            assert_eq!(span_187(&data, &tables), None, "{i}");
            data[i] ^= 128;
        }
        tables[9212..].copy_from_slice(&65535u32.to_le_bytes());
        assert_eq!(span_187(&data, &tables), None);
    }

    #[test]
    fn empty_list_and_count_narrowing() {
        let mut data = [0; 12];
        let tables = [0; 9216];
        assert_eq!(span_187(&data, &tables), Some(12));
        data[3] = 128;
        assert_eq!(span_187(&data, &tables), None);
    }
}
