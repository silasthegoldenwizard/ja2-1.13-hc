#![forbid(unsafe_code)]
//! Synchroner Verbrauch der neun gespeicherten Pools; Pool null bleibt unberührt.
use super::IoAbort;

#[derive(Clone, Copy, Default)]
pub struct Reply {
    pub success: bool,
    pub count: i32,
    pub action: u32,
    pub last: i32,
    pub slots: i32,
}
#[derive(Clone, Copy)]
pub enum Action {
    Pages(u8),
    Count(u8),
    Repage(u8, i32),
    Extent(u8, i32),
    Resize(u8, i32),
    Item(u8, i32),
}
pub trait Host {
    fn event(&mut self, action: Action) -> Result<Reply, IoAbort>;
}
pub fn read(host: &mut impl Host) -> Result<bool, IoAbort> {
    for block in 0..2 {
        if !host.event(Action::Pages(block))?.success {
            return Ok(false);
        }
    }
    for pool in 1..=9 {
        let r = host.event(Action::Count(pool))?;
        if !r.success || r.action == 0 || r.action > 3 {
            return Ok(false);
        }
        if r.action == 1 {
            if r.count != 0 || r.last != 0 || r.slots != 0 {
                return Ok(false);
            }
            continue;
        }
        if r.count == 0 {
            return Ok(false);
        }
        let slots = if r.action == 2 {
            if r.count < 0 || r.last != 0 || r.slots != 0 {
                return Ok(false);
            }
            r.count
        } else {
            if r.slots < 0 || (r.count > 0 && r.slots < r.count) {
                return Ok(false);
            }
            if !host.event(Action::Repage(pool, r.last))?.success {
                return Ok(false);
            }
            r.slots
        };
        if r.count > 0 && !host.event(Action::Extent(pool, r.count))?.success {
            return Ok(false);
        }
        if !host.event(Action::Resize(pool, slots))?.success {
            return Ok(false);
        }
        for item in 0..r.count {
            if !host.event(Action::Item(pool, item))?.success {
                return Ok(false);
            }
        }
    }
    Ok(true)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Mock {
        step: usize,
        fail: usize,
        exception: bool,
        mode: u32,
    }
    impl Host for Mock {
        fn event(&mut self, a: Action) -> Result<Reply, IoAbort> {
            let step = self.step;
            self.step += 1;
            if step == self.fail {
                return if self.exception {
                    Err(IoAbort)
                } else {
                    Ok(Reply::default())
                };
            }
            let mut r = Reply {
                success: true,
                ..Reply::default()
            };
            match a {
                Action::Pages(b) => assert_eq!(step, b as usize),
                Action::Count(p) => {
                    assert!((1..=9).contains(&p));
                    if p == 1 {
                        r.action = self.mode;
                        r.count = 2;
                        r.slots = 6;
                        r.last = 1;
                    } else {
                        r.action = 1;
                    }
                }
                Action::Repage(p, n) => {
                    assert_eq!((p, n), (1, 1));
                }
                Action::Extent(p, n) => {
                    assert_eq!((p, n), (1, 2));
                }
                Action::Resize(p, n) => {
                    assert_eq!((p, n), (1, 6));
                }
                Action::Item(p, n) => {
                    assert_eq!(p, 1);
                    assert!((0..2).contains(&n));
                }
            }
            Ok(r)
        }
    }
    #[test]
    fn complete_and_every_failure_stops_then_recovers() {
        let mut h = Mock {
            step: 0,
            fail: usize::MAX,
            exception: false,
            mode: 3,
        };
        assert_eq!(read(&mut h), Ok(true));
        let total = h.step;
        assert_eq!(total, 16);
        for fail in 0..total {
            for exception in [false, true] {
                h.step = 0;
                h.fail = fail;
                h.exception = exception;
                assert_eq!(
                    read(&mut h),
                    if exception { Err(IoAbort) } else { Ok(false) }
                );
                assert_eq!(h.step, fail + 1);
                h.step = 0;
                h.fail = usize::MAX;
                assert_eq!(read(&mut h), Ok(true));
            }
        }
    }
}
