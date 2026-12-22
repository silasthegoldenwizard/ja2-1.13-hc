//! Der 18-Byte-Kopf eines Weltgegenstands im aktuellen Spielstandformat.
//! Das Objekt mit seinen Anhängen folgt separat. Kennungen bleiben Rohwerte.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct WorldItemHeader {
    pub exists: u8,
    pub grid_no: i32,
    pub level: u8,
    pub flags: u16,
    pub render_z_height_above_level: i8,
    pub visible: i8,
    pub non_exist_chance: u8,
    pub soldier_id: u16,
}

pub fn encode(item: WorldItemHeader) -> [u8; 18] {
    // Die fünf Füllbytes liegen bei 1, 2, 3, 9 und 15.
    let mut wire = [0; 18];
    wire[0] = item.exists;
    wire[4..8].copy_from_slice(&item.grid_no.to_le_bytes());
    wire[8] = item.level;
    wire[10..12].copy_from_slice(&item.flags.to_le_bytes());
    wire[12] = item.render_z_height_above_level.to_le_bytes()[0];
    wire[13] = item.visible.to_le_bytes()[0];
    wire[14] = item.non_exist_chance;
    wire[16..18].copy_from_slice(&item.soldier_id.to_le_bytes());
    wire
}

pub fn decode(wire: &[u8; 18]) -> WorldItemHeader {
    WorldItemHeader {
        exists: wire[0],
        grid_no: i32::from_le_bytes([wire[4], wire[5], wire[6], wire[7]]),
        level: wire[8],
        flags: u16::from_le_bytes([wire[10], wire[11]]),
        render_z_height_above_level: i8::from_le_bytes([wire[12]]),
        visible: i8::from_le_bytes([wire[13]]),
        non_exist_chance: wire[14],
        soldier_id: u16::from_le_bytes([wire[16], wire[17]]),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // Linux x86-64 legt die acht Felder bei 0, 4, 8, 10, 12, 13, 14 und 16 ab.
    const GOLDEN: [u8; 18] = [
        0xA5, 0x00, 0x00, 0x00, 0x99, 0xBA, 0xDC, 0xFE, 0xE7, 0x00, 0xB2, 0xA1, 0x80, 0xFF, 0xF1,
        0x00, 0xDC, 0xFE,
    ];

    fn raw_fields() -> WorldItemHeader {
        WorldItemHeader {
            exists: 0xA5,
            grid_no: -0x0123_4567,
            level: 0xE7,
            flags: 0xA1B2,
            render_z_height_above_level: -128,
            visible: -1,
            non_exist_chance: 0xF1,
            soldier_id: 0xFEDC,
        }
    }

    #[test]
    fn header_keeps_raw_values_and_signs() {
        assert_eq!(decode(&GOLDEN), raw_fields());
        assert_eq!(encode(raw_fields()), GOLDEN);
    }

    #[test]
    fn legacy_padding_is_ignored_and_written_as_zero() {
        for pattern in [[0xFF; 5], [0x11, 0x22, 0x33, 0x44, 0x55]] {
            let mut old = GOLDEN;
            for (offset, byte) in [1, 2, 3, 9, 15].into_iter().zip(pattern) {
                old[offset] = byte;
            }
            let item = decode(&old);
            assert_eq!(item, raw_fields());
            assert_eq!(encode(item), GOLDEN);
        }
    }
}
