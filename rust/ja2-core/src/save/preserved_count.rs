//! Preserved enemy records. The native frame owns the file and detail object.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Op {
    Flag,
    Reset,
    Name,
    Delete,
    Zero,
    Open,
    Close,
    ReadY,
    Y,
    WorldY,
    Links,
    ReadX,
    X,
    WorldX,
    ReadSlots,
    Slots,
    Total,
    ReadTime,
    ReadZ,
    Z,
    WorldZ,
    Limit,
    Version,
    Detail,
    Class,
    Elite,
    Army,
    Admin,
    Creature,
    Tank,
    Jeep,
    Robot,
    IsTank,
    IsJeep,
    IsRobot,
    Increment,
    ReadTrailer,
    Trailer,
    Sector,
}
use Op::*;
type ResultOf<T> = Result<T, IoAbort>;
fn get(h: &mut impl Host, op: Op) -> ResultOf<u32> {
    h.event(op as u8, 0, false)
}

pub fn remove(h: &mut impl Host) -> ResultOf<bool> {
    if get(h, Flag)? != 0 {
        // A failed reset or delete does not roll back or stop the sequence.
        get(h, Reset)?;
        get(h, Name)?;
        get(h, Delete)?;
    }
    Ok(true)
}

fn records(h: &mut impl Host) -> ResultOf<bool> {
    if get(h, ReadY)? != 2 || get(h, Y)? != get(h, WorldY)? {
        return Ok(false);
    }
    // The link reader may have applied a prefix even when it reports failure.
    get(h, Links)?;
    if get(h, ReadX)? != 2 || get(h, X)? != get(h, WorldX)? || get(h, ReadSlots)? != 4 {
        return Ok(false);
    }
    let slots = get(h, Slots)? as i32;
    if slots > get(h, Total)? as i32
        || get(h, ReadTime)? != 4
        || get(h, ReadZ)? != 1
        || get(h, Z)? != get(h, WorldZ)?
    {
        return Ok(false);
    }
    if slots == 0 {
        return Ok(true);
    }
    if slots < 0 || slots >= get(h, Limit)? as i32 {
        return Ok(false);
    }
    for _ in 0..slots {
        let version = get(h, Version)?;
        if h.event(Detail as u8, version, false)? == 0 {
            return Ok(false);
        }
        let class = get(h, Class)?;
        for (kind, index, predicate) in [
            (Elite, 1, None),
            (Army, 2, None),
            (Admin, 3, None),
            (Creature, 4, None),
            (Tank, 5, Some(IsTank)),
            (Jeep, 6, Some(IsJeep)),
            (Robot, 0, Some(IsRobot)),
        ] {
            if class == get(h, kind)? {
                if let Some(test) = predicate {
                    if get(h, test)? == 0 {
                        break;
                    }
                }
                h.event(Increment as u8, index, false)?;
                break;
            }
        }
    }
    Ok(get(h, ReadTrailer)? == 1 && get(h, Trailer)? == get(h, Sector)?)
}

pub fn count(h: &mut impl Host) -> ResultOf<bool> {
    // Caller-visible order: robots, elites, regulars, admins, creatures, tanks, jeeps.
    for index in [0, 1, 2, 3, 5, 6, 4] {
        h.event(Zero as u8, index, false)?;
    }
    get(h, Name)?;
    if get(h, Open)? == 0 {
        return Ok(false);
    }
    let result = records(h);
    get(h, Close)?;
    result
}

#[cfg(test)]
mod tests {
    use super::*;
    #[derive(Default)]
    struct Probe {
        trace: Vec<(u8, u32)>,
        stop: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, map: bool) -> ResultOf<u32> {
            assert!(!map);
            self.trace.push((op, value));
            if self.trace.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(match op {
                n if n == ReadX as u8 || n == ReadY as u8 => 2,
                n if n == ReadSlots as u8 || n == ReadTime as u8 || n == Limit as u8 => 4,
                n if n == Links as u8 || n == Reset as u8 || n == Delete as u8 => 0,
                _ => 1,
            })
        }
    }
    #[test]
    fn ignored_status_and_published_prefix() {
        let mut h = Probe::default();
        assert!(remove(&mut h).unwrap());
        assert_eq!(h.trace, [Flag, Reset, Name, Delete].map(|op| (op as u8, 0)));
        h.trace.clear();
        assert!(count(&mut h).unwrap());
        assert!(h.trace.contains(&(Increment as u8, 1)));
        let trailer = h
            .trace
            .iter()
            .position(|v| v.0 == ReadTrailer as u8)
            .unwrap();
        h.trace.clear();
        h.stop = trailer + 1;
        assert!(count(&mut h).is_err());
        assert!(h.trace.contains(&(Increment as u8, 1)));
        assert_eq!(h.trace.last(), Some(&(Close as u8, 0)));
    }
    #[test]
    fn abort_and_retry() {
        let mut h = Probe::default();
        assert!(count(&mut h).unwrap());
        let full = std::mem::take(&mut h.trace);
        for stop in 1..=full.len() {
            h.stop = stop;
            assert!(count(&mut h).is_err());
            assert_eq!(h.trace[..stop], full[..stop]);
            assert_eq!(
                h.trace.len(),
                stop + usize::from(stop > 9 && stop < full.len())
            );
            h.trace.clear();
            h.stop = 0;
            assert!(count(&mut h).unwrap());
            assert_eq!(h.trace, full);
            h.trace.clear();
        }
    }
}
