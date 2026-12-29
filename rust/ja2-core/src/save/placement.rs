//! Soldier placements. Native frames own every pointer, cursor and pending allocation.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Op {
    Head,
    Kill,
    Remove,
    Reset,
    Original,
    ListHead,
    Node,
    AllocateBasic,
    Copy,
    First,
    Link,
    Tail,
    Increment,
    Present,
    Decrement,
    FreeBasic,
    FreeDetail,
    Soldier,
    Id,
    Tactical,
    Breakpoint,
    IsHead,
    IsTail,
    Advance,
    ClearPrev,
    ClearTail,
    Retreat,
    Unlink,
    FreeNode,
    Major,
    Old,
    Current,
    Patrol,
    Maximum,
    Detailed,
    Publish,
    Count,
    Limit,
    Prepare,
    ReadBasic,
    HasDetail,
    ReadDetail,
    Ready,
    Alternate,
    SelectOriginal,
    Init,
    Zero,
    Select,
    PatrolGrid,
    Start,
    Add,
    NodeId,
    Detail,
    DetailGrid,
    Insertion,
    AllocateDetail,
    Profile,
    Group,
    Cow,
    Draw,
    Play,
    Commit,
}
use Op::*;
type ResultOf<T> = Result<T, IoAbort>;
fn call(h: &mut impl Host, op: Op, arg: u32) -> ResultOf<u32> {
    h.event(op as u8, arg, false)
}
fn get(h: &mut impl Host, op: Op) -> ResultOf<u32> {
    call(h, op, 0)
}
fn yes(h: &mut impl Host, op: Op) -> ResultOf<bool> {
    Ok(get(h, op)? != 0)
}
fn list_head(h: &mut impl Host) -> ResultOf<()> {
    let original = get(h, Original)?;
    call(h, ListHead, original)?;
    Ok(())
}
pub fn init(h: &mut impl Host) -> ResultOf<bool> {
    if yes(h, Head)? {
        get(h, Kill)?;
    }
    yes(h, Reset)
}
pub fn kill(h: &mut impl Host) -> ResultOf<bool> {
    while yes(h, Head)? {
        get(h, Remove)?;
    }
    get(h, Reset)?;
    list_head(h)?;
    Ok(true)
}
pub fn add(h: &mut impl Host) -> ResultOf<bool> {
    if !yes(h, Node)? || !yes(h, AllocateBasic)? {
        return Ok(false);
    }
    get(h, Copy)?;
    if yes(h, Head)? {
        get(h, Link)?;
    } else {
        get(h, First)?;
        list_head(h)?;
    }
    get(h, Tail)?;
    if yes(h, Original)? {
        get(h, Increment)?;
    }
    Ok(true)
}
pub fn remove(h: &mut impl Host) -> ResultOf<bool> {
    if !yes(h, Present)? {
        return Ok(true);
    }
    if yes(h, Original)? {
        get(h, Decrement)?;
    }
    get(h, FreeBasic)?;
    get(h, FreeDetail)?;
    if yes(h, Soldier)? {
        let op = if get(h, Id)? >= 20 {
            Tactical
        } else {
            Breakpoint
        };
        get(h, op)?;
    }
    if yes(h, IsHead)? {
        get(h, Advance)?;
        let op = if yes(h, Head)? { ClearPrev } else { ClearTail };
        get(h, op)?;
        list_head(h)?;
    } else if yes(h, IsTail)? {
        get(h, Retreat)?;
    } else {
        get(h, Unlink)?;
    }
    yes(h, FreeNode)
}
pub fn basic(h: &mut impl Host) -> ResultOf<bool> {
    let op = if f32::from_bits(get(h, Major)?) < 7.0 {
        Old
    } else {
        Current
    };
    // Negative signed counts arrive sign-extended and exceed Maximum.
    Ok(yes(h, op)?
        && get(h, Patrol)? <= get(h, Maximum)?
        && get(h, Detailed)? <= 1
        && yes(h, Publish)?)
}
pub fn load(h: &mut impl Host) -> ResultOf<bool> {
    let n = get(h, Count)?;
    if n > get(h, Limit)? {
        return Ok(false);
    }
    call(h, Prepare, n)?;
    for i in 0..n {
        if call(h, ReadBasic, i)? == 0
            || (call(h, HasDetail, i)? != 0 && call(h, ReadDetail, i)? == 0)
        {
            return Ok(false);
        }
    }
    // LBE additions survive a later allocation failure, just as the already
    // inserted nodes do. Keep the cursor private until success.
    get(h, Ready)?;
    let count = get(h, Count)?;
    for op in [Alternate, Kill, SelectOriginal, Kill, Init] {
        get(h, op)?;
    }
    if count > n {
        return Ok(false);
    }
    if count == 0 {
        return Ok(true);
    }
    get(h, Zero)?;
    let grids = get(h, Maximum)?;
    let mut cow = false;
    for i in 0..count {
        call(h, Select, i)?;
        for j in 0..grids {
            call(h, PatrolGrid, j)?;
        }
        get(h, Start)?;
        if !yes(h, Add)? {
            return Ok(false);
        }
        call(h, NodeId, i)?;
        if yes(h, Detailed)? {
            call(h, Detail, i)?;
            for j in 0..grids {
                call(h, DetailGrid, j)?;
            }
            get(h, Insertion)?;
            if !yes(h, AllocateDetail)? {
                return Ok(false);
            }
            if yes(h, Profile)? {
                get(h, Group)?;
            }
        }
        cow |= yes(h, Cow)?;
    }
    if cow {
        let index = call(h, Draw, 3)?;
        call(h, Play, index.wrapping_add(1))?;
    }
    yes(h, Commit)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Probe {
        trace: Vec<(u8, u32)>,
        stop: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, arg: u32, map: bool) -> ResultOf<u32> {
            assert!(!map);
            self.trace.push((op, arg));
            if self.trace.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(if op == Head as u8 {
                0
            } else if op == Count as u8 || op == Limit as u8 || op == Draw as u8 {
                2
            } else {
                1
            })
        }
    }
    #[test]
    fn every_abort_stops_and_retries() {
        type Run = fn(&mut Probe) -> ResultOf<bool>;
        for run in [init as Run, kill, add, remove, basic, load] {
            let mut p = Probe {
                trace: vec![],
                stop: 0,
            };
            assert!(run(&mut p).unwrap());
            let full = std::mem::take(&mut p.trace);
            for i in 1..=full.len() {
                p.stop = i;
                assert!(run(&mut p).is_err());
                assert_eq!(p.trace, full[..i]);
                p.trace.clear();
                p.stop = 0;
                assert!(run(&mut p).unwrap());
                assert_eq!(p.trace, full);
                p.trace.clear();
            }
        }
    }
    #[test]
    fn parse_then_replace_then_single_sound() {
        let mut p = Probe {
            trace: vec![],
            stop: 0,
        };
        assert!(load(&mut p).unwrap());
        let filtered: Vec<_> = p
            .trace
            .into_iter()
            .filter(|(op, _)| {
                [
                    ReadDetail,
                    Ready,
                    Alternate,
                    Kill,
                    SelectOriginal,
                    Init,
                    NodeId,
                    Draw,
                    Play,
                    Commit,
                ]
                .iter()
                .any(|x| *x as u8 == *op)
            })
            .collect();
        assert_eq!(
            filtered,
            [
                (ReadDetail, 0),
                (ReadDetail, 1),
                (Ready, 0),
                (Alternate, 0),
                (Kill, 0),
                (SelectOriginal, 0),
                (Kill, 0),
                (Init, 0),
                (NodeId, 0),
                (NodeId, 1),
                (Draw, 3),
                (Play, 3),
                (Commit, 0)
            ]
            .map(|(op, i)| (op as u8, i))
        );
    }
}
