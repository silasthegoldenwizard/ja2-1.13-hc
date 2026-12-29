//! MapEffects.h owns the file, the scratch table and the live engine slots.
//! A returned I/O failure still closes the file; an exception stops immediately.
use super::{yes, Host, IoAbort};

#[derive(Clone, Copy)]
pub enum Effect {
    Smoke,
    Light,
}

impl Effect {
    fn limit(self) -> u32 {
        match self {
            Self::Smoke => 25,
            Self::Light => 500,
        }
    }

    // Both writing and activation observe changes made by preceding calls.
    fn visit<H: Host>(
        self,
        h: &mut H,
        mut active: impl FnMut(&mut H, u32) -> Result<bool, IoAbort>,
    ) -> Result<bool, IoAbort> {
        let mut i = 0;
        while i < h.event(0, 0)? {
            if i >= self.limit() || (yes(h, 1, i)? && !active(h, i)?) {
                return Ok(false);
            }
            i += 1;
        }
        Ok(true)
    }

    fn publish(self, h: &mut impl Host, count: u32) -> Result<bool, IoAbort> {
        h.event(2, count)?;
        self.visit(h, |h, i| {
            let roof = matches!(self, Self::Smoke) && h.event(3, i)? & 2 != 0;
            h.event(if roof { 5 } else { 4 }, i)?;
            Ok(true)
        })
    }

    pub fn write(self, h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(6, 0)?; // name
        h.event(7, 0)?; // delete even for an empty sector
        let mut count = 0;
        if !self.visit(h, |_, _| {
            count += 1;
            Ok(true)
        })? {
            return Ok(false);
        }
        if count == 0 {
            h.event(8, 0)?;
            return Ok(true);
        }
        if !yes(h, 9, 0)? {
            return Ok(false);
        }
        // Write reports the same native length variable throughout. Ignore status.
        let ok = h.event(10, count)? == 4 && self.visit(h, |h, i| Ok(h.event(11, i)? == 28))?;
        h.event(12, 0)?;
        if ok {
            h.event(13, 0)?;
        }
        Ok(ok)
    }

    pub fn read(self, h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(6, 0)?;
        if !yes(h, 14, 0)? {
            return Ok(false);
        }
        let ok = self.read_open(h)?;
        h.event(12, 0)?;
        Ok(ok)
    }

    fn read_open(self, h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 15, 0)? || h.event(16, 0)? != 4 {
            return Ok(false);
        }
        let count = h.event(17, 0)?;
        if count > self.limit() {
            return Ok(false);
        }
        for i in 0..count {
            let old = matches!(self, Self::Light) && h.event(18, 0)? < 142;
            if !yes(h, if old { 19 } else { 20 }, i)?
                || h.event(16, 0)? != if old { 20 } else { 28 }
            {
                return Ok(false);
            }
        }
        self.publish(h, count)
    }
}

pub fn legacy_smoke(h: &mut impl Host) -> Result<bool, IoAbort> {
    // Keep the existing confirmed table plan (including its single retry).
    if !yes(h, 21, 0)? {
        return Ok(false);
    }
    let limit = h.event(22, 0)?;
    let fixed = h.event(23, 0)?;
    if limit > Effect::Smoke.limit() || fixed > limit {
        return Ok(false);
    }
    if limit == 0 {
        return Ok(true);
    }
    if !yes(h, 24, 0)? {
        return Ok(false);
    }
    let count = h.event(17, 0)?;
    let records = if fixed == 0 { count } else { fixed };
    if count > limit || !yes(h, 25, records)? {
        return Ok(false);
    }
    for i in 0..records {
        if !yes(h, 26, i)? {
            return Ok(false);
        }
    }
    Effect::Smoke.publish(h, count)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Script<'a>(&'a [(u8, u32, u32)]);
    impl Host for Script<'_> {
        fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
            let (&(expected, value, reply), tail) = self.0.split_first().unwrap();
            assert_eq!((op, arg), (expected, value));
            self.0 = tail;
            Ok(reply)
        }
    }

    #[test]
    fn fixed_smoke_uses_saved_count_and_live_roof() {
        let mut h = Script(&[
            (21, 0, 1),
            (22, 0, 25),
            (23, 0, 1),
            (24, 0, 1),
            (17, 0, 2),
            (25, 1, 1),
            (26, 0, 1),
            (2, 2, 0),
            (0, 0, 2),
            (1, 0, 1),
            (3, 0, 3),
            (5, 0, 0),
            (0, 0, 1),
        ]);
        assert!(legacy_smoke(&mut h).unwrap());
        assert!(h.0.is_empty());
    }

    #[test]
    fn second_light_rechecks_version_before_read() {
        let mut h = Script(&[
            (6, 0, 0),
            (14, 0, 1),
            (15, 0, 1),
            (16, 0, 4),
            (17, 0, 2),
            (18, 0, 141),
            (19, 0, 1),
            (16, 0, 20),
            (18, 0, 142),
            (20, 1, 1),
            (16, 0, 20),
            (12, 0, 0),
        ]);
        assert!(!Effect::Light.read(&mut h).unwrap());
        assert!(h.0.is_empty());
    }

    #[test]
    fn short_write_closes_without_setting_flag() {
        for effect in [Effect::Light, Effect::Smoke] {
            let mut h = Script(&[
                (6, 0, 0),
                (7, 0, 0),
                (0, 0, 1),
                (1, 0, 1),
                (0, 0, 1),
                (9, 0, 1),
                (10, 1, 4),
                (0, 0, 1),
                (1, 0, 1),
                (11, 0, 27),
                (12, 0, 0),
            ]);
            assert!(!effect.write(&mut h).unwrap());
            assert!(h.0.is_empty());
        }
    }
}
