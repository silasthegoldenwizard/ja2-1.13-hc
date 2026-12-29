//! Native hosts own the temporary object, the remaining stack and all list cursors.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
enum Operation {
    CopyTemp,
    Animate,
    HasTemp,
    Audible,
    Water,
    Body,
    Heavy,
    DeepSound,
    WaterSound,
    Splash,
    Impact,
    Drop,
    Notify,
    DeleteTemp,
    Local,
    Indexed,
    Outside,
    Report,
    Center,
    Wet,
    Roof,
    Sinks,
    Flat,
    Ground,
    Forced,
    ZeroHeight,
    Corpse,
    PlaceCorpse,
    CloneStack,
    Limit,
    Count,
    EmptyTarget,
    Split,
    Structures,
    Ownership,
    Action,
    First,
    Eligible,
    Low,
    Base,
    Openable,
    HideGraphic,
    Open,
    Conceal,
    Height,
    Generic,
    Density,
    Pixels,
    MarkTop,
    Next,
    Switch,
    Hidden,
    Bury,
    WallSwitch,
    SetSwitch,
    Pressure,
    Pit,
    MarkMine,
    Redirect,
    World,
    Lookup,
    Graphic,
    BindHead,
    Allocate,
    Initialize,
    More,
    Advance,
    Append,
    BindNew,
    Present,
    Visibility,
    Visible,
    OnScreen,
    Render,
    Details,
    Adjust,
    Output,
    Green,
    TakeGreen,
    Blue,
    TakeBlue,
    Publish,
}
use Operation::*;
type Status = Result<bool, IoAbort>;

fn read(h: &mut impl Host, op: Operation) -> Result<u32, IoAbort> {
    h.event(op as u8, 0, false)
}

fn step(h: &mut impl Host, op: Operation) -> Status {
    Ok(read(h, op)? != 0)
}

pub fn start(h: &mut impl Host) -> Status {
    step(h, CopyTemp)?;
    step(h, Animate)?;
    Ok(true)
}

pub fn finish(h: &mut impl Host) -> Status {
    if step(h, HasTemp)? {
        if step(h, Audible)? {
            let sound = if !step(h, Water)? {
                Impact
            } else if step(h, Body)? {
                DeepSound
            } else if step(h, Heavy)? {
                WaterSound
            } else {
                Splash
            };
            step(h, sound)?;
        }
        step(h, Drop)?;
        step(h, Notify)?;
        step(h, DeleteTemp)?;
    }
    Ok(true)
}

pub fn add(h: &mut impl Host) -> Status {
    step(h, Local)
}

pub fn indexed(h: &mut impl Host) -> Status {
    step(h, Indexed)
}

// Equal densities prefer the highest layer. A successful empty profile resets height.
fn layer(profile: u32) -> u32 {
    if profile == 0 {
        return 0;
    }
    let mut best = 0;
    for i in 1..4 {
        if (profile >> (8 * i)) & 255 >= (profile >> (8 * best)) & 255 {
            best = i;
        }
    }
    best + 1
}

fn structure(h: &mut impl Host, forced: bool, inside: &mut bool) -> Result<(), IoAbort> {
    if !step(h, Structures)? || step(h, Ownership)? || step(h, Action)? {
        return Ok(());
    }
    let mut found = step(h, First)?;
    while found {
        if step(h, Eligible)? {
            if !step(h, Low)? && forced {
                break;
            }
            if !step(h, Base)? {
                return Err(IoAbort);
            }
            if step(h, Openable)? {
                *inside = true;
                step(h, HideGraphic)?;
                if !step(h, Open)? {
                    step(h, Conceal)?;
                }
                step(h, Height)?;
                break;
            }
            if step(h, Generic)? {
                if !step(h, Low)? && forced {
                    break;
                }
                if step(h, Density)? {
                    let profile = read(h, Pixels)?;
                    h.event(Pixels as u8, layer(profile) + 1, false)?;
                }
                step(h, MarkTop)?;
                break;
            }
        }
        found = step(h, Next)?;
    }
    Ok(())
}

fn link(h: &mut impl Host) -> Result<(), IoAbort> {
    let existing = step(h, Lookup)?;
    // Ground graphics can immediately append a persistent map change.
    step(h, Allocate)?;
    step(h, Graphic)?;
    if existing {
        step(h, BindHead)?;
    } else {
        step(h, BindNew)?;
    }
    step(h, Initialize)?;
    if existing {
        while step(h, More)? {
            step(h, Advance)?;
        }
        step(h, Append)?;
    } else {
        step(h, Present)?;
    }
    step(h, Visibility)?;
    if step(h, Visible)? && step(h, OnScreen)? {
        step(h, Render)?;
    }
    step(h, Details)?;
    if step(h, Lookup)? {
        step(h, Adjust)?;
    }
    step(h, Output)?;
    Ok(())
}

pub fn internal(h: &mut impl Host) -> Status {
    if step(h, Outside)? {
        step(h, Report)?;
        if !step(h, Center)? {
            return Ok(false);
        }
    }
    // Water is tested at the requested level, before correcting a missing roof.
    let wet = step(h, Wet)?;
    if step(h, Roof)? {
        if !step(h, Flat)? {
            step(h, Ground)?;
        }
    } else if wet && step(h, Sinks)? {
        return Ok(false);
    }
    let forced = step(h, Forced)?;
    if forced {
        step(h, ZeroHeight)?;
    }
    if step(h, Corpse)? && step(h, PlaceCorpse)? {
        return Ok(false);
    }
    step(h, CloneStack)?;
    let limit = read(h, Limit)?;
    let mut left = read(h, Count)?;
    // The original initializes its result index to zero before entering the loop.
    if (left == 0 && !step(h, EmptyTarget)?) || (left != 0 && limit == 0) {
        return Ok(false);
    }
    let mut inside = false;
    while left != 0 {
        h.event(Split as u8, limit, false)?;
        let rest = read(h, Count)?;
        if rest >= left {
            return Ok(false);
        }
        structure(h, forced, &mut inside)?;
        if step(h, Switch)? && !inside {
            let wall = if step(h, Hidden)? {
                true
            } else {
                step(h, Bury)?;
                step(h, WallSwitch)?
            };
            step(h, if wall { SetSwitch } else { Pressure })?;
        } else if step(h, Action)? && step(h, Pit)? {
            step(h, MarkMine)?;
        }
        step(h, Redirect)?;
        if !step(h, World)? {
            return Ok(false);
        }
        link(h)?;
        left = rest;
    }
    if step(h, Green)? {
        step(h, TakeGreen)?;
    }
    if step(h, Blue)? {
        step(h, TakeBlue)?;
    }
    step(h, Publish)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn density_ties() {
        for n in 0..1024_u32 {
            let values = [n & 3, n >> 2 & 3, n >> 4 & 3, n >> 6 & 15];
            let max = *values.iter().max().unwrap();
            let expected = if max == 0 {
                0
            } else {
                values.iter().rposition(|v| *v == max).unwrap() + 1
            };
            assert_eq!(
                layer(u32::from_le_bytes(values.map(|v| v as u8))),
                expected as u32
            );
        }
    }

    #[derive(Default)]
    struct Probe {
        log: Vec<u8>,
        fail: Option<usize>,
        left: u32,
        stuck: bool,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, _: bool) -> Result<u32, IoAbort> {
            self.log.push(op);
            if self.fail == Some(self.log.len()) {
                return Err(IoAbort);
            }
            if op == Split as u8 && !self.stuck {
                self.left -= value;
            }
            if op == Count as u8 {
                return Ok(self.left);
            }
            Ok(u32::from(
                [Limit, World, Lookup, Visible, OnScreen, Green, Blue]
                    .iter()
                    .any(|o| *o as u8 == op),
            ))
        }
    }
    #[test]
    fn abort_stops_before_next_effect() {
        let fresh = || Probe {
            left: 2,
            ..Probe::default()
        };
        let mut baseline = fresh();
        assert!(internal(&mut baseline).unwrap());
        let reservation = [World, Lookup, Allocate, Graphic, BindHead].map(|op| op as u8);
        assert_eq!(
            baseline
                .log
                .windows(reservation.len())
                .filter(|w| *w == reservation)
                .count(),
            2
        );
        for i in 1..=baseline.log.len() {
            let mut probe = Probe {
                fail: Some(i),
                ..fresh()
            };
            assert!(internal(&mut probe).is_err());
            assert_eq!(probe.log, baseline.log[..i]);
        }
        for mut probe in [
            Probe::default(),
            Probe {
                stuck: true,
                ..fresh()
            },
        ] {
            assert!(!internal(&mut probe).unwrap());
            assert!(!probe.log.contains(&(World as u8)));
        }
    }
}
