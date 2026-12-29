//! Placement links. Native code retains the file, list cursor and soldier slots.
use super::{object_write::Host, IoAbort};

#[derive(Clone, Copy)]
#[repr(u8)]
enum Op {
    Head,
    Next,
    Attached,
    Active,
    Clear,
    WriteCount,
    WriteNode,
    WriteSoldier,
    Read,
    Word,
    Loading,
    Node,
    Assign,
    EnemyFirst,
    CreatureLast,
    CivilianFirst,
    CivilianLast,
    Capacity,
    Bind,
}
use Op::*;
type ResultOf<T> = Result<T, IoAbort>;
fn get(h: &mut impl Host, op: Op) -> ResultOf<u32> {
    h.event(op as u8, 0, false)
}

pub fn save(h: &mut impl Host) -> ResultOf<bool> {
    let mut count = 0u16;
    let mut more = get(h, Head)?;
    while more != 0 {
        count = count.wrapping_add(1);
        more = get(h, Next)?;
    }
    if h.event(WriteCount as u8, count.into(), false)? != 2 {
        return Ok(false);
    }
    more = get(h, Head)?;
    while more != 0 {
        // Even a short node write leaves this ID cleared.
        if get(h, Attached)? != 0 && get(h, Active)? == 0 {
            get(h, Clear)?;
        }
        if get(h, WriteNode)? != 2 || get(h, WriteSoldier)? != 2 {
            return Ok(false);
        }
        more = get(h, Next)?;
    }
    Ok(true)
}

fn read(h: &mut impl Host) -> ResultOf<Option<u16>> {
    if get(h, Read)? != 2 {
        return Ok(None);
    }
    Ok(Some(get(h, Word)? as u16))
}

#[derive(Clone, Copy, PartialEq)]
enum Teams {
    Legacy,
    Enemy,
    Civilian,
}
fn load(h: &mut impl Host, teams: Teams) -> ResultOf<bool> {
    let Some(count) = read(h)? else {
        return Ok(false);
    };
    for _ in 0..count {
        let Some(node) = read(h)? else {
            return Ok(false);
        };
        let Some(id) = read(h)? else { return Ok(false) };
        if get(h, Loading)? == 0 {
            continue;
        }
        let id = u32::from(id);
        let mut more = get(h, Head)?;
        while more != 0 {
            if get(h, Node)? == u32::from(node) {
                h.event(Assign as u8, id, false)?;
                let enemy = teams != Teams::Civilian
                    && id >= get(h, EnemyFirst)?
                    && id <= get(h, CreatureLast)?;
                if (enemy
                    || (teams != Teams::Enemy
                        && id >= get(h, CivilianFirst)?
                        && id <= get(h, CivilianLast)?))
                    && id < get(h, Capacity)?
                {
                    h.event(Bind as u8, id, false)?;
                }
            }
            more = get(h, Next)?;
        }
    }
    Ok(true)
}
pub fn legacy(h: &mut impl Host) -> ResultOf<bool> {
    load(h, Teams::Legacy)
}
pub fn enemy(h: &mut impl Host) -> ResultOf<bool> {
    load(h, Teams::Enemy)
}
pub fn civilian(h: &mut impl Host) -> ResultOf<bool> {
    load(h, Teams::Civilian)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[derive(Default)]
    struct Probe {
        events: Vec<(u8, u32)>,
        stop: usize,
        words: usize,
        short: usize,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, map: bool) -> ResultOf<u32> {
            assert!(!map);
            self.events.push((op, value));
            if self.events.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(match op {
                n if n == Next as u8 || n == Active as u8 => 0,
                n if n == Word as u8 => [1, 65535, 300][self.words - 1],
                n if n == Node as u8 => 65535,
                n if n == Capacity as u8 => 300,
                n if n == CreatureLast as u8 || n == CivilianLast as u8 => 300,
                n if (WriteCount as u8..=Read as u8).contains(&n) => {
                    self.words += 1;
                    if self.words == self.short {
                        1
                    } else {
                        2
                    }
                }
                _ => 1,
            })
        }
    }
    #[test]
    fn invalid_team_endpoint_never_indexes_one_past_last() {
        let mut p = Probe::default();
        assert!(legacy(&mut p).unwrap());
        assert!(p.events.contains(&(Assign as u8, 300)));
        assert!(!p.events.contains(&(Bind as u8, 300)));
    }
    #[test]
    fn transfer_and_callback_failures_stop_in_order() {
        type Run = fn(&mut Probe) -> ResultOf<bool>;
        for run in [save as Run, legacy, enemy, civilian] {
            let mut p = Probe::default();
            assert!(run(&mut p).unwrap());
            for stop in 1..=p.events.len() {
                let mut q = Probe {
                    stop,
                    ..Probe::default()
                };
                assert!(run(&mut q).is_err());
                assert_eq!(q.events, p.events[..stop]);
            }
            for short in 1..=3 {
                let mut q = Probe {
                    short,
                    ..Probe::default()
                };
                assert!(!run(&mut q).unwrap());
                assert_eq!(q.words, short);
                assert!(!q.events.iter().any(|e| e.0 == Assign as u8));
            }
        }
    }
}
