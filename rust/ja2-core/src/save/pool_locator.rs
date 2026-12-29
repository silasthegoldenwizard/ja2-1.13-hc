//! Flash slots are borrowed through a call-local native cursor.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Count,
    Capacity,
    SetCount,
    Select,
    Allocated,
    SetAllocated,
    ResultValue,
    SetColor,
    AddSlot,
    SetTimer,
    FreeSlot,
    SetPool,
    SetFrame,
    Clock,
    SetTime,
    SetCallback,
    InputFlags,
    LockMask,
    SetFlags,
    HasPool,
    Matches,
    HasCallback,
    Invoke,
    Done,
    Reset,
    Flags,
    Locked,
    LoadPool,
    LastTime,
    Frame,
    Color,
    RemoveSlot,
    Render,
    RecountSlots,
}
use Action::*;
type Status = Result<bool, IoAbort>;

fn read(h: &mut impl Host, action: Action) -> Result<u32, IoAbort> {
    h.event(action as u8, 0, false)
}

fn write(h: &mut impl Host, action: Action, value: u32) -> Result<(), IoAbort> {
    h.event(action as u8, value, false)?;
    Ok(())
}

fn finish(h: &mut impl Host, value: u32) -> Status {
    write(h, ResultValue, value)?;
    Ok(true)
}

pub fn set(h: &mut impl Host) -> Status {
    write(h, SetColor, 59)?;
    let slot = read(h, AddSlot)?;
    write(h, SetTimer, slot)?;
    Ok(true)
}

pub fn free(h: &mut impl Host) -> Status {
    let count = read(h, Count)?;
    for i in 0..count {
        write(h, Select, i)?;
        if read(h, Allocated)? == 0 {
            return finish(h, i);
        }
    }
    if count < read(h, Capacity)? {
        write(h, SetCount, count + 1)?;
        finish(h, count)
    } else {
        finish(h, u32::MAX)
    }
}

pub fn recount(h: &mut impl Host) -> Status {
    // The original leaves the high-water mark unchanged if all slots are free.
    for i in (0..read(h, Count)?).rev() {
        write(h, Select, i)?;
        if read(h, Allocated)? != 0 {
            write(h, SetCount, i + 1)?;
            break;
        }
    }
    Ok(true)
}

pub fn add(h: &mut impl Host) -> Status {
    let i = read(h, FreeSlot)?;
    if i != u32::MAX {
        let flags = read(h, InputFlags)? | read(h, LockMask)?;
        write(h, Select, i)?;
        read(h, SetPool)?;
        write(h, SetFrame, 0)?;
        let now = read(h, Clock)?;
        write(h, SetTime, now)?;
        read(h, SetCallback)?;
        write(h, SetAllocated, 1)?;
        write(h, SetFlags, flags)?;
    }
    finish(h, i)
}

pub fn remove(h: &mut impl Host) -> Status {
    if read(h, HasPool)? == 0 {
        return finish(h, 0);
    }
    for i in 0..read(h, Count)? {
        write(h, Select, i)?;
        if read(h, Allocated)? != 0 && read(h, Matches)? != 0 {
            write(h, SetAllocated, 0)?;
            if read(h, HasCallback)? != 0 {
                read(h, Invoke)?;
            }
            break;
        }
    }
    finish(h, 1)
}

fn update(h: &mut impl Host) -> Result<(), IoAbort> {
    let flags = read(h, Flags)?;
    let mask = read(h, LockMask)?;
    if flags & mask != 0 {
        if read(h, Locked)? != 0 {
            return Ok(());
        }
        write(h, SetFlags, flags & !mask)?;
    }
    read(h, LoadPool)?;
    let now = read(h, Clock)?;
    if now.wrapping_sub(read(h, LastTime)?) > 80 {
        write(h, SetTime, now)?;
        let frame = (read(h, Frame)? as i8).wrapping_add(1);
        write(h, SetFrame, frame as u32)?;
        if frame == 5 {
            write(h, SetFrame, 0)?;
        }
    }
    let color = (read(h, Color)? as i8).wrapping_sub(1);
    write(h, SetColor, color as u32)?;
    if color == 1 {
        write(h, SetColor, 0)?;
        read(h, RemoveSlot)?;
        read(h, Render)?;
    }
    Ok(())
}

pub fn handle(h: &mut impl Host) -> Status {
    if read(h, Done)? != 0 {
        read(h, Reset)?;
        let mut i = 0;
        // Removal callbacks can reuse a slot and change the loop bound.
        while i < read(h, Count)? {
            write(h, Select, i)?;
            if read(h, Allocated)? != 0 {
                update(h)?;
            }
            i += 1;
        }
        read(h, RecountSlots)?;
    }
    Ok(true)
}
