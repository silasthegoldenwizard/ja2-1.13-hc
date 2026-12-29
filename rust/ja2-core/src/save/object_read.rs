//! synchrone Lesesteuerung, keine Veröffentlichung im Rust-Kern.
use super::IoAbort;

pub mod effects;

pub mod embedded {
    use super::{profiles::checked, yes, Host, IoAbort};

    // The host keeps the original size, phase and status for the legacy retry.
    fn next_restore_action(h: &mut impl Host, phase: u32, ok: bool) -> Result<u32, IoAbort> {
        let first = h.event(6, phase * 2 + u32::from(ok))?;
        Ok(checked(h, first, |v| v <= 4)?.unwrap_or(0))
    }

    pub fn restore_file(h: &mut impl Host) -> Result<bool, IoAbort> {
        if (yes(h, 0, 0)? && !yes(h, 1, 0)?) || !yes(h, 2, 0)? {
            return Ok(false);
        }
        let ready = yes(h, 3, 0)? && yes(h, 4, 0)?;
        let mut action = next_restore_action(h, 0, ready)?;
        if action == 1 {
            let read = yes(h, 5, 0)? && yes(h, 11, 0)?;
            action = next_restore_action(h, 1, read)?;
        }
        if action == 2 {
            // A thrown write and a returned short count have different teardown.
            let returned = yes(h, 12, 0)?;
            let complete = returned && yes(h, 13, 0)?;
            action = next_restore_action(h, 2, complete)?;
            if returned && action == 0 {
                h.event(14, 0)?;
                h.event(15, 0)?;
            }
        }
        if action != 3 {
            return Ok(false);
        }
        h.event(16, 0)?;
        let closed = yes(h, 14, 0)?;
        Ok(next_restore_action(h, 3, closed)? == 4)
    }

    fn subject(h: &mut impl Host) -> Result<bool, IoAbort> {
        // Length, checked UTF-16 byte count, wire read, conversion, native copy.
        for op in 6..=10 {
            if !yes(h, op, 0)? {
                return Ok(false);
            }
        }
        Ok(true)
    }

    fn record(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(5, 0)? >= 118 && yes(h, 11, 0)? {
            if !yes(h, 12, 0)? {
                return Ok(false);
            }
            h.event(13, 0)?;
        } else {
            for field in 0..14 {
                h.event(14, field)?;
            }
            if h.event(5, 0)? >= 118 {
                h.event(14, 14)?;
                h.event(14, 15)?;
            } else {
                h.event(15, 4)?; // Absent destination and alignment, no input.
            }
        }
        yes(h, 16, 52)
    }

    fn order_body(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(18, 0)? != 320 || h.event(5, 0)? < 187 {
            return Ok(true);
        }
        if !yes(h, 19, 0)? || !yes(h, 20, 0)? {
            return Ok(false);
        }
        if !yes(h, 21, 0)? || (h.event(22, 0)? != 0 && !yes(h, 23, 0)?) {
            h.event(24, 0)?;
            return Ok(false);
        }
        h.event(25, 0)?; // Native length stops at the first zero.
        Ok(true)
    }

    fn reject_mail(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(30, 0)?;
        Ok(false)
    }

    pub fn load_mail(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(0, 0)?;
        if !yes(h, 1, 0)? {
            return Ok(false); // No dummy node: no rejection cleanup either.
        }
        if !yes(h, 2, 0)? || !yes(h, 3, 0)? {
            return reject_mail(h);
        }
        let count = h.event(4, 0)?;
        if h.event(5, 0)? >= 127 && count > 4000 {
            return reject_mail(h);
        }
        for _ in 0..count {
            if !subject(h)? || !record(h)? || !yes(h, 17, 0)? || !order_body(h)? {
                return reject_mail(h);
            }
            h.event(26, 0)?; // Link before updating pages.
            h.event(27, 0)?;
        }
        h.event(if count == 0 { 28 } else { 29 }, 0)?;
        Ok(true)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Trace {
            ops: Vec<u8>,
            fault: u8,
            version: u32,
            action: u32,
        }

        impl Host for Trace {
            fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
                self.ops.push(op);
                if op == self.fault {
                    return Ok(0);
                }
                Ok(match op {
                    5 => self.version,
                    6 => {
                        self.action = if arg & 1 == 0 { 0 } else { arg / 2 + 1 };
                        self.action
                    }
                    7 => !self.action,
                    8..=10 => self.action,
                    _ => 1,
                })
            }
        }

        #[test]
        fn restore_exit_order() {
            for (fault, tail) in [
                (1, &[0, 1][..]),
                (2, &[1, 2]),
                (5, &[5, 6, 7, 8, 10]),
                (12, &[12, 6, 7, 8, 10]),
                (13, &[13, 6, 7, 8, 10, 14, 15]),
                (14, &[16, 14, 6, 7, 8, 10]),
            ] {
                let mut h = Trace {
                    ops: vec![],
                    fault,
                    version: 1,
                    action: 0,
                };
                assert!(!restore_file(&mut h).unwrap());
                assert!(h.ops.ends_with(tail));
                h.fault = 255;
                assert!(restore_file(&mut h).unwrap());
                assert!(h.ops.ends_with(&[16, 14, 6, 7, 8, 10]));
            }
        }

        #[test]
        fn legacy_record_and_short_wire() {
            for (version, fields) in [(117, 14), (118, 16), (187, 16)] {
                let mut h = Trace {
                    ops: vec![],
                    fault: 11,
                    version,
                    action: 0,
                };
                assert!(record(&mut h).unwrap());
                assert_eq!(h.ops.iter().filter(|&&op| op == 14).count(), fields);
                assert_eq!(h.ops.contains(&15), version < 118);
                assert_eq!(h.ops.contains(&11), version >= 118);
            }
        }
    }
}

pub mod prefix {
    use super::{yes, Host, IoAbort};
    use crate::save::laptop_span::Attachment;

    pub fn tactical(h: &mut impl Host) -> Result<bool, IoAbort> {
        // Field 96 starts the version-dependent tail; 99 is a padding byte.
        let mut size = 0;
        for field in 0..96 {
            size = h.event(field, size)?;
        }
        if h.event(100, 0)? >= 110 {
            size = h.event(96, size)?;
            if h.event(100, 0)? >= 130 {
                size = h.event(97, size)?;
                size = h.event(98, size)?;
            }
            while size % 4 != 0 {
                let next = h.event(99, size)?;
                if next != size.wrapping_add(1) {
                    return Err(IoAbort);
                }
                size = next;
            }
        } else {
            // Three absent fields and logical alignment consume no input.
            size = size.wrapping_add(3).wrapping_add(3) & !3;
        }
        if yes(h, 101, 0)? || size != h.event(102, 0)? {
            h.event(103, 0)?;
            return Ok(false);
        }
        match h.event(104, 0)? {
            0 => h.event(105, 0)?,
            team => {
                if team <= 5 {
                    h.event(106, team - 1)?;
                }
                return Ok(false);
            }
        };
        // The caller observes a sector read failure through the buffer flag.
        for sector in 107..=109 {
            h.event(sector, 0)?;
        }
        Ok(true)
    }

    const CLOCK: [u32; 19] = [4, 1, 1, 1, 1, 4, 4, 1, 4, 4, 1, 4, 1, 1, 1, 1, 4, 4, 20];

    fn clock(h: &mut impl Host, write: bool) -> Result<bool, IoAbort> {
        let events = yes(h, 19, 0)?;
        if events {
            h.event(20, 0)?;
        }
        let mut offset = 0;
        for (field, size) in (0..).zip(CLOCK) {
            let transferred = h.event(field, offset)?;
            if write && transferred != size {
                return Ok(false);
            }
            offset += size;
        }
        if !write {
            if events {
                // Publish even a partially filled snapshot before checking failure.
                h.event(21, 0)?;
            }
            if yes(h, 22, 0)? {
                return Ok(false);
            }
            h.event(23, 0)?;
            h.event(24, 0)?;
            if !yes(h, 25, 0)? && !yes(h, 26, 0)? {
                h.event(27, 0)?;
            }
        }
        Ok(true)
    }

    pub fn clock_read(h: &mut impl Host) -> Result<bool, IoAbort> {
        clock(h, false)
    }

    pub fn clock_write(h: &mut impl Host) -> Result<bool, IoAbort> {
        clock(h, true)
    }

    fn attachment(h: &mut impl Host, part: u32) -> Result<Option<u32>, IoAbort> {
        let used = h.event(0, part)? as u8;
        if used == 0 {
            return Ok(None);
        }
        let count = h.event(1, part)? as u8;
        let width = h.event(2, part)? as usize;
        let bytes = Attachment { width, used, count }.bytes().ok_or(IoAbort)?;
        Ok(Some(bytes as u32))
    }

    pub fn laptop_write(h: &mut impl Host) -> Result<bool, IoAbort> {
        let header = h.event(3, 0)?;
        if h.event(4, header)? != header {
            return Ok(false);
        }
        for part in 0..2 {
            if let Some(size) = attachment(h, part)? {
                if h.event(5 + part as u8, size)? != size {
                    return Ok(false);
                }
            }
        }
        Ok(true)
    }

    pub fn laptop_read(h: &mut impl Host) -> Result<bool, IoAbort> {
        // Only pre-existing counts govern release. No saved address crosses the ABI.
        if yes(h, 1, 0)? {
            if yes(h, 3, 0)? {
                h.event(4, 0)?;
            }
            h.event(5, 0)?;
        }
        if yes(h, 1, 1)? {
            if !yes(h, 3, 1)? {
                h.event(6, 0)?;
            }
            h.event(4, 1)?;
            h.event(5, 1)?;
        }
        h.event(7, 0)?;
        for part in 0..2 {
            if let Some(size) = attachment(h, part)? {
                h.event(8 + part as u8, size)?;
                h.event(10 + part as u8, size)?;
            } else {
                h.event(12, part)?;
                h.event(5, part)?;
            }
        }
        Ok(!yes(h, 13, 0)?)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Trace(Vec<(u8, u32)>, fn(u8, u32) -> u32);
        impl Host for Trace {
            fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
                self.0.push((op, arg));
                Ok(self.1(op, arg))
            }
        }

        #[test]
        fn old_status_skips_three_fields_and_rounds_without_input() {
            let mut h = Trace(vec![], |op, _| match op {
                95 => 100,
                100 => 109,
                102 => 104,
                109 => 1,
                _ => 0,
            });
            assert!(tactical(&mut h).unwrap());
            assert_eq!(
                &h.0[96..],
                &[
                    (100, 0),
                    (101, 0),
                    (102, 0),
                    (104, 0),
                    (105, 0),
                    (107, 0),
                    (108, 0),
                    (109, 0)
                ]
            );
        }

        #[test]
        fn partial_clock_publishes_before_rejecting_without_refresh() {
            let mut h = Trace(vec![], |op, _| u32::from(matches!(op, 19 | 22)));
            assert!(!clock_read(&mut h).unwrap());
            assert_eq!(&h.0[20..], &[(18, 42), (21, 0), (22, 0)]);
            h.0.clear();
            assert!(!clock_write(&mut h).unwrap());
            assert_eq!(h.0, [(19, 0), (20, 0), (0, 0)]);
        }

        #[test]
        fn attachment_flags_and_counts_have_distinct_roles() {
            let mut h = Trace(vec![], |op, arg| match op {
                0 => arg * 255,
                1 => 2,
                2 => 7,
                3 => 33,
                _ => arg,
            });
            assert!(laptop_write(&mut h).unwrap());
            assert_eq!(
                h.0,
                [(3, 0), (4, 33), (0, 0), (0, 1), (1, 1), (2, 1), (6, 14)]
            );
            h.0.clear();
            assert!(laptop_read(&mut h).unwrap());
            assert_eq!(
                &h.0[..9],
                &[
                    (1, 0),
                    (3, 0),
                    (4, 0),
                    (5, 0),
                    (1, 1),
                    (3, 1),
                    (4, 1),
                    (5, 1),
                    (7, 0)
                ]
            );
            assert_eq!(
                &h.0[9..],
                &[
                    (0, 0),
                    (12, 0),
                    (5, 0),
                    (0, 1),
                    (1, 1),
                    (2, 1),
                    (9, 14),
                    (11, 14),
                    (13, 0)
                ]
            );
        }
    }
}

pub mod soldiers {
    use super::{profiles::checked, yes, Host, IoAbort};

    const SLOTS: u32 = 1284;

    fn saved_soldier_slot(h: &mut impl Host, active: u8) -> Result<Option<u32>, IoAbort> {
        let first = h.event(4, active.into())?;
        checked(h, first, |plan| match active {
            0 => plan == 0,
            _ => matches!(plan, 1 | 9 | 13 | 15),
        })
    }

    fn saved_key_count(h: &mut impl Host, present: u8) -> Result<Option<u32>, IoAbort> {
        let first = h.event(5, present.into())?;
        checked(h, first, |count| match present {
            0 => count == 0,
            _ => matches!(count, 64 | 255),
        })
    }

    fn repair_slot(h: &mut impl Host, plan: u32) -> Result<(), IoAbort> {
        if plan & 2 != 0 && yes(h, 20, 0)? {
            let salary = h.event(21, 0)?;
            let days = if yes(h, 22, 0)? {
                h.event(23, 0)?
            } else {
                h.event(24, 0)?
            };
            h.event(25, salary.wrapping_mul(days))?;
        }
        if plan & 4 != 0 && yes(h, 26, 0)? && yes(h, 27, 0)? && yes(h, 28, 0)? && !yes(h, 29, 0)? {
            h.event(30, 0)?;
        }
        if plan & 8 != 0 {
            h.event(31, 0)?;
        }
        Ok(())
    }

    fn repair_robot(h: &mut impl Host) -> Result<(), IoAbort> {
        if h.event(3, 0)? <= 87 && yes(h, 32, 0)? {
            h.event(33, 50)?;
            if yes(h, 34, 0)? {
                h.event(35, 50)?;
            }
        }
        Ok(())
    }

    fn load_slot(h: &mut impl Host, slot: u32) -> Result<bool, IoAbort> {
        h.event(1, slot * 100 / (SLOTS - 1))?;
        let Ok(active) = u8::try_from(h.event(2, slot)?) else {
            return Ok(false);
        };
        let version = h.event(3, 0)?;
        let Some(plan) = saved_soldier_slot(h, active)? else {
            return Ok(false);
        };
        if plan == 0 {
            return Ok(true);
        }
        if !yes(h, 11, 0)? {
            return Ok(false);
        }
        h.event(12, 0)?;
        if (version == 187 && !yes(h, 13, 0)?) || !yes(h, 14, 0)? || !yes(h, 15, 0)? {
            return Ok(false);
        }
        let Ok(present) = u8::try_from(h.event(6, 0)?) else {
            return Ok(false);
        };
        // Creation and path loading can change the version independently of the body.
        let current = h.event(3, 0)?;
        let Some(keys) = saved_key_count(h, present)? else {
            return Ok(false);
        };
        if keys != 0 && !yes(h, 16, 0)? {
            return Ok(false);
        }
        let repairs = if version == current {
            plan
        } else if let Some(new_plan) = saved_soldier_slot(h, 1)? {
            new_plan
        } else {
            return Ok(false);
        };
        if keys == 0 {
            h.event(17, 0)?;
        } else if !yes(h, 18, keys)? {
            return Ok(false);
        }
        repair_slot(h, repairs)?;
        h.event(19, 0)?;
        Ok(true)
    }

    pub fn table(h: &mut impl Host) -> Result<bool, IoAbort> {
        for slot in 0..SLOTS {
            h.event(0, slot)?;
        }
        for slot in 0..SLOTS {
            if !load_slot(h, slot)? {
                return Ok(false);
            }
        }
        repair_robot(h)?;
        Ok(true)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Script(std::vec::IntoIter<(u8, u32, u32)>);
        impl Host for Script {
            fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
                let (action, value, result) = self.0.next().ok_or(IoAbort)?;
                assert_eq!((action, value), (op, arg));
                Ok(result)
            }
        }

        #[test]
        fn merc_cost_pow_and_attacker() {
            let mut h = Script(
                vec![
                    (20, 0, 1),
                    (21, 0, 11),
                    (22, 0, 1),
                    (23, 0, 7),
                    (25, 77, 1),
                    (26, 0, 1),
                    (27, 0, 1),
                    (28, 0, 1),
                    (29, 0, 1),
                    (31, 0, 1),
                    (20, 0, 0),
                    (26, 0, 0),
                    (31, 0, 1),
                ]
                .into_iter(),
            );
            repair_slot(&mut h, 15).unwrap();
            repair_slot(&mut h, 15).unwrap();
            assert_eq!(h.0.len(), 0);
        }

        #[test]
        fn robot_profile_precedes_lookup_and_optional_soldier() {
            let mut h = Script(
                vec![
                    (3, 0, 88),
                    (3, 0, 87),
                    (32, 0, 0),
                    (3, 0, 87),
                    (32, 0, 1),
                    (33, 50, 1),
                    (34, 0, 0),
                    (3, 0, 87),
                    (32, 0, 1),
                    (33, 50, 1),
                    (34, 0, 1),
                    (35, 50, 1),
                ]
                .into_iter(),
            );
            for _ in 0..4 {
                repair_robot(&mut h).unwrap();
            }
            assert_eq!(h.0.len(), 0);
        }
    }
}

pub mod profiles {
    use super::{yes, Host, IoAbort};

    pub fn opinions(h: &mut impl Host) -> Result<bool, IoAbort> {
        let columns = h.event(0, 0)?;
        match columns {
            0 => return Ok(true),
            3 | 5 | 6 => (),
            _ => return Err(IoAbort),
        }
        let buffered = yes(h, 1, 0)?;
        if yes(h, 2, columns)? {
            if columns < 6 {
                for slot in 0..255 {
                    h.event(3, slot)?;
                }
            }
        } else if !buffered {
            return Ok(false);
        }
        // A failed buffer read sets the sticky flag but leaves the cursor
        // available for a shorter suffix. A file failure ends this reader.
        Ok(columns == 3 || yes(h, 4, 0)? || buffered)
    }

    pub fn inventory(h: &mut impl Host) -> Result<bool, IoAbort> {
        let count = if yes(h, 0, 0)? {
            let remaining = h.event(1, 0)?;
            let decoded = h.event(2, remaining)?;
            let raw = h.event(3, 0)?;
            if decoded == raw && decoded <= remaining / 12 {
                decoded
            } else {
                // A short triplet may reuse existing slots only, and only
                // after at least one complete triplet fits.
                if raw > i32::MAX as u32
                    || (raw > remaining / 12 && (remaining < 12 || yes(h, 4, raw)?))
                {
                    h.event(5, 0)?;
                    return Ok(false);
                }
                raw
            }
        } else {
            0
        };
        for reserve in 6..=8 {
            if !yes(h, reserve, count)? {
                h.event(5, 0)?;
                return Ok(false);
            }
        }
        for resize in 9..=11 {
            h.event(resize, count)?;
        }
        for slot in 0..count {
            // The host keeps the previous word of each failed column.
            for column in 0..3 {
                h.event(12, column)?;
            }
            h.event(13, slot)?;
        }
        Ok(true)
    }

    // Keep the native CheckedLoadDecision as a final witness. Only Rust
    // schedules a retry, using the inputs captured before the checked call.
    pub(super) fn checked(
        h: &mut impl Host,
        first: u32,
        valid: impl Fn(u32) -> bool,
    ) -> Result<Option<u32>, IoAbort> {
        let votes = [first, !h.event(7, 0)?, h.event(8, 0)?];
        let value = if votes == [first; 3] && valid(first) {
            first
        } else {
            let retry = h.event(9, 0)?;
            if !valid(retry) || votes.iter().filter(|&&v| v == retry).count() < 2 {
                return Ok(None);
            }
            retry
        };
        Ok((h.event(10, 0)? == value).then_some(value))
    }

    fn saved_count(h: &mut impl Host) -> Result<Option<u32>, IoAbort> {
        let first = h.event(0, 0)?;
        checked(h, first, |n| matches!(n, 170 | 255))
    }

    fn loaded_action(h: &mut impl Host, slot: u32) -> Result<bool, IoAbort> {
        let life = h.event(11, slot)? as i32;
        let first = h.event(3, slot)?;
        let Some(action) = checked(h, first, |v| {
            (v & 1 != 0) == (life <= 0) && matches!(v & !1, 0 | 4 | 6)
        })?
        else {
            return Ok(false);
        };
        if action & 1 != 0 {
            h.event(4, slot)?;
        }
        if action & 2 != 0 {
            h.event(5, slot)?;
        }
        if action & 4 != 0 {
            h.event(6, slot)?;
        }
        Ok(true)
    }

    pub fn table(h: &mut impl Host) -> Result<bool, IoAbort> {
        let Some(count) = saved_count(h)? else {
            return Ok(false);
        };
        for slot in 0..count {
            h.event(1, slot)?;
            if !yes(h, 2, slot)? || !loaded_action(h, slot)? {
                return Ok(false);
            }
        }
        Ok(true)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Steps(Vec<(u8, u32, u32)>);
        impl Host for Steps {
            fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
                let (action, value, reply) = self.0.remove(0);
                assert_eq!((action, value), (op, arg));
                Ok(reply)
            }
        }

        #[test]
        fn profile_reserve_failure_precedes_every_resize() {
            for failed in 6..=8 {
                let mut h = Steps(vec![(0, 0, 1), (1, 0, 12), (2, 12, 1), (3, 0, 1)]);
                for op in 6..=failed {
                    h.0.push((op, 1, u32::from(op != failed)));
                }
                h.0.push((5, 0, 1));
                assert!(!inventory(&mut h).unwrap());
                assert!(h.0.is_empty());
            }
        }

        #[test]
        fn profile_retries_need_two_votes_and_confirmation() {
            for (copy, retry, confirmed) in [(255, 170, false), (170, 170, true), (170, 255, false)]
            {
                let mut h = Steps(vec![(0, 0, 170), (7, 0, !255), (8, 0, copy), (9, 0, retry)]);
                if confirmed {
                    h.0.push((10, 0, 170));
                }
                assert_eq!(saved_count(&mut h).unwrap(), confirmed.then_some(170));
                assert!(h.0.is_empty());
            }
        }
    }
}

/// Physics (0), leave item (1), cursor (2). The native prefix is visible
/// even if the nested object subsequently fails. Legacy reads use a local.
pub fn object_shell(h: &mut impl Host) -> Result<bool, IoAbort> {
    let kind = h.event(0, 0)?;
    if kind > 2 {
        return Err(IoAbort);
    }
    if h.event(1, 0)? >= 102 {
        if kind != 1 && !yes(h, 2, 0)? {
            return Ok(false);
        }
        return yes(h, 3, 0);
    }
    if !yes(h, 4, 0)? || (kind == 1 && !yes(h, 5, 0)?) {
        return Ok(false);
    }
    yes(h, 6, 0)
}

#[test]
fn shell_stops_at_first_failure() {
    struct Probe(u32, u32, Vec<u8>, usize);
    impl Host for Probe {
        fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
            assert_eq!(arg, 0);
            self.2.push(op);
            Ok(match op {
                0 => self.0,
                1 => self.1,
                _ => u32::from(self.2.len() != self.3),
            })
        }
    }
    for kind in 0..3 {
        for version in [0, 101, 102, 187, u32::MAX] {
            let ops: &[u8] = match (version, kind) {
                (0..=101, 1) => &[0, 1, 4, 5, 6],
                (0..=101, _) => &[0, 1, 4, 6],
                (_, 1) => &[0, 1, 3],
                _ => &[0, 1, 2, 3],
            };
            for stop in 3..=ops.len() {
                let mut probe = Probe(kind, version, vec![], stop);
                assert!(!object_shell(&mut probe).unwrap());
                assert_eq!(probe.2, ops[..stop]);
                probe.2.clear();
                probe.3 = 0;
                assert!(object_shell(&mut probe).unwrap());
                assert_eq!(probe.2, ops);
            }
        }
    }
}

/// Confirm the existing layout/condition decisions before any publication.
/// The host retains all engine objects, including both generations of lists.
pub mod dealers {
    use super::{yes, Host, IoAbort};
    use crate::save::DealerItemId;

    pub fn keys(h: &mut impl Host) -> Result<bool, IoAbort> {
        for _ in 0..2 {
            h.event(0, 0)?;
            if h.event(1, 0)? == 1 {
                let limit = h.event(2, 0)?;
                let fixed = h.event(3, 0)?;
                if limit <= 255 && fixed <= limit {
                    return yes(h, 4, fixed * 8);
                }
                break;
            }
        }
        h.event(5, 0)?; // KeyTable's caller only observes the sticky flag
        Ok(false)
    }

    pub fn dealer_count(h: &mut impl Host) -> Result<bool, IoAbort> {
        for _ in 0..2 {
            let count = h.event(0, 0)?;
            if h.event(1, count)? == 1 {
                h.event(2, count)?;
                return Ok(true);
            }
        }
        Ok(false)
    }

    pub fn dealer_restore(h: &mut impl Host) -> Result<bool, IoAbort> {
        let id = h.event(0, 0)? as u16;
        let number = h.event(1, 0)? as u8;
        let limit = h.event(2, 0)?;
        if DealerItemId::from_saved(id, number, limit).is_some() && yes(h, 3, 0)? {
            h.event(4, 0)?; // read first stack only for valid ammunition
        }
        for _ in 0..2 {
            let condition = h.event(5, 0)?;
            if h.event(6, condition)? == 1 {
                if condition == i32::MIN as u32 {
                    return Ok(false);
                }
                h.event(7, condition)?;
                return Ok(true);
            }
        }
        Ok(false)
    }

    pub fn dealer_special(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(0, 0)? < 102 {
            h.event(1, 0)?; // historical assertion
            return Ok(true);
        }
        Ok(yes(h, 2, 17)? && yes(h, 3, 0)?)
    }

    fn current(h: &mut impl Host, count: u32) -> Result<bool, IoAbort> {
        h.event(3, 0)?; // rollback scope starts before reading the count
        if !yes(h, 4, 4)? {
            return Ok(false);
        }
        let lists = h.event(5, 0)?;
        if lists > 80 {
            return Ok(false);
        }
        h.event(6, 80)?;
        if !yes(h, if count == 80 { 7 } else { 8 }, count * 48020)? {
            return Ok(false);
        }
        for dealer in 0..lists {
            if !yes(h, 9, dealer)? {
                return Ok(false);
            }
            let size = h.event(10, 0)?;
            if size > i32::MAX as u32 || !yes(h, 11, size)? {
                return Ok(false);
            }
            h.event(12, size)?;
            for _ in 0..size {
                if !yes(h, 13, 0)? || !yes(h, 14, 0)? {
                    return Ok(false);
                }
                h.event(15, 0)?;
            }
        }
        if yes(h, 16, 0)? {
            return Ok(false);
        }
        h.event(17, 0)?; // status
        h.event(18, 0)?; // lists
        h.event(19, 0)?; // cursor and LBE commit
        Ok(true)
    }

    fn legacy(h: &mut impl Host, count: u32) -> Result<bool, IoAbort> {
        h.event(20, 0)?; // shutdown is visible even on allocation failure
        if !yes(h, 21, 80 * 16001)? {
            return Ok(false);
        }
        h.event(22, count)?;
        if !yes(h, 23, count * 20)? || !yes(h, 24, count * 16001 * 24)? {
            return Ok(false);
        }
        for dealer in count..19 {
            h.event(25, dealer)?;
        }
        h.event(26, 0)?;
        for dealer in 0..count {
            h.event(27, dealer)?;
            let mut item = 1;
            while item < h.event(28, 0)? {
                h.event(29, item)?;
                if yes(h, 30, 0)? {
                    h.event(31, 0)?;
                }
                if yes(h, 32, 0)? {
                    h.event(33, 0)?;
                }
                for _ in 0..h.event(34, 0)? {
                    if !yes(h, 35, 0)? {
                        return Ok(false);
                    }
                    h.event(36, 0)?;
                }
                item += 1;
            }
        }
        h.event(22, 80)?;
        Ok(true)
    }

    pub fn dealer_inventory(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        let loaded = match h.event(1, 0)? {
            n @ 17..=19 => legacy(h, n)?,
            n @ (40 | 80) => current(h, n)?,
            _ => return Ok(false),
        };
        if loaded {
            h.event(37, 0)?; // destroy temporaries before the Lua refresh
            if yes(h, 2, 0)? {
                h.event(38, 0)?;
            }
        }
        Ok(loaded)
    }
}

/// Map readers operate synchronously on native storage. A failed transfer
/// and the sticky buffer flag are distinct observations in the original.
pub mod mapstate {
    use super::{yes, Host, IoAbort};

    pub fn strategic_info(h: &mut impl Host) -> Result<bool, IoAbort> {
        let version = h.event(0, 0)?;
        let cells = h.event(1, 0)?;
        let width = if version < 152 { 41 } else { h.event(2, 0)? };
        for i in 0..cells {
            if !yes(h, 3, width)? {
                return Ok(false);
            }
            if version < 152 {
                h.event(4, i)?;
            }
        }
        if version < 172 {
            for site in 0..h.event(5, 0)? {
                h.event(6, site)?;
            }
        }
        let width = if version < 165 { 116 } else { h.event(7, 0)? };
        for i in 0..256 {
            if !yes(h, 8, width)? {
                return Ok(false);
            }
            for (limit, action) in [(158, 9), (170, 10), (179, 11)] {
                if version < limit {
                    h.event(action, i)?;
                }
            }
        }
        h.event(12, cells)?;
        yes(h, 13, 0)
    }

    pub fn underground(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        let count = h.event(1, 0)?;
        if !yes(h, 2, count)? {
            return Ok(false);
        }
        for i in 0..count {
            if !yes(h, 3, 0)? {
                h.event(4, 0)?;
                return Ok(false);
            }
            if !yes(h, 5, 0)? {
                h.event(6, 0)?;
                h.event(4, 0)?;
                return Ok(false);
            }
            h.event(if i == 0 { 7 } else { 8 }, 0)?;
        }
        h.event(9, 0)?;
        if count == 0 {
            h.event(10, 0)?;
        }
        Ok(true)
    }

    pub fn mine_list(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(0, 0)?; // clear even if the count is truncated
        if !yes(h, 1, 0)? || !yes(h, 2, 0)? {
            return Ok(false);
        }
        let width = h.event(3, 0)?;
        if width != h.event(4, 0)? {
            return Ok(false);
        }
        // SavedMineRecords already confirmed the signed count and next table.
        for _ in 0..h.event(5, 0)? {
            if !yes(h, 6, width)? {
                return Ok(false);
            }
            h.event(7, 0)?;
        }
        h.event(8, 0)?;
        Ok(true)
    }

    pub fn mines(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(0, 0)?;
        let mut table = 1;
        while table != 0 {
            if !yes(h, 1, table)? {
                h.event(2, 0)?;
                return Ok(false);
            }
            if table == 1 || table == 3 {
                h.event(3, table)?;
            }
            table = h.event(4, 0)?;
        }
        if yes(h, 5, 0)? {
            h.event(2, 0)?;
            return Ok(false);
        }
        h.event(6, 0)?;
        Ok(true)
    }

    pub fn map_messages(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(0, 0)?; // clear queues
        h.event(1, 0)?; // reset indices
        for index in 0..3 {
            h.event(2, index)?;
        }
        if yes(h, 3, 0)? {
            return Ok(false);
        }
        for slot in 0..256 {
            if !yes(h, 4, 0)? {
                break;
            }
            match h.event(5, 0)? {
                0 => {
                    h.event(6, 0)?;
                    break;
                }
                2 => {
                    let complete = if !yes(h, 7, 0)? {
                        false
                    } else if !yes(h, 8, 0)? || !yes(h, 9, slot)? || !yes(h, 10, slot)? {
                        h.event(6, 0)?;
                        false
                    } else {
                        yes(h, 11, slot)?
                    };
                    h.event(14, 0)?; // destroy slot temporaries before queue cleanup
                    if !complete {
                        break;
                    }
                }
                _ => {
                    h.event(12, slot)?;
                }
            }
        }
        if yes(h, 3, 0)? {
            h.event(0, 0)?;
            return Ok(false);
        }
        h.event(13, 0)?;
        Ok(true)
    }

    #[cfg(test)]
    mod tests {
        use super::*;
        struct Trace(Vec<(u8, u32, u32)>);
        impl Host for Trace {
            fn event(&mut self, op: u8, value: u32) -> Result<u32, IoAbort> {
                let (expected, arg, reply) = self.0.remove(0);
                assert_eq!((op, value), (expected, arg));
                Ok(reply)
            }
        }

        #[test]
        fn failures_stop_at_original_publication_boundaries() {
            type Reader = fn(&mut Trace) -> Result<bool, IoAbort>;
            for (reader, steps) in [
                (
                    strategic_info as Reader,
                    vec![(0, 0, 151), (1, 0, 2), (3, 41, 1), (4, 0, 0), (3, 41, 0)],
                ),
                (
                    underground,
                    vec![
                        (0, 0, 1),
                        (1, 0, 2),
                        (2, 2, 1),
                        (3, 0, 1),
                        (5, 0, 1),
                        (7, 0, 0),
                        (3, 0, 1),
                        (5, 0, 0),
                        (6, 0, 0),
                        (4, 0, 0),
                    ],
                ),
                (
                    mine_list,
                    vec![(0, 0, 0), (1, 0, 1), (2, 0, 1), (3, 0, 8), (4, 0, 4)],
                ),
                (
                    mines,
                    vec![
                        (0, 0, 0),
                        (1, 1, 1),
                        (3, 1, 0),
                        (4, 0, 2),
                        (1, 2, 0),
                        (2, 0, 0),
                    ],
                ),
                (
                    map_messages,
                    vec![
                        (0, 0, 0),
                        (1, 0, 0),
                        (2, 0, 0),
                        (2, 1, 0),
                        (2, 2, 0),
                        (3, 0, 1),
                    ],
                ),
                (
                    map_messages,
                    vec![
                        (0, 0, 0),
                        (1, 0, 0),
                        (2, 0, 1),
                        (2, 1, 1),
                        (2, 2, 1),
                        (3, 0, 0),
                        (4, 0, 1),
                        (5, 0, 2),
                        (7, 0, 1),
                        (8, 0, 0),
                        (6, 0, 0),
                        (14, 0, 0),
                        (3, 0, 1),
                        (0, 0, 0),
                    ],
                ),
            ] {
                let mut trace = Trace(steps);
                assert!(!reader(&mut trace).unwrap());
                assert!(trace.0.is_empty());
            }
        }
    }
}

/// Synchronous late readers. Counts and field offsets are values; the host
/// owns the cursor, staged allocations and all live engine objects.
pub mod missions {
    use super::{yes, Host, IoAbort};
    const VERSION: u8 = 0;
    const FAILED: u8 = 1;
    const REJECT: u8 = 2;
    const FITS: u8 = 3;
    const COUNT: u8 = 4;
    const COMMIT: u8 = 5;
    const PREPARE: u8 = 6;
    const READ: u8 = 7;
    const APPEND: u8 = 8;
    const FIELD: u8 = 10;

    fn reject(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(REJECT, 0)?;
        Ok(false)
    }

    pub fn strategic_events(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, PREPARE, 0)? || !yes(h, FITS, 0)? {
            return Ok(false);
        }
        for _ in 0..h.event(COUNT, 0)? {
            if !yes(h, READ, 0)? {
                return Ok(false);
            }
            if !yes(h, APPEND, 0)? {
                return reject(h);
            }
        }
        h.event(COMMIT, 0)?;
        h.event(9, 0)?; // InitMiniEvents runs with the new queue installed.
        Ok(true)
    }

    pub fn militia_record(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(VERSION, 0)? < 166 {
            return Ok(true);
        }
        let mut bytes = 0;
        for field in FIELD..FIELD + 16 {
            bytes = h.event(field, bytes)?;
        }
        if h.event(VERSION, 0)? >= 177 {
            bytes = h.event(26, bytes)?;
        } else {
            bytes = h.event(27, bytes)?; // convert the first word, skip the second
            bytes = h.event(28, bytes)?;
        }
        if yes(h, FAILED, 0)? || bytes != 36 {
            return reject(h);
        }
        if h.event(VERSION, 0)? == 187 {
            let health = f32::from_bits(h.event(29, 0)?);
            if h.event(30, 0)? >= 3
                || h.event(31, 0)? >= 3
                || h.event(32, 0)? >= 29
                || h.event(33, 0)? >= 4
                || h.event(34, 0)? >= 5
                || !(health > -1.0 && health < 65536.0)
            {
                return reject(h);
            }
        }
        h.event(PREPARE, bytes)?;
        if yes(h, FAILED, 0)? || !yes(h, FITS, 0)? {
            return Ok(false);
        }
        for _ in 0..h.event(COUNT, 0)? {
            if !yes(h, READ, 0)? {
                return Ok(false);
            }
            h.event(APPEND, 0)?;
        }
        Ok(true)
    }

    pub fn individual_militia(h: &mut impl Host) -> Result<bool, IoAbort> {
        let count = h.event(COUNT, 0)?;
        if yes(h, FAILED, 0)? || (count != 0 && h.event(VERSION, 0)? < 166) || !yes(h, FITS, 0)? {
            return reject(h);
        }
        h.event(PREPARE, count)?;
        for id in 1..=count {
            h.event(APPEND, 0)?;
            if !yes(h, READ, 0)?
                || yes(h, FAILED, 0)?
                || (h.event(VERSION, 0)? == 187 && h.event(9, 0)? != id)
            {
                return reject(h);
            }
            if h.event(VERSION, 0)? < 175 {
                h.event(10, 0)?;
            }
        }
        h.event(COMMIT, 0)?;
        Ok(true)
    }

    pub fn refresh_missions(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(10, 0)? == h.event(10, 1)? {
            h.event(11, 0)?;
        }
        h.event(PREPARE, 0)?;
        loop {
            // Both native decoders run. Bit 16 selects the low byte.
            let pair = h.event(READ, 0)?;
            if pair == u32::MAX {
                return Ok(true);
            }
            let id = if pair & 65536 != 0 { pair } else { pair >> 8 } & 255;
            if h.event(VERSION, 0)? == 187 && id >= 12 {
                return Ok(false);
            }
            // emplace keeps the first value even when formats alternate.
            h.event(APPEND, id)?;
        }
    }

    pub fn rebel(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(VERSION, 0)? < 183 {
            h.event(10, 0)?;
            h.event(11, 0)?;
            h.event(12, 0)?; // legacy ignores refresh rejection
            return Ok(true);
        }
        if !yes(h, READ, 0)? {
            return Ok(false);
        }
        if h.event(VERSION, 0)? == 187 && !yes(h, FITS, 0)? {
            return reject(h);
        }
        h.event(PREPARE, 0)?;
        if !yes(h, 12, 0)? {
            return reject(h);
        }
        h.event(COMMIT, 0)?;
        Ok(true)
    }
}

/// Synchronous commands shared by the five history adapters. Native owners
/// retain all fields, including partially read live incident data.
pub mod history {
    use super::{yes, Host, IoAbort};
    const VERSION: u8 = 0;
    const FAILED: u8 = 1;
    const REJECT: u8 = 2;
    const FITS: u8 = 3;
    const COUNT: u8 = 4;
    const COMMIT: u8 = 5;
    const PREPARE: u8 = 6;
    const ROW: u8 = 7;
    const PUSH: u8 = 8;
    const FIELD: u8 = 10;
    fn reject(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(REJECT, 0)?;
        Ok(false)
    }
    fn fields(h: &mut impl Host, n: u8) -> Result<u32, IoAbort> {
        let mut bytes = 0;
        for field in 0..n {
            bytes = h.event(FIELD + field, bytes)?;
        }
        Ok(bytes)
    }
    pub fn incident_stats(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(VERSION, 0)? < 150 {
            return Ok(true);
        }
        if yes(h, FAILED, 0)? || !yes(h, FITS, 0)? {
            return reject(h);
        }
        let bytes = fields(h, 16)?;
        if yes(h, FAILED, 0)? || bytes != 212 {
            return reject(h);
        }
        Ok(true)
    }
    pub fn campaign_stats(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(VERSION, 0)? < 150 {
            return Ok(true);
        }
        h.event(PREPARE, 0)?;
        let bytes = fields(h, 9)?;
        if yes(h, FAILED, 0)? || bytes != 260 || !yes(h, FITS, 0)? {
            return reject(h);
        }
        let count = h.event(COUNT, 0)?;
        for i in 0..count {
            match h.event(ROW, 0)? {
                0 => return Ok(false), // inner FALSE need not set the flag
                1 => (),
                _ => return reject(h),
            }
            // Live signed option, promoted to unsigned in the subtraction.
            let limit = h.event(9, 0)? as i32;
            if (limit < 0 || i >= count.wrapping_sub(limit as u32)) && !yes(h, PUSH, 0)? {
                return reject(h);
            }
        }
        h.event(COMMIT, 0)?;
        Ok(true)
    }
    pub fn dynamic_dialogue(h: &mut impl Host) -> Result<bool, IoAbort> {
        archive(h, true)
    }
    pub fn pmc(h: &mut impl Host) -> Result<bool, IoAbort> {
        archive(h, false)
    }
    fn archive(h: &mut impl Host, dialogue: bool) -> Result<bool, IoAbort> {
        const WARN: u8 = 16;
        const MARKER: u8 = 15;
        if h.event(VERSION, 0)? < if dialogue { 157 } else { 160 } {
            h.event(17, 0)?;
            return Ok(true);
        }
        let mut bytes = 0;
        for field in FIELD..=13 {
            if field == 11 && !dialogue {
                continue;
            }
            bytes = h.event(field, bytes)?;
            if yes(h, FAILED, 0)? {
                return warn(h, WARN);
            }
        }
        if h.event(14, 0)? != h.event(MARKER, 0)? || !yes(h, FITS, 0)? {
            return warn(h, WARN);
        }
        let count = h.event(COUNT, 0)?;
        if !yes(h, PREPARE, count)? {
            return reject(h);
        }
        for _ in 0..count {
            if !yes(h, ROW, 0)? {
                return reject(h);
            }
            bytes = h.event(28, 0)?;
            if yes(h, FAILED, 0)? || (dialogue && !valid_speech(h)?) {
                return warn(h, 18); // warning inside bad_alloc handler scope
            }
            if !yes(h, PUSH, 0)? {
                return reject(h);
            }
        }
        h.event(19, bytes)?;
        if yes(h, FAILED, 0)? || h.event(14, 0)? != h.event(MARKER, 0)? {
            return warn(h, WARN);
        }
        h.event(COMMIT, 0)?;
        Ok(true)
    }
    fn warn(h: &mut impl Host, op: u8) -> Result<bool, IoAbort> {
        h.event(op, 0)?;
        Ok(false)
    }
    fn valid_speech(h: &mut impl Host) -> Result<bool, IoAbort> {
        for (i, max) in [40, 17, 255, 255, 255, 255].into_iter().enumerate() {
            if h.event(20 + i as u8, 0)? >= max {
                return Ok(false);
            }
        }
        for i in 0..4 {
            if h.event(26, i)? >= 255 || h.event(27, i)? >= 255 {
                return Ok(false);
            }
        }
        Ok(true)
    }
    pub fn asd(h: &mut impl Host) -> Result<bool, IoAbort> {
        let bytes = fields(h, 14)?;
        if yes(h, FAILED, 0)? || bytes != 56 {
            return reject(h);
        }
        let count = h.event(COUNT, 0)?;
        if count > 32768 || !yes(h, FITS, 0)? || !yes(h, PREPARE, count)? {
            return reject(h);
        }
        for i in 0..count {
            if h.event(ROW, i)? != 12 || yes(h, FAILED, 0)? {
                return reject(h);
            }
        }
        h.event(COMMIT, 0)?;
        Ok(true)
    }
}

/// Read commands borrow only the native stack frame. A callback error stops
/// immediately; an ordinary short read still runs the original rejection path.
pub mod quotes {
    use super::{yes, Host, IoAbort};

    // Field numbers match the native member switch. 26 consumes one unused byte.
    const CURRENT: &[u8] = &[
        0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23,
    ];
    const LEGACY: &[u8] = &[
        0, 1, 20, 2, 3, 4, 5, 6, 7, 8, 26, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21,
    ];

    pub fn quote_block(h: &mut impl Host) -> Result<bool, IoAbort> {
        let records = if yes(h, 27, 0)? { 1 } else { 50 };
        let mut read = 0;
        for i in 0..records {
            let fields = if h.event(28, 0)? >= 111 {
                CURRENT
            } else {
                LEGACY
            };
            for &field in fields {
                read = h.event(field, i)?;
            }
        }
        let size = if h.event(28, 0)? >= 111 { 2000 } else { 1800 };
        while read < size {
            let next = h.event(26, 0)?;
            if next <= read {
                return Ok(false);
            }
            read = next;
        }
        Ok(!yes(h, 29, 0)? && read == size)
    }

    pub fn quote_slot(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        if h.event(1, 0)? == 0 {
            return Ok(true);
        }
        if !yes(h, 2, 0)? {
            return Ok(false);
        }
        h.event(3, 0)?;
        let civilian = yes(h, 4, 0)?;
        yes(h, if civilian { 5 } else { 6 }, 0)
    }

    fn reject(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(255, 0)?;
        Ok(false)
    }

    pub fn replace_quotes(h: &mut impl Host) -> Result<bool, IoAbort> {
        let profiles = h.event(0, 0)?;
        if profiles == 0 {
            return reject(h);
        }
        let sectors = h.event(1, 0)?;
        let mut p = 0;
        let mut s = 0;
        while p < profiles.min(255) && yes(h, 2, p)? {
            p += 1;
        }
        if p == profiles {
            while s < sectors.min(20) && yes(h, 3, s)? {
                s += 1;
            }
        }
        let counts = p << 8 | s;
        let mut action = 0;
        for _ in 0..2 {
            let a = h.event(4, counts)?;
            if yes(h, 5, counts)? && a <= 3 {
                action = a;
                break;
            }
        }
        if action == 0 || yes(h, 6, 0)? {
            return reject(h);
        }
        for i in 0..p {
            h.event(if action == 3 { 8 } else { 7 }, i)?;
        }
        if action == 2 {
            for i in 0..s {
                h.event(9, i)?;
            }
        }
        Ok(true)
    }

    pub fn main_quotes(h: &mut impl Host) -> Result<bool, IoAbort> {
        let first = h.event(0, 0)?;
        if !yes(h, 1, 0)? {
            return Ok(false);
        }
        // Displaced arrays have already been freed by ReplaceQuotes.
        for group in first..11 {
            let count = h.event(2, group)?;
            for index in 0..count {
                h.event(3, index)?;
            }
        }
        Ok(true)
    }

    pub fn backup_quotes(h: &mut impl Host) -> Result<bool, IoAbort> {
        let version = h.event(0, 0)?;
        h.event(1, version)?;
        yes(h, 2, version)
    }

    pub fn schedule_list(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return reject(h);
        }
        if !yes(h, 1, 0)? {
            return Ok(false);
        }
        let retry = h.event(2, 0)?;
        let mut count = h.event(3, retry)?;
        if !yes(h, 4, count)? || count > 511 {
            count = h.event(5, retry)?;
            if !yes(h, 4, count)? || count > 511 {
                return reject(h);
            }
        }
        if !yes(h, 6, count)? {
            return Ok(false);
        }
        let mut staged = 0;
        while staged < count && yes(h, 7, 0)? && yes(h, 8, 0)? {
            h.event(9, 0)?;
            staged += 1;
        }
        let counts = count << 16 | staged;
        for _ in 0..2 {
            let id = h.event(10, counts)?;
            if yes(h, 11, counts)? {
                if id <= 255 {
                    h.event(12, 0)?;
                    h.event(13, id)?;
                    return Ok(true);
                }
                if id == 65535 {
                    break;
                }
            }
        }
        reject(h)?;
        h.event(14, 0)?;
        Ok(false)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Trace(Vec<(u8, u32, u32)>);
        impl Host for Trace {
            fn event(&mut self, op: u8, value: u32) -> Result<u32, IoAbort> {
                let (expected, arg, reply) = self.0.remove(0);
                assert_eq!((op, value), (expected, arg));
                Ok(reply)
            }
        }

        #[test]
        fn incomplete_sector_keeps_profiles_and_sets_flag() {
            let mut trace = Trace(vec![
                (0, 0, 1),
                (1, 0, 1),
                (2, 0, 1),
                (3, 0, 0),
                (4, 256, 0),
                (5, 256, 1),
                (255, 0, 0),
            ]);
            assert!(!replace_quotes(&mut trace).unwrap());
            assert!(trace.0.is_empty());
        }

        #[test]
        fn schedule_read_failure_and_publication_have_distinct_cleanup() {
            let mut trace = Trace(vec![
                (0, 0, 1),
                (1, 0, 0),
                (0, 0, 1),
                (1, 0, 1),
                (2, 0, 2),
                (3, 2, 512),
                (4, 512, 0),
                (5, 2, 256),
                (4, 256, 1),
                (6, 256, 1),
                (7, 0, 1),
                (8, 0, 0),
                (10, 256 << 16, 65535),
                (11, 256 << 16, 1),
                (255, 0, 0),
                (14, 0, 0),
                (0, 0, 1),
                (1, 0, 1),
                (2, 0, 0),
                (3, 0, 0),
                (4, 0, 1),
                (6, 0, 1),
                (10, 0, 1),
                (11, 0, 1),
                (12, 0, 0),
                (13, 1, 0),
            ]);
            assert!(!schedule_list(&mut trace).unwrap());
            assert!(!schedule_list(&mut trace).unwrap());
            assert!(schedule_list(&mut trace).unwrap());
            assert!(trace.0.is_empty());
        }
    }
}

pub trait Host {
    fn event(&mut self, action: u8, value: u32) -> Result<u32, IoAbort>;
}

/// Campaign block actions borrow native storage only for the current call.
/// Transfer failures retain earlier writes, including the profile reset.
pub mod campaign {
    use super::{yes, Host, IoAbort};
    const PROFILES: u32 = 255;

    pub fn merc_availability(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        // Profile IDs are bytes. Preserve the first saved match for each ID.
        let mut first = [None; 256];
        for source in 0..PROFILES {
            let id = u8::try_from(h.event(1, source)?).map_err(|_| IoAbort)?;
            first[usize::from(id)].get_or_insert(source);
        }
        first[0] = None;
        for target in 0..PROFILES {
            let id = u8::try_from(h.event(2, target)?).map_err(|_| IoAbort)?;
            if let Some(source) = first[usize::from(id)] {
                if !yes(h, 3, target << 8 | source)? {
                    return Ok(false);
                }
            }
        }
        yes(h, 4, 0)
    }

    pub fn profile_types(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        for kind in 1..7 {
            if !yes(h, 1, 0)? {
                return Ok(false);
            }
            for i in 0..PROFILES {
                if h.event(2, i)? == i && !yes(h, 3, kind << 8 | i)? {
                    return Ok(false);
                }
            }
        }
        yes(h, 4, 0)
    }

    pub fn lua_globals(h: &mut impl Host) -> Result<bool, IoAbort> {
        yes(h, 0, 8000)
    }
    pub fn obsolete_vehicles(h: &mut impl Host) -> Result<bool, IoAbort> {
        Ok(yes(h, 0, 0)? && yes(h, 1, 0)? && yes(h, 2, 0)?)
    }
    pub fn autosave_slots(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 5)? {
            return Ok(false);
        }
        for i in 0..5 {
            if h.event(1, i)? == 1 {
                return Ok(yes(h, 2, i)? && yes(h, 3, (i + 1) % 5)?);
            }
        }
        Ok(true)
    }
    pub fn email_versions(h: &mut impl Host) -> Result<bool, IoAbort> {
        let mut count = 0;
        while yes(h, 0, count)? {
            if count == 4000 {
                h.event(1, 0)?;
                return Ok(false);
            }
            count += 1;
        }
        if !yes(h, 2, 0)? {
            return Ok(false);
        }
        for index in 0..count {
            if !yes(h, 3, index)? {
                return Ok(false);
            }
        }
        Ok(true)
    }
    pub fn hidden_towns(h: &mut impl Host) -> Result<bool, IoAbort> {
        Ok(yes(h, 0, 0)? && yes(h, 1, 0)? && yes(h, 2, 0)?)
    }
    pub fn briefing(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(true);
        }
        if !yes(h, 1, 0)? {
            // Legacy fallback leaves the buffer error flag untouched.
            match h.event(2, 0)? {
                0 => return Ok(true),
                12240 => (),
                _ => return Ok(false),
            }
        }
        for index in 0..1020 {
            if !yes(h, 3, index)? {
                return Ok(false);
            }
        }
        if !yes(h, 4, 0)? {
            return Ok(false);
        }
        for index in 0..1020 {
            if !yes(h, 5, index)? {
                return Ok(false);
            }
        }
        Ok(true)
    }
    pub fn encyclopedia(h: &mut impl Host) -> Result<bool, IoAbort> {
        yes(h, 0, 16001)
    }
}

/// Each reader owns its action numbers. Only scalar fields cross the boundary.
/// A failed transfer preserves the host's flag; explicit rejections below that
/// need to set it use a separate action.
pub mod combat {
    use super::{yes, Host, IoAbort};
    const NOBODY: u32 = 1284;

    pub fn bullets(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        let count = h.event(1, 0)?;
        if count > 1000 {
            return Ok(false);
        }
        h.event(2, count)?;
        for i in 0..count {
            if !yes(h, 3, i)?
                || h.event(4, i)? > NOBODY
                || h.event(5, i)? > NOBODY
                || h.event(6, i)? >= 16001
            {
                return Ok(false);
            }
            h.event(7, i)?;
        }
        h.event(8, count)?;
        // Activation may change the live count or a later slot's ID.
        let mut i = 0;
        while i < h.event(9, 0)? {
            h.event(10, i)?;
            i += 1;
        }
        Ok(true)
    }

    pub fn physics(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? || !yes(h, 1, 0)? {
            return Ok(false);
        }
        let count = h.event(2, 0)?;
        h.event(3, 0)?;
        for ready in 0..=50 {
            // PhysicsStep includes native confirmation and fallback.
            match h.event(4, ready)? {
                50 if ready == count => break,
                step if step == ready && step < 50 && step < count => {
                    if !yes(h, 5, step)? || yes(h, 6, 0)? {
                        return Ok(false);
                    }
                    h.event(7, step)?;
                }
                _ => return Ok(false),
            }
        }
        h.event(8, 0)?;
        for i in 0..count {
            h.event(9, i)?;
        }
        for i in 0..50 {
            h.event(10, i)?;
        }
        h.event(11, count)?;
        Ok(true)
    }

    pub fn air_raid(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        let resolved = yes(h, 1, 0)?;
        if h.event(2, 0)? != NOBODY && !resolved {
            h.event(3, 0)?;
            return Ok(false);
        }
        h.event(4, 0)?;
        if resolved {
            h.event(5, 0)?;
        }
        h.event(6, 0)?;
        Ok(true)
    }

    pub fn team_turns(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            h.event(1, 0)?;
            return Ok(false);
        }
        if !yes(h, 2, 0)? || !yes(h, 3, 0)? {
            return Ok(false);
        }
        let count = h.event(4, 0)?;
        if count >= NOBODY {
            h.event(5, count)?;
            return Ok(false);
        }
        let mut kept = 0;
        for index in 1..=count {
            let id = h.event(6, index)?;
            if id >= NOBODY || !yes(h, 7, id)? || (yes(h, 8, id)? && h.event(9, id)? != id) {
                h.event(10, id)?;
                return Ok(false);
            }
            if yes(h, 8, id)? {
                kept += 1;
                h.event(11, (kept << 16) | id)?;
            } else {
                for field in 0..3 {
                    if h.event(12, field)? == id {
                        h.event(13, field)?;
                    }
                }
            }
        }
        for index in kept + 1..=count {
            h.event(11, (index << 16) | NOBODY)?;
        }
        h.event(14, kept)?;
        if kept == 0 {
            h.event(15, 0)?;
        }
        for field in 0..3 {
            if h.event(12, field)? > NOBODY {
                h.event(16, 0)?;
                return Ok(false);
            }
        }
        h.event(17, 0)?;
        Ok(true)
    }

    pub fn explosions(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? || h.event(1, 0)? > 40 {
            return Ok(false);
        }
        for i in 0..40 {
            if !yes(h, 2, i)? {
                return Ok(false);
            }
        }
        if !yes(h, 3, 0)? {
            return Ok(false);
        }
        let count = h.event(4, 0)?;
        if count > 100 || !yes(h, 5, count)? {
            return Ok(false);
        }
        for i in 0..count {
            if !yes(h, 6, i)? || h.event(7, i)? >= 50 || !yes(h, 8, 0)? {
                return Ok(false);
            }
            let cols = h.event(9, 0)? as i32;
            if cols <= 0 {
                return Ok(false);
            }
            let rows = h.event(10, 0)? as i32;
            if rows <= 0 {
                return Ok(false);
            }
            let grid = h.event(11, i)? as i32;
            if grid < 0 || grid / cols >= rows {
                return Ok(false);
            }
            h.event(12, i)?;
        }
        h.event(13, 0)?;
        let mut i = 0;
        while i < h.event(14, 0)? {
            h.event(15, i)?;
            i += 1;
        }
        Ok(true)
    }
    #[cfg(test)]
    mod tests {
        use super::*;

        struct Trace(Vec<(u8, u32, u32)>);
        impl Host for Trace {
            fn event(&mut self, op: u8, value: u32) -> Result<u32, IoAbort> {
                let (action, input, reply) = self.0.remove(0);
                assert_eq!((action, input), (op, value));
                Ok(reply)
            }
        }

        #[test]
        fn publication_precedes_live_bullet_count() {
            let mut h = Trace(vec![
                (0, 0, 1),
                (1, 0, 0),
                (2, 0, 0),
                (8, 0, 0),
                (9, 0, 2),
                (10, 0, 0),
                (9, 0, 1),
            ]);
            assert_eq!(bullets(&mut h), Ok(true));
            assert!(h.0.is_empty());
        }

        #[test]
        fn physics_checks_flag_after_successful_transfer() {
            let mut h = Trace(vec![
                (0, 0, 1),
                (1, 0, 1),
                (2, 0, 1),
                (3, 0, 0),
                (4, 0, 0),
                (5, 0, 1),
                (6, 0, 1),
            ]);
            assert_eq!(physics(&mut h), Ok(false));
            assert!(h.0.is_empty());
        }

        #[test]
        fn missing_raid_target_sets_flag() {
            let mut h = Trace(vec![(0, 0, 1), (1, 0, 0), (2, 0, 1283), (3, 0, 0)]);
            assert_eq!(air_raid(&mut h), Ok(false));
            assert!(h.0.is_empty());
        }

        #[test]
        fn invalid_turn_id_skips_lookup() {
            let mut h = Trace(vec![
                (0, 0, 1),
                (2, 0, 1),
                (3, 0, 1),
                (4, 0, 1),
                (6, 1, NOBODY),
                (10, NOBODY, 0),
            ]);
            assert_eq!(team_turns(&mut h), Ok(false));
            assert!(h.0.is_empty());
        }

        #[test]
        fn empty_queue_still_transfers_all_slots() {
            let mut events = vec![(0, 0, 1), (1, 0, 0)];
            events.extend((0..40).map(|i| (2, i, 1)));
            events.extend([(3, 0, 1), (4, 0, 101)]);
            let mut h = Trace(events);
            assert_eq!(explosions(&mut h), Ok(false));
            assert!(h.0.is_empty());
        }
    }
}

/// Synchronous strategic readers. Operation numbers are local to each reader.
pub mod strategic {
    use super::{yes, Host, IoAbort};

    pub fn town_loyalty(h: &mut impl Host) -> Result<bool, IoAbort> {
        yes(h, 0, 0)
    }

    pub fn creatures(h: &mut impl Host, version: u32) -> Result<bool, IoAbort> {
        // The four transfers share one sticky flag. A native exception still aborts immediately.
        for field in 0..4 {
            h.event(field, 0)?;
        }
        if yes(h, 4, 0)? {
            return Ok(false);
        }
        h.event(5, 0)?; // music precedes the optional destroyed lair
        if version >= 82 {
            if !yes(h, 6, 0)? {
                return Ok(false);
            }
        } else {
            h.event(7, 0)?;
        }
        if yes(h, 8, 0)? && h.event(9, 0)? != u32::MAX {
            h.event(10, 0)?;
        }
        h.event(11, 0)?;
        let mut mines = 0i32;
        let mut i = 0i32;
        while i < h.event(12, 0)? as i32 {
            if yes(h, 13, i as u32)? {
                mines += 1;
            }
            i += 1;
        }
        let id = h.event(9, 0)? as i32;
        if id <= 0 {
            return Ok(true);
        }
        if id > mines.min(h.event(14, 0)? as i32) {
            h.event(15, 0)?; // beta warning only
            return Ok(true);
        }
        if id > 10 || !yes(h, 16, 0)? {
            h.event(19, 0)?;
            return Ok(false);
        }
        for slot in 0..255 {
            if yes(h, 17, slot)? && !yes(h, 18, slot)? {
                h.event(19, 0)?;
                return Ok(false);
            }
        }
        h.event(20, 0)?;
        Ok(true)
    }

    pub fn light_effects(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        let limit = h.event(1, 0)?;
        if limit > 500 || h.event(2, 0)? > limit {
            return Ok(false);
        }
        if limit == 0 {
            return Ok(true);
        }
        if !yes(h, 3, 0)? {
            return Ok(false);
        }
        let count = h.event(4, 0)?;
        if count > limit || !yes(h, 5, count)? {
            return Ok(false);
        }
        for i in 0..count {
            if !yes(h, 6, i)? {
                return Ok(false);
            }
        }
        h.event(7, count)?;
        let mut i = 0;
        while i < h.event(8, 0)? {
            if yes(h, 9, i)? {
                h.event(10, i)?;
            }
            i += 1;
        }
        Ok(true)
    }

    pub fn item_cursor(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? || !yes(h, 1, 0)? || yes(h, 2, 0)? {
            return Ok(false);
        }
        let source = h.event(3, 0)?; // confirmed CursorSource, including native fallback
        match source {
            256 => (),
            0..=54 | 255 => {
                if !yes(h, 4, 0)? {
                    return Ok(false);
                }
            }
            _ => return Ok(false),
        }
        h.event(5, 0)?; // private assignment
        h.event(6, source)?; // publish and commit
        h.event(7, 0)?; // destroy temporaries before inspecting the live pointer
        if yes(h, 8, 0)? {
            h.event(9, 0)?;
        }
        Ok(true)
    }

    pub fn civ_quotes(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(0, 0)?;
        if !yes(h, 1, 0)? {
            return Ok(false);
        }
        h.event(2, 0)?;
        Ok(true)
    }
}

/// Synchronous group readers. Native code owns all pointers, including staged
/// nodes. Ordinary failures unwind the staged lists; a thrown native operation
/// stops the sequence immediately, as in the original readers.
pub mod groups {
    use super::{yes, Host, IoAbort};

    pub fn squads(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? || !yes(h, 1, 0)? {
            return Ok(false);
        }
        for row in 0..40 {
            let occupied = h.event(2, row)?;
            if occupied >= 1 << 10 {
                return Ok(false);
            }
            for slot in 0..10 {
                if occupied & (1 << slot) != 0 {
                    if h.event(3, slot)? >= 1284 {
                        return Ok(false);
                    }
                    h.event(4, row * 10 + slot)?;
                }
            }
        }
        if !yes(h, 5, 0)? {
            return Ok(false);
        }
        h.event(6, 0)?; // both tables, then the local cursor
        Ok(true)
    }

    // Each movement reader uses 0 for count and 1 for the sticky failure flag.
    // The existing word decoder accepts 0..=255; a short transfer has already
    // applied its own flag policy and must not be reported as a bad value.
    fn word(h: &mut impl Host, op: u8) -> Result<Option<u32>, IoAbort> {
        match h.event(op, 0)? {
            u32::MAX => Ok(None),
            value @ 0..=255 => Ok(Some(value)),
            _ => {
                h.event(1, 0)?;
                Ok(None)
            }
        }
    }

    pub fn player_group(h: &mut impl Host) -> Result<bool, IoAbort> {
        let Some(count) = word(h, 0)? else {
            return Ok(false);
        };
        for _ in 0..count {
            if let Some(profile) = word(h, 2)? {
                if yes(h, 3, profile)? {
                    if yes(h, 4, profile)? {
                        continue;
                    }
                } else {
                    h.event(1, 0)?;
                }
            }
            h.event(5, 0)?;
            return Ok(false);
        }
        h.event(6, 0)?;
        Ok(true)
    }

    pub fn enemy_group(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? || !yes(h, 1, 0)? {
            return Ok(false);
        }
        h.event(2, 0)?;
        Ok(true)
    }

    pub fn waypoints(h: &mut impl Host) -> Result<bool, IoAbort> {
        let Some(count) = word(h, 0)? else {
            return Ok(false);
        };
        for _ in 0..count {
            if !yes(h, 2, 0)? || !yes(h, 3, 0)? {
                h.event(4, 0)?;
                return Ok(false);
            }
        }
        h.event(5, 0)?;
        Ok(true)
    }

    fn discard(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(9, 0)?;
        Ok(false)
    }

    pub fn movement_groups(h: &mut impl Host) -> Result<bool, IoAbort> {
        let Some(count) = word(h, 0)? else {
            return Ok(false);
        };
        for _ in 0..count {
            if !yes(h, 2, 0)? {
                return discard(h);
            }
            let payload = h.event(3, 0)?; // live version, team and full 16-bit size
            if payload > 2 {
                h.event(1, 0)?;
                return discard(h);
            }
            if !yes(h, 4, 0)? {
                return discard(h);
            }
            let loaded = match payload {
                0 => true,
                1 => yes(h, 5, 0)?,
                _ => yes(h, 6, 0)?,
            };
            if !loaded || !yes(h, 7, 0)? {
                h.event(8, 0)?; // current node is not yet linked
                return discard(h);
            }
            h.event(10, 0)?;
        }
        if !yes(h, 11, 0)? {
            return discard(h);
        }
        // Ignore the saved mask, walk the actual list with MarkGroupID.
        while yes(h, 12, 0)? {
            h.event(13, 0)?;
        }
        h.event(14, 0)?; // preserve old owner, clear transient references
        h.event(15, 0)?; // publish list and rebuilt mask
        h.event(16, 0)?; // release old owner
        Ok(true)
    }
}

/// Native actions keep all storage, pointers and live cursors. A host error
/// stops immediately (native exception); ordinary rejection cleans up only
/// the staged owners, in the order used by each reader.
pub mod paths {
    use super::{yes, Host, IoAbort};

    fn reject(h: &mut impl Host, cleanup: u8) -> Result<bool, IoAbort> {
        h.event(cleanup, 0)?;
        Ok(false)
    }

    pub fn merc_path(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        // All 32 bits are significant. Unlike vehicles there is no span check.
        let count = h.event(1, 0)?;
        for i in 0..count {
            if !yes(h, 2, 0)? {
                return reject(h, 7);
            }
            h.event(3, 0)?; // the sticky flag alone decides node failure
            if yes(h, 4, 0)? {
                h.event(5, 0)?;
                return reject(h, 7);
            }
            h.event(6, i)?;
        }
        h.event(8, 0)?;
        Ok(true)
    }

    fn vehicle(h: &mut impl Host, slot: u32) -> Result<bool, IoAbort> {
        if !yes(h, 6, slot)? {
            return Ok(false);
        }
        let occupied = h.event(7, slot)?;
        for seat in 0..10 {
            h.event(if occupied & (1 << seat) != 0 { 8 } else { 9 }, seat)?;
        }
        if !yes(h, 10, 0)? {
            return Ok(false);
        }
        let nodes = h.event(11, 0)?;
        if !yes(h, 12, nodes)? {
            return Ok(false);
        }
        for _ in 0..nodes {
            if !yes(h, 13, 0)? {
                return Ok(false);
            }
            if !yes(h, 14, 0)? {
                h.event(15, 0)?;
                return Ok(false);
            }
            h.event(16, slot)?;
        }
        Ok(true)
    }

    pub fn vehicles(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        if !yes(h, 1, 0)? {
            return reject(h, 18);
        }
        let count = h.event(2, 0)?;
        if count > 10 || (count != 0 && !yes(h, 3, count)?) {
            return reject(h, 18);
        }
        for slot in 0..count {
            if yes(h, 4, 0)? {
                break;
            }
            match h.event(5, slot)? {
                0 => (),
                1 if vehicle(h, slot)? => (),
                _ => return reject(h, 18),
            }
            h.event(17, slot)?;
        }
        if yes(h, 4, 0)? {
            return reject(h, 18);
        }
        h.event(19, 0)?;
        Ok(true)
    }

    pub fn militia_paths(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(0, 0)? == 0 {
            h.event(1, 0)?;
            return Ok(true);
        }
        if !yes(h, 2, 0)? || h.event(3, 0)? != 30 {
            return Ok(false);
        }
        for slot in 0..30 {
            if !yes(h, 4, 0)? {
                return reject(h, 13);
            }
            let count = h.event(5, 0)?;
            if !yes(h, 6, count)? {
                return reject(h, 13);
            }
            for _ in 0..count {
                if !yes(h, 7, 0)? || !yes(h, 8, 0)? || !yes(h, 9, 0)? {
                    h.event(12, 0)?;
                    return reject(h, 13);
                }
            }
            if !yes(h, 10, 0)? {
                h.event(12, 0)?;
                return reject(h, 13);
            }
            h.event(11, slot)?;
        }
        h.event(1, 0)?;
        for slot in 0..30 {
            h.event(14, slot)?;
        }
        h.event(15, 0)?;
        Ok(true)
    }

    // Both existing plans return stored and created byte counts.
    fn group_prefix(h: &mut impl Host, legacy: bool) -> Result<Option<u32>, IoAbort> {
        if !yes(h, 0, 0)? || !yes(h, 1, 0)? {
            return Ok(None);
        }
        let plan = h.event(2, 0)?;
        let stored = plan & 255;
        let create = plan >> 8;
        if stored + create != 10 || (!legacy && create != 0) {
            return Ok(None);
        }
        for i in 0..stored {
            if !yes(h, 3, i)? {
                return Ok(None);
            }
        }
        Ok(Some(stored))
    }

    pub fn legacy_vehicle_groups(h: &mut impl Host) -> Result<bool, IoAbort> {
        let Some(stored) = group_prefix(h, true)? else {
            return Ok(false);
        };
        if !yes(h, 4, 10 - stored)? {
            return Ok(false);
        }
        for i in stored..10 {
            if !yes(h, 5, i)? {
                for j in stored..i {
                    h.event(6, j)?;
                }
                return Ok(false);
            }
        }
        for i in stored..10 {
            h.event(7, i)?;
        }
        h.event(8, 0)?;
        Ok(true)
    }

    pub fn pending_vehicle_groups(h: &mut impl Host) -> Result<bool, IoAbort> {
        if group_prefix(h, false)?.is_none() {
            return Ok(false);
        }
        h.event(4, 0)?; // cursor only; publication belongs to the caller
        Ok(true)
    }
}

/// Pending tables stay private until SaveDeliverySteps publishes them. The
/// contract and postal callers only observe the buffer flag on failure.
pub mod delivery {
    use super::{yes, Host, IoAbort};

    fn fail(h: &mut impl Host) -> Result<bool, IoAbort> {
        h.event(255, 0)?;
        Ok(false)
    }

    pub fn renewals(h: &mut impl Host) -> Result<bool, IoAbort> {
        let slots = h.event(0, 0)?;
        if slots > u16::MAX.into() || !yes(h, 1, slots)? || !yes(h, 2, 0)? {
            return fail(h);
        }
        for i in 0..slots {
            if !yes(h, 3, i)? {
                return Ok(false);
            }
        }
        if !yes(h, 4, 0)? {
            return Ok(false);
        }
        let count = h.event(5, slots)?;
        if count == u32::from(u16::MAX) {
            return fail(h);
        }
        yes(h, 6, count)
    }

    pub fn leave_fields(h: &mut impl Host) -> Result<bool, IoAbort> {
        // Confirmed LeaveAction values (including the native fallback).
        for slot in 0..260 {
            match h.event(0, slot)? {
                1 => continue,
                2 => (),
                _ => return Ok(false),
            }
            let count = h.event(1, slot)?;
            if !(1..=1000).contains(&count) {
                return Ok(false);
            }
            for _ in 0..count {
                if !yes(h, 2, 0)? || !yes(h, 3, 0)? {
                    return Ok(false);
                }
            }
        }
        for slot in 0..260 {
            if !yes(h, 4, slot)? {
                return Ok(false);
            }
        }
        Ok(true)
    }

    pub fn leave_list(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? || yes(h, 1, 0)? {
            return Ok(false);
        }
        let ready = yes(h, 2, 0)? && !yes(h, 1, 0)?;
        yes(h, 3, ready.into())
    }

    pub fn bobby_orders(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 0)? {
            return Ok(false);
        }
        // Compute SavedOrderBytes even for negative counts. The checked
        // buffer access must precede rejection of an invalid size.
        let count = h.event(1, 0)?;
        if count > i32::MAX as u32 || !yes(h, 2, count)? {
            return Ok(false);
        }
        match h.event(3, 0)? {
            0 => return Ok(false),
            1 => (),
            _ => {
                if !yes(h, 4, 0)? {
                    return Ok(false);
                }
                for i in 0..count {
                    if !yes(h, 5, i)? {
                        return Ok(false);
                    }
                }
            }
        }
        yes(h, 6, 0)
    }

    pub fn postal_list(h: &mut impl Host) -> Result<bool, IoAbort> {
        let count = h.event(0, 0)?;
        if count > i32::MAX as u32 {
            return fail(h);
        }
        h.event(1, 0)?;
        for _ in 0..count {
            if !yes(h, 2, 0)? || !yes(h, 3, 0)? {
                return fail(h);
            }
            let id = u32::from(u16::try_from(h.event(4, 0)?).map_err(|_| IoAbort)?);
            if h.event(5, 0)? <= id {
                h.event(6, id + 1)?;
            }
            h.event(7, id)?;
            for _ in 0..h.event(8, 0)? {
                if h.event(9, 0)? >= 16001 {
                    return fail(h);
                }
                h.event(10, 0)?;
            }
            h.event(11, 0)?;
        }
        h.event(12, 0)?;
        yes(h, 13, 0)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Script<'a>(&'a [(u8, u32, u32)]);
        impl Host for Script<'_> {
            fn event(&mut self, op: u8, arg: u32) -> Result<u32, IoAbort> {
                let (&(expected, value, reply), tail) = self.0.split_first().unwrap();
                assert_eq!((op, arg), (expected, value));
                self.0 = tail;
                Ok(reply)
            }
        }

        #[test]
        fn failure_flag_and_short_circuit() {
            let mut h = Script(&[(0, 0, 261), (1, 261, 0), (255, 0, 0)]);
            assert!(!renewals(&mut h).unwrap() && h.0.is_empty());
            let mut h = Script(&[(0, 0, 2), (1, 0, 1), (2, 0, 0)]);
            assert!(!leave_fields(&mut h).unwrap() && h.0.is_empty());
            let mut h = Script(&[(0, 0, 1), (1, 0, 0), (2, 0, 0), (3, 0, 0)]);
            assert!(!leave_list(&mut h).unwrap() && h.0.is_empty());
            let mut h = Script(&[(0, 0, 1), (1, 0, u32::MAX)]);
            assert!(!bobby_orders(&mut h).unwrap() && h.0.is_empty());
            let mut h = Script(&[(0, 0, u32::MAX), (255, 0, 0)]);
            assert!(!postal_list(&mut h).unwrap() && h.0.is_empty());
        }
    }
}

/// Block readers share the synchronous host, but each has its own action
/// numbers. A failed transfer preserves all earlier transfers.
pub mod blocks {
    use super::{yes, Host, IoAbort};

    pub fn quests(h: &mut impl Host, count: u8) -> Result<bool, IoAbort> {
        // The direct reader takes an explicit count, even for old saves.
        Ok(yes(h, 0, count.into())? && yes(h, 1, 0)?)
    }

    pub fn opponents(h: &mut impl Host) -> Result<bool, IoAbort> {
        // Resolve and confirm each width immediately before the native copy.
        for field in 0..8 {
            if !yes(h, field, 0)? {
                return Ok(false);
            }
        }
        Ok(true)
    }

    pub fn watched(h: &mut impl Host) -> Result<bool, IoAbort> {
        // The first field stores a contiguous prefix, not one INT32 per slot.
        const SLOTS: u32 = 1284 * 3;
        Ok(yes(h, 0, 2 * SLOTS)? && yes(h, 1, SLOTS)? && yes(h, 2, SLOTS)? && yes(h, 3, SLOTS)?)
    }

    pub fn prerandom(h: &mut impl Host, bmp: u8) -> Result<bool, IoAbort> {
        if bmp > 1 {
            return Err(IoAbort);
        }
        if !yes(h, 0, 4)? {
            return Ok(false);
        }
        if bmp == 1 {
            return yes(h, 1, 256 * 4);
        }
        while yes(h, 2, 0)? {
            if !yes(h, 3, 4)? {
                return Ok(false);
            }
        }
        Ok(true)
    }

    pub fn meanwhile(h: &mut impl Host) -> Result<bool, IoAbort> {
        if h.event(0, 0)? < 72 {
            Ok(yes(h, 1, 16 * 8)? && yes(h, 2, 0)?)
        } else {
            yes(h, 1, 17 * 8)
        }
    }

    pub fn strategic_status(h: &mut impl Host) -> Result<bool, IoAbort> {
        if !yes(h, 0, 16124)? {
            return Ok(false);
        }
        // Both reads are deliberately after the copy; old versions skip VIP count.
        if h.event(1, 0)? < 154 || !yes(h, 2, 0)? {
            return yes(h, 3, 0);
        }
        Ok(true)
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        struct Trace(Vec<(u8, u32, u32)>);
        impl Host for Trace {
            fn event(&mut self, action: u8, value: u32) -> Result<u32, IoAbort> {
                let (op, size, reply) = self.0.remove(0);
                assert_eq!((action, value), (op, size));
                Ok(reply)
            }
        }

        #[test]
        fn vector_stops_at_failure_and_rechecks_end() {
            let mut h = Trace(vec![
                (0, 4, 1),
                (2, 0, 1),
                (3, 4, 0),
                (0, 4, 1),
                (2, 0, 1),
                (3, 4, 1),
                (2, 0, 0),
                (0, 4, 1),
                (2, 0, 0),
            ]);
            assert!(prerandom(&mut h, 2).is_err());
            assert_eq!(prerandom(&mut h, 0), Ok(false));
            assert_eq!(prerandom(&mut h, 0), Ok(true));
            assert_eq!(prerandom(&mut h, 0), Ok(true));
            assert!(h.0.is_empty());
        }

        #[test]
        fn vip_short_circuit() {
            let mut h = Trace(vec![
                (0, 16124, 0),
                (0, 16124, 1),
                (1, 0, 153),
                (3, 0, 1),
                (0, 16124, 1),
                (1, 0, 154),
                (2, 0, 7),
            ]);
            assert_eq!(strategic_status(&mut h), Ok(false));
            assert_eq!(strategic_status(&mut h), Ok(true));
            assert_eq!(strategic_status(&mut h), Ok(true));
            assert!(h.0.is_empty());
        }
    }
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
    #[test]
    fn mission_transitions_and_exception_boundaries() {
        struct MissionProbe {
            version: u32,
            kind: usize,
            trace: Vec<(u8, u32)>,
            abort: usize,
            rows: usize,
        }
        impl Host for MissionProbe {
            fn event(&mut self, op: u8, value: u32) -> Result<u32, IoAbort> {
                self.trace.push((op, value));
                if self.trace.len() == self.abort {
                    return Err(IoAbort);
                }
                Ok(match (self.kind, op) {
                    (_, 0) => self.version,
                    (_, 1) => 0,
                    (_, 4) => 2,
                    (1, 26 | 28) => 36,
                    (2, 9) => self.rows as u32,
                    (3, 7) => [0x1ff0b, 0x0bff, u32::MAX][self.rows],
                    (_, 8) => {
                        self.rows += 1;
                        1
                    }
                    _ => 1,
                })
            }
        }
        use missions::*;
        type Reader = fn(&mut MissionProbe) -> Result<bool, IoAbort>;
        let readers: [Reader; 5] = [
            strategic_events,
            militia_record,
            individual_militia,
            refresh_missions,
            rebel,
        ];
        for (kind, read) in readers.into_iter().enumerate() {
            for version in [165, 166, 174, 175, 176, 177, 182, 183, 187, 188] {
                let make = |abort| MissionProbe {
                    version,
                    kind,
                    trace: vec![],
                    abort,
                    rows: 0,
                };
                let mut h = make(0);
                let ok = kind != 2 || version >= 166;
                assert_eq!(read(&mut h), Ok(ok));
                let trace = h.trace;
                match kind {
                    0 => assert!(trace.ends_with(&[(5, 0), (9, 0)])),
                    1 if version < 166 => assert_eq!(trace.len(), 1),
                    1 => assert_eq!(trace.iter().any(|&(op, _)| op == 28), version < 177),
                    2 if ok => assert_eq!(trace.contains(&(10, 0)), version < 175),
                    3 => assert_eq!(trace.iter().filter(|&&e| e == (8, 11)).count(), 2),
                    4 if version < 183 => assert_eq!(trace, [(0, 0), (10, 0), (11, 0), (12, 0)]),
                    _ => assert_eq!(trace.last(), Some(&(if ok { 5 } else { 2 }, 0))),
                }
                for pos in 1..=trace.len() {
                    let mut broken = make(pos);
                    assert_eq!(read(&mut broken), Err(IoAbort));
                    assert_eq!(broken.trace, trace[..pos]);
                    let mut next = make(0);
                    assert_eq!(read(&mut next), Ok(ok));
                    assert_eq!(next.trace, trace);
                }
            }
        }
    }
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
