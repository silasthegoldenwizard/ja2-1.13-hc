//! Modified-map files. Keys, file handles and record storage stay in C++.
use super::{object_write::Host, IoAbort};

const CURRENT: u8 = 0;
const REQUESTED: u8 = 1;
const CLEAR: u8 = 2;
const SET: u8 = 3;
const FIND: u8 = 4;
const INSERT: u8 = 5;
const NAME: u8 = 6;
const IS_OPEN: u8 = 7;
const HAS_NAME: u8 = 8;
const CREATE: u8 = 9;
const SEEK: u8 = 10;
const WRITE: u8 = 11;
const COMPLETE: u8 = 12;
const CLOSE: u8 = 13;
const RESET: u8 = 14;
const GET: u8 = 15;
const OPEN_CACHED: u8 = 16;
const WRITE_CACHED: u8 = 17;
const OPEN_ALWAYS: u8 = 18;
const FLAG: u8 = 19;

pub fn enable(h: &mut impl Host) -> Result<bool, IoAbort> {
    let current = h.event(CURRENT, 0, false)?;
    let requested = h.event(REQUESTED, 0, false)?;
    if current != requested {
        h.event(CLEAR, 0, false)?;
    }
    h.event(SET, requested, false)?;
    Ok(true)
}

pub fn get(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(FIND, 0, false)? == 0 {
        h.event(INSERT, 0, false)?;
        h.event(NAME, 0, false)?;
    }
    Ok(true)
}

pub fn open(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(IS_OPEN, 0, false)? == 0 && h.event(HAS_NAME, 0, false)? != 0 {
        h.event(CREATE, 0, false)?;
        // The original seeks even when creation returned handle zero.
        h.event(SEEK, 0, false)?;
    }
    Ok(h.event(IS_OPEN, 0, false)? != 0)
}

pub fn write(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(IS_OPEN, 0, false)? == 0 {
        return Ok(false);
    }
    if h.event(WRITE, 0, false)? == 0 || h.event(COMPLETE, 0, false)? == 0 {
        h.event(CLOSE, 0, false)?;
        return Ok(false);
    }
    Ok(true)
}

pub fn close(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(IS_OPEN, 0, false)? != 0 {
        h.event(CLOSE, 0, false)?;
        h.event(RESET, 0, false)?;
    }
    Ok(true)
}

pub fn save(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(CURRENT, 0, false)? != 0 {
        h.event(GET, 0, false)?;
        if h.event(OPEN_CACHED, 0, false)? == 0 || h.event(WRITE_CACHED, 0, false)? == 0 {
            return Ok(false);
        }
    } else {
        h.event(NAME, 0, false)?;
        if h.event(OPEN_ALWAYS, 0, false)? == 0 {
            return Ok(false);
        }
        h.event(SEEK, 0, false)?;
        // Uncached writes historically ignore the boolean result.
        h.event(WRITE, 0, false)?;
        let complete = h.event(COMPLETE, 0, false)? != 0;
        h.event(CLOSE, 0, false)?;
        if !complete {
            return Ok(false);
        }
    }
    h.event(FLAG, 0, false)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Probe<'a> {
        steps: &'a [(u8, u32)],
        fault: usize,
        pos: usize,
    }
    impl Host for Probe<'_> {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, reply) = self.steps[self.pos];
            assert_eq!(op, action);
            assert!(!map);
            assert_eq!(value, if op == SET { reply } else { 0 });
            self.pos += 1;
            if self.pos == self.fault {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }

    #[test]
    fn sequences_and_abort_prefixes() {
        fn check<'a>(
            path: fn(&mut Probe<'a>) -> Result<bool, IoAbort>,
            steps: &'a [(u8, u32)],
            expected: bool,
        ) {
            let mut h = Probe {
                steps,
                fault: 0,
                pos: 0,
            };
            for fault in 1..=steps.len() {
                h.fault = fault;
                h.pos = 0;
                assert!(path(&mut h).is_err());
                assert_eq!(h.pos, fault);
                h.fault = 0;
                h.pos = 0;
                assert_eq!(path(&mut h).unwrap(), expected);
                assert_eq!(h.pos, steps.len());
            }
        }
        check(enable, &[(0, 2), (1, 255), (2, 0), (3, 255)], true);
        check(enable, &[(0, 2), (1, 2), (3, 2)], true);
        check(get, &[(4, 0), (5, 0), (6, 0)], true);
        check(get, &[(4, 1)], true);
        check(open, &[(7, 0), (8, 1), (9, 0), (10, 0), (7, 0)], false);
        check(open, &[(7, 1), (7, 1)], true);
        check(open, &[(7, 0), (8, 0), (7, 0)], false);
        check(write, &[(7, 0)], false);
        check(write, &[(7, 1), (11, 0), (13, 0)], false);
        check(write, &[(7, 1), (11, 2), (12, 0), (13, 0)], false);
        check(write, &[(7, 1), (11, 255), (12, 1)], true);
        check(close, &[(7, 1), (13, 0), (14, 0)], true);
        check(close, &[(7, 0)], true);
        check(save, &[(0, 2), (15, 0), (16, 1), (17, 1), (19, 0)], true);
        check(save, &[(0, 0), (6, 0), (18, 0)], false);
        for full in [false, true] {
            let mut steps = vec![
                (0, 0),
                (6, 0),
                (18, 1),
                (10, 0),
                (11, 0),
                (12, full.into()),
                (13, 0),
            ];
            if full {
                steps.push((19, 0));
            }
            check(save, &steps, full);
        }
    }
}
