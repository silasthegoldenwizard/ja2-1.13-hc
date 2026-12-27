#![forbid(unsafe_code)]
//! Späte verbrauchende Dateisteuerung; native Ressourcen bleiben beim Host.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Reset,
    Path,
    Open,
    Free,
    Begin,
    Read,
    Close,
    Commit,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Abort {
    Allocation,
    Exception,
}
pub trait Host {
    fn event(&mut self, action: Action) -> Result<bool, Abort>;
}
pub fn load(host: &mut impl Host) -> Result<bool, Abort> {
    host.event(Action::Reset)?;
    host.event(Action::Path)?;
    if !host.event(Action::Open)? {
        return Ok(true);
    }
    host.event(Action::Free)?;
    host.event(Action::Begin)?;
    let read = host.event(Action::Read);
    // Auch nach einer Leseausnahme schließen; Schlussausnahme hat Vorrang.
    host.event(Action::Close)?;
    let success = match read {
        Ok(value) => value,
        Err(Abort::Allocation) => false,
        Err(error) => return Err(error),
    };
    if success {
        host.event(Action::Commit)?;
    }
    Ok(success)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Mock {
        calls: Vec<Action>,
        read: Result<bool, Abort>,
        close: Result<bool, Abort>,
        open: bool,
    }
    impl Host for Mock {
        fn event(&mut self, a: Action) -> Result<bool, Abort> {
            self.calls.push(a);
            match a {
                Action::Read => self.read,
                Action::Close => self.close,
                Action::Open => Ok(self.open),
                _ => Ok(true),
            }
        }
    }
    #[test]
    fn competing_failures_and_following_load() {
        for read in [
            Ok(true),
            Ok(false),
            Err(Abort::Allocation),
            Err(Abort::Exception),
        ] {
            for close in [Ok(true), Err(Abort::Allocation), Err(Abort::Exception)] {
                let mut h = Mock {
                    calls: vec![],
                    read,
                    close,
                    open: true,
                };
                let expected = close.and(match read {
                    Err(Abort::Allocation) => Ok(false),
                    r => r,
                });
                assert_eq!(load(&mut h), expected);
                let mut actions = vec![
                    Action::Reset,
                    Action::Path,
                    Action::Open,
                    Action::Free,
                    Action::Begin,
                    Action::Read,
                    Action::Close,
                ];
                if expected == Ok(true) {
                    actions.push(Action::Commit);
                }
                assert_eq!(h.calls, actions);
                h.calls.clear();
                h.read = Ok(true);
                h.close = Ok(true);
                assert_eq!(load(&mut h), Ok(true));
                assert_eq!(h.calls.last(), Some(&Action::Commit));
            }
        }
        let mut h = Mock {
            calls: vec![],
            read: Ok(false),
            close: Ok(true),
            open: false,
        };
        assert_eq!(load(&mut h), Ok(true));
        assert_eq!(h.calls, [Action::Reset, Action::Path, Action::Open]);
    }
}
