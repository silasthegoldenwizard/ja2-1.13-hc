#![forbid(unsafe_code)]
//! Synchrone Serialisierung am bereits geöffneten IPQ-Handle.
use super::IoAbort;

#[derive(Clone, Copy, Default)]
pub struct Reply {
    pub success: bool,
    pub length: i32,
}
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Action {
    Pages(u8),
    Count(u8),
    Length(u8),
    Item(u8, i32),
}
pub trait Host {
    fn event(&mut self, action: Action) -> Result<Reply, IoAbort>;
}
pub fn write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for block in 0..2 {
        if !host.event(Action::Pages(block))?.success {
            return Ok(false);
        }
    }
    for pool in 1..=9 {
        if !host.event(Action::Count(pool))?.success {
            return Ok(false);
        }
        let mut item = 0;
        loop {
            let reply = host.event(Action::Length(pool))?;
            if !reply.success {
                return Ok(false);
            }
            if item >= reply.length {
                break;
            }
            if !host.event(Action::Item(pool, item))?.success {
                return Ok(false);
            }
            // item < length <= INT32_MAX guarantees this increment fits.
            item += 1;
        }
    }
    Ok(true)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Mock {
        calls: Vec<Action>,
        fail: usize,
        exception: bool,
    }
    impl Host for Mock {
        fn event(&mut self, action: Action) -> Result<Reply, IoAbort> {
            self.calls.push(action);
            if self.calls.len() == self.fail {
                return if self.exception {
                    Err(IoAbort)
                } else {
                    Ok(Reply::default())
                };
            }
            let length = match action {
                Action::Length(1) => {
                    // Shrink after the first item: caching the initial length is wrong.
                    if self.calls.contains(&Action::Item(1, 0)) {
                        1
                    } else {
                        2
                    }
                }
                Action::Length(2) => -1, // Original INT32 cast of a large size.
                _ => 0,
            };
            Ok(Reply {
                success: true,
                length,
            })
        }
    }
    #[test]
    fn sequence_failures_and_recovery() {
        let mut h = Mock {
            calls: vec![],
            fail: usize::MAX,
            exception: false,
        };
        assert_eq!(write(&mut h), Ok(true));
        let expected = h.calls.clone();
        assert_eq!(expected.len(), 22);
        assert_eq!(
            &expected[..6],
            &[
                Action::Pages(0),
                Action::Pages(1),
                Action::Count(1),
                Action::Length(1),
                Action::Item(1, 0),
                Action::Length(1)
            ]
        );
        assert!(!expected.contains(&Action::Item(1, 1)));
        for fail in 1..=expected.len() {
            for exception in [false, true] {
                h.calls.clear();
                h.fail = fail;
                h.exception = exception;
                assert_eq!(
                    write(&mut h),
                    if exception { Err(IoAbort) } else { Ok(false) }
                );
                assert_eq!(h.calls, expected[..fail]);
                h.calls.clear();
                h.fail = usize::MAX;
                assert_eq!(write(&mut h), Ok(true));
                assert_eq!(h.calls, expected);
            }
        }
    }
}
