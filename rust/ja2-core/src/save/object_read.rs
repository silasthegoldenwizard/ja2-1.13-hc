//! synchrone Lesesteuerung, keine Veröffentlichung im Rust-Kern.
use super::IoAbort;

pub trait Host {
    fn event(&mut self, action: u8, value: u32) -> Result<u32, IoAbort>;
}
fn yes(h: &mut impl Host, action: u8, value: u32) -> Result<bool, IoAbort> {
    Ok(h.event(action, value)? != 0)
}
// Arten: Inventar=0, Objekt=1, Stapel=2, LBE=3.
// Die native Aktion 4 kapselt ausschließlich SaveReadCursor::fits.
pub fn read(h: &mut impl Host, kind: u8) -> Result<bool, IoAbort> {
    if kind > 3 {
        return Err(IoAbort);
    }
    if kind == 1 && !yes(h, 0, 0)? {
        return Ok(false);
    }
    let mut max_items = 0;
    if kind != 0 {
        let version = h.event(1, 0)?;
        if version < 102 {
            if kind != 1 {
                return Ok(false);
            }
            for action in [10, 11, 12, 13] {
                if !yes(h, action, 0)? {
                    return Ok(false);
                }
            }
            return yes(h, 19, 0);
        }
        if !yes(h, 2, 0)? {
            return Ok(false);
        }
        if kind == 1 {
            let item = h.event(14, 0)?;
            max_items = h.event(20, 0)?;
            if item >= max_items {
                return Ok(false);
            }
        }
    }
    if !yes(h, 3, 0)? || !yes(h, 4, 0)? {
        return Ok(false);
    }
    if kind == 3 {
        let unique_id = h.event(15, 0)? as i32;
        if unique_id < 0 || unique_id == i32::MAX {
            return Ok(false);
        }
    }
    let count = h.event(5, 0)?;
    if count > i32::MAX as u32 {
        return Err(IoAbort);
    }
    for index in 0..count {
        if !yes(h, 6, index)? {
            return Ok(false);
        }
        if kind == 0 {
            for action in [16, 17] {
                if !yes(h, action, index)? {
                    return Ok(false);
                }
            }
        }
        if kind == 1 {
            let fields = h.event(7, index)?;
            if fields > 3 {
                return Err(IoAbort);
            }
            if fields & 1 != 0 && h.event(21, index)? >= max_items {
                return Ok(false);
            }
            if fields & 2 != 0 && h.event(22, index)? >= max_items {
                return Ok(false);
            }
            if yes(h, 8, index)? && !yes(h, 9, index)? {
                return Ok(false);
            }
        }
        if !yes(h, 18, index)? {
            return Ok(false);
        }
    }
    if kind == 1 && !yes(h, 13, 0)? {
        return Ok(false);
    }
    yes(h, 19, 0)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Probe {
        version: u32,
        trace: Vec<(u8, u32)>,
        fail: usize,
        exception: bool,
    }
    impl Host for Probe {
        fn event(&mut self, a: u8, v: u32) -> Result<u32, IoAbort> {
            self.trace.push((a, v));
            if self.trace.len() == self.fail {
                return if self.exception { Err(IoAbort) } else { Ok(0) };
            }
            Ok(match a {
                1 => self.version,
                5 => 2,
                20 => 1000,
                _ => 1,
            })
        }
    }
    fn host(version: u32) -> Probe {
        Probe {
            version,
            trace: vec![],
            fail: usize::MAX,
            exception: false,
        }
    }
    #[test]
    fn versions_abort_and_healthy_followup() {
        for kind in 0..4 {
            for version in [101, 102, 187] {
                let mut base = host(version);
                let expected = kind < 2 || version >= 102;
                assert_eq!(read(&mut base, kind), Ok(expected));
                let trace = base.trace.clone();
                for pos in 1..=trace.len() {
                    let mut broken = host(version);
                    broken.fail = pos;
                    broken.exception = true;
                    assert_eq!(read(&mut broken, kind), Err(IoAbort));
                    assert_eq!(broken.trace.len(), pos);
                    let mut next = host(version);
                    assert_eq!(read(&mut next, kind), Ok(expected));
                    assert_eq!(next.trace, trace);
                }
            }
        }
    }
}
