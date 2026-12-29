//! Bounded map records. Each recursive child gets its own native cursor and rollback.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Op {
    Major,
    Minor,
    CountRead,
    Count,
    Low,
    High,
    Limit,
    Resize,
    Child,
    Publish,
    Pod,
    Id,
    LastId,
    SetId,
    Counter,
    Cycle,
    Legacy,
    Slot,
    Slots,
    Convert,
    V6,
    V7,
    SaveVersion,
    CurrentMajor,
    CurrentMinor,
    Data,
    PreIts,
    Repair,
    Heat,
    Classic,
    Threshold,
    Depth,
    Begin,
    Item,
    MaxItems,
    Number,
    Action,
    BlowUp,
    Bomb,
    Active,
    Append,
    Node,
    Random,
    Create,
    Replace,
    Clear,
    Attach,
}
use Op::*;
type ResultOf<T> = Result<T, IoAbort>;
fn call(h: &mut impl Host, op: Op, value: u32) -> ResultOf<u32> {
    h.event(op as u8, value, false)
}
fn get(h: &mut impl Host, op: Op) -> ResultOf<u32> {
    call(h, op, 0)
}
fn ok(h: &mut impl Host, op: Op) -> ResultOf<bool> {
    Ok(get(h, op)? != 0)
}
fn version(h: &mut impl Host) -> ResultOf<(f32, u32)> {
    Ok((f32::from_bits(get(h, Major)?), get(h, Minor)?))
}
fn count(h: &mut impl Host, limited: bool) -> ResultOf<Option<u32>> {
    if !ok(h, CountRead)? {
        return Ok(None);
    }
    let n = get(h, Count)?;
    Ok(((n as i32) >= 0 && (!limited || n <= get(h, Limit)?)).then_some(n))
}
fn fits(h: &mut impl Host, n: u32, width: u64) -> ResultOf<bool> {
    // Direct children only: five POD bytes + count, plus two counters per inventory
    // slot. The stack lower bound is one data byte plus the attachment count.
    // Both halves belong to the same unmodified native size_t.
    let remaining = u64::from(get(h, Low)?) | (u64::from(get(h, High)?) << 32);
    Ok(u64::from(n) <= remaining / width)
}
fn children(h: &mut impl Host, n: u32, counters: bool) -> ResultOf<bool> {
    call(h, Resize, n)?;
    for i in 0..n {
        if call(h, Child, i)? == 0
            || (counters && (call(h, Counter, i)? == 0 || call(h, Cycle, i)? == 0))
        {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn lbe(h: &mut impl Host) -> ResultOf<bool> {
    let (major, minor) = version(h)?;
    // Original rejection predicate also admits NaN.
    if major < 6.0 || minor <= 26 || !ok(h, Begin)? || !ok(h, Pod)? {
        return Ok(false);
    }
    let Some(n) = count(h, true)? else {
        return Ok(false);
    };
    if !fits(h, n, 9)? {
        return Ok(false);
    }
    let id = get(h, Id)?;
    if id >= i32::MAX as u32 || !children(h, n, false)? {
        return Ok(false);
    }
    if id as i32 >= get(h, LastId)? as i32 {
        call(h, SetId, id + 1)?;
    }
    ok(h, Publish)
}

pub fn inventory(h: &mut impl Host) -> ResultOf<bool> {
    let Some(n) = count(h, true)? else {
        return Ok(false);
    };
    Ok(fits(h, n, 17)? && children(h, n, true)? && ok(h, Publish)?)
}
pub fn placement(h: &mut impl Host) -> ResultOf<bool> {
    let (major, minor) = version(h)?;
    if major >= 6.0 && minor > 26 {
        if !ok(h, if major < 7.0 { V6 } else { V7 })? || !ok(h, Child)? {
            return Ok(false);
        }
    } else {
        if !ok(h, Legacy)? {
            return Ok(false);
        }
        for i in 0..get(h, Slots)? {
            if call(h, Slot, i)? == 0 {
                return Ok(false);
            }
        }
        get(h, Convert)?;
    }
    ok(h, Publish)
}
pub fn stack(h: &mut impl Host) -> ResultOf<bool> {
    let (major, minor) = version(h)?;
    if get(h, SaveVersion)? < 102
        && (major != f32::from_bits(get(h, CurrentMajor)?) || minor != get(h, CurrentMinor)?)
    {
        return Ok(false);
    }
    let op = if major >= 8. && minor >= 31 {
        Data
    } else if major >= 7. && minor >= 31 {
        PreIts
    } else if major >= 7. && minor >= 30 {
        Repair
    } else if major >= 7. && minor >= 28 {
        Heat
    } else {
        Classic
    };
    if !ok(h, op)? {
        return Ok(false);
    }
    if matches!(op, Heat) {
        get(h, Threshold)?;
    }
    let Some(n) = count(h, false)? else {
        return Ok(false);
    };
    Ok(fits(h, n, 9)? && children(h, n, false)? && ok(h, Publish)?)
}
pub fn object(h: &mut impl Host) -> ResultOf<bool> {
    if get(h, Depth)? > 64 || !ok(h, Begin)? {
        return Ok(false);
    }
    let (major, minor) = version(h)?;
    if major >= 6.0 && minor > 26 {
        if !ok(h, Pod)? || get(h, Item)? >= get(h, MaxItems)? {
            return Ok(false);
        }
        let Some(n) = count(h, true)? else {
            return Ok(false);
        };
        if (n == 0 && get(h, Item)? != 0) || n < get(h, Number)? || !fits(h, n, 5)? {
            return Ok(false);
        }
        call(h, Resize, n)?;
        for i in 0..n {
            if call(h, Child, i)? == 0
                || (ok(h, Action)? && ok(h, BlowUp)? && get(h, Bomb)? >= get(h, MaxItems)?)
            {
                return Ok(false);
            }
            if call(h, Active, i)? != 0 {
                get(h, Append)?;
                if !ok(h, Node)? {
                    return Ok(false);
                }
            }
        }
        if ok(h, Random)? {
            if n == 0 {
                return Ok(false);
            }
            let result = if ok(h, Create)? { Replace } else { Clear };
            get(h, result)?;
        }
    } else if !ok(h, Legacy)? {
        return Ok(false);
    }
    get(h, Attach)?;
    ok(h, Publish)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Probe {
        trace: Vec<(u8, u32)>,
        values: [u32; 48],
        stop: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, map: bool) -> ResultOf<u32> {
            assert!(!map);
            self.trace.push((op, value));
            if self.trace.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(self.values[op as usize])
        }
    }
    type Reader = fn(&mut Probe) -> ResultOf<bool>;
    fn probe() -> Probe {
        let mut p = Probe {
            trace: vec![],
            values: [1; 48],
            stop: 0,
        };
        for (op, value) in [
            (Major, 8f32.to_bits()),
            (Minor, 31),
            (SaveVersion, 187),
            (Count, 2),
            (Limit, 2),
            (MaxItems, 20),
            (High, 0),
            (Low, 34),
        ] {
            p.values[op as usize] = value;
        }
        p
    }
    #[test]
    fn minimum_width_and_full_remaining() {
        for (read, width) in [(inventory as Reader, 17), (stack, 9), (lbe, 9), (object, 5)] {
            for (hi, lo, success) in [
                (0, width * 2 - 1, false),
                (0, width * 2, true),
                (1, 0, true),
                (u32::MAX, u32::MAX, true),
            ] {
                let mut p = probe();
                p.values[Low as usize] = lo;
                p.values[High as usize] = hi;
                assert_eq!(read(&mut p).unwrap(), success);
                assert_eq!(p.trace.contains(&(Resize as u8, 2)), success);
            }
            let mut p = probe();
            p.values[Count as usize] = u32::MAX;
            assert!(!read(&mut p).unwrap());
            assert!(!p.trace.iter().any(|e| e.0 == Low as u8));
        }
    }
    #[test]
    fn abort_stops_each_reader_and_retry_repeats() {
        for read in [inventory as Reader, stack, lbe, object, placement] {
            let mut p = probe();
            assert!(read(&mut p).unwrap());
            let full = std::mem::take(&mut p.trace);
            assert_eq!(full.last(), Some(&(Publish as u8, 0)));
            for i in 1..=full.len() {
                p.stop = i;
                assert!(read(&mut p).is_err());
                assert_eq!(p.trace, full[..i]);
                p.trace.clear();
                p.stop = 0;
                assert!(read(&mut p).unwrap());
                assert_eq!(p.trace, full);
                p.trace.clear();
            }
        }
    }
}
