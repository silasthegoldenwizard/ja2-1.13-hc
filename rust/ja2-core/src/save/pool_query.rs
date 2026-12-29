//! Read-only pool walks. Each native call keeps its own cursor and result slot.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Level,
    Ground,
    Roof,
    Clear,
    Node,
    Flags,
    Publish,
    NextNode,
    Lookup,
    Current,
    Next,
    Index,
    Wanted,
    Class,
    Visibility,
    Height,
    Structure,
    NestedHeight,
    Select,
    Output,
}
use Action::*;
type Status = Result<bool, IoAbort>;

fn read(h: &mut impl Host, action: Action) -> Result<u32, IoAbort> {
    h.event(action as u8, 0, false)
}

fn finish(h: &mut impl Host, value: u32) -> Status {
    h.event(Output as u8, value, false)?;
    Ok(true)
}

fn layer(h: &mut impl Host, head: Action) -> Status {
    read(h, head)?;
    read(h, Clear)?;
    while read(h, Node)? != 0 {
        if read(h, Flags)? & 0x0020_0000 != 0 {
            let present = read(h, Publish)?;
            return finish(h, present);
        }
        read(h, NextNode)?;
    }
    finish(h, 0)
}

pub fn lookup(h: &mut impl Host) -> Status {
    let level = read(h, Level)?;
    layer(h, if level == 0 { Ground } else { Roof })
}

pub fn ground(h: &mut impl Host) -> Status {
    layer(h, Ground)
}

pub fn roof(h: &mut impl Host) -> Status {
    layer(h, Roof)
}

pub fn class(h: &mut impl Host) -> Status {
    if read(h, Lookup)? != 0 {
        let mask = read(h, Wanted)?;
        while read(h, Current)? != 0 {
            if read(h, Class)? & mask != 0 {
                let index = read(h, Index)?;
                return finish(h, index);
            }
            read(h, Next)?;
        }
    }
    finish(h, u32::MAX)
}

pub fn index(h: &mut impl Host) -> Status {
    if read(h, Lookup)? != 0 {
        let wanted = read(h, Wanted)?;
        while read(h, Current)? != 0 {
            if read(h, Index)? == wanted {
                read(h, Select)?;
                break;
            }
            read(h, Next)?;
        }
    }
    Ok(true)
}

fn hidden(h: &mut impl Host, all: bool) -> Status {
    while read(h, Current)? != 0 {
        let hidden = read(h, Visibility)? as i8 == -4;
        if hidden != all {
            return finish(h, hidden.into());
        }
        read(h, Next)?;
    }
    finish(h, all.into())
}

pub fn any(h: &mut impl Host) -> Status {
    hidden(h, false)
}

pub fn all(h: &mut impl Host) -> Status {
    hidden(h, true)
}

pub fn height(h: &mut impl Host) -> Status {
    while read(h, Current)? != 0 {
        let value = read(h, Height)? as i8;
        if value > 0 {
            return finish(h, value as u32);
        }
        read(h, Next)?;
    }
    finish(h, 0)
}

pub fn structure(h: &mut impl Host) -> Status {
    let value = if read(h, Structure)? != 0 && read(h, Lookup)? == 1 {
        read(h, NestedHeight)?
    } else {
        0
    };
    finish(h, value)
}
