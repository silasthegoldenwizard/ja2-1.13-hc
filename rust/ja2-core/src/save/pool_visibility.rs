//! Visibility transitions over borrowed native pool and level-node cursors.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Lookup,
    Current,
    Next,
    Rewind,
    World,
    Item,
    Ownership,
    TriggerId,
    Threshold,
    SetWorld,
    SetPool,
    ClearHeight,
    ClearChance,
    ClearDontRender,
    Notify,
    Node,
    NodeFlags,
    ItemMask,
    ShowThrough,
    Glow,
    Dynamic,
    NextNode,
    Level,
    Ground,
    Roof,
    Mark,
    Obscured,
    WantsLocator,
    Locator,
    TurnOn,
    ResultValue,
}
use Action::*;
type Status = Result<bool, IoAbort>;
const HIDDEN_ITEM: i32 = -4;
const BURIED: i32 = -3;
const HIDDEN_IN_OBJECT: i32 = -2;
const INVISIBLE: i32 = -1;
const VISIBLE: i32 = 1;

fn call(h: &mut impl Host, op: Action) -> Result<u32, IoAbort> {
    h.event(op as u8, 0, false)
}

fn put(h: &mut impl Host, op: Action, value: i32) -> Result<(), IoAbort> {
    h.event(op as u8, value as u32, false)?;
    Ok(())
}

pub fn look(h: &mut impl Host) -> Status {
    let mut found = false;
    if call(h, Lookup)? != 0 {
        while call(h, Current)? != 0 {
            if call(h, World)? as i32 == HIDDEN_ITEM && call(h, Item)? != call(h, Ownership)? {
                put(h, SetWorld, INVISIBLE)?;
                found = true;
            }
            call(h, Next)?;
        }
    }
    if found {
        // A hidden ACTION_ITEM counts as found even if TurnOn changes nothing.
        put(h, TurnOn, INVISIBLE)?;
    }
    put(h, ResultValue, i32::from(found))?;
    Ok(true)
}

pub fn reveal(h: &mut impl Host) -> Status {
    call(h, Lookup)?;
    while call(h, Current)? != 0 {
        if call(h, World)? as i32 != BURIED {
            put(h, SetWorld, VISIBLE)?;
            call(h, ClearHeight)?;
            call(h, ClearChance)?;
            call(h, ClearDontRender)?;
        }
        call(h, Next)?;
    }
    call(h, Notify)?;
    Ok(true)
}

pub fn loop_nodes(h: &mut impl Host) -> Status {
    while call(h, Node)? != 0 {
        if call(h, NodeFlags)? & call(h, ItemMask)? != 0 {
            call(h, ShowThrough)?;
            if call(h, Glow)? != 0 {
                call(h, Dynamic)?;
            }
        }
        call(h, NextNode)?;
    }
    Ok(true)
}

pub fn obscured(h: &mut impl Host) -> Status {
    let layer = if call(h, Level)? == 0 { Ground } else { Roof };
    call(h, layer)?;
    call(h, Mark)?;
    Ok(true)
}

fn show_pool(h: &mut impl Host) -> Result<(), IoAbort> {
    call(h, Rewind)?;
    while call(h, Current)? != 0 {
        put(h, SetPool, VISIBLE)?;
        call(h, Next)?;
    }
    call(h, Obscured)?;
    Ok(())
}

pub fn on(h: &mut impl Host) -> Status {
    let mut changed = false;
    while call(h, Current)? != 0 {
        let visibility = call(h, World)? as i32;
        if visibility != VISIBLE
            && call(h, Item)? != call(h, TriggerId)?
            && visibility >= call(h, Threshold)? as i32
            && call(h, Item)? != call(h, Ownership)?
        {
            put(h, SetWorld, VISIBLE)?;
            changed = true;
        }
        call(h, Next)?;
    }
    if changed {
        show_pool(h)?;
        if call(h, WantsLocator)? != 0 {
            call(h, Locator)?;
        }
    }
    put(h, ResultValue, i32::from(changed))?;
    Ok(true)
}

pub fn hidden(h: &mut impl Host) -> Status {
    while call(h, Current)? != 0 {
        put(h, SetWorld, HIDDEN_IN_OBJECT)?;
        put(h, SetPool, HIDDEN_IN_OBJECT)?;
        call(h, Next)?;
    }
    Ok(true)
}

/// The caller supplies a valid head for both obscured-flag passes.
pub fn adjust(h: &mut impl Host) -> Status {
    let mut visible = false;
    while call(h, Current)? != 0 {
        put(h, SetPool, INVISIBLE)?;
        visible |= call(h, World)? as i32 == VISIBLE;
        call(h, Next)?;
    }
    call(h, Obscured)?;
    if visible {
        show_pool(h)?;
    }
    Ok(true)
}
