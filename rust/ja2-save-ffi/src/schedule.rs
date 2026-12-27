use ja2_core::save::schedule;

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2ScheduleTimes {
    pub times: [u16; 4],
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2ScheduleActions {
    pub actions: [u8; 4],
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2ScheduleOrder {
    pub best: [u8; 3],
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SchedulePair {
    pub first: i8,
    pub second: i8,
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_load(count: u8, hosed: u8) -> u32 {
    schedule::load(count, hosed != 0)
}

/// Separate recovery call so a substituted first result can be corrected once.
#[no_mangle]
pub extern "C" fn ja2_save_schedule_load_retry(count: u8, hosed: u8) -> u32 {
    schedule::load(count, hosed != 0)
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_load_confirm(count: u8, hosed: u8, candidate: u32) -> u8 {
    u8::from(candidate == schedule::load(count, hosed != 0))
}

/// Next schedule ID (including zero), or UINT16_MAX to keep the current list.
#[no_mangle]
pub extern "C" fn ja2_save_schedule_publication(expected: u32, staged: u32) -> u16 {
    schedule::publication(expected, staged).map_or(u16::MAX, u16::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_publication_confirm(
    expected: u32,
    staged: u32,
    candidate: u16,
) -> u8 {
    u8::from(candidate == schedule::publication(expected, staged).map_or(u16::MAX, u16::from))
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_count(count: u32) -> u8 {
    schedule::count(count)
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_order(input: Ja2ScheduleTimes) -> Ja2ScheduleOrder {
    Ja2ScheduleOrder {
        best: schedule::order(input.times),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_pair(input: Ja2ScheduleActions, doors: u8) -> Ja2SchedulePair {
    let (first, second) = schedule::pair(input.actions, doors != 0);
    Ja2SchedulePair {
        first: first.unwrap_or(-1),
        second: second.unwrap_or(-1),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_morning(input: Ja2ScheduleTimes) -> u32 {
    schedule::morning(input.times).map_or(100_000, u32::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_awake(
    input: Ja2ScheduleTimes,
    events: Ja2ScheduleActions,
) -> u8 {
    u8::from(schedule::awake(input.times, events.actions))
}

#[no_mangle]
pub extern "C" fn ja2_save_schedule_empty(input: Ja2ScheduleActions) -> i8 {
    schedule::empty(input.actions).unwrap_or(-1)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn confirms_original_count_and_publication() {
        for count in 0..=u8::MAX {
            for retry in [0, 1, 2, 255] {
                let n = u32::from(count) + if retry == 0 { 0 } else { 256 };
                assert_eq!(ja2_save_schedule_load(count, retry), n);
                assert_eq!(ja2_save_schedule_load_retry(count, retry), n);
                assert_eq!(ja2_save_schedule_load_confirm(count, retry, n), 1);
                assert_eq!(ja2_save_schedule_load_confirm(count, retry, n ^ 256), 0);
                let id = u16::from(count.wrapping_add(1));
                for staged in [n, n ^ 1, u32::MAX] {
                    let confirm = |v| ja2_save_schedule_publication_confirm(n, staged, v);
                    assert_eq!(confirm(id), u8::from(staged == n));
                    assert_eq!(confirm(u16::MAX), u8::from(staged != n));
                    assert_eq!(confirm(256), 0);
                }
            }
        }
    }

    #[test]
    fn publication_distinguishes_wrap_from_rejection() {
        assert_eq!(ja2_save_schedule_publication(0, 0), 1);
        assert_eq!(ja2_save_schedule_publication(255, 255), 0);
        assert_eq!(ja2_save_schedule_publication(511, 510), u16::MAX);
        assert_eq!(ja2_save_schedule_publication(511, 511), 0);
    }

    #[test]
    fn flags_and_slot_results() {
        assert_eq!(ja2_save_schedule_load(255, 2), 511);
        assert_eq!(ja2_save_schedule_count(u32::MAX), 32);

        let actions = Ja2ScheduleActions {
            actions: [2, 7, 2, 9],
        };
        let doors = ja2_save_schedule_pair(actions, 255);
        assert_eq!((doors.first, doors.second), (2, -1));
        let travel = ja2_save_schedule_pair(actions, 0);
        assert_eq!((travel.first, travel.second), (1, -1));
        assert_eq!(ja2_save_schedule_empty(actions), -1);
    }

    #[test]
    fn time_results_and_boolean_encoding() {
        let events = Ja2ScheduleActions {
            actions: [9, 1, 0, 7],
        };
        let late = Ja2ScheduleTimes {
            times: [65535, 720, 721, 722],
        };
        assert_eq!(ja2_save_schedule_order(late).best, [1, 2, 3]);
        assert_eq!(ja2_save_schedule_morning(late), 100_000);
        assert_eq!(ja2_save_schedule_awake(late, events), 0);

        let early = Ja2ScheduleTimes {
            times: [0, 719, 721, 722],
        };
        assert_eq!(ja2_save_schedule_morning(early), 0);
        assert_eq!(ja2_save_schedule_awake(early, events), 1);
    }
}
