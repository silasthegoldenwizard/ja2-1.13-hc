const NONE: u8 = 0;
const LOCK: u8 = 1;
const UNLOCK: u8 = 2;
const LEAVE: u8 = 6;
const ENTER: u8 = 7;
const SLEEP: u8 = 9;
const MORNING_END: u16 = 720;

pub fn load(count: u8, hosed: bool) -> u32 {
    u32::from(count) + if hosed { 256 } else { 0 }
}

/// Publish only a complete list. The legacy next ID wraps after 255 and
/// 511 nodes, so zero must remain distinct from a failed replacement.
pub fn publication(expected: u32, staged: u32) -> Option<u8> {
    (expected <= 511 && staged == expected).then_some((staged as u8).wrapping_add(1))
}

pub fn count(count: u32) -> u8 {
    count.min(32) as u8
}

/// Head and next classify the live native cursor: end, temporary, permanent.
/// The count byte and the node's Save status have different success rules.
pub fn write(host: &mut impl super::object_write::Host) -> Result<bool, super::IoAbort> {
    const HEAD: u8 = 0;
    const NEXT: u8 = 1;
    const COUNT: u8 = 2;
    const SAVE: u8 = 3;
    let mut node = host.event(HEAD, 0, false)?;
    let mut permanent = 0u32;
    while node != 0 {
        if node == 2 {
            permanent = permanent.saturating_add(1);
        }
        node = host.event(NEXT, 0, false)?;
    }
    let mut remaining = count(permanent);
    if host.event(COUNT, u32::from(remaining), false)? != 1 {
        return Ok(false);
    }
    node = host.event(HEAD, 0, false)?;
    while node != 0 {
        if node == 2 {
            if remaining == 0 {
                break;
            }
            if host.event(SAVE, 0, false)? == 0 {
                return Ok(false);
            }
            remaining -= 1;
        }
        node = host.event(NEXT, 0, false)?;
    }
    Ok(true)
}

#[test]
fn schedule_write_live_passes_and_status() {
    struct Trace<'a>(&'a [(u8, u32, u32)]);
    impl super::object_write::Host for Trace<'_> {
        fn event(&mut self, op: u8, value: u32, map: bool) -> Result<u32, super::IoAbort> {
            let Some((&(action, expected, result), rest)) = self.0.split_first() else {
                return Err(super::IoAbort);
            };
            self.0 = rest;
            assert_eq!((op, value, map), (action, expected, false));
            Ok(result)
        }
    }
    assert_eq!(count(u32::MAX), 32);
    let path = [
        (0, 0, 1),
        (1, 0, 2),
        (1, 0, 0),
        (2, 1, 1),
        (0, 0, 2),
        (3, 0, 255),
        (1, 0, 1),
        (1, 0, 2),
    ];
    for i in 0..=path.len() {
        let mut h = Trace(&path[..i]);
        assert_eq!(
            write(&mut h),
            if i == path.len() {
                Ok(true)
            } else {
                Err(super::IoAbort)
            }
        );
        assert!(h.0.is_empty());
    }
    assert_eq!(write(&mut Trace(&[(0, 0, 0), (2, 0, 2)])), Ok(false));
    let mut short = path;
    short[5].2 = 0;
    assert_eq!(write(&mut Trace(&short[..6])), Ok(false));
}

pub fn order(mut times: [u16; 4]) -> [u8; 3] {
    let mut plan = [0; 3];
    for (i, step) in (0_u8..3).zip(&mut plan) {
        let start = usize::from(i);
        let mut best = i;
        let mut min = u16::MAX;
        for (j, &time) in (i..4).zip(&times[start..]) {
            if time < min {
                best = j;
                min = time;
            }
        }
        *step = best;
        times.swap(start, usize::from(best));
    }
    plan
}

pub fn pair(actions: [u8; 4], doors: bool) -> (Option<i8>, Option<i8>) {
    let (first_code, second_code) = if doors {
        (UNLOCK, LOCK)
    } else {
        (ENTER, LEAVE)
    };
    let mut first = None;
    let mut second = None;
    for (slot, action) in (0_i8..4).zip(actions) {
        if action == first_code {
            first = Some(slot);
        } else if action == second_code {
            second = Some(slot);
        }
    }
    (first, second)
}

pub fn morning(times: [u16; 4]) -> Option<u16> {
    times.into_iter().filter(|&time| time < MORNING_END).min()
}

pub fn awake(times: [u16; 4], events: [u8; 4]) -> bool {
    times
        .into_iter()
        .zip(events)
        .any(|(time, action)| time < MORNING_END && action != NONE && action != SLEEP)
}

pub fn empty(actions: [u8; 4]) -> Option<i8> {
    (0_i8..4)
        .zip(actions)
        .find_map(|(slot, action)| (action == NONE).then_some(slot))
}

#[cfg(test)]
mod tests {
    use super::{awake, count, empty, load, morning, order, pair};

    #[test]
    fn publish_only_after_the_last_node() {
        for count in 0..=511 {
            for staged in 0..=512 {
                let expected = (count == staged).then_some(((count + 1) % 256) as u8);
                assert_eq!(super::publication(count, staged), expected);
            }
        }
        for n in [512, u32::MAX] {
            assert_eq!(super::publication(n, n), None);
        }
    }

    #[test]
    fn load_and_count_boundaries() {
        assert_eq!(load(255, false), 255);
        assert_eq!(load(0, true), 256);
        assert_eq!(load(255, true), 511);
        assert_eq!([0, 31, 32, 33, u32::MAX].map(count), [0, 31, 32, 32, 32]);
    }

    #[test]
    fn order_records_slots_after_each_swap() {
        assert_eq!(order([30, 10, 5, 10]), [2, 1, 3]);
        assert_eq!(order([65535, 65535, 4, 65535]), [2, 1, 2]);
        assert_eq!(order([65535; 4]), [0, 1, 2]);
    }

    #[test]
    fn pairs_use_last_matches_and_independent_absence() {
        assert_eq!(pair([7, 6, 6, 7], false), (Some(3), Some(2)));
        assert_eq!(pair([2, 1, 2, 1], true), (Some(2), Some(3)));
        assert_eq!(pair([1, 7, 0, 0], false), (Some(1), None));
        assert_eq!(pair([1, 7, 0, 0], true), (None, Some(0)));
    }

    #[test]
    fn morning_and_awake_have_a_strict_cutoff() {
        assert_eq!(morning([719, 0, 720, 65535]), Some(0));
        assert_eq!(morning([720, 721, 65535, 720]), None);
        assert!(!awake([0, 1, 720, 65535], [0, 9, 1, 7]));
        assert!(awake([0, 1, 719, 65535], [0, 9, 255, 7]));
    }

    #[test]
    fn empty_uses_first_none() {
        assert_eq!(empty([9, 0, 0, 7]), Some(1));
        assert_eq!(empty([1, 2, 6, 9]), None);
    }
}
