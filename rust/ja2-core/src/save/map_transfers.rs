//! Map files share the synchronous object host. Only indices and scalar
//! replies cross the boundary; the current node, names and cursor stay native.
use super::{object_write::Host, IoAbort};

const END: u32 = 10;

pub fn next(host: &mut impl Host) -> Result<bool, IoAbort> {
    let first = host.event(0, 0, false)?;
    if first >= END {
        return Ok(false);
    }
    for _ in 0..2 {
        let candidate = host.event(1, first, false)?;
        // Confirm even out-of-range candidates, using the same flag snapshot.
        if host.event(2, candidate, false)? == 1 && (first..=END).contains(&candidate) {
            return Ok(host.event(3, candidate, true)? == 1);
        }
    }
    Ok(false)
}

pub fn visit(host: &mut impl Host) -> Result<bool, IoAbort> {
    let mode = host.event(0, 0, false)?; // save, surface load, underground load
    if mode > 2 {
        return Ok(false);
    }
    let mut first = 0;
    while first < END {
        let file = host.event(1, first, false)?;
        if file == END {
            break;
        }
        if file < first || file > END || host.event(2, file, true)? != 1 {
            return Ok(false);
        }
        if mode != 0 {
            match file {
                0 if host.event(3, file, true)? != 1 => return Ok(false),
                6 if mode == 1 && host.event(4, file, true)? != 1 => return Ok(false),
                7 => {
                    if host.event(5, file, false)? < 78
                        && host.event(6, file, false)? == 1
                        && host.event(7, file, true)? != 1
                    {
                        return Ok(false);
                    }
                    if mode == 1 && host.event(8, file, true)? != 1 {
                        return Ok(false);
                    }
                }
                _ => {}
            }
        }
        first = file + 1;
    }
    Ok(true)
}

pub fn load(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? < 81
        && host.event(1, 0, false)? == 1
        && host.event(2, 0, false)? == 1
    {
        if host.event(3, 0, true)? != 1 {
            return Ok(false);
        }
        let location = if host.event(4, 0, false)? != 0 {
            0x080b
        } else {
            0x0904
        };
        if host.event(5, location, true)? != 1 {
            return Ok(false);
        }
    }
    if host.event(6, 0, true)? != 1 {
        return Ok(false);
    }
    for sector in 0..256 {
        if host.event(7, sector, true)? != 1 || host.event(8, (sector + 1) * 100 / 255, true)? != 1
        {
            return Ok(false);
        }
    }
    loop {
        match host.event(9, 0, false)? {
            0 => return Ok(true),
            1 if host.event(10, 0, true)? == 1 && host.event(11, 0, true)? == 1 => {}
            _ => return Ok(false),
        }
    }
}

pub fn transfer(host: &mut impl Host) -> Result<bool, IoAbort> {
    // The embedded reader's buffer flag is checked separately by its caller.
    Ok(host.event(0, 0, false)? == 1 && host.event(1, 0, true)? != 0)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Script<'a>(&'a [(u8, u32, bool, u32)]);
    impl Host for Script<'_> {
        fn event(&mut self, op: u8, value: u32, apply: bool) -> Result<u32, IoAbort> {
            let (&(expected, arg, effect, result), rest) = self.0.split_first().ok_or(IoAbort)?;
            assert_eq!((op, value, apply), (expected, arg, effect));
            self.0 = rest;
            Ok(result)
        }
    }

    #[test]
    fn confirm_before_publication() {
        for (candidate, status) in [(0, 1), (11, 1), (u32::MAX, 1), (3, 0), (3, 255)] {
            for retry in [false, true] {
                let events = [
                    (0, 0, false, 2),
                    (1, 2, false, candidate),
                    (2, candidate, false, status),
                    (1, 2, false, 10),
                    (2, 10, false, retry as u32),
                    (3, 10, true, 1),
                ];
                let mut host = Script(&events[..5 + retry as usize]);
                assert_eq!(next(&mut host), Ok(retry));
                assert!(host.0.is_empty());
            }
        }
    }

    #[test]
    fn stop_before_repeated_or_unconfirmed_transfer() {
        for rejected in [0, 6, 11, u32::MAX] {
            let events = [
                (0, 0, false, 1),
                (1, 0, false, 6),
                (2, 6, true, 1),
                (4, 6, true, 1),
                (1, 7, false, rejected),
            ];
            let mut host = Script(&events);
            assert_eq!(visit(&mut host), Ok(false));
            assert!(host.0.is_empty());
        }
    }

    #[test]
    fn native_boolean_and_abort() {
        assert_eq!(transfer(&mut Script(&[(0, 0, false, 1)])), Err(IoAbort));
        for status in [0, 1, 2, 255] {
            let events = [(0, 0, false, 1), (1, 0, true, status)];
            assert_eq!(transfer(&mut Script(&events)), Ok(status != 0));
        }
    }
}
