//! Synchron über den nativen Objekthost gesteuerte Writer.
use super::IoAbort;

pub trait Host {
    fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort>;
}

pub fn merc_profiles_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    let count = host.event(0, 0, false)?;
    for slot in 0..count {
        if host.event(1, slot, true)? != 1 {
            return Ok(false);
        }
    }
    Ok(true)
}

/// POD and individual fields use FileWrite status only. The native host
/// snapshots all three ints together, after writing the previous triple.
pub fn merc_profile_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, true)? != 1 {
        return Ok(false);
    }
    let count = host.event(1, 0, false)? as i32;
    if host.event(2, 0, true)? != 1 {
        return Ok(false);
    }
    for slot in 0..count {
        if host.event(3, slot as u32, false)? != 1 {
            return Ok(false);
        }
        for field in 4..=6 {
            if host.event(field, 0, true)? != 1 {
                return Ok(false);
            }
        }
    }
    // Records, background, opinions, voice, type and eleven growth modifiers.
    for field in 7..=24 {
        if host.event(field, 0, true)? != 1 {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn soldiers_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    let count = host.event(0, 0, false)?;
    for slot in 0..count {
        let active = host.event(1, slot, false)?;
        if active > 1 || host.event(2, active, true)? != 1 {
            return Ok(false);
        }
        if active == 0 {
            continue;
        }
        // Only the path lookup historically narrows the slot to UINT8.
        if host.event(3, slot, true)? != 1 || host.event(4, slot & 255, true)? != 1 {
            return Ok(false);
        }
        let keys = host.event(5, slot, false)?;
        if keys > 1
            || host.event(6, keys, true)? != 1
            || (keys == 1 && host.event(7, slot, true)? != 1)
        {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn soldier_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    // POD, Inventory::Save, AI, flags, time changes/counters, drugs, stats, pathing.
    for field in 0..=8 {
        if host.event(field, 0, true)? != 1 {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn merc_path_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    let mut count = 0u32;
    let mut present = host.event(0, 0, false)?;
    while present == 1 {
        count = count.wrapping_add(1);
        present = host.event(1, 0, false)?;
    }
    if present != 0 || host.event(2, count, true)? != 1 {
        return Ok(false);
    }
    // The prefix write can replace the head; each node write can replace next.
    present = host.event(0, 0, false)?;
    while present == 1 {
        if host.event(3, 0, true)? != 1 {
            return Ok(false);
        }
        present = host.event(1, 0, false)?;
    }
    Ok(present == 0)
}

#[test]
fn merc_writers() {
    type Event = (u8, u32, bool, u32);
    struct Probe<'a> {
        events: &'a [Event],
        index: usize,
        stop: usize,
    }
    impl Host for Probe<'_> {
        fn event(&mut self, op: u8, value: u32, write: bool) -> Result<u32, IoAbort> {
            let (action, arg, output, reply) = self.events[self.index];
            assert_eq!((action, arg, output), (op, value, write));
            self.index += 1;
            if self.index == self.stop {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }
    fn check<'a>(events: &'a [Event], write: impl Fn(&mut Probe<'a>) -> Result<bool, IoAbort>) {
        for stop in 1..=events.len() {
            let mut probe = Probe {
                events,
                index: 0,
                stop,
            };
            assert!(write(&mut probe).is_err());
            assert_eq!(probe.index, stop);
            probe.index = 0;
            probe.stop = 0;
            assert!(write(&mut probe).unwrap());
            assert_eq!(probe.index, events.len());
        }
    }
    let put = |op| (op, 0, true, 1);
    check(
        &[(0, 0, false, 2), put(1), (1, 1, true, 1)],
        merc_profiles_write,
    );
    for count in [0, 2, u32::MAX] {
        let mut profile = vec![put(0), (1, 0, false, count), put(2)];
        for slot in 0..count as i32 {
            profile.extend([(3, slot as u32, false, 1), put(4), put(5), put(6)]);
        }
        profile.extend((7..25).map(put));
        check(&profile, merc_profile_write);
    }
    check(&(0..9).map(put).collect::<Vec<_>>(), soldier_write);
    let mut slots = vec![(0, 0, false, 258)];
    for id in 0..258 {
        let active = u32::from(id >= 255);
        slots.extend([(1, id, false, active), (2, active, true, 1)]);
        if active == 1 {
            let keys = id % 2;
            slots.extend([
                (3, id, true, 1),
                (4, id % 256, true, 1),
                (5, id, false, keys),
                (6, keys, true, 1),
            ]);
            if keys == 1 {
                slots.push((7, id, true, 1));
            }
        }
    }
    check(&slots, soldiers_write);
    check(
        &[
            (0, 0, false, 0),
            put(2),
            (0, 0, false, 1),
            put(3),
            (1, 0, false, 0),
        ],
        merc_path_write,
    );
}

/// The host captures the list head before entry. It keeps all nodes and
/// re-reads flags and coordinates during each synchronous sector visit.
pub fn map_temp_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const WORLD: u8 = 0;
    const SURFACE: u8 = 1;
    const PRESENT: u8 = 2;
    const VISIT: u8 = 3;
    const ADVANCE: u8 = 4;

    if host.event(WORLD, 0, false)? != 1 {
        return Ok(false);
    }
    for y in 1..=16 {
        for x in 1..=16 {
            if host.event(SURFACE, (y << 8) | x, true)? != 1 {
                return Ok(false);
            }
        }
    }
    loop {
        match host.event(PRESENT, 0, false)? {
            0 => return Ok(true),
            1 => (),
            _ => return Ok(false),
        }
        if host.event(VISIT, 0, true)? != 1 || host.event(ADVANCE, 0, false)? != 1 {
            return Ok(false);
        }
    }
}

#[test]
fn map_temp_write_order() {
    struct Probe {
        step: usize,
        nodes: usize,
        fault: usize,
        abort: bool,
    }
    impl Host for Probe {
        fn event(&mut self, op: u8, value: u32, write: bool) -> Result<u32, IoAbort> {
            let i = self.step;
            let expected = match i {
                0 => (0, 0, false),
                1..=256 => {
                    let n = (i - 1) as u32;
                    (1, 257 + n % 16 + 256 * (n / 16), true)
                }
                _ => [(2, 0, false), (3, 0, true), (4, 0, false)][(i - 257) % 3],
            };
            assert_eq!((op, value, write), expected);
            self.step += 1;
            if i == self.fault {
                return if self.abort {
                    Err(IoAbort)
                } else {
                    Ok(u32::MAX)
                };
            }
            Ok(u32::from(i != 257 + self.nodes * 3))
        }
    }
    for nodes in [0, 2, 17] {
        let total = 258 + nodes * 3;
        for fault in 0..total {
            for abort in [false, true] {
                let mut host = Probe {
                    step: 0,
                    nodes,
                    fault,
                    abort,
                };
                assert_eq!(map_temp_write(&mut host).ok(), (!abort).then_some(false));
                assert_eq!(host.step, fault + 1);
                host.step = 0;
                host.fault = total;
                assert!(map_temp_write(&mut host).unwrap());
                assert_eq!(host.step, total);
            }
        }
    }
}

/// Native transfers return the checked EmbeddedStep, never a byte count or handle.
pub fn embedded_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const OPEN: u8 = 0;
    const SOURCE: u8 = 1;
    const PREFIX: u8 = 2;
    const ALLOCATE: u8 = 3;
    const READ: u8 = 4;
    const DATA: u8 = 5;
    const FREE: u8 = 6;
    const CLOSE: u8 = 7;
    const FINISH: u8 = 8;
    const WRITE_SIZE: u32 = 1;
    const NEED_BUFFER: u32 = 2;
    const WRITE_DATA: u32 = 3;
    const DONE: u32 = 4;

    let opened = host.event(OPEN, 0, false)?;
    if opened > 1 || (opened == 1 && host.event(SOURCE, 0, false)? != WRITE_SIZE) {
        return Ok(false);
    }
    let next = host.event(PREFIX, 0, true)?;
    if opened == 0 {
        return Ok(next == DONE);
    }
    Ok(next == NEED_BUFFER
        && host.event(ALLOCATE, 0, false)? == 1
        && host.event(READ, 0, false)? == WRITE_DATA
        && host.event(DATA, 0, true)? == DONE
        && host.event(FREE, 0, false)? == 1
        && host.event(CLOSE, 0, false)? == 1
        && host.event(FINISH, 0, false)? == 1)
}

#[test]
fn embedded_write_order() {
    struct Test(std::collections::VecDeque<(u8, Option<u32>)>);
    impl Host for Test {
        fn event(&mut self, op: u8, value: u32, write: bool) -> Result<u32, IoAbort> {
            let (action, reply) = self.0.pop_front().unwrap();
            assert_eq!((op, value, write), (action, 0, matches!(action, 2 | 5)));
            reply.ok_or(IoAbort)
        }
    }
    for events in [
        vec![(0, 0), (2, 4)],
        vec![
            (0, 1),
            (1, 1),
            (2, 2),
            (3, 1),
            (4, 3),
            (5, 4),
            (6, 1),
            (7, 1),
            (8, 1),
        ],
    ] {
        let mut host = Test(Default::default());
        for (op, reply) in events {
            for fault in [None, Some(u32::MAX)] {
                let mut probe = Test(host.0.clone());
                probe.0.push_back((op, fault));
                assert_eq!(embedded_write(&mut probe).ok(), fault.map(|_| false));
                assert!(probe.0.is_empty());
            }
            host.0.push_back((op, Some(reply)));
        }
        assert!(embedded_write(&mut host).unwrap());
        assert!(host.0.is_empty());
    }
}

/// The host owns the converted text until the next slot. Metadata is read live.
pub fn message_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    use super::messages::{length, Slot};
    const HEADER: u8 = 0;
    const PREPARE: u8 = 1;
    const SIZE: u8 = 2;
    const TEXT: u8 = 3;
    const METADATA: u8 = 4;
    for index in 0..3 {
        if host.event(HEADER, index, true)? != 1 {
            return Ok(false);
        }
    }
    for index in 0..256 {
        let bytes = host.event(PREPARE, index, false)?;
        let Some(slot) = length(bytes) else {
            return Ok(false);
        };
        if host.event(SIZE, index, true)? != 4 {
            return Ok(false);
        }
        if slot == Slot::Text
            && (host.event(TEXT, index, true)? != bytes || host.event(METADATA, index, true)? != 28)
        {
            return Ok(false);
        }
    }
    Ok(true)
}

#[test]
fn message_write_boundaries() {
    struct Test(std::collections::VecDeque<(u8, u32, Option<u32>)>);
    impl Host for Test {
        fn event(&mut self, op: u8, index: u32, write: bool) -> Result<u32, IoAbort> {
            let (action, slot, result) = self.0.pop_front().unwrap();
            assert_eq!((op, index, write), (action, slot, action != 1));
            result.ok_or(IoAbort)
        }
    }
    let mut events = vec![(0, 0, Some(1)), (0, 1, Some(1)), (0, 2, Some(1))];
    for i in 0..256 {
        let n = match i {
            0 => 2,
            255 => 1024,
            _ => 0,
        };
        events.extend([(1, i, Some(n)), (2, i, Some(4))]);
        if n != 0 {
            events.extend([(3, i, Some(n)), (4, i, Some(28))]);
        }
    }
    for i in 0..events.len() {
        for fault in [None, Some(u32::MAX)] {
            let mut host = Test(events[..=i].to_vec().into());
            host.0.back_mut().unwrap().2 = fault;
            assert_eq!(message_write(&mut host).ok(), fault.map(|_| false));
            assert!(host.0.is_empty());
        }
    }
    let mut host = Test(events.into());
    assert!(message_write(&mut host).unwrap());
    assert!(host.0.is_empty());
}

/// Query the current native layout immediately before writing each live table.
fn knowledge_field(host: &mut impl Host, field: u8) -> Result<bool, IoAbort> {
    let size = host.event(field, 0, false)?;
    if size == u32::MAX {
        return Ok(false);
    }
    Ok(host.event(field, size, true)? == size)
}

pub fn knowledge_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if !knowledge_field(host, 0)? {
        return Ok(false);
    }
    knowledge_field(host, 1)
}

pub fn lua_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    knowledge_field(host, 2)
}

/// PublicList through NoiseGrid. Each width is a byte prefix, even for INT32 tables.
pub fn opponent_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for field in 3..=10 {
        if !knowledge_field(host, field)? {
            return Ok(false);
        }
    }
    Ok(true)
}

#[test]
fn knowledge_and_opponent_write_field_boundaries() {
    struct Test(std::collections::VecDeque<(u8, u32, bool, Option<u32>)>);
    impl Host for Test {
        fn event(&mut self, op: u8, value: u32, write: bool) -> Result<u32, IoAbort> {
            let (field, size, writing, result) = self.0.pop_front().unwrap();
            assert_eq!((op, value, write), (field, size, writing));
            result.ok_or(IoAbort)
        }
    }
    for (first, last, run) in [
        (0, 1, knowledge_write as fn(&mut Test) -> _),
        (2, 2, lua_write),
        (3, 10, opponent_write),
    ] {
        let mut events = Vec::new();
        for field in first..=last {
            let size = match field {
                0 => 255,
                1 => 500,
                2 => 4000,
                4..=6 => 1284 * 1284,
                9 | 10 => 11,
                _ => 11 * 1284,
            };
            events.push((field, 0, false, Some(size)));
            events.push((field, size, true, Some(size)));
        }
        for i in 0..events.len() {
            for result in [None, Some(u32::MAX)] {
                let mut host = Test(events[..=i].to_vec().into());
                host.0.back_mut().unwrap().3 = result;
                assert_eq!(run(&mut host).ok(), result.map(|_| false));
                assert!(host.0.is_empty());
            }
        }
        let mut host = Test(events.into());
        assert!(run(&mut host).unwrap());
        assert!(host.0.is_empty());
    }
}

/// Count the original underground list, then write the live list. Only the
/// native host follows pointers and writes the complete C++ object images.
pub fn sector_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const HEAD: u8 = 0;
    const NEXT: u8 = 1;
    const COUNT: u8 = 2;
    const NODE: u8 = 3;
    let mut count = 0u32;
    let mut present = host.event(HEAD, 0, false)?;
    while present != 0 {
        count = count.wrapping_add(1);
        present = host.event(NEXT, 0, false)?;
    }
    if host.event(COUNT, count, false)? != 4 {
        return Ok(false);
    }
    present = host.event(HEAD, 0, false)?;
    while present != 0 {
        if host.event(NODE, 0, false)? != 104 {
            return Ok(false);
        }
        present = host.event(NEXT, 0, false)?;
    }
    Ok(true)
}

#[test]
fn sector_write_live_list_and_errors() {
    struct Test(std::collections::VecDeque<(u8, u32, u32)>);
    impl Host for Test {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, data, result) = self.0.pop_front().unwrap();
            assert_eq!((op, value, map), (action, data, false));
            if result == u32::MAX {
                Err(IoAbort)
            } else {
                Ok(result)
            }
        }
    }
    let mut events = vec![(0, 0, 1), (1, 0, 0), (2, 1, 4), (0, 0, 1)];
    events.extend([(3, 0, 104), (1, 0, 1), (3, 0, 104), (1, 0, 0)]);
    for i in 0..events.len() {
        let mut host = Test(events[..=i].to_vec().into());
        host.0.back_mut().unwrap().2 = u32::MAX;
        assert!(sector_write(&mut host).is_err());
        assert!(host.0.is_empty());
        if events[i].0 >= 2 {
            let mut host = Test(events[..=i].to_vec().into());
            host.0.back_mut().unwrap().2 += 1;
            assert!(!sector_write(&mut host).unwrap());
            assert!(host.0.is_empty());
        }
    }
    let mut host = Test(events.into());
    assert!(sector_write(&mut host).unwrap());
    assert!(host.0.is_empty());
}

/// Native cursors stay in the host. A failed subsection ends only that list;
/// an exception aborts the entire write, including the final ID mask.
pub fn movement_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    fn count(host: &mut impl Host, head: u8, next: u8) -> Result<u32, IoAbort> {
        let mut n = 0u32;
        let mut present = host.event(head, 0, false)?;
        while present != 0 {
            n = n.wrapping_add(1);
            present = host.event(next, 0, false)?;
        }
        Ok(n)
    }
    fn players(host: &mut impl Host) -> Result<bool, IoAbort> {
        let n = count(host, 7, 8)?;
        if host.event(9, n, false)? != 4 {
            return Ok(false);
        }
        let mut present = host.event(7, 0, false)?;
        while present != 0 {
            if host.event(10, 0, false)? != 4 {
                return Ok(false);
            }
            present = host.event(8, 0, false)?;
        }
        Ok(true)
    }
    fn enemy(host: &mut impl Host) -> Result<bool, IoAbort> {
        Ok(host.event(11, 0, false)? == 46)
    }
    fn waypoints(host: &mut impl Host) -> Result<bool, IoAbort> {
        let n = count(host, 12, 13)?;
        if host.event(14, n, false)? != 4 {
            return Ok(false);
        }
        if n != 0 {
            host.event(12, 0, false)?;
            for _ in 0..n {
                if host.event(15, 0, false)? != 16 {
                    return Ok(false);
                }
                host.event(13, 0, false)?;
            }
        }
        Ok(true)
    }
    match host.event(0, 0, false)? {
        0 => (),
        1 => return players(host),
        2 => return enemy(host),
        3 => return waypoints(host),
        _ => return Ok(false),
    }
    let n = count(host, 1, 2)?;
    if host.event(3, n, false)? != 4 {
        return Ok(false);
    }
    let mut present = host.event(1, 0, false)?;
    while present != 0 {
        if host.event(4, 0, false)? != 104 {
            return Ok(false);
        }
        if host.event(5, 0, false)? != 0 {
            if host.event(6, 0, false)? != 0 {
                players(host)?;
            }
        } else {
            enemy(host)?;
        }
        waypoints(host)?;
        present = host.event(2, 0, false)?;
    }
    Ok(host.event(16, 0, false)? == 32)
}

#[test]
fn movement_write_error_boundaries() {
    struct Test(std::collections::VecDeque<(u8, u32, u32)>);
    impl Host for Test {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, data, result) = self.0.pop_front().unwrap();
            assert_eq!((op, value, map), (action, data, false));
            if result == u32::MAX {
                Err(IoAbort)
            } else {
                Ok(result)
            }
        }
    }
    let mut events = vec![(0, 0, 0), (1, 0, 0), (3, 0, 4), (1, 0, 1), (4, 0, 104)];
    events.extend([(5, 0, 1), (6, 0, 256), (7, 0, 0), (9, 0, 4), (7, 0, 1)]);
    events.extend([(10, 0, 3), (12, 0, 1), (13, 0, 0), (14, 1, 4), (12, 0, 1)]);
    events.extend([(15, 0, 16), (13, 0, 1), (2, 0, 1), (4, 0, 104), (5, 0, 0)]);
    events.extend([(11, 0, 47), (12, 0, 0), (14, 0, 0), (2, 0, 0), (16, 0, 32)]);
    for i in 0..events.len() {
        let mut host = Test(events[..=i].to_vec().into());
        host.0.back_mut().unwrap().2 = u32::MAX;
        assert!(movement_write(&mut host).is_err());
        assert!(host.0.is_empty());
    }
    let mut host = Test(events.into());
    assert!(movement_write(&mut host).unwrap());
    assert!(host.0.is_empty());
}

/// Count the original chain, then traverse the current chain independently.
pub fn patrol_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? != 1 {
        return Ok(false);
    }
    for slot in 0..30 {
        let mut count = 0u32;
        let mut present = host.event(1, slot, false)?;
        while present != 0 {
            count = count.wrapping_add(1);
            present = host.event(2, 0, false)?;
        }
        if host.event(3, count, false)? != 4 {
            return Ok(false);
        }
        present = host.event(1, slot, false)?;
        while present != 0 {
            if host.event(4, 0, false)? != 32 {
                return Ok(false);
            }
            present = host.event(2, 0, false)?;
        }
        if host.event(5, slot, false)? != 2 {
            return Ok(false);
        }
    }
    Ok(true)
}

#[test]
fn patrol_write_order_length_and_abort() {
    let mut events = vec![(0, 0, 1)];
    for i in 0..30 {
        events.extend([(1, i, 1), (2, 0, 0), (3, 1, 4), (1, i, 1)]);
        events.extend([(4, 0, 32), (2, 0, 1), (4, 0, 32), (2, 0, 0), (5, i, 2)]);
    }
    struct Test<'a>(&'a [(u8, u32, u32)], usize, usize, bool);
    impl Host for Test<'_> {
        fn event(&mut self, op: u8, table: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, id, result) = self.0[self.1];
            assert_eq!((op, table, map), (action, id, false));
            self.1 += 1;
            if self.1 != self.2 {
                Ok(result)
            } else if self.3 {
                Err(IoAbort)
            } else {
                Ok(result + 1)
            }
        }
    }
    for (i, event) in events.iter().enumerate() {
        let mut host = Test(&events, 0, i + 1, true);
        assert!(patrol_write(&mut host).is_err());
        assert_eq!(host.1, i + 1);
        if !matches!(event.0, 1 | 2) {
            host = Test(&events, 0, i + 1, false);
            assert!(!patrol_write(&mut host).unwrap());
            assert_eq!(host.1, i + 1);
        }
        host = Test(&events, 0, 0, false);
        assert!(patrol_write(&mut host).unwrap());
        assert_eq!(host.1, events.len());
    }
}

/// Each table writes its current count, then traverses the live native vector.
pub fn mines_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for (table, size) in [(0, 52), (1, 4), (2, 8)] {
        if host.event(0, table, false)? != 4 {
            return Ok(false);
        }
        while host.event(1, table, false)? != 0 {
            if host.event(2, table, false)? != size {
                return Ok(false);
            }
        }
    }
    Ok(true)
}

#[test]
fn mines_write_order_length_and_abort() {
    let events = [
        (0, 0, 4),
        (1, 0, 1),
        (2, 0, 52),
        (1, 0, 1),
        (2, 0, 52),
        (1, 0, 0),
        (0, 1, 4),
        (1, 1, 0),
        (0, 2, 4),
        (1, 2, 1),
        (2, 2, 8),
        (1, 2, 0),
    ];
    struct Test<'a>(&'a [(u8, u32, u32)], usize, usize, bool);
    impl Host for Test<'_> {
        fn event(&mut self, op: u8, table: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, id, result) = self.0[self.1];
            assert_eq!((op, table, map), (action, id, false));
            self.1 += 1;
            if self.1 != self.2 {
                Ok(result)
            } else if self.3 {
                Err(IoAbort)
            } else {
                Ok(result + 1)
            }
        }
    }
    for (i, event) in events.iter().enumerate() {
        let mut host = Test(&events, 0, i + 1, true);
        assert!(mines_write(&mut host).is_err());
        assert_eq!(host.1, i + 1);
        if event.0 != 1 {
            host = Test(&events, 0, i + 1, false);
            assert!(!mines_write(&mut host).unwrap());
            assert_eq!(host.1, i + 1);
        }
        host = Test(&events, 0, 0, false);
        assert!(mines_write(&mut host).unwrap());
        assert_eq!(host.1, events.len());
    }
}

/// Keep native field order: hidden flags precede the arrival grid and write.
pub fn general_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for index in 0..500 {
        let hidden = host.event(0, index, false)?;
        host.event(1, index, hidden == 0)?;
    }
    if host.event(2, 0, false)? == 2688 {
        return Ok(true);
    }
    host.event(3, 0, false)?;
    Ok(false)
}

#[test]
fn general_write_hidden_length_and_close() {
    struct Test(u32, u32, u32);
    impl Host for Test {
        fn event(&mut self, op: u8, value: u32, flag: bool) -> Result<u32, IoAbort> {
            let step = self.0;
            self.0 += 1;
            let index = step / 2;
            let hidden = index % 256;
            let want = match step {
                0..1000 if step % 2 == 0 => (0, index, false, hidden),
                0..1000 => (1, index, hidden == 0, 0),
                1000 => (2, 0, false, self.1),
                1001 => (3, 0, false, 1),
                _ => panic!("repeated close"),
            };
            assert_eq!((op, value, flag), (want.0, want.1, want.2));
            if step == self.2 {
                return Err(IoAbort);
            }
            Ok(want.3)
        }
    }
    for stop in 0..1002 {
        let mut host = Test(0, 2687, stop);
        assert!(general_write(&mut host).is_err());
        assert_eq!(host.0, stop + 1);
    }
    for length in [0, 2687, 2688, 2689, u32::MAX] {
        let mut host = Test(0, length, u32::MAX);
        assert_eq!(general_write(&mut host).unwrap(), length == 2688);
        assert_eq!(host.0, if length == 2688 { 1001 } else { 1002 });
    }
}

/// Write the live native SaveInfo once. Only FileWrite's status matters.
pub fn rebel_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(0, 0, false)? != 0)
}

#[test]
fn rebel_write_once_and_status_only() {
    struct Once(Option<Result<u32, IoAbort>>);
    impl Host for Once {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            assert_eq!((op, value, map), (0, 0, false));
            self.0.take().expect("repeated Rebel Command write")
        }
    }
    let mut host = Once(Some(Err(IoAbort)));
    assert!(rebel_write(&mut host).is_err());
    for status in [1, 0, 2, 255, u32::MAX] {
        host.0 = Some(Ok(status));
        assert_eq!(rebel_write(&mut host).unwrap(), status != 0);
        assert!(host.0.is_none());
    }
}

/// Resources and orders are separate live writes. Only the helicopter count
/// is frozen, after the flags and before the count itself is written.
pub fn asd_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for row in 0..2 {
        for index in 0..6 {
            if host.event(row, index, false)? == 0 {
                return Ok(false);
            }
        }
    }
    if host.event(2, 0, false)? == 0 {
        return Ok(false);
    }
    let count = host.event(3, 0, false)?;
    if host.event(4, 0, false)? == 0 {
        return Ok(false);
    }
    for index in 0..count {
        if host.event(5, index, false)? == 0 {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn individual_militia_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    militia_vector_write(host)
}

pub fn militia_record_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? == 0 {
        return Ok(false);
    }
    militia_vector_write(host)
}

/// The written size does not bound either native iterator pair. The item
/// action saves a whole militia member or writes one battle report.
fn militia_vector_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(1, 0, false)? == 0 {
        return Ok(false);
    }
    let mut present = host.event(2, 0, false)?;
    while present != 0 {
        if host.event(3, 0, false)? == 0 {
            return Ok(false);
        }
        present = host.event(4, 0, false)?;
    }
    Ok(true)
}

#[test]
fn asd_militia_write_order_and_stops() {
    struct Events<'a>(&'a [(u8, u32, u32)], usize, usize, bool);
    impl Host for Events<'_> {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, index, result) = self.0[self.1];
            assert_eq!((op, value, map), (action, index, false));
            self.1 += 1;
            if self.1 == self.2 {
                return if self.3 { Err(IoAbort) } else { Ok(0) };
            }
            Ok(result)
        }
    }
    for kind in 0..3 {
        for count in [0, 3] {
            let mut events = Vec::new();
            if kind == 0 {
                for row in 0..2 {
                    events.extend((0..6).map(|i| (row, i, 255)));
                }
                events.extend([(2, 0, 2), (3, 0, count), (4, 0, 1)]);
                events.extend((0..count).map(|i| (5, i, 2)));
            } else {
                if kind == 2 {
                    events.push((0, 0, 255));
                }
                events.extend([(1, 0, 2), (2, 0, u32::from(count > 0))]);
                for i in 0..count {
                    events.extend([(3, 0, 255), (4, 0, u32::from(i + 1 < count))]);
                }
            }
            for stop in 1..=events.len() + 1 {
                for abort in [false, true] {
                    if !abort
                        && stop <= events.len()
                        && if kind == 0 {
                            events[stop - 1].0 == 3
                        } else {
                            matches!(events[stop - 1].0, 2 | 4)
                        }
                    {
                        continue;
                    }
                    let mut host = Events(&events, 0, stop, abort);
                    let result = match kind {
                        0 => asd_write(&mut host),
                        1 => individual_militia_write(&mut host),
                        _ => militia_record_write(&mut host),
                    };
                    assert_eq!(host.1, stop.min(events.len()));
                    if stop <= events.len() && abort {
                        assert!(result.is_err());
                    } else {
                        assert_eq!(result.unwrap(), stop > events.len());
                    }
                }
            }
        }
    }
}

/// Only dialogue writes a live counter between its header and the archive.
pub fn dynamic_dialogue_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    history_write(host, true)
}

pub fn pmc_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    history_write(host, false)
}

fn history_write(host: &mut impl Host, dialogue: bool) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? == 0 || (dialogue && host.event(1, 0, false)? == 0) {
        return Ok(false);
    }
    // Capture once, after the prefix. The host writes its native UINT32 and
    // resolves both markers and each indexed element at the time of writing.
    let count = host.event(2, 0, false)?;
    if host.event(3, 0, false)? == 0 || host.event(4, 0, false)? == 0 {
        return Ok(false);
    }
    for index in 0..count {
        if host.event(5, index, false)? == 0 {
            return Ok(false);
        }
    }
    Ok(host.event(6, 0, false)? != 0)
}

#[test]
fn history_write_order_and_stops() {
    struct Events<'a>(&'a [(u8, u32)], usize, u32, Option<usize>, bool);
    impl Host for Events<'_> {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            assert_eq!((op, value), self.0[self.1]);
            assert!(!map);
            self.1 += 1;
            if self.3 == Some(self.1) {
                return if self.4 { Err(IoAbort) } else { Ok(0) };
            }
            Ok(if op == 2 { self.2 } else { 255 })
        }
    }
    for dialogue in [false, true] {
        for count in [0, 3, u32::MAX] {
            let mut events = vec![(0, 0)];
            if dialogue {
                events.push((1, 0));
            }
            events.extend([(2, 0), (3, 0), (4, 0)]);
            events.extend((0..count.min(3)).map(|i| (5, i)));
            if count != u32::MAX {
                events.push((6, 0));
            }
            for stop in 1..=events.len() + 1 {
                for abort in [false, true] {
                    if (stop <= events.len() && events[stop - 1].0 == 2 && !abort)
                        || (count == u32::MAX && stop > events.len())
                    {
                        continue;
                    }
                    let mut host = Events(&events, 0, count, Some(stop), abort);
                    let result = if dialogue {
                        dynamic_dialogue_write(&mut host)
                    } else {
                        pmc_write(&mut host)
                    };
                    assert_eq!(host.1, stop.min(events.len()));
                    if stop <= events.len() && abort {
                        assert!(result.is_err());
                    } else {
                        assert_eq!(result.unwrap(), stop > events.len());
                    }
                }
            }
        }
    }
}

/// Standalone and nested incidents have no version gate. FileWrite status
/// alone determines success for both statistics records.
pub fn incident_stats_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(0, 0, false)? != 0)
}

/// The stored incident count belongs to the wire image. Traverse the live
/// vector after the header write, using its native begin/end pair instead.
pub fn campaign_stats_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? < 150 {
        return Ok(true);
    }
    if host.event(1, 0, false)? == 0 {
        return Ok(false);
    }
    let mut present = host.event(2, 0, false)?;
    while present != 0 {
        if host.event(3, 0, false)? == 0 {
            return Ok(false);
        }
        present = host.event(4, 0, false)?;
    }
    Ok(true)
}

#[test]
fn stats_write_boundaries_and_stops() {
    struct Events<'a>(&'a [(u8, u32)], usize, Option<usize>);
    impl Host for Events<'_> {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (expected, result) = self.0[self.1];
            assert_eq!((op, value, map), (expected, 0, false));
            self.1 += 1;
            if self.2 == Some(self.1) {
                Err(IoAbort)
            } else {
                Ok(result)
            }
        }
    }
    for status in [0, 1, 2, 255] {
        let event = [(0, status)];
        let mut host = Events(&event, 0, None);
        assert_eq!(incident_stats_write(&mut host).unwrap(), status != 0);
        assert_eq!(host.1, 1);
    }
    for (events, ok) in [
        (&[(0, 149)][..], true),
        (&[(0, 150), (1, 0)], false),
        (&[(0, 150), (1, 255), (2, 0)], true),
        (&[(0, 187), (1, 2), (2, 1), (3, 0)], false),
        (
            &[
                (0, u32::MAX),
                (1, 1),
                (2, 1),
                (3, 1),
                (4, 1),
                (3, 1),
                (4, 0),
            ],
            true,
        ),
    ] {
        let mut host = Events(events, 0, None);
        assert_eq!(campaign_stats_write(&mut host).unwrap(), ok);
        assert_eq!(host.1, events.len());
        for stop in 1..=events.len() {
            let mut host = Events(events, 0, Some(stop));
            assert!(campaign_stats_write(&mut host).is_err());
            assert_eq!(host.1, stop);
        }
    }
}

/// A count writer ignores FileWrite's status. The native adapters assert the
/// table sizes against the current engine layout at compile time.
fn table(host: &mut impl Host, op: u8, bytes: u32) -> Result<bool, IoAbort> {
    Ok(host.event(op, 0, false)? == bytes)
}

pub fn merc_availability_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    table(host, 0, 3060)
}

pub fn lua_globals_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    table(host, 0, 8000)
}

pub fn autosave_slots_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    table(host, 0, 5)
}

pub fn email_data_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    table(host, 0, 48000)
}

pub fn hidden_towns_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for op in 0..3 {
        if !table(host, op, 50)? {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn briefing_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? == 0 {
        return Ok(true);
    }
    // Copy only Hidden and CheckMission, one live entry at a time. The
    // first write may change both the special mission source and destination.
    for copy in 1..=2 {
        for index in 0..1020 {
            host.event(copy, index, false)?;
        }
        if !table(host, copy + 2, 12240)? {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn encyclopedia_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(0, 0, false)? != 0)
}

#[test]
fn campaign_tables() {
    struct Events(std::collections::VecDeque<(u8, u32, Result<u32, IoAbort>)>);
    impl Host for Events {
        fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (op, index, r) = self.0.pop_front().unwrap();
            assert_eq!((action, value, map), (op, index, false));
            r
        }
    }
    let mut host = Events(Default::default());
    for (op, bytes) in [
        (0, 3060),
        (0, 8000),
        (0, 5),
        (0, 48000),
        (0, 50),
        (1, 50),
        (2, 51),
        (0, 255),
        (0, 0),
    ] {
        host.0.push_back((op, 0, Ok(bytes)));
    }
    assert!(merc_availability_write(&mut host).unwrap());
    assert!(lua_globals_write(&mut host).unwrap());
    assert!(autosave_slots_write(&mut host).unwrap());
    assert!(email_data_write(&mut host).unwrap());
    assert!(!hidden_towns_write(&mut host).unwrap());
    assert!(encyclopedia_write(&mut host).unwrap());
    assert!(briefing_write(&mut host).unwrap());
    for stop in 1..=5 {
        host.0.push_back((0, 0, Ok(1)));
        for op in 1..=2 {
            for i in 0..1020 {
                host.0.push_back((op, i, Ok(0)));
            }
            if stop == op * 2 - 1 {
                host.0.back_mut().unwrap().2 = Err(IoAbort);
                break;
            }
            host.0
                .push_back((op + 2, 0, Ok(if stop == op * 2 { 12239 } else { 12240 })));
            if stop == op * 2 {
                break;
            }
        }
        assert_eq!(
            briefing_write(&mut host).ok(),
            match stop {
                1 | 3 => None,
                5 => Some(true),
                _ => Some(false),
            }
        );
        assert!(host.0.is_empty());
    }
}

/// Save the native cursor prefix, then the live object in savegame mode.
/// Both calls return status; the byte count is deliberately ignored.
pub fn cursor_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? == 0 {
        return Ok(false);
    }
    Ok(host.event(1, 0, false)? != 0)
}

#[test]
fn cursor_write_status_and_abort() {
    struct Cursor(u8, u32, u32);
    impl Host for Cursor {
        fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            assert_eq!((action, value, map), (self.0, 0, false));
            self.0 += 1;
            match if action == 0 { self.1 } else { self.2 } {
                u32::MAX => Err(IoAbort),
                status => Ok(status),
            }
        }
    }
    for header in [0, 1, 2, 255, u32::MAX] {
        for object in [0, 1, 2, 255, u32::MAX] {
            let mut cursor = Cursor(0, header, object);
            let result = cursor_write(&mut cursor);
            let next = header != 0 && header != u32::MAX;
            assert_eq!(cursor.0, 1 + u8::from(next));
            if header == u32::MAX || (next && object == u32::MAX) {
                assert!(result.is_err());
            } else {
                assert_eq!(result.ok(), Some(next && object != 0));
            }
        }
    }
}

/// Each flag write can replace the source. Only the slot number survives it.
fn quote_group(host: &mut impl Host, slots: u32, probe: u8, block: u8) -> Result<bool, IoAbort> {
    for slot in 0..slots {
        let present = host.event(probe, slot, false)? != 0;
        if host.event(1, u32::from(present), false)? != 1 {
            return Ok(false);
        }
        if present && host.event(block, slot, false)? != 50 * 40 {
            return Ok(false);
        }
    }
    Ok(true)
}

pub fn npc_quotes_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(quote_group(host, 255, 0, 2)? && quote_group(host, 20, 3, 4)?)
}

pub fn backup_quotes_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    quote_group(host, 255, 0, 2)
}

pub fn civ_quotes_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(0, 0, false)? == 1040 * 4)
}

#[test]
fn quotes_write_current_groups() {
    struct Trace(Vec<(u8, u32, u32)>);
    impl Host for Trace {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let Some((action, expected, result)) = self.0.pop() else {
                return Err(IoAbort);
            };
            assert_eq!((op, value, map), (action, expected, false));
            Ok(result)
        }
    }
    for backup in [false, true] {
        let plan = super::npc_quotes(187, backup);
        let mut events = Vec::new();
        for (n, probe, block) in [
            (u32::from(plan.profiles), 0, 2),
            (u32::from(plan.sectors), 3, 4),
        ] {
            for i in 0..n {
                let present = u32::from(i == 0 || i + 1 == n);
                events.extend([(probe, i, present), (1, present, 1)]);
                if present != 0 {
                    events.push((block, i, 2000));
                }
            }
        }
        events.reverse();
        let mut h = Trace(events);
        let result = if backup {
            backup_quotes_write(&mut h)
        } else {
            npc_quotes_write(&mut h)
        };
        assert_eq!(result, Ok(true));
        assert!(h.0.is_empty());
    }
    assert_eq!(
        npc_quotes_write(&mut Trace(vec![(1, 1, 1), (0, 0, 1)])),
        Err(IoAbort)
    );
    assert_eq!(
        backup_quotes_write(&mut Trace(vec![(1, 0, 2), (0, 0, 0)])),
        Ok(false)
    );
    for bytes in [0, 4159, 4160, 4161] {
        assert_eq!(
            civ_quotes_write(&mut Trace(vec![(0, 0, bytes)])),
            Ok(bytes == 4160)
        );
    }
}

/// Only a byte-count mismatch closes the order file locally. Host aborts
/// propagate immediately, including an exception from close itself.
pub fn orders_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? != 4 {
        host.event(3, 0, false)?;
        return Ok(false);
    }
    let mut slot = 0i32;
    while slot < host.event(1, 0, false)? as i32 {
        if host.event(2, slot as u32, false)? != 824 {
            host.event(3, 0, false)?;
            return Ok(false);
        }
        slot += 1;
    }
    Ok(true)
}

/// The serialized counts describe the moment of each write. Traversal
/// uses the current list end and the signed size of the current package vector.
pub fn shipping_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    if host.event(0, 0, false)? != 12 {
        return Ok(false);
    }
    if host.event(1, 0, false)? != 0 {
        return Ok(true);
    }
    host.event(2, 0, false)?;
    while host.event(3, 0, false)? != 0 {
        if host.event(4, 0, false)? != 24 {
            return Ok(false);
        }
        let mut package = 0i32;
        while package < host.event(5, 0, false)? as i32 {
            if host.event(6, package as u32, false)? != 4 {
                return Ok(false);
            }
            package += 1;
        }
        host.event(7, 0, false)?;
    }
    Ok(true)
}

#[test]
fn shipping_write_live_bounds_and_abort() {
    struct Trace<'a>(&'a [(u8, u32, u32)]);
    impl Host for Trace<'_> {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let Some((&(action, expected, result), rest)) = self.0.split_first() else {
                return Err(IoAbort);
            };
            self.0 = rest;
            assert_eq!((op, value, map), (action, expected, false));
            Ok(result)
        }
    }
    let orders = &[
        (0, 0, 4),
        (1, 0, 1),
        (2, 0, 824),
        (1, 0, 2),
        (2, 1, 824),
        (1, 0, u32::MAX),
    ];
    let shipping = &[
        (0, 0, 12),
        (1, 0, 0),
        (2, 0, 0),
        (3, 0, 1),
        (4, 0, 24),
        (5, 0, 1),
        (6, 0, 4),
        (5, 0, 2),
        (6, 1, 4),
        (5, 0, 0),
        (7, 0, 0),
        (3, 0, 1),
        (4, 0, 24),
        (5, 0, 0x80000000),
        (7, 0, 0),
        (3, 0, 0),
    ];
    for (mail, events) in [(true, orders.as_slice()), (false, shipping.as_slice())] {
        for n in 0..=events.len() {
            let mut t = Trace(&events[..n]);
            let result = if mail {
                orders_write(&mut t)
            } else {
                shipping_write(&mut t)
            };
            assert_eq!(
                result,
                if n == events.len() {
                    Ok(true)
                } else {
                    Err(IoAbort)
                }
            );
            assert!(t.0.is_empty());
        }
    }
    assert_eq!(orders_write(&mut Trace(&[(0, 0, 5)])), Err(IoAbort));
    assert_eq!(orders_write(&mut Trace(&[(0, 0, 5), (3, 0, 0)])), Ok(false));
    assert_eq!(
        shipping_write(&mut Trace(&[(0, 0, 12), (1, 0, 1)])),
        Ok(true)
    );
}

/// FileWrite can change both the vector and its configured UINT16 prefix.
pub fn renewal_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    let mut slot = 0;
    while slot < host.event(0, 0, false)? {
        if host.event(1, slot, false)? != 4 {
            return Ok(false);
        }
        slot += 1;
    }
    Ok(host.event(2, 0, false)? == 1)
}

/// C++ owns the list and cursor. Reload after both writes; only the number
/// of saves is fixed. Each successful save may change the next link.
pub fn leave_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const SLOTS: u32 = 260;
    for slot in 0..SLOTS {
        let present = host.event(0, slot, false)? != 0;
        if host.event(1, u32::from(present), false)? != 1 {
            return Ok(false);
        }
        if !present {
            continue;
        }
        host.event(2, slot, false)?;
        let mut count = 1u32;
        while host.event(3, 0, false)? != 0 {
            count = count.wrapping_add(1);
        }
        if host.event(4, count, false)? != 4 {
            return Ok(false);
        }
        host.event(2, slot, false)?;
        for _ in 0..count {
            if host.event(5, 0, false)? == 0 {
                return Ok(false);
            }
            host.event(3, 0, false)?;
        }
    }
    for slot in 0..SLOTS {
        if host.event(6, slot, false)? != 4 {
            return Ok(false);
        }
    }
    Ok(true)
}

#[test]
fn leave_write_live_sequence() {
    struct Trace {
        events: Vec<(u8, u32, u32)>,
        at: usize,
        stop: usize,
    }
    impl Host for Trace {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (action, expected, reply) = self.events[self.at];
            assert_eq!((op, value, map), (action, expected, false));
            self.at += 1;
            if self.at == self.stop {
                Err(IoAbort)
            } else {
                Ok(reply)
            }
        }
    }
    let mut h = Trace {
        events: vec![
            (0, 0, 1),
            (1, 0, 4),
            (0, 0, 260),
            (1, 1, 4),
            (0, 0, 2),
            (2, 0, 1),
        ],
        at: 0,
        stop: 0,
    };
    assert_eq!(renewal_write(&mut h), Ok(true));
    assert_eq!(h.at, h.events.len());
    h.events = vec![
        (0, 0, 1),
        (1, 1, 1),
        (2, 0, 0),
        (3, 0, 1),
        (3, 0, 0),
        (4, 2, 4),
        (2, 0, 0),
        (5, 0, 255),
        (3, 0, 1),
        (5, 0, 1),
        (3, 0, 1),
    ];
    for slot in 1..260 {
        h.events.extend([(0, slot, 0), (1, 0, 1)]);
    }
    h.events.extend((0..260).map(|i| (6, i, 4)));
    for stop in 0..=h.events.len() {
        h.at = 0;
        h.stop = stop;
        assert_eq!(
            leave_write(&mut h),
            if stop == 0 { Ok(true) } else { Err(IoAbort) }
        );
        assert_eq!(h.at, if stop == 0 { h.events.len() } else { stop });
    }
}

/// Strategic AI: each event borrows the current source for one operation.
/// The byte count returned by a block write is compared to the *new* count.
pub fn strategic_ai_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const HEADER: [u32; 22] = [
        3, 1, 4, 4, 4, 4, 4, 4, 1, 4, 4, 1, 1, 1, 1, 1, 1, 1, 2, 1, 4, 93,
    ];
    for (field, bytes) in HEADER.into_iter().enumerate() {
        if host.event(0, field as u32, false)? != bytes {
            return Ok(false);
        }
    }
    for (table, limit, width) in [(0, 60u32, 20u32), (1, 50, 20), (2, 256, 14)] {
        if table == 2 && host.event(2, table, false)? as i32 > limit as i32 {
            // This changes the global, including on subsequent failure.
            host.event(4, limit, false)?;
        }
        let written = host.event(1, table, false)?;
        let count = host.event(2, table, false)?;
        // sizeof promotes the native comparison to size_t, not UINT32.
        if u64::from(written) != u64::from(count) * u64::from(width) {
            return Ok(false);
        }
        let fillers = limit.saturating_sub(host.event(2, table, false)?);
        for _ in 0..fillers {
            if host.event(3, table, false)? != width {
                return Ok(false);
            }
        }
    }
    for table in [1, 2] {
        let written = host.event(5, table, false)?;
        if written != host.event(2, table, false)? {
            return Ok(false);
        }
    }
    host.event(6, 0, false)?;
    Ok(true)
}

#[test]
fn strategic_ai_write_live_counts() {
    struct Trace {
        counts: [u32; 3],
        writes: usize,
        fills: [usize; 3],
        fail: usize,
        validated: bool,
    }
    impl Host for Trace {
        fn event(&mut self, op: u8, v: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map && !self.validated);
            let i = v as usize;
            match op {
                2 => return Ok(self.counts[i]),
                4 => {
                    assert_eq!((self.fills, v), ([1, 1, 0], 256));
                    self.counts[2] = v;
                    return Ok(0);
                }
                6 => {
                    self.validated = true;
                    return Ok(0);
                }
                _ => {}
            }
            self.writes += 1;
            if self.writes == self.fail {
                return Ok(u32::MAX);
            }
            Ok(match op {
                0 => [
                    3, 1, 4, 4, 4, 4, 4, 4, 1, 4, 4, 1, 1, 1, 1, 1, 1, 1, 2, 1, 4, 93,
                ][i],
                1 => {
                    assert_eq!(self.counts[i], [58, 48, 256][i]);
                    self.counts[i] = [59, 49, 255][i];
                    self.counts[i] * [20, 20, 14][i]
                }
                3 => {
                    self.fills[i] += 1;
                    self.counts[i] = 0;
                    [20, 20, 14][i]
                }
                5 => {
                    self.counts[i] = v;
                    v
                }
                _ => unreachable!(),
            })
        }
    }
    for fail in 0..=30 {
        let mut h = Trace {
            counts: [58, 48, 300],
            writes: 0,
            fills: [0; 3],
            fail,
            validated: false,
        };
        assert_eq!(strategic_ai_write(&mut h), Ok(fail == 0));
        assert_eq!(h.validated, fail == 0);
        assert_eq!(h.writes, if fail == 0 { 30 } else { fail });
        if (1..=26).contains(&fail) {
            assert_eq!(h.counts[2], 300);
        }
        if fail == 27 {
            assert_eq!(h.counts[2], 256);
        }
    }
}

/// Include unused slots. Only then capture the six live fields in the
/// zero-initialized native record, leaving its sixteen filler bytes intact.
pub fn team_turn_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const ORDER_BYTES: u32 = 1284 * 2;
    if host.event(0, ORDER_BYTES, false)? != ORDER_BYTES {
        return Ok(false);
    }
    for field in 0..6 {
        host.event(1, field, false)?;
    }
    Ok(host.event(2, 26, false)? == 26)
}

/// Query the music flag exactly once, between the third and fourth writes.
pub fn creature_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    for source in 0..3 {
        if host.event(0, source, false)? != 4 {
            return Ok(false);
        }
    }
    let music = host.event(1, 0, false)?;
    if host.event(2, music, false)? != 1 {
        return Ok(false);
    }
    Ok(host.event(0, 3, false)? == 4)
}

#[test]
fn turn_write_order_and_first_failure() {
    struct Trace {
        events: Vec<(u8, u32, u32)>,
        at: usize,
        stop: usize,
        abort: bool,
    }
    impl Host for Trace {
        fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            let (op, v, result) = self.events[self.at];
            assert_eq!((action, value, map), (op, v, false));
            self.at += 1;
            if self.at == self.stop {
                if self.abort {
                    Err(IoAbort)
                } else {
                    Ok(result + 1)
                }
            } else {
                Ok(result)
            }
        }
    }
    for team in [true, false] {
        let events = if team {
            vec![
                (0, 2568, 2568),
                (1, 0, 0),
                (1, 1, 0),
                (1, 2, 0),
                (1, 3, 0),
                (1, 4, 0),
                (1, 5, 0),
                (2, 26, 26),
            ]
        } else {
            vec![
                (0, 0, 4),
                (0, 1, 4),
                (0, 2, 4),
                (1, 0, 255),
                (2, 255, 1),
                (0, 3, 4),
            ]
        };
        let mut h = Trace {
            events,
            at: 0,
            stop: 0,
            abort: false,
        };
        for stop in 0..=h.events.len() {
            for abort in [false, true] {
                if !abort && stop != 0 && h.events[stop - 1].0 == 1 {
                    continue;
                }
                h.at = 0;
                h.stop = stop;
                h.abort = abort;
                let result = if team {
                    team_turn_write(&mut h)
                } else {
                    creature_write(&mut h)
                };
                assert_eq!(h.at, if stop == 0 { h.events.len() } else { stop });
                assert_eq!(
                    result,
                    if stop != 0 && abort {
                        Err(IoAbort)
                    } else {
                        Ok(stop == 0)
                    }
                );
            }
        }
    }
}

/// FileWrite returns the reported byte count through the host. A host abort
/// propagates immediately, including when the local FileClose itself throws.
pub fn explosion_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    fn write(host: &mut impl Host, op: u8, value: u32, size: u32) -> Result<bool, IoAbort> {
        if host.event(op, value, false)? == size {
            return Ok(true);
        }
        host.event(7, 0, false)?;
        Ok(false)
    }

    let queued = u32::from(host.event(0, 0, false)? as u8);
    if !write(host, 1, queued, 4)? {
        return Ok(false);
    }
    for index in 0..40 {
        if !write(host, 2, index, 12)? {
            return Ok(false);
        }
    }
    let mut active = 0;
    for slot in 0..100 {
        active += u32::from(host.event(3, slot, false)? != 0);
    }
    if !write(host, 4, active, 4)? {
        return Ok(false);
    }
    // The count write can activate even a previously empty table.
    for slot in 0..100 {
        if host.event(5, slot, false)? != 0 && !write(host, 6, slot, 40)? {
            return Ok(false);
        }
    }
    Ok(true)
}

#[test]
fn explosion_write_live_and_close() {
    struct Table {
        fault: u8,
        log: Vec<(u8, u32)>,
    }
    impl Host for Table {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map);
            self.log.push((op, value));
            match op {
                0 => Ok(255),
                1 | 4 => Ok(4),
                2 => Ok(12),
                3 => Ok(0),
                5 => Ok(u32::from(value == 99)),
                6 if self.fault == 1 => Err(IoAbort),
                6 if self.fault == 0 => Ok(40),
                6 => Ok(41),
                7 if self.fault == 3 => Err(IoAbort),
                7 => Ok(0),
                _ => unreachable!(),
            }
        }
    }
    for fault in 0..4 {
        let mut table = Table { fault, log: vec![] };
        let expected = match fault {
            0 => Ok(true),
            2 => Ok(false),
            _ => Err(IoAbort),
        };
        assert_eq!(explosion_write(&mut table), expected);
        let mut log = vec![(0, 0), (1, 255)];
        log.extend((0..40).map(|i| (2, i)));
        log.extend((0..100).map(|i| (3, i)));
        log.push((4, 0));
        log.extend((0..100).map(|i| (5, i)));
        log.push((6, 99));
        if fault >= 2 {
            log.push((7, 0));
        }
        assert_eq!(table.log, log);
    }
}

/// Read occupancy twice. A nonzero initial count only enables the second pass.
fn flight_write(host: &mut impl Host, slots: u32, bytes: Option<u32>) -> Result<bool, IoAbort> {
    let mut count = 0;
    for slot in 0..slots {
        count += u32::from(host.event(0, slot, false)? != 0);
    }
    if host.event(1, count, false)? != 4 {
        return Ok(false);
    }
    if count != 0 {
        for slot in 0..slots {
            if host.event(2, slot, false)? != 0 {
                let result = host.event(3, slot, false)?;
                let ok = match bytes {
                    Some(length) => result == length,
                    None => result != 0,
                };
                if !ok {
                    return Ok(false);
                }
            }
        }
    }
    Ok(true)
}

pub fn bullet_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    flight_write(host, 1000, Some(672))
}

pub fn physics_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    flight_write(host, 50, None)
}

pub fn real_object_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(0, 243, false)? != 0 && host.event(1, 0, false)? != 0)
}

#[test]
fn flight_write_live_slots() {
    struct Slots {
        limit: u32,
        initial: u32,
        log: Vec<(u8, u32)>,
    }
    impl Host for Slots {
        fn event(&mut self, a: u8, v: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map);
            self.log.push((a, v));
            Ok(match a {
                0 => u32::from(v < self.initial) * 255,
                1 => 4,
                2 => u32::from(v == 1 || v == self.limit - 1),
                3 if self.limit == 1000 => 672,
                3 => 2,
                _ => unreachable!(),
            })
        }
    }
    for limit in [50, 1000] {
        for initial in [0, 1, limit] {
            let mut s = Slots {
                limit,
                initial,
                log: vec![],
            };
            let ok = if limit == 50 {
                physics_write(&mut s)
            } else {
                bullet_write(&mut s)
            };
            assert_eq!(ok, Ok(true));
            let mut expected: Vec<_> = (0..limit).map(|i| (0, i)).collect();
            expected.push((1, initial));
            if initial != 0 {
                for i in 0..limit {
                    expected.push((2, i));
                    if i == 1 || i == limit - 1 {
                        expected.push((3, i));
                    }
                }
            }
            assert_eq!(s.log, expected);
        }
    }
}

/// Count, status, then each live list. The serialized size is not a loop bound.
pub fn dealer_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    const DEALERS: u32 = 80;
    if host.event(0, DEALERS, false)? == 0 || host.event(1, 0, false)? == 0 {
        return Ok(false);
    }
    for dealer in 0..DEALERS {
        if host.event(2, dealer, false)? == 0 {
            return Ok(false);
        }
        // The size write can change the outer vector. Recheck before begin().
        if host.event(3, dealer, false)? == 0 {
            continue;
        }
        while host.event(4, dealer, false)? != 0 {
            if host.event(5, dealer, false)? == 0 {
                return Ok(false);
            }
            host.event(6, dealer, false)?;
        }
    }
    Ok(true)
}

pub fn dealer_item_write(host: &mut impl Host) -> Result<bool, IoAbort> {
    Ok(host.event(0, 17, false)? != 0 && host.event(1, 0, false)? != 0)
}

#[test]
fn dealer_write_live_end_and_abort() {
    struct Dealer {
        log: Vec<(u8, u32)>,
        stop: usize,
    }
    impl Host for Dealer {
        fn event(&mut self, a: u8, v: u32, map: bool) -> Result<u32, IoAbort> {
            assert!(!map);
            self.log.push((a, v));
            if self.log.len() == self.stop {
                return Err(IoAbort);
            }
            Ok(match a {
                3 => u32::from(v != 1),
                4 => u32::from(v == 79 && self.log.iter().filter(|x| x.0 == 6).count() < 2),
                _ => 255,
            })
        }
    }
    let mut host = Dealer {
        log: vec![],
        stop: 0,
    };
    assert_eq!(dealer_write(&mut host), Ok(true));
    let mut expected = vec![(0, 80), (1, 0)];
    for i in 0..80 {
        expected.extend([(2, i), (3, i)]);
        if i != 1 {
            expected.push((4, i));
        }
    }
    expected.extend([(5, 79), (6, 79), (4, 79)].repeat(2));
    assert_eq!(host.log, expected);
    for stop in 1..=expected.len() {
        host.log.clear();
        host.stop = stop;
        assert!(dealer_write(&mut host).is_err());
        assert_eq!(host.log, expected[..stop]);
    }
    host.log.clear();
    assert_eq!(dealer_item_write(&mut host), Ok(true));
    assert_eq!(host.log, [(0, 17), (1, 0)]);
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
