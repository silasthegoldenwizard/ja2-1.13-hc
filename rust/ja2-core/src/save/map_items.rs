//! Sector item files. The host owns the name, handle, count word and objects.
//! A thrown operation aborts immediately; ordinary rejections still close.
use super::{object_write::Host, IoAbort};

const NAME: u8 = 0;
const EXISTS: u8 = 1;
const OPEN: u8 = 2;
const HEADER: u8 = 3;
const COUNT: u8 = 4;
const ITEM: u8 = 5;
const CLOSE: u8 = 6;
const FLAG: u8 = 7;
const CREATE: u8 = 8;
const DEFAULTS: u8 = 9;
const RELEASE: u8 = 10;
const PUBLISH: u8 = 11;

fn transfer(host: &mut impl Host, write: bool, count_only: bool) -> Result<bool, IoAbort> {
    if host.event(OPEN, 0, write)? == 0 {
        return Ok(false);
    }
    // Both FileRead and FileWrite are judged solely by the reported length.
    let mut ok = host.event(HEADER, 0, write)? == 4;
    if ok {
        let count = host.event(COUNT, 0, false)?;
        if count_only {
            host.event(PUBLISH, count, false)?;
        } else {
            for index in 0..count {
                if host.event(ITEM, index, write)? == 0 {
                    ok = false;
                    break;
                }
            }
        }
    }
    host.event(CLOSE, 0, false)?;
    Ok(ok)
}

pub fn save(host: &mut impl Host) -> Result<bool, IoAbort> {
    host.event(NAME, 0, false)?;
    if !transfer(host, true, false)? {
        return Ok(false);
    }
    host.event(FLAG, 0, false)?;
    Ok(true)
}

pub fn load(host: &mut impl Host) -> Result<bool, IoAbort> {
    host.event(NAME, 0, false)?;
    Ok(host.event(EXISTS, 0, false)? == 0 || transfer(host, false, false)?)
}

pub fn count(host: &mut impl Host) -> Result<bool, IoAbort> {
    host.event(NAME, 0, false)?;
    if host.event(EXISTS, 0, true)? == 0 {
        if host.event(CREATE, 0, false)? == 0 {
            host.event(PUBLISH, 0, false)?;
            return Ok(true);
        }
        host.event(DEFAULTS, 10, false)?;
        let written = transfer(host, true, false)?;
        host.event(RELEASE, 0, false)?;
        if !written {
            return Ok(false);
        }
    }
    transfer(host, false, true)
}

pub fn restore(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? == 0 {
        host.event(1, 0, false)?; // DebugMsg and Assert
    }
    let count = host.event(2, 0, false)?;
    if count != 0 {
        host.event(3, count, false)?;
        host.event(4, 0, false)?; // Keep partially loaded items on FALSE.
        host.event(5, count, false)?;
    }
    Ok(true)
}

pub fn flush(host: &mut impl Host) -> Result<bool, IoAbort> {
    // Native size_t cursor; recheck the live sector count after each attempt.
    while host.event(0, 0, false)? != 0 {
        host.event(1, 0, false)?;
        host.event(2, 0, false)?;
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Script<'a>(&'a [(u8, u32, bool, u32)]);
    impl Host for Script<'_> {
        fn event(&mut self, op: u8, value: u32, mode: bool) -> Result<u32, IoAbort> {
            let (&(expected, arg, flag, result), rest) = self.0.split_first().ok_or(IoAbort)?;
            assert_eq!((op, value, mode), (expected, arg, flag));
            self.0 = rest;
            Ok(result)
        }
    }

    #[test]
    fn rejected_second_item_closes_without_flag() {
        let mut host = Script(&[
            (NAME, 0, false, 1),
            (OPEN, 0, true, 1),
            (HEADER, 0, true, 4),
            (COUNT, 0, false, u32::MAX),
            (ITEM, 0, true, 255),
            (ITEM, 1, true, 0),
            (CLOSE, 0, false, 0),
        ]);
        assert_eq!(save(&mut host), Ok(false));
        assert!(host.0.is_empty());
    }

    #[test]
    fn partial_restore_and_live_flush() {
        let mut host = Script(&[
            (0, 0, false, 0),
            (1, 0, false, 0),
            (2, 0, false, 3),
            (3, 3, false, 1),
            (4, 0, false, 0),
            (5, 3, false, 0),
            (0, 0, false, 1),
            (1, 0, false, 0),
            (2, 0, false, 0),
            (0, 0, false, 0),
        ]);
        assert_eq!(restore(&mut host), Ok(true));
        assert_eq!(flush(&mut host), Ok(true));
        assert!(host.0.is_empty());
    }
}
