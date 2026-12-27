//! Indexlose Suchsteuerung. Der Host führt jede Wirkung synchron aus.
use super::slot;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Abort;

pub trait Host {
    fn occupancy(&mut self, slot: u8, occupied: bool) -> Result<(), Abort>;
    fn invalidate_time(&mut self, slot: u8) -> Result<(), Abort>;
    fn exists(&mut self, slot: u8) -> Result<bool, Abort>;
    fn header(&mut self, row: u8) -> Result<bool, Abort>;
    fn modification_time(&mut self, slot: u8) -> Result<(), Abort>;
}

fn window(start: u16, rows: u16) -> Result<(), Abort> {
    if start <= 255 && rows <= 255 && u32::from(start) + u32::from(rows) <= 255 {
        Ok(())
    } else {
        Err(Abort)
    }
}

/// Alle Grenzen vor der ersten Wirkung prüfen. Bei Host-Abbruch keine weitere
/// Wirkung und kein Rückfall; vorherige Wirkungen bleiben wie im C++-Original.
pub fn initialize(start: u16, rows: u16, host: &mut impl Host) -> Result<(), Abort> {
    window(start, rows)?;
    for id in 0..254 {
        host.occupancy(id, false)?;
    }
    for row in 0..rows {
        let id = slot(start, i32::from(row)).ok_or(Abort)?;
        host.invalidate_time(id)?;
        let occupied = host.exists(id)? && host.header(row as u8)?;
        host.occupancy(id, occupied)?;
        if occupied {
            host.modification_time(id)?;
        }
    }
    Ok(())
}

/// Eigene Existenzsuche ohne Tabellen-, Kopf- oder Zeitzugriff.
pub fn any(start: u16, rows: u16, host: &mut impl Host) -> Result<bool, Abort> {
    window(start, rows)?;
    for row in 0..rows {
        let id = slot(start, i32::from(row)).ok_or(Abort)?;
        if host.exists(id)? {
            return Ok(true);
        }
    }
    Ok(false)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[derive(Default)]
    struct Mock {
        calls: Vec<(u8, u8, bool)>,
        fail: Option<usize>,
    }
    impl Mock {
        fn call(&mut self, action: u8, id: u8, value: bool) -> Result<(), Abort> {
            self.calls.push((action, id, value));
            if self.fail == Some(self.calls.len()) {
                Err(Abort)
            } else {
                Ok(())
            }
        }
    }
    impl Host for Mock {
        fn occupancy(&mut self, id: u8, value: bool) -> Result<(), Abort> {
            self.call(1, id, value)
        }
        fn invalidate_time(&mut self, id: u8) -> Result<(), Abort> {
            self.call(2, id, false)
        }
        fn exists(&mut self, id: u8) -> Result<bool, Abort> {
            self.call(3, id, false)?;
            Ok(id == 254)
        }
        fn header(&mut self, row: u8) -> Result<bool, Abort> {
            self.call(4, row, false)?;
            Ok(true)
        }
        fn modification_time(&mut self, id: u8) -> Result<(), Abort> {
            self.call(5, id, false)
        }
    }
    #[test]
    fn boundaries_before_effects() {
        for start in 0..=256 {
            for rows in 0..=256 {
                let mut h = Mock::default();
                let valid = start + rows <= 255;
                assert_eq!(initialize(start, rows, &mut h).is_ok(), valid);
                if !valid {
                    assert!(h.calls.is_empty());
                }
            }
        }
    }
    #[test]
    fn relative_header_and_visible_occupancy() {
        let mut h = Mock::default();
        initialize(253, 2, &mut h).unwrap();
        assert_eq!(
            &h.calls[254..],
            &[
                (2, 253, false),
                (3, 253, false),
                (1, 253, false),
                (2, 254, false),
                (3, 254, false),
                (4, 1, false),
                (1, 254, true),
                (5, 254, false)
            ]
        );
        h.calls.clear();
        assert_eq!(any(253, 2, &mut h), Ok(true));
        assert_eq!(h.calls, [(3, 253, false), (3, 254, false)]);
        h.calls.clear();
        initialize(255, 0, &mut h).unwrap();
        assert_eq!(h.calls.len(), 254);
    }
    #[test]
    fn every_abort_stops_and_recovers() {
        for failure in 1..=259 {
            let mut h = Mock {
                fail: Some(failure),
                ..Mock::default()
            };
            assert_eq!(initialize(254, 1, &mut h), Err(Abort));
            assert_eq!(h.calls.len(), failure);
            h.fail = None;
            h.calls.clear();
            assert_eq!(initialize(254, 1, &mut h), Ok(()));
            assert_eq!(h.calls.len(), 259);
        }
    }
}
