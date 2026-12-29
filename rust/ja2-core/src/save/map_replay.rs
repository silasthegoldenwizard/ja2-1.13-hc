//! Apply complete MODIFY_MAP records in file order. The native host retains
//! the buffer, the tile lookup destination and all world/list pointers.
use super::{object_write::Host, IoAbort};

const NAME: u8 = 0;
const EXISTS: u8 = 1;
const OPEN: u8 = 2;
const SIZE: u8 = 3;
const ALLOC: u8 = 4;
const READ: u8 = 5;
const CLOSE: u8 = 6;
const DELETE: u8 = 7;
const CACHE: u8 = 8;
const SELECT: u8 = 9;
const IMAGE: u8 = 10;
const LOOKUP: u8 = 11;
const OBJECT_HEAD: u8 = 12;
const STRUCT_TAIL: u8 = 13;
const REMOVE_STRUCT: u8 = 14;
const DOORS: u8 = 15;
const ROOF_RANGE: u8 = 16;
const ROOF_NODE: u8 = 17;
const BLOOD: u8 = 18;
const DAMAGE: u8 = 19;
const EXIT_LOADING: u8 = 20;
const EXIT_LOW: u8 = 21;
const EXIT_HIGH: u8 = 22;
const EXIT_ADD: u8 = 23;
const OPENABLE: u8 = 24;
const WINDOW: u8 = 25;
const MINE: u8 = 26;
const DECAL: u8 = 27;
const UNKNOWN: u8 = 28;
const SAVE: u8 = 29;
const RESET_FLAG: u8 = 30;
const FREE: u8 = 31;

fn apply(h: &mut impl Host, kind: u32) -> Result<bool, IoAbort> {
    match kind {
        1 | 4..=10 | 12 | 13 | 16 => (),
        2 | 3 => {
            h.event(LOOKUP, 0, false)?;
            h.event(
                if kind == 2 { OBJECT_HEAD } else { STRUCT_TAIL },
                0,
                kind == 3,
            )?;
            return Ok(true);
        }
        11 => {
            if (40..=43).contains(&h.event(IMAGE, 0, false)?) {
                h.event(DOORS, 0, false)?;
            } else {
                h.event(LOOKUP, 0, false)?;
                h.event(REMOVE_STRUCT, 0, false)?;
            }
            return Ok(true);
        }
        14 | 15 => {
            let on_roof = kind == 15;
            if h.event(IMAGE, 0, false)? <= 150 {
                h.event(ROOF_RANGE, 0, on_roof)?;
            } else {
                h.event(LOOKUP, 0, false)?;
                h.event(ROOF_NODE, 0, on_roof)?;
            }
            return Ok(true);
        }
        17 => {
            h.event(BLOOD, 0, false)?;
        }
        18 => {
            h.event(DAMAGE, 0, false)?;
        }
        19 => {
            h.event(EXIT_LOADING, 0, true)?;
            let grid = (h.event(EXIT_HIGH, 0, false)? << 16) | h.event(EXIT_LOW, 0, false)?;
            h.event(EXIT_ADD, grid, false)?;
            // A thrown AddExitGridToWorld leaves the original flag set.
            h.event(EXIT_LOADING, 0, false)?;
            return Ok(true);
        }
        20 => {
            let raw = h.event(IMAGE, 0, false)? & 255;
            h.event(OPENABLE, raw, false)?;
        }
        21 => return Ok(h.event(WINDOW, 0, false)? != 0),
        22 | 23 => {
            h.event(MINE, 0, kind == 22)?;
        }
        24 => {
            h.event(DECAL, 0, false)?;
        }
        _ => {
            h.event(UNKNOWN, 0, false)?;
        }
    }
    Ok(false)
}

pub fn load(h: &mut impl Host) -> Result<bool, IoAbort> {
    h.event(NAME, 0, false)?;
    if h.event(EXISTS, 0, false)? == 0 {
        return Ok(true);
    }
    if h.event(OPEN, 0, false)? == 0 {
        return Ok(false);
    }
    let size = h.event(SIZE, 0, false)?;
    if h.event(ALLOC, size, false)? == 0 {
        return Ok(true);
    }
    let read = h.event(READ, size, false)?;
    h.event(CLOSE, 0, false)?;
    if read != size {
        return Ok(false);
    }
    h.event(DELETE, 0, false)?;
    h.event(CACHE, 0, true)?;
    let mut attempted = 0;
    for i in 0..size / 12 {
        let kind = h.event(SELECT, i, false)?;
        if apply(h, kind)? {
            h.event(SAVE, 0, false)?;
            attempted += 1;
        }
    }
    if attempted == 0 {
        h.event(RESET_FLAG, 0, false)?;
    }
    h.event(FREE, 0, false)?;
    h.event(CACHE, 0, false)?;
    Ok(true)
}

// Each cursor is local to one invocation. Unlink before deleting the
// structure; the recording callback may itself re-enter the file writer.
fn remove(h: &mut impl Host, on_roof: bool) -> Result<bool, IoAbort> {
    const HEAD: u8 = 0;
    const PRESENT: u8 = 1;
    const INDEX: u8 = 2;
    const NEXT: u8 = 3;
    const UNLINK: u8 = 4;
    const DELETE_STRUCTURE: u8 = 5;
    const RECORD: u8 = 6;
    const RELEASE: u8 = 7;
    const DECREMENT: u8 = 8;
    const MISS: u8 = 9;
    let target = h.event(HEAD, 0, on_roof)?;
    while h.event(PRESENT, 0, false)? != 0 {
        if h.event(INDEX, 0, false)? == target {
            h.event(UNLINK, 0, false)?;
            h.event(DELETE_STRUCTURE, 0, false)?;
            h.event(RECORD, 0, on_roof)?;
            h.event(RELEASE, 0, false)?;
            h.event(DECREMENT, 0, false)?;
            return Ok(true);
        }
        h.event(NEXT, 0, false)?;
    }
    h.event(MISS, 0, false)?;
    Ok(false)
}

pub fn roof(h: &mut impl Host) -> Result<bool, IoAbort> {
    remove(h, false)
}
pub fn on_roof(h: &mut impl Host) -> Result<bool, IoAbort> {
    remove(h, true)
}

#[cfg(test)]
mod tests {
    use super::*;
    type Step = (u8, u32, bool, u32);
    struct Probe {
        steps: Vec<Step>,
        pos: usize,
        abort: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, flag: bool) -> Result<u32, IoAbort> {
            let (a, b, c, r) = self.steps[self.pos];
            assert_eq!((op, value, flag), (a, b, c));
            self.pos += 1;
            if self.pos == self.abort {
                Err(IoAbort)
            } else {
                Ok(r)
            }
        }
    }
    fn check(run: fn(&mut Probe) -> Result<bool, IoAbort>, steps: Vec<Step>, result: bool) {
        let mut h = Probe {
            steps,
            pos: 0,
            abort: 0,
        };
        for i in 1..=h.steps.len() {
            h.pos = 0;
            h.abort = i;
            assert!(run(&mut h).is_err());
            assert_eq!(h.pos, i);
            h.pos = 0;
            h.abort = 0;
            assert_eq!(run(&mut h).unwrap(), result);
            assert_eq!(h.pos, h.steps.len());
        }
    }
    #[test]
    fn short_read_and_allocation() {
        let mut s = vec![
            (0, 0, false, 0),
            (1, 0, false, 2),
            (2, 0, false, 1),
            (3, 0, false, u32::MAX),
            (4, u32::MAX, false, 0),
        ];
        check(load, s.clone(), true);
        s[4].3 = 1;
        s.extend([(5, u32::MAX, false, 0), (6, 0, false, 0)]);
        check(load, s, false);
    }
    #[test]
    fn retained_records_and_exit_failure() {
        let mut s = vec![
            (0, 0, false, 0),
            (1, 0, false, 255),
            (2, 0, false, 1),
            (3, 0, false, 35),
            (4, 35, false, 1),
            (5, 35, false, 35),
            (6, 0, false, 0),
            (7, 0, false, 0),
            (8, 0, true, 0),
            (9, 0, false, 20),
            (10, 0, false, 0xfffe),
            (24, 254, false, 0),
            (9, 1, false, 21),
            (25, 0, false, 0),
            (30, 0, false, 0),
            (31, 0, false, 0),
            (8, 0, false, 1),
        ];
        check(load, s.clone(), true);
        s[13].3 = 2;
        s[14].0 = 29;
        check(load, s.clone(), true);
        s.truncate(12);
        s.extend([
            (9, 1, false, 19),
            (20, 0, true, 0),
            (22, 0, false, 0xface),
            (21, 0, false, 0xabcd),
            (23, 0xfaceabcd, false, 0),
            (20, 0, false, 0),
            (29, 0, false, 0),
            (31, 0, false, 0),
            (8, 0, false, 1),
        ]);
        check(load, s, true);
    }
    #[test]
    fn list_sequence() {
        for on in [false, true] {
            let run: fn(&mut Probe) -> _ = if on { on_roof } else { roof };
            let mut s = vec![
                (0, 0, on, 65535),
                (1, 0, false, 1),
                (2, 0, false, 0),
                (3, 0, false, 0),
            ];
            let mut miss = s.clone();
            miss.extend([(1, 0, false, 0), (9, 0, false, 0)]);
            check(run, miss, false);
            s.extend([
                (1, 0, false, 1),
                (2, 0, false, 65535),
                (4, 0, false, 0),
                (5, 0, false, 0),
                (6, 0, on, 0),
                (7, 0, false, 0),
                (8, 0, false, 0),
            ]);
            check(run, s, true);
        }
    }
}
