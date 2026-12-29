//! Location, display and pickup decisions over a borrowed native pool cursor.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Lookup,
    Current,
    Next,
    Index,
    Item,
    Wanted,
    Marbles,
    HasOutput,
    Publish,
    Flags,
    Height,
    Level,
    Visibility,
    Team,
    Player,
    Display,
    ResultValue,
}
use Action::*;
type Status = Result<bool, IoAbort>;

fn read(h: &mut impl Host, action: Action) -> Result<u32, IoAbort> {
    h.event(action as u8, 0, false)
}

fn finish(h: &mut impl Host, value: u32) -> Status {
    h.event(ResultValue as u8, value, false)?;
    Ok(true)
}

enum Search {
    Index,
    Item,
    Marbles,
}

fn find(h: &mut impl Host, search: Search) -> Status {
    if read(h, Lookup)? != 0 {
        while read(h, Current)? != 0 {
            let found = match search {
                Search::Index => read(h, Index)? == read(h, Wanted)?,
                Search::Item => read(h, Item)? == read(h, Wanted)?,
                Search::Marbles => read(h, Marbles)? != 0,
            };
            if found {
                if !matches!(search, Search::Index) && read(h, HasOutput)? != 0 {
                    read(h, Publish)?;
                }
                return finish(h, 1);
            }
            read(h, Next)?;
        }
    }
    finish(h, 0)
}

pub fn exists(h: &mut impl Host) -> Status {
    find(h, Search::Index)
}

pub fn item_type(h: &mut impl Host) -> Status {
    find(h, Search::Item)
}

pub fn marbles(h: &mut impl Host) -> Status {
    find(h, Search::Marbles)
}

pub fn count(h: &mut impl Host) -> Status {
    let mut total = 0i32;
    while read(h, Current)? != 0 {
        if read(h, Display)? != 0 {
            total += 1;
        }
        read(h, Next)?;
    }
    // Original return expression converts to UINT16 before returning INT16.
    finish(h, u32::from(total as u16))
}

const SHOW_ALL_ITEMS: u32 = 0x10;
const VISIBLE: u32 = 1;

pub fn visible(h: &mut impl Host) -> Status {
    if read(h, Flags)? & SHOW_ALL_ITEMS != 0 {
        return finish(h, 1);
    }
    while read(h, Current)? != 0 {
        if read(h, Height)? == read(h, Level)? && read(h, Visibility)? == VISIBLE {
            return finish(h, 1);
        }
        read(h, Next)?;
    }
    finish(h, 0)
}

fn allowed(h: &mut impl Host, pickup: bool) -> Status {
    if read(h, Flags)? & SHOW_ALL_ITEMS != 0 {
        return finish(h, 1);
    }
    if (!pickup || read(h, Team)? == read(h, Player)?) && read(h, Visibility)? != VISIBLE {
        return finish(h, 0);
    }
    let height = read(h, Height)?;
    let level = read(h, Level)?;
    finish(h, u32::from(height == level || level == u32::MAX))
}

pub fn display(h: &mut impl Host) -> Status {
    allowed(h, false)
}

pub fn pickup(h: &mut impl Host) -> Status {
    allowed(h, true)
}
