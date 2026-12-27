//! Indexlose IPQ-Aufnahme; Bytes, Vektor und Dateibesitz bleiben beim Host.

/// Prüft nur das aktuell benötigte Feld: Version, Welt, Merkmalsbildschirm, IPQ.
pub fn selection_step(field: u8, value: u32) -> Option<bool> {
    match field {
        0 => Some(value == 187),
        1 => Some(value == 0),
        2 | 3 => Some(value != 0),
        _ => None,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Abort {
    Allocation,
    Exception,
    Protocol,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Action {
    Reset,
    Name,
    Exists,
    Open,
    Extent,
    Read,
    Append,
    Close,
    Span,
    Publish,
}
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Reply {
    pub value: u64,
    pub count: u64,
    pub position: u64,
}
pub trait Host {
    fn event(&mut self, action: Action, argument: u64) -> Result<Reply, Abort>;
}
fn call(h: &mut impl Host, a: Action, n: u64) -> Result<u64, Abort> {
    let r = h.event(a, n)?;
    if r.count != 0 || r.position != 0 {
        return Err(Abort::Protocol);
    }
    Ok(r.value)
}
fn ack(h: &mut impl Host, a: Action, n: u64) -> Result<(), Abort> {
    if call(h, a, n)? == 0 {
        Ok(())
    } else {
        Err(Abort::Protocol)
    }
}
fn boolean(h: &mut impl Host, a: Action) -> Result<bool, Abort> {
    match call(h, a, 0)? {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(Abort::Protocol),
    }
}
enum Captured {
    Late,
    Complete(u64),
    Rejected,
}
fn blocks(h: &mut impl Host) -> Result<Captured, Abort> {
    let r = h.event(Action::Extent, 0)?;
    if r.value > 1 {
        return Err(Abort::Protocol);
    }
    if r.value == 0 || r.position != 0 {
        return Ok(Captured::Rejected);
    }
    if r.count > i32::MAX as u64 {
        return Ok(Captured::Late);
    }
    let mut have = 0;
    while have < r.count {
        let n = (r.count - have).min(16384);
        let b = h.event(Action::Read, n)?;
        if b.value > 1 || b.position != 0 {
            return Err(Abort::Protocol);
        }
        if b.value == 0 || b.count != n {
            return Ok(Captured::Rejected);
        }
        ack(h, Action::Append, n)?;
        have += n;
    }
    Ok(Captured::Complete(have))
}
/// Ein Schluss für erworbene Handles; dessen Fehler hat Vorrang. Allocation
/// wird ausschließlich innerhalb Extent/Read/Append zur normalen Ablehnung.
/// Span sieht ausschließlich vollständig erfasste Dateien, Publish nur einen
/// akzeptierten Präfix. Der Host hält nie eine Vektorreferenz über Append.
pub fn capture(slot: u8, h: &mut impl Host) -> Result<bool, Abort> {
    ack(h, Action::Reset, 0)?;
    ack(h, Action::Name, u64::from(slot))?;
    if !boolean(h, Action::Exists)? {
        ack(h, Action::Publish, 0)?;
        return Ok(true);
    }
    let opened = boolean(h, Action::Open);
    if opened == Err(Abort::Protocol) {
        ack(h, Action::Close, 0)?;
    }
    if !opened? {
        ack(h, Action::Publish, 0)?;
        return Ok(true);
    }
    let captured = blocks(h);
    ack(h, Action::Close, 0)?;
    let size = match captured {
        Ok(Captured::Late) => return Ok(true),
        Ok(Captured::Rejected) | Err(Abort::Allocation) => return Ok(false),
        Ok(Captured::Complete(n)) => n,
        Err(e) => return Err(e),
    };
    let used = call(h, Action::Span, 0)?;
    if used == 0 || used > size {
        return Ok(false);
    }
    ack(h, Action::Publish, used)?;
    Ok(true)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct Mock {
        size: u64,
        pos: u64,
        have: u64,
        selected: bool,
        exists: bool,
        open: bool,
        extent: bool,
        used: u64,
        trace: Vec<(Action, u64)>,
        fail: Option<(Action, usize, Abort)>,
        reads: usize,
        short: usize,
        status: usize,
    }
    impl Default for Mock {
        fn default() -> Self {
            Self {
                size: 32769,
                pos: 0,
                have: 0,
                selected: false,
                exists: true,
                open: true,
                extent: true,
                used: 13782,
                trace: vec![],
                fail: None,
                reads: 0,
                short: 0,
                status: 0,
            }
        }
    }
    impl Host for Mock {
        fn event(&mut self, a: Action, n: u64) -> Result<Reply, Abort> {
            self.trace.push((a, n));
            if a == Action::Read {
                self.reads += 1;
            }
            if let Some((action, step, e)) = self.fail {
                if a == action && (step == 0 || self.reads == step) {
                    return Err(e);
                }
            }
            let mut r = Reply::default();
            match a {
                Action::Reset => {
                    self.have = 0;
                    self.selected = false;
                    self.reads = 0;
                }
                Action::Exists => r.value = u64::from(self.exists),
                Action::Open => r.value = u64::from(self.open),
                Action::Extent => {
                    r.value = u64::from(self.extent);
                    r.count = self.size;
                    r.position = self.pos;
                }
                Action::Read => {
                    r.value = u64::from(self.status != self.reads);
                    r.count = n - u64::from(self.short == self.reads);
                }
                Action::Append => self.have += n,
                Action::Span => r.value = self.used,
                Action::Publish => {
                    self.have = n;
                    self.selected = true;
                }
                _ => {}
            }
            Ok(r)
        }
    }
    fn count(h: &Mock, a: Action) -> usize {
        h.trace.iter().filter(|x| x.0 == a).count()
    }
    #[test]
    fn block_faults_and_followup() {
        for size in [108u64, 13782, 16384, 16385, 32769] {
            for stage in 1..=size.div_ceil(16384) {
                for mode in 0..5 {
                    let mut h = Mock {
                        size,
                        used: size.min(13782),
                        ..Mock::default()
                    };
                    match mode {
                        0 => h.short = stage as usize,
                        1 => h.status = stage as usize,
                        2 => h.fail = Some((Action::Read, stage as usize, Abort::Allocation)),
                        3 => h.fail = Some((Action::Read, stage as usize, Abort::Exception)),
                        _ => h.fail = Some((Action::Append, stage as usize, Abort::Allocation)),
                    }
                    assert_eq!(
                        capture(255, &mut h),
                        if mode == 3 {
                            Err(Abort::Exception)
                        } else {
                            Ok(false)
                        }
                    );
                    assert!(!h.selected);
                    assert_eq!(h.have, (stage - 1) * 16384);
                    assert_eq!(count(&h, Action::Close), 1);
                    assert_eq!(count(&h, Action::Span), 0);
                    h.fail = None;
                    h.short = 0;
                    h.status = 0;
                    h.trace.clear();
                    assert_eq!(capture(0, &mut h), Ok(true));
                    assert!(h.selected);
                    assert_eq!(h.have, h.used);
                    assert_eq!(count(&h, Action::Close), 1);
                }
            }
        }
    }
    #[test]
    fn wide_extent_absence_and_prefix() {
        for size in [
            0,
            1,
            13782,
            2147483647,
            2147483648,
            u32::MAX as u64,
            u64::MAX,
        ] {
            for pos in [0, 1, u64::MAX] {
                let mut h = Mock {
                    size,
                    pos,
                    used: 0,
                    ..Mock::default()
                };
                // Avoid executing the INT32_MAX loop; fail its first real read.
                h.status = 1;
                assert_eq!(capture(1, &mut h), Ok(pos == 0 && size > i32::MAX as u64));
                assert!(!h.selected);
                assert_eq!(count(&h, Action::Close), 1);
                assert_eq!(
                    count(&h, Action::Read),
                    usize::from(pos == 0 && size > 0 && size <= i32::MAX as u64)
                );
            }
        }
        for (exists, open) in [(false, true), (true, false)] {
            let mut h = Mock {
                exists,
                open,
                ..Mock::default()
            };
            assert_eq!(capture(1, &mut h), Ok(true));
            assert!(h.selected);
            assert_eq!(h.have, 0);
            assert_eq!(count(&h, Action::Close), 0);
        }
        for used in [0, 32770, u64::MAX] {
            let mut h = Mock {
                used,
                ..Mock::default()
            };
            assert_eq!(capture(1, &mut h), Ok(false));
            assert!(!h.selected);
            assert_eq!(h.have, 32769);
        }
    }
    #[test]
    fn allocation_scope_and_finish() {
        for a in [
            Action::Reset,
            Action::Name,
            Action::Exists,
            Action::Open,
            Action::Extent,
            Action::Read,
            Action::Append,
            Action::Close,
            Action::Span,
            Action::Publish,
        ] {
            let mut h = Mock {
                fail: Some((a, 0, Abort::Allocation)),
                ..Mock::default()
            };
            assert_eq!(
                capture(0, &mut h),
                if matches!(a, Action::Extent | Action::Read | Action::Append) {
                    Ok(false)
                } else {
                    Err(Abort::Allocation)
                }
            );
            assert_eq!(
                count(&h, Action::Close),
                usize::from(matches!(
                    a,
                    Action::Extent
                        | Action::Read
                        | Action::Append
                        | Action::Close
                        | Action::Span
                        | Action::Publish
                ))
            );
            assert!(!h.selected);
        }
    }
}
