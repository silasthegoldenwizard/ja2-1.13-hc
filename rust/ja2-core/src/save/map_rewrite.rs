//! Rewrite complete MODIFY_MAP records in a native, synchronously borrowed buffer.
use super::{object_write::Host, IoAbort};

const NAME: u8 = 0;
const EXISTS: u8 = 1;
const OPEN_READ: u8 = 2;
const SIZE: u8 = 3;
const ALLOCATE: u8 = 4;
const READ: u8 = 5;
const CLOSE: u8 = 6;
const DELETE: u8 = 7;
const FREE: u8 = 8;
const TILE: u8 = 9;
const SUB_INDEX: u8 = 10;
const TARGET: u8 = 11;
const GRID: u8 = 12;
const IMAGE: u8 = 13;
const SUB: u8 = 14;
const APPEND: u8 = 15;
const KIND: u8 = 16;
const SET_OPEN: u8 = 17;
const OPEN_WRITE: u8 = 18;
const WRITE: u8 = 19;
const RECORD_BYTES: u32 = 12;

enum Input {
    Stop(bool),
    Ready(u32),
}

fn load(h: &mut impl Host, status: bool) -> Result<Input, IoAbort> {
    h.event(NAME, 0, false)?;
    if h.event(EXISTS, 0, false)? == 0 {
        return Ok(Input::Stop(status));
    }
    if h.event(OPEN_READ, 0, false)? == 0 {
        return Ok(Input::Stop(false));
    }
    let size = h.event(SIZE, 0, false)?;
    if h.event(ALLOCATE, size, false)? == 0 {
        // If assertions are disabled the original leaves the file open.
        return Ok(Input::Stop(status));
    }
    let read = h.event(READ, size, false)?;
    h.event(CLOSE, 0, false)?;
    if read != size {
        if status {
            h.event(FREE, 0, false)?;
        }
        return Ok(Input::Stop(false));
    }
    h.event(DELETE, 0, false)?;
    Ok(Input::Ready(size))
}

pub fn graphic(h: &mut impl Host) -> Result<bool, IoAbort> {
    let size = match load(h, false)? {
        Input::Stop(result) => return Ok(result),
        Input::Ready(size) => size,
    };
    let image = h.event(TILE, 0, false)?;
    let sub = h.event(SUB_INDEX, 0, false)?;
    let target = h.event(TARGET, 0, false)?;
    let mut found = false;
    for i in 0..size / RECORD_BYTES {
        if h.event(GRID, i, false)? == target
            && h.event(IMAGE, i, false)? == image
            && h.event(SUB, i, false)? == sub
        {
            found = true;
        } else {
            h.event(APPEND, i, false)?;
        }
    }
    // The original graphic path never releases the allocation.
    Ok(found)
}

pub fn openable(h: &mut impl Host) -> Result<bool, IoAbort> {
    let size = match load(h, true)? {
        Input::Stop(result) => return Ok(result),
        Input::Ready(size) => size,
    };
    let target = h.event(TARGET, 0, false)?;
    for i in 0..size / RECORD_BYTES {
        if h.event(KIND, i, false)? == 20 && h.event(GRID, i, false)? == target {
            h.event(SET_OPEN, i, false)?;
            break;
        }
    }
    let written = if h.event(OPEN_WRITE, 0, false)? != 0 {
        let count = h.event(WRITE, size, false)?;
        h.event(CLOSE, 0, false)?;
        count == size
    } else {
        false
    };
    h.event(FREE, 0, false)?;
    Ok(written)
}

#[cfg(test)]
mod tests {
    use super::*;
    type Step = (u8, u32, u32);
    struct Probe<'a>(&'a [Step], usize, usize);
    impl Host for Probe<'_> {
        fn event(&mut self, op: u8, value: u32, flag: bool) -> Result<u32, IoAbort> {
            let (action, arg, result) = self.0[self.1];
            assert_eq!((action, arg, false), (op, value, flag));
            self.1 += 1;
            if self.1 == self.2 {
                Err(IoAbort)
            } else {
                Ok(result)
            }
        }
    }
    fn check<'a>(f: fn(&mut Probe<'a>) -> Result<bool, IoAbort>, steps: &'a [Step], result: bool) {
        let mut p = Probe(steps, 0, 0);
        for i in 1..=steps.len() {
            p.1 = 0;
            p.2 = i;
            assert!(f(&mut p).is_err());
            assert_eq!(p.1, i);
            p.1 = 0;
            p.2 = 0;
            assert_eq!(f(&mut p).unwrap(), result);
            assert_eq!(p.1, steps.len());
        }
    }
    fn prefix(size: u32) -> Vec<Step> {
        vec![
            (0, 0, 0),
            (1, 0, 2),
            (2, 0, 255),
            (3, 0, size),
            (4, size, 1),
            (5, size, size),
            (6, 0, 0),
            (7, 0, 0),
        ]
    }
    #[test]
    fn failures() {
        for status in [false, true] {
            for (i, result) in [(1, status), (2, false), (4, status), (5, false)] {
                let mut s = prefix(u32::MAX);
                s[i].2 = 0;
                s.truncate(if i == 5 { 7 } else { i + 1 });
                if i == 5 && status {
                    s.push((8, 0, 0));
                }
                check(if status { openable } else { graphic }, &s, result);
            }
        }
    }
    #[test]
    fn graphics() {
        let mut s = prefix(47);
        s.extend([
            (9, 0, 1),
            (10, 0, 2),
            (11, 0, u32::MAX),
            (12, 0, u32::MAX),
            (13, 0, 1),
            (14, 0, 2),
            (12, 1, 1),
            (15, 1, 0),
            (12, 2, u32::MAX),
            (13, 2, 1),
            (14, 2, 2),
        ]);
        check(graphic, &s, true);
        let mut s = prefix(12);
        s.extend([
            (9, 0, 65537),
            (10, 0, 2),
            (11, 0, 0),
            (12, 0, 0),
            (13, 0, 1),
            (15, 0, 1),
        ]);
        check(graphic, &s, false);
    }
    #[test]
    fn first_match_and_tail() {
        let mut s = prefix(37);
        s.extend([
            (11, 0, 7),
            (16, 0, 19),
            (16, 1, 20),
            (12, 1, 7),
            (17, 1, 0),
            (18, 0, 2),
            (19, 37, 37),
            (6, 0, 0),
            (8, 0, 0),
        ]);
        check(openable, &s, true);
        s[14].2 = 36;
        check(openable, &s, false);
        s.truncate(13);
        s.extend([(18, 0, 0), (8, 0, 0)]);
        check(openable, &s, false);
    }
}
