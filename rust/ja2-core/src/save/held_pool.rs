#![forbid(unsafe_code)]
//! Verbrauchender Held-Pfad: keine Vorprüfung, kein Besitz nativer Daten.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Reset,
    Free,
    Begin,
    Read,
    Commit,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Abort {
    Allocation,
    Exception,
}
pub struct Reply {
    pub success: bool,
    pub position: u64,
    pub size: u64,
}
pub trait Host {
    fn event(&mut self, action: Action) -> Result<Reply, Abort>;
}
pub fn load(
    selected: bool,
    version: u32,
    empty: bool,
    host: &mut impl Host,
) -> Result<bool, Abort> {
    if !selected || version != 187 {
        return Ok(false);
    }
    host.event(Action::Reset)?;
    if empty {
        return Ok(true);
    }
    host.event(Action::Free)?;
    host.event(Action::Begin)?;
    let reply = match host.event(Action::Read) {
        Ok(reply) => reply,
        Err(Abort::Allocation) => return Ok(false),
        Err(e) => return Err(e),
    };
    if !reply.success || reply.position != reply.size {
        return Ok(false);
    }
    host.event(Action::Commit)?;
    Ok(true)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Mock {
        calls: Vec<Action>,
        fail: Option<(Action, Abort)>,
        success: bool,
        position: u64,
    }
    impl Host for Mock {
        fn event(&mut self, a: Action) -> Result<Reply, Abort> {
            self.calls.push(a);
            if let Some((at, e)) = self.fail {
                if a == at {
                    return Err(e);
                }
            }
            Ok(Reply {
                success: self.success,
                position: self.position,
                size: 12,
            })
        }
    }
    #[test]
    fn decisions_and_failure_order() {
        for selected in [false, true] {
            for version in [186, 187, 188] {
                for empty in [false, true] {
                    let mut h = Mock {
                        calls: vec![],
                        fail: None,
                        success: true,
                        position: 12,
                    };
                    let accepted = selected && version == 187;
                    assert_eq!(load(selected, version, empty, &mut h), Ok(accepted));
                    let expected = if !accepted {
                        vec![]
                    } else if empty {
                        vec![Action::Reset]
                    } else {
                        vec![
                            Action::Reset,
                            Action::Free,
                            Action::Begin,
                            Action::Read,
                            Action::Commit,
                        ]
                    };
                    assert_eq!(h.calls, expected);
                }
            }
        }
        for a in [
            Action::Reset,
            Action::Free,
            Action::Begin,
            Action::Read,
            Action::Commit,
        ] {
            for e in [Abort::Allocation, Abort::Exception] {
                let mut h = Mock {
                    calls: vec![],
                    fail: Some((a, e)),
                    success: true,
                    position: 12,
                };
                assert_eq!(
                    load(true, 187, false, &mut h),
                    if a == Action::Read && e == Abort::Allocation {
                        Ok(false)
                    } else {
                        Err(e)
                    }
                );
                assert_eq!(h.calls.last(), Some(&a));
            }
        }
        for (success, position) in [(false, 12), (true, 11), (true, 13)] {
            let mut h = Mock {
                calls: vec![],
                fail: None,
                success,
                position,
            };
            assert_eq!(load(true, 187, false, &mut h), Ok(false));
            assert_eq!(h.calls.last(), Some(&Action::Read));
        }
    }
}
