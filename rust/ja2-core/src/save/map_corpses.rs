//! Sector corpse files. The host owns the records and reports transfer lengths;
//! exceptions stop the sequence immediately, including nested saves.
use super::{object_write::Host, IoAbort};

const NAME: u8 = 0;
const FLAGGED: u8 = 1;
const EXISTS: u8 = 2;
const OPEN: u8 = 3;
const HEADER: u8 = 4;
const COUNT: u8 = 5;
const RECORD: u8 = 6;
const CLOSE: u8 = 7;
const FLAG: u8 = 8;
const MORE: u8 = 9;
const REMOVE: u8 = 10;
const TOWN: u8 = 11;
const FLAGS: u8 = 12;
const FIND: u8 = 13;
const ENTRY: u8 = 14;
const CENTER: u8 = 15;
const LOADING: u8 = 16;
const SURFACE: u8 = 17;
const FLOOR: u8 = 18;
const NOW: u8 = 19;
const DEATH: u8 = 20;
const ADD: u8 = 21;
const LOG: u8 = 22;
const HANDLE: u8 = 23;
const PUSH: u8 = 24;
const SAVE: u8 = 25;
const UPDATE: u8 = 26;
const LIMIT: u8 = 27;
const ACTIVE: u8 = 28;
const COLLECT: u8 = 29;
const USED: u8 = 30;
const LOAD: u8 = 31;
const WIDTH: u8 = 32;

pub fn save(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(MORE, 0, false)? == 0 {
        h.event(FLAG, 0, false)?;
        return Ok(true);
    }
    h.event(NAME, 0, false)?;
    if h.event(OPEN, 0, true)? == 0 {
        return Ok(false);
    }
    // The header truncates to UINT32; iteration still covers the whole vector.
    let mut ok = h.event(HEADER, 0, true)? == 4;
    while ok && h.event(MORE, 0, false)? != 0 {
        ok = h.event(RECORD, 0, true)? == h.event(WIDTH, 0, false)?;
    }
    h.event(CLOSE, 0, false)?;
    if ok {
        h.event(FLAG, 1, false)?;
    }
    Ok(ok)
}

fn place(h: &mut impl Host, town: bool) -> Result<(), IoAbort> {
    let flags = h.event(FLAGS, 0, false)?;
    if flags & 1 != 0 {
        if h.event(FIND, 5, false)? == 0 && h.event(FIND, 15, false)? == 0 {
            return Ok(());
        }
    } else if let Some(bit) = [2, 4, 8, 16].into_iter().find(|bit| flags & bit != 0) {
        h.event(ENTRY, bit, false)?;
    }
    h.event(CENTER, 0, false)?;
    if h.event(LOADING, 0, false)? == 0
        && h.event(SURFACE, 0, false)? != 0
        && town
        && h.event(FLOOR, 0, false)? != 0
        && h.event(NOW, 0, false)?
            .wrapping_sub(h.event(DEATH, 0, false)?)
            >= 30
    {
        return Ok(());
    }
    if h.event(ADD, 0, false)? == u32::MAX {
        h.event(LOG, 0, false)?;
    }
    Ok(())
}

fn read(h: &mut impl Host, appending: bool) -> Result<bool, IoAbort> {
    if h.event(OPEN, 0, false)? == 0 {
        return Ok(false);
    }
    let mut ok = h.event(HEADER, 0, false)? == 4;
    if ok {
        let count = h.event(COUNT, 0, false)?;
        let town = !appending && h.event(TOWN, 0, false)? != 0;
        if appending || count <= 10_000 {
            for _ in 0..count {
                if h.event(RECORD, 0, false)? != h.event(WIDTH, 0, false)? {
                    if appending {
                        continue;
                    }
                    ok = false;
                    break;
                }
                if appending {
                    h.event(PUSH, 0, false)?;
                } else {
                    place(h, town)?;
                }
            }
        }
    }
    h.event(CLOSE, 0, false)?;
    Ok(ok)
}

pub fn load(h: &mut impl Host) -> Result<bool, IoAbort> {
    h.event(REMOVE, 0, false)?;
    h.event(NAME, 0, false)?;
    if h.event(EXISTS, 0, false)? == 0 {
        return Ok(true);
    }
    if !read(h, false)? {
        return Ok(false);
    }
    h.event(HANDLE, 0, false)?;
    Ok(true)
}

pub fn append(h: &mut impl Host) -> Result<bool, IoAbort> {
    h.event(NAME, 0, false)?;
    if h.event(FLAGGED, 0, false)? != 0 && h.event(EXISTS, 0, false)? != 0 && !read(h, true)? {
        return Ok(false);
    }
    h.event(PUSH, 1, false)?;
    // A normal save failure still updates the sector and returns success.
    h.event(SAVE, 0, false)?;
    if h.event(SURFACE, 0, false)? != 0 {
        h.event(UPDATE, 0, false)?;
    }
    Ok(true)
}

pub fn sector_save(h: &mut impl Host) -> Result<bool, IoAbort> {
    let mut i = 0;
    while i < h.event(LIMIT, 0, false)? as i32 {
        if h.event(ACTIVE, i as u32, false)? != 0 {
            h.event(COLLECT, i as u32, false)?;
        }
        i += 1;
    }
    Ok(h.event(SAVE, 0, false)? != 0)
}

pub fn sector_load(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(FLAGGED, 0, false)? == 0 {
        return Ok(true);
    }
    h.event(USED, 0, false)?;
    Ok(h.event(LOAD, 0, false)? != 0)
}

#[cfg(test)]
mod tests {
    use super::*;

    type Event = (u8, u32, bool, u32);
    struct Probe<'a>(&'a [Event], usize);
    impl Host for Probe<'_> {
        fn event(&mut self, op: u8, value: u32, write: bool) -> Result<u32, IoAbort> {
            let (action, arg, writing, reply) = self.0[0];
            assert_eq!((op, value, write), (action, arg, writing));
            self.0 = &self.0[1..];
            if self.0.len() == self.1 {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }

    fn sequence<'a>(events: &'a [Event], run: impl Fn(&mut Probe<'a>) -> Result<bool, IoAbort>) {
        for remaining in 0..events.len() {
            let mut probe = Probe(events, remaining);
            assert!(run(&mut probe).is_err());
            assert_eq!(probe.0.len(), remaining);
            probe = Probe(events, usize::MAX);
            assert!(matches!(run(&mut probe), Ok(true)));
            assert!(probe.0.is_empty());
        }
    }

    #[test]
    fn abort_and_retry() {
        sequence(
            &[
                (MORE, 0, false, 1),
                (NAME, 0, false, 0),
                (OPEN, 0, true, 1),
                (HEADER, 0, true, 4),
                (MORE, 0, false, 1),
                (RECORD, 0, true, 80),
                (WIDTH, 0, false, 80),
                (MORE, 0, false, 0),
                (CLOSE, 0, false, 0),
                (FLAG, 1, false, 0),
            ],
            save,
        );
        sequence(
            &[
                (REMOVE, 0, false, 0),
                (NAME, 0, false, 0),
                (EXISTS, 0, false, 1),
                (OPEN, 0, false, 1),
                (HEADER, 0, false, 4),
                (COUNT, 0, false, 1),
                (TOWN, 0, false, 1),
                (RECORD, 0, false, 80),
                (WIDTH, 0, false, 80),
                (FLAGS, 0, false, 31),
                (FIND, 5, false, 0),
                (FIND, 15, false, 1),
                (CENTER, 0, false, 0),
                (LOADING, 0, false, 0),
                (SURFACE, 0, false, 1),
                (FLOOR, 0, false, 1),
                (NOW, 0, false, 28),
                (DEATH, 0, false, u32::MAX),
                (ADD, 0, false, u32::MAX),
                (LOG, 0, false, 0),
                (CLOSE, 0, false, 0),
                (HANDLE, 0, false, 0),
            ],
            load,
        );
        sequence(
            &[
                (NAME, 0, false, 0),
                (FLAGGED, 0, false, 1),
                (EXISTS, 0, false, 1),
                (OPEN, 0, false, 1),
                (HEADER, 0, false, 4),
                (COUNT, 0, false, 2),
                (RECORD, 0, false, 79),
                (WIDTH, 0, false, 80),
                (RECORD, 0, false, 80),
                (WIDTH, 0, false, 80),
                (PUSH, 0, false, 0),
                (CLOSE, 0, false, 0),
                (PUSH, 1, false, 0),
                (SAVE, 0, false, 0),
                (SURFACE, 0, false, 1),
                (UPDATE, 0, false, 0),
            ],
            append,
        );
        sequence(
            &[
                (LIMIT, 0, false, 2),
                (ACTIVE, 0, false, 1),
                (COLLECT, 0, false, 0),
                (LIMIT, 0, false, 2),
                (ACTIVE, 1, false, 0),
                (LIMIT, 0, false, 2),
                (SAVE, 0, false, 1),
            ],
            sector_save,
        );
        sequence(
            &[
                (FLAGGED, 0, false, 1),
                (USED, 0, false, 0),
                (LOAD, 0, false, 1),
            ],
            sector_load,
        );
    }
}
