//! Steuerung der vier nativen Objektwriter; Aktionen sind synchron und geliehen.
use super::IoAbort;

pub trait Host {
    fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort>;
}
fn selected(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(7, 0, false)? != 0 || host.event(8, 0, false)? != 0)
}
pub fn write(host: &mut impl Host, kind: u8, map: bool) -> Result<bool, IoAbort> {
    if kind > 3 {
        return Err(IoAbort);
    }
    let mut count = 0u32;
    if kind == 1 {
        host.event(3, 0, map)?;
        while host.event(4, 0, map)? != 0 {
            if selected(host)? {
                count = count.wrapping_add(1);
            } else {
                host.event(9, 0, map)?;
            }
            host.event(5, 0, map)?;
        }
    } else {
        count = host.event(0, 0, map)?;
    }
    if kind != 3 && host.event(1, 0, map)? == 0 {
        return Ok(false);
    }
    if host.event(2, count, map)? == 0 {
        return Ok(false);
    }
    if kind == 3 {
        for index in 0..(count as i32).max(0) as u32 {
            for action in [6, 12, 13] {
                if host.event(action, index, map)? == 0 {
                    return Ok(false);
                }
            }
        }
    } else {
        host.event(3, 0, map)?;
        let mut index = 0u32;
        while host.event(4, 0, map)? != 0 {
            if (kind != 1 || selected(host)?) && host.event(6, index, kind != 0 && map)? == 0 {
                return Ok(false);
            }
            if kind == 2
                && host.event(10, index, map)? != 0
                && (host.event(14, index, map)? == 0 || host.event(11, index, map)? == 0)
            {
                return Ok(false);
            }
            host.event(5, 0, map)?;
            index = index.wrapping_add(1);
        }
    }
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Probe {
        cursor: u32,
        trace: Vec<(u8, u32, bool)>,
        fail: usize,
        exception: bool,
        nas: bool,
    }
    impl Host for Probe {
        fn event(&mut self, a: u8, v: u32, m: bool) -> Result<u32, IoAbort> {
            self.trace.push((a, v, m));
            if self.trace.len() == self.fail {
                return if self.exception { Err(IoAbort) } else { Ok(0) };
            }
            Ok(match a {
                0 => 2,
                3 => {
                    self.cursor = 0;
                    1
                }
                4 => (self.cursor < 2) as u32,
                5 => {
                    self.cursor += 1;
                    1
                }
                7 => (self.cursor == 0) as u32,
                8 => self.nas as u32,
                10 => (self.cursor == 1) as u32,
                _ => 1,
            })
        }
    }
    fn probe(nas: bool) -> Probe {
        Probe {
            cursor: 0,
            trace: vec![],
            fail: usize::MAX,
            exception: false,
            nas,
        }
    }
    #[test]
    fn actions_flags_short_circuit_and_two_passes() {
        for kind in 0..4 {
            for map in [false, true] {
                for nas in [false, true] {
                    let mut h = probe(nas);
                    assert_eq!(write(&mut h, kind, map), Ok(true));
                    if kind == 2 {
                        // 10 ist nur beim zweiten Eintrag wahr.
                        assert_eq!(
                            h.trace.iter().map(|x| x.0).collect::<Vec<_>>(),
                            [0, 1, 2, 3, 4, 6, 10, 5, 4, 6, 10, 14, 11, 5, 4]
                        );
                    }
                    if kind == 1 {
                        assert_eq!(h.trace.iter().filter(|x| x.0 == 3).count(), 2);
                        assert_eq!(h.trace.iter().filter(|x| x.0 == 7).count(), 4);
                        assert_eq!(h.trace.iter().filter(|x| x.0 == 8).count(), 2);
                        assert_eq!(
                            h.trace.iter().filter(|x| x.0 == 9).count(),
                            if nas { 0 } else { 1 }
                        );
                        assert_eq!(
                            h.trace.iter().find(|x| x.0 == 2).unwrap().1,
                            if nas { 2 } else { 1 }
                        );
                    }
                    for x in h.trace.iter().filter(|x| x.0 == 6) {
                        assert_eq!(x.2, kind != 0 && map);
                    }
                    let trace = h.trace.clone();
                    // Every host exception must stop immediately. A subsequent healthy
                    // invocation has the complete original trace, with no retained state.
                    for index in 1..=trace.len() {
                        let mut bad = probe(nas);
                        bad.fail = index;
                        bad.exception = true;
                        assert_eq!(write(&mut bad, kind, map), Err(IoAbort));
                        assert_eq!(bad.trace, trace[..index]);
                        let mut next = probe(nas);
                        assert_eq!(write(&mut next, kind, map), Ok(true));
                        assert_eq!(next.trace, trace);
                    }
                    // False write/child/missing-LBE results abort; short writes are
                    // represented solely by the native boolean, never a byte count.
                    for (index, x) in trace
                        .iter()
                        .enumerate()
                        .filter(|(_, x)| matches!(x.0, 1 | 2 | 6 | 11 | 12 | 13 | 14))
                    {
                        let mut bad = probe(nas);
                        bad.fail = index + 1;
                        assert_eq!(
                            write(&mut bad, kind, map),
                            Ok(false),
                            "kind {kind} action {}",
                            x.0
                        );
                        assert_eq!(bad.trace, trace[..=index]);
                    }
                }
            }
        }
    }
}
