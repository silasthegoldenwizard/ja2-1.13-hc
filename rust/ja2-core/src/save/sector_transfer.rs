//! Sector item transfers. Each synchronous host owns its temporary list.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    Depth,
    Current,
    Count,
    CopyCurrent,
    Find,
    StoredCount,
    CopyStored,
    Resize,
    Live,
    Flags,
    Visible,
    Exists,
    Output,
    Amount,
    Replace,
    Clear,
    SourceLive,
    Source,
    Mark,
    Grid,
    Level,
    SetFlags,
    SetVisible,
    Height,
    Invalid,
    EntryFlag,
    Warn,
    CopyObject,
    Taboo,
    ClearTaboo,
    AddFlag,
    Update,
    Center,
    North,
    East,
    South,
    West,
    Missing,
    Isolated,
    First,
    Last,
    Soldier,
    Active,
    Alive,
    SameX,
    SameY,
    SameZ,
    Path,
    Primary,
    Flood,
    WorldLive,
    Trapped,
    Owned,
    Chalice,
    Location,
    Reachable,
    Raised,
    Adjacent,
    Cost,
    Allow,
    Deny,
    Loaded,
    Trash,
    Select,
    Nearest,
    Outside,
    Move,
    Lower,
    Pool,
}
use Action::*;
const REACHABLE: u32 = 0x200;
const IGNORE: u32 = 0x8000;
const ENTRY: u32 = 0x400;
const NONE: u32 = u32::MAX;
type Status = Result<bool, IoAbort>;

fn call(h: &mut impl Host, op: Action, i: u32) -> Result<u32, IoAbort> {
    h.event(op as u8, i, false)
}

fn snapshot(h: &mut impl Host, missing: u32) -> Result<u32, IoAbort> {
    if call(h, Find, 0)? == NONE {
        if missing != 0 {
            call(h, Resize, missing)?;
        }
        return Ok(missing);
    }
    let n = call(h, StoredCount, 0)?;
    call(h, CopyStored, 0)?;
    Ok(n)
}

pub fn movable(h: &mut impl Host) -> Status {
    let mut total = 0;
    if call(h, Depth, 0)? == 0 {
        let n = if call(h, Current, 0)? != 0 {
            let n = call(h, Count, 0)?;
            call(h, CopyCurrent, 0)?;
            n
        } else {
            snapshot(h, 0)?
        };
        for i in 0..n {
            if call(h, Live, i)? != 0
                && call(h, Flags, i)? & (REACHABLE | IGNORE) == REACHABLE
                && call(h, Visible, i)? as i32 > 0
                && call(h, Exists, i)? != 0
            {
                total += 1;
            }
        }
    }
    call(h, Output, total)?;
    Ok(true)
}

pub fn world(h: &mut impl Host) -> Status {
    append(h, true)
}
pub fn objects(h: &mut impl Host) -> Status {
    append(h, false)
}

fn append(h: &mut impl Host, world_items: bool) -> Status {
    let amount = call(h, Amount, 0)?;
    let replace = call(h, Replace, 0)? != 0;
    if amount == 0 && !replace {
        return Ok(true);
    }
    let mut n = snapshot(h, amount)?;
    if replace {
        for i in 0..n {
            call(h, Clear, i)?;
        }
    }
    let mut start = 0;
    for src in 0..amount {
        if world_items && call(h, SourceLive, src)? == 0 {
            continue;
        }
        let mut dst = start;
        while dst < n && call(h, Live, dst)? != 0 {
            dst += 1;
        }
        // Only a found hole updates the object routine's UINT16 hint.
        if world_items {
            start = dst;
        } else if dst < n {
            start = u32::from(dst as u16);
        }
        if dst == n {
            n = n.wrapping_add(amount - src);
            call(h, Resize, n)?;
        }
        call(h, Source, src)?;
        for field in [Mark, Grid, Level, SetFlags, SetVisible, Height] {
            call(h, field, dst)?;
        }
        if call(h, Invalid, dst)? != 0 && call(h, Flags, dst)? & ENTRY == 0 {
            call(h, EntryFlag, dst)?;
            // The original world-list diagnostic uses the source index in the destination.
            call(h, Warn, if world_items { src } else { dst })?;
        }
        call(h, CopyObject, dst)?;
        if !world_items {
            for flag in [0x4000, 0x2000] {
                if call(h, Taboo, flag)? != 0 {
                    call(h, ClearTaboo, flag)?;
                    call(h, AddFlag, dst)?;
                }
            }
        }
    }
    call(h, Update, n)?;
    Ok(true)
}

fn secondary(h: &mut impl Host) -> Result<u32, IoAbort> {
    let grid = call(h, Isolated, 0)?;
    if grid != NONE {
        let mut id = call(h, First, 0)?;
        while id <= call(h, Last, 0)? {
            if call(h, Soldier, id)? != 0
                && call(h, Active, 0)? != 0
                && call(h, Alive, 0)? != 0
                && call(h, SameX, 0)? != 0
                && call(h, SameY, 0)? != 0
                && call(h, SameZ, 0)? != 0
                && call(h, Path, grid)? != 0
            {
                return Ok(grid);
            }
            id += 1;
        }
    }
    Ok(NONE)
}

fn accessible(h: &mut impl Host, i: u32) -> Status {
    if call(h, Trapped, i)? != 0 || call(h, Owned, i)? != 0 || call(h, Chalice, i)? != 0 {
        return Ok(false);
    }
    let grid = call(h, Location, i)?;
    if call(h, Reachable, grid)? != 0 || call(h, Raised, i)? != 0 {
        return Ok(true);
    }
    for dir in [0, 2, 4, 6] {
        let next = call(h, Adjacent, dir)?;
        if next != grid
            && call(h, Reachable, next)? != 0
            && !matches!(call(h, Cost, dir)?, 252 | 254)
        {
            return Ok(true);
        }
    }
    Ok(false)
}

pub fn reach(h: &mut impl Host) -> Status {
    if call(h, Count, 0)? == 0 {
        return Ok(true);
    }
    let mut grid = NONE;
    for entry in [Center, North, East, South, West] {
        grid = call(h, entry, 0)?;
        if grid != NONE {
            break;
        }
    }
    if grid == NONE {
        call(h, Missing, 0)?;
        return Ok(true);
    }
    call(h, Primary, grid)?;
    let other = secondary(h)?;
    call(h, Flood, other)?;
    let mut i = 0;
    while i < call(h, Count, 0)? {
        if call(h, WorldLive, i)? != 0 {
            let op = if accessible(h, i)? { Allow } else { Deny };
            call(h, op, i)?;
        }
        i += 1;
    }
    Ok(true)
}

pub fn load(h: &mut impl Host) -> Status {
    let n = snapshot(h, 10)?;
    if call(h, Loaded, 0)? != 0 {
        call(h, Trash, 0)?;
    }
    for i in 0..n {
        if call(h, Live, i)? == 0 {
            continue;
        }
        call(h, Select, i)?;
        if call(h, Flags, i)? & 2 != 0 {
            let mut grid = call(h, Nearest, 5)?;
            if call(h, Outside, grid)? != 0 {
                grid = call(h, Nearest, 15)?;
            }
            if call(h, Outside, grid)? == 0 {
                call(h, Move, grid)?;
            }
        }
        if call(h, Flags, i)? & ENTRY != 0 {
            let center = call(h, Center, 0)?;
            call(h, Move, center)?;
            call(h, Lower, i)?;
        }
        call(h, Pool, i)?;
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[derive(Default)]
    struct Probe {
        events: Vec<(u8, u32)>,
        stop: Option<usize>,
    }

    impl Host for Probe {
        fn event(&mut self, op: u8, i: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map);
            self.events.push((op, i));
            if self.stop == Some(self.events.len()) {
                return Err(IoAbort);
            }
            Ok(if op == Flags as u8 {
                REACHABLE | ENTRY | 2
            } else if op == Nearest as u8 {
                NONE
            } else if op == Adjacent as u8 {
                i + 2
            } else if op == Cost as u8 {
                254
            } else if [
                Depth, Current, Replace, Trapped, Owned, Chalice, Raised, Reachable,
            ]
            .iter()
            .any(|a| op == *a as u8)
            {
                0
            } else {
                1
            })
        }
    }

    #[test]
    fn stop_at_each_event_then_retry() {
        let runs: [fn(&mut Probe) -> Status; 5] = [movable, world, objects, reach, load];
        for run in runs {
            let mut h = Probe::default();
            assert!(run(&mut h).unwrap());
            let expected = std::mem::take(&mut h.events);
            for n in 1..=expected.len() {
                h.stop = Some(n);
                assert!(run(&mut h).is_err());
                assert_eq!(h.events, expected[..n]);
                h.events.clear();
                h.stop = None;
                assert!(run(&mut h).unwrap());
                assert_eq!(h.events, expected);
                h.events.clear();
            }
        }
    }

    #[test]
    fn object_hint_truncates_only_after_a_hole() {
        struct Scan(Vec<u32>);
        impl Host for Scan {
            fn event(&mut self, op: u8, i: u32, _: bool) -> Result<u32, IoAbort> {
                if op == Live as u8 {
                    self.0.push(i);
                    return Ok(u32::from(i != 65537 || self.0.len() > 65538));
                }
                Ok(if op == StoredCount as u8 {
                    65539
                } else if op == Amount as u8 {
                    2
                } else {
                    0
                })
            }
        }
        let mut h = Scan(Vec::new());
        assert!(objects(&mut h).unwrap());
        assert_eq!(&h.0[65536..65540], &[65536, 65537, 1, 2]);
    }
}
