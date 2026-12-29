//! Map change records. The native host owns every node and resolves grid indices.
use super::{object_write::Host, IoAbort};

const IMAGE: u8 = 0;
const SUB_IMAGE: u8 = 1;
const BLOOD: u8 = 2;
const GORE: u8 = 3;
const REEVALUATE: u8 = 4;
const GRAPHICS: u8 = 5;
const SMELL: u8 = 6;
const FLAGS: u8 = 7;
const SET_FLAGS: u8 = 8;
const FIND: u8 = 9;
const EXTRA: u8 = 10;
const SAVED: u8 = 11;
const HIT_POINTS: u8 = 12;
const DECAL: u8 = 13;
const DAMAGED: u8 = 14;
const SWAP: u8 = 15;
const OPEN: u8 = 16;
const REQUEST: u8 = 17;
const BASE_GRID: u8 = 18;
const POOL: u8 = 19;
const SHOW: u8 = 20;
const HIDE: u8 = 21;
const MINE: u32 = 8;

pub fn blood(h: &mut impl Host) -> Result<bool, IoAbort> {
    let blood = h.event(IMAGE, 0, false)? & 255;
    h.event(BLOOD, blood, false)?;
    if h.event(GORE, 0, false)? != 0 {
        for level in 0..=1 {
            h.event(REEVALUATE, 0, false)?;
            h.event(GRAPHICS, level, false)?;
        }
    }
    let smell = h.event(SUB_IMAGE, 0, false)? & 255;
    h.event(SMELL, smell, false)?;
    Ok(true)
}

pub fn add_mine(h: &mut impl Host) -> Result<bool, IoAbort> {
    let flags = h.event(FLAGS, 0, false)?;
    h.event(SET_FLAGS, flags | MINE, false)?;
    Ok(true)
}

pub fn remove_mine(h: &mut impl Host) -> Result<bool, IoAbort> {
    let flags = h.event(FLAGS, 0, false)?;
    h.event(SET_FLAGS, flags & !MINE, false)?;
    Ok(true)
}

fn structure(h: &mut impl Host, decal: bool) -> Result<bool, IoAbort> {
    if h.event(FIND, 0, false)? == 0 {
        return Ok(true);
    }
    let extra = h.event(EXTRA, 0, false)?;
    let kind = h.event(IMAGE, 0, false)? & 255;
    let orientation = extra & 7;
    if h.event(SAVED, kind | (orientation << 8), extra & 128 != 0)? != 0 {
        if decal {
            h.event(DECAL, 0, false)?;
        } else {
            let hp = h.event(SUB_IMAGE, 0, false)? & 255;
            h.event(HIT_POINTS, hp, false)?;
        }
        h.event(DAMAGED, 0, false)?;
    }
    Ok(true)
}

pub fn damage(h: &mut impl Host) -> Result<bool, IoAbort> {
    structure(h, false)
}

pub fn decal(h: &mut impl Host) -> Result<bool, IoAbort> {
    structure(h, true)
}

pub fn window(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(FIND, 0, false)? == 0 {
        return Ok(false);
    }
    h.event(SWAP, 0, false)?;
    Ok(true)
}

pub fn openable(h: &mut impl Host) -> Result<bool, IoAbort> {
    if h.event(FIND, 0, false)? != 0 {
        let current = h.event(OPEN, 0, false)?;
        let requested = h.event(REQUEST, 0, false)?;
        if current != requested {
            h.event(BASE_GRID, 0, false)?;
            h.event(SWAP, 0, false)?;
            if h.event(POOL, 0, false)? != 0 {
                h.event(if requested != 0 { SHOW } else { HIDE }, 0, false)?;
            }
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    type Step = (u8, u32, bool, u32);
    struct Probe<'a>(&'a [Step], usize, usize);
    impl Host for Probe<'_> {
        fn event(&mut self, op: u8, value: u32, level: bool) -> Result<u32, IoAbort> {
            let (action, arg, bit, reply) = self.0[self.1];
            assert_eq!((action, arg, bit), (op, value, level));
            self.1 += 1;
            if self.1 == self.2 {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }
    fn check<'a>(f: fn(&mut Probe<'a>) -> Result<bool, IoAbort>, steps: &'a [Step], result: bool) {
        let mut h = Probe(steps, 0, 0);
        for i in 1..=steps.len() {
            h.1 = 0;
            h.2 = i;
            assert!(f(&mut h).is_err());
            assert_eq!(h.1, i);
            h.1 = 0;
            h.2 = 0;
            assert_eq!(f(&mut h).unwrap(), result);
            assert_eq!(h.1, steps.len());
        }
    }
    #[test]
    fn effects_and_abort_prefixes() {
        let read = |op, v| (op, 0, false, v);
        let put = |op, v| (op, v, false, 0);
        check(
            blood,
            &[
                read(0, 0x1ff),
                put(2, 255),
                read(3, 2),
                put(4, 0),
                put(5, 0),
                put(4, 0),
                put(5, 1),
                read(1, 0x201),
                put(6, 1),
            ],
            true,
        );
        check(
            blood,
            &[read(0, 0), put(2, 0), read(3, 0), read(1, 256), put(6, 0)],
            true,
        );
        check(add_mine, &[read(7, 0x80000001), put(8, 0x80000009)], true);
        check(
            remove_mine,
            &[read(7, u32::MAX), put(8, u32::MAX - 8)],
            true,
        );
        for extra in 0..=255 {
            let prefix = [
                read(9, 1),
                read(10, extra),
                read(0, 0x1ab),
                (11, 0xab + (extra % 8) * 256, extra >= 128, 1),
            ];
            check(
                damage,
                &[&prefix[..], &[read(1, 0x234), put(12, 52), put(14, 0)]].concat(),
                true,
            );
            check(
                decal,
                &[&prefix[..], &[put(13, 0), put(14, 0)]].concat(),
                true,
            );
        }
        check(damage, &[read(9, 0)], true);
        check(
            decal,
            &[read(9, 1), read(10, 0), read(0, 0), read(11, 0)],
            true,
        );
        check(window, &[read(9, 0)], false);
        check(window, &[read(9, 1), read(15, 0)], true);
        for raw in 0..=255 {
            for current in 0..=1 {
                let mut path = vec![read(9, 1), read(16, current), read(17, raw)];
                if current != raw {
                    path.extend([
                        put(18, 0),
                        put(15, 0),
                        read(19, 255),
                        put(if raw == 0 { 21 } else { 20 }, 0),
                    ]);
                }
                check(openable, &path, true);
            }
        }
    }
}
