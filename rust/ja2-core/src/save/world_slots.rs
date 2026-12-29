//! World item control. The synchronous host owns the vector, objects and soldier references.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Action {
    InVector,
    Live,
    Resize,
    Output,
    Count,
    SyncCount,
    Used,
    Grow,
    Outside,
    Warn,
    Free,
    Mark,
    Grid,
    Level,
    Flags,
    Visible,
    Height,
    Soldier,
    CopyObject,
    InputFlags,
    Class,
    Detonator,
    Arm,
    AddBomb,
    Network,
    Client,
    SoldierId,
    Nobody,
    Owner,
    SetOwner,
    Resolve,
    Team,
    Server,
    LocalIndex,
    LocalTeam,
    LocalOrigin,
    Send,
    Argument,
    StoredFlags,
    RemoveBomb,
    Clear,
}
use Action::*;
const ARMED: u32 = 0x40;
const BOMB: u32 = 0x200;
type Status = Result<bool, IoAbort>;

fn call(h: &mut impl Host, op: Action, i: u32) -> Result<u32, IoAbort> {
    h.event(op as u8, i, false)
}
fn output(h: &mut impl Host, value: u32) -> Status {
    call(h, Output, value)?;
    Ok(true)
}
pub fn free(h: &mut impl Host) -> Status {
    let mut i = 0;
    // Compare the UINT32 cursor with the native size_t, independently of Count.
    while call(h, InVector, i)? != 0 {
        if call(h, Live, i)? == 0 {
            return output(h, i);
        }
        i = i.wrapping_add(1);
    }
    call(h, Resize, 0)?;
    output(h, i)
}
pub fn used(h: &mut impl Host) -> Status {
    let mut total = 0;
    for i in 0..call(h, Count, 0)? {
        total += u32::from(call(h, Live, i)? != 0);
    }
    output(h, total)
}
pub fn resize(h: &mut impl Host) -> Status {
    let size = call(h, SyncCount, 0)?;
    if size.wrapping_sub(call(h, Used, 0)?) < 50 {
        call(h, Grow, size.wrapping_add(100))?;
        call(h, SyncCount, 0)?;
    }
    Ok(true)
}
fn armed(h: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(call(h, InputFlags, 0)? & ARMED != 0
        || (call(h, Class, 0)? & BOMB != 0
            && (call(h, Detonator, 0)? == 1 || call(h, Detonator, 0)? == 2)))
}
fn notify(h: &mut impl Host, slot: u32, bomb: u32) -> Result<(), IoAbort> {
    if call(h, Network, 0)? == 0 || call(h, Client, 0)? == 0 {
        return Ok(());
    }
    // Only the NOBODY branch resolves a soldier in the original.
    let nobody = call(h, Nobody, 0)?;
    if call(h, SoldierId, 0)? != nobody {
        return Ok(());
    }
    let owner = call(h, Owner, slot)?;
    if owner > 1 && call(h, SetOwner, owner - 2)? < nobody && call(h, Resolve, 0)? != 0 {
        let team = call(h, Team, 0)?;
        if team == 0 || (team == 1 && call(h, Server, 0)? != 0) {
            call(h, LocalIndex, bomb)?;
            call(h, LocalTeam, bomb)?;
            call(h, LocalOrigin, bomb)?;
            call(h, Send, slot)?;
        }
    }
    Ok(())
}
pub fn add(h: &mut impl Host) -> Status {
    if call(h, Outside, 0)? != 0 {
        call(h, Warn, 0)?;
        return output(h, u32::MAX);
    }
    let slot = call(h, Free, 0)?;
    for op in [
        Mark, Grid, Level, Flags, Visible, Height, Soldier, CopyObject,
    ] {
        call(h, op, slot)?;
    }
    if armed(h)? {
        call(h, Arm, slot)?;
        let bomb = call(h, AddBomb, slot)?;
        if bomb == u32::MAX {
            return output(h, u32::MAX);
        }
        notify(h, slot, bomb)?;
    }
    output(h, slot)
}
pub fn remove(h: &mut impl Host) -> Status {
    let slot = call(h, Argument, 0)?;
    if call(h, Live, slot)? != 0 {
        if call(h, StoredFlags, slot)? & ARMED != 0 {
            call(h, RemoveBomb, slot)?;
        }
        call(h, Clear, slot)?;
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Probe(Vec<(u8, u32)>);
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, flag: bool) -> Result<u32, IoAbort> {
            assert!(!flag);
            self.0.push((op, value));
            Ok(match op {
                x if x == Free as u8 => 0x80000000,
                x if x == InputFlags as u8 => ARMED,
                x if x == AddBomb as u8 => u32::MAX,
                x if x == SyncCount as u8 || x == Used as u8 => u32::MAX,
                _ => 0,
            })
        }
    }
    #[test]
    fn bomb_failure_keeps_slot_and_skips_notification() {
        let mut h = Probe(vec![]);
        assert!(matches!(add(&mut h), Ok(true)));
        assert_eq!(
            &h.0[11..],
            &[
                (Arm as u8, 0x80000000),
                (AddBomb as u8, 0x80000000),
                (Output as u8, u32::MAX)
            ]
        );
    }
    #[test]
    fn growth_uses_unsigned_width_without_allocating() {
        let mut h = Probe(vec![]);
        assert!(matches!(resize(&mut h), Ok(true)));
        assert_eq!(
            h.0,
            [
                (SyncCount as u8, 0),
                (Used as u8, 0),
                (Grow as u8, 99),
                (SyncCount as u8, 0)
            ]
        );
    }
}
