//! Build all three words of MODIFY_MAP. Native lookups and writes are synchronous.
use super::{object_write::Host, IoAbort};

const APPLY: u8 = 0;
const LOADING: u8 = 1;
const TILE: u8 = 2;
const IMAGE: u8 = 3;
const SUB_INDEX: u8 = 4;
const SUB: u8 = 5;
const GRID: u8 = 6;
const REPORT: u8 = 7;
const EXIT_X: u8 = 8;
const EXIT_Y: u8 = 9;
const EXIT_GRID: u8 = 10;
const EXIT_Z: u8 = 11;
const OPENED: u8 = 12;
const WORLD_SIZE: u8 = 13;
const FLAGS: u8 = 14;
const IMAGES: u8 = 15;
const KIND: u8 = 16;
const WRITE: u8 = 17;

#[derive(Default)]
struct Record {
    grid: u32,
    image: u16,
    sub: u16,
    kind: u8,
    extra: u8,
    high: u16,
}

impl Record {
    fn emit(self, h: &mut impl Host, explicit: bool) -> Result<(), IoAbort> {
        let images = u32::from(self.image) | (u32::from(self.sub) << 16);
        let tail =
            u32::from(self.kind) | (u32::from(self.extra) << 8) | (u32::from(self.high) << 16);
        h.event(IMAGES, images, false)?;
        h.event(KIND, tail, false)?;
        // The original void callers ignore failure, but exceptions stop the sequence.
        h.event(WRITE, self.grid, explicit)?;
        Ok(())
    }
}

fn tile(h: &mut impl Host, kind: u8, explicit: bool) -> Result<bool, IoAbort> {
    if (!explicit && h.event(APPLY, 0, false)? == 0)
        || h.event(LOADING, 0, false)? != 0
        || h.event(TILE, 0, false)? == 0
        || h.event(SUB_INDEX, 0, false)? == 0
    {
        return Ok(true);
    }
    Record {
        grid: h.event(GRID, 0, false)?,
        image: h.event(IMAGE, 0, false)? as u16,
        sub: h.event(SUB, 0, false)? as u16,
        kind,
        ..Record::default()
    }
    .emit(h, explicit)?;
    Ok(true)
}

pub fn add_struct(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 3, false)
}
pub fn add_object(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 2, false)
}
pub fn remove_object(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 10, false)
}
pub fn remove_struct(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 11, false)
}
pub fn remove_roof(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 14, false)
}
pub fn remove_on_roof(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 15, false)
}
pub fn sector_add_struct(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 3, true)
}
pub fn sector_add_object(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 2, true)
}
pub fn sector_remove_struct(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 11, true)
}
pub fn sector_remove_object(h: &mut impl Host) -> Result<bool, IoAbort> {
    tile(h, 10, true)
}

pub fn exit_grid(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(APPLY, 0, false)? == 0 {
        h.event(REPORT, 0, false)?;
    } else if h.event(LOADING, 0, false)? == 0 {
        let grid = h.event(GRID, 0, false)?;
        let x = h.event(EXIT_X, 0, false)? as u8;
        let y = h.event(EXIT_Y, 0, false)? as u8;
        let target = h.event(EXIT_GRID, 0, false)?;
        Record {
            grid,
            image: u16::from_le_bytes([x, y]),
            sub: target as u16,
            kind: 19,
            extra: h.event(EXIT_Z, 0, false)? as u8,
            high: (target >> 16) as u16,
        }
        .emit(h, true)?;
    }
    Ok(true)
}

pub fn mines(h: &mut impl Host) -> Result<bool, IoAbort> {
    let mut grid = 0;
    while grid < h.event(WORLD_SIZE, 0, false)? as i32 {
        if h.event(FLAGS, grid as u32, false)? & 8 != 0 {
            Record {
                grid: grid as u32,
                kind: 22,
                ..Record::default()
            }
            .emit(h, false)?;
        }
        grid += 1;
    }
    Ok(true)
}

fn single(h: &mut impl Host, kind: u8, image: u16) -> Result<bool, IoAbort> {
    Record {
        grid: h.event(GRID, 0, false)?,
        kind,
        image,
        ..Record::default()
    }
    .emit(h, false)?;
    Ok(true)
}

pub fn remove_mine(h: &mut impl Host) -> Result<bool, IoAbort> {
    single(h, 23, 0)
}
pub fn openable(h: &mut impl Host) -> Result<bool, IoAbort> {
    let raw = h.event(OPENED, 0, false)? as u8;
    single(h, 20, raw.into())
}
pub fn window(h: &mut impl Host) -> Result<bool, IoAbort> {
    single(h, 21, 0)
}

#[cfg(test)]
mod tests {
    use super::*;
    type Step = (u8, u32, bool, u32);
    struct Probe<'a>(&'a [Step], usize, usize);
    impl Host for Probe<'_> {
        fn event(&mut self, op: u8, value: u32, explicit: bool) -> Result<u32, IoAbort> {
            let (action, arg, sector, result) = self.0[self.1];
            assert_eq!((op, value, explicit), (action, arg, sector));
            self.1 += 1;
            if self.1 == self.2 {
                Err(IoAbort)
            } else {
                Ok(result)
            }
        }
    }
    fn check<'a>(f: fn(&mut Probe<'a>) -> Result<bool, IoAbort>, steps: &'a [Step]) {
        let mut p = Probe(steps, 0, 0);
        for i in 1..=steps.len() {
            p.1 = 0;
            p.2 = i;
            assert!(f(&mut p).is_err());
            assert_eq!(p.1, i);
            p.1 = 0;
            p.2 = 0;
            assert!(f(&mut p).unwrap());
            assert_eq!(p.1, steps.len());
        }
    }
    fn read(op: u8, ret: u32) -> Step {
        (op, 0, false, ret)
    }
    fn put(op: u8, v: u32) -> Step {
        (op, v, false, 0)
    }
    #[test]
    fn guards_and_lookup() {
        check(add_struct, &[read(0, 0)]);
        check(remove_roof, &[read(0, 2), read(1, 1)]);
        check(sector_add_object, &[read(1, 0), read(2, 0)]);
        check(
            add_object,
            &[read(0, 255), read(1, 0), read(2, 2), read(4, 0)],
        );
        check(
            sector_remove_struct,
            &[
                read(1, 0),
                read(2, 2),
                read(4, 255),
                read(6, u32::MAX),
                read(3, 0xabcd1234),
                read(5, 0xfedc),
                put(15, 0xfedc1234),
                put(16, 11),
                (17, u32::MAX, true, 0),
            ],
        );
    }
    #[test]
    fn exit_and_status() {
        check(exit_grid, &[read(0, 0), put(7, 0)]);
        check(exit_grid, &[read(0, 2), read(1, 1)]);
        check(
            exit_grid,
            &[
                read(0, 255),
                read(1, 0),
                read(6, 1),
                read(8, 3),
                read(9, 4),
                read(10, 0x89abcdef),
                read(11, 254),
                put(15, 0xcdef0403),
                put(16, 0x89abfe13),
                (17, 1, true, 1),
            ],
        );
        for raw in 0..=255 {
            check(
                openable,
                &[
                    read(12, raw),
                    read(6, 5),
                    put(15, raw),
                    put(16, 20),
                    put(17, 5),
                ],
            );
        }
        check(window, &[read(6, 5), put(15, 0), put(16, 21), put(17, 5)]);
        check(
            remove_mine,
            &[read(6, 5), put(15, 0), put(16, 23), put(17, 5)],
        );
    }
    #[test]
    fn mine_write_failure_and_resize() {
        check(mines, &[read(13, 0)]);
        check(mines, &[read(13, u32::MAX)]);
        check(
            mines,
            &[
                read(13, 1),
                read(14, 8),
                put(15, 0),
                put(16, 22),
                put(17, 0),
                read(13, 3),
                (14, 1, false, 0xfff7),
                read(13, 3),
                (14, 2, false, 0xffff),
                put(15, 0),
                put(16, 22),
                (17, 2, false, 1),
                read(13, 2),
            ],
        );
    }
}
