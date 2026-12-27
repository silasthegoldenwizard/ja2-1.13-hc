//! Synchrone Kopflesesteuerung; der Host besitzt Puffer und Datei.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Abort {
    Exception,
    Protocol,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Action {
    Zero,
    Slot,
    Name,
    Exists,
    Open,
    Read,
    Close,
    Validate,
    Vacate,
    Missing,
}
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Reply {
    pub value: u32,
    pub count: u32,
}
pub trait Host {
    fn event(&mut self, action: Action, slot: u8) -> Result<Reply, Abort>;
}
fn call(host: &mut impl Host, action: Action, slot: u8) -> Result<u32, Abort> {
    let r = host.event(action, slot)?;
    if r.count != 0 {
        return Err(Abort::Protocol);
    }
    Ok(r.value)
}
fn ack(host: &mut impl Host, action: Action, slot: u8) -> Result<(), Abort> {
    if call(host, action, slot)? == 0 {
        Ok(())
    } else {
        Err(Abort::Protocol)
    }
}
fn boolean(host: &mut impl Host, action: Action, slot: u8) -> Result<bool, Abort> {
    match call(host, action, slot)? {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(Abort::Protocol),
    }
}
/// Bei Exceptions sofort zurückkehren: keine zusätzliche Freigabe/Rücknahme
/// gegenüber dem Original. Bei ungültiger Read-Antwort die erworbene Datei
/// einmal schließen. Nach Close nie erneut schließen, auch bei falscher Quittung.
pub fn load(size: u32, host: &mut impl Host) -> Result<bool, Abort> {
    if size == 0 {
        return Err(Abort::Protocol);
    }
    ack(host, Action::Zero, 0)?;
    let slot = call(host, Action::Slot, 0)?;
    if slot == u32::MAX {
        return Ok(false);
    }
    let slot = u8::try_from(slot)
        .ok()
        .filter(|s| *s < 255)
        .ok_or(Abort::Protocol)?;
    ack(host, Action::Name, slot)?;
    if !boolean(host, Action::Exists, slot)? {
        ack(host, Action::Vacate, slot)?;
        ack(host, Action::Missing, slot)?;
        return Ok(false);
    }
    let opened = boolean(host, Action::Open, slot);
    if opened == Err(Abort::Protocol) {
        ack(host, Action::Close, slot)?;
        return Err(Abort::Protocol);
    }
    if !opened? {
        ack(host, Action::Vacate, slot)?;
        return Ok(false);
    }
    let read = host.event(Action::Read, slot);
    if read == Err(Abort::Exception) {
        return Err(Abort::Exception);
    }
    ack(host, Action::Close, slot)?;
    let read = read?;
    if read.value > 1 {
        return Err(Abort::Protocol);
    }
    if read.value == 0 || read.count != size || !boolean(host, Action::Validate, slot)? {
        ack(host, Action::Zero, slot)?;
        ack(host, Action::Vacate, slot)?;
        return Ok(false);
    }
    Ok(true)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Mock {
        trace: Vec<(Action, u8)>,
        fail: Option<(usize, Abort)>,
        slot: u32,
        exists: bool,
        open: bool,
        read: Reply,
        valid: bool,
    }
    impl Default for Mock {
        fn default() -> Self {
            Self {
                trace: vec![],
                fail: None,
                slot: 254,
                exists: true,
                open: true,
                read: Reply {
                    value: 1,
                    count: 1580,
                },
                valid: true,
            }
        }
    }
    impl Host for Mock {
        fn event(&mut self, a: Action, s: u8) -> Result<Reply, Abort> {
            self.trace.push((a, s));
            if let Some((n, e)) = self.fail {
                if self.trace.len() == n {
                    return Err(e);
                }
            }
            Ok(match a {
                Action::Slot => Reply {
                    value: self.slot,
                    count: 0,
                },
                Action::Exists => Reply {
                    value: self.exists as u32,
                    count: 0,
                },
                Action::Open => Reply {
                    value: self.open as u32,
                    count: 0,
                },
                Action::Read => self.read,
                Action::Validate => Reply {
                    value: self.valid as u32,
                    count: 0,
                },
                _ => Reply::default(),
            })
        }
    }
    #[test]
    fn exact_success_and_every_exception() {
        let expected = [
            (Action::Zero, 0),
            (Action::Slot, 0),
            (Action::Name, 254),
            (Action::Exists, 254),
            (Action::Open, 254),
            (Action::Read, 254),
            (Action::Close, 254),
            (Action::Validate, 254),
        ];
        let mut h = Mock::default();
        assert_eq!(load(1580, &mut h), Ok(true));
        assert_eq!(h.trace, expected);
        for n in 1..=expected.len() {
            let mut h = Mock {
                fail: Some((n, Abort::Exception)),
                ..Mock::default()
            };
            assert_eq!(load(1580, &mut h), Err(Abort::Exception));
            assert_eq!(h.trace, &expected[..n]);
            h.fail = None;
            h.trace.clear();
            assert_eq!(load(1580, &mut h), Ok(true));
            assert_eq!(h.trace, expected);
        }
    }
    #[test]
    fn file_failure_matrix() {
        for exists in [false, true] {
            for open in [false, true] {
                for value in [0, 1] {
                    for count in [0, 1579, 1580, 1581, u32::MAX] {
                        for valid in [false, true] {
                            let mut h = Mock {
                                exists,
                                open,
                                read: Reply { value, count },
                                valid,
                                ..Mock::default()
                            };
                            let success = exists && open && value == 1 && count == 1580 && valid;
                            assert_eq!(load(1580, &mut h), Ok(success));
                            let actions: Vec<_> = h.trace.iter().map(|x| x.0).collect();
                            assert_eq!(
                                actions.iter().filter(|a| **a == Action::Close).count(),
                                usize::from(exists && open)
                            );
                            assert_eq!(
                                actions.contains(&Action::Validate),
                                exists && open && value == 1 && count == 1580
                            );
                            assert_eq!(actions.contains(&Action::Vacate), !success);
                            assert_eq!(actions.contains(&Action::Missing), !exists);
                            if exists && open {
                                assert!(
                                    actions.iter().position(|a| *a == Action::Close).unwrap()
                                        > actions.iter().position(|a| *a == Action::Read).unwrap()
                                );
                            }
                        }
                    }
                }
            }
        }
    }
    #[test]
    fn boundaries_and_protocol() {
        for slot in [0, 248, 254, 255, 256, u32::MAX] {
            let mut h = Mock {
                slot,
                ..Mock::default()
            };
            assert_eq!(
                load(1580, &mut h),
                if slot < 255 {
                    Ok(true)
                } else if slot == u32::MAX {
                    Ok(false)
                } else {
                    Err(Abort::Protocol)
                }
            );
            if slot >= 255 {
                assert_eq!(h.trace.len(), 2)
            }
        }
        let mut h = Mock::default();
        assert_eq!(load(0, &mut h), Err(Abort::Protocol));
        assert!(h.trace.is_empty());
        for n in 1..=8 {
            let mut h = Mock {
                fail: Some((n, Abort::Protocol)),
                ..Mock::default()
            };
            assert_eq!(load(1580, &mut h), Err(Abort::Protocol));
            assert_eq!(h.trace.len(), n + usize::from(n == 5 || n == 6));
            h.fail = None;
            h.trace.clear();
            assert_eq!(load(1580, &mut h), Ok(true));
        }
    }
}
