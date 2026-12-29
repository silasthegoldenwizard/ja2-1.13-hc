//! Soldier-init traversal. The native frame keeps both the cursor and the
//! node being spliced. Neither addresses nor node IDs serve as Rust handles.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Op {
    Head,
    Tail,
    Next,
    Prev,
    Occupied,
    Priority,
    Detail,
    Profile,
    Target,
    Fredo,
    Found,
    Total,
    Original,
    Alternate,
    HasNext,
    SetTail,
    AtHead,
    AtTail,
    Save,
    AdvanceHead,
    RetreatTail,
    Detach,
    Append,
    Prepend,
    PublishHead,
}
use Op::*;
type ResultOf<T> = Result<T, IoAbort>;
fn get(h: &mut impl Host, op: Op) -> ResultOf<u32> {
    h.event(op as u8, 0, false)
}
fn yes(h: &mut impl Host, op: Op) -> ResultOf<bool> {
    Ok(get(h, op)? != 0)
}

pub fn count(h: &mut impl Host) -> ResultOf<bool> {
    let mut n = 0u32;
    let mut more = yes(h, Head)?;
    while more {
        if yes(h, Occupied)? {
            n = n.wrapping_add(1);
        }
        more = yes(h, Next)?;
    }
    h.event(Total as u8, n, false)?;
    Ok(true)
}
fn select(h: &mut impl Host, which: Op) -> ResultOf<bool> {
    get(h, which)?;
    // An empty selection intentionally retains the previous tail. Never follow it.
    if yes(h, Head)? {
        while yes(h, HasNext)? {
            get(h, Next)?;
        }
        get(h, SetTail)?;
    }
    Ok(true)
}
pub fn original(h: &mut impl Host) -> ResultOf<bool> {
    select(h, Original)
}
pub fn alternate(h: &mut impl Host) -> ResultOf<bool> {
    select(h, Alternate)
}

fn find(h: &mut impl Host, target: u32) -> ResultOf<bool> {
    let mut more = yes(h, Head)?;
    while more {
        if yes(h, Detail)? && get(h, Profile)? == target {
            return Ok(true);
        }
        more = yes(h, Next)?;
    }
    Ok(false)
}
pub fn profile(h: &mut impl Host) -> ResultOf<bool> {
    // The host widens both native argument types before the comparison.
    let target = get(h, Target)?;
    if find(h, target)? {
        get(h, Found)?;
    }
    Ok(true)
}
pub fn sort(h: &mut impl Host) -> ResultOf<bool> {
    if !yes(h, Head)? {
        return Ok(true);
    }
    let fredo = get(h, Fredo)?;
    find(h, fredo)?;
    let mut more = yes(h, Tail)?;
    while more {
        if yes(h, Occupied)? && !yes(h, AtTail)? {
            get(h, Save)?;
            if yes(h, AtHead)? {
                if !yes(h, HasNext)? {
                    get(h, SetTail)?;
                    return Ok(true);
                }
                get(h, AdvanceHead)?;
                get(h, PublishHead)?;
            }
            more = yes(h, Prev)?;
            get(h, Detach)?;
            get(h, Append)?;
        } else {
            more = yes(h, Prev)?;
        }
    }
    // Restart at the current head for each pass. Moving each match to the
    // front reverses matches, including on subsequent calls to sort.
    for (priority, detail) in [(false, true), (true, false), (true, true)] {
        more = yes(h, Head)?;
        while more {
            if !yes(h, Occupied)?
                && yes(h, Priority)? == priority
                && yes(h, Detail)? == detail
                && !yes(h, AtHead)?
            {
                get(h, Save)?;
                if yes(h, AtTail)? {
                    get(h, RetreatTail)?;
                }
                more = yes(h, Next)?;
                get(h, Detach)?;
                get(h, Prepend)?;
                get(h, PublishHead)?;
            } else {
                more = yes(h, Next)?;
            }
        }
    }
    find(h, fredo)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Probe {
        trace: Vec<u8>,
        stop: usize,
        target: u32,
        empty: bool,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, _: u32, map: bool) -> ResultOf<u32> {
            assert!(!map);
            self.trace.push(op);
            if self.trace.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(match op {
                x if x == Head as u8 || x == Tail as u8 => u32::from(!self.empty),
                x if x == Next as u8 || x == Prev as u8 || x == HasNext as u8 => 0,
                x if x == Target as u8 => self.target,
                _ => 1,
            })
        }
    }
    fn probe() -> Probe {
        Probe {
            trace: vec![],
            stop: 0,
            target: 1,
            empty: false,
        }
    }
    #[test]
    fn empty_ignores_tail_and_wide_queries_do_not_alias() {
        let mut p = probe();
        p.empty = true;
        alternate(&mut p).unwrap();
        sort(&mut p).unwrap();
        assert_eq!(p.trace, [Alternate, Head, Head].map(|op| op as u8));
        p.empty = false;
        p.target = 257;
        profile(&mut p).unwrap();
        assert!(!p.trace.contains(&(Found as u8)));
        p.target = 1;
        profile(&mut p).unwrap();
        assert_eq!(p.trace.last(), Some(&(Found as u8)));
    }
    #[test]
    fn abort_stops_before_next_event_and_retry_restarts() {
        type Run = fn(&mut Probe) -> ResultOf<bool>;
        for run in [count as Run, original, alternate, sort, profile] {
            let mut p = probe();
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
}
