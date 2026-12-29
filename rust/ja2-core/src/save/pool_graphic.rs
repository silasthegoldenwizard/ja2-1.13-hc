//! The native host owns the node cursor. Removal invalidates it immediately.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
enum Action {
    Tile,
    Level,
    Append,
    Prepend,
    Ground,
    Roof,
    MarkItem,
    Dirty,
    Redraw,
    Marked,
    Full,
    Present,
    Matches,
    Next,
    RemoveGround,
    RemoveRoof,
    Item,
    On,
    Dynamic,
    Walk,
    WorldMax,
    GroundGlow,
    RoofGlow,
    Option,
}
use Action::*;
type Status = Result<bool, IoAbort>;

fn read(h: &mut impl Host, action: Action) -> Result<u32, IoAbort> {
    h.event(action as u8, 0, false)
}

fn write(h: &mut impl Host, action: Action, value: u32) -> Result<(), IoAbort> {
    h.event(action as u8, value, false)?;
    Ok(())
}

fn mark(h: &mut impl Host) -> Status {
    write(h, Dirty, 0)?;
    write(h, Redraw, 0)?;
    write(h, Marked, 0)?;
    Ok(true)
}

pub fn add(h: &mut impl Host) -> Status {
    let tile = read(h, Tile)?;
    if read(h, Level)? == 0 {
        write(h, Append, tile)?;
    } else {
        write(h, Prepend, tile)?;
        write(h, Roof, 0)?;
    }
    write(h, MarkItem, 0)?;
    mark(h)
}

fn head(h: &mut impl Host) -> Result<bool, IoAbort> {
    let ground = read(h, Level)? == 0;
    write(h, if ground { Ground } else { Roof }, 0)?;
    Ok(ground)
}

pub fn remove(h: &mut impl Host) -> Status {
    let ground = head(h)?;
    while read(h, Present)? != 0 {
        if read(h, Matches)? != 0 {
            write(h, if ground { RemoveGround } else { RemoveRoof }, 0)?;
            break;
        }
        write(h, Next, 0)?;
    }
    mark(h)?;
    write(h, Full, 0)?;
    Ok(true)
}

pub fn glow_loop(h: &mut impl Host) -> Status {
    while read(h, Present)? != 0 {
        if read(h, Item)? != 0 {
            let on = read(h, On)? != 0;
            write(h, Dynamic, on.into())?;
        }
        write(h, Next, 0)?;
    }
    Ok(true)
}

pub fn handle(h: &mut impl Host) -> Status {
    head(h)?;
    write(h, Walk, 0)?;
    Ok(true)
}

pub fn toggle(h: &mut impl Host) -> Status {
    let mut grid = 0;
    while grid < read(h, WorldMax)? as i32 {
        write(h, GroundGlow, grid as u32)?;
        write(h, RoofGlow, grid as u32)?;
        grid += 1;
    }
    let on = read(h, On)? != 0;
    write(h, Option, on.into())?;
    write(h, Full, 0)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    type Step = (Action, u32, u32);
    struct Script {
        steps: Vec<Step>,
        position: usize,
        fail: std::option::Option<usize>,
    }

    impl Host for Script {
        fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (expected, arg, reply) = self.steps[self.position];
            assert_eq!((action, value, map), (expected as u8, arg, false));
            self.position += 1;
            if self.fail == Some(self.position) {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }

    fn check(run: fn(&mut Script) -> Status, steps: &[Step]) {
        for n in 1..=steps.len() {
            let mut h = Script {
                steps: [steps[..n].to_vec(), steps.to_vec()].concat(),
                position: 0,
                fail: Some(n),
            };
            assert!(run(&mut h).is_err());
            assert_eq!(h.position, n);
            assert!(run(&mut h).unwrap());
            assert_eq!(h.position, h.steps.len());
        }
    }

    #[test]
    fn order_and_abort_at_every_step() {
        for level in [0, 255] {
            let head = if level == 0 { Ground } else { Roof };
            let mut insert = vec![(Tile, 0, 65000), (Level, 0, level)];
            if level == 0 {
                insert.push((Append, 65000, 0));
            } else {
                insert.extend([(Prepend, 65000, 0), (Roof, 0, 0)]);
            }
            insert.extend([
                (MarkItem, 0, 0),
                (Dirty, 0, 0),
                (Redraw, 0, 0),
                (Marked, 0, 0),
            ]);
            check(add, &insert);
            check(handle, &[(Level, 0, level), (head, 0, 0), (Walk, 0, 0)]);
            for hit in [true, false] {
                let mut search = vec![
                    (Level, 0, level),
                    (head, 0, 0),
                    (Present, 0, 1),
                    (Matches, 0, 0),
                    (Next, 0, 0),
                    (Present, 0, hit.into()),
                ];
                if hit {
                    let unlink = if level == 0 { RemoveGround } else { RemoveRoof };
                    search.extend([(Matches, 0, 1), (unlink, 0, 0)]);
                }
                search.extend([(Dirty, 0, 0), (Redraw, 0, 0), (Marked, 0, 0), (Full, 0, 0)]);
                check(remove, &search);
            }
            let bit = u32::from(level != 0);
            check(
                glow_loop,
                &[
                    (Present, 0, 1),
                    (Item, 0, 0),
                    (Next, 0, 0),
                    (Present, 0, 1),
                    (Item, 0, 4),
                    (On, 0, level),
                    (Dynamic, bit, 0),
                    (Next, 0, 0),
                    (Present, 0, 0),
                ],
            );
            check(
                toggle,
                &[
                    (WorldMax, 0, 1),
                    (GroundGlow, 0, 0),
                    (RoofGlow, 0, 0),
                    (WorldMax, 0, 3),
                    (GroundGlow, 1, 0),
                    (RoofGlow, 1, 0),
                    (WorldMax, 0, 2),
                    (On, 0, level),
                    (Option, bit, 0),
                    (Full, 0, 0),
                ],
            );
        }
    }
}
