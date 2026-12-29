//! Door temp files. The synchronous host owns all records, handles and globals.
//! A thrown operation stops immediately, including during cleanup.
use super::{object_write::Host, IoAbort};

const COUNT: u8 = 0;
const CLEAR_BUSY: u8 = 1;
const NAME: u8 = 2;
const EXISTS: u8 = 3;
const DELETE: u8 = 4;
const OPEN: u8 = 5;
const HEADER: u8 = 6;
const BODY: u8 = 7;
const CLOSE: u8 = 8;
const FLAG: u8 = 9;
const WIDTH: u8 = 10;
const LOADED: u8 = 11;
const ALLOC: u8 = 12;
const RELEASE: u8 = 13;
const GRID: u8 = 14;
const LIMIT: u8 = 15;
const WORLD: u8 = 16;
const TRASH: u8 = 17;
const PUBLISH: u8 = 18;
const MARK: u8 = 19;
const GRAPHICS: u8 = 20;
const PRESENT: u8 = 21;
const FREE: u8 = 22;
const CLEAR_POINTER: u8 = 23;
const RESET: u8 = 24;
const READ_OK: u8 = 25;

fn trash(host: &mut impl Host, status: bool) -> Result<bool, IoAbort> {
    let present = host.event(PRESENT, 0, status)? != 0;
    if present {
        host.event(FREE, 0, status)?;
    }
    if present || !status {
        host.event(CLEAR_POINTER, 0, status)?;
    }
    host.event(RESET, 0, status)?;
    Ok(true)
}

fn save(host: &mut impl Host, status: bool) -> Result<bool, IoAbort> {
    let width = host.event(WIDTH, 0, status)? as u16 as u32;
    let initial = if status {
        0
    } else {
        host.event(COUNT, 0, false)? as u8 as u32
    };
    if status {
        let mut i = 0;
        while i < host.event(COUNT, 0, true)? as u8 as u32 {
            host.event(CLEAR_BUSY, i, true)?;
            i += 1;
        }
    }
    host.event(NAME, 0, status)?;
    if !status && host.event(EXISTS, 0, false)? != 0 && host.event(DELETE, 0, false)? == 0 {
        return Ok(false);
    }
    if host.event(OPEN, 1, status)? == 0 {
        return Ok(false);
    }
    // Both writers ignore the return code. Only the table snapshots its size.
    let mut ok = host.event(HEADER, 1, status)? == 1;
    if ok {
        let count = if status {
            host.event(COUNT, 0, true)? as u8 as u32
        } else {
            initial
        };
        if count != 0 {
            let written = host.event(BODY, width * count, status)?;
            let expected = if status {
                host.event(COUNT, 0, true)? as u8 as u32
            } else {
                initial
            };
            ok = written == width * expected;
        }
    }
    if ok && !status {
        host.event(FLAG, 0, false)?;
    }
    host.event(CLOSE, 0, status)?;
    if ok && status {
        host.event(FLAG, 0, true)?;
    }
    Ok(ok)
}

fn load(host: &mut impl Host, status: bool) -> Result<bool, IoAbort> {
    host.event(NAME, 0, status)?;
    if !status && host.event(EXISTS, 0, false)? == 0 {
        return Ok(true);
    }
    if host.event(OPEN, 0, status)? == 0 {
        return Ok(false);
    }
    if host.event(HEADER, 0, status)? != 1 || host.event(READ_OK, 0, status)? == 0 {
        host.event(CLOSE, 0, status)?;
        return Ok(false);
    }
    let count = host.event(LOADED, 0, status)? as u8 as u32;
    if count != 0 {
        let bytes = (host.event(WIDTH, 0, status)? as u16 as u32) * count;
        if host.event(ALLOC, bytes, status)? == 0 {
            host.event(CLOSE, 0, status)?;
            return Ok(false);
        }
        let mut valid =
            host.event(BODY, bytes, status)? == bytes && host.event(READ_OK, 0, status)? != 0;
        if valid {
            for i in 0..count {
                let grid = host.event(GRID, i, status)? as i32;
                if grid < 0 || grid >= host.event(LIMIT, 0, status)? as i32 {
                    valid = false;
                    break;
                }
            }
        }
        if !valid || (status && host.event(WORLD, 0, true)? == 0) {
            host.event(RELEASE, 0, status)?;
            host.event(CLOSE, 0, status)?;
            return Ok(false);
        }
    }
    host.event(CLOSE, 0, status)?;
    host.event(TRASH, 0, status)?;
    if !status || count != 0 {
        host.event(PUBLISH, count, status)?;
    }
    if status && count != 0 {
        let mut i = 0;
        while i < host.event(COUNT, 0, true)? as u8 as u32 {
            host.event(MARK, i, true)?;
            i += 1;
        }
        host.event(GRAPHICS, 0, true)?;
    }
    Ok(true)
}

pub fn trash_table(host: &mut impl Host) -> Result<bool, IoAbort> {
    trash(host, false)
}
pub fn trash_status(host: &mut impl Host) -> Result<bool, IoAbort> {
    trash(host, true)
}
pub fn save_table(host: &mut impl Host) -> Result<bool, IoAbort> {
    save(host, false)
}
pub fn save_status(host: &mut impl Host) -> Result<bool, IoAbort> {
    save(host, true)
}
pub fn load_table(host: &mut impl Host) -> Result<bool, IoAbort> {
    load(host, false)
}
pub fn load_status(host: &mut impl Host) -> Result<bool, IoAbort> {
    load(host, true)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Script<'a>(&'a [(u8, u32, u32)], bool);
    impl Host for Script<'_> {
        fn event(&mut self, op: u8, value: u32, status: bool) -> Result<u32, IoAbort> {
            let (&(action, arg, result), rest) = self.0.split_first().ok_or(IoAbort)?;
            assert_eq!((op, value, status), (action, arg, self.1));
            self.0 = rest;
            Ok(result)
        }
    }

    #[test]
    fn live_status_lengths_and_busy_loop() {
        let mut h = Script(
            &[
                (WIDTH, 0, 8),
                (COUNT, 0, 2),
                (CLEAR_BUSY, 0, 0),
                (COUNT, 0, 1),
                (NAME, 0, 0),
                (OPEN, 1, 1),
                (HEADER, 1, 1),
                (COUNT, 0, 3),
                (BODY, 24, 24),
                (COUNT, 0, 2),
                (CLOSE, 0, 0),
            ],
            true,
        );
        assert_eq!(save_status(&mut h), Ok(false));
        assert!(h.0.is_empty());
    }

    #[test]
    fn do_not_publish_on_invalid_last_grid() {
        let mut h = Script(
            &[
                (NAME, 0, 0),
                (EXISTS, 0, 1),
                (OPEN, 0, 1),
                (HEADER, 0, 1),
                (READ_OK, 0, 1),
                (LOADED, 0, 2),
                (WIDTH, 0, 12),
                (ALLOC, 24, 1),
                (BODY, 24, 24),
                (READ_OK, 0, 1),
                (GRID, 0, 0),
                (LIMIT, 0, 1),
                (GRID, 1, u32::MAX),
                (RELEASE, 0, 0),
                (CLOSE, 0, 0),
            ],
            false,
        );
        assert_eq!(load_table(&mut h), Ok(false));
        assert!(h.0.is_empty());
    }

    #[test]
    fn throw_while_freeing_keeps_pointer_and_counts() {
        for status in [false, true] {
            let mut h = Script(&[(PRESENT, 0, 1)], status);
            assert_eq!(trash(&mut h, status), Err(IoAbort));
            assert!(h.0.is_empty());
        }
    }
}
