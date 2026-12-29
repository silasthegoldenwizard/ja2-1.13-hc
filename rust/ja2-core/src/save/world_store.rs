//! Storage for unloaded sectors. The host owns the size_t cursor and all vectors.
use super::{object_write::Host, IoAbort};

#[repr(u8)]
#[derive(Clone, Copy)]
enum Action {
    HasSector,
    Matches,
    Index,
    Next,
    Output,
    PushSector,
    PushCount,
    PushItems,
    EraseSector,
    EraseCount,
    EraseItems,
    InputCount,
    Remove,
    ResetFlag,
    Contains,
    Find,
    ReplaceCount,
    ReplaceItems,
    Add,
    SetFlag,
    Visible,
    Objects,
    Publish,
    ClearSectors,
    ClearCounts,
    ClearItems,
    Count,
    HasItems,
    SizeLow,
    Exists,
    EraseItem,
    Nonempty,
    ResizeCount,
    ResetStoredFlag,
}
use Action::*;

type Status = Result<bool, IoAbort>;

fn call(h: &mut impl Host, op: Action, value: u32) -> Result<u32, IoAbort> {
    h.event(op as u8, value, false)
}

fn sequence(h: &mut impl Host, ops: &[Action]) -> Status {
    for &op in ops {
        call(h, op, 0)?;
    }
    Ok(true)
}

fn search(h: &mut impl Host, index: bool) -> Status {
    let mut result = if index { u32::MAX } else { 0 };
    while call(h, HasSector, 0)? != 0 {
        if call(h, Matches, 0)? != 0 {
            result = if index { call(h, Index, 0)? } else { 1 };
            break;
        }
        call(h, Next, 0)?;
    }
    call(h, Output, result)?;
    Ok(true)
}

pub fn find(h: &mut impl Host) -> Status {
    search(h, true)
}

pub fn contains(h: &mut impl Host) -> Status {
    search(h, false)
}

pub fn add(h: &mut impl Host) -> Status {
    sequence(h, &[PushSector, PushCount, PushItems])
}

fn erase(h: &mut impl Host) -> Status {
    sequence(h, &[EraseSector, EraseCount, EraseItems])
}

pub fn remove(h: &mut impl Host) -> Status {
    while call(h, HasSector, 0)? != 0 {
        if call(h, Matches, 0)? != 0 {
            erase(h)?;
        }
        // The original loop skips the successor shifted into the erased slot.
        call(h, Next, 0)?;
    }
    Ok(true)
}

pub fn update(h: &mut impl Host) -> Status {
    let n = call(h, InputCount, 0)?;
    if n == 0 {
        sequence(h, &[Remove, ResetFlag])?;
    } else if call(h, Contains, 0)? != 0 {
        let index = call(h, Find, 0)?;
        call(h, ReplaceCount, index)?;
        call(h, ReplaceItems, index)?;
    } else {
        sequence(h, &[Add, SetFlag])?;
    }
    let mut visible = 0u32;
    for i in 0..n {
        if call(h, Visible, i)? != 0 {
            visible = visible.wrapping_add(call(h, Objects, i)?);
        }
    }
    call(h, Publish, visible)?;
    Ok(true)
}

pub fn clear(h: &mut impl Host) -> Status {
    sequence(h, &[ClearSectors, ClearCounts, ClearItems])
}

pub fn amount(h: &mut impl Host) -> Status {
    let index = call(h, Find, 0)?;
    let count = if index == u32::MAX {
        0
    } else {
        call(h, Count, index)?
    };
    call(h, Output, count)?;
    Ok(true)
}

pub fn prune(h: &mut impl Host) -> Status {
    while call(h, HasItems, 0)? != 0 {
        // INT32 j = items.size() - 1; the later emptiness check uses full size_t.
        let mut j = call(h, SizeLow, 0)?.wrapping_sub(1) as i32;
        while j >= 0 {
            if call(h, Exists, j as u32)? == 0 {
                call(h, EraseItem, j as u32)?;
            }
            j -= 1;
        }
        if call(h, Nonempty, 0)? != 0 {
            let size = call(h, SizeLow, 0)?;
            call(h, ResizeCount, size)?;
        } else {
            call(h, ResetStoredFlag, 0)?;
            erase(h)?;
        }
        call(h, Next, 0)?;
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Probe<'a> {
        steps: &'a [(Action, u32, u32)],
        pos: usize,
        stop: usize,
    }

    impl Host for Probe<'_> {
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

    fn check<'a>(run: fn(&mut Probe<'a>) -> Status, steps: &'a [(Action, u32, u32)]) {
        for stop in 1..=steps.len() {
            let mut probe = Probe {
                steps,
                pos: 0,
                stop,
            };
            assert!(run(&mut probe).is_err());
            assert_eq!(probe.pos, stop);
            probe.pos = 0;
            probe.stop = 0;
            assert!(matches!(run(&mut probe), Ok(true)));
            assert_eq!(probe.pos, steps.len());
        }
    }

    #[test]
    fn signed_indices_and_wrapping_counts() {
        check(
            find,
            &[
                (HasSector, 0, 1),
                (Matches, 0, 1),
                (Index, 0, u32::MAX),
                (Output, u32::MAX, 0),
            ],
        );
        check(
            contains,
            &[(HasSector, 0, 1), (Matches, 0, 1), (Output, 1, 0)],
        );
        check(amount, &[(Find, 0, u32::MAX), (Output, 0, 0)]);
        check(
            amount,
            &[
                (Find, 0, 0),
                (Count, 0, 0x80000000),
                (Output, 0x80000000, 0),
            ],
        );
        check(
            update,
            &[
                (InputCount, 0, 2),
                (Contains, 0, 1),
                (Find, 0, 3),
                (ReplaceCount, 3, 0),
                (ReplaceItems, 3, 0),
                (Visible, 0, 2),
                (Objects, 0, u32::MAX),
                (Visible, 1, 1),
                (Objects, 1, 2),
                (Publish, 1, 0),
            ],
        );
        for size in [0, 0x80000001, u32::MAX] {
            check(
                prune,
                &[
                    (HasItems, 0, 1),
                    (SizeLow, 0, size),
                    (Nonempty, 0, 1),
                    (SizeLow, 0, size),
                    (ResizeCount, size, 0),
                    (Next, 0, 0),
                    (HasItems, 0, 0),
                ],
            );
        }
        let steps = [
            (HasItems, 0, 1),
            (SizeLow, 0, 0x80000000),
            (Exists, 0x7fffffff, 0),
        ];
        let mut probe = Probe {
            steps: &steps,
            pos: 0,
            stop: 3,
        };
        assert!(prune(&mut probe).is_err());
        assert_eq!(probe.pos, 3);
    }
}
