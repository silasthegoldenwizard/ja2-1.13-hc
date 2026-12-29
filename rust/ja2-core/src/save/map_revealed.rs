//! Reveal files contain whole bytes only. The native host owns both buffers,
//! the file and all world effects, including nested calls back into SAVE.
use super::{object_write::Host, IoAbort};

const ROWS: u8 = 0;
const COLS: u8 = 1;
const NAME: u8 = 2;
const EXISTS: u8 = 3;
const OPEN: u8 = 4;
const ALLOCATE: u8 = 5;
const TRANSFER: u8 = 6;
const CLOSE: u8 = 7;
const FLAG: u8 = 8;
const RELEASE: u8 = 9;
const APPLY: u8 = 10;
const INDEX: u8 = 11;
const BYTE: u8 = 12;
const STORE: u8 = 13;
const CLEAR_ROOFS: u8 = 14;
const TILE: u8 = 15;
const EXAMINE: u8 = 16;
const BLOOD: u8 = 17;
const REVEALED: u8 = 18;
const SET_BIT: u8 = 19;
const STRUCTURES: u8 = 20;

struct MapSize {
    tiles: u32,
    bytes: u32,
}

fn size(h: &mut impl Host) -> Result<MapSize, IoAbort> {
    let rows = h.event(ROWS, 0, false)?;
    let cols = h.event(COLS, 0, false)?;
    // WORLD_MAX is a signed INT32 product. Do not round a partial byte up.
    let tiles = rows
        .checked_mul(cols)
        .filter(|&n| n <= i32::MAX as u32 && rows <= i32::MAX as u32 && cols <= i32::MAX as u32)
        .ok_or(IoAbort)?;
    Ok(MapSize {
        tiles,
        bytes: tiles / 8,
    })
}

pub fn save(h: &mut impl Host) -> Result<bool, IoAbort> {
    h.event(NAME, 0, true)?;
    if h.event(OPEN, 0, true)? == 0 {
        return Ok(false);
    }
    let bytes = size(h)?.bytes;
    let written = h.event(TRANSFER, bytes, true)?;
    h.event(CLOSE, 0, true)?;
    if written != bytes {
        return Ok(false);
    }
    h.event(FLAG, 0, true)?;
    h.event(RELEASE, 0, true)?;
    Ok(true)
}

pub fn load(h: &mut impl Host) -> Result<bool, IoAbort> {
    h.event(NAME, 0, false)?;
    if h.event(EXISTS, 0, false)? == 0 {
        return Ok(true);
    }
    if h.event(OPEN, 0, false)? == 0 {
        return Ok(false);
    }
    let bytes = size(h)?.bytes;
    h.event(ALLOCATE, bytes, false)?;
    if h.event(TRANSFER, bytes, false)? != bytes {
        // Legacy short read deliberately leaves the file and buffer alone.
        return Ok(false);
    }
    h.event(CLOSE, 0, false)?;
    h.event(APPLY, 0, false)?;
    h.event(RELEASE, 0, false)?;
    Ok(true)
}

pub fn set_bit(h: &mut impl Host) -> Result<bool, IoAbort> {
    let bytes = size(h)?.bytes;
    let index = h.event(INDEX, 0, false)?;
    if index / 8 >= bytes {
        return Err(IoAbort);
    }
    let byte = h.event(BYTE, index / 8, false)?;
    h.event(STORE, byte | (1 << (index % 8)), false)?;
    Ok(true)
}

pub fn apply(h: &mut impl Host) -> Result<bool, IoAbort> {
    h.event(CLEAR_ROOFS, 0, false)?;
    let bytes = size(h)?.bytes;
    for index in 0..bytes * 8 {
        // SetGridNoRevealedFlag may affect the next observation.
        let byte = h.event(BYTE, index / 8, false)?;
        h.event(TILE, index, byte & (1 << (index % 8)) != 0)?;
    }
    h.event(EXAMINE, 0, false)?;
    Ok(true)
}

pub fn capture(h: &mut impl Host) -> Result<bool, IoAbort> {
    let map = size(h)?;
    h.event(ALLOCATE, map.bytes, false)?;
    for index in 0..map.tiles {
        h.event(BLOOD, index, false)?;
        if h.event(REVEALED, index, false)? != 0 {
            h.event(SET_BIT, index, false)?;
        }
        h.event(STRUCTURES, index, false)?;
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[derive(Default)]
    struct Probe {
        rows: u32,
        cols: u32,
        index: u32,
        fault: usize,
        trace: Vec<(u8, u32, bool)>,
    }

    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, flag: bool) -> Result<u32, IoAbort> {
            self.trace.push((op, value, flag));
            if self.trace.len() == self.fault {
                return Err(IoAbort);
            }
            Ok(match op {
                ROWS => self.rows,
                COLS => self.cols,
                INDEX => self.index,
                TRANSFER => value,
                BYTE => 0x41,
                _ => 1,
            })
        }
    }

    #[test]
    fn dimensions_and_partial_byte() {
        let mut h = Probe::default();
        for (rows, cols, bytes) in [
            (160, 160, 3200),
            (2000, 2000, 500000),
            (7, 9, 7),
            (1, 8, 1),
            (3, 2, 0),
        ] {
            h.rows = rows;
            h.cols = cols;
            assert_eq!(size(&mut h).unwrap().bytes, bytes);
            h.index = bytes * 8;
            assert!(set_bit(&mut h).is_err());
            assert_eq!(h.trace.last().unwrap().0, INDEX);
            if bytes > 0 {
                h.index -= 1;
                assert!(set_bit(&mut h).unwrap());
                assert_eq!(h.trace.last(), Some(&(STORE, 0xc1, false)));
            }
        }
        for (rows, cols) in [(u32::MAX, 0), (1, u32::MAX), (65536, 65536), (65536, 32768)] {
            h.rows = rows;
            h.cols = cols;
            assert!(size(&mut h).is_err());
        }
    }

    #[test]
    fn abort_and_retry() {
        let mut h = Probe {
            rows: 2,
            cols: 8,
            index: 8,
            ..Probe::default()
        };
        type Path = fn(&mut Probe) -> Result<bool, IoAbort>;
        let paths: [Path; 5] = [save, load, set_bit, apply, capture];
        for run in paths {
            h.trace.clear();
            assert!(run(&mut h).unwrap());
            let expected = h.trace.clone();
            for n in 1..=expected.len() {
                h.fault = n;
                h.trace.clear();
                assert!(run(&mut h).is_err());
                assert_eq!(h.trace, expected[..n]);
                h.fault = 0;
                h.trace.clear();
                assert!(run(&mut h).unwrap());
                assert_eq!(h.trace, expected);
            }
        }
    }
}
