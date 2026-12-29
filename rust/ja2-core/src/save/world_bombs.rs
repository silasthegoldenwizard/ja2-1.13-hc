//! Native table and allocation, synchronous scalar operations only.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Capacity,
    Live,
    SetCapacity,
    Reallocate,
    ZeroTail,
    Publish,
    Output,
    FreeIndex,
    Mark,
    StoreItem,
    Argument,
    Clear,
    Item,
    Remove,
    Grid,
    Level,
    WantedLevel,
    Exists,
    Attachment,
    Tripwire,
    Known,
    Network,
    TileFlags,
}
use Action::*;
type Status = Result<bool, IoAbort>;
fn call(h: &mut impl Host, op: Action, i: u32) -> Result<u32, IoAbort> {
    h.event(op as u8, i, false)
}
fn output(h: &mut impl Host, value: u32) -> Status {
    call(h, Output, value)?;
    Ok(true)
}
pub fn free(h: &mut impl Host) -> Status {
    let old = call(h, Capacity, 0)?;
    for i in 0..old {
        if call(h, Live, i)? == 0 {
            return output(h, i);
        }
    }
    let size = old.wrapping_add(10);
    // The increased count survives even when realloc returns null.
    call(h, SetCapacity, size)?;
    if call(h, Reallocate, size)? == 0 {
        return output(h, u32::MAX);
    }
    call(h, ZeroTail, old)?;
    call(h, Publish, 0)?;
    output(h, old)
}
pub fn used(h: &mut impl Host) -> Status {
    let mut count = 0;
    for i in 0..call(h, Capacity, 0)? {
        count += u32::from(call(h, Live, i)? != 0);
    }
    output(h, count)
}
pub fn add(h: &mut impl Host) -> Status {
    let slot = call(h, FreeIndex, 0)?;
    // The original unsigned subscript is undefined on allocation failure.
    // Stop before any write. This is not a successful Add returning -1.
    if slot == u32::MAX {
        return Err(IoAbort);
    }
    call(h, Mark, slot)?;
    call(h, StoreItem, slot)?;
    output(h, slot)
}
pub fn remove(h: &mut impl Host) -> Status {
    let slot = call(h, Argument, 0)?;
    call(h, Clear, slot)?;
    Ok(true)
}
pub fn remove_item(h: &mut impl Host) -> Status {
    let target = call(h, Argument, 0)?;
    for i in 0..call(h, Capacity, 0)? {
        if call(h, Live, i)? != 0 && call(h, Item, i)? == target {
            call(h, Remove, i)?;
            break;
        }
    }
    Ok(true)
}
enum Filter {
    Any,
    Buried,
    Wire,
}
fn search(h: &mut impl Host, filter: Filter) -> Status {
    let grid = call(h, Argument, 0)?;
    let level = call(h, WantedLevel, 0)?;
    for i in 0..call(h, Capacity, 0)? {
        if call(h, Live, i)? == 0 {
            continue;
        }
        let item = call(h, Item, i)?;
        if call(h, Grid, item)? != grid || call(h, Level, item)? != level {
            continue;
        }
        let hit = match filter {
            Filter::Any => true,
            Filter::Buried => call(h, Exists, item)? != 0 && call(h, Attachment, item)? == 0,
            Filter::Wire => {
                call(h, Tripwire, item)? != 0
                    && (call(h, Known, 0)? == 0
                        || call(h, Network, item)? & 2 != 0
                        || call(h, TileFlags, grid)? & 8 != 0)
            }
        };
        if hit {
            let result = call(h, Item, i)?;
            return output(h, result);
        }
    }
    output(h, u32::MAX)
}
pub fn find(h: &mut impl Host) -> Status {
    search(h, Filter::Any)
}
pub fn buried(h: &mut impl Host) -> Status {
    search(h, Filter::Buried)
}
pub fn tripwire(h: &mut impl Host) -> Status {
    search(h, Filter::Wire)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Probe {
        steps: Vec<(Action, u32, u32)>,
        pos: usize,
        stop: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, flag: bool) -> Result<u32, IoAbort> {
            let (action, expected, reply) = self.steps[self.pos];
            assert_eq!((op, value, flag), (action as u8, expected, false));
            self.pos += 1;
            if self.pos == self.stop {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }
    #[test]
    fn allocation_boundary() {
        let mut h = Probe {
            steps: vec![
                (Capacity, 0, 1),
                (Live, 0, 255),
                (SetCapacity, 11, 0),
                (Reallocate, 11, 0),
                (Output, u32::MAX, 0),
            ],
            pos: 0,
            stop: 0,
        };
        assert!(matches!(free(&mut h), Ok(true)));
        assert_eq!(h.pos, 5);
        h.steps = vec![(FreeIndex, 0, u32::MAX)];
        h.pos = 0;
        assert!(add(&mut h).is_err());
        assert_eq!(h.pos, 1);
        h.steps = vec![
            (FreeIndex, 0, 0x80000000),
            (Mark, 0x80000000, 0),
            (StoreItem, 0x80000000, 0),
            (Output, 0x80000000, 0),
        ];
        for stop in 1..=4 {
            h.pos = 0;
            h.stop = stop;
            assert!(add(&mut h).is_err());
            assert_eq!(h.pos, stop);
            h.pos = 0;
            h.stop = 0;
            assert!(matches!(add(&mut h), Ok(true)));
            assert_eq!(h.pos, 4);
        }
    }
}
