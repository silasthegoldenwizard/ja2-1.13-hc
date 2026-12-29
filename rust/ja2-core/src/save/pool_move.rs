//! Pool cursors never cross the ABI. Reacquire the head after each removal.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
enum Operation {
    Lookup,
    Next,
    Buried,
    Matches,
    Graphic,
    Flash,
    CancelFlash,
    Previous,
    LinkPrevious,
    Following,
    LinkFollowing,
    Level,
    Ground,
    Roof,
    Node,
    Item,
    Rebind,
    Advance,
    ClearFlag,
    Elevated,
    Remaining,
    Structure,
    ClearTop,
    Interactive,
    Visibility,
    Free,
    World,
    Select,
    Remove,
    Copy,
    Insert,
    FromGround,
    FromRoof,
    ActionItem,
    Armed,
    Remember,
    Take,
    WorldSlots,
}
use Operation::*;
type Status = Result<bool, IoAbort>;

fn step(h: &mut impl Host, op: Operation) -> Status {
    Ok(h.event(op as u8, 0, false)? != 0)
}

pub fn clear(h: &mut impl Host) -> Status {
    while step(h, Lookup)? {
        step(h, Select)?;
        if !step(h, Remove)? {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn unburied(h: &mut impl Host) -> Status {
    let mut present = step(h, Lookup)?;
    while present {
        if step(h, Buried)? {
            present = step(h, Next)?;
        } else {
            step(h, Select)?;
            if !step(h, Remove)? {
                return Ok(false);
            }
            present = step(h, Lookup)?;
        }
    }
    Ok(true)
}

fn replace_head(h: &mut impl Host) -> Result<(), IoAbort> {
    let layer = if step(h, Level)? { Roof } else { Ground };
    step(h, layer)?;
    let mut found = false;
    while step(h, Node)? {
        if step(h, Item)? {
            step(h, Rebind)?;
            found = true;
        }
        step(h, Advance)?;
    }
    if !found {
        step(h, ClearFlag)?;
    }
    Ok(())
}

pub fn remove(h: &mut impl Host) -> Status {
    if !step(h, Lookup)? {
        return Ok(false);
    }
    while !step(h, Matches)? {
        if !step(h, Next)? {
            return Ok(false);
        }
    }
    step(h, Graphic)?;
    if step(h, Flash)? {
        step(h, CancelFlash)?;
    }
    let previous = step(h, Previous)?;
    if previous {
        step(h, LinkPrevious)?;
    }
    if step(h, Following)? {
        step(h, LinkFollowing)?;
    }
    if !previous {
        replace_head(h)?;
    }
    if step(h, Elevated)? && !step(h, Remaining)? && step(h, Structure)? {
        step(h, ClearTop)?;
        step(h, Interactive)?;
    }
    step(h, Visibility)?;
    step(h, Free)?;
    step(h, World)?;
    Ok(true)
}

fn relocate(h: &mut impl Host, visible: i8) -> Status {
    step(h, Copy)?;
    if !step(h, Remove)? {
        return Ok(false);
    }
    h.event(Insert as u8, visible as u32, false)?;
    Ok(true)
}

pub fn transfer(h: &mut impl Host) -> Status {
    // One removal must shrink the source, even if insertion splits a stack
    // across several grids. Retain only the selected index and a length bound.
    let mut limit = h.event(WorldSlots as u8, 0, false)?;
    while step(h, Lookup)? {
        if limit == 0 {
            return Ok(false);
        }
        step(h, Select)?;
        let mut rest = 0;
        while step(h, Next)? {
            rest += 1;
            if rest >= limit {
                return Ok(false);
            }
        }
        limit = rest;
        if !relocate(h, -1)? {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn drag(h: &mut impl Host) -> Status {
    let layer = if step(h, Level)? {
        FromRoof
    } else {
        FromGround
    };
    let mut present = step(h, layer)?;
    while present {
        step(h, Select)?;
        step(h, Copy)?;
        if !step(h, ActionItem)? && !step(h, Armed)? {
            step(h, Remember)?;
        }
        present = step(h, Next)?;
    }
    while step(h, Take)? {
        if !relocate(h, 1)? {
            return Ok(false);
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;

    type Step = (Operation, u32, u32);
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
        let check_path = |run: fn(&mut Script) -> Status, path: &[(Operation, u32)]| {
            check(
                run,
                &path.iter().map(|&(op, v)| (op, 0, v)).collect::<Vec<_>>(),
            );
        };
        check_path(clear, &[(Lookup, 1), (Select, 0), (Remove, 1), (Lookup, 0)]);
        check_path(
            unburied,
            &[
                (Lookup, 1),
                (Buried, 1),
                (Next, 1),
                (Buried, 0),
                (Select, 0),
                (Remove, 1),
                (Lookup, 1),
                (Buried, 1),
                (Next, 0),
            ],
        );
        check_path(
            remove,
            &[
                (Lookup, 1),
                (Matches, 0),
                (Next, 1),
                (Matches, 1),
                (Graphic, 0),
                (Flash, 1),
                (CancelFlash, 0),
                (Previous, 1),
                (LinkPrevious, 0),
                (Following, 1),
                (LinkFollowing, 0),
                (Elevated, 1),
                (Remaining, 1),
                (Visibility, 0),
                (Free, 0),
                (World, 0),
            ],
        );
        for (level, layer) in [(0, Ground), (255, Roof)] {
            check_path(
                remove,
                &[
                    (Lookup, 1),
                    (Matches, 1),
                    (Graphic, 0),
                    (Flash, 0),
                    (Previous, 0),
                    (Following, 0),
                    (Level, level),
                    (layer, 0),
                    (Node, 1),
                    (Item, 0),
                    (Advance, 0),
                    (Node, 0),
                    (ClearFlag, 0),
                    (Elevated, 1),
                    (Remaining, 0),
                    (Structure, 1),
                    (ClearTop, 0),
                    (Interactive, 0),
                    (Visibility, 0),
                    (Free, 0),
                    (World, 0),
                ],
            );
        }
        check(
            transfer,
            &[
                (WorldSlots, 0, 2),
                (Lookup, 0, 1),
                (Select, 0, 0),
                (Next, 0, 1),
                (Next, 0, 0),
                (Copy, 0, 0),
                (Remove, 0, 1),
                (Insert, u32::MAX, 0),
                (Lookup, 0, 1),
                (Select, 0, 0),
                (Next, 0, 0),
                (Copy, 0, 0),
                (Remove, 0, 1),
                (Insert, u32::MAX, 0),
                (Lookup, 0, 0),
            ],
        );
        check(
            drag,
            &[
                (Level, 0, 1),
                (FromRoof, 0, 1),
                (Select, 0, 0),
                (Copy, 0, 0),
                (ActionItem, 0, 1),
                (Next, 0, 1),
                (Select, 0, 0),
                (Copy, 0, 0),
                (ActionItem, 0, 0),
                (Armed, 0, 1),
                (Next, 0, 1),
                (Select, 0, 0),
                (Copy, 0, 0),
                (ActionItem, 0, 0),
                (Armed, 0, 0),
                (Remember, 0, 0),
                (Next, 0, 0),
                (Take, 0, 1),
                (Copy, 0, 0),
                (Remove, 0, 1),
                (Insert, 1, 0),
                (Take, 0, 0),
            ],
        );
    }
    #[test]
    fn stop_without_progress() {
        for steps in [
            vec![
                (WorldSlots, 0, 8),
                (Lookup, 0, 1),
                (Select, 0, 0),
                (Next, 0, 1),
                (Next, 0, 0),
                (Copy, 0, 0),
                (Remove, 0, 1),
                (Insert, u32::MAX, 0),
                (Lookup, 0, 1),
                (Select, 0, 0),
                (Next, 0, 1),
            ],
            vec![
                (WorldSlots, 0, 1),
                (Lookup, 0, 1),
                (Select, 0, 0),
                (Next, 0, 0),
                (Copy, 0, 0),
                (Remove, 0, 0),
            ],
            vec![
                (WorldSlots, 0, 1),
                (Lookup, 0, 1),
                (Select, 0, 0),
                (Next, 0, 0),
                (Copy, 0, 0),
                (Remove, 0, 1),
                (Insert, u32::MAX, 0),
                (Lookup, 0, 1),
            ],
        ] {
            let mut h = Script {
                steps,
                position: 0,
                fail: None,
            };
            assert!(!transfer(&mut h).unwrap());
            assert_eq!(h.position, h.steps.len());
        }
    }
}
