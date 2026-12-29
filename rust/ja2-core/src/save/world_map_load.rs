//! Map cursor and item selection. The host owns the reusable item, buffer and world.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Op {
    Major,
    Minor,
    Legacy,
    OldPod,
    ShortId,
    Pod,
    Object,
    Trash,
    Count,
    Loading,
    Editor,
    Skip,
    Read,
    Translate,
    Owner,
    Always,
    Chance,
    Draw,
    Override,
    Flags,
    SciFi,
    Action,
    Unarmed,
    Small,
    Large,
    Disarm,
    Bury,
    ClearDetonator,
    Hidden,
    Trap,
    Mine,
    Flare,
    Klaxon,
    Arm,
    MarkArmed,
    EnemyMine,
    Threshold,
    Status,
    Repair,
    Insert,
    Publish,
    Terrorists,
    X,
    Y,
    Z,
    Queen,
}
use Op::*;

type Result32 = Result<u32, IoAbort>;
fn get(h: &mut impl Host, op: Op) -> Result32 {
    h.event(op as u8, 0, false)
}

fn version(h: &mut impl Host) -> Result<Option<f32>, IoAbort> {
    let major = f32::from_bits(get(h, Major)?);
    // The outer entry takes an int; the item overload receives its narrowed byte.
    Ok((major >= 6.0 && get(h, Minor)? as i32 > 26).then_some(major))
}

pub fn item(h: &mut impl Host) -> Result<bool, IoAbort> {
    if let Some(major) = version(h)? {
        let pod = if major < 7.0 {
            OldPod
        } else if major < 8.0 {
            ShortId
        } else {
            Pod
        };
        get(h, pod)?;
        // The original overload ignores a normal false return from OBJECTTYPE::Load.
        get(h, Object)?;
    } else {
        get(h, Legacy)?;
    }
    Ok(true)
}

fn selected(h: &mut impl Host) -> Result<bool, IoAbort> {
    if get(h, Editor)? == 0
        && get(h, Chance)? > h.event(Draw as u8, 100, false)?
        && (get(h, Override)? == 0 || get(h, Override)? < h.event(Draw as u8, 100, false)?)
    {
        return Ok(false);
    }
    if get(h, Editor)? != 0 {
        return Ok(true);
    }
    Ok(!(get(h, Flags)? & 0x80 != 0 && get(h, SciFi)? == 0
        || get(h, Flags)? & 0x100 != 0 && get(h, SciFi)? != 0))
}

fn place(h: &mut impl Host) -> Result<(), IoAbort> {
    if get(h, Action)? != 0 && get(h, Unarmed)? != 0 {
        if get(h, Small)? != 0 || get(h, Large)? != 0 {
            get(h, Disarm)?;
            get(h, Bury)?;
            get(h, ClearDetonator)?;
        }
    } else if get(h, Hidden)? != 0
        && get(h, Trap)? as i32 > 0
        && (get(h, Mine)? != 0 || get(h, Flare)? != 0 || get(h, Klaxon)? != 0)
    {
        get(h, Arm)?;
        get(h, MarkArmed)?;
        get(h, EnemyMine)?;
    }
    if get(h, Flags)? & 0x40 != 0 {
        get(h, Bury)?;
    }
    let repair = (get(h, Threshold)? as i32).max(get(h, Status)? as i32);
    h.event(Repair as u8, repair as u32, false)?;
    if get(h, Insert)? != 0 {
        get(h, Publish)?;
    }
    Ok(())
}

pub fn load(h: &mut impl Host) -> Result<bool, IoAbort> {
    get(h, Trash)?;
    let count = get(h, Count)?;
    if get(h, Loading)? != 0 && get(h, Editor)? == 0 {
        if version(h)?.is_some() {
            for _ in 0..count {
                get(h, Read)?;
            }
        } else {
            h.event(Skip as u8, count, false)?;
        }
        return Ok(true);
    }
    for _ in 0..count {
        get(h, Read)?;
        get(h, Translate)?;
        if get(h, Owner)? != 0 {
            get(h, Always)?;
        }
        if selected(h)? {
            place(h)?;
        }
    }
    if get(h, Editor)? == 0 {
        get(h, Terrorists)?;
        if get(h, X)? == 3 && get(h, Y)? == 16 && get(h, Z)? == 1 {
            get(h, Queen)?;
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[derive(Default)]
    struct Probe {
        replies: [u32; 32],
        trace: Vec<(u8, u32)>,
        stop: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, arg: u32, map: bool) -> Result32 {
            assert!(!map);
            self.trace.push((op, arg));
            if self.trace.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(self.replies.get(op as usize).copied().unwrap_or_default())
        }
    }
    #[test]
    fn versions_and_skip() {
        for (major, minor, op) in [
            (5.99_f32, 27, Legacy),
            (8., 26, Legacy),
            (6., 27, OldPod),
            (7., 27, ShortId),
            (8., 27, Pod),
            (f32::NAN, 27, Legacy),
        ] {
            let mut p = Probe::default();
            p.replies[0] = major.to_bits();
            p.replies[1] = minor;
            assert!(item(&mut p).unwrap());
            assert!(p.trace.contains(&(op as u8, 0)));
            let legacy = op as u8 == Legacy as u8;
            assert_eq!(p.trace.contains(&(Object as u8, 0)), !legacy);
            p.trace.clear();
            p.replies[Count as usize] = 2;
            p.replies[Loading as usize] = 1;
            assert!(load(&mut p).unwrap());
            assert_eq!(p.trace.contains(&(Skip as u8, 2)), legacy);
            assert_eq!(
                p.trace.iter().filter(|x| x.0 == Read as u8).count(),
                if legacy { 0 } else { 2 }
            );
            assert!(!p.trace.iter().any(|x| x.0 >= Translate as u8));
        }
    }
    #[test]
    fn boundaries_and_abort_prefixes() {
        for (chance, over, draws, keep) in [
            (40, 0, 1, true),
            (41, 0, 1, false),
            (41, 39, 2, false),
            (41, 40, 2, true),
        ] {
            let mut p = Probe::default();
            p.replies[Count as usize] = 1;
            p.replies[Chance as usize] = chance;
            p.replies[Override as usize] = over;
            p.replies[Draw as usize] = 40;
            assert!(load(&mut p).unwrap());
            let full = std::mem::take(&mut p.trace);
            assert_eq!(
                full.iter().filter(|&&e| e == (Draw as u8, 100)).count(),
                draws
            );
            assert_eq!(full.contains(&(Insert as u8, 0)), keep);
            assert!(!full.contains(&(Publish as u8, 0)));
            for stop in 1..=full.len() {
                p.stop = stop;
                assert!(load(&mut p).is_err());
                assert_eq!(p.trace, full[..stop]);
                p.trace.clear();
                p.stop = 0;
                assert!(load(&mut p).unwrap());
                assert_eq!(p.trace, full);
                p.trace.clear();
            }
        }
    }
}
