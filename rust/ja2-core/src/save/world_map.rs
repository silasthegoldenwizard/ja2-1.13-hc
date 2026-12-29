//! Map item traversal. The caller owns all objects, selections and file buffers.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    BombCount,
    BombExists,
    SelectBomb,
    Frequency,
    Switch,
    TriggerGrid,
    Structure,
    Orientation,
    South,
    East,
    PublishGrid,
    Tolerance,
    Alarm,
    SetAlarm,
    Triggers,
    Bombs,
    Count,
    Exists,
    VanillaMajor,
    VanillaMinor,
    Item,
    Limit,
    Header,
    Convert,
    Legacy,
    Current,
    Ownership,
    Owner,
    Terrorist,
    QueenId,
    SameX,
    SameY,
    SameZ,
    Grid,
    Level,
    Remove,
    Rifle,
    Helmet,
    Vest,
    Leggings,
    Slot,
    EquipRifle,
    EquipHelmet,
    EquipVest,
    EquipLeggings,
    Length,
    Present,
    Add,
}
use Action::*;
type Status = Result<bool, IoAbort>;

fn call(h: &mut impl Host, action: Action, i: u32) -> Result<u32, IoAbort> {
    h.event(action as u8, i, false)
}

pub fn panic(h: &mut impl Host) -> Status {
    let mut i = 0;
    while i < call(h, BombCount, 0)? {
        if call(h, BombExists, i)? == 0 {
            i += 1;
            continue;
        }
        call(h, SelectBomb, i)?;
        if call(h, Frequency, 0)? == 127
            || call(h, Frequency, 0)? == 126
            || call(h, Frequency, 0)? == 125
        {
            if call(h, Switch, 0)? == 0 {
                call(h, Bombs, 0)?;
            } else {
                call(h, TriggerGrid, i)?;
                let f = call(h, Frequency, 0)?;
                if (125..=127).contains(&f) {
                    let index = 127 - f;
                    if call(h, Structure, 0)? != 0 {
                        match call(h, Orientation, 0)? {
                            1 | 3 => call(h, South, 0)?,
                            2 | 4 => call(h, East, 0)?,
                            _ => 0,
                        };
                    }
                    call(h, PublishGrid, index)?;
                    call(h, Tolerance, index)?;
                    if call(h, Alarm, 0)? != 0 {
                        call(h, SetAlarm, index)?;
                    }
                    call(h, Triggers, 0)?;
                    if index == 2 {
                        break;
                    }
                }
            }
        }
        i += 1;
    }
    Ok(true)
}

pub fn save(h: &mut impl Host) -> Status {
    let mut total = 0;
    // Both passes observe the live list, including changes made by FileWrite.
    for writing in [false, true] {
        let mut i = 0;
        while i < call(h, Count, 0)? {
            if call(h, Exists, i)? != 0 {
                let vanilla = call(h, VanillaMajor, 0)? != 0 && call(h, VanillaMinor, 0)? != 0;
                if !vanilla || call(h, Item, i)? < call(h, Limit, 0)? {
                    if !writing {
                        total += 1;
                    } else if vanilla {
                        call(h, Convert, i)?;
                        call(h, Legacy, 0)?;
                    } else {
                        call(h, Current, i)?;
                    }
                }
            }
            i += 1;
        }
        if !writing {
            call(h, Header, total)?;
        }
    }
    Ok(true)
}

fn equip(h: &mut impl Host, i: u32) -> Result<(), IoAbort> {
    let item = call(h, Item, i)?;
    if item == call(h, Rifle, 0)? {
        let slot = call(h, Slot, 0)?;
        if slot != u32::MAX {
            call(h, EquipRifle, slot)?;
        }
    } else if item == call(h, Helmet, 0)? {
        call(h, EquipHelmet, 0)?;
    } else if item == call(h, Vest, 0)? {
        call(h, EquipVest, 0)?;
    } else if item == call(h, Leggings, 0)? {
        call(h, EquipLeggings, 0)?;
    }
    Ok(())
}

fn remove_group(h: &mut impl Host, marker: u32, queen: bool) -> Result<(), IoAbort> {
    let grid = call(h, Grid, marker)?;
    let level = call(h, Level, marker)?;
    let mut i = 0;
    while i < call(h, Count, 0)? {
        if call(h, Exists, i)? != 0 && call(h, Grid, i)? == grid && call(h, Level, i)? == level {
            if queen {
                equip(h, i)?;
            }
            // The matching entry still carries the selected grid and level.
            call(h, Remove, i)?;
        }
        i += 1;
    }
    Ok(())
}

fn owners(h: &mut impl Host, queen: Option<u32>) -> Status {
    let mut i = 0;
    while i < call(h, Count, 0)? {
        if call(h, Exists, i)? != 0 && call(h, Item, i)? == call(h, Ownership, 0)? {
            let id = call(h, Owner, i)?;
            let remove = match queen {
                Some(q) => id == q,
                None => {
                    if call(h, Terrorist, id & 255)? == 0 {
                        false
                    } else {
                        let x = call(h, Owner, i)?;
                        call(h, SameX, x)? == 0 || {
                            let y = call(h, Owner, i)?;
                            call(h, SameY, y)? == 0
                        }
                    }
                }
            };
            if remove {
                remove_group(h, i, queen.is_some())?;
            }
        }
        i += 1;
    }
    Ok(true)
}

pub fn terrorists(h: &mut impl Host) -> Status {
    owners(h, None)
}

pub fn queen(h: &mut impl Host) -> Status {
    let q = call(h, QueenId, 0)?;
    if call(h, SameX, q)? == 0 || call(h, SameY, q)? == 0 || call(h, SameZ, q)? == 0 {
        return Ok(true);
    }
    owners(h, Some(q))
}

pub fn refresh(h: &mut impl Host) -> Status {
    let n = call(h, Length, 0)? as i32;
    for i in 0..n {
        if call(h, Present, i as u32)? != 0 {
            call(h, Add, i as u32)?;
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Probe {
        stop: usize,
        events: Vec<(u8, u32)>,
    }

    impl Host for Probe {
        fn event(&mut self, op: u8, i: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map);
            self.events.push((op, i));
            if self.events.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(if op == Owner as u8 {
                0x1234
            } else if op == SameX as u8 {
                0
            } else {
                1
            })
        }
    }

    #[test]
    fn classifier_alone_uses_low_byte_and_removal_can_abort() {
        let mut h = Probe {
            stop: 0,
            events: Vec::new(),
        };
        assert!(terrorists(&mut h).unwrap());
        let full = std::mem::take(&mut h.events);
        assert!(full.contains(&(Terrorist as u8, 0x34)));
        assert!(full.contains(&(SameX as u8, 0x1234)));
        assert!(!full.contains(&(SameY as u8, 0x1234)));
        assert!(full.contains(&(Remove as u8, 0)));
        for n in 1..=full.len() {
            h.stop = n;
            h.events.clear();
            assert!(terrorists(&mut h).is_err());
            assert_eq!(h.events, full[..n]);
            h.stop = 0;
            h.events.clear();
            assert!(terrorists(&mut h).unwrap());
            assert_eq!(h.events, full);
        }
    }
}
