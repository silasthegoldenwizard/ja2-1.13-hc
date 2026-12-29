//! Sector transitions. Native services retain the world, files and list cursor.
use super::{object_write::Host, IoAbort};

#[repr(u8)]
#[derive(Clone, Copy)]
enum Action {
    WasMeanwhile,
    MarkMeanwhile,
    Meanwhile,
    InMeanwhile,
    EmptySector,
    Cache,
    Blood,
    Mines,
    Reachable,
    Update,
    Prune,
    SaveCorpses,
    SaveDoors,
    SaveRevealed,
    SaveStatus,
    SaveEnemies,
    SaveCivilians,
    SaveSmoke,
    SaveLight,
    Failure,
    SaveNpc,
    SaveTime,
    Interrogation,
    HasItems,
    Items,
    HasMap,
    Map,
    LoadCorpses,
    HasDoors,
    Doors,
    HasRevealed,
    Revealed,
    HasStatus,
    Status,
    Version,
    HasEnemies,
    OldEnemies,
    Enemies,
    HasCivilians,
    Civilians,
    HasSmoke,
    Smoke,
    HasLight,
    Light,
    LoadNpc,
    Init,
    LoadTime,
    Strip,
    Depth,
    Head,
    Matches,
    Next,
    Clock,
    Store,
    Read,
    Missing,
}
use Action::*;

fn call(h: &mut impl Host, action: Action) -> Result<u32, IoAbort> {
    h.event(action as u8, 0, false)
}

pub fn save(h: &mut impl Host) -> Result<bool, IoAbort> {
    if call(h, WasMeanwhile)? != 0 {
        call(h, MarkMeanwhile)?;
        return Ok(true);
    }
    let restore = call(h, Meanwhile)? != 0;
    if restore {
        call(h, InMeanwhile)?;
    }
    if call(h, EmptySector)? != 0 {
        return Ok(true);
    }
    let previous = h.event(Cache as u8, 1, false)?;
    for action in [Blood, Mines, Reachable, Update, Prune] {
        call(h, action)?;
    }
    for action in [
        SaveCorpses,
        SaveDoors,
        SaveRevealed,
        SaveStatus,
        SaveEnemies,
        SaveCivilians,
        SaveSmoke,
        SaveLight,
    ] {
        if call(h, action)? == 0 {
            // Legacy false restores the cache only. Exceptions skip even that.
            h.event(Failure as u8, action as u32, false)?;
            h.event(Cache as u8, previous, false)?;
            return Ok(false);
        }
    }
    call(h, SaveNpc)?;
    call(h, SaveTime)?;
    h.event(Cache as u8, previous, false)?;
    if restore {
        h.event(InMeanwhile as u8, 1, false)?;
    }
    Ok(true)
}

fn optional(h: &mut impl Host, present: Action, load: Action) -> Result<bool, IoAbort> {
    Ok(call(h, present)? == 0 || call(h, load)? != 0)
}

pub fn load(h: &mut impl Host) -> Result<bool, IoAbort> {
    if call(h, Meanwhile)? != 0 {
        h.event(MarkMeanwhile as u8, 1, false)?;
        if call(h, Interrogation)? != 0 {
            if !optional(h, HasItems, Items)? {
                return Ok(false);
            }
            call(h, MarkMeanwhile)?;
        }
        return Ok(true);
    }
    if !optional(h, HasMap, Map)?
        || !optional(h, HasItems, Items)?
        || call(h, LoadCorpses)? == 0
        || !optional(h, HasDoors, Doors)?
        || !optional(h, HasRevealed, Revealed)?
        || !optional(h, HasStatus, Status)?
    {
        return Ok(false);
    }
    if call(h, Version)? < 57 {
        if !optional(h, HasEnemies, OldEnemies)? {
            return Ok(false);
        }
    } else if !optional(h, HasEnemies, Enemies)? || !optional(h, HasCivilians, Civilians)? {
        return Ok(false);
    }
    if !optional(h, HasSmoke, Smoke)? || !optional(h, HasLight, Light)? {
        return Ok(false);
    }
    for action in [LoadNpc, Init, LoadTime, Strip] {
        call(h, action)?;
    }
    Ok(true)
}

fn time(h: &mut impl Host, write: bool) -> Result<bool, IoAbort> {
    let depth = call(h, Depth)? as i32;
    if depth < 0 {
        return Ok(true);
    }
    if depth > 0 {
        let mut present = call(h, Head)?;
        loop {
            if present == 0 {
                h.event(Missing as u8, 0, write)?;
                return Ok(true);
            }
            if call(h, Matches)? != 0 {
                break;
            }
            present = call(h, Next)?;
        }
    }
    if write {
        let now = call(h, Clock)?;
        h.event(Store as u8, now, depth > 0)?;
    } else {
        h.event(Read as u8, 0, depth > 0)?;
    }
    Ok(true)
}

pub fn set(h: &mut impl Host) -> Result<bool, IoAbort> {
    time(h, true)
}

pub fn get(h: &mut impl Host) -> Result<bool, IoAbort> {
    time(h, false)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[derive(Default)]
    struct Trace {
        events: Vec<(u8, u32, bool)>,
        stop: usize,
    }
    impl Host for Trace {
        fn event(&mut self, a: u8, v: u32, b: bool) -> Result<u32, IoAbort> {
            self.events.push((a, v, b));
            if self.events.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(
                if a == WasMeanwhile as u8 || a == EmptySector as u8 || a == Meanwhile as u8 {
                    0
                } else if a == Clock as u8 || a == Version as u8 {
                    u32::MAX
                } else {
                    2
                },
            )
        }
    }
    #[test]
    fn interrupted_prefixes_preserve_the_host() {
        type Path = fn(&mut Trace) -> Result<bool, IoAbort>;
        let paths: [Path; 4] = [save, load, set, get];
        for run in paths {
            let mut reference = Trace::default();
            assert!(matches!(run(&mut reference), Ok(true)));
            for stop in 1..=reference.events.len() {
                let mut h = Trace {
                    stop,
                    ..Trace::default()
                };
                assert!(run(&mut h).is_err());
                assert_eq!(h.events, reference.events[..stop]);
                assert!(matches!(run(&mut h), Ok(true)));
                assert_eq!(h.events[stop..], reference.events);
            }
        }
    }
}
