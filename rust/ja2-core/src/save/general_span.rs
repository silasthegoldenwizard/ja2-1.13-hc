//! General information through militia paths in version 187, native Linux layout.
use super::{patrol, vehicle, MineTable};

const PATH_BYTES: usize = 32;

/// Measure the prefix without publishing mine lists, resolving passengers or
/// following any of the addresses in the native records.
pub fn span_187(input: &[u8]) -> Option<usize> {
    let mut rest = input.get(2688..)?;
    let mut table = Some(MineTable::Mines);
    while let Some(list) = table {
        let (word, body) = rest.split_first_chunk()?;
        let records = list.records(i32::from_le_bytes(*word));
        let bytes = (records.count as usize).checked_mul(usize::from(records.bytes_per_record))?;
        rest = body.get(bytes..)?;
        table = records.next;
    }

    // All loyalty slots are written, including unused towns.
    let (&slots, mut rest) = rest.get(50 * 26..)?.split_first()?;
    if !vehicle::valid_count(slots) {
        return None;
    }
    for _ in 0..slots {
        let (&flag, body) = rest.split_first()?;
        rest = if vehicle::slot(flag)? {
            let (word, nodes) = body.get(176..)?.split_first_chunk()?;
            let count = u32::from_le_bytes(*word) as usize;
            nodes.get(count.checked_mul(PATH_BYTES)?..)?
        } else {
            body
        };
    }

    // Only the militia reader checks each sector and speed and reads a group ID.
    let (&paths, mut rest) = rest.split_first()?;
    if paths != patrol::slots(187) {
        return None;
    }
    for _ in 0..paths {
        let (word, body) = rest.split_first_chunk()?;
        let bytes = (patrol::count(*word) as usize).checked_mul(PATH_BYTES)?;
        let (nodes, tail) = body.split_at_checked(bytes)?;
        for node in nodes.chunks_exact(PATH_BYTES) {
            let sector = u32::from_le_bytes(*node.first_chunk()?);
            if !patrol::node(sector, node[8]) {
                return None;
            }
        }
        let (id, tail) = tail.split_first_chunk()?;
        patrol::group(*id)?;
        rest = tail;
    }
    Some(input.len() - rest.len())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signed_mines_and_empty_slots() {
        let mut data = [0; 4193];
        data[2688..2692].copy_from_slice(&i32::MIN.to_le_bytes());
        data[2692..2696].copy_from_slice(&(-1i32).to_le_bytes());
        data[4000] = 10;
        data[4011] = 30;
        assert_eq!(span_187(&data), Some(4192));
        data[4000] = 11;
        assert_eq!(span_187(&data), None);
        data[4000] = 10;
        data[4010] = 2;
        assert_eq!(span_187(&data), None);
        data[4010] = 0;
        data[2696..2700].copy_from_slice(&i32::MAX.to_le_bytes());
        assert_eq!(span_187(&data), None);
    }

    #[test]
    fn only_militia_paths_validate_nodes_and_groups() {
        let mut data = vec![0; 4000];
        data.extend([1, 1]);
        data.extend([0; 176]);
        data.extend(1u32.to_le_bytes());
        data.extend([255; 32]);
        data.push(30);
        data.extend([0; 29 * 6]);
        data.extend(1u32.to_le_bytes());
        let node = data.len();
        data.extend(323u32.to_le_bytes());
        data.extend([0; 28]);
        data[node + 8] = 1;
        data.extend(255i16.to_le_bytes());
        assert_eq!(span_187(&data), Some(data.len()));
        for cut in 0..data.len() {
            assert_eq!(span_187(&data[..cut]), None);
        }
        for pos in [node, node + 8, node + 33] {
            data[pos] += 1;
            assert_eq!(span_187(&data), None);
            data[pos] -= 1;
        }
    }
}
