//! Temporary NPC quotes. Buffers, pointers and file handles stay with the caller.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Loading,
    Slots,
    Soldier,
    HasProfile,
    Civilian,
    SaveQuote,
    Profile,
    QuoteId,
    Record,
    Skip,
    Permanent,
    UseInsertion,
    GridCode,
    Grid,
    Id,
    Present,
    Allocate,
    OpenWrite,
    OpenRead,
    Clear,
    PackFlags,
    PackItem,
    PackGrid,
    Seek,
    Write,
    Read,
    UnpackFlags,
    UnpackItem,
    UnpackGrid,
    Mark,
    Close,
    Left,
    X,
    Y,
    Z,
    Disable,
}
use Action::*;
type Status = Result<bool, IoAbort>;
const PROFILES: u16 = 255;
const RECORDS: u8 = 50;
const FIRST_RPC: u32 = 57;
const SIZE: u32 = RECORDS as u32 * 12;

fn call(h: &mut impl Host, action: Action, i: u32) -> Result<u32, IoAbort> {
    h.event(action as u8, i, false)
}

pub fn profiles(h: &mut impl Host) -> Status {
    if call(h, Loading, 0)? == 0 {
        return Ok(true);
    }
    let mut slot = 0;
    while slot < call(h, Slots, 0)? {
        if call(h, Soldier, slot)? != 0
            && call(h, HasProfile, 0)? != 0
            && call(h, Civilian, 0)? != 0
        {
            // A failed quote save does not prevent the profile update.
            call(h, SaveQuote, 0)?;
            call(h, Profile, 0)?;
            call(h, QuoteId, 0)?;
            call(h, Record, 0)?;
            if call(h, Skip, 0)? == 0 && call(h, Permanent, 0)? == 0 {
                call(h, UseInsertion, 0)?;
                call(h, GridCode, 0)?;
                call(h, Grid, 0)?;
            }
        }
        slot += 1;
    }
    Ok(true)
}

fn pack(h: &mut impl Host, profile: Option<u16>) -> Result<(), IoAbort> {
    call(h, Clear, 0)?;
    for i in 0..RECORDS {
        if let Some(id) = profile {
            if call(h, Present, id.into())? == 0 {
                continue;
            }
        }
        call(h, PackFlags, i.into())?;
        call(h, PackItem, i.into())?;
        call(h, PackGrid, i.into())?;
    }
    Ok(())
}

pub fn init(h: &mut impl Host) -> Status {
    if call(h, OpenWrite, 0)? == 0 {
        return Ok(false);
    }
    for id in 0..PROFILES {
        pack(h, Some(id))?;
        if call(h, Write, 0)? != SIZE {
            call(h, Close, 0)?;
            return Ok(false);
        }
    }
    call(h, Close, 0)?;
    Ok(true)
}

fn offset(id: u32) -> u32 {
    id.wrapping_sub(FIRST_RPC).wrapping_mul(SIZE)
}

pub fn save(h: &mut impl Host) -> Status {
    let id = call(h, Id, 0)?;
    if call(h, Present, id)? == 0 {
        return Ok(true);
    }
    if call(h, OpenWrite, 0)? == 0 {
        return Ok(false);
    }
    pack(h, None)?;
    // Both single-profile paths ignore seek and transfer status; only the count matters.
    call(h, Seek, offset(id))?;
    let full = call(h, Write, 0)? == SIZE;
    if full {
        call(h, Mark, 0)?;
    }
    call(h, Close, 0)?;
    Ok(full)
}

pub fn load(h: &mut impl Host) -> Status {
    let id = call(h, Id, 0)?;
    call(h, Clear, 0)?;
    if call(h, Present, id)? == 0 && call(h, Allocate, 0)? == 0 {
        return Ok(false);
    }
    if call(h, OpenRead, 0)? == 0 {
        return Ok(false);
    }
    call(h, Seek, offset(id))?;
    let full = call(h, Read, 0)? == SIZE;
    if full {
        for i in 0..RECORDS {
            call(h, UnpackFlags, i.into())?;
            call(h, UnpackItem, i.into())?;
            call(h, UnpackGrid, i.into())?;
        }
    }
    call(h, Close, 0)?;
    Ok(full)
}

pub fn change(h: &mut impl Host) -> Status {
    let zero = u32::from(call(h, Left, 0)? != 0);
    call(h, X, zero)?;
    call(h, Y, zero)?;
    call(h, Z, zero)?;
    call(h, Disable, 0)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Probe {
        stop: Option<usize>,
        events: Vec<(u8, u32)>,
    }

    impl Host for Probe {
        fn event(&mut self, op: u8, i: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map);
            self.events.push((op, i));
            if self.stop == Some(self.events.len()) {
                return Err(IoAbort);
            }
            Ok(if op == Id as u8 {
                56
            } else if op == Write as u8 {
                SIZE
            } else {
                1
            })
        }
    }

    #[test]
    fn save_stops_at_each_callback_and_restarts() {
        let mut h = Probe {
            stop: None,
            events: Vec::new(),
        };
        assert!(save(&mut h).unwrap());
        let full = std::mem::take(&mut h.events);
        assert_eq!(full.len(), 158);
        assert_eq!(
            full[154..],
            [
                (Seek as u8, 0u32.wrapping_sub(600)),
                (Write as u8, 0),
                (Mark as u8, 0),
                (Close as u8, 0)
            ]
        );
        for n in 1..=full.len() {
            h.stop = Some(n);
            h.events.clear();
            assert!(save(&mut h).is_err());
            assert_eq!(h.events, full[..n]);
            h.stop = None;
            h.events.clear();
            assert!(save(&mut h).unwrap());
            assert_eq!(h.events, full);
        }
    }
}
